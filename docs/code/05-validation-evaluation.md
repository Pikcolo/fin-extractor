# Validation และ Evaluation

## ภาพรวมกลุ่ม

กลุ่มนี้มีสองส่วน ส่วน `validation/` ทำงานหลังขั้นสกัด: ตรวจว่าตัวเลขที่สกัดได้สอดคล้องกันเอง (check), ให้ระดับหลักฐานรายฟิลด์ (`review`), ตัดสินสถานะเอกสาร (`ready` / `check` / `incomplete`) และมีเครื่องมือสถิติ/รายงานสำหรับหน้าเดโมโดยไม่ต้องมีเฉลย ส่วน `evaluation/` เป็นเครื่องมือวัดผลแบบออฟไลน์ (CER, latency, รายงาน Markdown) ที่ต้องมีเฉลยที่คนกรอก ไม่อยู่ในเส้นทางประมวลผลเอกสาร รายละเอียดของ check และสถานะอยู่ที่ [docs/05-validation-output.md](../05-validation-output.md)

```
InvoiceData (จากขั้นสกัด)
  -> checks.run_checks ---------> ValidationCheck[]  (passed = true/false/null + fields)
  -> evidence.build_field_evidence + review_from_evidence -> FieldEvidence / review (ระดับ + เหตุผล)
  -> scoring.decide_status -----> (ฟิลด์ที่ขาด, status)
  data/05_extract/**/*.json -> evidence_report -> stats (Wilson, Rogan-Gladen) -> field_explain -> หน้าเดโม
  เฉลย (groundtruth) + ผลอ่าน + เวลา -> evaluation.report -> Markdown (field accuracy, CER, latency)
```

## src/fin_extractor/validation/__init__.py
- **หน้าที่:** ส่งออก API ของแพ็กเกจ: `run_checks`, `decide_status`, `is_valid_thai_tax_id`
- **หลักการทำงาน:** re-export อย่างเดียว ไม่มีตรรกะ (`__all__` สามชื่อ) โมดูลอื่นเช่น `evidence`, `stats` ต้อง import จากโมดูลตรง
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ `checks.py`, `scoring.py`, `tax_id.py` · ถูกใช้โดย `pipeline.py` · ทดสอบโดย tests/test_doctypes.py, test_evidence.py, test_extraction_validation.py, test_field_registry.py, test_hybrid.py, test_patterns.py, test_summary_amounts_and_vendor_block.py

## src/fin_extractor/validation/tax_id.py
- **หน้าที่:** ตรวจ checksum เลขประจำตัวผู้เสียภาษี/บัตรประชาชนไทย 13 หลัก (`is_valid_thai_tax_id`)
- **หลักการทำงาน:** หลักที่ 13 = (11 - (Σ d[i] x (13 - i), i = 0..11) mod 11) mod 10 ; ต้องเป็นสตริงตัวเลข 13 ตัวพอดี docstring บันทึกผลที่วัดด้วยการนับ (`stats.checksum_false_pass`): จับการแทนผิดหลักเดียวได้ราว 90.8% (ผ่านโดยไม่ถูกจับ 9.23%), หลักที่ 3 (น้ำหนัก 11) ตรวจไม่เจอเลย, สายเลขสุ่มผ่านราว 10% จึงผ่าน checksum ไม่ได้แปลว่าอ่านถูก
- **อ้างอิง:** docs/05-validation-output.md (5E) ; สูตรเป็นอัลกอริทึม checksum ของเลข 13 หลักที่ไฟล์ระบุเอง ไม่มีแหล่งภายนอกอ้างไว้ในไฟล์
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `validation/checks.py`, `evidence.py`, `stats.py`, `pipeline.py`, `extraction/` (comb_field, comb_tax_id, hybrid, party_blocks, profile_extractor, rule_extractor), `sections/coverage.py`, `decision/rules/field.py`, `scripts/demo/ocr_demo_app.py` · ทดสอบโดย tests/test_comb_extraction.py, test_supplement_tax_id.py, test_tax_id_hints.py, tests/decision/test_decision_merge.py

