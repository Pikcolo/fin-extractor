# Decision engine (rule-based, `src/fin_extractor/decision/`)

ชั้นที่ต่อท้ายการสกัด: อ่านหลักฐานที่มีอยู่แล้ว (ผลสกัด + `checks` + `review`) แล้วให้ **confidence high/medium/low รายฟิลด์** พร้อมสัญญาณที่ใช้ และ `suggested_value` เมื่อสูตรบอกได้ว่าค่าควรเป็นอะไร ไม่ OCR ใหม่ ไม่แตะภาพ ไม่เรียกโมเดล
ทำตามแผน implement (Claude Docs: "แผน implement: decision engine สำหรับสกัดฟิลด์") ปรับให้เข้ากับโค้ดที่มีจริง · ตรวจกับโค้ดบน branch `feature/decision-engine-ui` เมื่อ 2026-12-17

> ไม่ใช่ตัวเดียวกับ decision *model* ใน [08](08-decision-engine.md) (OpenThai-SystemOne/Jev/Laya ที่พักไว้) อันนี้เป็นกฎล้วน อธิบายได้ ไม่โหลดโมเดล 08 ยังเป็นทางเลือกเสริมภายหลัง

## หลักที่ยึด

1. **ทำให้เข้มขึ้นได้อย่างเดียว** ห้ามผ่อน: ฟิลด์ที่ `review` เป็น `conflict`/`missing` ห้ามได้ `high` (เทสต์ `test_never_high_when_review_says_conflict_or_missing`) · `enabled` ทำให้ `status` เข้มขึ้นได้อย่างเดียว (`engine.tighten_status`: ready < check < incomplete)
2. **ไม่เขียนทับ `data`** ค่าที่น่าจะเป็นอยู่ใน `suggested_value` ให้คนเลือกใช้
3. **ไม่เดา:** ถ้า rules กับ LLM ขัดกันและกฎตัดสินไม่ได้ `value = null` + ให้คนดู
4. **ไม่มี threshold ตัวเลข** (ยังไม่มีผลวัดให้ตั้ง) tolerance ยอดเงินและอัตรา VAT ตั้งต้นใช้ของ `validation.amount_tolerance` / `validation.default_vat_rate` เดิม
5. rules/LLM ตรงกัน **ไม่ใช่หลักฐาน** (อ่านข้อความ OCR ชุดเดียวกัน) `high` ต้องมีตัวยืนยันจริง

## ตำแหน่งและโหมด

`preprocess → OCR (+ อ่านกรอบเลข) → extract (rules + LLM) → validate/review → decide → JSON (schema 4.2) / API / UI`

`configs/default.yaml → decision.mode`:
- `off`: `FinanceOCRPipeline.apply_decision` (`pipeline.py`) ข้ามขั้นนี้ ไม่มีคีย์ `decision` ใน JSON
- `shadow` (ค่าตั้งต้น): เพิ่มบล็อก `decision` อย่างเดียว ส่วนอื่นเหมือนเดิมทุกไบต์ (เทสต์ `test_shadow_mode_leaves_everything_else_byte_identical`)
- `enabled`: `status` ระดับบนเข้มขึ้นได้อย่างเดียว
- `decision.disabled_rules` (ค่าตั้งต้น `[]`) ปิดกฎทีละข้อไว้ทำ ablation ชื่อกฎที่ไม่รู้จักทำให้เกิด error

`decide()` รับเฉพาะ `shadow`/`enabled` (โหมดอื่นเป็น `ValueError`) คำสั่ง `decide` จึงใช้ `shadow` เมื่อ config เป็น `off` และไม่ได้ส่ง `--mode`
FastAPI ไม่ต้องแก้: `TaskStatus.results` เป็น `list[ExtractionResult]` ซึ่งมี `decision` (optional) แล้ว ไฟล์ schema 4.1 เดิมยังโหลดได้ (มีเทสต์ใน `tests/decision/test_decision_engine.py`)

