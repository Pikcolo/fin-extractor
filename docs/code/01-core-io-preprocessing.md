# แกนกลาง, การโหลดไฟล์ และ preprocessing

## ภาพรวมกลุ่ม

กลุ่มนี้เป็นโครงของทั้งระบบ: `config.py` โหลด `configs/default.yaml`, `paths.py` กำหนดที่เก็บข้อมูลทุกขั้นที่เดียว, `io/` อ่านไฟล์ภาพ/PDF เป็นภาพ BGR, `preprocessing/` ปรับภาพ (หมุนทิศ, แก้เอียง ฯลฯ) และ `stages.py` ห่อสองอย่างหลังนี้พร้อมแคชผลไว้ใน `02_preprocess/.../final/` ให้ทุก engine ใช้ร่วมกัน ส่วน `cli.py` เป็นจุดเข้าของคำสั่งทั้งหมด, `pipeline.py` เป็นตัวประสานขั้นสกัด (ข้อความดิบ -> `ExtractionResult`), `schema.py` เป็นสัญญาข้อมูล JSON ของผล และ `runs.py` เขียน `manifest.json` ของแต่ละรัน

```
ไฟล์ .pdf/.jpg/.png (01_input/<dataset>/)
  -> io.loader (load_pages) -> preprocessing.preprocess -> 02_preprocess/<dataset>/<profile>/{final,steps}/ (+ .meta.json, settings.json)
  -> [sections / readers: OCR รายส่วน] -> 04_ocr/<dataset>/<engine>/<วิธี>/<ไฟล์>_p<หน้า>.md (+ .meta.json)
  -> stages.raw_pages/load_raw -> pipeline.FinanceOCRPipeline.process_raw -> 05_extract/.../<extractor>/<ไฟล์>_p<หน้า>.json (ตาม schema.py)
  ทุกคำสั่งเขียน manifest.json ผ่าน runs.Run · พาธทั้งหมดมาจาก paths.DataPaths
```

## src/fin_extractor/__init__.py
- **หน้าที่:** ประกาศแพ็กเกจและ `__version__ = "0.1.0"`
- **หลักการทำงาน:** มีแค่ docstring กับค่าเวอร์ชัน ไม่มีตรรกะ
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import อะไร · ถูกใช้โดย `runs.py` (เขียน `fin_extractor_version` ลง manifest) และเทสต์/สคริปต์ที่ import แพ็กเกจ (tests/test_cli_layout.py, test_field_registry.py, test_groundtruth.py, test_sections_combs.py, test_stages.py, scripts/demo/ocr_demo_app.py, scripts/eval/{evaluate_report,groundtruth_app,score_groundtruth}.py)

## src/fin_extractor/__main__.py
- **หน้าที่:** ทำให้รัน `python -m fin_extractor <คำสั่ง>` ได้
- **หลักการทำงาน:** `from .cli import main` แล้วเรียก `main()` ทันทีที่ถูกโหลด (ไม่มี guard `__name__`)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `cli.py` · ไม่มีไฟล์ใด import (เป็นจุดเข้า) · `cli.cmd_sections` เรียกไฟล์นี้เป็น subprocess (`sys.executable -m fin_extractor ... preprocess`) ซึ่งกราฟ import มองไม่เห็น

## src/fin_extractor/cli.py
- **หน้าที่:** บรรทัดคำสั่งของระบบ: `preprocess`, `extract`, `sections`, `regions`, `compare`, `decide`, `schema`
- **หลักการทำงาน:** `build_parser()` สร้าง argparse พร้อม subcommand แต่ละตัวผูก `set_defaults(func=cmd_*)`; `main()` ตั้ง stdout เป็น UTF-8 (กัน console Windows พังกับภาษาไทย) แล้วเรียก `args.func(args, load_config(args.config))`. `cmd_preprocess` วน `iter_input_files` -> `prepared_pages` และเขียน manifest ผ่าน `Run` (เตือนถ้า `meta.orientation_error`). `cmd_extract` สร้าง `FinanceOCRPipeline`, เลือก extractor (`rules`/`llm`/`hybrid`) แล้วอ่าน `.md` ดิบจาก `04_ocr` (`raw_pages`/`load_raw`) พร้อมผลกรอบเลขจาก `sections.combs.load_combs` เรียก `process_raw` และเขียน JSON ลง `05_extract`. `cmd_sections` เป็น flow หลัก 5 ขั้น `STAGES` (preprocess -> layout -> images -> ocr -> extract) เลือกช่วงด้วย `--from/--to`; ขั้น preprocess รันเป็น subprocess แยกเพราะ cuDNN ของ Paddle (ตัวตรวจทิศ) กับของ torch (OpenThai) อยู่ process เดียวกันไม่ได้ (ตามคอมเมนต์ในโค้ด); ค่าตั้งต้น `--layout regions` (variant บังคับเป็น `regions-luma`); ขั้น ocr ตามด้วยชั้นตรวจความครบ (`coverage`) และอ่านกรอบเลข. `cmd_schema` export `ExtractionResult.model_json_schema()` ไปที่ `schemas/invoice.schema.json`
- **อ้างอิง:** docs/00-setup-and-usage.md, docs/15-system-flow.md, docs/03-regions.md, docs/16-decision-engine.md (คำสั่ง `decide`)
- **ความสัมพันธ์:** imports `config, io, paths, runs, readers (ENGINES), stages` ที่ระดับโมดูล และ import แบบ lazy ในฟังก์ชัน: `pipeline`, `sections.build/flow/layout/read/coverage/combs/compare/regions.run`, `decision.cli`, `schema` (กราฟ static นับ lazy import ไว้ด้วย) · ถูกใช้โดย `__main__.py` · ทดสอบโดย tests/test_cli_layout.py, tests/test_sections_combs.py, tests/decision/test_decision_cli.py · อินพุต: ไฟล์/โฟลเดอร์ภาพ-PDF + ข้อความดิบใน 04_ocr · เอาต์พุต: ภาพ final, JSON ผลสกัด, manifest.json, schemas/invoice.schema.json