## src/fin_extractor/validation/thai_amount.py
- **หน้าที่:** แปลงจำนวนเงินตัวอักษรไทย (เช่น "...บาทถ้วน") เป็น `Decimal` เพื่อเทียบกับช่องตัวเลข
- **หลักการทำงาน:** `words_to_amount` ลบวงเล็บ/ช่องว่าง/คำ "ถ้วน ตรง จำนวนเงิน ตัวอักษร รวม" แล้วแยกที่ "บาท" ส่วนบาทและสตางค์ (รับ "สดางค์" ที่ OCR อ่านเพี้ยน) ใช้ `_integer` (แยกที่ "ล้าน" คูณซ้อนได้) และ `_below_million` (token ด้วย regex จากตาราง `DIGITS`/`UNITS`: เอ็ด = 1, ยี่ = 2, "สิบ" เปล่า = 10) สตางค์ต้อง < 100 พบคำที่ไม่รู้จักหรือตัวเลขติดกันสองตัว = `None` ไม่เดา (check จึงเป็น "ตรวจไม่ได้" ไม่ใช่ "ไม่ผ่าน")
- **อ้างอิง:** หลักการอ่านตัวเลขไทยตามที่ docstring ระบุ ไม่มีแหล่งภายนอกเจาะจง ; docs/05-validation-output.md (check `amount_in_words`)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `validation/checks.py` · ทดสอบโดย tests/test_amount_words.py, tests/test_summary_amounts_and_vendor_block.py

## src/fin_extractor/validation/checks.py
- **หน้าที่:** cross-check ตัวเลขที่สกัดได้ (ไม่ต้องมีเฉลย) คืนรายการ `ValidationCheck`
- **หลักการทำงาน:** `run_checks(d, tol, default_vat_rate, applicable, words)` รวมผลของ `_run_all_checks` กับ `amount_in_words`; แต่ละ check มี `passed` เป็น true/false/null และ `fields` (ช่องที่ใช้คำนวณ) ข้อที่ `applicable` ไม่รวมจะถูกแทนด้วย `passed=None` และ detail "ไม่ใช้กับเอกสารชนิดนี้" ชุด check: `vendor_tax_id_checksum`, `buyer_tax_id_checksum`, `items_sum`, `discount`, `before_vat_plus_vat`, `vat_rate`, `date_range`, `amount_in_words` ส่วน `income_rows_sum` (ฟังก์ชันแยก ต้องใช้บรรทัดข้อความ จึงถูกเรียกจาก `pipeline.assess`) ค่าคลาดเคลื่อนตั้งต้น 0.02 บาท, VAT ตั้งต้น 0.07 (กำหนดผ่าน config `validation.*`) ข้อมูลไม่พอ = null ไม่นับเป็นข้อผิด
- **อ้างอิง:** docs/05-validation-output.md (5E, ตารางสูตรแต่ละ check) ; ออกแบบเองของโครงงาน ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** เรียกใช้ `extraction/patterns.py`, `schema.py`, `tax_id.py`, `thai_amount.py` · ถูกใช้โดย `pipeline.py`, `validation/evidence.py`, `validation/__init__.py` · ทดสอบโดย tests/test_amount_words.py (และผ่าน tests/test_extraction_validation.py ทาง `__init__`)

