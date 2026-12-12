# แผน TDD: FastAPI service (เฟส 3)

> สถานะ: ดู "สถานะ" ท้ายไฟล์ seams และการเลือกคิวงานผ่านการยืนยันของผู้ใช้แล้ว (branch `feature/fastapi-service`)

## เป้าหมาย

ห่อ flow หลัก (`python -m fin_extractor sections …`) เป็น service ที่รับไฟล์ ตอบ `task_id` ทันที แล้วให้ถามสถานะ/รับผลเป็น `ExtractionResult`
OCR ใช้ 10–30 วินาทีต่อหน้า ([10-project-status-and-plan.md](10-project-status-and-plan.md) §2 เฟส 1) จึงเป็น async

| endpoint | หน้าที่ |
|---|---|
| `POST /api/v1/ocr/extract` | รับไฟล์ → 202 + `task_id` |
| `GET /api/v1/ocr/tasks/{task_id}` | สถานะ `queued` / `running` / `done` / `failed` + ผล |
| `GET /health` | ตรวจว่า service ทำงาน |

## การตัดสินใจ

- **คิวในโปรเซส + subprocess ก่อน** ทำทีละงาน (เครื่องเดียว GPU เดียว) แล้วเพิ่ม RQ + Redis เป็น adapter ที่ seam B (slice 11–12) โดยไม่แตะ API ประโยชน์ของ RQ คือสถานะไม่หายเมื่อ restart และแยก worker ออกจาก API ไม่ใช่ความเร็ว
- **Runner เรียก CLI เป็น subprocess** (`cmd_sections` แยก process อยู่แล้ว) จึงไม่ต้องแก้ปัญหา Paddle กับ torch อยู่ process เดียวกันไม่ได้ใหม่
- **ไฟล์ชั่วคราว** อยู่ใต้ชุดข้อมูลชื่อ `task_id` และถูกลบเมื่อเกิน TTL (ไฟล์เอกสารการเงิน ไม่เก็บถาวร)

## Seams ที่เทสต์

| Seam | เทสต์ผ่าน | จับอะไรได้ |
|---|---|---|
| A. HTTP | `TestClient` + runner ปลอม | รูป request/response, 202/404/422, สถานะงาน |
| B. TaskStore | `submit` / `get` / `expire` + clock ปลอม | วงจรสถานะ, ลบไฟล์เมื่อหมดอายุ, ทำทีละงาน |
| C. Runner | คำสั่ง subprocess ปลอม (`python -c`) | แยก process จริง, ล้ม/timeout → `failed`, อ่าน JSON ผล |
| D. integration (ไม่บังคับ) | CLI จริง บนชุดสังเคราะห์ 1 ใบ ติดป้าย `slow` | ต่อกันครบ ไม่รันเริ่มต้น (ใช้ GPU) |

ไม่เทสต์ภายในของ OCR/สกัด (มีเทสต์ของตัวเองแล้ว) และไม่ mock โมดูลภายในของ `fin_extractor`

## Slices (หนึ่งเทสต์ → หนึ่งโค้ด ตามลำดับ)

1. `GET /health` → 200 `{"status":"ok"}` (tracer bullet)
2. `POST /extract` ไฟล์ถูกต้อง → 202 + `task_id`
3. ชนิดไฟล์ไม่รองรับหรือไฟล์ว่าง → 422
4. `GET /tasks/{id}` ที่ไม่มี → 404
5. งานใหม่ → `queued`; runner ปลอมคืนผล → `done` + ผลตรง schema `ExtractionResult`
6. runner ล้ม → `failed` + ข้อความ error (ไม่หลุด stack trace)
7. Runner จริง: subprocess `sections` ต่อไฟล์ ผ่านคำสั่งปลอม อ่านผลจาก `05_extract/<task_id>/…`
8. เกินเวลา → kill process → `failed`
9. TTL: เสร็จแล้วเกินเวลา → ลบไฟล์และผล (clock ปลอม)
10. ส่ง 2 งานติดกัน → งานที่ 2 ยัง `queued` จนงานแรกจบ

