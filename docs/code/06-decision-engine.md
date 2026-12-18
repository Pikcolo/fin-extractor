# Decision engine (src/fin_extractor/decision/)

## ภาพรวมกลุ่ม

กลุ่มนี้คือชั้น decision ที่ต่อท้ายการสกัดและการตรวจ (validate/review): อ่านหลักฐานที่มีอยู่แล้ว (ผลสกัด `data` + `checks` + `review` + ค่าจาก rules/LLM แยกกันถ้ามี) แล้วให้ confidence high/medium/low รายฟิลด์ พร้อมสัญญาณเหตุผล `suggested_value` และสถานะทั้งใบ (ready/check/incomplete) โดยไม่ OCR ใหม่ ไม่แตะภาพ ไม่โหลดโมเดล เป็น pure function (`decide`) ไม่เขียนทับ `data` และทำให้ `status` เข้มขึ้นได้อย่างเดียว
**decision ที่นี่เป็นกฎล้วน (rule-based) อธิบายได้ ไม่ใช่ decision model (OpenThai-SystemOne ฯลฯ) ที่ออกแบบไว้ใน docs/08-decision-engine.md** (ฝั่งนั้นยังพักไว้ ดูหัวข้อท้ายไฟล์)
เอกสารอ้างอิงหลักของกลุ่ม: docs/16-decision-engine.md

```mermaid
flowchart LR
  R[ExtractionResult / JSON ใน data/05_extract] --> AD[adapter.from_result]
  SIB[ไฟล์พี่น้อง rules/ llm/] --> AD
  AD --> DI[DecisionInput]
  DI --> E[engine.decide]
  E --> N[normalize] & RU[rules field+cross] & M[merge M1] & S[signals] --> C[confidence]
  C --> OUT[DecisionResult: fields, status, needs_review]
```

ลำดับใน `decide`: N1 normalize, V1–V3 กฎรายฟิลด์, M1 รวม rules/LLM, X1–X3 กฎข้ามฟิลด์, R1 ฟิลด์บังคับ (จาก `Profile.required`), confidence รายฟิลด์, ทั้งใบ

## src/fin_extractor/decision/__init__.py
- **หน้าที่:** export `decide` และ `DecisionInput` เป็น API ของแพ็กเกจ
- **หลักการทำงาน:** docstring สรุปหลักของ engine (ไม่ OCR ใหม่, suggestion ไม่เขียนทับ, ไม่ผ่อน `review`) ไม่มีตรรกะ
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports engine.py, models.py · imported_by src/fin_extractor/pipeline.py (lazy import ใน `apply_decision`), tests/decision/conftest.py

## src/fin_extractor/decision/models.py
- **หน้าที่:** นิยามอินพุตของ `decide` คือ dataclass `DecisionInput`
- **หลักการทำงาน:** เก็บ `profile`, `data` (InvoiceData), `checks`, `review`, `status` เดิม, `candidates` ({คีย์: {"rules": ค่า, "llm": ค่า}} ว่าง = ไม่มีสองแหล่ง), `rejected`, `today` (ส่งเข้ามาเพื่อให้ `decide` ไม่เรียกนาฬิกาเอง ทดสอบกำหนดวันได้)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports doctypes.py, schema.py · imported_by decision/__init__.py, adapter.py, engine.py