## โครง

| ไฟล์ | หน้าที่ |
|---|---|
| `decision/models.py` | `DecisionInput` (โปรไฟล์ ผลสกัด checks review ค่าสองแหล่ง ค่าที่ LLM ถูกปัดตก วันที่วันนี้) |
| `decision/normalize.py` | N1: พ.ศ.→ค.ศ., เลขไทย, จุลภาค, ชื่อบริษัท (ใช้เทียบ ไม่แก้ค่า) |
| `decision/rules/{registry,field,cross}.py` | `@rule(name, kind)` · V1 `tax_id_checksum` V2 `date_valid` (วันที่มีจริงและไม่เป็นอนาคต) V3 `amount_non_negative` · X1 `arithmetic` X2 `written_amounts` X3 `party_distinct` (X1/X2 ใช้ผล `checks` ของ `validation/` ไม่เขียนสูตรซ้ำ X1 เสนอยอดที่ควรเป็นด้วย) |
| `decision/merge.py` | M1: rules vs LLM → agree / conflict (ตัดสินได้ด้วยกฎรายฟิลด์ หรือไม่ได้) / single |
| `decision/signals.py`, `confidence.py` | สัญญาณ → high/medium/low |
| `decision/engine.py` | `decide(inp, cfg, mode) -> DecisionResult` pure function (ไม่อ่านไฟล์ ไม่เรียกนาฬิกา ไม่แก้อินพุต) |
| `decision/adapter.py` | ผลที่บันทึก → `DecisionInput` (อ่านไฟล์เดียวกันในโฟลเดอร์ `rules/` `llm/` ข้างกันเป็นค่าสองแหล่งถ้ามี) |
| `decision/cli.py` | `fin-extractor decide <path> [--out DIR] [--mode shadow\|enabled] [--disable-rule NAME]... [--no-candidates]` |

R1 (ฟิลด์บังคับ) อ่านจาก `Profile.required` ใน `configs/default.yaml → document_types` ที่เดียว (ไม่มีสำเนาใน config ใหม่)

## สัญญาณรายฟิลด์ (`signals`)

| สัญญาณ | ค่า | ที่มา |
|---|---|---|
| `field_rules` | pass / fail / na | กฎรายฟิลด์ V1–V3 |
| `cross_rules` | pass / fail / na | กฎข้ามฟิลด์ X1–X3 ที่ใช้ฟิลด์นี้ (pass นับเฉพาะกฎที่ยืนยันค่าได้ `party_distinct` ที่ผ่านไม่นับ) |
| `rule_llm` | agree / conflict / single | ค่าสองแหล่งจาก adapter ถ้ามี ถ้าไม่มีใช้ `review[key].independent` ที่มีแหล่งครบทั้ง `rules` และ `llm` |
| `ocr_agree` | agree / conflict / missing | `review[key].independent` ที่มีแหล่งอื่นนอกจาก rules/llm (กรอบเลข ตัวอ่านเสริม ข้อความอีกชุด) สถานะ `disagree` → conflict |
| `rule_names` | รายชื่อกฎ | กฎที่ไม่ผ่าน หรือกฎที่ผ่าน เมื่อไม่มีกฎที่ไม่ผ่าน |
| `min_logprob` | null เสมอ | ยังไม่เก็บ (ดูหัวข้อ "ข้อมูลที่ไม่ได้ทำ") |

UI แสดงสัญญาณเหล่านี้เป็นข้อความภาษาไทยรายฟิลด์ (ส่วน "ทำไมได้ระดับนี้" จาก `ui/app/review.py → SIGNAL_TEXT`) และสรุปหลักการไว้ที่หน้า `/how-it-works` ([17](17-review-ui.md))

## ระดับ confidence (v0 ไล่จากบนลง `confidence.field_confidence`)

