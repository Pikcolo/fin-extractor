# ขั้นที่ 5 (ต่อ): Validation, สถานะ และบันทึกผล

ส่วนท้ายของขั้นสกัด (ผลอยู่ใน `05_extract/` เดียวกัน) ทำต่อจาก [05-extraction.md](05-extraction.md) ทันทีในคำสั่งเดียว

> สถานะ (ตรวจกับโค้ด 2026-12-17 บน branch `feature/decision-engine-ui`): schema ปัจจุบัน `"4.2"` (`schema.SCHEMA_VERSION`) ตัวเลขผลวัดที่ระบุวันที่ยกมาจากรอบที่รันตามวันที่นั้น ไม่ได้รันซ้ำในการตรวจรอบนี้

## 5E: Validation (cross-check)

โค้ด: `src/fin_extractor/validation/checks.py`, `tax_id.py`

ตรวจว่าตัวเลขสอดคล้องกันเอง จึงจับ OCR อ่านผิดได้โดยไม่ต้องมีคำตอบที่ถูกมาเทียบ

### หลักการ

เอกสารการเงินมีความสัมพันธ์ของตัวเลขอยู่ในตัว ถ้า OCR อ่านผิดไปหลักเดียว ผลรวมจะไม่ลงตัว
ตอนใช้งานจริงไม่มีคำตอบที่ถูกให้เทียบ แต่ตัวเลขในเอกสารเองเป็นพยานให้กันได้

check ใช้ทำสามอย่าง
1. บอกคนตรวจว่าข้อไหนน่าสงสัยและเพราะอะไร (`detail`)
2. เป็นกรรมการเลือกระหว่างผลจาก rules กับ LLM (5C)
3. เป็นตัวตัดสินสถานะเอกสาร (5F) และเป็นหลักฐานรายฟิลด์ (`review`)

**"ตรวจไม่ได้" ไม่ใช่ "ไม่ผ่าน"** ใบกำกับภาษีอย่างย่อไม่มีชื่อผู้ซื้อ ใบเสร็จบางใบไม่แยกยอดก่อนภาษี ถ้านับว่า
ไม่ผ่าน เอกสารที่ถูกต้องจะตกทุกใบ จึงคืน `null`

| Check | สูตร | ผลกับภาพตัวอย่าง |
|---|---|---|
| `vendor_tax_id_checksum` | หลักที่ 13 = (11 − (Σ d[i] × (13 − i), i = 0..11) mod 11) mod 10 | ✓ 0105559117128 (จับผิดหลักเดียวได้ ~90.8% หลัก 3 ตรวจไม่ได้ ดูหัวข้อสถิติรายฟิลด์) |
| `buyer_tax_id_checksum` | สูตรเดียวกัน (ตรวจเมื่อมีเลขผู้ซื้อ) · checksum ทั้งสองตัวผ่านแล้วไม่นับเป็นตัวยืนยัน (ไม่บอกว่าเลขเป็นของฝ่ายไหน) ไม่ผ่าน = ขัดแย้ง | — |
| `items_sum` | ผลรวมรายการ = ยอดใดยอดหนึ่ง: subtotal / ยอดก่อน VAT / ยอดรวม (ราคารายการรวม VAT) / ยอดรวม − VAT (เมื่อไม่มียอดก่อน VAT) · ไม่ผ่าน: ชี้รายการ + ยอดที่ check อื่นยังไม่ยืนยัน | ✓ 47.98 |
| `discount` | subtotal − discount = ยอดก่อน VAT **หรือ** = ยอดรวม | ✓ 47.98 − 0.42 = 47.56 |
| `before_vat_plus_vat` | ยอดก่อน VAT + VAT + ยอดไม่เสียภาษี = ยอดรวม (ไม่มียอดก่อน VAT ใช้ subtotal − ส่วนลด ยกเว้นเท่ากับยอดรวม = ราคารวม VAT แล้ว ไม่ตรวจ) | ✓ 44.45 + 3.11 = 47.56 |
| `vat_rate` | VAT = ยอดก่อน VAT × อัตรา (ถ้าไม่มี ใช้ ยอดรวม × r / (1 + r)) | ✓ 3.11 |
| `date_range` | 2000-01-01 ≤ วันที่ ≤ วันนี้ (ตรวจแค่ความสมเหตุสมผล ไม่นับเป็นตัวยืนยันว่าอ่านถูกวัน) | ✓ 2023-05-18 |
| `amount_in_words` | จำนวนเงินตัวอักษร แปลงเป็นตัวเลข (`validation/thai_amount.py` ตามหลักการอ่านตัวเลขไทย) = ช่องเงินคู่กัน คู่กำหนดใน config ด้วย `words_of` ของฟิลด์: 50 ทวิ `total_tax_withheld_text` ↔ `total_tax_withheld` · ใบเสร็จศุลกากร `total_charges_text` ↔ `total_charges` · ใบสำคัญรับเงิน `amount_in_words` ↔ `total_amount` (ชนิดที่ไม่มีคู่ = `passed=null`) อ่านตัวอักษรไม่ได้ (OCR เพี้ยน) = ตรวจไม่ได้ ไม่ใช่ไม่ผ่าน | ✓ 1307 "(หกสิบบาทถ้วน)" = 60.00 |
| `income_rows_sum` | 50 ทวิ: แถว "รวมเงินที่จ่ายและภาษีที่หักนำส่ง" = ผลรวมแถวรายการ ตามนิยามของแบบฟอร์ม แถวรายการ = บรรทัดที่มีวันที่จ่ายและยอดเงินพอดีสองยอด (จ่าย · ภาษีที่หัก) แถวซ้ำตรงตัวนับครั้งเดียว ต้องใช้บรรทัดข้อความ จึงอยู่ใน `pipeline.assess` | ✓ 1307 1321 1323 · 1311 แถวรวมหาย = ตรวจไม่ได้ (detail บอกยอดของแถวรายการ) |
| `reader_complete` | ตัวอ่านตอบจบ ไม่ถูกตัดเพราะชนเพดาน token (pipeline เพิ่มให้เมื่อตอบไม่จบเท่านั้น จึงมีแต่ `passed=false` ผลก่อน 2026-11-20 ชื่อ `vlm_complete`) | — |