## src/fin_extractor/config.py
- **หน้าที่:** โหลดค่าตั้งต้นจาก YAML + `.env` และแปลงพาธให้อิงรากโปรเจกต์
- **หลักการทำงาน:** `PROJECT_ROOT = parents[2]` ของไฟล์; `load_config(path)` เรียก `load_dotenv(PROJECT_ROOT/.env)`, อ่าน `configs/default.yaml` แล้ว `_deep_merge` ไฟล์ที่ระบุ (dict ซ้อน dict รวมแบบลึก ค่าอื่นทับทั้งก้อน); `resolve_path` ทำพาธสัมพัทธ์ให้เป็นพาธใต้รากโปรเจกต์; `get_secret(env_name)` อ่าน env var (ไม่เก็บ secret ใน YAML)
- **อ้างอิง:** ใช้ไลบรารี PyYAML (`yaml.safe_load`) และ python-dotenv · ส่วนที่เหลือออกแบบเองของโครงงาน · ดู docs/00-setup-and-usage.md
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดยแทบทุกส่วน เช่น `cli.py`, `paths.py`, `llm_client.py`, api/app.py, readers/openthai*.py, sections/regions/run.py, extraction/rule_extractor.py, สคริปต์ใน scripts/demo และ scripts/eval และเทสต์จำนวนมาก (tests/test_paths.py, test_stages.py, test_doctypes.py ฯลฯ)

