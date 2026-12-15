# UI รีวิวเอกสาร (Flask + MongoDB + Redis + Tailwind) — `ui/`

เฟส 4 ของโจทย์ (Integration Layer + Human-in-the-loop): นักบัญชีอัปโหลดเอกสาร → เห็นผลสกัดเป็นฟอร์ม → ฟิลด์ที่ confidence ต่ำถูกไฮไลต์ → แก้/อนุมัติ → ลง ledger
รายละเอียดการรัน ตัวแปร env แผนภาพ flow และหน้าทั้งหมดอยู่ที่ [ui/README.md](../ui/README.md)

> แผน decision engine เขียนไว้ว่า "ไม่ทำ UI human-in-the-loop ในรอบนี้" ผู้ใช้สั่งให้ทำ UI ในรอบนี้จึงทำไว้ที่นี่ (ยังเป็นต้นแบบ: ไม่มีระบบล็อกอิน)

## ที่ต่อกับระบบเดิม

- เรียก `POST /api/v1/ocr/extract` ของ FastAPI (service รอจนงานจบ ได้ ~120 วินาที) จึงทำผ่านคิว Redis/RQ ไม่ block คำขอของเว็บ
- ใช้บล็อก `decision` (schema 4.2, [16](16-decision-engine.md)) ร่วมกับ `review`: สีของฟิลด์ = ค่าที่ **เข้มกว่า** ของสองแหล่ง (แดง low/conflict/missing · เหลือง medium/unverified · เขียว high/verified) ผลเก่าที่ไม่มี `decision` ยังแสดงได้
- `suggested_value` แสดงเป็นปุ่ม "ใช้ค่าที่แนะนำ" ไม่เติมเอง
- Mongo เก็บ `documents` (งาน+ผลดิบ), `ledger` (ค่าที่อนุมัติแล้ว แก้ไม่ได้), `edits` (บันทึกการแก้รายฟิลด์ พร้อมระดับ confidence ตอนนั้น)
- ส่งออก ledger เป็น Excel: `GET /ledger.xlsx` (ทั้งหมด) และ `GET /ledger/<doc_id>/export.xlsx` (รายเอกสาร) · ชีต "เอกสาร" หนึ่งแถวต่อหน้า + ชีต "สินค้า" หนึ่งแถวต่อรายการ · ยอดเงิน/จำนวนเป็นเลขจริง เลขภาษีและเลขที่เอกสารเป็นข้อความ (`ui/app/export.py`, ต้องใช้ openpyxl)
- `/stats` คิดอัตราการแก้ต่อระดับ confidence จาก `edits` = ข้อมูลสำหรับ calibrate/reliability ในอนาคต (ยังไม่ตั้ง threshold ใด ๆ)

## ข้อจำกัด

ไม่มี auth (`approved_by` มาจากชื่อที่กรอก/header `X-User`) · Tailwind โหลดจาก CDN ต้องมีอินเทอร์เน็ต · compose ชุดตั้งต้นไม่รวม FastAPI/OCR (มีโปรไฟล์ `ocr` แยก ยังไม่เคย build จริง) · ยังไม่ได้ทดสอบกับ Mongo/Redis จริง (เทสต์ใช้ mongomock/fakeredis) · ฟอร์มยังไม่ตรวจฟิลด์บังคับของแถวที่ผู้ใช้เพิ่มเอง