`discount` ยอมรับได้สองแบบ เพราะเอกสารไทยมีทั้งราคาแบบไม่รวม VAT (หักส่วนลดก่อนคิดภาษี) และแบบรวม VAT แล้ว (เช่นใบเสร็จตัวอย่าง)

**check บางข้อไม่ปรากฏในผล** เมื่อข้อมูลไม่เข้าเงื่อนไข: `buyer_tax_id_checksum` มีเมื่อมีเลขผู้ซื้อ, `discount` มีเมื่อมีทั้ง subtotal และ discount, `vat_rate` มีเมื่อมี `vat_amount`

**ชนิดเอกสารเลือก check ได้** (`document_types.<ชนิด>.checks` ใน config) ข้อที่ชนิดนั้นไม่ใช้ยังอยู่ในผลแต่เป็น `passed=null` และ `detail` = "ไม่ใช้กับเอกสารชนิดนี้" เช่น 50 ทวิใช้เลขภาษี `date_range` `amount_in_words` `income_rows_sum` · ศุลกากรใช้เลขภาษี `date_range` `amount_in_words` · ใบสำคัญรับเงินใช้เลขภาษี `items_sum` `date_range` `amount_in_words`

**ค่าที่ยอมให้คลาด:** ±0.02 บาทจากการปัดเศษ (`validation.amount_tolerance`)
**อัตรา VAT ตั้งต้น:** 0.07 เมื่อเอกสารไม่ระบุ (`validation.default_vat_rate`)

แต่ละ check มี 3 ผลลัพธ์:
- `true` ผ่าน
- `false` ไม่ผ่าน
- `null` ข้อมูลไม่พอให้ตรวจ ไม่นับเป็นข้อผิด

**ตัวอย่างที่จับได้จริง:** Tesseract (engine รุ่นก่อน ปัจจุบันถูกลบออกแล้ว) อ่าน 8.05 เป็น 805 ทำให้ผลรวมรายการไม่ตรงกับ 47.98 → `items_sum ✗`

## 5F: สถานะเอกสาร

โค้ด: `src/fin_extractor/validation/scoring.py`

**หลักการ:** ทุกค่าที่รายงานต้องได้มาจากผลของการ process จริง ไม่มีน้ำหนักหรือเกณฑ์ตัวเลขที่ตั้งขึ้นเอง
รุ่นก่อนรวมเป็นคะแนนเดียวด้วยน้ำหนัก 0.3 / 0.5 / 0.2 และเกณฑ์ 0.85 แต่ตัวเลขเหล่านี้ไม่มีงานวิจัยหรือข้อมูลรองรับ จึงตัดออก

ค่าที่รายงาน (วัดได้ทั้งหมด):

| ค่า | ที่มา |
|---|---|
| ฟิลด์ที่ขาด (`review` ระดับ `missing`) | field ที่ชนิดเอกสารต้องมีแต่หาไม่เจอ ค่าตั้งต้น (generic) คือ `vendor.name`, `vendor.tax_id`, `invoice_no`, `date`, `total_amount` โปรไฟล์ชนิดเอกสารกำหนด `required` เองได้ และตัดช่องที่ชนิดนั้นไม่มี (`not_applicable`) ออก |
| `checks` | ผล check แต่ละข้อจาก 5E |
| `ocr_confidence` | ค่าเฉลี่ยที่ OCR engine รายงานเอง (มีเฉพาะ Paddle / OpenThai Text ตัวอื่นไม่มีคีย์) — รายงานไว้ดู ไม่ได้ใช้ตัดสินสถานะ เพราะยังไม่มีข้อมูลบอกว่าค่าเท่าไรถึงเชื่อได้ |

สถานะตัดสินด้วยกฎ เป็น**ลำดับความเร่งในการตรวจ** เจ้าหน้าที่ตรวจทุกใบอยู่แล้ว ไม่มีสถานะไหนข้ามการตรวจ (ชื่อเดิมก่อน 2026-11-26: `auto_approved` → `ready` · `needs_review` → `check` · `failed` → `incomplete` · เลิกใช้ `status: draft` ของโปรไฟล์):

