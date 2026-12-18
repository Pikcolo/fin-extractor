# แผน: กันเอกสารและ schema ที่เผยแพร่ล้าหลังเวอร์ชันใน `schema.py`

> **สถานะ (branch `feature/project-skill-workflow` 2026-12-18):** งานทดลองใช้ skill `feature-workflow` (`.claude/skills/feature-workflow/SKILL.md`) กับงานเล็ก ผลท้ายเอกสาร

## ที่มา

- `src/fin_extractor/schema.py` ประกาศ `SCHEMA_VERSION = "4.2"` เป็นแหล่งจริง
- `schemas/invoice.schema.json` สร้างจาก `ExtractionResult.model_json_schema()` (`fin-extractor schema`) แต่ไม่มีเทสต์เทียบทั้งไฟล์ว่าตรงกับโค้ดปัจจุบัน ถ้าแก้โมเดลแล้วลืม export ไฟล์จะเก่าเงียบ ๆ (มีเทสต์แค่ `test_published_json_schema_lists_every_amount_key` ตรวจเฉพาะคีย์ยอดเงิน)
- `README.md` บรรทัดที่ 4 บอก "schema 4.0" ทั้งที่โค้ดเป็น 4.2

## หลักการ

- ไม่เปลี่ยนพฤติกรรมของ pipeline / API / รูปแบบ JSON ใด ๆ แตะเฉพาะเทสต์และข้อความเอกสาร
- เทียบกับโค้ดตรง ๆ ไม่ฮาร์ดโค้ดเลขเวอร์ชันซ้ำในเทสต์ (จะได้ไม่ต้องแก้สองที่ตอนขึ้นเวอร์ชัน)

## TDD slice

1. **schema ที่เผยแพร่ตรงกับโค้ด** · seam: ไฟล์ `schemas/invoice.schema.json` เทียบกับ `ExtractionResult.model_json_schema()` · เทสต์ใน `tests/test_field_registry.py` · ข้อควรระวัง: ถ้าไฟล์ปัจจุบันไม่ตรงอยู่แล้ว ให้ export ใหม่ด้วย `fin-extractor schema` แล้วรายงาน diff
2. **README อ้างเวอร์ชัน schema ปัจจุบัน** · seam: ข้อความบรรทัดแนะนำ schema ใน `README.md` มีสตริง `schema {SCHEMA_VERSION}` · เทสต์ใน `tests/test_field_registry.py` · แก้ `README.md` บรรทัด 4 ให้เป็นเวอร์ชันปัจจุบัน (บรรทัด 153 "review (schema 4.0)" หมายถึงเวอร์ชันที่เริ่มมี `review` ไม่แก้)

## ไม่อยู่ในรอบนี้

- สร้างไฟล์ schema ใหม่อัตโนมัติตอน commit (hook) · เทียบ `docs/05-validation-output.md` กับโค้ด (ตรวจด้วยมือในรอบ docs ก่อนหน้า)

## ผล (2026-12-18)

- slice 1: เทสต์ผ่านทันทีตั้งแต่ครั้งแรก เพราะ `schemas/invoice.schema.json` ตรงกับโค้ดอยู่แล้ว (ไม่มี diff) เทสต์นี้จึงเป็นตัวกันถดถอย ไม่ได้พิสูจน์ว่าเคยล้ม
- slice 2: ล้มด้วยเหตุผลที่ถูก (README บรรทัด 4 เขียน 4.0) แก้เป็น 4.2 แล้วผ่าน
- เทสต์ทั้งชุด 760 ผ่าน 1 ข้าม · `ruff check` บนไฟล์เทสต์พบ I001 (import เรียงไม่ตรง) ซึ่งมีอยู่ก่อนแล้วก่อนแก้ ไม่ได้แก้ในรอบนี้
- **ยังไม่ได้ตรวจ:** เทสต์ slice 1 ล้มจริงเมื่อโมเดลเปลี่ยนโดยไม่ export ใหม่ (ไม่ได้ลองทำให้ล้ม)