- **low:** ไม่มีค่า · อ่านจากภาพขัดกัน (`ocr_agree=conflict`) · กฎรายฟิลด์/ข้ามฟิลด์ไม่ผ่าน · มี `suggested_value` · rules/LLM ขัดกันและเลือกไม่ได้ · `review` เดิม conflict/missing
- **high:** ไม่เข้า low, rules/LLM ไม่ขัดกัน และมีตัวยืนยัน = กฎข้ามฟิลด์ผ่านและใช้ฟิลด์นี้ (ตรงกับ `verified` เดิม) หรืออ่านอิสระจากภาพ (กรอบเลข/ตัวอ่านเสริม) ตรงกัน
- **medium:** ที่เหลือ (ข้อความ ชื่อ ที่อยู่ ส่วนใหญ่ไม่มี check ใดยืนยัน) รวมถึงกรณี rules/LLM ขัดกันแต่กฎรายฟิลด์เลือกฝั่งได้ (ไม่เกิน medium)

ฟิลด์ระดับ low ได้ `status = needs_review` และอยู่ในรายการ `needs_review` ของทั้งใบ
ทั้งใบ: `document_confidence` = ต่ำสุดของฟิลด์บังคับ (null เมื่อชนิดนั้นไม่มีฟิลด์บังคับ) · ขาดฟิลด์บังคับ → `incomplete` · มีฟิลด์บังคับ low → `check` · ที่เหลือ `ready`

**ต่างจากแผนต้นฉบับ (พร้อมเหตุผล):** แผนให้ `high` ต้อง `ocr_agree=agree` แต่เอกสารส่วนใหญ่มี OCR ตัวเดียว ฟิลด์จึงไม่มีทางได้ high ระบบจึงนับกฎข้ามฟิลด์ที่ผ่าน (นิยาม verified เดิมของระบบ) เป็นตัวยืนยันด้วย · เลขภาษีผ่าน checksum ไม่นับเป็นตัวยืนยันตามหลักเดิมใน `validation/evidence.py` (`NOT_CORROBORATING`)

## สัญญา JSON (`decision` ใน `ExtractionResult`, schema 4.2)

```json
{"version":"1","mode":"shadow","document_confidence":"low","status":"check","needs_review":["total_amount"],
 "fields":{"total_amount":{"value":"170.00","confidence":"low","status":"needs_review","reason":"…",
   "signals":{"ocr_agree":"missing","rule_llm":"single","field_rules":"pass","cross_rules":"fail","rule_names":["before_vat_plus_vat"],"min_logprob":null},
   "suggested_value":"107.00"}}}
```
(ตัวอย่างสมมุติ ไม่ใช่ค่าจากเอกสารจริง) คีย์ฟิลด์ตามแบบ `review` (`vendor.tax_id`, `items[0].amount`, `document_fields.total_paid`) ฟิลด์ไม่บังคับที่ไม่มีค่าไม่อยู่ใน `fields`

**สัญญาณ `ocr_agree` (อัปเดต 2026-12-17):** กรอบเลข (ช่องกรอกเลขทีละหลัก เช่น เลขภาษี 13 ช่อง) ต่อเข้า flow หลักแล้ว ขั้น ocr ของ `sections` หากรอบจากภาพ final อ่านด้วยตัวอ่านบรรทัดบน CPU เก็บผลที่ `<ไฟล์>_p1.combs.json` (`sections/combs.py`) ขั้น extract อ่านไปเติมฟิลด์และส่งสัญญาณอ่านอิสระ (agree/disagree/one_sided) เข้า `review[key].independent` เอกสารที่มีกรอบเลขที่เลขภาษีตรงกับข้อความ OCR จึงได้ `ocr_agree = agree` และฟิลด์นั้นเป็น `high` ได้ · บริการ FastAPI เรียกคำสั่ง `sections` ใน child process (`api/runner.py`) จึงผ่านขั้นนี้ด้วย · เอกสารที่ไม่มีกรอบเลข หรือ `combs.mode: off` (หรือ `combs.enabled: false`) ยังเป็น `missing` · **ยังไม่ได้วัดบนสแกนจริง 18 ใบ** (ผลสกัดเดิมสกัดก่อนมีขั้นนี้ ต้อง `sections --from ocr` ใหม่ ซึ่งโหลดตัวอ่านหลักบน GPU เมื่อชั้นตรวจความครบต้องแยกภาพใหม่ จึงยังไม่รัน) ตัวเลข high/medium/low ในตารางด้านล่างจึงยังเป็นของรอบก่อนมีกรอบเลข