| สถานะ | เงื่อนไข | ความหมาย |
|---|---|---|
| `incomplete` | หายอดหลัก (`primary_amount` ของโปรไฟล์ ค่าตั้งต้น `total_amount`) ไม่เจอ | ต้องกรอกยอดหลักเอง |
| `ready` | ไม่มีฟิลด์ที่ขาด **และ** ไม่มี check ไหนไม่ผ่าน **และ** มี check ที่ยืนยันค่าผ่านอย่างน้อยหนึ่งข้อ (ไม่นับ `date_range` และ checksum เลขภาษี ซึ่งบอกแค่ว่ารูปแบบใช้ได้) | ดูเทียบภาพผ่าน ๆ (ชื่อ เลขที่ วันที่ เลขภาษี ยังไม่มีตัวยืนยัน ต้องดู) |
| `check` | กรณีอื่น | ดูช่องที่ไฮไลต์ (ขัดแย้ง / หาไม่เจอ) |

กฎเพิ่มหลัง `decide_status` (`pipeline.build_result`): ถ้าได้ `ready` แต่มีฟิลด์ที่ค่ามาจากแหล่งอื่นนอกจาก rules / llm / human (กรอบเลข `comb` หรือตัวอ่านเสริมของชั้นตรวจความครบ) และฟิลด์นั้นไม่ใช่ `verified` สถานะถูกลดเป็น `check`
decision engine (`decision.mode` ใน config ค่าตั้งต้น `shadow`) ไม่เปลี่ยน `status` ในโหมด `shadow` ส่วนโหมด `enabled` ทำให้ `status` เข้มขึ้นได้อย่างเดียว (`decision.engine.tighten_status`) ดู [16-decision-engine.md](16-decision-engine.md)

**ตัวอย่าง:** `BITKUB-001.jpg` ผ่าน check 6/6 แต่ช่องเลขที่เอกสารในใบว่าง → `review.invoice_no.level = "missing"` → `check`

**ข้อควรระวัง: `ready` ไม่ได้แปลว่าค่าถูก แปลว่าตัวเลข "สอดคล้องกันเอง"** (พบจากการรันโหมด `--mode vlm` รุ่นเก่าที่อ่านทั้งหน้า (ลบแล้ว) กับสแกนจริง 18 ใบ)
ใบ 001307 (หนังสือรับรองหัก ณ ที่จ่าย) ได้ `ready` ทั้งที่ข้อความดิบมีตัวเลขเงิน (ทศนิยม 2 ตำแหน่ง) แค่ `2,000.00` และ `60.00` (ภาษีที่หัก)
LLM สกัดเป็น VAT `120.0` อัตรา 6% และยอดรวม `2120.0` ซึ่ง **ไม่พบในข้อความดิบ** (ตรวจเฉพาะรูปแบบทศนิยม 2 ตำแหน่ง) แต่ผ่าน check "ก่อน VAT + VAT = รวม" ทุกข้อเพราะตัวเลขที่แต่งขึ้นสอดคล้องกันเอง
check จับได้เฉพาะค่าที่ไม่สอดคล้อง (เช่น เลขภาษีที่ checksum ไม่ผ่าน) จับค่าที่ถูกแต่งให้สอดคล้องไม่ได้
ผู้ใช้ผลจากโหมดที่ใช้ LLM จึงไม่ควรอนุมัติอัตโนมัติโดยไม่ตรวจว่าค่าอยู่ในข้อความดิบจริง ปัจจุบันหลักฐานรายฟิลด์ตรวจว่าค่าอยู่ในข้อความหรือไม่ (ไม่อยู่ = `review` ระดับ `conflict` เหตุผล "ค่านี้ไม่ปรากฏในข้อความที่ OCR อ่านได้") และ `--llm hybrid` ปัดค่าที่ไม่อยู่ในข้อความ แต่ `decide_status` ยังไม่ใช้ `grounded`

**ถ้าอยากได้คะแนนเป็นตัวเลขในอนาคต** ต้องหาน้ำหนักและเกณฑ์จากข้อมูล ไม่ใช่ตั้งเอง: เก็บเอกสารที่มีเฉลย
แล้วดูว่าสัญญาณแต่ละตัว (check, field ที่ขาด, ocr_confidence) ทำนายว่าผลถูกหรือผิดได้ดีแค่ไหน

**ข้อควรรู้:** สถานะเป็นของ **ทั้งเอกสาร** ส่วนว่า **ช่องไหน** ต้องดูอยู่ใน `review` (ระดับ + เหตุผลรายฟิลด์ เรียงตามที่ควรตรวจก่อน)
ถ้าต้องการคะแนนรายฟิลด์เป็นตัวเลข ต้องมีสัญญาณมากกว่านี้ (โปรเจกต์รุ่นก่อนใช้ 6 สัญญาณต่อฟิลด์:
ความมั่นใจของโมเดล, หาค่าเจอในข้อความจริงไหม, รูปแบบถูกไหม, ยอดเงินลงตัวไหม, ผู้ขายอยู่ในทะเบียนไหม,
ถามซ้ำได้คำตอบเดิมไหม)

## 5G: บันทึกผล

โค้ด: `src/fin_extractor/cli.py → cmd_extract`

