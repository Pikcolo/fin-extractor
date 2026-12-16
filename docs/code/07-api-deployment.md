# API และการ deploy

## ภาพรวมกลุ่ม
กลุ่มนี้คือ HTTP service (FastAPI) ที่ห่อ pipeline OCR ไว้หลังคิวงานในหน่วยความจำ: รับไฟล์ ตรวจชนิด/ขนาด/จำนวนหน้า PDF เก็บเป็นงาน แล้ว worker thread เดียวรันทีละงาน (GPU เดียว) โดยสั่ง `python -m fin_extractor sections` เป็น child process ต่อหนึ่งงาน อ่าน JSON ผลที่ child เขียนไว้ ตรวจรูปด้วย `ExtractionResult` แล้วให้ผู้เรียกถามผลตาม task_id (หรือรับ webhook) งานที่จบแล้วถูกลบเมื่อเกิน TTL ส่วน Dockerfile / docker-compose.yml / configs/docker.yaml ใช้บรรจุ service นี้พร้อม UI รีวิว (ดู docs/14-fastapi-tdd-plan.md, docs/15-system-flow.md, docs/18-roadmap-gap-plan.md)

```mermaid
flowchart LR
  C[client / ui] -->|POST /api/v1/ocr/extract หรือ /tasks| A[app.py]
  A --> S[store.py TaskStore + worker thread]
  S --> R[runner.py SubprocessRunner]
  R -->|subprocess| CLI[fin_extractor sections]
  CLI -->|data/.../task_id/*.json| R
  S -->|on_finish| W[webhook.py ส่ง + เซ็น HMAC]
  C -->|GET /tasks/id| A
```

ค่า `api.*` อยู่ใน configs/default.yaml: `timeout_s: 120`, `max_upload_mb: 10`, `max_pages: 1`, `ttl_seconds: 1800`, `webhook.allowed_hosts: []` (ปิด), `extractor: hybrid` ไฟล์ config ระบุว่าผู้ใช้เป็นผู้เลือกค่าเหล่านี้เอง

## src/fin_extractor/api/__init__.py
- **หน้าที่:** ไฟล์ประกาศแพ็กเกจ มีเพียง docstring บรรทัดเดียว
- **หลักการทำงาน:** ไม่มีโค้ด
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import อะไร และไม่มีไฟล์ import ตรง ๆ (ตามกราฟ)

## src/fin_extractor/api/__main__.py
- **หน้าที่:** จุดเข้า `python -m fin_extractor.api [--port N] [--config PATH]` เปิด uvicorn
- **หลักการทำงาน:** `main()` อ่าน argument เรียก `resolve_host()` แล้วรัน `uvicorn.run(partial(create_cli_app, config_path=...), factory=True, host, port)` (import uvicorn แบบ lazy ภายใน `main` เมื่อไม่ได้ฉีด `run` ปลอม) host ตั้งต้นล็อกที่ `127.0.0.1` โดยตั้งใจเพราะ service ยังไม่มี auth ตั้ง env `FIN_API_HOST` ได้ (container ใช้ `0.0.0.0`) ถ้าค่าไม่ใช่ IP ที่ถูกต้อง `resolve_host` หยุดด้วย `SystemExit` ไม่ตกไปผูกทุกอินเทอร์เฟซเงียบ ๆ พอร์ตตั้งต้น `DEFAULT_PORT = 8000`
- **อ้างอิง:** ไลบรารี uvicorn; docs/14-fastapi-tdd-plan.md, docs/18-roadmap-gap-plan.md
- **ความสัมพันธ์:** เรียกใช้ `api/app.py` (`create_cli_app`) · ทดสอบโดย tests/test_api_main.py · เป็น CMD ของ Dockerfile

