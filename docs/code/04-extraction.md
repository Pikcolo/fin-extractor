# ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/)

## ภาพรวมกลุ่ม
กลุ่มนี้คือขั้นที่ 5 ของ pipeline: รับข้อความดิบจากตัวอ่าน OCR (Markdown / ตาราง HTML) แปลงเป็นบรรทัด แล้วสกัดเป็น `InvoiceData` ด้วย rules (regex + ป้ายคำ) เป็นหลัก มี LLM เป็นทางเลือก (โหมด hybrid ให้ rules นำ LLM เติมเฉพาะช่องที่ยังไม่เสร็จและต้องผ่านด่านก่อนรับ) และมีส่วนอ่านกรอบเลข (ช่องกรอกเลขทีละหลักในภาพ) เพื่อเติมเลขภาษี/ฟิลด์รหัสของเอกสาร ผลทุกอย่างส่งต่อให้ขั้น validation/evidence/decision (ไม่อยู่ในกลุ่มนี้) รายละเอียดเชิงแนวคิดอยู่ที่ docs/05-extraction.md

```
ข้อความดิบ (markdown/HTML) --markdown_to_lines/chunk_lines--> บรรทัด + รหัส section
  --> rule_extractor.extract_fields (+ item_table, core_labels, party_blocks, profile_extractor) --> InvoiceData
  --> [ทางเลือก] llm_extractor (prompts) --> hybrid.merge_llm (ด่านตรวจ) --> InvoiceData รวม
ขั้น ocr: ภาพ final --sections/combs.py: comb_tax_id.read_page_combs (+ read_label_text)--> <ไฟล์>_p1.combs.json
ขั้น extract: load_combs --> pipeline.apply_combs (comb_field.decide_field) --> เติม tax_id / document_fields + IndependentEvidence
```

## src/fin_extractor/extraction/__init__.py
- **หน้าที่:** re-export ฟังก์ชันสาธารณะของ rule_extractor
- **หลักการทำงาน:** `__all__ = ["extract_fields", "lines_with_chunks", "markdown_to_lines"]` ไม่มี logic
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ rule_extractor · ถูกใช้โดย pipeline.py และเทสต์หลายไฟล์ (test_amount_cells, test_core_labels, test_doctypes, test_evidence, test_extraction_validation, test_item_table, test_patterns ฯลฯ ตามกราฟ import)

## src/fin_extractor/extraction/patterns.py
- **หน้าที่:** regex และตัว normalize กลางของข้อมูลการเงินไทย (เลขภาษี วันที่ ยอดเงิน) ที่ทุกไฟล์ในกลุ่มใช้ร่วมกัน
- **หลักการทำงาน:** `TAX_ID_RE` จับเลข 13 หลักที่อาจมีขีด/ช่องว่างคั่น, `normalize_tax_id`/`find_tax_ids` · `AMOUNT_RE` ต้องมีทศนิยม 2 ตำแหน่งหรือ comma หลักพัน (กันจับ "7" ของ VAT 7%), `find_amounts`, `parse_amount` (ผ่าน `str` เสมอ ไม่ใช้ `Decimal(float)`), `fix_ocr_numbers` (แก้ "106,250 .00" และ "1,234:50"), `find_numbers` + `BAHT_SATANG_RE` (ตารางบาท|สตางค์) ใช้ตรวจว่าค่าปรากฏในข้อความจริง · วันที่: `DATE_PATTERNS` 4 แบบ (ymd, dmy, เดือนไทย, เดือนอังกฤษ), `_normalize_year` (ปี >= 2400 ถือเป็น พ.ศ. ลบ 543; ปี 2 หลักเลือกระหว่าง พ.ศ./ค.ศ. ที่ใกล้ปีปัจจุบัน), `parse_date`, `find_dates` · `TAX_ID_LABEL_RE` (ป้ายเลขภาษี) ใช้ร่วมกับ comb_field
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "Regex สำคัญ (patterns.py)" · เป็น regex ของโครงงานเอง ไม่ได้อ้างมาตรฐานภายนอก
- **ความสัมพันธ์:** ไม่ import โมดูลของโปรเจกต์ (มีแต่ stdlib) · ถูกใช้โดย comb_field, comb_tax_id, core_labels, item_table, llm_extractor, party_blocks, profile_extractor, rule_extractor, sections/coverage.py, validation/checks.py, validation/evidence.py, validation/script_check.py, scripts/demo/ocr_demo_app.py, scripts/demo/review.py · ทดสอบโดย tests/test_patterns.py