บันทึกเป็น `data/05_extract/<dataset>/<engine>/<วิธี>/<rules|llm|hybrid>/<ชื่อไฟล์>_p<หน้า>.json` (วิธี = `regions-luma` ค่าตั้งต้น หรือ `luma|flat|bin|color` ของผัง section แบบเดิม ข้อความดิบแยกไว้ที่ `data/04_ocr/<dataset>/<engine>/<วิธี>/` พร้อม `manifest.json` ของรัน · รันที่มีไฟล์อินพุตเกิน 2 ไฟล์ (`paths.NEST_OVER`) เก็บผลในโฟลเดอร์ย่อยต่อไฟล์ `<extractor>/<ชื่อไฟล์>/` ดู `paths.doc_dir`) ตามโครง `ExtractionResult` (JSON Schema เต็มอยู่ที่ `schemas/invoice.schema.json`)

### หลักการของ schema (Data Contract)

schema คือ **ข้อตกลง** ว่าผลลัพธ์หน้าตาแบบไหน ไม่ว่าจะมาจาก Paddle + rules หรือ Typhoon/OpenThai + LLM ก็คืน
`ExtractionResult` รูปเดียวกัน ระบบบัญชีปลายทางใช้ต่อได้โดยไม่ต้องรู้ว่าข้างในทำงานยังไง และเปลี่ยน
engine ได้โดยไม่ทำให้ฝั่งนั้นพัง

เขียนด้วย **Pydantic** (`src/fin_extractor/schema.py`) ได้ประโยชน์สามต่อ
1. **ตรวจชนิดข้อมูลอัตโนมัติ** เช่น `tax_id` ต้องเป็นตัวเลข 13 หลัก (`^\d{13}$`)
2. **export เป็น JSON Schema ได้** (`python -m fin_extractor schema`) ส่งให้ทีมระบบบัญชีดูเป็นสเปกได้
3. **เป็นเอกสารในตัว** ทุกฟิลด์มี description

```
ExtractionResult                     ผลของ 1 หน้า
├── schema_version                   "4.2"
├── source_file, page, engine
├── data: InvoiceData                ข้อมูลที่ระบบบัญชีใช้ (ค่าอยู่ที่นี่ที่เดียว)
│   ├── vendor / buyer: Party
│   ├── items: [LineItem]
│   └── ยอดเงิน, วันที่, เลขที่เอกสาร, เล่มที่
├── checks: [ValidationCheck]        ผลการตรวจแต่ละข้อ + ฟิลด์ที่ใช้ตรวจ (fields)
├── review: {คีย์: FieldReview}      ต่อฟิลด์: level + reasons (+ source ถ้าไม่ใช่ rules, + independent ถ้ามีค่า) เรียงตามที่ควรตรวจก่อน
├── status
├── ocr_confidence                   (มีเฉพาะเมื่อตัวอ่านรายงาน: Paddle / OpenThai Text)
├── raw_text                         (เฉพาะเมื่อใส่ --keep-raw) ข้อความดิบไว้ debug
├── rejected: [RejectedValue]        (เฉพาะเมื่อมี: --llm hybrid) ค่าที่ LLM เสนอแต่ไม่ถูกรับ: key, reason
└── decision: DecisionResult         (schema 4.2, ไม่มีคีย์เมื่อ decision.mode = off หรือไฟล์เก่า) confidence รายฟิลด์จาก decision engine
```

หลักที่ใช้ออกแบบ
- **แยกข้อมูลธุรกิจ (`data`) ออกจากผลการตรวจ (`checks`, `status`)** ฝั่งบัญชีหยิบ `data` ไปใช้ได้ตรง ๆ
- **วันที่เป็น ISO ค.ศ. เสมอ** ระบบปลายทางไม่ต้องแปลง พ.ศ. เอง
- **`extra="ignore"`** ถ้า LLM ตอบฟิลด์เกินมา ตัดทิ้งเงียบ ๆ แทนที่จะล้ม
- **ทุกฟิลด์ว่างได้** (`None`) เพื่อให้ตอบว่า "ไม่เจอ" ได้ แทนการเดาค่า

**ยอดเงินเป็น `Decimal`** (schema 2.0) JSON ส่งเป็นสตริง เช่น `"47.56"` เพื่อไม่ให้ปัดเศษเพี้ยนแบบ `float`
ยอดเงิน 5 ช่องของ `data` และ `items[].amount` ถูกปัดเป็น 2 ตำแหน่ง (ROUND_HALF_UP) ส่วน `vat_rate`, `quantity`, `unit_price`
เป็น Decimal ที่ไม่ปัด ระบบปลายทางที่เคยอ่านเป็นตัวเลข (schema 1.x) ต้องแปลงสตริงเอง ค่าคลาดของ check ยังเป็น ±0.02 บาทตาม config

**`review`** คีย์เป็นชื่อฟิลด์แบบ `vendor.tax_id`, `total_amount`, `items[0].amount`, `document_fields.<key>` เรียง conflict → missing → unverified → verified → not_applicable
ค่าเป็น `level` + `reasons` (คำพูด เช่น "check items_sum ไม่ผ่าน (…)", "ค่านี้ไม่ปรากฏในข้อความที่ OCR อ่านได้", "ยืนยันแล้วด้วย before_vat_plus_vat") และ `source` เมื่อค่าไม่ได้มาจาก rules: `llm`, `human`, `comb` (เติมจากกรอบเลข) หรือตัวอ่านเสริมของชั้นตรวจความครบ (ชื่อตัวอ่าน เช่น `openthai-text`)
ฟิลด์ที่ไม่มีค่าและไม่บังคับไม่อยู่ใน `review` สร้างจากหลักฐานละเอียด (`FieldEvidence`: checksum, check ที่ผ่าน/ไม่ผ่าน, อยู่ในข้อความไหม, สองแหล่งตรงกันไหม) ซึ่งใช้ภายใน (`validation/evidence.py → review_from_evidence`) กฎอยู่ใน [06 หัวข้อ 4.3](06-design-and-roadmap.md)

