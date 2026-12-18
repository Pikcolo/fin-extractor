# แผน TDD: FastAPI service (เฟส 3) — บันทึกการตัดสินใจและสถานะ

> **สถานะ (ตรวจกับโค้ด 2026-12-17):** แผนนี้ทำครบแล้ว ยกเว้น RQ + Redis (slice 11–12) ที่ผู้ใช้เลือกไม่ทำตอนนี้ โค้ดอยู่ใน `src/fin_extractor/api/` บน branch `feature/decision-engine-ui` (เริ่มบน `feature/fastapi-service` ยังไม่อยู่บน `main`)
> flow การทำงานปัจจุบันของ service อยู่ที่ [15-system-flow.md](15-system-flow.md) หัวข้อ 2 · ส่วนที่เพิ่มภายหลัง (async `POST /tasks` + webhook, `FIN_API_HOST`, Docker, `duration_s`) มีแผนและการตัดสินใจอยู่ที่ [18](18-roadmap-gap-plan.md) · เอกสารนี้เก็บเหตุผลของการตัดสินใจ seam ที่เทสต์ และค่าที่ผู้ใช้เลือก

## เป้าหมาย (เดิม) และสิ่งที่เป็นจริงตอนนี้

ห่อ flow หลัก (`python -m fin_extractor sections …`) เป็น service ที่รับไฟล์ แล้วคืนผลเป็น `ExtractionResult`
OCR ใช้ 10–30 วินาทีต่อหน้า ([10-project-status-and-plan.md](10-project-status-and-plan.md)) แผนเดิมจึงออกแบบเป็น async (202 + `task_id`) แต่ผู้ใช้เลือกภายหลังให้ service จริงรอจนงานจบ (2026-12-12)

| endpoint | พฤติกรรมของ service จริง (`create_cli_app`) |
|---|---|
| `GET /health` | 200 `{"status":"ok"}` |
| `POST /api/v1/ocr/extract` | รอจนงานจบ ตอบ **200** + `TaskStatus` (done/failed) ไม่มีพารามิเตอร์ `wait` · `create_app` แบบเปล่า (`always_wait=False`) ยังตอบ 202 + `task_id` และมี `wait=true` สำหรับเทสต์/ผู้เรียกอื่น |
| `POST /api/v1/ocr/tasks` | 202 + `task_id` ทันที `callback_url` ไม่บังคับ (webhook) เพิ่มตาม [18](18-roadmap-gap-plan.md) |
| `GET /api/v1/ocr/tasks/{task_id}` | สถานะ `queued` / `running` / `done` / `failed` + ผล (+ `duration_s` เมื่องานจบ, + `webhook` ถ้าขอ) · ไม่พบ = 404 |

## การตัดสินใจ

- **คิวในโปรเซส + subprocess ก่อน** ทำทีละงาน (เครื่องเดียว GPU เดียว) แผนเดิมจะเพิ่ม RQ + Redis เป็น adapter ที่ seam B (slice 11–12) โดยไม่แตะ API ประโยชน์ของ RQ คือสถานะไม่หายเมื่อ restart และแยก worker ออกจาก API ไม่ใช่ความเร็ว (ผู้ใช้เลือกไม่ทำตอนนี้)
- **Runner เรียก CLI เป็น subprocess** (`cmd_sections` แยก process อยู่แล้ว) จึงไม่ต้องแก้ปัญหา Paddle กับ torch อยู่ process เดียวกันไม่ได้ใหม่
- **ไฟล์ชั่วคราว** อยู่ใต้ชุดข้อมูลชื่อ `task_id` และถูกลบเมื่อเกิน TTL (ไฟล์เอกสารการเงิน ไม่เก็บถาวร)

## Seams ที่เทสต์

| Seam | เทสต์ผ่าน | จับอะไรได้ |
|---|---|---|
| A. HTTP | `TestClient` + runner ปลอม (`tests/test_api.py`, `tests/test_api_webhook.py`, `tests/test_api_duration.py`) | รูป request/response, 202/404/413/422, สถานะงาน |
| B. TaskStore | `submit` / `get` / `expire` + clock ปลอม | วงจรสถานะ, ลบไฟล์เมื่อหมดอายุ, ทำทีละงาน |
| C. Runner | คำสั่ง subprocess ปลอม (`python -c`) (`tests/test_runner.py`, `tests/test_cli_runner.py`) | แยก process จริง, ล้ม/timeout → `failed`, อ่าน JSON ผล |
| D. integration (ไม่บังคับ) | CLI จริงบน `data/01_input/BITKUB-001.jpg` เปิดด้วย `FIN_API_INTEGRATION=1` ติดป้าย `slow` (`tests/test_api_integration.py`) | ต่อกันครบ ไม่รันเป็นค่าตั้งต้น (ใช้ GPU) |

ไม่เทสต์ภายในของ OCR/สกัด (มีเทสต์ของตัวเองแล้ว) และไม่ mock โมดูลภายในของ `fin_extractor`