### ช่วงที่สอง: RQ + Redis (ทำหลัง slice 1–10 ผ่าน)

11. `RqTaskStore` ผ่านชุดเทสต์ seam B เดิมทั้งชุด (ใช้ `fakeredis` ไม่ต้องมี Redis จริง)
12. งานที่เข้าคิวแล้วยังอยู่หลัง restart ฝั่ง API (สถานะอ่านจาก Redis ไม่ใช่หน่วยความจำ)

ข้อควรตรวจก่อนเริ่ม: RQ ไม่รองรับ Windows โดยตรง (ใช้ `os.fork`) ต้องรัน worker ใน WSL/Docker หรือใช้ `SimpleWorker` (ไม่บังคับ timeout แต่ Runner มี timeout ของ subprocess เองอยู่แล้ว) ต้องเปิดเอกสาร RQ รุ่นปัจจุบันยืนยันก่อนตัดสินใจ

Refactor ไม่อยู่ในลูป ทำที่ขั้น review

## การแบ่งงานให้ sub-agent (ลด token)

| งาน | โมเดล |
|---|---|
| ตัดสินใจ seam, review ทุก slice | Opus 5.5 (orchestrator ผู้ใช้สลับด้วย `/model`) |
| เขียนเทสต์และโค้ด slice 5–10 | sonnet |
| scaffold แพ็กเกจ, เพิ่ม dependency (`fastapi`, `uvicorn`, `python-multipart`) ใน `pyproject.toml`, slice 1–4, เอกสาร | haiku |

## Dependency ที่จะเพิ่ม (extra `api`)

`fastapi`, `uvicorn`, `python-multipart` (รับไฟล์อัปโหลด) และ `httpx` สำหรับ `TestClient` (มีใน extra `vlm` แล้ว) — ยังไม่ pin รุ่น ต้องเลือกรุ่นตอนติดตั้งจริง

## ยังไม่ตัดสิน

- ขนาดไฟล์สูงสุด และ TTL เป็นกี่นาที (ต้องมีที่มา ไม่เดา) — ถามผู้ใช้ตอนถึง slice 2 และ 9
- รับหลายหน้า (PDF หลายหน้า) ตอบเป็นรายการ `ExtractionResult` ต่อหน้า — ตัดสินตอน slice 5

## สถานะ (2026-12-12)

ค่าที่ผู้ใช้เลือก: timeout 120 วินาที (2026-12-10), ขนาดไฟล์สูงสุด 10 MB และ TTL 30 นาที (2026-12-12) อยู่ใน `configs/default.yaml` หัวข้อ `api:` ตัวเลือกขนาดไฟล์อิงชุดสแกนจริง (ใหญ่สุด 0.33 MB ทุกใบ 1 หน้า) ผู้ใช้เลือก **ไม่ทำ RQ ตอนนี้**