## src/fin_extractor/validation/evidence.py
- **หน้าที่:** ให้ระดับหลักฐานรายฟิลด์ (confidence แบบไม่ใช้เฉลย ไม่มีน้ำหนัก/threshold) และแปลงเป็น `review` ที่บันทึกในผลลัพธ์
- **หลักการทำงาน:** `flatten` แตก `InvoiceData` เป็นคีย์ เช่น `vendor.tax_id`, `items[0].amount` ; `build_field_evidence` คำนวณสัญญาณจริง/เท็จ/ไม่ทราบต่อฟิลด์ (รูปแบบ, อยู่ใน check ที่ไม่ผ่าน, `grounded` = ค่าปรากฏในข้อความ OCR ตรวจด้วย `_is_grounded`/`field_grounding`, rules กับ LLM เห็นตรงกันไหม, การอ่านอิสระ `independent`) แล้วตัดระดับตามกฎลำดับ: missing/not_applicable, conflict, verified (มี check ผ่านที่ยืนยันค่าได้อย่างน้อยหนึ่งข้อ), unverified `NOT_CORROBORATING` = `date_range` และ checksum เลขภาษี ซึ่งผ่านแล้วไม่นับเป็น verified; การอ่านอิสระ agree ไม่ทำให้ verified (engine อ่านภาพเดียวกันพลาดพร้อมกันได้) disagree ทำให้เป็น conflict `review_from_evidence` ทำระดับ + เหตุผลเป็นคำพูด เรียงตาม `REVIEW_ORDER` (conflict, missing, unverified, verified, not_applicable) `needs_attention` บอกว่าฟิลด์ถูกไฮไลต์ไหม ; `model_conf` เป็น None เสมอ (ยังไม่ส่งความมั่นใจระดับคำมาถึงขั้นสกัด)
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md, docs/16-decision-engine.md, docs/07-handwriting-and-field-confidence.md ; ออกแบบเองของโครงงาน ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** เรียกใช้ `doctypes.py`, `extraction/core_labels.py`, `extraction/patterns.py`, `schema.py`, `checks.py`, `tax_id.py` · ถูกใช้โดย `pipeline.py`, `decision/adapter.py`, `decision/engine.py`, `extraction/hybrid.py`, `validation/scoring.py` (lazy import ใน `decide_status`), `evidence_report.py`, `field_explain.py`, `scripts/demo/ocr_demo_app.py`, `scripts/demo/review.py`, `scripts/eval/edit_rates.py` · ทดสอบโดย tests/test_evidence.py, test_evidence_signals.py, test_doctypes.py, test_field_registry.py, test_tax_id_hints.py

## src/fin_extractor/validation/scoring.py
- **หน้าที่:** ตัดสินสถานะเอกสารด้วยกฎ (ไม่รวมเป็นคะแนนถ่วงน้ำหนัก)
- **หลักการทำงาน:** `decide_status` คืน (ฟิลด์ที่ขาด, สถานะ) : `incomplete` เมื่อไม่มียอดหลัก (`primary_amount` ค่าตั้งต้น `total_amount`); `check` เมื่อฟิลด์ลายมือไม่มี check ยืนยัน (`uncorroborated`, ตาราง `CORROBORATING_CHECKS`) ; `ready` เมื่อไม่มีฟิลด์ขาด ไม่มี check ที่ไม่ผ่าน และมี check ที่ passed โดยไม่อยู่ใน `NOT_CORROBORATING` อย่างน้อยหนึ่งข้อ ; นอกนั้น `check` `missing_fields` ใช้ `required` ของโปรไฟล์ชนิดเอกสาร (ค่าตั้งต้น `KEY_FIELDS`) สถานะคือลำดับความเร่งในการตรวจ ไม่มีสถานะที่ข้ามการตรวจ และ `decide_status` ยังไม่ใช้สัญญาณ `grounded` ตามที่ docs ระบุ
- **อ้างอิง:** docs/05-validation-output.md (5F)
- **ความสัมพันธ์:** เรียกใช้ `doctypes.py`, `schema.py`, `evidence.py` (import ตอนเรียก) · ถูกใช้โดย `extraction/hybrid.py`, `validation/__init__.py` (pipeline ใช้ผ่าน `__init__`) · ทดสอบโดย tests/test_evidence.py