## src/fin_extractor/decision/adapter.py
- **หน้าที่:** แปลงผลที่บันทึกไว้ (`ExtractionResult`) เป็น `DecisionInput` และหาค่า rules/LLM แยกกันจากโฟลเดอร์พี่น้อง
- **หลักการทำงาน:** `profile_of` เลือกโปรไฟล์จาก `res.data.document_profile` (ไม่พบ = `GENERIC_PROFILE`) · `from_result` ประกอบ `DecisionInput` · `sibling_path` หาส่วนพาธ `rules`/`llm`/`hybrid` แล้วสลับเป็นโฟลเดอร์ของแหล่งที่ต้องการ (ไฟล์ไม่มี = None) · `candidates_for` อ่านไฟล์พี่น้อง `SIBLINGS = ("rules","llm")` แล้ว `flatten` เป็น {คีย์: {แหล่ง: ค่า}} ผลจาก pipeline สดไม่มีไฟล์พี่น้อง จึงได้ candidates ว่างและ engine ใช้ `review[*].independent` แทน
- **อ้างอิง:** docs/16-decision-engine.md (โครงโฟลเดอร์ผลดู paths.py ตามที่ docstring ระบุ)
- **ความสัมพันธ์:** imports decision/models.py, doctypes.py, schema.py, validation/evidence.py (`flatten`) · imported_by decision/cli.py, pipeline.py (lazy), ทดสอบโดย tests/decision/test_decision_cli.py, test_decision_engine.py (และ conftest.py) · ข้อมูลเข้า: JSON ใน data/05_extract/.../{rules,llm,hybrid}/

## src/fin_extractor/decision/cli.py
- **หน้าที่:** คำสั่ง `fin-extractor decide <ไฟล์|โฟลเดอร์ผล>` รัน decision ซ้ำบนผลที่เก็บไว้ (ไม่ OCR ไม่ใช้ GPU)
- **หลักการทำงาน:** `result_files` เก็บ `*.json` ทั้งหมด (ยกเว้น `manifest.json`) · `cmd_decide` รวม `--disable-rule` เข้า `decision.disabled_rules`, เลือก mode จาก `--mode` หรือ config (`shadow`/`enabled` ไม่งั้น `shadow`), อ่านแต่ละไฟล์เป็น `ExtractionResult`, หา candidates (ข้ามได้ด้วย `--no-candidates`), เรียก `decide`, ถ้า `enabled` ใช้ `tighten_status` กับ `status` เดิม, นับระดับรายฟิลด์/สถานะทั้งใบ/จำนวนที่สถานะต่างจากเดิม แล้วพิมพ์สรุป ถ้ามี `--out` เขียน JSON ที่แนบ `decision` แล้วลงโฟลเดอร์ปลายทาง (คงโครงพาธย่อย)
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports decision/adapter.py, decision/engine.py, schema.py · imported_by src/fin_extractor/cli.py (lazy import ภายใน `cmd_decide` ของ cli.py ที่ลงทะเบียน subcommand `decide`), ทดสอบโดย tests/decision/test_decision_cli.py · ข้อมูลเข้า/ออก: โฟลเดอร์ผล JSON → โฟลเดอร์ `--out`

## src/fin_extractor/decision/normalize.py
- **หน้าที่:** N1 แปลงค่าเป็นรูปมาตรฐานเพื่อเทียบสองแหล่งและแสดงผล (ไม่แก้ค่าใน `data`)
- **หลักการทำงาน:** `thai_to_arabic_digits` · `normalize_date` (รับ dd/mm/yyyy หรือ yyyy-mm-dd; ปี >= `BE_MIN_YEAR`=2400 ถือเป็น พ.ศ. ลบ `BE_OFFSET`=543; วันที่ไม่มีจริง = None) · `normalize_money` (ตัด `,` `฿` ปัดเป็น Decimal 2 ตำแหน่ง) · `normalize_name` (NFC, casefold, ตัดคำนำหน้า/ต่อท้ายนิติบุคคลใน `_COMPANY_WORDS` เรียงยาวไปสั้น เหลือเฉพาะตัวอักษร/ตัวเลข) · `normalize(kind, v)` แยกตาม kind money|percent|date|tax_id|name|text (แปลงไม่ได้คืนสตริงตัดช่องว่าง ไม่เดา) · `canonical` ให้สตริงแสดงผล (date = ISO ค.ศ., money = 2 ตำแหน่ง)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ส่วนต่าง พ.ศ./ค.ศ. 543 เป็นความรู้ทั่วไป เกณฑ์ 2400 มีเหตุผลเขียนไว้ในคอมเมนต์ของไฟล์)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · imported_by decision/engine.py, merge.py, rules/cross.py, rules/field.py · ทดสอบโดย tests/decision/test_decision_normalize.py