## src/fin_extractor/api/app.py
- **หน้าที่:** สร้างแอป FastAPI นิยาม endpoint ตรวจไฟล์อัปโหลด และประกอบ store/runner/webhook จาก config
- **หลักการทำงาน:**
  - endpoint: `GET /health` · `POST /api/v1/ocr/extract` · `POST /api/v1/ocr/tasks` (202 + task_id รับ `callback_url` เป็น form) · `GET /api/v1/ocr/tasks/{task_id}` (ไม่พบ = 404)
  - `_read_upload`: นามสกุลต้องอยู่ใน `SUPPORTED_EXTS` (ไม่ตรง = 422) อ่านทีละ `CHUNK_BYTES` (64 KB) เกิน `max_upload_bytes` = 413 ไฟล์ว่าง = 422 ถ้าเป็น `.pdf` และตั้ง `max_pdf_pages` จะนับหน้าด้วย `pdf_page_count_from_bytes` เปิดไม่ได้หรือเกินจำนวนหน้า = 422 (ภาพ 1 ไฟล์ = 1 หน้าเสมอ ค่าตั้งต้นของ service คือ `api.max_pages: 1`)
  - `create_app(...)` ไม่ผูกกับ CLI (เทสต์ฉีด store/runner/sender ปลอมได้) · `always_wait=True` ทำให้ `/extract` ไม่มีพารามิเตอร์ `wait` รอจนงานจบแล้วตอบ 200 + TaskStatus เสมอ (poll ทุก `WAIT_POLL_S` = 0.05 วินาที กระทบ latency เท่านั้น) ส่วน `always_wait=False` ตอบ 202 และมี `?wait=true` เป็นทางเลือก
  - `/tasks` + `callback_url`: ตรวจ allowlist ด้วย `validate_callback_url` (ผิด = 422) และต้องมี `WEBHOOK_SECRET` (ไม่มี = 422 ไม่ส่งแบบไม่เซ็น) แล้วสร้าง hook ส่งเป็น `on_finish`
  - lifespan เปิด sweeper thread เรียก `store.expire()` ทุก `sweep_interval_s` (None = ไม่มี sweeper)
  - `create_cli_app`: โหลด config, `sweep_orphan_datasets`, สร้าง `TaskStore` ด้วย `make_cli_runner` + `ttl_seconds`, `max_upload_mb*1024*1024`, `sweep_interval_s` ตั้งต้น = `ttl_seconds` (งานที่จบแล้วอยู่ได้นานสุดราว 2 เท่าของ TTL), `webhook_secret` จาก `get_secret("WEBHOOK_SECRET")`, `webhook_timeout_s = api.timeout_s`, engine ตั้งต้น `openthai` (ผู้เรียกเลือก engine ทาง HTTP ไม่ได้), `always_wait=True`
- **อ้างอิง:** FastAPI/pydantic; docs/14-fastapi-tdd-plan.md, docs/15-system-flow.md, docs/18-roadmap-gap-plan.md (tasks/webhook)
- **ความสัมพันธ์:** imports `api/models.py`, `api/runner.py`, `api/store.py`, `api/webhook.py`, `config.py`, `io/loader.py` · imported_by `api/__main__.py` · ทดสอบโดย tests/test_api.py, test_api_duration.py, test_api_integration.py, test_api_main.py, test_api_webhook.py · ข้อมูลเข้า: ไฟล์ multipart ออก: JSON ตาม `TaskStatus`

## src/fin_extractor/api/models.py
- **หน้าที่:** โมเดล pydantic ของ response เพื่อให้ OpenAPI/Swagger แสดงโครงสร้าง
- **หลักการทำงาน:** `ExtractAccepted{task_id}` และ `TaskStatus{task_id, status (queued|running|done|failed), results: list[ExtractionResult], error, webhook, duration_s}` มี `model_serializer(mode="wrap")` ตัดคีย์ระดับบน `results/error/duration_s/webhook` ออกเมื่อเป็น None (ไม่แตะ null ภายใน results) `webhook` เป็น dict `{status: sent|failed, error?}` และไม่เปลี่ยนสถานะงาน
- **อ้างอิง:** ไลบรารี pydantic; รูปแบบ response ออกแบบเองของโครงงาน (ดู docs/14-fastapi-tdd-plan.md)
- **ความสัมพันธ์:** imports `schema.py` (`ExtractionResult`) · imported_by `api/app.py` · ไม่มีเทสต์ import ตรง (ทดสอบผ่าน tests/test_api*.py)