| รายการ | สถานะ |
|---|---|
| slice 1–10 (health, upload/422, task status, worker, runner, timeout, TTL, ทีละงาน) | ทำแล้ว (slice 8 และ 10 ผ่านตั้งแต่แรก ไม่ใช่ red จริง) |
| kill process tree เมื่อ timeout (`psutil`) | ทำแล้ว red จริง |
| runner เรียก `sections` จริง + ลบข้อมูลของงานใต้ `data/` | ทำแล้ว |
| response model (`ExtractionResult` ใน OpenAPI) | ทำแล้ว ไม่ใช้ `exclude_none` เพราะลบ null ใน `data` ด้วย |
| จำกัดขนาดไฟล์ (413) | ทำแล้ว อ่านเป็นก้อน 64 KiB แต่ Starlette พัก body ไว้ก่อนถึง handler จึงกันหน่วยความจำของ handler ไม่ใช่การรับข้อมูล |
| ตัวกวาด TTL (thread เรียก `expire()`) และลบไฟล์ temp | ทำแล้ว ช่วงกวาด = TTL จึงงานที่จบแล้วอยู่ได้นานสุดราว 2 เท่าของ TTL |
| ล้างซากตอนเริ่ม service (temp root ตั้งต้น, dataset ที่ชื่อเป็น 32 ตัวฐานสิบหก) | ทำแล้ว ล้างเฉพาะ root ตั้งต้น ไม่ล้าง root ที่ส่งเข้ามาเอง |
| engine | ใช้ `openthai` เสมอ ผู้ใช้เลือกไม่ให้เลือก engine ทาง HTTP (2026-12-12; เคยทำเป็นช่อง `engine` แล้วถอดออก) เปลี่ยนค่าตั้งต้นของ service ได้ที่ `create_cli_app(engine=…)` · ส่ง `--config` ให้ CLI ได้ (`config_path`) |
| `python -m fin_extractor.api [--port N] [--config PATH]` | ทำแล้ว ฟังที่ 127.0.0.1 เท่านั้น |
| สกัดแบบ hybrid (rules นำ + LLM `qwen2.5:3b` ผ่าน Ollama) | ทำแล้ว ผู้ใช้เลือกเมื่อ 2026-12-12: `sections --llm`, `make_cli_runner(extractor=…)`, `api.extractor: hybrid` ใน config (ตั้ง `rules` เพื่อปิด) ผลอ่านจาก `…/regions-luma/hybrid/` · Ollama ไม่ขึ้น = ตกกลับเป็นผล rules (งานยัง `done`) |
| บอกในผลว่า LLM ล่ม (`engine` ลงท้าย `+llm-failed:<โมเดล>` ต่อหน้า; `status`/`review`/`checks`/schema ไม่เปลี่ยน) | ทำแล้ว `tests/test_llm_failed_engine.py` (4 เทสต์; สองเทสต์ผ่านตั้งแต่แรก พิสูจน์ด้วย mutation) |
| `POST /extract?wait=true` รอจนงานจบแล้วตอบ body แบบ `GET /tasks/{id}` (200 ทั้ง done/failed) | ทำแล้ว ใช้ `await asyncio.sleep(0.05)` + `store.get()` ไม่บล็อก event loop (เทสต์พิสูจน์ด้วย mutation `time.sleep`) · ไม่มี timeout เพิ่ม · slice ตรวจ default 202, 422/413 ผ่านตั้งแต่แรก พิสูจน์ด้วย mutation |
| service จริง (`create_cli_app`) รอผลเสมอ: `create_app(always_wait=True)` ไม่มีพารามิเตอร์ `wait` ตอบ 200 + `TaskStatus` (done/failed) เสมอ | ทำแล้ว ผู้ใช้เลือกเมื่อ 2026-12-12 · `create_app` ปกติ (`always_wait=False`) ยังมี `wait` และ 202 เหมือนเดิม · เทสต์ `create_cli_app` เดิมที่คาด 202 + โพลถูกแก้ให้คาด 200 ที่ POST · integration test (ข้ามเป็นค่าตั้งต้น) แก้เป็น POST เดียวจำกัดเวลาด้วย thread |
| ทดสอบหลาย thread | ทำแล้ว ไม่พบความล้มเหลวจริง จึงไม่ได้เพิ่ม lock |
| ทดสอบ integration จริงบน `BITKUB-001.jpg` (`FIN_API_INTEGRATION=1`, ติดป้าย `slow`) | ผ่าน: `done` ใน ~52 วินาที ไม่มี dataset ค้างใต้ `data/` |
| RQ + Redis (slice 11–12) | ไม่ทำตอนนี้ (ผู้ใช้เลือก) |

ข้อจำกัดที่ยังมี: สถานะงานอยู่ในหน่วยความจำ restart แล้วหาย (RQ จะแก้) · service ตัวเดียวต่อเครื่อง (หลาย instance จะล้างไฟล์ของกันและกัน) · ไม่มี login (จึงฟังเฉพาะ 127.0.0.1) · ค่ารอใน integration test (`MARGIN_S` = 30 วินาที) เป็นค่าประมาณของผู้เขียนเทสต์ ไม่ได้วัด