## src/fin_extractor/decision/signals.py
- **หน้าที่:** อ่านสัญญาณรายฟิลด์จาก `review[*].independent` เมื่อไม่มีค่า rules/LLM แยกกัน
- **หลักการทำงาน:** `ocr_signal` ให้ agree/conflict/missing จากแหล่งอ่านอิสระที่ไม่ใช่ `EXTRACTORS={"rules","llm"}` (กรอบเลข ตัวอ่านเสริม ข้อความอีกชุด) โดย `status` agree→agree, disagree→conflict, อื่น ๆ→missing · `rule_llm_signal` ให้ agree/conflict/single เมื่อ sources มีทั้ง rules และ llm ไม่ครบ = single
- **อ้างอิง:** docs/16-decision-engine.md (เหตุผลที่ rules/LLM ตรงกันไม่นับเป็นหลักฐาน อ้าง docs/08 §5 และ validation/evidence.py ตาม docstring)
- **ความสัมพันธ์:** imports schema.py · imported_by decision/engine.py, decision/merge.py

## src/fin_extractor/decision/merge.py
- **หน้าที่:** M1 รวมค่าจาก rules กับ LLM ของฟิลด์เดียว
- **หลักการทำงาน:** `merge_candidates(kind, cand, review, check)` คืน dataclass `Merge(rule_llm, resolved, value, reason)` · มีค่าไม่ครบสองแหล่ง → ใช้ `rule_llm_signal(review)` (ถ้า conflict แต่ไม่รู้ค่าสองฝั่ง = `resolved=False`) · normalize แล้วตรงกัน = agree · ต่างกันแต่ผ่านกฎรายฟิลด์ข้างเดียว = conflict ที่ตัดสินได้ เลือกฝั่งที่ผ่าน · ผ่านทั้งคู่หรือไม่ผ่านทั้งคู่ = conflict ที่ตัดสินไม่ได้ (`resolved=False`) ไม่เดาค่า
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports decision/normalize.py, decision/signals.py · imported_by decision/engine.py · ทดสอบโดย tests/decision/test_decision_merge.py

## src/fin_extractor/decision/confidence.py
- **หน้าที่:** แปลงสัญญาณเป็นระดับ confidence ของฟิลด์ และหาระดับต่ำสุดของทั้งใบ
- **หลักการทำงาน:** `field_confidence` v0 ไล่เงื่อนไขบนลงล่าง ไม่มีน้ำหนัก/threshold · low ถ้า ไม่มีค่า / `ocr_agree=conflict` / กฎรายฟิลด์ fail / กฎข้ามฟิลด์ fail / มี suggestion / rules-LLM ขัดกันและเลือกไม่ได้ / `review` เดิมเป็น conflict หรือ missing (คืนเหตุผลเป็นรายการ) · high ถ้าไม่ low และมีตัวยืนยัน (`cross_rules=pass` หรือ `ocr_agree=agree`) และไม่ใช่ conflict ที่ M1 ตัดสิน และ `rule_llm != conflict` · ที่เหลือ medium · `lowest` ใช้ `ORDER` (low<medium<high) · logprob ยังไม่ใช้ (ไม่มีผลวัดตั้งเกณฑ์)
- **อ้างอิง:** docs/16-decision-engine.md (หัวข้อระดับ confidence); docs/08 §5 ตามที่ docstring อ้าง
- **ความสัมพันธ์:** imports schema.py · imported_by decision/engine.py