## src/fin_extractor/api/runner.py
- **หน้าที่:** รันงาน OCR เป็น child process แล้วรวบรวมผล JSON พร้อมล้างไฟล์ชั่วคราว
- **หลักการทำงาน:**
  - `SubprocessRunner.__call__(input_path, engine)`: สร้าง `out/` ข้างไฟล์ `Popen(argv_factory(...))` แล้ว `communicate(timeout=timeout_s)` หมดเวลา = `_kill_tree` (psutil ฆ่าลูกหลานทั้งต้น เพราะบน Windows ฆ่าได้แค่ลูกตรง) แล้ว `RuntimeError("child timed out ...")` exit code != 0 = `RuntimeError` พร้อมท้าย stderr 300 ตัวอักษร สำเร็จ = `collect` และ `finally` เรียก `cleanup` เสมอ
  - `make_cli_runner`: `timeout_s` ตั้งต้นจาก `cfg["api"]["timeout_s"]` · คำสั่งตั้งต้น `DEFAULT_BASE_ARGV = [python, -X utf8, -m fin_extractor, sections]` (ใส่ `--config` ก่อนคำสั่งย่อย) · `extractor` จาก `api.extractor` (`rules` หรือ `hybrid` อย่างอื่น = ValueError, hybrid เพิ่ม `--llm hybrid`) · แต่ละงานเป็น dataset ของตัวเอง `01_input/<task_id>/` · `collect` อ่าน `*.json` ใต้โฟลเดอร์ final เรียงด้วย `_page_key` (`<ไฟล์>_p<หน้า>.json` เรียงตามเลขหน้าจริง p2 ก่อน p10) · `cleanup` ลบ 5 โฟลเดอร์ข้อมูลของงานนั้น
  - `sweep_orphan_datasets(cfg)`: ตอนเริ่ม service ลบโฟลเดอร์ใต้ 5 โฟลเดอร์ข้อมูลที่ชื่อตรง `[0-9a-f]{32}` เป๊ะ (ค้างจากโปรเซสที่ถูกฆ่า) อย่างอื่นไม่แตะ
- **อ้างอิง:** ไลบรารี psutil และ subprocess (stdlib); docs/15-system-flow.md, docs/14-fastapi-tdd-plan.md
- **ความสัมพันธ์:** imports `paths.py`, `sections/read.py` (`REGIONS_VARIANT`) · imported_by `api/app.py` · ทดสอบโดย tests/test_api.py, test_cli_runner.py, test_runner.py · ข้อมูลเข้า: ไฟล์อัปโหลดใน temp ออก: list ของ dict ต่อหน้า (JSON ใต้ data/) · child ทำงานต่างโปรเซสผ่าน `-m fin_extractor sections` (เข้า cli.py) ซึ่งกราฟ import ไม่เห็น

## src/fin_extractor/api/store.py
- **หน้าที่:** ที่เก็บงานในหน่วยความจำ + worker thread เดียว (ทีละงาน เพราะ GPU เดียว) + TTL
- **หลักการทำงาน:** `TaskStore.submit` สร้าง `task_id = uuid4().hex` เขียนไฟล์ลง `<root>/<task_id>/<basename>` สถานะ `queued` แล้วใส่คิว · `_work` (daemon thread) ดึงทีละงาน: `running` -> เรียก runner -> ตรวจทุกหน้าด้วย `ExtractionResult.model_validate` -> `done` พร้อม `duration_s` (นับตั้งแต่เริ่มรัน ไม่รวมรอคิว) exception ใดก็ตาม = `failed` + `error` โดยไม่ฆ่า worker · `_notify` เรียก `on_finish` หนึ่งครั้งและบันทึก `task["webhook"]` เป็น sent/failed โดยไม่เปลี่ยนสถานะงาน · `expire()` ลบงาน done/failed ที่เกิน `ttl_seconds` พร้อมโฟลเดอร์ (ttl None = ไม่หมดอายุ) · root ไม่ระบุ = `DEFAULT_ROOT` (`<temp>/fin_extractor_api`) และล้างของค้างตอนเริ่ม (root ที่ผู้เรียกส่งมาไม่ถูกล้าง) · ไม่มี runner = ไม่เปิด worker (ไว้ให้เทสต์) · สถานะงานอยู่ในหน่วยความจำ ปิดโปรเซสแล้วหาย
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ดู docs/14-fastapi-tdd-plan.md)
- **ความสัมพันธ์:** imports `schema.py` · imported_by `api/app.py` · ทดสอบโดย tests/test_api.py, test_api_duration.py, test_api_webhook.py

## src/fin_extractor/api/webhook.py
- **หน้าที่:** ตรวจ URL ปลายทาง เซ็นข้อความ และส่ง webhook
- **หลักการทำงาน:** `validate_callback_url`: allowlist ว่าง = ปิด · ต้องเป็น http/https มี host · ห้ามมี user/password · host (ไม่สนตัวพิมพ์) ต้องอยู่ใน `allowed_hosts` (กัน SSRF) · `sign(secret, body)` = `"sha256=" + HMAC-SHA256` ใส่ header `X-Signature` · `default_sender(timeout_s)` ใช้ `httpx.post(..., follow_redirects=False).raise_for_status()` (import httpx แบบ lazy ภายใน `send`) ต้องระบุ timeout ส่งครั้งเดียวไม่ลองซ้ำ ผู้เรียก GET ซ้ำได้เสมอ
- **อ้างอิง:** HMAC-SHA256 ผ่าน stdlib `hmac`/`hashlib`, ไลบรารี httpx; docs/18-roadmap-gap-plan.md
- **ความสัมพันธ์:** ไม่ import โมดูลของโปรเจกต์ · imported_by `api/app.py` · ทดสอบผ่าน tests/test_api_webhook.py (ใช้ตัวส่งปลอม)