```json
"review": {
  "invoice_no":    {"level": "missing", "reasons": ["เอกสารชนิดนี้ต้องมี แต่ระบบหาไม่เจอ ให้กรอกจากภาพ"]},
  "vendor.name":   {"level": "unverified", "reasons": ["ไม่มี check ที่ยืนยันค่านี้ได้ ให้ดูเทียบกับภาพ"]},
  "vendor.tax_id": {"level": "verified", "reasons": ["ยืนยันแล้วด้วย vendor_tax_id_checksum"]}
}
```

**schema 4.4** เพิ่ม `decision.fields[*].signals.model_check` (agree/disagree ไม่มีคีย์เมื่อ na: decision model ตอบตรง/ต่างจากค่าที่ระบบเลือก ทำให้ระดับเข้มขึ้นหนึ่งขั้นเมื่อ disagree เท่านั้น) และ `model_decisions[*].expected` ([22](22-decision-model-plan.md))

**schema 4.3** เพิ่ม `model_decisions` แบบ optional (คำตอบของ decision model แบบ shadow: task, key, answer, probabilities, agreed ฯลฯ ไม่มีคีย์เมื่อปิดหรือว่าง ไม่เปลี่ยน `data`/`review`/`status` ดู [22](22-decision-model-plan.md))

**schema 4.2** เพิ่มบล็อก `decision` แบบ optional (ไม่ใช่ breaking: ไม่มีคีย์ = ปิดอยู่หรือไฟล์ก่อน 4.2) = ผลของ decision engine (`src/fin_extractor/decision/`, `pipeline.apply_decision` หรือคำสั่ง `python -m fin_extractor decide <ไฟล์หรือโฟลเดอร์ผล>`):
`DecisionResult` = `version`, `mode` (`shadow` / `enabled`), `document_confidence` (ระดับต่ำสุดของฟิลด์บังคับ), `status` ของ engine, `needs_review` (ฟิลด์ confidence `low`), `fields{คีย์: FieldDecision}`
`FieldDecision` = `value`, `confidence` (`high` / `medium` / `low`), `status` (`ok` / `needs_review`), `reason`, `signals` (`ocr_agree`, `rule_llm`, `field_rules`, `cross_rules`, `rule_names`, `min_logprob` ซึ่งเป็น null เสมอ) และ `suggested_value`
หลัก: ไม่เขียนทับ `data` ไม่ผ่อนระดับของ `review` (`suggested_value` เป็นคำแนะนำให้คนเลือก) รายละเอียดกฎอยู่ที่ [16-decision-engine.md](16-decision-engine.md)

**schema 4.1 (2026-12-08)** เพิ่ม `review[key].independent` แบบ optional (ไม่ใช่ breaking: ไฟล์ 4.0 โหลดและรายงานได้ ไม่มีบล็อก = ไม่เขียนคีย์) = การอ่านอิสระที่มาเทียบค่าของฟิลด์นั้น `{status, sources, reason}`:
`status` = `agree` (สองแหล่งตรงกัน) · `disagree` (ต่างกัน) · `one_sided` (ค่ามาจากแหล่งเดียวที่ไม่มีข้อความหลักเทียบ) · `none` (ไม่มีการอ่านอิสระมาเทียบ) · `sources` = `text` `comb` `secondary_reader` `rules` `llm`
ที่มา: rules เทียบ LLM (`agree` ใน `_extract`) · กรอบเลขเทียบข้อความ (`apply_combs` → `pipeline.last_comb_signals` → `assess(extra_independent=...)`) · ค่าที่พบเฉพาะในตัวอ่านเสริม (`source` ไม่ใช่ rules/llm/human/comb) · ฟิลด์ที่มี `source: llm` โดยไม่มีค่า rules มาเทียบ (`one_sided`) · ที่เหลือ `none` (เหตุผลบอกว่ามี check ใช้กับฟิลด์นี้หรือไม่)
กฎ: **สัญญาณทำให้เข้มขึ้นได้อย่างเดียว** `disagree` → ระดับ `conflict` (เหตุผลอยู่ใน `independent.reason`) · `agree` และ `one_sided` ไม่เปลี่ยนระดับ ฟิลด์ที่ไม่มี check ที่ยืนยันจึง **ไม่มีวันเป็น `verified` เพราะแหล่งตรงกัน** (engine อ่านภาพเดียวกันพลาดพร้อมกันได้) ค่าที่คนแก้ไม่นับสัญญาณของเครื่อง (`none`)
ไฮไลต์ = `validation/evidence.needs_attention`: `conflict` / `missing` / `disagree` / `one_sided` (`unverified` ธรรมดาไม่นับ) งบจำนวนไฮไลต์ต่อใบยังไม่กำหนด หน้า demo ขั้นตรวจแสดงเป็นป้ายบนฟิลด์ + เหตุผล รายงาน `scripts/eval/field_evidence_report.py` ใช้ค่านี้ตรง ๆ (ไฟล์ก่อน 4.1 ยังเป็น `not_recorded`)
ทดสอบสัญญาณ: `tests/test_evidence_signals.py` ฉีดข้อผิดพลาดที่รู้ล่วงหน้า (เลขภาษีผิดหนึ่งหลัก, ยอดแถว, ยอดรวม, ชื่อ rules≠LLM, กรอบเลข≠ข้อความ, ค่าที่เห็นเฉพาะตัวอ่านเสริม) **นี่ทดสอบว่าสัญญาณจับข้อผิดพลาดที่สร้างขึ้นได้ ไม่ใช่ความถูกต้องจริงของระบบบนเอกสารจริง** (precision ต่ำโดยออกแบบ: check ผลรวมชี้กลุ่มฟิลด์ ไม่ชี้ตัวที่ผิด)