## src/fin_extractor/decision/engine.py
- **หน้าที่:** `decide(inp, cfg, mode)` ผลสกัดหนึ่งหน้า → `DecisionResult` (pure function)
- **หลักการทำงาน:** mode ต้องเป็น `shadow`/`enabled` (ไม่งั้น ValueError) · สร้าง `Ctx` (today, `validation.amount_tolerance`, `validation.default_vat_rate`, kinds จากโปรไฟล์) · รวมคีย์จาก `review` + ฟิลด์ที่แบน (`flatten`) + `required` ตัดฟิลด์ not_applicable · รัน cross rules ครั้งเดียวได้ `findings` แล้วต่อฟิลด์: รัน field rules ได้ passed/failed, หา cross_failed/cross_passed (เฉพาะ `corroborates`), `merge_candidates`, จัดการ conflict (ตัดสินไม่ได้ → `value=None`; ตัดสินได้และต่างจาก `data` → เสนอเป็น `suggested_value` ไม่เขียนทับ), ประกอบ `DecisionSignals` แล้วเรียก `field_confidence`, สถานะฟิลด์ `needs_review` เมื่อ low · ทั้งใบ: ขาดฟิลด์บังคับ → `incomplete`, ระดับต่ำสุดของฟิลด์บังคับเป็น low → `check`, ไม่งั้น `ready` · `tighten_status` เลือกสถานะที่เข้มกว่า (ready<check<incomplete) · `decision.disabled_rules` ปิดกฎทีละข้อเพื่อ ablation
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports confidence, merge, models, normalize, rules/__init__, rules/field (`kind_of_key`), signals, doctypes.py, schema.py, validation/evidence.py · imported_by decision/__init__.py, decision/cli.py, pipeline.py (lazy ใน `apply_decision`), ทดสอบโดย tests/decision/test_decision_engine.py · ผลลัพธ์ถูกแนบที่ `ExtractionResult.decision` (mode `enabled` ปรับ `status` ให้เข้มขึ้นเท่านั้น)

## src/fin_extractor/decision/rules/__init__.py
- **หน้าที่:** import `cross` และ `field` เพื่อให้ `@rule` ลงทะเบียนกฎทั้งหมด แล้ว export `REGISTRY, Ctx, Finding, Rule, rules_of`
- **หลักการทำงาน:** ไม่มีตรรกะ การลงทะเบียนเกิดตอน import (ผลข้างเคียงที่ตั้งใจ)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports rules/cross.py, field.py, registry.py · imported_by decision/engine.py · ทดสอบโดย tests/decision/test_decision_rules.py

## src/fin_extractor/decision/rules/registry.py
- **หน้าที่:** ทะเบียนกฎ + ชนิดข้อมูลที่กฎใช้ร่วมกัน
- **หลักการทำงาน:** `@rule(name, kind)` ลงทะเบียนฟังก์ชัน Python ใน `REGISTRY` (kind = `field` หรือ `cross`; ชื่อซ้ำหรือ kind ผิด = ValueError; พารามิเตอร์อยู่ใน config ไม่ใช้ eval/DSL) · `Rule` (name, kind, fn) · `Ctx` (today, tol, default_vat_rate, kinds) · `Finding` (name, passed [None = ข้อมูลไม่พอ], fields, detail, suggestions, `corroborates`) · `rules_of(kind, disabled)` คืนกฎตาม kind ที่ไม่ถูกปิด และ ValueError ถ้าชื่อใน disabled ไม่รู้จัก
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · imported_by rules/__init__.py, cross.py, field.py · ทดสอบโดย tests/decision/test_decision_rules.py

## src/fin_extractor/decision/rules/field.py
- **หน้าที่:** กฎรายฟิลด์ V1–V3 (ตรวจค่าเดียว ไม่ดูฟิลด์อื่น) และตัวระบุชนิดค่าของคีย์
- **หลักการทำงาน:** `kind_of_key` ให้ money/date/tax_id/percent/name/text จากชื่อคีย์ (`document_fields.*` ใช้ชนิดจากโปรไฟล์ใน `ctx.kinds`) · V1 `tax_id_checksum` ใช้ `is_valid_thai_tax_id` (13 หลัก+checksum; ผ่านไม่นับเป็นตัวยืนยัน) · V2 `date_valid` วันที่มีจริงและไม่เกิน `ctx.today` (แปลง พ.ศ.) · V3 `amount_non_negative` ยอดเงินอ่านเป็นตัวเลขและ >= 0 · กฎที่ไม่เกี่ยวกับชนิดฟิลด์คืน None
- **อ้างอิง:** docs/16-decision-engine.md; checksum เลขผู้เสียภาษีมาจาก validation/tax_id.py ของโปรเจกต์ (ยังไม่ได้ตรวจแหล่งภายนอกของสูตร)
- **ความสัมพันธ์:** imports decision/normalize.py, rules/registry.py, doctypes.py, schema.py (`MONEY_KEYS`), validation/tax_id.py · imported_by decision/engine.py, rules/__init__.py · ทดสอบโดย tests/decision/test_decision_rules.py