## ข้อมูลที่ไม่ได้ทำ

- **logprob (ขั้น 8 ของแผน)** (draft: ยังไม่ทำ) ต้อง OCR ใหม่บน GPU (เครื่องเคยดับสองครั้ง) `signals.min_logprob` เป็น null เสมอ และไม่มี `logprob_downgrade`
- **calibrate threshold / reliability** (draft: ยังไม่ทำ) รอข้อมูลจริง หน้า `/stats` ของ UI เก็บอัตราแก้ไขต่อระดับ confidence ไว้ให้แล้ว
- ฟิลด์บังคับต่อชนิดเอกสารยังรอฝ่ายบัญชียืนยัน (ใช้ค่าใน config เดิม)

## ผลบนใบจริง 18 ใบ (shadow, `data/05_extract/finance_doc_scan/.../hybrid`)

ผลวัดเมื่อ 2026-12-14 (commit `cc71b64`) ก่อนมีขั้นกรอบเลข ยังไม่ได้วัดซ้ำ

| ตัวชี้วัด | มีค่า rules/llm แยก (อ่าน `rules/`+`llm/`) | ไม่มี (จำลองผลสด, `--no-candidates`) |
|---|---|---|
| ฟิลด์ high / medium / low (รวม 328) | 65 / 224 / 39 | 69 / 247 / 12 |
| status เดิม → decision ที่ต่างกัน | check→incomplete 3, check→ready 1, ready→check 3 | check→incomplete 3, check→ready 2, ready→check 1 |

- ที่ขัดกันจริงที่เจอ: `llm/` (รัน LLM เต็มใบ) อ่านเลขที่ใบและปีไม่ตรงกับ rules (ปีต่างกันแต่เป็นวันที่ที่มีจริงทั้งคู่ กฎวันที่จึงตัดสินให้ไม่ได้) → ไม่เดา ให้คนดู (ไม่ใส่ค่าจริงของเอกสารในเอกสารนี้)
- `check→incomplete`: ใบที่ขาดฟิลด์บังคับ (เช่น เลขภาษีผู้ขายใน payment voucher) ระบบเดิมให้ `check` ส่วนแผนให้ `incomplete`
- `check→ready`: decision ไม่เห็นสาเหตุของ `check` เดิม (ไม่ผูกกับฟิลด์บังคับ) ใน `enabled` จึงยังเป็น `check` (ไม่ผ่อน)
- ตัวเลขเหล่านี้เป็นจำนวนฟิลด์/ใบ ไม่ใช่ความแม่นยำ (ไม่มีเฉลย) ใช้ดูว่า engine ไฮไลต์อะไรเพิ่มจากเดิม

## วิธีรัน

```
.venv\Scripts\python -m fin_extractor decide data\05_extract\<dataset>\openthai\regions-luma\hybrid --out data\06_decide\<dataset>
.venv\Scripts\python -m pytest tests\decision
```
ไม่ใส่ `--out` = พิมพ์สรุปอย่างเดียว ไม่เขียนไฟล์ (จำนวนฟิลด์ high/medium/low · สถานะทั้งใบ · สถานะเดิม → decision ที่ต่างกัน) · เมื่อให้เป็นโฟลเดอร์ จะอ่าน `*.json` ทุกไฟล์ยกเว้น `manifest.json`