## src/fin_extractor/validation/evidence_report.py
- **หน้าที่:** สรุปหลักฐานรายฟิลด์จากไฟล์ผลสกัดที่บันทึกไว้ (อ่าน JSON อย่างเดียว ไม่รัน OCR/LLM) เป็นตารางนับและ Markdown
- **หลักการทำงาน:** `load_pages` อ่าน `data/05_extract/.../*_p1.json`, `page_rows` ทำแถวต่อฟิลด์ (ระดับ, check ที่เกี่ยวข้องตาม `CHECK_KIND`, ผ่าน/ไม่ผ่าน/ไม่มี check, สถานะการอ่านอิสระจาก `review[key].independent` ไฟล์ก่อน schema 4.1 เดาได้แค่ disagree/one_sided), `summarize` นับด้วย Counter ต่อ (ชนิดเอกสาร, ฟิลด์) โดยใช้ `generic_key` รวมคีย์ทั่วไป, `render_markdown` เรียงตารางและส่วนสถิติ (import `stats` ตอนเรียกเพื่อเลี่ยง circular import) เป็นการนับล้วน ไม่ใช่อัตราความแม่นยำ
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md (ขั้น 2)
- **ความสัมพันธ์:** เรียกใช้ `schema.py`, `evidence.py`, `stats.py` (lazy) · ถูกใช้โดย `field_explain.py`, `stats.py` (`generic_key`), `scripts/eval/field_evidence_report.py` · ทดสอบโดย tests/test_evidence_report.py, tests/test_evidence_signals.py · ข้อมูลเข้า: โฟลเดอร์ผลสกัด JSON, ออก: Markdown/JSON รายงาน

## src/fin_extractor/validation/stats.py
- **หน้าที่:** สถิติรายฟิลด์แบบฟังก์ชันล้วน (ไม่ใช้ scipy) ที่ใส่ช่วงความเชื่อมั่นให้ทุกตัวเลขเพราะ n เล็ก
- **หลักการทำงาน:**
  - `wilson(k, n, z=1.96)`: ช่วง Wilson 95% ของสัดส่วน p = k/n คือ ศูนย์กลาง = (p + z^2/2n) / (1 + z^2/n), ครึ่งช่วง = z sqrt(p(1-p)/n + z^2/4n^2) / (1 + z^2/n) ตัดเข้า [0,1]; n = 0 คืน None
  - `checksum_false_pass`: วัด f = P(ผ่าน checksum | อ่านผิด) ด้วยการนับ สุ่มเลขที่ถูกต้อง (seed คงที่, ค่าตั้งต้น 3000 เลข) แทนทีละหลักด้วยทุกตัวเลขอื่น ได้ `by_position`, `single_digit`, และ `random` (สายเลข 13 หลักสุ่ม 200,000 ชุด) ไม่ได้ตั้งค่า f เอง
  - `rogan_gladen(p, f)`: a = (p - f) / (1 - f) ตัดเข้า [0,1] ; p < f หรือ f >= 1 คืน None (ประมาณไม่ได้) `_rg` ใช้แผนที่เชิงเส้นเดียวกันกับปลายช่วง Wilson ของ p ข้อสมมติ: sensitivity = 1 (อ่านถูกย่อมผ่าน checksum), แบบจำลองข้อผิดไม่ทราบจริงจึงรายงาน f สองค่า (single_digit กับ random), แต่ละใบอิสระกัน, ค่าที่ระบบเลือก/เติมโดยดู checksum ทำให้ p สูงเกินจริงได้
  - `field_stats`: ฟิลด์เลขภาษีได้ช่วง checksum + ประมาณ Rogan-Gladen ; ฟิลด์อื่นรายงานเฉพาะอัตรา check ผ่าน (method = range/consistency) กับ verified และอัตราที่ถูกนักบัญชีแก้ (`edit_counts` อ่าน `edits.json` ที่ต้องมี `review`, ข้ามฟิลด์ not_applicable) ; `NOTE_TH` คือข้อความที่มา/ข้อสมมติที่แสดงคู่ตัวเลข `fmt_prop`/`fmt_rg` จัดรูปแสดงผล