## src/fin_extractor/decision/rules/cross.py
- **หน้าที่:** กฎข้ามฟิลด์ X1–X3 ใช้ผล `checks` ที่ validation/ คำนวณไว้แล้ว (ไม่เขียนสูตรซ้ำ) เพิ่มเฉพาะข้อเสนอค่าและการตรวจผู้ซื้อ ≠ ผู้ขาย
- **หลักการทำงาน:** X1 `arithmetic` ห่อ checks `items_sum, discount, before_vat_plus_vat, vat_rate` เป็น `Finding` และเพิ่ม `amount_suggestion` จาก `amount_suggestions` (สูตร ยอดรวม = ก่อน VAT + VAT + ยอดไม่เสียภาษี: เติมช่องว่างเมื่ออีกสองช่องมีค่า; ครบสามช่องแต่ไม่ลงตัว ดูว่าคู่ใดสอดคล้องกับอัตรา VAT (`vat_rate` หรือ `ctx.default_vat_rate`, tolerance `ctx.tol`) เสนอเมื่อสอดคล้องคู่เดียวเท่านั้น ไม่งั้นไม่เสนอ) · X2 `written_amounts` ห่อ checks `amount_in_words, income_rows_sum` · X3 `party_distinct` ถ้าเลขภาษีหรือชื่อ (หลัง normalize) ของผู้ซื้อ/ผู้ขายซ้ำกัน = fail ระบุฟิลด์ที่ซ้ำ; ผ่านแล้ว `corroborates=False` (ไม่ยืนยันค่าของฟิลด์ใด)
- **อ้างอิง:** docs/16-decision-engine.md; docs/05-validation-output.md (ที่มาของ checks)
- **ความสัมพันธ์:** imports decision/normalize.py, rules/registry.py, schema.py · imported_by rules/__init__.py · ทดสอบโดย tests/decision/test_decision_rules.py · ข้อมูลเข้า: `inp.checks` (ผลจาก validation/checks.py ผ่าน `ExtractionResult.checks`)

## branch exp/decision-engine (ไม่อยู่ใน branch นี้)

หัวข้อนี้อธิบายโค้ด**ทดลองที่พักไว้ ยังไม่ได้ merge** อ่านด้วย `git show exp/decision-engine:<พาธ>` (ดูรายการด้วย `git diff --name-status HEAD...exp/decision-engine`) คนละสายกับ decision ข้างบน: ที่นั่นเป็น **decision model** (OpenThai-SystemOne บน CPU, config `decision.enabled`, บันทึกใน `ExtractionResult.decisions`, shadow mode ไม่แตะ `data/review/status`) ตามแผน docs/draft-11-openthai-systemone-plan.md และ docs/08 ส่วน branch นี้เป็นกฎล้วน (config `decision.mode`, ผลใน `ExtractionResult.decision`) branch นั้นมี `decision/__init__.py` ของตัวเอง (`make_decider`) ที่ชื่อชนกับ `decision/__init__.py` ของ branch นี้ หากจะรวมต้องจัดโครงใหม่