## src/fin_extractor/extraction/rule_extractor.py
- **หน้าที่:** ตัวสกัดหลักแบบ rules: จากบรรทัดข้อความ (และข้อความดิบถ้ามีตาราง HTML) ได้ `InvoiceData` ทั้งชุด เร็ว อธิบายได้ แต่เปราะกับ layout แปลก
- **หลักการทำงาน:** `markdown_to_lines` (normalize ไทย, ตัด escape ของ markdown, แถวตาราง = 1 บรรทัดคั่นช่องด้วย ` | `), `chunk_lines`/`lines_with_chunks` (อ่านคอมเมนต์ `<!-- sNN kind -->` เป็นรหัส section ต่อบรรทัด, ท่อน `repeat-header` ตัดหัวตารางที่ซ้ำ, ท่อน `supplement` แยกไว้) · `extract_fields` วนทีละบรรทัด: ชนิดเอกสาร (`kind_of`), ฝั่งผู้ซื้อเริ่มเมื่อเจอ `BUYER_RE` (ตัดป้ายสำเนา `COPY_MARK_RE` ก่อน) ก่อนหน้านั้นเป็นผู้ขาย, ชื่อผู้ขาย = บรรทัดบริษัทแรก (`COMPANY_RE`), เลขภาษีรับเฉพาะที่ผ่าน checksum, สาขา (`HEAD_OFFICE_RE`, `BRANCH_NO_RE`, `ISSUING_BRANCH_RE` ที่ชนะเสมอสำหรับผู้ขาย), วันที่, ยอดเงินจาก `_line_amounts`/`_cell_label` ตามลำดับ `AMOUNT_FIELDS` (เจาะจงก่อน; "Total"/"รวม" เปล่า ๆ เป็นยอดย่อยถ้ามาก่อน VAT/ยอดย่อย เป็นยอดรวมถ้ามาหลัง; ป้ายยาวเกิน `MAX_SUBTOTAL_LABEL`=30 ไม่รับเป็นยอดย่อย; ป้ายเดียวตามด้วยหลายค่าที่จับคู่ไม่ได้ = ไม่เดา) · ตามด้วย `_find_invoice_no` (เลือกป้ายเจาะจงสุด), `_find_book_no`, `derive_total`, ที่อยู่ (`assign_addresses`, `fill_vendor_address`, `strip_contact`), `unmix_parties`; รายการสินค้าใช้ `table_items` ถ้ามีตาราง HTML ไม่งั้น `_extract_items` ทีละบรรทัด · regex ส่วนใหญ่ตั้งจากตัวอย่างบนสแกนทดสอบตามคอมเมนต์ในไฟล์; ชนิดเอกสารอ่านจาก `document_kinds` ใน configs/default.yaml ผ่าน `default_kinds()` (lru_cache)
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5A (ลำดับการจำแนกบรรทัดยอดเงิน, หยิบค่าให้ป้าย, Items, เลขที่เอกสาร) · คอมเมนต์ในไฟล์อ้างประกาศอธิบดีกรมสรรพากร ฉ.39 ข้อ 8 เรื่องคำย่อ/รูปแบบสาขา ("สนญ" "HO" "HQ", "สาขาที่ ..", "Branch No. ..") ซึ่งยังไม่ได้ตรวจต้นฉบับประกาศ
- **ความสัมพันธ์:** เรียกใช้ config, doctypes, readers/lines, schema, validation/tax_id, item_table, patterns · ถูกใช้โดย `__init__`, item_table (lazy import `_cell_label` ในฟังก์ชัน `_is_summary` กันวน), llm_extractor, party_blocks, profile_extractor, pipeline.py, sections/read.py, scripts/demo/ocr_demo_app.py และเทสต์จำนวนมาก (test_amount_cells, test_branch_forms, test_coverage, test_hybrid ฯลฯ) · เข้า: ข้อความดิบ/บรรทัด · ออก: `InvoiceData`