- **อ้างอิง:** ตามที่ stats.py และ docs/draft-14-field-accuracy-no-labels-plan.md อ้างไว้: Wilson, E.B. (1927) JASA 22(158):209-212 ; Brown, L.D., Cai, T.T., DasGupta, A. (2001) Interval Estimation for a Binomial Proportion, Statistical Science 16(2):101-133, doi:10.1214/ss/1009213286 (แนะนำ Wilson เมื่อ n เล็ก) ; Rogan, W.J. & Gladen, B. (1978) Estimating prevalence from the results of a screening test, Am J Epidemiol 107(1):71-76 ; z = 1.96 คือควอนไทล์ 0.975 มาตรฐาน
- **ความสัมพันธ์:** เรียกใช้ `evidence_report.py` (`generic_key`), `tax_id.py` · ถูกใช้โดย `evidence_report.py` (lazy), `field_explain.py`, `scripts/demo/ocr_demo_app.py`, `scripts/eval/edit_rates.py`, `scripts/eval/field_evidence_report.py` · ทดสอบโดย tests/test_stats.py

## src/fin_extractor/validation/field_explain.py
- **หน้าที่:** อธิบายหลักฐานรายฟิลด์สำหรับหน้าเดโม: check ไหนใช้กับฟิลด์นี้ ผลในเอกสารนี้ และยอดนับรวมจากรายงาน
- **หลักการทำงาน:** `load_report` อ่านรายงานที่ `field_evidence_report.py` เขียนไว้ (อ่านไม่ได้ = None ไม่ทำให้ขั้นล้ม) ; `explain_fields` ต่อฟิลด์ใน `review` รวบ check ที่อ้างฟิลด์นั้นผ่าน `fields`, ระบุ `can_verify` (มี check ที่ไม่อยู่ใน `NOT_CORROBORATING` และไม่ใช่ range_only), แหล่งอ่านอิสระที่เป็นไปได้ (`COMB_FIELDS` = เลขภาษีผู้ขาย/ผู้ซื้อ), `result` (fail/pass/n/a), เหตุผล `_why` และ `stats` จาก `field_stats` ใช้ `CHECK_KIND`/`generic_key` ซ้ำ ไม่มีตรรกะซ้ำ
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md ; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ `evidence.py`, `evidence_report.py`, `stats.py` · ถูกใช้โดย `scripts/demo/ocr_demo_app.py` · ทดสอบโดย tests/test_demo_field_evidence.py

## src/fin_extractor/validation/script_check.py
- **หน้าที่:** ตรวจเชิงโครงสร้างว่าข้อความที่ตัวอ่านตอบ "หน้าตาเหมือนอักษรที่ถูกต้อง" ไหม และให้คำใบ้เลขที่อ่านเพี้ยน (ตัวอักษรปนเลข)
- **หลักการทำงาน:** กฎจริง/เท็จต่อโทเคน ไม่มีคะแนน: `alien` (อักษรนอกไทย/ละติน/ตัวเลข/เครื่องหมายทั่วไป), `thai_orphan` (สระ/วรรณยุกต์ไม่มีพยัญชนะนำ), `latin_in_thai`, `thai_latin_mix` (แยกชนิดไว้เพราะ legit ได้ ให้ผู้เรียกตัดสิน), `lookalike_digits` (ช่องที่ควรเป็นเลข) `scan` คืน `Anomaly` ต่อโทเคน ; `repair_digits` แปลง O o I l S Z B E เป็น 0 0 1 1 5 2 8 3 แล้วเช็กว่าอ่านเป็นตัวเลขทั้งก้อนไหม ; `lookalike_hints` ให้คำใบ้เฉพาะฟิลด์เลขที่ไม่มีค่าหรือค่าไม่ปรากฏในข้อความ ไม่เปลี่ยนระดับและไม่แก้ค่าเอง ; `script_report` สรุปสำหรับหน้าเดโม
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ตาราง lookalike เป็นกฎของไฟล์เอง)
- **ความสัมพันธ์:** เรียกใช้ `extraction/patterns.py`, `schema.py` · ถูกใช้โดย `pipeline.py`, `scripts/demo/ocr_demo_app.py`, `scripts/eval/script_check_report.py` · ทดสอบโดย tests/test_script_check.py

## src/fin_extractor/evaluation/__init__.py
- **หน้าที่:** ส่งออก `cer`, `latency_summary`, `report` (field accuracy ใช้ของ `groundtruth.py` ไม่คำนวณซ้ำ)
- **หลักการทำงาน:** re-export อย่างเดียว
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ `cer.py`, `latency.py`, `report.py` · ถูกใช้โดย `scripts/eval/evaluate_report.py` · ทดสอบโดย tests/test_evaluation_cer.py, test_evaluation_latency.py, test_evaluation_report.py