## src/fin_extractor/paths.py
- **หน้าที่:** ที่เดียวที่รู้ว่าข้อมูลแต่ละขั้นเก็บที่ไหน ห้ามโค้ดอื่นฝังพาธเอง
- **หลักการทำงาน:** `DataPaths(cfg)` อ่าน `paths.data_dir` (ค่าตั้งต้น `data`) และ `paths.folders` ทับชื่อโฟลเดอร์ใน `DEFAULT_FOLDERS` (`02_preprocess`, `03_sections`, `04_ocr`, `05_extract`, `etc/compare`, `etc/groundtruth`). เมธอด: `preprocess/preprocess_final`, `ocr_engine`, `raw_data` (04_ocr/<dataset>/<engine>/<วิธี>), `final` (05_extract/<dataset>/<engine>/<วิธี>/<extractor>), `sections/section_layout/section_images/section_regions`, `compare`, `groundtruth`; ไม่สร้างโฟลเดอร์เอง. ค่าคงที่ `FINAL_DIR="final"`, `STEPS_DIR`, `LAYOUT_DIR`, `IMAGES_DIR`, `REGIONS_DIR`, `DEFAULT_PROFILE="default"`. `dataset_of` = ชื่อโฟลเดอร์ของอินพุต; `slug` ตัด `.` หัวท้ายกัน `..` ไต่โฟลเดอร์. กติกา nest: ถ้าไฟล์อินพุตมากกว่า `NEST_OVER = 2` ผลของแต่ละไฟล์ไปอยู่ในโฟลเดอร์ย่อยชื่อไฟล์ (`nest_per_file`; `doc_dir` สำหรับผู้เขียน, `find_dir` สำหรับผู้อ่านที่รับได้ทั้งสองแบบ, `iter_results`). `font_path`/`model_dir` ชี้ `assets/fonts`, `models`
- **อ้างอิง:** docstring ของไฟล์อธิบายโครงโฟลเดอร์เต็ม · docs/15-system-flow.md · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.resolve_path` · ถูกใช้โดย `cli.py`, `stages.py`, `groundtruth.py`, api/runner.py, readers/paddle.py, sections/{build,combs,compare,coverage,crops,flow,read}.py และสคริปต์ scripts/eval/*, scripts/demo/ocr_demo_app.py, scripts/data/make_synthetic_samples.py · ทดสอบโดย tests/test_paths.py (และ test_groundtruth.py, test_sections_flow.py, test_sections_combs.py, test_api_integration.py)

## src/fin_extractor/stages.py
- **หน้าที่:** ขั้นร่วมของคำสั่ง preprocess/sections/extract: เตรียมภาพพร้อมแคช และอ่านข้อความดิบที่ OCR เก็บไว้
- **หลักการทำงาน:** `prepared_pages(path, cfg, profile_dir, steps, force, nest, orientation)` เป็น generator คืน (เลขหน้า, ภาพ, meta). ใช้ภาพที่เก็บไว้ได้เมื่อ `settings.json` ใน profile ตรงกับ `preprocess_settings(cfg)` (= `preprocessing` + `loader.pdf_dpi`), ไม่สั่ง `--force/--steps/--orientation` และมี `<stem>_p<i>.png` ครบทุกหน้า (นับจาก `page_count`) พร้อมอ่าน `.meta.json` ข้างภาพ; ถ้าตั้งค่าเปลี่ยนแต่ไม่ใส่ `--force` โยน `ValueError` (กันภาพต่างตั้งค่าปนกัน) ถ้า `--force` ล้าง `final/`+`steps/` ก่อน; จากนั้น `load_pages` -> `preprocess` -> `save_image` + เขียน meta (`meta_path_of`/`read_meta`) และ `save_steps` ถ้าขอ. `raw_pages(raw_dir, stem, ext)` ค้นไฟล์ `<stem>_p<N>.<ext>` เรียงตามหน้า; `load_raw` คืน (ข้อความ, meta จาก `.meta.json` ถ้ามี)
- **อ้างอิง:** docs/02-preprocessing.md, docs/15-system-flow.md · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `io` (+`io.loader.page_count`), `paths`, `preprocessing` · ถูกใช้โดย `cli.py`, sections/{build,combs,flow}.py, sections/regions/run.py, scripts/demo/comb_view_app.py, scripts/eval/measure_combs.py · ทดสอบโดย tests/test_stages.py, tests/test_sections_flow.py · ข้อมูลเข้า: ภาพ/PDF ต้นฉบับ, 04_ocr/*.md · ออก: 02_preprocess/<dataset>/<profile>/{final,steps}/, settings.json, *.meta.json

## src/fin_extractor/runs.py
- **หน้าที่:** เขียน `manifest.json` ของการรันหนึ่งครั้งไว้ข้างผลลัพธ์
- **หลักการทำงาน:** คลาส `Run` เป็น context manager: `__enter__` สร้างโฟลเดอร์, `add(**entry)` สะสมรายการไฟล์, `__exit__` เรียก `write_manifest("completed"|"failed")` ตามว่ามี exception หรือไม่. manifest เก็บ command, status, argv, input, เวลาเริ่ม/จบ (ISO), `fin_extractor_version`, `schema_version`, settings, preprocessing config และรายการไฟล์; รันซ้ำที่โฟลเดอร์เดิมเขียนทับ
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `__init__` (`__version__`), `schema.SCHEMA_VERSION` · ถูกใช้โดย `cli.py` · ทดสอบโดย tests/test_runs.py

## src/fin_extractor/schema.py
- **หน้าที่:** Data Contract: โมเดล pydantic ของผลลัพธ์ที่ทุก engine ต้องคืน (`ExtractionResult`) และต้นทางของ JSON Schema
- **หลักการทำงาน:** `SCHEMA_VERSION = "4.2"`. โมเดลหลัก: `InvoiceData` (vendor/buyer เป็น `Party` ที่ `tax_id` ตรง `^\d{13}$`, `items: LineItem`, ยอดเงินเป็น `Decimal` ปัดสตางค์ด้วย `_to_cents` แบบ ROUND_HALF_UP เฉพาะ `MONEY_KEYS`; `vat_rate/quantity/unit_price` ไม่ปัด; `document_fields` dict ของฟิลด์ประจำชนิด; `remark: ExtraField`), `ValidationCheck` (`passed=None` = ข้อมูลไม่พอตรวจ), `FieldEvidence` (ใช้ภายใน) -> `FieldReview` (ระดับ `missing|not_applicable|conflict|verified|unverified` + เหตุผล + `IndependentEvidence`), `DecisionSignals/FieldDecision/DecisionResult` (ผล decision engine), `RejectedValue`. `ExtractionResult` มี `review`, `status` (`ready|check|incomplete`), `decision` และ serializer `_drop_empty_extras` ตัด `ocr_confidence/raw_text/rejected/decision` ออกเมื่อว่าง. ทะเบียนชื่อฟิลด์กลาง `PARTY_KEYS`, `ITEM_KEYS`, `CORE_AMOUNT_KEYS`, `MONEY_KEYS` ให้ที่อื่นใช้แทนการฝังรายชื่อ. ประวัติเวอร์ชันอยู่ในคอมเมนต์ท้าย `SCHEMA_VERSION`. `model_conf`/`min_logprob` ยังไม่เก็บ เป็น null เสมอ (ตามคำอธิบายฟิลด์)
- **อ้างอิง:** docs/05-validation-output.md, docs/16-decision-engine.md, docs/draft-14-field-accuracy-no-labels-plan.md · ไลบรารี pydantic v2 (`model_json_schema`, `model_serializer`) · ส่วนที่เหลือออกแบบเองของโครงงาน
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `cli.py` (export schema), `runs.py`, `pipeline.py`, `groundtruth.py`, api/{models,store}.py, decision/*, extraction/*, validation/* และเทสต์จำนวนมาก (tests/test_field_registry.py ตรวจว่า schemas/invoice.schema.json ตรงกับโมเดล) · ข้อมูลออก: `schemas/invoice.schema.json` และ JSON ผลสกัดทุกไฟล์

## src/fin_extractor/doctypes.py
- **หน้าที่:** โปรไฟล์ชนิดเอกสาร: ฟิลด์เฉพาะชนิด, ฟิลด์ที่ต้องมี, check ที่ใช้ และการจำแนกชนิดจากข้อความ ทั้งหมดอ่านจาก config ไม่ฝังรายชื่อชนิดในโค้ด
- **หลักการทำงาน:** dataclass `FieldSpec` (type ต้องอยู่ใน `FIELD_TYPES` = text/code/money/date/tax_id/percent; `nth`/`of` สำหรับหลายยอดในบรรทัดเดียว; `words_of` ผูกช่องจำนวนเงินตัวอักษร), `PartyBlocks` (ฟอร์มที่บอกฝ่ายด้วยป้ายบล็อก), `Profile` (ตรวจใน `__post_init__` ว่า check อยู่ใน `KNOWN_CHECKS` และ `required/primary_amount` แบบ `document_fields.<key>` มีใน fields; `matches`, `party_labels`). `load_profiles` แปลงตาราง `document_types`; `load_kinds` สร้าง regex จาก `document_kinds` (alias ยอมให้มีช่องว่างแทรกด้วย `alias_regex`, `not_if` ฝังเป็น negative lookahead); `kind_of` เลือกชนิดแรกที่ตรง; `classify` จับ alias หลัง `squash` (ตัดช่องว่าง/`|`, casefold) โปรไฟล์แรกในไฟล์ที่ตรงชนะ ไม่ตรงลองเทียบชื่อ `document_type` ไม่เจอเป็น `GENERIC_PROFILE`. `KEY_FIELDS` = vendor.name, vendor.tax_id, invoice_no, date, total_amount (ค่า required ตั้งต้น). `load_core_labels/core_labels_for` รองรับเฉพาะ key `buyer.name`, `vendor.name`
- **อ้างอิง:** docs/05-extraction.md และคอมเมนต์ใน configs/default.yaml (ที่มาของ alias/ชนิด รวมถึงมาตรฐานที่ config อ้าง เช่น ETDA Rec. 3-2560 และ ม.86/4, 86/6 ของประมวลรัษฎากร สำหรับ `document_kinds`)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `pipeline.py`, extraction/{comb_field,core_labels,hybrid,llm_extractor,party_blocks,profile_extractor,rule_extractor}.py, decision/{adapter,engine,models,rules/field}.py, validation/{evidence,scoring}.py และสคริปต์ scripts/eval/*, scripts/demo/* · ทดสอบโดย tests/test_doctypes.py (และ test_comb_field.py, test_core_labels.py, test_hybrid.py ฯลฯ)

## src/fin_extractor/groundtruth.py
- **หน้าที่:** อ่าน/เขียนไฟล์เฉลย (ground truth) ที่คนกรอกในเครื่อง และให้คะแนนผลสกัดเทียบเฉลยทีละช่อง
- **หลักการทำงาน:** ไฟล์อยู่ที่ `etc/groundtruth/<dataset>/<ไฟล์>.json` (`gt_path/load_gt/save_gt`; ใต้ data/ จึงไม่ถูก commit); `result_path/load_result` หาผลสกัดจาก run แบบ `<engine>/<วิธี>/<extractor>`. `prefill` สร้างฉบับร่างจากผลสกัด. `normalize` ตามชนิดค่า (เงิน -> `Decimal.normalize`, วันที่ -> ISO, เลขภาษี -> ตัวเลขล้วน, ข้อความ -> ตัดช่องว่าง + `normalize_thai`); `outcome` ให้ `correct|wrong|missed|spurious|both_empty` แบบตรงเป๊ะ ไม่มีเกณฑ์ความคล้าย; `score` ให้ผลเฉพาะช่องที่มีคีย์ในเฉลย รวม `items.count` และ `items[i].<key>` เมื่อ `items_checked`; `summarize` คำนวณ `accuracy = correct / (correct+wrong+missed)` และนับ `spurious` แยก
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md, docs/10-project-status-and-plan.md (ยังไม่ได้ตรวจว่าเอกสารเหล่านี้กล่าวถึงไฟล์นี้ตรง ๆ) · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `paths`, `readers.lines.normalize_thai`, `schema` · ถูกใช้โดย evaluation/report.py, scripts/eval/{groundtruth_app,score_groundtruth,evaluate_report}.py, scripts/demo/{ocr_demo_app,review}.py · ทดสอบโดย tests/test_groundtruth.py, tests/test_field_registry.py

## src/fin_extractor/llm_client.py
- **หน้าที่:** client กลางเรียกโมเดลแชต (ตัวอ่าน Typhoon และ LLM ตัวสกัด) รองรับ 2 provider
- **หลักการทำงาน:** `ChatClient(cfg)` เลือก `provider`: `ollama` (native `/api/chat` ผ่าน httpx; ใช้ตัวนี้เพราะ endpoint แบบ OpenAI ของ Ollama ตั้ง `num_ctx` ไม่ได้ ตามคอมเมนต์) หรือ `openai` (OpenAI-compatible เช่น vLLM/Typhoon API; ใส่ `api_key` จาก `api_key_env` หรือ "not-needed"). `chat(messages, images, json_mode)` เข้ารหัสภาพด้วย `encode_image` (ย่อด้านยาวสุดตาม `max_image_side`, PNG base64) แนบกับ message สุดท้าย แล้วคืน `ChatResponse(content, finish_reason)`. ค่าตั้งต้นในโค้ด: temperature 0.0, `num_ctx` 16384, max_tokens 4096, timeout 300 (คีย์ config ดูหัวข้อ `typhoon`/`llm_extractor` ใน default.yaml ด้านล่าง); `openai`/`httpx` import แบบ lazy ใน `__init__`
- **อ้างอิง:** Ollama API (`/api/chat`) และ OpenAI Chat Completions API ตามที่ docstring อ้าง · docs/05-extraction.md (ส่วน LLM)
- **ความสัมพันธ์:** imports `config.get_secret`, cv2, numpy · ถูกใช้โดย extraction/llm_extractor.py และ readers/typhoon.py

## src/fin_extractor/pipeline.py
- **หน้าที่:** ตัวประสานขั้นสกัด: ข้อความดิบของหน้าหนึ่ง -> สกัดด้วย rules (และ LLM ถ้าเปิด) -> ตรวจ -> หลักฐานรายฟิลด์ -> `ExtractionResult` ไม่เรียก OCR/GPU
- **หลักการทำงาน:** `FinanceOCRPipeline(cfg, engine, use_llm, strategy)` โหลดโปรไฟล์/ชนิด/core_labels จาก config. `process_raw` -> `build_result`: `extract_traced` -> `_extract` (rules เสมอ: `extract_fields`, จำแนกโปรไฟล์ด้วย `classify`, `extract_document_fields`, `fill_party_blocks` ถ้าโปรไฟล์มี party_blocks, ชื่อจากป้าย, `unmix_parties`, `assign_addresses`, `derive_total`, remark). ถ้ามี LLM: strategy `winner` = สกัดแยกสองแหล่ง เลือกชุดที่ `_consistency` (ผ่าน - ไม่ผ่านของ check) ไม่ต่ำกว่า แล้ว `fill_missing` จากอีกฝั่ง; `hybrid` = rules นำ ถาม LLM เฉพาะช่องที่ยังไม่เสร็จและรับค่าที่ผ่านด่าน (`_extract_hybrid` -> extraction/hybrid.py). LLM ล่ม -> ถอยเป็น rules และตั้ง `llm_failed`. ต่อด้วย `apply_combs` (กรอบเลข: `decide_field`, เติมเลขภาษี/ฟิลด์ประจำชนิดเฉพาะค่าว่างหรือไม่ผ่าน checksum ไม่ทับค่าที่ผ่าน, ผูกฝ่ายตาม `comb_parties`), `assess` (`run_checks`, `decide_status`, `build_field_evidence`, คำใบ้เลขอ่านเพี้ยน), `review_from_evidence`, และ `apply_decision` ตาม `decision.mode` (`off|shadow|enabled`; enabled ทำ status เข้มขึ้นได้อย่างเดียว). ถ้าสถานะ `ready` แต่มีค่าจากตัวอ่านเสริมที่ไม่ verified บังคับเป็น `check`. ชื่อ engine ในผล = `<reader>+rules` หรือ `+llm` / `+rules+llm` (hybrid). กรอบเลข: `combs.mode` (`enabled:false` = off) และ `combs.min_cells` อ่านผ่าน `comb_mode/comb_min_cells`
- **อ้างอิง:** docs/05-extraction.md, docs/05-validation-output.md, docs/15-system-flow.md, docs/16-decision-engine.md, docs/03-regions.md (กรอบเลข)
- **ความสัมพันธ์:** imports ตามกราฟ: `doctypes`, `schema`, `readers` (`reader_label`, `readers.lines`), `extraction/*` (rule_extractor, hybrid, llm_extractor, profile_extractor, party_blocks, core_labels, comb_field, comb_tax_id), `validation/*` (checks, evidence, script_check, tax_id), `decision/*` · lazy: `extraction.llm_extractor.LLMExtractor` (เฉพาะเมื่อเปิด LLM), `extraction.comb_field` ใน `apply_combs`, `decision` ใน `apply_decision` · ถูกใช้โดย `cli.py` (lazy), sections/combs.py (`comb_mode`, `comb_min_cells`), scripts/demo/{ocr_demo_app,review}.py (api ผ่าน runner กราฟไม่แสดง import ตรง) · ทดสอบโดย tests/test_extraction_validation.py, test_hybrid.py, test_comb_extraction.py, test_comb_field.py, test_evidence*.py, test_stages.py, tests/decision/* ฯลฯ

## src/fin_extractor/io/__init__.py
- **หน้าที่:** re-export ฟังก์ชันของ `loader.py`
- **หลักการทำงาน:** export `SUPPORTED_EXTS, iter_input_files, load_pages, read_image, save_image` (`page_count` และ `pdf_page_count_from_bytes` ต้อง import จาก `io.loader` ตรง ๆ)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `io/loader.py` · ถูกใช้โดย `cli.py`, `stages.py`, preprocessing/pipeline.py, sections/{build,combs,coverage,crops,read}.py, sections/regions/run.py, สคริปต์ demo/eval, tests/test_stages.py ฯลฯ

## src/fin_extractor/io/loader.py
- **หน้าที่:** อ่าน/เขียนภาพและเรนเดอร์ PDF เป็นภาพ
- **หลักการทำงาน:** `read_image` ใช้ `np.fromfile` + `cv2.imdecode` แทน `cv2.imread` เพราะ `imread` บน Windows อ่านพาธภาษาไทยไม่ได้ (ตาม docstring) คืนภาพ BGR uint8; `save_image` ใช้ `imencode` + `tofile` และสร้างโฟลเดอร์แม่; `_render_pdf` ใช้ pypdfium2 เรนเดอร์ด้วย `scale = dpi/72` (dpi ตั้งต้น 300 จาก `loader.pdf_dpi`) แปลง RGB -> BGR; `load_pages` รองรับ `IMAGE_EXTS` (jpg/jpeg/png/tif/tiff/bmp/webp) และ pdf (นอกนั้น `ValueError`); `page_count` นับหน้า PDF โดยไม่เรนเดอร์; `pdf_page_count_from_bytes` นับหน้าจากไบต์ในหน่วยความจำ (ไฟล์เสีย -> `ValueError`); `iter_input_files` รับไฟล์เดี่ยวหรือโฟลเดอร์ (`rglob` เรียงชื่อ กรองตาม `SUPPORTED_EXTS`). `pypdfium2` import แบบ lazy ในฟังก์ชัน
- **อ้างอิง:** ไลบรารี OpenCV, NumPy, pypdfium2 · docs/01-input.md
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `io/__init__.py`, `stages.py`, api/app.py, scripts/demo/ocr_demo_app.py (api/app.py import `SUPPORTED_EXTS` และ `pdf_page_count_from_bytes` เพื่อตรวจนามสกุลและนับหน้า PDF ที่อัปโหลดเทียบ `api.max_pages`; ตรวจกับโค้ด 2026-12-17) · ข้อมูลเข้า: .pdf/.jpg/.png ฯลฯ, ออก: อาร์เรย์ภาพ/ไฟล์ภาพที่บันทึก · ทดสอบทางอ้อมผ่าน tests/test_stages.py, tests/test_groundtruth.py

## src/fin_extractor/preprocessing/__init__.py
- **หน้าที่:** re-export `PreprocessResult`, `preprocess` จาก `pipeline.py`
- **หลักการทำงาน:** ไม่มีตรรกะอื่น
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `preprocessing/pipeline.py` · ถูกใช้โดย `stages.py`, sections/build.py, sections/regions/run.py, scripts/demo/{ocr_demo_app,ocr_demo_worker}.py · ทดสอบโดย tests/test_preprocessing.py, tests/test_section_layout.py

## src/fin_extractor/preprocessing/pipeline.py
- **หน้าที่:** รวมขั้นปรับภาพตามค่า `preprocessing` ใน config และเก็บภาพรายขั้นไว้ debug
- **หลักการทำงาน:** `preprocess(img, cfg, keep_steps, orientation)` ลำดับ: เทา/คงสี (`keep_color`) -> `remove_streaks` (ถ้าเปิด; ต้องก่อนหมุน) -> `upscale` (`min_long_side`) -> ทิศ 0/90/180/270 (สั่งมือผ่าน `orientation` -> `meta.orientation_source="manual"`, ไม่งั้นถ้า `fix_orientation` เรียก `detect_orientation_checked`; ล้ม -> `meta.orientation_error` และใช้ 0) -> `deskew` (`max_skew_angle`) -> `crop_to_content` (`remove_borders`) -> `denoise` -> `clahe` -> `binarize`. `orientation` ที่ไม่ใช่ 0/90/180/270 โยน `ValueError`. คืน `PreprocessResult(image, steps, meta)` โดย meta มี `scale`, `orientation`, `skew_angle`, `streaks_removed` ฯลฯ; `save_steps` เขียน `<stem>_<ลำดับ>_<ชื่อขั้น>.png`. ค่าตั้งต้นใน config เปิดเฉพาะ upscale/orientation/deskew และคงสี
- **อ้างอิง:** docs/02-preprocessing.md (ผลวัดที่ใช้เลือกค่าตั้งต้น)
- **ความสัมพันธ์:** imports `io.save_image` และโมดูลพี่น้อง `binarize, clean, crop, enhance, orient, deskew` · ถูกใช้โดย `preprocessing/__init__.py` เท่านั้นตามกราฟ (ผู้เรียกอื่น import ผ่านแพ็กเกจ) · เข้า: ภาพ BGR + dict config, ออก: `PreprocessResult`

## src/fin_extractor/preprocessing/enhance.py
- **หน้าที่:** ฟังก์ชันปรับโทนพื้นฐาน: เทา, ขยาย, CLAHE
- **หลักการทำงาน:** `to_gray` (BGR -> เทา ถ้ายังไม่ใช่); `upscale(img, min_long_side)` ขยายด้วย INTER_CUBIC เมื่อด้านยาวสุดน้อยกว่าเกณฑ์ คืน (ภาพ, สเกล) (เกณฑ์ 0/ไม่ตั้ง = ไม่ขยาย); `clahe(img, clip_limit=2.0, tile=8)` เพิ่ม contrast เฉพาะที่ ภาพสีปรับเฉพาะช่อง L ใน LAB
- **อ้างอิง:** OpenCV `createCLAHE` · docs/02-preprocessing.md
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย preprocessing/{binarize,clean,crop,deskew,pipeline}.py, sections/build.py, sections/regions/{masks,run,tables}.py, scripts/demo/ocr_demo_app.py

## src/fin_extractor/preprocessing/orient.py
- **หน้าที่:** ตรวจทิศทั้งหน้า (0/90/180/270) ด้วยตัวจำแนกทิศของ Paddle แล้วหมุนตั้งตรง
- **หลักการทำงาน:** `_load_orientation_model` โหลดโมเดล `PP-LCNet_x1_0_doc_ori` ผ่าน `paddlex.create_model` (แคชใน global) โดยเรียก `prepare_paddle_env` และ `without_modelscope` เพื่อไม่ให้ torch ถูกโหลดพ่วง (cuDNN ชนกัน ตามคอมเมนต์); `detect_orientation_checked(img)` คืน (มุมที่ต้องหมุน = `(360 - label) % 360`, ข้อผิดพลาด) ถ้าโมเดลล้มคืน (0, ข้อความ) ไม่ใช่ 0 เงียบ ๆ เพราะภาพตะแคงจะผ่านขั้นถัดไปโดยไม่มีสัญญาณ; `rotate_orthogonal` หมุนด้วย `cv2.rotate`. (ผู้เขียนเอกสารไม่ได้รัน Paddle)
- **อ้างอิง:** PaddleX/PaddleOCR (โมเดล `PP-LCNet_x1_0_doc_ori` ตามชื่อในโค้ด) · docs/02-preprocessing.md
- **ความสัมพันธ์:** imports แบบ lazy `readers.paddle` (`prepare_paddle_env`, `without_modelscope`) และ `paddlex` · ถูกใช้โดย preprocessing/pipeline.py · ทดสอบโดย tests/test_preprocessing.py · เหตุที่ `cmd_sections` แยก preprocess เป็น subprocess มาจากข้อจำกัดของไฟล์นี้

## src/fin_extractor/preprocessing/deskew.py
- **หน้าที่:** ประมาณมุมเอียงเล็กน้อยด้วย projection profile แล้วหมุนแก้
- **หลักการทำงาน:** `estimate_skew` ย่อภาพให้ด้านยาว 1000 px, Otsu, ลองมุม coarse ทีละ 1 องศาในช่วง ±`max_angle` (ตั้งต้น 15) แล้ว fine ทีละ 0.1 รอบมุมที่ดีสุด; คะแนนของมุมคือผลรวมกำลังสองของผลต่างปริมาณหมึกระหว่างแถวติดกัน (บรรทัดตรงให้พีคคม); `rotate` ขยาย canvas ไม่ตัดมุมและเติมขาว; `deskew` คืน (ภาพ, มุม) และไม่หมุนถ้ามุมน้อยกว่า `min_angle` (0.1)
- **อ้างอิง:** วิธี projection profile (เทคนิคทั่วไป ตัวไฟล์ไม่อ้างบทความเฉพาะ) · docs/02-preprocessing.md
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py · ทดสอบโดย tests/test_preprocessing.py

## src/fin_extractor/preprocessing/clean.py
- **หน้าที่:** ลบสิ่งรบกวนจากการสแกน: เส้นสกปรกพาดขอบถึงขอบ และ denoise
- **หลักการทำงาน:** `streak_mask` หาแถบเทาจาง (เทาน้อยกว่า `STREAK_GRAY=230`) ต่อด้วย closing (kernel เป็นสัดส่วนความกว้างหน้า `STREAK_CLOSE`), open แนวนอนยาว >= 1/3 ของความกว้าง แล้วเก็บ component ที่แตะทั้งขอบซ้ายและขวา (ภายใน `STREAK_EDGE=0.03`) และเตี้ยกว่า `STREAK_MAX_H=0.02` ของความสูง ใช้กับภาพดิบก่อนหมุนเท่านั้น; `remove_streaks` ระบายขาวเฉพาะพิกเซลที่สว่างกว่า `STREAK_KEEP_DARK=110` (ข้อความดำที่เส้นพาดผ่านคงอยู่) คืน (ภาพ, จำนวนเส้น); `denoise(method)` = `median` (blur 3) | `nlmeans` | `bilateral` | none. ค่าคงที่มาจากการวัดบนสแกนชุดทดสอบตามคอมเมนต์ในไฟล์ ผลต่อ OCR ยังไม่ได้วัด จึงไม่เปิดเป็นค่าตั้งต้น
- **อ้างอิง:** docs/02-preprocessing.md · คอมเมนต์ในไฟล์อ้างโค้ด/บันทึกของโปรเจกต์ก่อนหน้า (learning/preprocess_finance ซึ่งไม่อยู่ใน repo นี้ ไม่ได้ตรวจ)
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py · ทดสอบโดย tests/test_preprocessing.py

## src/fin_extractor/preprocessing/crop.py
- **หน้าที่:** ตัดขอบว่าง/ขอบดำของสแกนออก (ปิดเป็นค่าตั้งต้น `remove_borders: false`)
- **หลักการทำงาน:** `crop_to_content(img, margin=20)`: Otsu แบบกลับสี, ลบ component ที่แตะขอบภาพ (ขอบดำสแกนเนอร์), หา bounding box ของหมึกที่เหลือ แล้วเผื่อ margin 20 px; ไม่มีหมึกเลย -> คืนภาพเดิม
- **อ้างอิง:** docs/02-preprocessing.md · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py · ไม่มีเทสต์ตรงใน tests/ ตามกราฟ

## src/fin_extractor/preprocessing/binarize.py
- **หน้าที่:** แปลงภาพเป็นขาวดำ (ปิดเป็นค่าตั้งต้น เพราะ Otsu ทิ้งตัวอักษรสีอ่อน)
- **หลักการทำงาน:** `binarize(img, method)`: `otsu` (blur 3x3 + Otsu), `adaptive` (Gaussian block 31, c 15), `sauvola` (T = mean*(1 + k*(std/r - 1)), window 25, k 0.2, r 128, คำนวณด้วย boxFilter), `none` คืนภาพเดิม, ชื่ออื่น `ValueError`
- **อ้างอิง:** Sauvola thresholding (สูตรใน docstring); OpenCV threshold/adaptiveThreshold · docs/02-preprocessing.md
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py, sections/build.py (วิธีภาพ `bin`), scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_preprocessing.py, tests/test_section_layout.py

## configs/default.yaml
- **หน้าที่:** ค่าตั้งต้นของทั้งระบบ; `load_config` อ่านไฟล์นี้เสมอแล้วรวมทับด้วย `--config <ไฟล์>` (deep merge) ตัวอย่างไฟล์ทับ: configs/docker.yaml
- **หลักการทำงาน:** โครงคีย์ระดับบนและผู้อ่าน (ตรวจจาก grep การเข้าถึง `cfg[...]`/`cfg.get(...)` ในโค้ด)
  - `paths` (`data_dir`, `folders` ไม่บังคับ): `paths.DataPaths`
  - `loader.pdf_dpi` (300): `stages.py` (เรนเดอร์ PDF + ใส่ใน settings.json), `cli.py`, sections/combs.py, sections/regions/run.py, scripts/demo/ocr_demo_app.py
  - `preprocessing` (`min_long_side`, `fix_orientation`, `deskew`, `max_skew_angle`, `denoise`, `clahe`, `binarize`, `remove_borders`, `keep_color`; `remove_streaks` ถูกคอมเมนต์ไว้ ปิดโดยปริยาย): `preprocessing/pipeline.py` ผ่าน `stages.py`; `runs.py` บันทึกลง manifest. ค่าที่เปลี่ยนทำให้ settings.json ของ profile ไม่ตรง ต้อง `--profile` ใหม่หรือ `--force`
  - `paddle`, `typhoon`, `openthai`, `openthai21`, `openthai-text`: ตัวอ่านใน `readers/__init__.make_reader` (ชื่อคีย์ = ค่า `--engine`; `openthai`/`openthai21` ใช้คลาสเดียวกัน); `reader_label` อ่าน `model_dir` สร้างชื่อ engine; `typhoon` ใช้ผ่าน `llm_client.ChatClient`; `openthai-text` ยังถูกใช้โดย readers/cell.py, sections/combs.py และชั้น coverage
  - `coverage_check` (`enabled`, `engine`): sections/coverage.py, scripts/demo/ocr_demo_app.py
  - `llm_extractor`: `pipeline.py` -> extraction/llm_extractor.py (ผ่าน `llm_client`)
  - `validation` (`amount_tolerance` 0.02, `default_vat_rate` 0.07): `pipeline.py`, decision/engine.py (ส่งต่อให้ `run_checks`)
  - `core_labels`: `doctypes.load_core_labels` (ผ่าน `pipeline.py`) -> extraction/core_labels.py
  - `document_kinds`: `doctypes.load_kinds` (ลำดับในไฟล์ = ลำดับความสำคัญ, `not_if`)
  - `combs` (`enabled`, `mode`: auto/off/tax_id/document_fields.<key>, `min_cells`): `pipeline.comb_mode/comb_min_cells`, sections/combs.py
  - `document_types` (`withholding_certificate`, `customs_receipt`, `payment_voucher`): `doctypes.load_profiles` ใช้ใน `pipeline.py`, decision/adapter.py, สคริปต์ eval/groundtruth; คีย์ย่อย `aliases/required/primary_amount/not_applicable/checks/fields/core_labels/party_blocks/comb_parties`
  - `decision` (`mode`: off/shadow/enabled, `disabled_rules`): `pipeline.apply_decision`, decision/engine.py, decision/cli.py
  - `api` (`timeout_s`, `max_upload_mb`, `max_pages`, `ttl_seconds`, `webhook.allowed_hosts`, `extractor`): api/app.py, api/runner.py (`extractor` อ่านด้วย `cfg.get("api", {}).get("extractor", "rules")`)
  - หมายเหตุ: `pipeline.py` อ่านคีย์ `extraction.strategy` (ตั้งต้น `winner`) แต่ default.yaml ไม่มีคีย์นี้ จึงใช้ค่าในโค้ด หรือ `--llm hybrid` ที่ส่ง strategy เข้ามาตรง ๆ
- **อ้างอิง:** คอมเมนต์ในไฟล์ (ที่มาของ alias/ชนิดเอกสาร/ค่าที่วัด เช่น ETDA Rec. 3-2560, ม.86/4, ม.86/6, ผลวัดใน docs/02-preprocessing.md, docs/04-openthai-ocr.md §7) · docs/00-setup-and-usage.md, docs/13-system-overview.md. ค่า `api.*` คอมเมนต์ระบุว่าผู้ใช้เลือกเอง ส่วน `decision` ไม่มี threshold ตัวเลข
- **ความสัมพันธ์:** อ่านโดย `config.load_config` เป็นหลัก · ไฟล์ทับใน repo: configs/docker.yaml (ไม่อยู่ในกลุ่มนี้); configs/regions/pipeline.yaml เป็นค่าของขั้น regions ซึ่งไม่ผ่านไฟล์นี้ (อ่านโดย sections/regions/run.py `RegionConfig` ซึ่งถูกใช้ต่อใน sections/coverage.py และ sections/combs.py และอ่านตรงโดย sections/graphics.py ดู 03-regions-layout.md)

## schemas/invoice.schema.json
- **หน้าที่:** JSON Schema ของผลสกัด (`ExtractionResult`) ให้ระบบปลายทางอ่านสัญญาข้อมูลโดยไม่ต้องรันโค้ด
- **หลักการทำงาน:** สร้างอัตโนมัติ ห้ามแก้มือ: `python -m fin_extractor schema [--out ...]` -> `cmd_schema` -> `ExtractionResult.model_json_schema()` เขียนด้วย `ensure_ascii=False, indent=2`. ระดับบนมี `required: [source_file, engine, data, status]`, `schema_version` ตั้งต้น "4.2" และ `$defs` ของ `DecisionResult, DecisionSignals, ExtraField, FieldDecision, FieldReview, IndependentEvidence, InvoiceData, LineItem, Party, RejectedValue, ValidationCheck` (ตรวจจากไฟล์จริง). ต้องสร้างใหม่ทุกครั้งหลังแก้ `schema.py` (ณ 2026-12-17 ไม่มีการแก้ค้างใน git status)
- **อ้างอิง:** มาตรฐาน JSON Schema ตามที่ pydantic v2 สร้าง · docs/05-validation-output.md
- **ความสัมพันธ์:** สร้างโดย `cli.cmd_schema` จาก `schema.py` · ถูกอ่านโดย tests/test_field_registry.py (ตรวจว่าตรงกับโมเดล) · ข้อมูลออกไปยังผู้ใช้ภายนอก