## src/fin_extractor/extraction/item_table.py
- **หน้าที่:** อ่านรายการสินค้าจากตาราง HTML ในข้อความดิบตามหัวคอลัมน์ แทนการเดาทีละบรรทัด (ตัวแบบบรรทัดไม่รู้ว่าเลขไหนอยู่คอลัมน์ไหน)
- **หลักการทำงาน:** `parse_tables` (แยก table/tr/td-th, ขยาย colspan เป็นหลายช่อง) → `_header_roles` ถือเป็นแถวหัวเมื่อไม่มียอดเงินและมีทั้งบทบาท description และ amount; บทบาทจาก `COLUMN_ROLES` (ตัวแรกที่ตรงชนะ: amount, unit_price, uom, qty, discount, code, no, description; ช่องต่อของหัว colspan ที่เป็นยอดเงิน = `satang`) → แถวหลังหัวคือรายการจนเจอแถวสรุป (`_is_summary`: ป้ายยอดเงินสั้น หรือจำนวนเงินตัวอักษร `_WORDS_AMOUNT_RE`) ซึ่งปิดตาราง → `_items_of_row` (ต่อสตางค์ด้านล่างเข้าบาท, ช่องเดียวหลายค่าแยกเป็นหลายรายการเมื่อทุกคอลัมน์ตัวเลขนับเท่ากัน) · `table_items` คืน `None` = ไม่มีตาราง HTML (ใช้ตัวแบบบรรทัด), `[]` = มีตารางแต่ไม่มีตารางรายการ (ไม่เดาจากบรรทัด)
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "Items" · ออกแบบเองของโครงงาน คำในหัวตารางมาจากเอกสารจริงตามคอมเมนต์ในไฟล์
- **ความสัมพันธ์:** เรียกใช้ patterns, readers/lines, schema, rule_extractor (lazy) · ถูกใช้โดย rule_extractor · ทดสอบโดย tests/test_item_table.py

## src/fin_extractor/extraction/core_labels.py
- **หน้าที่:** อ่านชื่อผู้ซื้อ/ผู้ขาย (`buyer.name`, `vendor.name`) จากคู่ป้าย→ค่าที่พิมพ์บนเอกสาร (เช่น ใบสำคัญรับเงิน, 50 ทวิ) และแยก "(สำนักงานใหญ่)" ไปช่องสาขา
- **หลักการทำงาน:** ป้ายมาจาก config (`core_labels`, ทับต่อชนิดได้) ไม่ฝังในโค้ด; `_read` หาป้าย (`alias_regex`) ในแต่ละบรรทัด → `_clean` (ข้ามเซลล์ว่าง/เซลล์ป้ายล้วน, ตัดคำนำหน้าที่ OCR ต่อติด `_PREFIX`, ตัดที่คำหยุดแรก `_STOP`/เลขที่บ้าน/วงเล็บคำกำกับ/เลขภาษี) → `_valid` (ไม่ว่าง ต้องมีตัวอักษร ไม่ใช่รหัส ไม่ขึ้นต้นด้วยป้ายอื่น) ไม่ผ่านลองบรรทัดถัดไปตาม `next_line`/`next_line_caption` ของ `FieldSpec` · ไม่เจอหรือไม่ผ่าน = ไม่มีค่า · `split_branch`, `extract_party_name`
- **อ้างอิง:** docs/05-extraction.md · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, patterns · ถูกใช้โดย llm_extractor (`split_branch`), party_blocks (`_read`, `split_branch`), pipeline.py, validation/evidence.py · ทดสอบโดย tests/test_core_labels.py, tests/test_summary_amounts_and_vendor_block.py