## Slices (หนึ่งเทสต์ → หนึ่งโค้ด ตามลำดับ) — ทำแล้วทั้ง 1–10

1. `GET /health` → 200 `{"status":"ok"}` (tracer bullet)
2. `POST /extract` ไฟล์ถูกต้อง → 202 + `task_id` (ใน `create_app` แบบเปล่า)
3. ชนิดไฟล์ไม่รองรับหรือไฟล์ว่าง → 422
4. `GET /tasks/{id}` ที่ไม่มี → 404
5. งานใหม่ → `queued`; runner ปลอมคืนผล → `done` + ผลตรง schema `ExtractionResult`
6. runner ล้ม → `failed` + ข้อความ error (ไม่หลุด stack trace)
7. Runner จริง: subprocess `sections` ต่อไฟล์ ผ่านคำสั่งปลอม อ่านผลจากโฟลเดอร์ผลสุดท้ายของ dataset ชื่อ `task_id`
8. เกินเวลา → kill process → `failed`
9. TTL: เสร็จแล้วเกินเวลา → ลบไฟล์และผล (clock ปลอม)
10. ส่ง 2 งานติดกัน → งานที่ 2 ยัง `queued` จนงานแรกจบ

### ช่วงที่สอง: RQ + Redis (draft: ยังไม่ทำ)

> สถานะ 2026-12-17: ไม่มีโค้ด ผู้ใช้เลือกไม่ทำตอนนี้ สถานะงานยังอยู่ในหน่วยความจำ (หน้า review ใน `ui/` ใช้ RQ + Redis ของตัวเองสำหรับเรียก service ไม่เกี่ยวกับ seam B)

11. `RqTaskStore` ผ่านชุดเทสต์ seam B เดิมทั้งชุด (ใช้ `fakeredis` ไม่ต้องมี Redis จริง)
12. งานที่เข้าคิวแล้วยังอยู่หลัง restart ฝั่ง API (สถานะอ่านจาก Redis ไม่ใช่หน่วยความจำ)

ข้อควรตรวจก่อนเริ่ม: RQ ไม่รองรับ Windows โดยตรง (ใช้ `os.fork`) ต้องรัน worker ใน WSL/Docker หรือใช้ `SimpleWorker` (ไม่บังคับ timeout แต่ Runner มี timeout ของ subprocess เองอยู่แล้ว) ต้องเปิดเอกสาร RQ รุ่นปัจจุบันยืนยันก่อนตัดสินใจ

Refactor ไม่อยู่ในลูป ทำที่ขั้น review

## การแบ่งงานให้ sub-agent (ที่ใช้ตอนทำ)

| งาน | โมเดล |
|---|---|
| ตัดสินใจ seam, review ทุก slice | Opus 5.5 (orchestrator ผู้ใช้สลับด้วย `/model`) |
| เขียนเทสต์และโค้ด slice 5–10 | sonnet |
| scaffold แพ็กเกจ, เพิ่ม dependency ใน `pyproject.toml`, slice 1–4, เอกสาร | haiku |

## Dependency (extra `api`)

`pyproject.toml`: `api = ["fastapi", "uvicorn", "python-multipart", "httpx", "psutil"]` (`httpx` ใช้ทั้ง `TestClient` และตัวส่ง webhook, `psutil` ใช้ฆ่า process tree) ไม่ pin รุ่น

## ค่าที่ผู้ใช้เลือก (เดิมอยู่ในหัวข้อ "ยังไม่ตัดสิน")

ทั้งหมดอยู่ใน `configs/default.yaml` หัวข้อ `api:`

| ค่า | คีย์ | เลือกเมื่อ |
|---|---|---|
| timeout 120 วินาทีต่องาน | `api.timeout_s` | 2026-12-10 |
| ขนาดไฟล์สูงสุด 10 MB (อิงชุดสแกนจริง: ใหญ่สุด 0.33 MB ทุกใบ 1 หน้า) | `api.max_upload_mb` | 2026-12-12 |
| TTL 30 นาที | `api.ttl_seconds: 1800` | 2026-12-12 |
| สกัดแบบ hybrid | `api.extractor: hybrid` | 2026-12-12 |
| PDF ไม่เกิน 1 หน้า (แทนการตอบรายการ `ExtractionResult` ต่อหน้า) | `api.max_pages: 1` | 2026-12-16 |
| ไม่ทำ RQ ตอนนี้ | — | 2026-12-12 |

## สถานะรายการ