**schema 4.0 (2026-11-24)** เทียบ 3.0: `field_evidence` (10 ช่องต่อฟิลด์ ส่วนใหญ่ว่างเสมอ และเก็บค่าซ้ำกับ `data`) → `review` · ตัด `missing_fields` (= `review` ระดับ `missing` ใน Python ยังเรียก `result.missing_fields` ได้) และ `handwritten_fields` (ว่างเสมอ) · `ocr_confidence` `raw_text` `rejected` ไม่ถูกเขียนเมื่อว่าง
บน 18 ใบ (OpenThai luma rules): ค่า สถานะ check และฟิลด์ที่ขาดเหมือน 3.0 ทุกใบ ระดับรายฟิลด์เหมือนทุกใบ JSON รวมเล็กลง 35% (6,010 → 3,879 บรรทัด)
**ไฟล์ 2.x/3.x ไม่ถูกแปลงแล้ว** (ตัวโหลดผลเก่าถูกลบ 2026-11-26) ผลเก่าให้สกัดใหม่ด้วย `extract` (CPU อ่านข้อความดิบเดิม)

| Field | ความหมาย |
|---|---|
| `source_file`, `page` | มาจากไฟล์ไหน หน้าไหน |
| `engine` | `<engine>[:<โมเดล>]+<ผู้สกัด>` เช่น `paddle+rules`, `openthai:OpenThai2.0-OCR-Markdown+rules`, `typhoon:scb10x/typhoon-ocr1.5-3b+llm:qwen2.5:3b` (ผลก่อน 2026-11-20 ใช้ `vlm:<โมเดล>`) |
| `data` | field ที่สกัดได้ (`InvoiceData`) |
| `checks` | ผลการตรวจทุกข้อพร้อมรายละเอียด |
| `schema_version` | เวอร์ชันของ schema (ตอนนี้ `"4.2"`) |
| `review` | ระดับ + เหตุผลรายฟิลด์ ไว้ไฮไลต์ในหน้าตรวจ (ฟิลด์ที่ขาด = ระดับ `missing`) |
| `ocr_confidence` | ความมั่นใจเฉลี่ยที่ตัวอ่านรายงาน (มีเฉพาะ Paddle / OpenThai Text ไม่มี = ไม่มีคีย์) |
| `status` | สถานะจาก 5F |
| `raw_text` | ข้อความดิบจาก OCR/VLM (เฉพาะเมื่อใส่ `--keep-raw`) |
| `rejected` | ค่าที่ LLM เสนอแต่ด่านของ `--llm hybrid` ปัดตก (`key`, `reason`) ไม่มีคีย์เมื่อว่าง |
| `decision` | ผลของ decision engine (schema 4.2) ไม่มีคีย์เมื่อ `decision.mode: off` |

### โครง `data`