## Dockerfile
- **หน้าที่:** image ของ OCR service (ต้องรันด้วย NVIDIA runtime ถึงจะใช้ GPU)
- **หลักการทำงาน:** ฐาน `python:3.13-slim` · ลง libgl1/libglib2.0-0 สำหรับ opencv · ลง `torch==2.11.0 torchvision==0.26.0` จาก index cu128 ก่อน (กัน pip ดึง CPU build มาทับ) · คัดลอก `pyproject.toml README.md src configs assets` · ลง `paddlepaddle` รุ่น CPU (ไว้จำแนกทิศทางหน้า ไม่ชน cuDNN ของ torch) แล้ว `pip install -e ".[openthai,api,paddle]" onnxruntime pyclipper` · สร้างผู้ใช้ `app` (ไม่รันเป็น root) `data/` เขียนได้ `models/` ไม่อยู่ใน image (mount เป็น volume) · `ENV FIN_API_HOST=0.0.0.0`, `EXPOSE 8000`, `CMD python -X utf8 -m fin_extractor.api --config configs/docker.yaml` · มี .dockerignore ประกอบ (ยังไม่ได้อ่านเนื้อหา)
- **อ้างอิง:** docs/00-setup-and-usage.md (รุ่น Python/torch ที่ทดสอบ), docs/15-system-flow.md, docs/18-roadmap-gap-plan.md
- **ความสัมพันธ์:** รัน `api/__main__.py` · ใช้ configs/docker.yaml · ถูกอ้างโดย docker-compose.yml (`build: .`) · ไฟล์เองระบุว่า "ยังไม่เคย build จริง"

## docker-compose.yml
- **หน้าที่:** ประกอบ service ทั้งชุดเป็น 2 ชุด
- **หลักการทำงาน:** ชุดที่ 1 (ไม่ต้องมี GPU): `ui` (Flask พอร์ต `127.0.0.1:5000`), `worker` (RQ), `mongo:7`, `redis:7` โดย `API_URL` ตั้งต้น `http://host.docker.internal:8000` (OCR service รันบนเครื่อง host) · ชุดที่ 2 profile `ocr` (ต้องมี NVIDIA GPU + container toolkit): `api` (build จาก Dockerfile, map `127.0.0.1:8000:8000` เพราะไม่มี auth, mount `./models` แบบอ่านอย่างเดียว + volume `api_data`, `WEBHOOK_SECRET` จาก env, healthcheck เรียก `/health`, จอง GPU 1 ตัว) และ `ollama` (ไม่จอง GPU ใช้ CPU เพื่อไม่แย่ง VRAM) ต้อง `ollama pull qwen2.5:3b` หนึ่งครั้ง
- **อ้างอิง:** docs/17-review-ui.md, docs/18-roadmap-gap-plan.md, docs/00-setup-and-usage.md
- **ความสัมพันธ์:** ใช้ Dockerfile, `./ui` (build) และ configs/docker.yaml (ผ่าน CMD ใน image)

## configs/docker.yaml
- **หน้าที่:** override ของ default.yaml เมื่อรันใน container
- **หลักการทำงาน:** ตั้งเพียง `llm_extractor.base_url: http://ollama:11434` (ใน container `localhost` คือตัว container เอง จึงต้องชี้ไป service `ollama`) ค่าอื่นใช้ configs/default.yaml
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ส่งผ่าน `--config` จาก CMD ของ Dockerfile -> `api/__main__.py` -> `load_config`

## สิ่งที่ยังไม่ได้ตรวจ
- `docker build` / `docker compose up` จริง (Dockerfile และ compose เองระบุว่ายังไม่เคย build/up จริง)
- การส่ง webhook ผ่านเครือข่ายจริง (เทสต์ใช้ตัวส่งปลอม ส่วน `default_sender` ยังไม่ได้ทดลองกับปลายทางจริง)
- เนื้อหา .dockerignore, การรัน GPU ใน container, และผล pytest ชุด API (รอบนี้อ่านโค้ดอย่างเดียว)