| รายการ | สถานะ |
|---|---|
| slice 1–10 (health, upload/422, task status, worker, runner, timeout, TTL, ทีละงาน) | ทำแล้ว (slice 8 และ 10 ผ่านตั้งแต่แรก ไม่ใช่ red จริง) |
| kill process tree เมื่อ timeout (`psutil`) | ทำแล้ว red จริง |
| runner เรียก `sections` จริง + ลบข้อมูลของงานใต้ `data/` | ทำแล้ว |
| response model (`ExtractionResult` ใน OpenAPI) | ทำแล้ว ไม่ใช้ `exclude_none` เพราะลบ null ใน `data` ด้วย |
| จำกัดขนาดไฟล์ (413) | ทำแล้ว อ่านเป็นก้อน 64 KiB (`CHUNK_BYTES`) แต่ Starlette พัก body ไว้ก่อนถึง handler จึงกันหน่วยความจำของ handler ไม่ใช่การรับข้อมูล |
| จำกัดจำนวนหน้า PDF (422 เมื่อเกิน `api.max_pages` หรือเปิด PDF ไม่ได้) | ทำแล้ว (commit `ee4f29a`) |
| ตัวกวาด TTL (thread เรียก `expire()`) และลบไฟล์ temp | ทำแล้ว ช่วงกวาด = TTL จึงงานที่จบแล้วอยู่ได้นานสุดราว 2 เท่าของ TTL |
| ล้างซากตอนเริ่ม service (`sweep_orphan_datasets`: temp root ตั้งต้น, dataset ที่ชื่อเป็น 32 ตัวฐานสิบหก) | ทำแล้ว ล้างเฉพาะ root ตั้งต้น ไม่ล้าง root ที่ส่งเข้ามาเอง |
| engine | ใช้ `openthai` เสมอ ผู้ใช้เลือกไม่ให้เลือก engine ทาง HTTP (2026-12-12; เคยทำเป็นช่อง `engine` แล้วถอดออก) เปลี่ยนค่าตั้งต้นของ service ได้ที่ `create_cli_app(engine=…)` · ส่ง `--config` ให้ CLI ได้ (`config_path`) |
| `python -m fin_extractor.api [--port N] [--config PATH]` | ทำแล้ว ผูก `127.0.0.1` เป็นค่าตั้งต้น ตั้ง env `FIN_API_HOST` เป็น IP อื่นได้ (ค่าไม่ใช่ IP = หยุด) ดู [18](18-roadmap-gap-plan.md) งาน B |
| สกัดแบบ hybrid (rules นำ + LLM `qwen2.5:3b` ผ่าน Ollama) | ทำแล้ว: `sections --llm hybrid`, `make_cli_runner(extractor=…)`, `api.extractor: hybrid` (ตั้ง `rules` เพื่อปิด) ผลอ่านจาก `…/regions-luma/hybrid/` · Ollama ไม่ขึ้น = ตกกลับเป็นผล rules (งานยัง `done`) |
| บอกในผลว่า LLM ล่ม (`engine` ลงท้าย `+llm-failed:<โมเดล>` ต่อหน้า; `status`/`review`/`checks`/schema ไม่เปลี่ยน) | ทำแล้ว `tests/test_llm_failed_engine.py` (4 เทสต์; สองเทสต์ผ่านตั้งแต่แรก พิสูจน์ด้วย mutation) |
| `POST /extract?wait=true` (เฉพาะ `create_app` แบบเปล่า) รอจนงานจบแล้วตอบ body แบบ `GET /tasks/{id}` (200 ทั้ง done/failed) | ทำแล้ว ใช้ `await asyncio.sleep(WAIT_POLL_S)` (0.05 วินาที) + `store.get()` ไม่บล็อก event loop (เทสต์พิสูจน์ด้วย mutation `time.sleep`) · ไม่มี timeout เพิ่ม |
| service จริง (`create_cli_app`) รอผลเสมอ: `create_app(always_wait=True)` ไม่มีพารามิเตอร์ `wait` ตอบ 200 + `TaskStatus` (done/failed) | ทำแล้ว ผู้ใช้เลือกเมื่อ 2026-12-12 · integration test เป็น POST เดียวจำกัดเวลาด้วย thread |
| ทดสอบหลาย thread | ทำแล้ว ไม่พบความล้มเหลวจริง จึงไม่ได้เพิ่ม lock |
| ทดสอบ integration จริงบน `BITKUB-001.jpg` (`FIN_API_INTEGRATION=1`, ติดป้าย `slow`) | ผ่านเมื่อ 2026-12-12: `done` ใน ~52 วินาที ไม่มี dataset ค้างใต้ `data/` (ไม่ได้รันซ้ำหลังเพิ่มกรอบเลขใน flow หลักและ decision engine) |
| RQ + Redis (slice 11–12) | ไม่ทำตอนนี้ (ผู้ใช้เลือก) |

ข้อจำกัดที่ยังมี: สถานะงานอยู่ในหน่วยความจำ restart แล้วหาย (RQ จะแก้) · service ตัวเดียวต่อเครื่อง (หลาย instance จะล้างไฟล์ของกันและกัน) · ไม่มี login (จึงผูก `127.0.0.1` เป็นค่าตั้งต้น และ compose map พอร์ตเฉพาะ `127.0.0.1`) · ค่ารอใน integration test (`MARGIN_S` = 30 วินาที) เป็นค่าประมาณของผู้เขียนเทสต์ ไม่ได้วัด