## src/fin_extractor/extraction/party_blocks.py
- **หน้าที่:** อ่านผู้ขาย/ผู้ซื้อจากบล็อกที่ฟอร์มพิมพ์ป้ายแยกฝ่ายไว้ (ตอนนี้ 50 ทวิ) ซึ่งฝ่ายถูกกำหนดด้วยป้ายบล็อก ไม่ใช่ตำแหน่ง
- **หลักการทำงาน:** `split_blocks` (บล็อกเริ่มที่บรรทัดที่ขึ้นต้นด้วยป้ายฝ่าย ใช้อันแรก; จบที่บล็อกอีกฝ่ายหรือคำสิ้นสุด `blocks.end`) → `_read_party`: เลขภาษี = เลข 13 หลักแรกในบล็อกที่ผ่าน checksum, ชื่อ = ใช้ `core_labels._read` กับป้าย "ชื่อ" (ข้ามบรรทัดขึ้นต้น "(" ซึ่งเป็นคำแนะนำฟอร์ม, ตัดจุดไข่ปลา) แล้ว `split_branch` · `fill_party_blocks` ตั้ง vendor/buyer ใหม่ทั้งก้อน ไม่คงค่าตามตำแหน่ง; ถ้าบล็อกแรกได้เลขไม่ครบ ลองบรรทัดป้ายที่ซ้ำภายหลัง · `tax_id_hints`: ฝ่ายที่ไม่มีเลขผ่าน checksum แต่บล็อกมีเลข 11-13 หลัก ให้คำใบ้ (กรณี 12 หลักและเป็นนิติบุคคล เสนอเติม 0 นำหน้าเมื่อผ่าน checksum) แต่ไม่เติมค่าให้เอง
- **อ้างอิง:** docs/05-extraction.md · ออกแบบเองของโครงงาน (ที่มาของรูปแบบเลขนิติบุคคลขึ้นต้น 0 ที่คอมเมนต์อ้างถึง ยังไม่ได้ตรวจแหล่งต้นฉบับ)
- **ความสัมพันธ์:** เรียกใช้ doctypes, core_labels, patterns, rule_extractor (`COMPANY_RE`), schema, validation/tax_id · ถูกใช้โดย pipeline.py · ทดสอบโดย tests/test_party_blocks.py, tests/test_tax_id_hints.py

## src/fin_extractor/extraction/profile_extractor.py
- **หน้าที่:** สกัดฟิลด์เฉพาะชนิดเอกสาร (`document_fields`) และหมายเหตุ (`remark`) ตามโปรไฟล์ใน doctypes.py
- **หลักการทำงาน:** `normalize_value` ตามชนิดฟิลด์ (money, date, tax_id, percent เช่น 7% → 0.07, code ต้องมีตัวเลข, text) · `extract_document_fields`: ต่อ alias ตามลำดับความสำคัญ ป้ายแรกที่อ่านค่าได้ชนะ (`_read_value`: money รองรับ `nth`/`of` ถ้าจำนวนยอดในบรรทัดไม่ครบตาม `of` = ไม่ให้ค่า, text ตัดที่ป้ายของฟิลด์อื่น) · `extract_remark`: บรรทัดรูป "ป้าย: ค่า" (`_KV` ป้ายไม่เกิน 40 ตัวอักษร ค่านี้วัดจากชุดสแกนทดสอบตามคอมเมนต์ในไฟล์ และผูกกับชุดข้อมูลนั้น) ที่ไม่ใช่ป้ายของช่องใด และไม่ซ้ำค่าที่สกัดไว้ (`dedupe_remark`) · `extract_unmapped`: บรรทัดที่มียอดเงิน/วันที่/เลขภาษีผ่าน checksum ที่ไม่ตรงค่าใดที่สกัดไว้ เก็บเป็น remark ชนิด `unmapped` ป้าย `UNMAPPED_LABEL` แทนการทิ้ง
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "remark: ข้อมูลสำคัญที่ไม่มีช่อง ไม่ถูกทิ้ง" · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, patterns, rule_extractor (regex ป้ายต่าง ๆ), schema, validation/tax_id · ถูกใช้โดย llm_extractor (`normalize_value`), pipeline.py · ทดสอบโดย tests/test_doctypes.py, tests/test_unmapped_remark.py

## src/fin_extractor/extraction/prompts.py
- **หน้าที่:** เก็บ prompt ของ LLM ตัวสกัดไว้ที่เดียวเพื่อปรับจูนง่าย
- **หลักการทำงาน:** `EXTRACTION_SYSTEM_PROMPT` (ตอบเป็น JSON เท่านั้น ห้ามเดา/คำนวณ ใส่ null ถ้าไม่พบ, นิยาม vendor/buyer, tax_id 13 หลักติดกัน, วันที่ ค.ศ. YYYY-MM-DD ลบ 543 ถ้า พ.ศ., นิยามยอดเงินแต่ละช่อง, remark เป็น label/value) และ `extraction_user_prompt(document_text, json_schema, document_kind, known, focus)` ประกอบ schema + บริบทค่าที่รู้แล้ว + ช่องที่ต้องหาเป็นพิเศษ + เนื้อหาใน `<document>`
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5B · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** ไม่ import โมดูลของโปรเจกต์ · ถูกใช้โดย llm_extractor และ tests/test_tax_id_hints.py

