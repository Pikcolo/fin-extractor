# UI รีวิวเอกสาร (Flask + MongoDB + Redis + Tailwind) — `ui/`

เฟส 4 ของโจทย์ (Integration Layer + Human-in-the-loop): นักบัญชีอัปโหลดเอกสาร → เห็นผลสกัดเป็นฟอร์ม → ฟิลด์ที่ confidence ต่ำถูกไฮไลต์และเรียงขึ้นก่อน → แก้/อนุมัติ → ลง ledger → ส่งออก Excel
รายละเอียดการรัน ตัวแปร env แผนภาพ flow และหน้าทั้งหมดอยู่ที่ [ui/README.md](../ui/README.md) · ตรวจกับโค้ดบน branch `feature/decision-engine-ui` เมื่อ 2026-12-17

> แผน decision engine เขียนไว้ว่า "ไม่ทำ UI human-in-the-loop ในรอบนี้" ผู้ใช้สั่งให้ทำ UI ในรอบนี้จึงทำไว้ที่นี่ (ยังเป็นต้นแบบ: ไม่มีระบบล็อกอิน)

## ที่ต่อกับระบบเดิม

- เรียก `POST /api/v1/ocr/extract` ของ FastAPI (`ui/app/api_client.py`; service รอจนงานจบ ได้ถึง `api.timeout_s` = 120 วินาที ฝั่ง UI ตั้ง `API_TIMEOUT_S` = 150) จึงทำผ่านคิว Redis/RQ (หรือ thread pool เมื่อไม่ตั้ง `REDIS_URL`) ไม่ block คำขอของเว็บ
- ใช้บล็อก `decision` (schema 4.2, [16](16-decision-engine.md)) ร่วมกับ `review`: สีของฟิลด์ = ค่าที่ **เข้มกว่า** ของสองแหล่ง (แดง low/conflict/missing · เหลือง medium/unverified · เขียว high/verified · เทา not_applicable) ป้ายสีมีไอคอนและข้อความกำกับ ไม่พึ่งสีอย่างเดียว ผลเก่าที่ไม่มี `decision` ยังแสดงได้ (ใช้ `review` อย่างเดียว)
- แต่ละฟิลด์มีส่วน "ทำไมได้ระดับนี้" แสดงสัญญาณของ decision (`field_rules`, `cross_rules`, `rule_llm`, `ocr_agree`) เป็นข้อความภาษาไทยพร้อมชื่อกฎ (`ui/app/review.py → SIGNAL_TEXT`, `explain_signals`)
- `suggested_value` แสดงเป็นปุ่ม "ใช้ค่าที่แนะนำ" ซึ่งเติมค่าลงช่องเท่านั้น ไม่ apply เอง
- หน้า `/how-it-works` (`templates/how.html`) อธิบาย flow ทั้งระบบและที่มาของระดับความมั่นใจ (เนื้อหาอิงเอกสาร 16) มีลิงก์จากเมนู หน้าแรก หน้ารีวิว และหน้าสถิติ
- Mongo เก็บ `documents` (งาน+ผลดิบ), `ledger` (ค่าที่อนุมัติแล้ว แก้ไม่ได้), `edits` (บันทึกการแก้รายฟิลด์ พร้อมระดับ confidence ตอนนั้น)
- ส่งออก ledger เป็น Excel: `GET /ledger.xlsx` (ทั้งหมด) และ `GET /ledger/<doc_id>/export.xlsx` (รายเอกสาร) · ชีต "เอกสาร" หนึ่งแถวต่อหน้า + ชีต "สินค้า" หนึ่งแถวต่อรายการ · ยอดเงิน/จำนวนเป็นเลขจริง เลขภาษีและเลขที่เอกสารเป็นข้อความ ข้อความที่ขึ้นต้นด้วย `= + - @` ไม่ถูกตีเป็นสูตร (`ui/app/export.py`, ต้องใช้ openpyxl, เทสต์ `ui/tests/test_export.py`)
- `/stats` คิดอัตราการแก้ต่อระดับ confidence และต่อระดับ review จาก `edits` = ข้อมูลสำหรับ calibrate/reliability ในอนาคต (ยังไม่ตั้ง threshold ใด ๆ; `STATS_MIN_N` ไม่มีค่าตั้งต้น)
- หน้าตา: ฟอนต์ IBM Plex Sans Thai / IBM Plex Mono จาก Google Fonts, ธีมสี brand ของ Tailwind, หน้า progress แสดงรายการขั้นตอนการประมวลผล

## ข้อจำกัด

ไม่มี auth (`approved_by` มาจากชื่อที่กรอก/header `X-User`) · Tailwind และฟอนต์โหลดจาก CDN ต้องมีอินเทอร์เน็ต · compose ชุดตั้งต้นไม่รวม FastAPI/OCR (มีโปรไฟล์ `ocr` แยก: `api` + `ollama` ยังไม่เคย build จริง) · ยังไม่ได้ทดสอบกับ Mongo/Redis จริง (เทสต์ใช้ mongomock/fakeredis) · ฟอร์มยังไม่ตรวจฟิลด์บังคับของแถวที่ผู้ใช้เพิ่มเอง