## src/fin_extractor/evaluation/cer.py
- **หน้าที่:** Character Error Rate ระดับตัวอักษร
- **หลักการทำงาน:** CER = ระยะแก้ไข (แทน/แทรก/ลบ ตัวละ 1, `_edit_distance` DP แบบแถวเดียว) / จำนวนตัวอักษรของเฉลย ทั้งสองข้างผ่าน `normalize_thai` (นิคหิต+า = สระอำ) และรวมช่องว่างติดกัน (`_prepare`) ก่อนนับ เพราะเป็นความต่างของการสะกด/เว้นวรรค ค่าเกิน 1 ได้ ; เฉลยว่างและผลอ่านว่าง = 0.0, เฉลยว่างแต่ผลอ่านมีตัวอักษร = `ValueError` (ไม่หารศูนย์เงียบ ๆ)
- **อ้างอิง:** ตัวชี้วัด CER มาตรฐาน (ระยะแก้ไขแบบ Levenshtein) ไฟล์ไม่อ้างแหล่งภายนอก ; docs/10-project-status-and-plan.md (สถานะการวัด CER)
- **ความสัมพันธ์:** เรียกใช้ `readers/lines.py` (`normalize_thai`) · ถูกใช้โดย `evaluation/__init__.py`, `evaluation/report.py` · ทดสอบโดย tests/test_evaluation_cer.py

## src/fin_extractor/evaluation/latency.py
- **หน้าที่:** สรุปเวลาประมวลผลต่อเอกสาร (วินาที)
- **หลักการทำงาน:** `latency_summary` คืน n, mean, p50, p95 ; percentile แบบ nearest-rank: ค่าอันดับ ceil(p/100 x n) ของข้อมูลเรียงน้อยไปมาก (`_nearest_rank`) ไม่สอดแทรกค่า จึงเป็นค่าที่วัดได้จริง ; เวลาติดลบ = `ValueError` ; ไม่มีข้อมูล = None ทุกช่อง (ไม่ใช่ 0)
- **อ้างอิง:** ออกแบบเองของโครงงาน (วิธี nearest-rank ตามที่ docstring ระบุ ไม่มีแหล่งอ้างอิงเฉพาะ)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `evaluation/__init__.py`, `evaluation/report.py` · ทดสอบโดย tests/test_evaluation_latency.py

## src/fin_extractor/evaluation/report.py
- **หน้าที่:** สร้างรายงานผลวัดเป็น Markdown สำหรับลงเล่ม พร้อมจำนวนตัวอย่างทุกตัวเลข
- **หลักการทำงาน:** `report(outcomes, cer_pairs, seconds)` ประกอบสามหัวข้อ: field accuracy (จาก `groundtruth.summarize` นิยามเดียวกับ scripts/eval/score_groundtruth.py แสดง accuracy = ถูก / ช่องที่เอกสารมีค่า, จำนวนไฟล์, ถูก/ผิด/ไม่ได้ค่า, spurious), CER เฉลี่ยต่อเอกสาร (n), latency (mean/p50/p95 nearest-rank, n) ไม่มีข้อมูลเขียน "ไม่มีข้อมูล" ไม่ใส่ 0 หรือ nan และไม่พิมพ์ค่าฟิลด์/ข้อความของเอกสาร พิมพ์แต่จำนวนและอัตรา
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก ; docs/10-project-status-and-plan.md
- **ความสัมพันธ์:** เรียกใช้ `evaluation/cer.py`, `evaluation/latency.py`, `groundtruth.py` · ถูกใช้โดย `evaluation/__init__.py`, `scripts/eval/evaluate_report.py` · ทดสอบโดย tests/test_evaluation_report.py · ข้อมูลเข้า: outcomes (ผลเทียบเฉลย), คู่ (เฉลย, ผลอ่าน), รายการวินาที ; ออก: สตริง Markdown