### src/fin_extractor/decision/client.py
- **หน้าที่:** ส่งคำถามให้ decision model แล้วแปลงคำตอบเป็น `Decision` (schema.py ฝั่ง exp)
- **หลักการทำงาน:** `Backend` (Protocol: `choice`, `nouls`) · `SystemOneBackend` โหลด `openthai_systemone` แบบ lazy บนเครื่อง (ไม่ส่งข้อมูลออก) · `orders(n)` ลำดับตัวเลือก เดิม/กลับด้าน/หมุนครึ่ง (ตายตัว ตัดซ้ำ) เพราะผล spike ว่าลำดับตัวเลือกมีผลกับคำตอบ · `Decider.ask` ถามคำถาม yes/no ที่ state เดียวกันรวมเป็นการเรียกเดียว และ choice ถามทุกลำดับแล้วเฉลี่ยความน่าจะเป็น บันทึก `agreed` (ทุกลำดับเลือกเหมือนกันไหม) · backend ล้ม = คืนรายการว่าง pipeline ไม่ล้ม · คำตอบ yes/no ใช้ p >= 1-p ไม่ใช่ threshold ที่ตั้ง
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md; ไลบรารี openthai-systemone (ตามที่ไฟล์อ้าง)
- **เทียบกับ branch นี้:** ไม่มีใน branch นี้ (branch นี้ไม่โหลดโมเดลเลย)

### src/fin_extractor/decision/questions.py
- **หน้าที่:** สร้าง state + คำถามของแต่ละงาน (ที่เดียวที่กำหนดว่าป้อนอะไรเข้าโมเดล)
- **หลักการทำงาน:** `build(data, raw_text, profiles, cfg, missing)` ป้อนท่อนแรกของหน้า (`first_chunk` = region s00) + บรรทัด OCR ที่มีค่าที่สกัดได้ ไม่ป้อนทั้งหน้า · งาน `doc_type` (choice), `profile` (choice), `name_only` (yes/no: ช่องชื่อเป็นชื่อบริษัท/บุคคลล้วนไหม), `missing_hint` (เสนอค่าของฟิลด์ที่ขาดจากรูปแบบเงิน/วันที่/เลขภาษีในบรรทัด OCR + "ไม่พบในเอกสาร" เป็นข้อเสนอให้คนดูเท่านั้น ไม่เขียนลง data) · docstring บันทึกผลทดลอง (18 เคส) ว่าคำถามกว้าง "ค่านี้ถูกไหม" ไม่ต่างจากสุ่ม จึงตัดออก ตัวเลขเหล่านั้นอ้างตามไฟล์ ยังไม่ได้ตรวจซ้ำ
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md (หัวข้อ 4 ตาม docstring)
- **เทียบกับ branch นี้:** แนวคิด `missing_hint` ใกล้เคียง `suggested_value` ของ branch นี้ แต่ที่นี่ข้อเสนอมาจากสูตรยอด (X1) ไม่ใช่โมเดล และ branch นี้ไม่มีการถามโมเดลให้ตัดสินค่าฟิลด์

### src/fin_extractor/validation/thai_amount.py
- **หน้าที่:** แปลงจำนวนเงินตัวอักษรไทย → ตัวเลข ใช้กับ check `amount_in_words`
- **หลักการทำงาน:** `words_to_amount` ตัดช่องว่าง/วงเล็บ/คำว่า ถ้วน ตรง ฯลฯ แบ่งที่ "บาท" (ส่วนสตางค์ต้อง < 100) · `_integer` แยกที่ "ล้าน" (คูณสะสมได้) · `_below_million` อ่านด้วย token `DIGITS` (เอ็ด=1, ยี่=2) และ `UNITS` (สิบ..แสน) ถ้ามีส่วนที่อ่านไม่ได้คืน None (ไม่เดา จึงให้ check เป็น "ตรวจไม่ได้" ไม่ใช่ "ไม่ผ่าน")
- **อ้างอิง:** หลักการอ่านตัวเลขไทยตาม docstring ของไฟล์ ไม่มีแหล่งภายนอกระบุไว้
- **เทียบกับ branch นี้:** branch นี้มีไฟล์ `validation/thai_amount.py` ที่ track อยู่แล้ว (อธิบายใน 05-validation-evaluation.md; `validation/checks.py` เรียกใช้ และ cross.py X2 ห่อผล check `amount_in_words`) `git diff --stat HEAD exp/decision-engine` ของไฟล์นี้ต่างกัน 5 บรรทัด (ตรวจ 2026-12-17)