| Field | ชนิด | หมายเหตุ |
|---|---|---|
| `document_type` | string | ชนิดที่สกัดได้ rules ได้ชื่อชนิดจาก `document_kinds` ใน config: `tax_invoice`, `abbreviated_tax_invoice`, `credit_note`, `debit_note`, `receipt`, `invoice`, `delivery_note`, `quotation` (LLM ตอบข้อความอิสระ) |
| `document_profile` | string | โปรไฟล์ที่ใช้กำหนดฟิลด์ (`withholding_certificate`, `customs_receipt`, `payment_voucher`, `generic`) ดู [06 หัวข้อ 3.6](06-design-and-roadmap.md) |
| `document_fields{}` | object | ฟิลด์เฉพาะชนิดเอกสารตามโปรไฟล์ เช่น 50 ทวิ: `total_paid`, `total_tax_withheld` ค่าเป็นสตริง money=ทศนิยม, date=ISO ค.ศ. คีย์ที่หาไม่เจอไม่มีในผล |
| `vendor`, `buyer` | object | `name`, `tax_id` (13 หลัก), `branch`, `address` · ความหมายเหมือนกันทุกชนิดเอกสาร: **vendor = ผู้รับเงิน, buyer = ผู้จ่ายเงิน** (หนังสือรับรองการหักภาษี: ผู้ถูกหัก = vendor, ผู้หัก = buyer) ชนิดที่ฟอร์มเรียกฝ่ายด้วยชื่ออื่นตั้ง `party_blocks.<ฝ่าย>.role` ใน config เพื่อให้หน้าตรวจแสดงป้ายตามฟอร์ม ไม่ตั้งชื่อฟิลด์ใหม่ต่อชนิด |
| `remark[]` | array | `label`, `value`, `kind` (`pair` หรือ `unmapped`), `source_chunk` หมายเหตุ: ข้อมูลที่เอกสารพิมพ์ไว้แต่ไม่มีช่องข้างบนหรือใน `document_fields` ดู [05-extraction](05-extraction.md) หัวข้อ remark ชื่อเดิม `extra_fields` ของ schema 2.x |
| `book_no` | string | เล่มที่ (rules จับจากป้าย `เล่มที่` / `Book No.` ได้แล้ว) |
| `invoice_no` | string | |
| `date` | date | ISO-8601 ปี ค.ศ. |
| `currency` | string | ค่าตั้งต้น `THB` |
| `items[]` | array | `description`, `quantity`, `unit_price`, `amount` |
| `subtotal` | decimal (สตริง) | ยอดรวมก่อนหักส่วนลด |
| `discount` | decimal (สตริง) | |
| `amount_before_vat` | decimal (สตริง) | มูลค่าก่อนภาษี (เฉพาะส่วนที่เสียภาษี = ฐาน VAT) |
| `non_taxable_amount` | decimal (สตริง) | มูลค่าที่ไม่ต้องเสียภาษีมูลค่าเพิ่ม (ยกเว้นภาษี) ที่รวมอยู่ในยอดรวม · ยอดรวม = `amount_before_vat` + `vat_amount` + ค่านี้ · `items_sum` ยอมให้ผลรวมรายการ = `amount_before_vat` + ค่านี้ |
| `vat_rate` | decimal (สตริง) | เช่น `0.07` |
| `vat_amount` | decimal (สตริง) | |
| `total_amount` | decimal (สตริง) | ยอดสุทธิรวม VAT |

ภาพทุกขั้นของ preprocess ดูได้ด้วย `python -m fin_extractor preprocess <input> --steps` (เก็บที่ `data/02_preprocess/<dataset>/<profile>/steps/`)

### ข้อจำกัดของ check ที่เจอระหว่างทำหน้าตรวจ

แก้แล้ว (2026-11-24): เดิม `items_sum` เทียบกับยอดตัวแรกที่มีเท่านั้น (subtotal → ก่อน VAT → ยอดสุทธิ) ร้านที่พิมพ์ราคารายการรวม VAT แล้วจึงไม่ผ่านแม้รายการถูก และ `before_vat_plus_vat` ไม่ตรวจเมื่อมีแค่ subtotal
ตอนนี้ผ่านถ้าตรงยอดใดยอดหนึ่ง (รวม ยอดรวม − VAT) · subtotal แทนยอดก่อน VAT ได้ · ถ้าไม่ผ่าน ยอดที่ check อื่นยืนยันแล้วไม่ถูกชี้ว่าขัดแย้ง
ผลบน 18 ใบ (OpenThai regions ไม่ OCR ใหม่): 1308 ผ่านทั้งสอง check (subtotal 23,140.19 + VAT 1,619.81 = 24,760.00 = รายการ) สถานะเป็น ready ·
1309 `before_vat_plus_vat` ผ่าน รายการรวม 3,860 ไม่ตรงยอดใด ชี้เฉพาะรายการ · 1318 รายการ 7,500 = 8,025 − 525 ผ่าน

## Ground truth ที่คนกรอก (วัดความถูก ไม่ใช่แค่ความครบ)

ตัวเลขผลวัดก่อนหน้านี้ทั้งหมดนับแค่ "ฟิลด์ที่ขาด" ไม่รู้ว่าค่าที่ได้ถูกหรือผิด ground truth ปิดช่องนี้สำหรับชุดพัฒนา โดยข้อมูลไม่ออกนอกเครื่อง

1. **กรอก:** `python scripts/eval/groundtruth_app.py data/01_input/finance_doc_scan` แล้วเปิด `http://127.0.0.1:8765`
   - ซ้ายคือภาพ final ขวาคือฟอร์มที่เติมค่าจากผลสกัดไว้แล้ว
   - แก้ให้ตรงเอกสาร ช่องที่เอกสารไม่มีให้ติ๊ก "ไม่มี" รายการสินค้ากรอกเป็นตาราง (ติ๊ก "ตรวจรายการแล้ว" จึงนับคะแนน)
   - "บันทึกร่าง" ยังไม่นับคะแนน "ตรวจเสร็จ" นับ
2. **ไฟล์:** `data/etc/groundtruth/<dataset>/<ไฟล์>.json` ค่า `null` = เอกสารไม่มีช่องนี้ (รูปแบบใน `src/fin_extractor/groundtruth.py`)
3. **ให้คะแนน:** `python scripts/eval/score_groundtruth.py data/01_input/finance_doc_scan --by-field`
   - เทียบทุกชุดผลใต้ `05_extract/<dataset>/` เช่น `openthai/luma/rules` กับ `openthai/regions-luma/rules`
   - เทียบหลัง normalize ตามชนิดค่า: เงินเทียบเป็นค่า (`1,940.00` = `1940`), เลขภาษีเทียบตัวเลขล้วน, ข้อความตัดช่องว่างและแก้สระอำ
   - ไม่มีเกณฑ์ความคล้าย ต่างตัวเดียวก็ผิด