## src/fin_extractor/extraction/llm_extractor.py
- **หน้าที่:** ให้ LLM แปลงข้อความ OCR เป็น JSON ตาม schema แล้ว normalize ให้เป็น `InvoiceData` (ผลยังต้องผ่าน validation เสมอ เพราะ LLM อาจแต่งตัวเลข)
- **หลักการทำงาน:** `profile_schema(profile, only)` สร้าง JSON schema ที่เล็กลงตามโปรไฟล์ (ตัดช่อง not_applicable, ใส่คำอธิบายบทบาท party_blocks, เพิ่ม `document_fields` ตามฟิลด์โปรไฟล์, `only` = ถามเฉพาะ property ที่ยังไม่เสร็จ) · `LLMExtractor.extract(text, profile, only, known, focus)` เรียก `ChatClient.chat(..., json_mode=True)` → `_parse_json` (ตัด code fence, fallback จับ `{...}`) → `normalize_llm_output` (tax_id 13 หลัก, ตัดเบอร์โทรจากที่อยู่, แยกสาขาจากชื่อผู้ซื้อ, parse วันที่/ยอดเงิน, vat_rate 7 → 0.07, items, remark, document_fields ผ่าน `normalize_value`; คีย์ที่ไม่ผ่านเก็บเป็นหมายเหตุ) → `InvoiceData.model_validate` ตอบไม่ตรง schema = `ValueError` · ต้องตั้ง `llm_extractor.model` ใน config
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5B (LLM → JSON) · ใช้ pydantic (validation) และ `llm_client.ChatClient` ของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, core_labels, patterns, profile_extractor, prompts, rule_extractor (`strip_contact`), llm_client, schema · ถูกใช้โดย pipeline.py · ทดสอบโดย tests/test_core_labels.py, test_doctypes.py, test_evidence.py, test_field_registry.py, test_party_blocks.py, test_summary_amounts_and_vendor_block.py

## src/fin_extractor/extraction/hybrid.py
- **หน้าที่:** รวมผล rules กับ LLM แบบ rules นำ: LLM ถูกถามเฉพาะช่องที่ยังไม่เสร็จ และค่าที่ได้ต้องผ่านด่านก่อนรับ
- **หลักการทำงาน:** `unresolved_keys` = ช่องที่ชนิดเอกสารต้องมีแต่ว่าง + ช่องที่อยู่ใน check ที่ไม่ผ่าน (ไม่มีเกณฑ์ตัวเลขตั้งเอง) · `known_context` ส่งค่าที่ rules ได้และไม่ติดใจให้ LLM เป็นบริบท · `merge_llm` รับค่าจาก LLM เฉพาะช่องที่ยังไม่เสร็จ/ว่าง และปัดเมื่อ: ไม่ปรากฏในข้อความ (`field_grounding`), รูปสาขาไม่ถูก, เลขภาษีไม่ผ่าน checksum, ชื่อ/เลขภาษี/ที่อยู่ซ้ำกับอีกฝ่าย (`_other_party_has`); รายการสินค้ารับทั้งชุดหรือไม่รับเลย; ยอดเงิน/รายการที่ทำให้คะแนน check รวม (`score`) แย่ลงกว่า rules ล้วนถูกทิ้ง · คืน (ผลรวม, คีย์ที่รับ, [(คีย์, เหตุผลที่ปัด)], ผลเทียบสองแหล่ง `agree`) · remark ใช้ของ rules เท่านั้น
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5D (แบบ hybrid ทดลอง, `--llm hybrid`) พร้อมผลวัดบนสแกนจริง
- **ความสัมพันธ์:** เรียกใช้ doctypes, schema, validation/evidence, validation/scoring, validation/tax_id · ถูกใช้โดย pipeline.py · ทดสอบโดย tests/test_hybrid.py, tests/test_field_registry.py