### scripts/eval/decision_p3.py
- **หน้าที่:** P3 ของ docs/draft-11 วัด decision model เทียบกฎเดิมจากผลที่บันทึกไว้ (ไม่รันโมเดลใหม่)
- **หลักการทำงาน:** T1 จำแนกชนิดเอกสารเทียบเฉลย (data/etc/groundtruth/...) 2 ระดับ ตรงตัว และกลุ่ม (withholding/voucher/tax_invoice/other) · T2 ไม่ใช้เฉลยที่คนกรอก เทียบผลที่เติมค่าแล้วกับก่อนเติม (ช่องขาด ข้อเสนอ ข้อเสนอที่ check ยืนยัน สถานะก่อน/หลัง และยืนยันว่าค่าเดิมไม่เปลี่ยน) · ส่วนที่เหลือของสคริปต์ยังไม่ได้อ่านละเอียด
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md
- **เทียบกับ branch นี้:** ไม่มีใน branch นี้ ใช้วัดโมเดล ไม่ใช่กฎล้วน

### scripts/eval/edit_rates.py
- **หน้าที่:** อัตราที่คนตรวจแก้ค่าแยกตามระดับหลักฐาน จาก edits.json ของหน้าตรวจ
- **หลักการทำงาน:** นับ ถูกแก้/ทั้งหมด แยกตามระดับ, ระดับ x กลุ่มฟิลด์ (`group_of`), และ check ที่ยืนยัน · ช่วงความเชื่อมั่นด้วย `wilson` (Z95 = 1.959964) · ข้อจำกัด: เป็นขอบล่างของอัตราผิด; ไม่มีการแก้เลยใน n ช่อง ขอบบน ประมาณ 3/n
- **อ้างอิง:** ที่ไฟล์อ้างไว้เอง: rule of three (Hanley & Lippman-Hand 1983, JAMA 249:1743) และช่วง Wilson (Wilson 1927, JASA 22:209) ตามข้อความใน docstring ของไฟล์ (ยังไม่ได้ตรวจแหล่งต้นฉบับ)
- **เทียบกับ branch นี้:** มีใน branch นี้ด้วย (อธิบายใน 08-scripts.md) ฉบับ exp ต่างกัน 13 บรรทัดตาม `git diff --stat HEAD exp/decision-engine` (ตรวจ 2026-12-17) เป็นเครื่องมือประเมินระดับหลักฐานเดิม (นำเข้า `NOT_CORROBORATING` จาก validation/evidence.py) เกี่ยวกับแนวคิดระดับ confidence รายฟิลด์ที่ branch นี้กำหนดเป็น high/medium/low

### scripts/eval/systemone_spike.py
- **หน้าที่:** P0 spike รัน OpenThai-SystemOne บน CPU กับผลที่เก็บไว้ 18 ใบ (ไม่ OCR ใหม่ ไม่แตะ src/)
- **หลักการทำงาน:** วัดเวลาโหลด หน่วยความจำ (psutil) เวลาต่อคำถาม ความน่าจะเป็น abstain และการพลิกของคำตอบเมื่อสลับลำดับตัวเลือก ด้วยงาน T1 (จำแนกชนิดเอกสาร 2 ชุดตัวเลือก) และ T2 (ชื่อผู้ขายเป็นชื่อจริงไหม) state = ท่อน s00 + ชื่อผู้ขาย/ผู้ซื้อ · มีเฉลยชนิดเอกสารฝังในสคริปต์ (ตามที่ผู้ใช้ระบุ) ไม่ได้คัดลอกมาในเอกสารนี้
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md
- **เทียบกับ branch นี้:** ไม่มีใน branch นี้ เป็นผลวัดที่ client.py ใช้อ้างเหตุผลเรื่องการสลับลำดับ

## หมายเหตุ
- ไฟล์ .py ที่ track ใน branch นี้ในกลุ่มนี้มี 13 ไฟล์ (รวม rules/ 4 ไฟล์) ไม่มีไฟล์ว่าง
- tests ของกลุ่ม: tests/decision/{conftest,test_decision_cli,test_decision_engine,test_decision_merge,test_decision_normalize,test_decision_rules}.py
