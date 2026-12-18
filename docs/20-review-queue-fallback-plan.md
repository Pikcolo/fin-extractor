# แผน: คิวรอตรวจสำหรับระบบภายนอก · fallback ของ OCR engine · ตัวรับ webhook จำลอง

> **สถานะ (branch `feature/project-skill-workflow` 2026-12-18):** งาน 1–3 ทำครบ slice 1–12 เทสต์ทั้งชุด 786 ผ่าน 1 ข้าม (baseline 762) · `schemas/invoice.schema.json` ไม่เปลี่ยน · ruff ของโปรเจกต์ไม่มี config และมีรายการเดิม 345 รายการอยู่ก่อนแล้ว (ไฟล์ใหม่ไม่เพิ่ม) · งาน 4 ลงโค้ดแล้ว (ปิดเป็นค่าตั้งต้น) · ยังไม่ commit · **ยังไม่ได้ตรวจ:** ทุกอย่างกับ OCR/GPU จริง (รวมว่า reread ช่วยจริงไหม) · การต่อ reread ใน `read_dataset` (ไม่มีเทสต์ครอบ) · fallback กับ engine จริง (เทสต์ใช้ child ปลอม) · `mock_consumer.py` เปิดพอร์ตรับ webhook จริง (เทสต์ถึงแค่ `handle_delivery`) · endpoint คิวกับ `create_cli_app` จริง

ที่มา: feedback ของผู้ใช้ (2026-12-18) เทียบกับโค้ด ผลตรวจที่ทำให้ขอบเขตแคบลง:
- ค่า LLM ที่ไม่พบในข้อความ OCR ถูกปัดตกอยู่แล้ว (`extraction/hybrid.py` `field_grounding`) → ไม่ทำเพิ่ม
- UI (`ui/`) มี `documents`/`ledger`/`edits` และ `/stats` อยู่แล้ว → **ไม่สร้างที่เก็บรีวิวชุดที่สอง** ช่องว่างคือฝั่ง FastAPI ไม่มีทางให้ระบบภายนอกดึงรายการที่ต้องตรวจ
- ไม่มี failover ระหว่าง engine OCR (`--engine` เลือกตัวเดียว)

## หลักการ (พฤติกรรมเดิมที่ไม่แตะ)

- ค่าตั้งต้นของทุกฟีเจอร์ใหม่ = ปิด/ว่าง ผลลัพธ์เดิมเหมือนเดิมทุกไบต์
- ไม่แก้ `schemas/invoice.schema.json` / `SCHEMA_VERSION` (engine ที่ใช้จริงอยู่ใน `ExtractionResult.engine` เดิมอยู่แล้ว)
- ไม่เดาตัวเลข: ลำดับ fallback เป็น config ที่ผู้ใช้กำหนด ไม่มีค่าตั้งต้น
- คิวรอตรวจอยู่ในหน่วยความจำของ `TaskStore` (หายเมื่อรีสตาร์ท + หมดอายุตาม `ttl_seconds`) **ข้อจำกัดที่รู้และยอมรับรอบนี้** ไม่เพิ่มฐานข้อมูล

## งาน 1: คิวรอตรวจ (`GET /api/v1/ocr/review-queue`)

หน้าที่ละหนึ่งรายการ: งานที่ `done` และหน้าที่มี `decision.needs_review` ไม่ว่าง · ถ้าไม่มีบล็อก `decision` (โหมด off/ผลเก่า) ใช้ `review` ระดับ `conflict`/`missing` แทน · แต่ละรายการ: `task_id`, `page`, `source_file`, `status`, `document_confidence` (ถ้ามี), `fields[]` = `{key, confidence?, level?, reason, suggested_value?}` · เรียงตามลำดับที่งานเข้า store

TDD slice (seam = HTTP ผ่าน `TestClient` + runner ปลอม):
1. งานที่ไม่มีอะไรต้องตรวจ → รายการว่าง · งาน queued/running/failed ไม่ปรากฏ
2. หน้าที่ `decision.needs_review` ไม่ว่าง → ปรากฏพร้อมเหตุผลและ `suggested_value`
3. ไม่มี `decision` → ตก fallback ไปใช้ `review` conflict/missing
4. หลายงาน/หลายหน้า → เรียงตามลำดับเข้า store · งานหมดอายุ (`expire`) หายจากคิว

## งาน 2: ตัวรับ webhook จำลอง

- `api/webhook.py`: `verify_signature(secret, body, header) -> bool` (เทียบแบบ constant-time) ใช้ได้ทั้งผู้รับจริงและตัวจำลอง
- `scripts/demo/mock_consumer.py`: เซิร์ฟเวอร์เล็ก (stdlib) รับ POST ตรวจลายเซ็น ตรวจ body ด้วย `TaskStatus` แล้วพิมพ์รายการที่ต้องตรวจ · ยังไม่ส่งการแก้กลับ (ที่เก็บการแก้คือ UI `edits` อยู่แล้ว)

TDD slice: (5) `verify_signature` รับค่าที่ `sign` สร้าง ปฏิเสธ body/secret/header ผิดรูป (6) ฟังก์ชัน `handle_delivery` ของสคริปต์: ลายเซ็นผิด → ปฏิเสธ · ผ่าน → คืนรายการที่ต้องตรวจ