รายงานรวม (ความถูกรายฟิลด์ + CER + latency นับอย่างเดียว) อยู่ที่ `src/fin_extractor/evaluation/` และ `scripts/eval/evaluate_report.py` ดู [18-roadmap-gap-plan.md](18-roadmap-gap-plan.md) (ณ 2026-12-14 ยังไม่มีเฉลยที่กรอกเสร็จ รายงานจึงขึ้น "ไม่มีข้อมูล")

ground truth ชุดนี้ใช้ตอนพัฒนาเท่านั้น (เลือกวิธีแบ่งหน้า/engine) ตอนใช้งานจริงไม่มีเฉลย นอกจากค่าที่นักบัญชียืนยันหรือแก้ในหน้าตรวจ ซึ่งเก็บในรูปเดียวกันนี้ได้

## สถิติรายฟิลด์ที่แสดงในเดโม/รายงาน (`validation/stats.py`)

ตัวเลขทุกตัวแสดง n และช่วง ไม่ใช่ความแม่นยำจริง ยกเว้นคอลัมน์ที่ระบุว่า "ประมาณ (Rogan–Gladen)"

| คอลัมน์ | วิธี | ข้อสมมติ/ข้อจำกัด |
|---|---|---|
| ยืนยันแล้ว/มีค่า, อัตราผ่าน check | ช่วง Wilson 95% (z = 1.96) ของ k/n | ผ่าน check ไม่ใช่ถูก · n เล็ก ช่วงกว้าง |
| อัตราที่ตัวเลขสอดคล้องกัน (ผลรวมแถว, ก่อน VAT + VAT = รวม, ยอดเป็นตัวอักษร) | Wilson ของอัตราผ่านเท่านั้น | ถูกต้องถ้าไม่มีข้อผิดพลาดที่ชดเชยกันพอดี (ข้อสมมติ ไม่ได้พิสูจน์) ไม่ใช่ความแม่นยำ |
| ประมาณอ่านเลขภาษีถูก | Rogan–Gladen: a = (p − f)/(1 − f) ตัดเข้า [0,1] ช่วง = นำปลายช่วง Wilson ของ p ผ่านแผนที่เดียวกัน · p < f → "ประมาณไม่ได้" | sensitivity = 1 (อ่านถูกย่อมผ่าน checksum) · แบบจำลองข้อผิดไม่รู้จริงจึงแสดง f สองค่า · แต่ละใบอิสระกัน · ค่าที่ระบบเลือก/เติมโดยดู checksum ทำให้ p สูงเกินจริงได้ · n เล็ก |
| อัตราที่ถูกนักบัญชีแก้ | Wilson ของ ฟิลด์ที่อยู่ใน `edits` / ฟิลด์ที่ตรวจ จาก `edits.json` (`data/etc/demo/**/edits.json` ที่หน้าตรวจ/แก้บันทึก ต้องมี `review`) | เป็นขอบล่างของอัตราผิด (คนตรวจอาจไม่ได้ดูละเอียด) · ยังไม่มีไฟล์ edits.json จึงแสดง "ยังไม่มีข้อมูลการแก้" · UI รีวิว Flask (`ui/`) เก็บการแก้ใน Mongo คอลเลกชัน `edits` และแสดงอัตราที่หน้า `/stats` แยกต่างหาก ([17-review-ui.md](17-review-ui.md)) `validation/stats.py` ยังอ่านเฉพาะ `edits.json` ของหน้า demo |

**f ของ checksum เลขภาษี วัดด้วยการนับ** (`checksum_false_pass`, seed = 0, เลขที่ถูกต้องสุ่ม 3000 ตัว แทนที่ทีละหลักด้วยทุกตัวเลขอื่น, ทดสอบใน `tests/test_stats.py`)

- ผิดหลักเดียว (ทุกหลักรวมกัน): ผ่านโดยไม่ถูกจับ **≈ 9.23%** (จับได้ ≈ 90.8%) · สายเลข 13 หลักสุ่มล้วน ≈ 10%
- **หลักที่ 3 (index 2) ตรวจไม่เจอเลย** (น้ำหนัก 11 ≡ 0 mod 11, ผ่าน 100%) · หลักที่ 13 (check digit) ที่ผิดไม่เคยผ่าน · หลักอื่น ≈ 1.8% ต่อหลัก
- **จุดอ่อนที่รู้แล้ว:** checksum ยืนยันหลักที่ 3 ไม่ได้ ผ่านแล้วจึงไม่ได้แปลว่าเลขอ่านถูก ต้องใช้กรอบเลข/ตัวอ่านเสริม/ดูภาพ

**เอกสารอ้างอิง**

- Wilson, E.B. (1927) Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association* 22(158):209-212.
- Brown, L.D., Cai, T.T., DasGupta, A. (2001) Interval Estimation for a Binomial Proportion. *Statistical Science* 16(2):101-133. doi:10.1214/ss/1009213286 (แนะนำ Wilson/Jeffreys เมื่อ n เล็ก)
- Rogan, W.J. & Gladen, B. (1978) Estimating prevalence from the results of a screening test. *American Journal of Epidemiology* 107(1):71-76.