## src/fin_extractor/extraction/comb_field.py
- **หน้าที่:** ตัดสินว่ากรอบเลขแต่ละกรอบในภาพเป็นฟิลด์ไหน จากป้ายข้างกรอบเลขและรูปของเลขที่อ่านได้ (`combs.mode = auto`) ไม่ผูกแบบฟอร์ม
- **หลักการทำงาน:** `decide_field` ลำดับตัดสิน (ตัวแรกที่ตรงชนะ): (1) mode ระบุฟิลด์เอง → ฟิลด์นั้น (`mode`) (2) ป้ายตรงป้ายที่ระบบรู้ (`TAX_ID_LABEL_RE` และ alias ของฟิลด์โปรไฟล์ชนิด `FILLABLE_TYPES` = code, tax_id) → `label matched`; ป้ายตรงหลายอัน = อันที่จบใกล้กรอบเลขที่สุด เสมอกัน = เลขภาษี (3) ไม่มีป้ายแต่ได้เลขผ่าน checksum เลขภาษี → `tax_id` (`checksum shape`) (4) นอกนั้น `unknown` ไม่เติม ให้คำใบ้ · `label_boxes` สร้างแถบป้าย 2 แถบสูงเท่ากรอบเลข (ซ้ายก่อน แล้วเหนือกรอบเลข) และ `read_label_text` อ่านแถบซ้ายก่อน หยุดเมื่อพบป้ายเลขภาษี · ผลเป็น `CombDecision(field, reason, label, detail)` · ความสูงแถบเลือกเพราะบรรทัดข้อความหนึ่งบรรทัดสูงใกล้เคียงช่อง (เหตุผลเชิงโครงสร้าง ยังไม่ได้วัด ตามคอมเมนต์ในไฟล์) · ไม่มีเกณฑ์ตัวเลขอื่น
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "เลขภาษีจากกรอบเลขช่องตัวเลข: เติมฟิลด์จริง" · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, patterns, validation/tax_id · ถูกใช้โดย comb_tax_id (lazy import `read_label_text` ใน `read_page_combs`), pipeline.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_comb_field.py · เข้า: ภาพ + `CombRead` + โปรไฟล์ · ออก: `CombDecision`

## src/fin_extractor/extraction/comb_tax_id.py
- **หน้าที่:** อ่านค่าจากกรอบเลข (กี่ช่องก็ได้) แล้วกระทบยอดกับเลขภาษีที่สกัดจากข้อความ: เติมเมื่อค่าเดิมว่าง/ผิด checksum และสร้างคำใบ้/สัญญาณหลักฐานอิสระ
- **หลักการทำงาน:** `CombRead` (digits, bad_cells, empty, text, label_text, n_cells, decision) · `read_comb_row` อ่านทั้งแถวเป็นภาพบรรทัดเดียวด้วย reader ที่ส่งเข้ามา (CPU ไม่แตะ GPU) ตัดทุกอย่างที่ไม่ใช่เลข แปลงเลขไทย ได้ครบจำนวนช่อง (`cell_has_digit`) จึงนับเป็นค่า ไม่ครบ = ไม่มีค่าและชี้ช่องว่างใน `bad_cells` ไม่มีช่องที่มีเลขเลย = กรอบเลขว่าง (ไม่เรียก reader) · `read_comb` (อ่านทีละช่อง) ยังมีอยู่ ตามคอมเมนต์ในไฟล์ทีละช่องอ่านได้ราว 9/13 ส่วนทั้งแถว 13/13 บนตัวอย่าง 001307 · `read_page_combs` ใช้ `comb_contour.find_combs` (import ในฟังก์ชัน) · `reconcile_tax_id`: เติมเมื่อค่าเดิมว่าง/ไม่ผ่าน checksum และเลขจากกรอบเลขผ่าน checksum; ค่าเดิมที่ผ่าน checksum ไม่ถูกแทนที่ (ต่างกัน = คำใบ้ระบุช่องที่ต่าง) · `comb_hint` โหมดคำใบ้อย่างเดียวไม่เปลี่ยนค่า · `comb_signal` คืน `IndependentEvidence` สถานะ `one_sided` / `agree` (ไม่ได้แปลว่าถูก) / `disagree`
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "เลขภาษีจากกรอบเลขช่องตัวเลข: เติมฟิลด์จริง" · checksum ใช้ `validation/tax_id.py` ของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ comb_field, patterns, schema, sections/regions (`comb_contour`, lazy ใน `read_page_combs`), validation/tax_id · ถูกใช้โดย sections/combs.py (`CombRead`, `read_page_combs` ในขั้น ocr ของ flow หลัก), pipeline.py (apply_combs), scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_comb_extraction.py, test_comb_field.py, test_evidence_signals.py, test_sections_combs.py · เข้า: ภาพหน้า + ฟังก์ชัน reader · ออก: `CombRead`, ค่าเลข/คำใบ้/`IndependentEvidence`