## งาน 3: fallback ของ engine (`SubprocessRunner`)

ออกแบบ:
- config `api.engine_fallback: []` (ว่าง = ปิด) = ลำดับ engine ที่ลองต่อเมื่อ engine แรก **ล้มทั้งงาน** (child ออกด้วย error / timeout) ไม่สลับรายส่วนในเอกสารเดียว (ที่มา `chunks.json` ต้องมาจาก engine เดียว)
- path ผลลัพธ์/cleanup ผูกกับชื่อ engine ที่รันจริงอยู่แล้ว (`collect(out_dir, engine)`) ผลของ engine สำรองจึงไม่ไปอยู่ใต้โฟลเดอร์ engine แรก
- engine ที่ใช้จริงอยู่ใน `results[].engine` เดิม · เพิ่ม `task["engine_used"]` ไม่ทำ (ไม่แตะ `TaskStatus`)
- **timeout_s นับต่อครั้งที่ลอง** เวลารวมสูงสุด = timeout × จำนวน engine ที่ลอง (ตัวเลขรวมไม่ใช่ค่าที่ผู้ใช้เคยเลือก ต้องบอกผู้ใช้)
- ไม่ลองซ้ำ engine เดิม และไม่ fallback เมื่อ child สำเร็จแต่ผลว่าง

TDD slice: (7) engine แรกล้ม → engine ที่สองถูกเรียกและผลมาจากตัวที่สอง (8) engine แรกสำเร็จ → ไม่เรียกตัวที่สอง (9) ทุกตัวล้ม → RuntimeError ข้อความรวมทุกความพยายาม (10) fallback ว่าง = พฤติกรรมเดิม (11) cleanup ถูกเรียกต่อ engine ที่ลอง (12) `make_cli_runner` อ่าน `api.engine_fallback` และปฏิเสธชื่อ engine ที่ไม่รู้จัก

## งาน 4: อ่านซ้ำท่อนที่เลขภาษีไม่ผ่าน checksum (ทำแล้ว ปิดเป็นค่าตั้งต้น)

โค้ด: `sections/reread.py` (ต่อใน `sections/read.py` หลัง `reader.recognize`) · config `reread:` · เทสต์ `tests/test_sections_reread.py`

- ตัวกระตุ้น: ท่อนมีเลข 13 หลักที่ checksum ไม่ผ่าน (ท่อนที่ไม่มีเลข/เลขผ่านอยู่แล้ว ไม่เรียก OCR ซ้ำ)
- ตัวแปรของภาพ ไม่มีตัวเลขใหม่: `upscale` ไปที่ `preprocessing.min_long_side` (ข้ามถ้าภาพใหญ่พอแล้ว) · `clahe` ด้วยค่าตั้งต้นที่มีอยู่ของ `enhance.clahe`
- รับค่าใหม่เมื่อ **ผ่าน checksum และทุกตัวแปรที่ได้ค่าที่ผ่านต่างก็ได้ค่าเดียวกัน** (ขัดกัน = คงเดิม) จับคู่เลขตามลำดับเมื่อจำนวนเลขในท่อนเท่ากันเท่านั้น แก้เฉพาะช่วงที่เป็นเลขภาษีในข้อความ (เขียนทับด้วยเลข 13 หลักล้วน ตัวคั่น `-`/ช่องว่างและเลขไทยในช่วงนั้นหายไป)
- เก็บ `reread` ไว้ในท่อนที่เข้าตัวกระตุ้นเสมอ ส่วน `text_original` เก็บเมื่อรับค่าใหม่เท่านั้น (ไม่รับ = `text` ไม่เปลี่ยน) · `reread` มี (`trigger`, `tried`, `accepted`, `changes[{from,to,variants}]`, `errors`) ไว้ในท่อนเสมอ
- **ข้อจำกัดที่รู้ (วัดไว้แล้วใน `validation/tax_id.py`):** สายเลขสุ่มผ่าน checksum ≈10% และหลักที่ 3 ตรวจไม่ได้เลย การรับค่าจึงยังพลาดได้ จึงปิดไว้ก่อน และตัวชี้วัดที่ต้องดูตอนวัดจริงคือ "รับค่าใหม่แล้วผิด" ต้องเป็นศูนย์ (เทียบเฉลย/ค่าที่นักบัญชีแก้)
- ผล OCR ที่ครบแล้วถูกข้ามโดย `_is_done` (ไม่ดู config `reread`) เปิดแล้วต้องใช้ `--redo` ถึงจะอ่านซ้ำไฟล์เดิม
- **ยังไม่ได้วัดบนสแกนจริง** (ต้องรัน OCR บน GPU เปิดด้วย `reread.enabled: true` แล้วรันทีละชุดเล็ก ๆ) · เทสต์ถึงระดับ `reread_tax_ids` ด้วยตัวอ่านปลอม การต่อใน `read_dataset` ตรวจด้วยการอ่านเท่านั้น ยังไม่มีเทสต์ครอบ

## ไม่อยู่ในรอบนี้

ที่เก็บคิวแบบถาวร · ส่งการแก้กลับเข้า service · ท่อนที่ไม่ใช่เลขภาษี (ยังไม่มีตัวตรวจอิสระระดับท่อนอย่างอื่น) · ผลวัดจริงทั้งหมด
