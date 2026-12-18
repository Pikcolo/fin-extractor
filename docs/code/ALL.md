# เอกสารโค้ดรวม: อธิบายทุกไฟล์ในที่เดียว

สร้างอัตโนมัติจาก `01-…09-*.md` ด้วย `scripts/docs/build_code_reference.py` **อย่าแก้ไฟล์นี้ตรง ๆ** แก้ไฟล์รายกลุ่มแล้วรันสคริปต์ใหม่
แต่ละไฟล์มี หน้าที่ · หลักการทำงาน (ฟังก์ชัน/คลาสสำคัญ) · อ้างอิง · ความสัมพันธ์ ข้อจำกัดของเอกสารชุดนี้ดู [README.md](README.md)

## สารบัญ

1. [แกนกลาง, การโหลดไฟล์ และ preprocessing](#part1) · ต้นฉบับ `01-core-io-preprocessing.md`
2. [ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/)](#part2) · ต้นฉบับ `02-readers-sections.md`
3. [ผังแบบ regions (sections/regions) และตัวหากรอบเลข](#part3) · ต้นฉบับ `03-regions-layout.md`
4. [ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/)](#part4) · ต้นฉบับ `04-extraction.md`
5. [Validation และ Evaluation](#part5) · ต้นฉบับ `05-validation-evaluation.md`
6. [Decision engine (src/fin_extractor/decision/)](#part6) · ต้นฉบับ `06-decision-engine.md`
7. [API และการ deploy](#part7) · ต้นฉบับ `07-api-deployment.md`
8. [scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล)](#part8) · ต้นฉบับ `08-scripts.md`
9. [ui/ (Flask review UI + Mongo + Redis/RQ)](#part9) · ต้นฉบับ `09-ui-review.md`

## ดัชนีไฟล์ (เรียงตามพาธ)

| ไฟล์ | อยู่ในส่วน |
|---|---|
| [`Dockerfile`](#p7-102) | 7. API และการ deploy |
| [`configs/default.yaml`](#p1-22) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`configs/docker.yaml`](#p7-104) | 7. API และการ deploy |
| [`configs/regions/pipeline.yaml`](#p3-43) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`docker-compose.yml`](#p7-103) | 7. API และการ deploy |
| [`schemas/invoice.schema.json`](#p1-23) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`scripts/data/make_synthetic_samples.py`](#p8-105) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/demo/comb_draw.py`](#p8-106) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/demo/comb_view_app.py`](#p8-107) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/demo/ocr_demo.html`](#p8-109) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/demo/ocr_demo_app.py`](#p8-108) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/demo/ocr_demo_worker.py`](#p8-110) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/demo/review.py`](#p8-111) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/docs/build_code_reference.py`](#p8-112) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/compare_file.py`](#p8-113) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/edit_rates.py`](#p8-114) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/evaluate_report.py`](#p8-115) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/field_evidence_report.py`](#p8-116) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/groundtruth_app.py`](#p8-117) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/measure_combs.py`](#p8-118) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/score_groundtruth.py`](#p8-119) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/script_check_report.py`](#p8-120) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`scripts/eval/summarize_extract.py`](#p8-121) | 8. scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล) |
| [`src/fin_extractor/__init__.py`](#p1-0) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/__main__.py`](#p1-1) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/api/__init__.py`](#p7-95) | 7. API และการ deploy |
| [`src/fin_extractor/api/__main__.py`](#p7-96) | 7. API และการ deploy |
| [`src/fin_extractor/api/app.py`](#p7-97) | 7. API และการ deploy |
| [`src/fin_extractor/api/models.py`](#p7-98) | 7. API และการ deploy |
| [`src/fin_extractor/api/runner.py`](#p7-99) | 7. API และการ deploy |
| [`src/fin_extractor/api/store.py`](#p7-100) | 7. API และการ deploy |
| [`src/fin_extractor/api/webhook.py`](#p7-101) | 7. API และการ deploy |
| [`src/fin_extractor/cli.py`](#p1-2) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/config.py`](#p1-3) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/decision/__init__.py`](#p6-82) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/adapter.py`](#p6-84) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/cli.py`](#p6-85) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/confidence.py`](#p6-89) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/engine.py`](#p6-90) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/merge.py`](#p6-88) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/models.py`](#p6-83) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/normalize.py`](#p6-86) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/rules/__init__.py`](#p6-91) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/rules/cross.py`](#p6-94) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/rules/field.py`](#p6-93) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/rules/registry.py`](#p6-92) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/decision/signals.py`](#p6-87) | 6. Decision engine (src/fin_extractor/decision/) |
| [`src/fin_extractor/doctypes.py`](#p1-8) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/evaluation/__init__.py`](#p5-78) | 5. Validation และ Evaluation |
| [`src/fin_extractor/evaluation/cer.py`](#p5-79) | 5. Validation และ Evaluation |
| [`src/fin_extractor/evaluation/latency.py`](#p5-80) | 5. Validation และ Evaluation |
| [`src/fin_extractor/evaluation/report.py`](#p5-81) | 5. Validation และ Evaluation |
| [`src/fin_extractor/extraction/__init__.py`](#p4-56) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/comb_field.py`](#p4-66) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/comb_tax_id.py`](#p4-67) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/core_labels.py`](#p4-60) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/hybrid.py`](#p4-65) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/item_table.py`](#p4-59) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/llm_extractor.py`](#p4-64) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/party_blocks.py`](#p4-61) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/patterns.py`](#p4-57) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/profile_extractor.py`](#p4-62) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/prompts.py`](#p4-63) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/extraction/rule_extractor.py`](#p4-58) | 4. ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/) |
| [`src/fin_extractor/groundtruth.py`](#p1-9) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/io/__init__.py`](#p1-12) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/io/loader.py`](#p1-13) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/llm_client.py`](#p1-10) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/paths.py`](#p1-4) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/pipeline.py`](#p1-11) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/__init__.py`](#p1-14) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/binarize.py`](#p1-21) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/clean.py`](#p1-19) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/crop.py`](#p1-20) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/deskew.py`](#p1-18) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/enhance.py`](#p1-16) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/orient.py`](#p1-17) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/preprocessing/pipeline.py`](#p1-15) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/readers/__init__.py`](#p2-24) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/base.py`](#p2-25) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/cell.py`](#p2-26) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/lines.py`](#p2-27) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/openthai.py`](#p2-28) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/openthai_text.py`](#p2-29) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/paddle.py`](#p2-30) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/readers/typhoon.py`](#p2-31) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/runs.py`](#p1-6) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/schema.py`](#p1-7) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/sections/__init__.py`](#p2-32) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/build.py`](#p2-37) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/combs.py`](#p2-42) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/compare.py`](#p2-41) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/coverage.py`](#p2-40) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/crops.py`](#p2-36) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/flow.py`](#p2-38) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/graphics.py`](#p2-35) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/images.py`](#p2-34) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/layout.py`](#p2-33) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/read.py`](#p2-39) | 2. ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/) |
| [`src/fin_extractor/sections/regions/__init__.py`](#p3-44) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/codes.py`](#p3-48) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/comb_contour.py`](#p3-55) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/comb_measure.py`](#p3-54) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/draw.py`](#p3-52) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/geometry.py`](#p3-46) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/lines.py`](#p3-47) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/masks.py`](#p3-45) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/pieces.py`](#p3-51) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/run.py`](#p3-53) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/split.py`](#p3-49) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/sections/regions/tables.py`](#p3-50) | 3. ผังแบบ regions (sections/regions) และตัวหากรอบเลข |
| [`src/fin_extractor/stages.py`](#p1-5) | 1. แกนกลาง, การโหลดไฟล์ และ preprocessing |
| [`src/fin_extractor/validation/__init__.py`](#p5-68) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/checks.py`](#p5-71) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/evidence.py`](#p5-72) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/evidence_report.py`](#p5-74) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/field_explain.py`](#p5-76) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/scoring.py`](#p5-73) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/script_check.py`](#p5-77) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/stats.py`](#p5-75) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/tax_id.py`](#p5-69) | 5. Validation และ Evaluation |
| [`src/fin_extractor/validation/thai_amount.py`](#p5-70) | 5. Validation และ Evaluation |
| [`ui/app/__init__.py`](#p9-122) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/api_client.py`](#p9-124) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/config.py`](#p9-123) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/export.py`](#p9-129) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/queueing.py`](#p9-125) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/repo.py`](#p9-126) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/review.py`](#p9-127) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/app/routes.py`](#p9-128) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/dev/fake_backend.py`](#p9-132) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/worker.py`](#p9-130) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |
| [`ui/wsgi.py`](#p9-131) | 9. ui/ (Flask review UI + Mongo + Redis/RQ) |

<a id="part1"></a>

## ส่วนที่ 1: แกนกลาง, การโหลดไฟล์ และ preprocessing

### ภาพรวมกลุ่ม

กลุ่มนี้เป็นโครงของทั้งระบบ: `config.py` โหลด `configs/default.yaml`, `paths.py` กำหนดที่เก็บข้อมูลทุกขั้นที่เดียว, `io/` อ่านไฟล์ภาพ/PDF เป็นภาพ BGR, `preprocessing/` ปรับภาพ (หมุนทิศ, แก้เอียง ฯลฯ) และ `stages.py` ห่อสองอย่างหลังนี้พร้อมแคชผลไว้ใน `02_preprocess/.../final/` ให้ทุก engine ใช้ร่วมกัน ส่วน `cli.py` เป็นจุดเข้าของคำสั่งทั้งหมด, `pipeline.py` เป็นตัวประสานขั้นสกัด (ข้อความดิบ -> `ExtractionResult`), `schema.py` เป็นสัญญาข้อมูล JSON ของผล และ `runs.py` เขียน `manifest.json` ของแต่ละรัน

```
ไฟล์ .pdf/.jpg/.png (01_input/<dataset>/)
  -> io.loader (load_pages) -> preprocessing.preprocess -> 02_preprocess/<dataset>/<profile>/{final,steps}/ (+ .meta.json, settings.json)
  -> [sections / readers: OCR รายส่วน] -> 04_ocr/<dataset>/<engine>/<วิธี>/<ไฟล์>_p<หน้า>.md (+ .meta.json)
  -> stages.raw_pages/load_raw -> pipeline.FinanceOCRPipeline.process_raw -> 05_extract/.../<extractor>/<ไฟล์>_p<หน้า>.json (ตาม schema.py)
  ทุกคำสั่งเขียน manifest.json ผ่าน runs.Run · พาธทั้งหมดมาจาก paths.DataPaths
```

<a id="p1-0"></a>
### src/fin_extractor/__init__.py
- **หน้าที่:** ประกาศแพ็กเกจและ `__version__ = "0.1.0"`
- **หลักการทำงาน:** มีแค่ docstring กับค่าเวอร์ชัน ไม่มีตรรกะ
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import อะไร · ถูกใช้โดย `runs.py` (เขียน `fin_extractor_version` ลง manifest) และเทสต์/สคริปต์ที่ import แพ็กเกจ (tests/test_cli_layout.py, test_field_registry.py, test_groundtruth.py, test_sections_combs.py, test_stages.py, scripts/demo/ocr_demo_app.py, scripts/eval/{evaluate_report,groundtruth_app,score_groundtruth}.py)

<a id="p1-1"></a>
### src/fin_extractor/__main__.py
- **หน้าที่:** ทำให้รัน `python -m fin_extractor <คำสั่ง>` ได้
- **หลักการทำงาน:** `from .cli import main` แล้วเรียก `main()` ทันทีที่ถูกโหลด (ไม่มี guard `__name__`)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `cli.py` · ไม่มีไฟล์ใด import (เป็นจุดเข้า) · `cli.cmd_sections` เรียกไฟล์นี้เป็น subprocess (`sys.executable -m fin_extractor ... preprocess`) ซึ่งกราฟ import มองไม่เห็น

<a id="p1-2"></a>
### src/fin_extractor/cli.py
- **หน้าที่:** บรรทัดคำสั่งของระบบ: `preprocess`, `extract`, `sections`, `regions`, `compare`, `decide`, `schema`
- **หลักการทำงาน:** `build_parser()` สร้าง argparse พร้อม subcommand แต่ละตัวผูก `set_defaults(func=cmd_*)`; `main()` ตั้ง stdout เป็น UTF-8 (กัน console Windows พังกับภาษาไทย) แล้วเรียก `args.func(args, load_config(args.config))`. `cmd_preprocess` วน `iter_input_files` -> `prepared_pages` และเขียน manifest ผ่าน `Run` (เตือนถ้า `meta.orientation_error`). `cmd_extract` สร้าง `FinanceOCRPipeline`, เลือก extractor (`rules`/`llm`/`hybrid`) แล้วอ่าน `.md` ดิบจาก `04_ocr` (`raw_pages`/`load_raw`) พร้อมผลกรอบเลขจาก `sections.combs.load_combs` เรียก `process_raw` และเขียน JSON ลง `05_extract`. `cmd_sections` เป็น flow หลัก 5 ขั้น `STAGES` (preprocess -> layout -> images -> ocr -> extract) เลือกช่วงด้วย `--from/--to`; ขั้น preprocess รันเป็น subprocess แยกเพราะ cuDNN ของ Paddle (ตัวตรวจทิศ) กับของ torch (OpenThai) อยู่ process เดียวกันไม่ได้ (ตามคอมเมนต์ในโค้ด); ค่าตั้งต้น `--layout regions` (variant บังคับเป็น `regions-luma`); ขั้น ocr ตามด้วยชั้นตรวจความครบ (`coverage`) และอ่านกรอบเลข. `cmd_schema` export `ExtractionResult.model_json_schema()` ไปที่ `schemas/invoice.schema.json`
- **อ้างอิง:** docs/00-setup-and-usage.md, docs/15-system-flow.md, docs/03-regions.md, docs/16-decision-engine.md (คำสั่ง `decide`)
- **ความสัมพันธ์:** imports `config, io, paths, runs, readers (ENGINES), stages` ที่ระดับโมดูล และ import แบบ lazy ในฟังก์ชัน: `pipeline`, `sections.build/flow/layout/read/coverage/combs/compare/regions.run`, `decision.cli`, `schema` (กราฟ static นับ lazy import ไว้ด้วย) · ถูกใช้โดย `__main__.py` · ทดสอบโดย tests/test_cli_layout.py, tests/test_sections_combs.py, tests/decision/test_decision_cli.py · อินพุต: ไฟล์/โฟลเดอร์ภาพ-PDF + ข้อความดิบใน 04_ocr · เอาต์พุต: ภาพ final, JSON ผลสกัด, manifest.json, schemas/invoice.schema.json

<a id="p1-3"></a>
### src/fin_extractor/config.py
- **หน้าที่:** โหลดค่าตั้งต้นจาก YAML + `.env` และแปลงพาธให้อิงรากโปรเจกต์
- **หลักการทำงาน:** `PROJECT_ROOT = parents[2]` ของไฟล์; `load_config(path)` เรียก `load_dotenv(PROJECT_ROOT/.env)`, อ่าน `configs/default.yaml` แล้ว `_deep_merge` ไฟล์ที่ระบุ (dict ซ้อน dict รวมแบบลึก ค่าอื่นทับทั้งก้อน); `resolve_path` ทำพาธสัมพัทธ์ให้เป็นพาธใต้รากโปรเจกต์; `get_secret(env_name)` อ่าน env var (ไม่เก็บ secret ใน YAML)
- **อ้างอิง:** ใช้ไลบรารี PyYAML (`yaml.safe_load`) และ python-dotenv · ส่วนที่เหลือออกแบบเองของโครงงาน · ดู docs/00-setup-and-usage.md
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดยแทบทุกส่วน เช่น `cli.py`, `paths.py`, `llm_client.py`, api/app.py, readers/openthai*.py, sections/regions/run.py, extraction/rule_extractor.py, สคริปต์ใน scripts/demo และ scripts/eval และเทสต์จำนวนมาก (tests/test_paths.py, test_stages.py, test_doctypes.py ฯลฯ)

<a id="p1-4"></a>
### src/fin_extractor/paths.py
- **หน้าที่:** ที่เดียวที่รู้ว่าข้อมูลแต่ละขั้นเก็บที่ไหน ห้ามโค้ดอื่นฝังพาธเอง
- **หลักการทำงาน:** `DataPaths(cfg)` อ่าน `paths.data_dir` (ค่าตั้งต้น `data`) และ `paths.folders` ทับชื่อโฟลเดอร์ใน `DEFAULT_FOLDERS` (`02_preprocess`, `03_sections`, `04_ocr`, `05_extract`, `etc/compare`, `etc/groundtruth`). เมธอด: `preprocess/preprocess_final`, `ocr_engine`, `raw_data` (04_ocr/<dataset>/<engine>/<วิธี>), `final` (05_extract/<dataset>/<engine>/<วิธี>/<extractor>), `sections/section_layout/section_images/section_regions`, `compare`, `groundtruth`; ไม่สร้างโฟลเดอร์เอง. ค่าคงที่ `FINAL_DIR="final"`, `STEPS_DIR`, `LAYOUT_DIR`, `IMAGES_DIR`, `REGIONS_DIR`, `DEFAULT_PROFILE="default"`. `dataset_of` = ชื่อโฟลเดอร์ของอินพุต; `slug` ตัด `.` หัวท้ายกัน `..` ไต่โฟลเดอร์. กติกา nest: ถ้าไฟล์อินพุตมากกว่า `NEST_OVER = 2` ผลของแต่ละไฟล์ไปอยู่ในโฟลเดอร์ย่อยชื่อไฟล์ (`nest_per_file`; `doc_dir` สำหรับผู้เขียน, `find_dir` สำหรับผู้อ่านที่รับได้ทั้งสองแบบ, `iter_results`). `font_path`/`model_dir` ชี้ `assets/fonts`, `models`
- **อ้างอิง:** docstring ของไฟล์อธิบายโครงโฟลเดอร์เต็ม · docs/15-system-flow.md · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.resolve_path` · ถูกใช้โดย `cli.py`, `stages.py`, `groundtruth.py`, api/runner.py, readers/paddle.py, sections/{build,combs,compare,coverage,crops,flow,read}.py และสคริปต์ scripts/eval/*, scripts/demo/ocr_demo_app.py, scripts/data/make_synthetic_samples.py · ทดสอบโดย tests/test_paths.py (และ test_groundtruth.py, test_sections_flow.py, test_sections_combs.py, test_api_integration.py)

<a id="p1-5"></a>
### src/fin_extractor/stages.py
- **หน้าที่:** ขั้นร่วมของคำสั่ง preprocess/sections/extract: เตรียมภาพพร้อมแคช และอ่านข้อความดิบที่ OCR เก็บไว้
- **หลักการทำงาน:** `prepared_pages(path, cfg, profile_dir, steps, force, nest, orientation)` เป็น generator คืน (เลขหน้า, ภาพ, meta). ใช้ภาพที่เก็บไว้ได้เมื่อ `settings.json` ใน profile ตรงกับ `preprocess_settings(cfg)` (= `preprocessing` + `loader.pdf_dpi`), ไม่สั่ง `--force/--steps/--orientation` และมี `<stem>_p<i>.png` ครบทุกหน้า (นับจาก `page_count`) พร้อมอ่าน `.meta.json` ข้างภาพ; ถ้าตั้งค่าเปลี่ยนแต่ไม่ใส่ `--force` โยน `ValueError` (กันภาพต่างตั้งค่าปนกัน) ถ้า `--force` ล้าง `final/`+`steps/` ก่อน; จากนั้น `load_pages` -> `preprocess` -> `save_image` + เขียน meta (`meta_path_of`/`read_meta`) และ `save_steps` ถ้าขอ. `raw_pages(raw_dir, stem, ext)` ค้นไฟล์ `<stem>_p<N>.<ext>` เรียงตามหน้า; `load_raw` คืน (ข้อความ, meta จาก `.meta.json` ถ้ามี)
- **อ้างอิง:** docs/02-preprocessing.md, docs/15-system-flow.md · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `io` (+`io.loader.page_count`), `paths`, `preprocessing` · ถูกใช้โดย `cli.py`, sections/{build,combs,flow}.py, sections/regions/run.py, scripts/demo/comb_view_app.py, scripts/eval/measure_combs.py · ทดสอบโดย tests/test_stages.py, tests/test_sections_flow.py · ข้อมูลเข้า: ภาพ/PDF ต้นฉบับ, 04_ocr/*.md · ออก: 02_preprocess/<dataset>/<profile>/{final,steps}/, settings.json, *.meta.json

<a id="p1-6"></a>
### src/fin_extractor/runs.py
- **หน้าที่:** เขียน `manifest.json` ของการรันหนึ่งครั้งไว้ข้างผลลัพธ์
- **หลักการทำงาน:** คลาส `Run` เป็น context manager: `__enter__` สร้างโฟลเดอร์, `add(**entry)` สะสมรายการไฟล์, `__exit__` เรียก `write_manifest("completed"|"failed")` ตามว่ามี exception หรือไม่. manifest เก็บ command, status, argv, input, เวลาเริ่ม/จบ (ISO), `fin_extractor_version`, `schema_version`, settings, preprocessing config และรายการไฟล์; รันซ้ำที่โฟลเดอร์เดิมเขียนทับ
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `__init__` (`__version__`), `schema.SCHEMA_VERSION` · ถูกใช้โดย `cli.py` · ทดสอบโดย tests/test_runs.py

<a id="p1-7"></a>
### src/fin_extractor/schema.py
- **หน้าที่:** Data Contract: โมเดล pydantic ของผลลัพธ์ที่ทุก engine ต้องคืน (`ExtractionResult`) และต้นทางของ JSON Schema
- **หลักการทำงาน:** `SCHEMA_VERSION = "4.2"`. โมเดลหลัก: `InvoiceData` (vendor/buyer เป็น `Party` ที่ `tax_id` ตรง `^\d{13}$`, `items: LineItem`, ยอดเงินเป็น `Decimal` ปัดสตางค์ด้วย `_to_cents` แบบ ROUND_HALF_UP เฉพาะ `MONEY_KEYS`; `vat_rate/quantity/unit_price` ไม่ปัด; `document_fields` dict ของฟิลด์ประจำชนิด; `remark: ExtraField`), `ValidationCheck` (`passed=None` = ข้อมูลไม่พอตรวจ), `FieldEvidence` (ใช้ภายใน) -> `FieldReview` (ระดับ `missing|not_applicable|conflict|verified|unverified` + เหตุผล + `IndependentEvidence`), `DecisionSignals/FieldDecision/DecisionResult` (ผล decision engine), `RejectedValue`. `ExtractionResult` มี `review`, `status` (`ready|check|incomplete`), `decision` และ serializer `_drop_empty_extras` ตัด `ocr_confidence/raw_text/rejected/decision` ออกเมื่อว่าง. ทะเบียนชื่อฟิลด์กลาง `PARTY_KEYS`, `ITEM_KEYS`, `CORE_AMOUNT_KEYS`, `MONEY_KEYS` ให้ที่อื่นใช้แทนการฝังรายชื่อ. ประวัติเวอร์ชันอยู่ในคอมเมนต์ท้าย `SCHEMA_VERSION`. `model_conf`/`min_logprob` ยังไม่เก็บ เป็น null เสมอ (ตามคำอธิบายฟิลด์)
- **อ้างอิง:** docs/05-validation-output.md, docs/16-decision-engine.md, docs/draft-14-field-accuracy-no-labels-plan.md · ไลบรารี pydantic v2 (`model_json_schema`, `model_serializer`) · ส่วนที่เหลือออกแบบเองของโครงงาน
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `cli.py` (export schema), `runs.py`, `pipeline.py`, `groundtruth.py`, api/{models,store}.py, decision/*, extraction/*, validation/* และเทสต์จำนวนมาก (tests/test_field_registry.py ตรวจว่า schemas/invoice.schema.json ตรงกับโมเดล) · ข้อมูลออก: `schemas/invoice.schema.json` และ JSON ผลสกัดทุกไฟล์

<a id="p1-8"></a>
### src/fin_extractor/doctypes.py
- **หน้าที่:** โปรไฟล์ชนิดเอกสาร: ฟิลด์เฉพาะชนิด, ฟิลด์ที่ต้องมี, check ที่ใช้ และการจำแนกชนิดจากข้อความ ทั้งหมดอ่านจาก config ไม่ฝังรายชื่อชนิดในโค้ด
- **หลักการทำงาน:** dataclass `FieldSpec` (type ต้องอยู่ใน `FIELD_TYPES` = text/code/money/date/tax_id/percent; `nth`/`of` สำหรับหลายยอดในบรรทัดเดียว; `words_of` ผูกช่องจำนวนเงินตัวอักษร), `PartyBlocks` (ฟอร์มที่บอกฝ่ายด้วยป้ายบล็อก), `Profile` (ตรวจใน `__post_init__` ว่า check อยู่ใน `KNOWN_CHECKS` และ `required/primary_amount` แบบ `document_fields.<key>` มีใน fields; `matches`, `party_labels`). `load_profiles` แปลงตาราง `document_types`; `load_kinds` สร้าง regex จาก `document_kinds` (alias ยอมให้มีช่องว่างแทรกด้วย `alias_regex`, `not_if` ฝังเป็น negative lookahead); `kind_of` เลือกชนิดแรกที่ตรง; `classify` จับ alias หลัง `squash` (ตัดช่องว่าง/`|`, casefold) โปรไฟล์แรกในไฟล์ที่ตรงชนะ ไม่ตรงลองเทียบชื่อ `document_type` ไม่เจอเป็น `GENERIC_PROFILE`. `KEY_FIELDS` = vendor.name, vendor.tax_id, invoice_no, date, total_amount (ค่า required ตั้งต้น). `load_core_labels/core_labels_for` รองรับเฉพาะ key `buyer.name`, `vendor.name`
- **อ้างอิง:** docs/05-extraction.md และคอมเมนต์ใน configs/default.yaml (ที่มาของ alias/ชนิด รวมถึงมาตรฐานที่ config อ้าง เช่น ETDA Rec. 3-2560 และ ม.86/4, 86/6 ของประมวลรัษฎากร สำหรับ `document_kinds`)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `pipeline.py`, extraction/{comb_field,core_labels,hybrid,llm_extractor,party_blocks,profile_extractor,rule_extractor}.py, decision/{adapter,engine,models,rules/field}.py, validation/{evidence,scoring}.py และสคริปต์ scripts/eval/*, scripts/demo/* · ทดสอบโดย tests/test_doctypes.py (และ test_comb_field.py, test_core_labels.py, test_hybrid.py ฯลฯ)

<a id="p1-9"></a>
### src/fin_extractor/groundtruth.py
- **หน้าที่:** อ่าน/เขียนไฟล์เฉลย (ground truth) ที่คนกรอกในเครื่อง และให้คะแนนผลสกัดเทียบเฉลยทีละช่อง
- **หลักการทำงาน:** ไฟล์อยู่ที่ `etc/groundtruth/<dataset>/<ไฟล์>.json` (`gt_path/load_gt/save_gt`; ใต้ data/ จึงไม่ถูก commit); `result_path/load_result` หาผลสกัดจาก run แบบ `<engine>/<วิธี>/<extractor>`. `prefill` สร้างฉบับร่างจากผลสกัด. `normalize` ตามชนิดค่า (เงิน -> `Decimal.normalize`, วันที่ -> ISO, เลขภาษี -> ตัวเลขล้วน, ข้อความ -> ตัดช่องว่าง + `normalize_thai`); `outcome` ให้ `correct|wrong|missed|spurious|both_empty` แบบตรงเป๊ะ ไม่มีเกณฑ์ความคล้าย; `score` ให้ผลเฉพาะช่องที่มีคีย์ในเฉลย รวม `items.count` และ `items[i].<key>` เมื่อ `items_checked`; `summarize` คำนวณ `accuracy = correct / (correct+wrong+missed)` และนับ `spurious` แยก
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md, docs/10-project-status-and-plan.md (ยังไม่ได้ตรวจว่าเอกสารเหล่านี้กล่าวถึงไฟล์นี้ตรง ๆ) · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `paths`, `readers.lines.normalize_thai`, `schema` · ถูกใช้โดย evaluation/report.py, scripts/eval/{groundtruth_app,score_groundtruth,evaluate_report}.py, scripts/demo/{ocr_demo_app,review}.py · ทดสอบโดย tests/test_groundtruth.py, tests/test_field_registry.py

<a id="p1-10"></a>
### src/fin_extractor/llm_client.py
- **หน้าที่:** client กลางเรียกโมเดลแชต (ตัวอ่าน Typhoon และ LLM ตัวสกัด) รองรับ 2 provider
- **หลักการทำงาน:** `ChatClient(cfg)` เลือก `provider`: `ollama` (native `/api/chat` ผ่าน httpx; ใช้ตัวนี้เพราะ endpoint แบบ OpenAI ของ Ollama ตั้ง `num_ctx` ไม่ได้ ตามคอมเมนต์) หรือ `openai` (OpenAI-compatible เช่น vLLM/Typhoon API; ใส่ `api_key` จาก `api_key_env` หรือ "not-needed"). `chat(messages, images, json_mode)` เข้ารหัสภาพด้วย `encode_image` (ย่อด้านยาวสุดตาม `max_image_side`, PNG base64) แนบกับ message สุดท้าย แล้วคืน `ChatResponse(content, finish_reason)`. ค่าตั้งต้นในโค้ด: temperature 0.0, `num_ctx` 16384, max_tokens 4096, timeout 300 (คีย์ config ดูหัวข้อ `typhoon`/`llm_extractor` ใน default.yaml ด้านล่าง); `openai`/`httpx` import แบบ lazy ใน `__init__`
- **อ้างอิง:** Ollama API (`/api/chat`) และ OpenAI Chat Completions API ตามที่ docstring อ้าง · docs/05-extraction.md (ส่วน LLM)
- **ความสัมพันธ์:** imports `config.get_secret`, cv2, numpy · ถูกใช้โดย extraction/llm_extractor.py และ readers/typhoon.py

<a id="p1-11"></a>
### src/fin_extractor/pipeline.py
- **หน้าที่:** ตัวประสานขั้นสกัด: ข้อความดิบของหน้าหนึ่ง -> สกัดด้วย rules (และ LLM ถ้าเปิด) -> ตรวจ -> หลักฐานรายฟิลด์ -> `ExtractionResult` ไม่เรียก OCR/GPU
- **หลักการทำงาน:** `FinanceOCRPipeline(cfg, engine, use_llm, strategy)` โหลดโปรไฟล์/ชนิด/core_labels จาก config. `process_raw` -> `build_result`: `extract_traced` -> `_extract` (rules เสมอ: `extract_fields`, จำแนกโปรไฟล์ด้วย `classify`, `extract_document_fields`, `fill_party_blocks` ถ้าโปรไฟล์มี party_blocks, ชื่อจากป้าย, `unmix_parties`, `assign_addresses`, `derive_total`, remark). ถ้ามี LLM: strategy `winner` = สกัดแยกสองแหล่ง เลือกชุดที่ `_consistency` (ผ่าน - ไม่ผ่านของ check) ไม่ต่ำกว่า แล้ว `fill_missing` จากอีกฝั่ง; `hybrid` = rules นำ ถาม LLM เฉพาะช่องที่ยังไม่เสร็จและรับค่าที่ผ่านด่าน (`_extract_hybrid` -> extraction/hybrid.py). LLM ล่ม -> ถอยเป็น rules และตั้ง `llm_failed`. ต่อด้วย `apply_combs` (กรอบเลข: `decide_field`, เติมเลขภาษี/ฟิลด์ประจำชนิดเฉพาะค่าว่างหรือไม่ผ่าน checksum ไม่ทับค่าที่ผ่าน, ผูกฝ่ายตาม `comb_parties`), `assess` (`run_checks`, `decide_status`, `build_field_evidence`, คำใบ้เลขอ่านเพี้ยน), `review_from_evidence`, และ `apply_decision` ตาม `decision.mode` (`off|shadow|enabled`; enabled ทำ status เข้มขึ้นได้อย่างเดียว). ถ้าสถานะ `ready` แต่มีค่าจากตัวอ่านเสริมที่ไม่ verified บังคับเป็น `check`. ชื่อ engine ในผล = `<reader>+rules` หรือ `+llm` / `+rules+llm` (hybrid). กรอบเลข: `combs.mode` (`enabled:false` = off) และ `combs.min_cells` อ่านผ่าน `comb_mode/comb_min_cells`
- **อ้างอิง:** docs/05-extraction.md, docs/05-validation-output.md, docs/15-system-flow.md, docs/16-decision-engine.md, docs/03-regions.md (กรอบเลข)
- **ความสัมพันธ์:** imports ตามกราฟ: `doctypes`, `schema`, `readers` (`reader_label`, `readers.lines`), `extraction/*` (rule_extractor, hybrid, llm_extractor, profile_extractor, party_blocks, core_labels, comb_field, comb_tax_id), `validation/*` (checks, evidence, script_check, tax_id), `decision/*` · lazy: `extraction.llm_extractor.LLMExtractor` (เฉพาะเมื่อเปิด LLM), `extraction.comb_field` ใน `apply_combs`, `decision` ใน `apply_decision` · ถูกใช้โดย `cli.py` (lazy), sections/combs.py (`comb_mode`, `comb_min_cells`), scripts/demo/{ocr_demo_app,review}.py (api ผ่าน runner กราฟไม่แสดง import ตรง) · ทดสอบโดย tests/test_extraction_validation.py, test_hybrid.py, test_comb_extraction.py, test_comb_field.py, test_evidence*.py, test_stages.py, tests/decision/* ฯลฯ

<a id="p1-12"></a>
### src/fin_extractor/io/__init__.py
- **หน้าที่:** re-export ฟังก์ชันของ `loader.py`
- **หลักการทำงาน:** export `SUPPORTED_EXTS, iter_input_files, load_pages, read_image, save_image` (`page_count` และ `pdf_page_count_from_bytes` ต้อง import จาก `io.loader` ตรง ๆ)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `io/loader.py` · ถูกใช้โดย `cli.py`, `stages.py`, preprocessing/pipeline.py, sections/{build,combs,coverage,crops,read}.py, sections/regions/run.py, สคริปต์ demo/eval, tests/test_stages.py ฯลฯ

<a id="p1-13"></a>
### src/fin_extractor/io/loader.py
- **หน้าที่:** อ่าน/เขียนภาพและเรนเดอร์ PDF เป็นภาพ
- **หลักการทำงาน:** `read_image` ใช้ `np.fromfile` + `cv2.imdecode` แทน `cv2.imread` เพราะ `imread` บน Windows อ่านพาธภาษาไทยไม่ได้ (ตาม docstring) คืนภาพ BGR uint8; `save_image` ใช้ `imencode` + `tofile` และสร้างโฟลเดอร์แม่; `_render_pdf` ใช้ pypdfium2 เรนเดอร์ด้วย `scale = dpi/72` (dpi ตั้งต้น 300 จาก `loader.pdf_dpi`) แปลง RGB -> BGR; `load_pages` รองรับ `IMAGE_EXTS` (jpg/jpeg/png/tif/tiff/bmp/webp) และ pdf (นอกนั้น `ValueError`); `page_count` นับหน้า PDF โดยไม่เรนเดอร์; `pdf_page_count_from_bytes` นับหน้าจากไบต์ในหน่วยความจำ (ไฟล์เสีย -> `ValueError`); `iter_input_files` รับไฟล์เดี่ยวหรือโฟลเดอร์ (`rglob` เรียงชื่อ กรองตาม `SUPPORTED_EXTS`). `pypdfium2` import แบบ lazy ในฟังก์ชัน
- **อ้างอิง:** ไลบรารี OpenCV, NumPy, pypdfium2 · docs/01-input.md
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `io/__init__.py`, `stages.py`, api/app.py, scripts/demo/ocr_demo_app.py (api/app.py import `SUPPORTED_EXTS` และ `pdf_page_count_from_bytes` เพื่อตรวจนามสกุลและนับหน้า PDF ที่อัปโหลดเทียบ `api.max_pages`; ตรวจกับโค้ด 2026-12-17) · ข้อมูลเข้า: .pdf/.jpg/.png ฯลฯ, ออก: อาร์เรย์ภาพ/ไฟล์ภาพที่บันทึก · ทดสอบทางอ้อมผ่าน tests/test_stages.py, tests/test_groundtruth.py

<a id="p1-14"></a>
### src/fin_extractor/preprocessing/__init__.py
- **หน้าที่:** re-export `PreprocessResult`, `preprocess` จาก `pipeline.py`
- **หลักการทำงาน:** ไม่มีตรรกะอื่น
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `preprocessing/pipeline.py` · ถูกใช้โดย `stages.py`, sections/build.py, sections/regions/run.py, scripts/demo/{ocr_demo_app,ocr_demo_worker}.py · ทดสอบโดย tests/test_preprocessing.py, tests/test_section_layout.py

<a id="p1-15"></a>
### src/fin_extractor/preprocessing/pipeline.py
- **หน้าที่:** รวมขั้นปรับภาพตามค่า `preprocessing` ใน config และเก็บภาพรายขั้นไว้ debug
- **หลักการทำงาน:** `preprocess(img, cfg, keep_steps, orientation)` ลำดับ: เทา/คงสี (`keep_color`) -> `remove_streaks` (ถ้าเปิด; ต้องก่อนหมุน) -> `upscale` (`min_long_side`) -> ทิศ 0/90/180/270 (สั่งมือผ่าน `orientation` -> `meta.orientation_source="manual"`, ไม่งั้นถ้า `fix_orientation` เรียก `detect_orientation_checked`; ล้ม -> `meta.orientation_error` และใช้ 0) -> `deskew` (`max_skew_angle`) -> `crop_to_content` (`remove_borders`) -> `denoise` -> `clahe` -> `binarize`. `orientation` ที่ไม่ใช่ 0/90/180/270 โยน `ValueError`. คืน `PreprocessResult(image, steps, meta)` โดย meta มี `scale`, `orientation`, `skew_angle`, `streaks_removed` ฯลฯ; `save_steps` เขียน `<stem>_<ลำดับ>_<ชื่อขั้น>.png`. ค่าตั้งต้นใน config เปิดเฉพาะ upscale/orientation/deskew และคงสี
- **อ้างอิง:** docs/02-preprocessing.md (ผลวัดที่ใช้เลือกค่าตั้งต้น)
- **ความสัมพันธ์:** imports `io.save_image` และโมดูลพี่น้อง `binarize, clean, crop, enhance, orient, deskew` · ถูกใช้โดย `preprocessing/__init__.py` เท่านั้นตามกราฟ (ผู้เรียกอื่น import ผ่านแพ็กเกจ) · เข้า: ภาพ BGR + dict config, ออก: `PreprocessResult`

<a id="p1-16"></a>
### src/fin_extractor/preprocessing/enhance.py
- **หน้าที่:** ฟังก์ชันปรับโทนพื้นฐาน: เทา, ขยาย, CLAHE
- **หลักการทำงาน:** `to_gray` (BGR -> เทา ถ้ายังไม่ใช่); `upscale(img, min_long_side)` ขยายด้วย INTER_CUBIC เมื่อด้านยาวสุดน้อยกว่าเกณฑ์ คืน (ภาพ, สเกล) (เกณฑ์ 0/ไม่ตั้ง = ไม่ขยาย); `clahe(img, clip_limit=2.0, tile=8)` เพิ่ม contrast เฉพาะที่ ภาพสีปรับเฉพาะช่อง L ใน LAB
- **อ้างอิง:** OpenCV `createCLAHE` · docs/02-preprocessing.md
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย preprocessing/{binarize,clean,crop,deskew,pipeline}.py, sections/build.py, sections/regions/{masks,run,tables}.py, scripts/demo/ocr_demo_app.py

<a id="p1-17"></a>
### src/fin_extractor/preprocessing/orient.py
- **หน้าที่:** ตรวจทิศทั้งหน้า (0/90/180/270) ด้วยตัวจำแนกทิศของ Paddle แล้วหมุนตั้งตรง
- **หลักการทำงาน:** `_load_orientation_model` โหลดโมเดล `PP-LCNet_x1_0_doc_ori` ผ่าน `paddlex.create_model` (แคชใน global) โดยเรียก `prepare_paddle_env` และ `without_modelscope` เพื่อไม่ให้ torch ถูกโหลดพ่วง (cuDNN ชนกัน ตามคอมเมนต์); `detect_orientation_checked(img)` คืน (มุมที่ต้องหมุน = `(360 - label) % 360`, ข้อผิดพลาด) ถ้าโมเดลล้มคืน (0, ข้อความ) ไม่ใช่ 0 เงียบ ๆ เพราะภาพตะแคงจะผ่านขั้นถัดไปโดยไม่มีสัญญาณ; `rotate_orthogonal` หมุนด้วย `cv2.rotate`. (ผู้เขียนเอกสารไม่ได้รัน Paddle)
- **อ้างอิง:** PaddleX/PaddleOCR (โมเดล `PP-LCNet_x1_0_doc_ori` ตามชื่อในโค้ด) · docs/02-preprocessing.md
- **ความสัมพันธ์:** imports แบบ lazy `readers.paddle` (`prepare_paddle_env`, `without_modelscope`) และ `paddlex` · ถูกใช้โดย preprocessing/pipeline.py · ทดสอบโดย tests/test_preprocessing.py · เหตุที่ `cmd_sections` แยก preprocess เป็น subprocess มาจากข้อจำกัดของไฟล์นี้

<a id="p1-18"></a>
### src/fin_extractor/preprocessing/deskew.py
- **หน้าที่:** ประมาณมุมเอียงเล็กน้อยด้วย projection profile แล้วหมุนแก้
- **หลักการทำงาน:** `estimate_skew` ย่อภาพให้ด้านยาว 1000 px, Otsu, ลองมุม coarse ทีละ 1 องศาในช่วง ±`max_angle` (ตั้งต้น 15) แล้ว fine ทีละ 0.1 รอบมุมที่ดีสุด; คะแนนของมุมคือผลรวมกำลังสองของผลต่างปริมาณหมึกระหว่างแถวติดกัน (บรรทัดตรงให้พีคคม); `rotate` ขยาย canvas ไม่ตัดมุมและเติมขาว; `deskew` คืน (ภาพ, มุม) และไม่หมุนถ้ามุมน้อยกว่า `min_angle` (0.1)
- **อ้างอิง:** วิธี projection profile (เทคนิคทั่วไป ตัวไฟล์ไม่อ้างบทความเฉพาะ) · docs/02-preprocessing.md
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py · ทดสอบโดย tests/test_preprocessing.py

<a id="p1-19"></a>
### src/fin_extractor/preprocessing/clean.py
- **หน้าที่:** ลบสิ่งรบกวนจากการสแกน: เส้นสกปรกพาดขอบถึงขอบ และ denoise
- **หลักการทำงาน:** `streak_mask` หาแถบเทาจาง (เทาน้อยกว่า `STREAK_GRAY=230`) ต่อด้วย closing (kernel เป็นสัดส่วนความกว้างหน้า `STREAK_CLOSE`), open แนวนอนยาว >= 1/3 ของความกว้าง แล้วเก็บ component ที่แตะทั้งขอบซ้ายและขวา (ภายใน `STREAK_EDGE=0.03`) และเตี้ยกว่า `STREAK_MAX_H=0.02` ของความสูง ใช้กับภาพดิบก่อนหมุนเท่านั้น; `remove_streaks` ระบายขาวเฉพาะพิกเซลที่สว่างกว่า `STREAK_KEEP_DARK=110` (ข้อความดำที่เส้นพาดผ่านคงอยู่) คืน (ภาพ, จำนวนเส้น); `denoise(method)` = `median` (blur 3) | `nlmeans` | `bilateral` | none. ค่าคงที่มาจากการวัดบนสแกนชุดทดสอบตามคอมเมนต์ในไฟล์ ผลต่อ OCR ยังไม่ได้วัด จึงไม่เปิดเป็นค่าตั้งต้น
- **อ้างอิง:** docs/02-preprocessing.md · คอมเมนต์ในไฟล์อ้างโค้ด/บันทึกของโปรเจกต์ก่อนหน้า (learning/preprocess_finance ซึ่งไม่อยู่ใน repo นี้ ไม่ได้ตรวจ)
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py · ทดสอบโดย tests/test_preprocessing.py

<a id="p1-20"></a>
### src/fin_extractor/preprocessing/crop.py
- **หน้าที่:** ตัดขอบว่าง/ขอบดำของสแกนออก (ปิดเป็นค่าตั้งต้น `remove_borders: false`)
- **หลักการทำงาน:** `crop_to_content(img, margin=20)`: Otsu แบบกลับสี, ลบ component ที่แตะขอบภาพ (ขอบดำสแกนเนอร์), หา bounding box ของหมึกที่เหลือ แล้วเผื่อ margin 20 px; ไม่มีหมึกเลย -> คืนภาพเดิม
- **อ้างอิง:** docs/02-preprocessing.md · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py · ไม่มีเทสต์ตรงใน tests/ ตามกราฟ

<a id="p1-21"></a>
### src/fin_extractor/preprocessing/binarize.py
- **หน้าที่:** แปลงภาพเป็นขาวดำ (ปิดเป็นค่าตั้งต้น เพราะ Otsu ทิ้งตัวอักษรสีอ่อน)
- **หลักการทำงาน:** `binarize(img, method)`: `otsu` (blur 3x3 + Otsu), `adaptive` (Gaussian block 31, c 15), `sauvola` (T = mean*(1 + k*(std/r - 1)), window 25, k 0.2, r 128, คำนวณด้วย boxFilter), `none` คืนภาพเดิม, ชื่ออื่น `ValueError`
- **อ้างอิง:** Sauvola thresholding (สูตรใน docstring); OpenCV threshold/adaptiveThreshold · docs/02-preprocessing.md
- **ความสัมพันธ์:** imports `enhance.to_gray` · ถูกใช้โดย preprocessing/pipeline.py, sections/build.py (วิธีภาพ `bin`), scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_preprocessing.py, tests/test_section_layout.py

<a id="p1-22"></a>
### configs/default.yaml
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

<a id="p1-23"></a>
### schemas/invoice.schema.json
- **หน้าที่:** JSON Schema ของผลสกัด (`ExtractionResult`) ให้ระบบปลายทางอ่านสัญญาข้อมูลโดยไม่ต้องรันโค้ด
- **หลักการทำงาน:** สร้างอัตโนมัติ ห้ามแก้มือ: `python -m fin_extractor schema [--out ...]` -> `cmd_schema` -> `ExtractionResult.model_json_schema()` เขียนด้วย `ensure_ascii=False, indent=2`. ระดับบนมี `required: [source_file, engine, data, status]`, `schema_version` ตั้งต้น "4.2" และ `$defs` ของ `DecisionResult, DecisionSignals, ExtraField, FieldDecision, FieldReview, IndependentEvidence, InvoiceData, LineItem, Party, RejectedValue, ValidationCheck` (ตรวจจากไฟล์จริง). ต้องสร้างใหม่ทุกครั้งหลังแก้ `schema.py` (ณ 2026-12-17 ไม่มีการแก้ค้างใน git status)
- **อ้างอิง:** มาตรฐาน JSON Schema ตามที่ pydantic v2 สร้าง · docs/05-validation-output.md
- **ความสัมพันธ์:** สร้างโดย `cli.cmd_schema` จาก `schema.py` · ถูกอ่านโดย tests/test_field_registry.py (ตรวจว่าตรงกับโมเดล) · ข้อมูลออกไปยังผู้ใช้ภายนอก

<a id="part2"></a>

## ส่วนที่ 2: ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/)

### ภาพรวมกลุ่ม

กลุ่มนี้คือขั้น 3-4 ของ flow หลัก (`python -m fin_extractor sections`) `sections/` แบ่งหน้าที่ preprocess แล้วเป็นส่วน (section) ตัดภาพรายส่วน ส่งให้ตัวอ่านใน `readers/` ทีละภาพ เก็บข้อความดิบพร้อมที่มา แล้วมีชั้นเสริมสองชั้นคือตรวจความครบ (`coverage.py`) และอ่านกรอบเลข (`combs.py`) ก่อนส่งต่อให้ขั้น extract ส่วนการแบ่งแบบค่าตั้งต้น (โหมด regions) อยู่ในโฟลเดอร์ `sections/regions/` ซึ่งอธิบายไว้ที่ [03-regions-layout.md](03-regions-layout.md) ไม่ซ้ำที่นี่

```
02_preprocess/<ds>/<profile>/final/*_p1.png
   |-- layout.py/build.py --> 03_sections/<ds>/<profile>/layout/<ไฟล์>.json (+ _layout.png)
   |-- images.py/build.py --> 03_sections/.../images/<luma|flat|bin>/<ไฟล์>/sNN.png + index.json
   |-- (หรือ regions/ --> regions/<ไฟล์>/sections.json + crops/  [variant regions-luma])
   v
read.py + readers/*  --> 04_ocr/<ds>/<engine>/<variant>/<ไฟล์>/<ไฟล์>_p1.{sections.json, md, chunks.json}
   v
coverage.py (ตัวอ่านเสริม CPU)  --> .coverage.json, .split.json, เขียน .md ใหม่
combs.py (CPU)                  --> .combs.json  (ข้างไฟล์ .md)
   v
ขั้น extract: อ่าน .md และ .combs.json
```

ลำดับขั้นและกติกา "ข้ามถ้าผลเดิมยังใช้ได้" รวมอยู่ใน `flow.py` เอกสารอ้างอิงรวมของกลุ่ม: docs/03-sections.md, docs/04-ocr.md, docs/04-openthai-ocr.md, docs/15-system-flow.md

<a id="part2"></a>

## ส่วนที่ 2: ส่วนที่ 1: readers/

<a id="p2-24"></a>
### src/fin_extractor/readers/__init__.py
- **หน้าที่:** จุดเข้าเดียวของตัวอ่านทุก engine: `make_reader(engine, cfg).recognize(ภาพ BGR) -> ReadResult` และ `reader_label` (ชื่อ `<ชนิด>:<โมเดล>` ที่บันทึกในผล โดยไม่ต้องสร้างตัวอ่าน)
- **หลักการทำงาน:** `ENGINES = (openthai, openthai21, openthai-text, typhoon, paddle)`, `TORCH_ENGINES = (openthai, openthai21)` `make_reader` เลือกคลาสตามชื่อ engine และ import ภายในฟังก์ชัน (lazy) จึงไม่โหลด torch/paddle ของ engine ที่ไม่ได้เลือก `openthai21` ใช้คลาส `OpenThaiOCR` เดียวกับ `openthai` แค่ชี้คีย์ config `openthai21` (weights ใหม่) ชื่อไม่รู้จักให้ `ValueError`
- **อ้างอิง:** docs/04-ocr.md, docs/04-openthai-ocr.md · ตัว factory ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ readers/base.py และ (lazy ใน `make_reader`) openthai, openthai_text, typhoon, paddle · ถูกใช้โดย cli.py, pipeline.py, sections/read.py, sections/coverage.py, scripts/demo/ocr_demo_app.py, ocr_demo_worker.py · ทดสอบโดย tests/test_section_readers.py, tests/test_stages.py · import แบบ lazy ที่กราฟอาจไม่เห็น: 4 ตัวอ่านข้างต้น

<a id="p2-25"></a>
### src/fin_extractor/readers/base.py
- **หน้าที่:** นิยามผลลัพธ์ร่วมของตัวอ่านทุกตัว
- **หลักการทำงาน:** dataclass `ReadResult(engine, text, finish_reason, confidence, blocks)` `text` เป็น Markdown (ตารางเป็น HTML) หรือบรรทัดล้วนแล้วแต่ engine · `finish_reason == "length"` = ชนเพดาน token (ข้อความอาจขาด) ผ่านพร็อพเพอร์ตี `truncated` · `confidence` มีเฉพาะ engine ที่รายงานเอง (Paddle = ค่าเฉลี่ยคำ, openthai-text = ค่าเฉลี่ยบรรทัด) · `blocks` = กรอบ+คลาสของบล็อก (OpenThai เท่านั้น)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ ถูกใช้โดย readers/__init__, openthai, openthai_text, paddle, typhoon · ข้อมูลออก: ออบเจกต์ในหน่วยความจำ ไม่เขียนไฟล์

<a id="p2-26"></a>
### src/fin_extractor/readers/cell.py
- **หน้าที่:** ตัวอ่านภาพช่องเดียว (เลขหนึ่งหลักในกรอบเลข) สำหรับ `extraction/comb_tax_id.read_comb` คืนฟังก์ชัน `reader(ภาพ) -> ข้อความ`
- **หลักการทำงาน:** `cpu_cell_reader(cfg)` สร้าง `OpenThaiTextOCR(cfg["openthai-text"])` แล้วเรียกเฉพาะตัวอ่านบรรทัด (`_load().recognize([img])[0][0]`) ข้ามตัวตรวจจับบรรทัด เพราะภาพช่องเดียวไม่ใช่บรรทัด ภาพเทาถูกซ้อนเป็น 3 ช่อง ONNX บน CPU เท่านั้น โหลดโมเดลตอนอ่านภาพแรก ไม่แตะ Paddle/torch
- **อ้างอิง:** docs/04-openthai-ocr.md §6 (OpenThai 2.1 Text) · onnxruntime ผ่านโค้ดในโฟลเดอร์โมเดลของ iApp
- **ความสัมพันธ์:** เรียกใช้ readers/openthai_text.py · ถูกใช้โดย scripts/demo/ocr_demo_app.py และ sections/combs.py (lazy import ภายใน `lazy_reader` ของ flow หลัก ตรวจด้วยการไล่ AST 2026-12-17) · เข้า: ภาพช่อง/แถวของกรอบเลข ออก: สตริง

<a id="p2-27"></a>
### src/fin_extractor/readers/lines.py
- **หน้าที่:** โครงข้อมูลคำ/บรรทัดของ engine ที่คืนกล่องคำ (Paddle) และ `normalize_thai` ที่ขั้นสกัดใช้ร่วม
- **หลักการทำงาน:** `OCRWord(text, confidence, bbox)` · `OCRLine.text` ต่อคำโดยเว้นวรรคเมื่อช่องว่างระหว่างกล่อง > ความสูงบรรทัด x อัตราส่วน (`thai_space_ratio = 0.5` ไทย-ไทย, `latin_space_ratio = 0.1` อังกฤษ/ตัวเลข) กันผลอย่าง "บ ร ิ ษั ท" · `OCRResult.text` / `mean_confidence` · `group_into_lines` จัดคำเป็นบรรทัดเมื่อความสูงซ้อนกัน >= `y_overlap` (0.5) ของกล่องที่เตี้ยกว่า · `polygon_to_bbox` · `normalize_thai` แทน นิคหิต+า (U+0E4D U+0E32) ด้วย "ำ" (ค่า 0.5/0.1/0.5 เป็นค่าตั้งต้นในโค้ด ยังไม่ได้ตรวจว่าวัดจากข้อมูลใด)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ ถูกใช้โดย readers/paddle.py, sections/coverage.py, pipeline.py, groundtruth.py, evaluation/cer.py, extraction/item_table.py, extraction/rule_extractor.py · ทดสอบโดย tests/test_section_readers.py

<a id="p2-28"></a>
### src/fin_extractor/readers/openthai.py
- **หน้าที่:** ตัวอ่าน OpenThai 2.0/2.1 OCR Markdown (iApp, ฟายน์จูนไทยจาก Nemotron Parse) อ่านภาพส่วนเป็น Markdown (ตารางเป็น HTML) พร้อมกรอบ+คลาสบล็อก เป็นตัวอ่านหลักค่าตั้งต้นของ flow
- **หลักการทำงาน:** `OpenThaiOCR._load` เพิ่ม `model_dir` เข้า `sys.path` เพื่อใช้ `nemotron_parse` ที่มากับโมเดล (ไม่ต้อง pip install) สร้าง `DocumentParser` แบบ greedy (`temperature=0, top_k=1`, `repetition_penalty` ค่าตั้งต้น 1.1, `max_tokens` ค่าตั้งต้น 8744) backend ตาม `backend:` ใน config คือ `transformers` (โหลดในโปรเซส bfloat16 บน cuda หรือ float32 บน cpu ครอบ `TransformersBackend` ให้ใส่ "\n" นำหน้า prompt เหมือน vLLM) หรือ `vllm` (เรียก `base_url`) · `recognize` แปลง BGR เป็น RGB แล้ว `parser.parse`; ถ้า `GenerationError` (ตอบไม่จบ) กู้ข้อความจาก `raw_out` ด้วย `clean_raw_output` + `postprocess_document` แล้วติด `finish_reason="length"` · `_blocks` แปลง `bbox_pixels` เป็น `[x, y, w, h]`
- **อ้างอิง:** docs/04-openthai-ocr.md · โมเดล iapp/OpenThai2.0-OCR-Markdown (ตามคำสั่ง hf download ใน docstring ของไฟล์) · torch/transformers
- **ความสัมพันธ์:** เรียกใช้ config.py (`resolve_path`), readers/base.py · ถูกใช้โดย readers/__init__ (lazy) เท่านั้น · import ภายนอกแบบ lazy: `nemotron_parse` (จากโฟลเดอร์โมเดล), torch, transformers · เข้า: ภาพ BGR ของหนึ่งส่วน ออก: `ReadResult` (text + blocks)

<a id="p2-29"></a>
### src/fin_extractor/readers/openthai_text.py
- **หน้าที่:** ตัวอ่าน OpenThai 2.1 OCR Text แบบบรรทัด (ตัวตรวจบรรทัด + ตัวอ่าน CTC ฝึกไทย, ONNX ~9 MB) รันบน CPU คืนข้อความรายบรรทัดพร้อมความมั่นใจ ไม่มีตารางและไม่มีเพดาน token
- **หลักการทำงาน:** `_load` เพิ่ม `model_dir` เข้า `sys.path` แล้ว import `runtime.line_engine.LineOCR` ของโมเดล (`threads` ตาม config) · `read` คืนผลเต็มของ `LineOCR.read`; ถ้าตัวตรวจไม่เจอบรรทัดเลยและตั้ง `retry_empty_det_limit` จะอ่านซ้ำหนึ่งครั้งโดยขยาย `det.limit` ชั่วคราว (คืนค่าเดิมใน `finally`) · `recognize` คืน `ReadResult` โดย `confidence` = ค่าเฉลี่ยความมั่นใจของบรรทัด · ตาม docstring: model card ระบุว่าอ่านลายมือได้แย่ และตราประทับออกมาเป็นข้อความ
- **อ้างอิง:** docs/04-openthai-ocr.md §6 · โมเดล iapp/OpenThai2.1-OCR-Text-20261118 · onnxruntime (หรือ openvino) + pyclipper ตามที่ docstring ระบุ
- **ความสัมพันธ์:** เรียกใช้ config.py, readers/base.py · ถูกใช้โดย readers/__init__ (lazy), readers/cell.py · ทดสอบโดย tests/test_second_reader.py · lazy import: `runtime.line_engine`

<a id="p2-30"></a>
### src/fin_extractor/readers/paddle.py
- **หน้าที่:** ตัวอ่าน PaddleOCR (ตรวจ+อ่านพร้อมความมั่นใจรายคำ) และฟังก์ชันเตรียมสภาพแวดล้อม Paddle
- **หลักการทำงาน:** `PaddleEngine` รองรับ paddleocr v3 (`predict`) และ v2 (`ocr`) ตามเลขเวอร์ชัน ปิด orientation/unwarp ของ Paddle เพราะทำใน preprocessing แล้ว · `PaddleReader` ห่อให้เป็นอินเตอร์เฟซเดียวกับตัวอ่านอื่น (โหลดตอนอ่านภาพแรก, `finish_reason=None`, ความมั่นใจ = ค่าเฉลี่ยคำ) · `use_project_model_cache` ตั้ง `PADDLE_PDX_CACHE_HOME` ไปที่ `models/paddlex/` · `_expose_nvidia_dlls` (Windows) เพิ่ม DLL ของ CUDA จาก `site-packages/nvidia` เข้า `add_dll_directory` และ PATH · `without_modelscope` ใส่ modelscope ตัวหลอกระหว่าง import เพื่อไม่ให้ torch ถูกโหลดพ่วง เพราะ torch (cuDNN 9.19) กับ paddlepaddle-gpu (cuDNN 9.15) ใช้ชื่อ DLL เดียวกันอยู่ใน process เดียวกันไม่ได้ (ตามเหตุผลในโค้ด)
- **อ้างอิง:** docs/04-ocr.md · ไลบรารี PaddleOCR/PaddleX (paddlepaddle-gpu)
- **ความสัมพันธ์:** เรียกใช้ paths.py (`model_dir`), readers/base.py, readers/lines.py · ถูกใช้โดย readers/__init__ (lazy), preprocessing/orient.py (lazy import `prepare_paddle_env`, `without_modelscope`), tests/test_paths.py, tests/test_section_readers.py · lazy import: paddleocr ภายใน `PaddleEngine.__init__`

<a id="p2-31"></a>
### src/fin_extractor/readers/typhoon.py
- **หน้าที่:** ตัวอ่าน Typhoon OCR อ่านภาพเป็น Markdown ผ่าน Ollama / vLLM / Typhoon API (ไม่มีกรอบและไม่มีความมั่นใจ)
- **หลักการทำงาน:** `TyphoonOCR.recognize` ส่ง `TYPHOON_OCR_PROMPT` (อิง prompt ของ Typhoon OCR 1.5 ตามคอมเมนต์ ให้เทียบ model card ใหม่เมื่อเปลี่ยนรุ่น) พร้อมภาพผ่าน `ChatClient.chat` แล้ว `_strip_wrappers` ลอกรั้ว ```markdown และ JSON `{"natural_text": ...}` ที่บางรุ่นห่อผล คืน `finish_reason` ของ API
- **อ้างอิง:** docs/04-ocr.md · model card ของ scb10x/typhoon-ocr1.5-3b (ตามที่ไฟล์อ้าง)
- **ความสัมพันธ์:** เรียกใช้ llm_client.py (`ChatClient`), readers/base.py · ถูกใช้โดย readers/__init__ (lazy)

<a id="part2"></a>

## ส่วนที่ 2: ส่วนที่ 2: sections/ (ไม่รวม regions/)

<a id="p2-32"></a>
### src/fin_extractor/sections/__init__.py
- **หน้าที่:** docstring อธิบายขั้น 3-4 (ไม่มีโค้ด)
- **หลักการทำงาน:** บอกว่า `regions/` เป็นค่าตั้งต้น ส่วน `layout`/`images`/`build` เป็นผังแบบเดิม แล้วต่อด้วย `read` และ `coverage`
- **อ้างอิง:** docs/03-sections.md, docs/03-regions.md
- **ความสัมพันธ์:** ไม่เรียกใคร ถูก import (ระดับแพ็กเกจ) โดย scripts/demo/ocr_demo_app.py, sections/build.py, sections/regions/run.py · ทดสอบโดย tests/test_binarize_sections.py, test_section_layout.py, test_sections_dotted.py

<a id="p2-33"></a>
### src/fin_extractor/sections/layout.py
- **หน้าที่:** แบ่งหน้าเป็นส่วน (section) ตามตารางด้วยภาพล้วน (OpenCV) ไม่เรียก OCR เรียงตามลำดับอ่าน
- **หลักการทำงาน:** ทำงานบนสำเนาด้านยาว `WORK = 1600` px (`resize_to_work`) แล้วตัดภาพจริงด้วย `crop_full` · `line_masks` หาเส้นตารางด้วย morphological opening (kernel = ด้านภาพ/30) · `text_ink` ตัดเส้นตารางออกจากหมึก · `table_regions` หาก้อนเส้นที่มีทั้งสองทิศและใหญ่ >= 2% ของหน้า · `drop_frames` ตัดตารางที่เป็นกรอบครอบตารางอื่น (`FRAME_INSIDE = 0.9`) · `layout_sections` มี `table_mode` 4 แบบ ค่าตั้งต้น `rows` = แถบแนวนอนเต็มความกว้าง ตัดที่ขอบตาราง+เส้นแบ่งแถว (`table_rules`, `RULE_COVER = 0.8`) เฉพาะแถวที่ว่างตลอดความกว้าง (`band_cuts`, `EMPTY_ROW = 0.002`), ที่เหลือคือ `bands`, `whole`, `cells` · ส่วนสูงกว่า `MAX_PIECE_FRAC = 0.3` ของหน้าถูกตัดเป็นท่อนที่แถวว่าง (`split_rows` ติด `part/parts`) · `dotted=True` นับเส้นประเป็นเส้นแบ่งแถว (`thin_joined`, `dotted_rules`, `cuts_below_rules`) · ส่วนที่ไม่มีชิ้นหมึกเลย (ชิ้น >= 8 px) ติด `keep=False` · `draw_sections` วาดภาพตรวจ · ค่าคงที่เป็นค่าทดลองจากชุดสแกนทดสอบ ไม่มีเฉลย (ตามที่ไฟล์ระบุ ผลวัดของ `MAX_PIECE_FRAC` อยู่ในคอมเมนต์ของไฟล์)
- **อ้างอิง:** docs/03-sections.md · OpenCV (morphology, connectedComponentsWithStats) · ย้ายมาจาก notebooks/preprocess_lab/labkit.py ตามที่ docstring ระบุ
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ · ถูกใช้โดย sections/build.py, crops.py, read.py, cli.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_section_layout.py, tests/test_sections_dotted.py · ออก: รายการ dict `{id, kind (cell|text|table), bbox, table, keep, ink_ratio, components, part?, parts?}`

<a id="p2-34"></a>
### src/fin_extractor/sections/images.py
- **หน้าที่:** เตรียมภาพรายส่วนก่อน OCR สามวิธี (`VARIANTS = luma | flat | bin`) และหน้ากากพื้นสี
- **หลักการทำงาน:** `gray_value_channel` เทาแบบ max(B,G,R) ให้สีที่ไม่ใช่หมึกดำเกือบขาว · `flatten_background` หารด้วยพื้นหลังจาก morphological closing (kernel = 4% ของด้านสั้น ขั้นต่ำ 15) · `binarize_inverted` ตัวอักษรขาวบนดำ ตัดสินจากระยะสี Lab จากสีพื้นรอบข้าง (median `BG_KERNEL = 31` บนภาพย่อ `BG_SCALE = 4`) เกณฑ์ = max(Otsu, `BIN_FLOOR = 28`) · `fill_masks` หาพื้นสีและตัวอักษรบนพื้นสี เพื่อไม่ให้ผังตัดผ่าแถบสี · `table_columns` + `drop_empty_rows` + `drop_empty_rows_by_table` ทาดำแถวตารางที่ช่องค่าว่าง (ฟอร์มพิมพ์รายการล่วงหน้า เช่น 50 ทวิ) โดยนับชิ้นหมึกที่ไม่ใช่จุดไข่ปลา/เศษเส้น (`DOT_MAX_H=10, MAX_GLYPH_H=40, MIN_GLYPH_AREA=60, MIN_GLYPH_W=3, MIN_RULE_H=80, MIN_RULES=4`) · ค่าคงที่วัดจากชุดสแกนทดสอบไม่กี่ใบ ไม่ใช่ค่าที่พิสูจน์แล้ว (ตามที่ไฟล์ระบุ)
- **อ้างอิง:** docs/03-sections.md · OpenCV (Otsu, Lab, medianBlur) · ย้ายมาจาก labkit.py ตามที่ docstring ระบุ
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ · ถูกใช้โดย sections/build.py, sections/regions/run.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_binarize_sections.py · ออก: ภาพ uint8 (ไม่เขียนไฟล์เอง)

<a id="p2-35"></a>
### src/fin_extractor/sections/graphics.py
- **หน้าที่:** ส่วนที่ไม่ส่งเข้า OCR: ระบาย QR/บาร์โค้ดก่อนแบ่งส่วน และ (ทางเลือก) หดกรอบส่วนให้เหลือแค่ข้อความ
- **หลักการทำงาน:** `find_codes` ย่อภาพเป็น `ref_dpi` ของ `configs/regions/pipeline.yaml` แล้วเรียก `regions.codes.find_codes` ขยายกล่องด้วย `PAD_PX = 6` คืนกล่องพิกัดภาพเต็ม + ข้อความที่ถอดได้ · `blank` ระบายขาว · `mark_sections` ใส่คีย์ `masked` ให้ส่วนที่ทับกล่อง (ใช้ในลายนิ้วมือผัง ผล OCR เก่าจึงใช้ต่อไม่ได้) · `trim_sections` (`TRIM_MODES = all | text-lr`) ใช้ `regions.geometry.trim_box` กับหน้ากากข้อความระดับหน้า เก็บกรอบเดิมใน `band` · ตาม docstring: ไม่ตรวจโลโก้/ตรายางทั่วไป เพราะแยกจากลายมือสีน้ำเงินไม่ได้
- **อ้างอิง:** docs/03-sections.md, docs/03-regions.md · ค่าใน configs/regions/pipeline.yaml · ตัวถอดรหัสอยู่ใน regions/codes.py (ดู 03-regions-layout.md)
- **ความสัมพันธ์:** เรียกใช้ sections/regions/{codes, geometry, masks} (geometry/masks แบบ lazy ใน `trim_sections`) และอ่านไฟล์ yaml · ถูกใช้โดย sections/build.py, sections/crops.py, scripts/demo/ocr_demo_app.py

<a id="p2-36"></a>
### src/fin_extractor/sections/crops.py
- **หน้าที่:** ตัดภาพส่วนจากภาพ final ตามผังที่บันทึกไว้ (ขั้น 3 ใช้ในขั้น 4)
- **หลักการทำงาน:** `load_final_image` หา `<ไฟล์>_p1.png` ใต้ `preprocess_final` · `masked_final` ระบาย QR/บาร์โค้ดตาม `masked_codes` ในผัง (ภาพเดียวกับที่ใช้แบ่ง) · `iter_section_crops` อ่าน `layout/<ไฟล์>.json` แล้ว yield `(section, crop ความละเอียดเต็ม)` เฉพาะ `keep` (ปรับด้วย `keep_only`) โดยแปลงพิกัดสำเนา 1600 px กลับด้วย `crop_full` ไม่มีภาพ final = `FileNotFoundError`
- **อ้างอิง:** docs/03-sections.md (ออกแบบเองของโครงงาน)
- **ความสัมพันธ์:** เรียกใช้ io, paths.py, sections/graphics.py, sections/layout.py · ถูกใช้โดย sections/build.py, sections/read.py · ทดสอบโดย tests/test_sections_flow.py

<a id="p2-37"></a>
### src/fin_extractor/sections/build.py
- **หน้าที่:** ขั้น 3a-3b: สร้างผัง (`build_layouts`) และภาพรายส่วน (`build_images`) ลงดิสก์ ใช้ CPU ไม่เรียก OCR
- **หลักการทำงาน:** `page_images` ค้น `*_p1.png` ใต้ `final/` · `build_layouts` ต่อไฟล์: อ่านภาพ, (ถ้า `mask_codes`) `G.find_codes` + `G.blank`, `resize_to_work`, Otsu, (ถ้า `fill_text`) `fill_masks`, `L.layout_sections`, `G.mark_sections`, (ถ้า `trim`) `G.trim_sections` แล้วเขียน `layout/<ไฟล์>.json` เฉพาะคีย์ `layout, layout_sections, layout_params, masked_codes` (คีย์อื่นคงเดิม) และ `<ไฟล์>_layout.png` (น้ำเงิน=ตาราง ส้ม=ข้อความ เขียว=ช่อง แดง=ว่าง) · dpi ของภาพ = `pdf_dpi` x `scale` จาก meta · `build_images` ต่อไฟล์/วิธี สร้าง `images/<วิธี>/<ไฟล์>/sNN.png` + `index.json` (โฟลเดอร์เดิมของวิธีนั้นถูกลบก่อน) และ `drop_empty_rows` ทาดำแถวเฉพาะแบบ bin
- **อ้างอิง:** docs/03-sections.md, docs/15-system-flow.md
- **ความสัมพันธ์:** เรียกใช้ io, paths.py, preprocessing/{binarize, enhance}, sections/{graphics, images, layout, crops}, stages.py (lazy `read_meta`) · ถูกใช้โดย cli.py, sections/flow.py, sections/combs.py, sections/regions/run.py, scripts/demo/comb_view_app.py, scripts/eval/{groundtruth_app, measure_combs}.py · ทดสอบโดย tests/test_sections_flow.py · เข้า: `02_preprocess/.../final/` ออก: `03_sections/<ds>/<profile>/{layout, images}/`

<a id="p2-38"></a>
### src/fin_extractor/sections/flow.py
- **หน้าที่:** ตัดสินว่าขั้นใดของ flow ห้าขั้น (`STAGES = preprocess, layout, images, ocr, extract`) ของแต่ละไฟล์ "ยังใช้ได้" จึงข้ามได้
- **หลักการทำงาน:** `layout_is_current` = ไฟล์ผังมี ใหม่กว่าภาพ final และพารามิเตอร์ใน `layout_params` (table_mode, max_piece_frac, fill_text_ink, dotted_rules, mask_codes, trim_sections) ตรงกับที่สั่ง (ผังเก่าไม่มีคีย์ = ค่าแบบเดิม) · `images_are_current` = `index.json` ของทุกวิธีใหม่กว่าผังและ (id, bbox) ตรงกับ `kept_layout` · `orientation_flags` รายงานหน้าที่ตรวจทิศไม่ได้ (`orientation_error` ใน meta) · `stems_needing`, `final_stems` · ขั้น ocr ตรวจใน `read_dataset` ส่วน extract ทำใหม่ทุกครั้ง · ไฟล์นี้ไม่ตัดสินขั้น combs (combs.py ตัดสินข้ามด้วยตัวเอง)
- **อ้างอิง:** docs/15-system-flow.md
- **ความสัมพันธ์:** เรียกใช้ paths.py, sections/build.py, sections/read.py, stages.py (lazy) · ถูกใช้โดย cli.py · ทดสอบโดย tests/test_sections_flow.py

<a id="p2-39"></a>
### src/fin_extractor/sections/read.py
- **หน้าที่:** ขั้น 4: ส่งภาพรายส่วนให้ตัวอ่านทีละภาพ เก็บข้อความ+ที่มา และประกอบ `.md` ที่ขั้น extract อ่าน
- **หลักการทำงาน:** `read_dataset` ตรวจอินพุตทุกไฟล์ก่อนโหลดโมเดล (ภาพย่อยไม่ตรงผัง = `sys.exit` ผ่าน `clean_index`) ข้ามถ้าทุกไฟล์ `_is_done` (complete + ลายนิ้วมือผังตรง) ต่อไฟล์: ผลเดิมลายนิ้วมือไม่ตรง = ทำใหม่ทั้งไฟล์ ถ้าค้างให้ต่อจากส่วนที่เสร็จ แล้วอ่านส่วน `keep` ด้วย `make_reader(...).recognize` (variant `color` ตัดจากภาพ final ในหน่วยความจำ) บันทึก `.sections.json` ทุกภาพ ถ้าตัวอ่าน error จะบันทึกแล้ว `sys.exit` ให้รันซ้ำเพื่อต่อ (เหตุผลในโค้ด: CUDA context มักเสีย) ปล่อย VRAM ด้วย `torch.cuda.empty_cache()` เฉพาะ `TORCH_ENGINES` · `fingerprint` = (id, bbox, `masked`) ของส่วนที่เก็บ · `write_markdown` รวมผลแยกซ้าย/ขวา (`.split.json`) และข้อความเสริม (`.coverage.json`) เมื่อลายนิ้วมือตรง เขียน `.md` (คอมเมนต์ `<!-- sNN kind -->` นำแต่ละท่อน) + `.chunks.json` (`chunks_of`, `script_mix`) · `markdown_blocks` รองรับท่อนเสริมต่อท้ายหน้า (`supplement`) และ `inline_supplement` (ท่อนเสริมวางต่อท้ายท่อนของส่วนนั้นทันที ตามคอมเมนต์คือกรอบเลขภาษี) · `REGIONS_VARIANT = "regions-luma"` สลับไปอ่าน crops ของ regions · ไฟล์นี้อ่าน `inline_supplement` แต่ไม่มีโค้ดใน `src/` ตั้งค่านี้ ผู้ตั้งค่าคือเว็บเดโม `scripts/demo/ocr_demo_app.py` (`merge_comb_text`) เท่านั้น เส้นทาง `sections` ของ service ไม่ตั้งค่านี้ (ผลกรอบเลขเข้าทาง `combs.json` ที่ขั้น extract แทน)
- **อ้างอิง:** docs/04-ocr.md, docs/04-openthai-ocr.md, docs/15-system-flow.md
- **ความสัมพันธ์:** เรียกใช้ extraction/rule_extractor.py (`SUPPLEMENT`), io, paths.py, readers, sections/{crops, layout}, sections/coverage.py (lazy `normalize_digits` เพราะ coverage import read กลับ) · ถูกใช้โดย cli.py, api/runner.py, sections/{compare, coverage, flow}.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_comb_extraction.py, test_coverage.py, test_regions.py, test_second_reader.py, test_section_layout.py, test_sections_flow.py · ออก: `04_ocr/<ds>/<engine>/<variant>/<ไฟล์>/<ไฟล์>_p1.{sections.json, md, chunks.json}`

<a id="p2-40"></a>
### src/fin_extractor/sections/coverage.py
- **หน้าที่:** ชั้นตรวจความครบของ OCR รายส่วนหลังตัวอ่านหลัก: ใช้ตัวอ่านบรรทัดบน CPU เป็นตัวตรวจ ถ้าพบค่าที่ตัวอ่านหลักไม่เห็นก็อ่านใหม่แบบแยกซ้าย/ขวาหรือแนบข้อความเสริม
- **หลักการทำงาน:** (1) `check_dataset` ให้ตัวอ่านเสริม (`coverage_check.engine` ค่าตั้งต้น `openthai-text`) อ่านภาพชุดเดียวกัน แล้ว `missing_values` เทียบยอดเงิน (เทียบเป็นตัวเลข quantize 0.01 และนับจำนวนครั้ง) วันที่ และรหัสยาว (>= `MIN_CODE_LEN = 10` ตัว มีตัวเลข) ที่ตัวอ่านเสริมเห็นแต่ตัวอ่านหลักไม่เห็น หลัง `normalize_digits` (แก้ O ติดเลข) (2) ส่วนที่ขาด: `split_column` หาแนวว่างตลอดความสูงใกล้กึ่งกลาง ให้ตัวอ่านหลัก (โหลดเฉพาะเมื่อจำเป็น) อ่านครึ่งซ้าย/ขวา รับผลเมื่อค่าที่ขาดลดลงเท่านั้น (`accepted`) (3) ส่วนที่ยังขาดยอดเงิน วันที่ หรือเลขภาษี 13 หลักที่ผ่าน checksum (`new_tax_ids` ไม่นับเลขที่ต่างจากที่ตัวอ่านหลักอ่านได้หนึ่งหลัก) ติดธง `flagged` และ `write_markdown` แนบข้อความเสริมต่อท้าย `.md` รหัสทั่วไปไม่ใช้ตัดสินเพราะ O/0 I/1 เพี้ยน · `word_coverage` ให้กรอบคำที่ไม่พบ ไว้วาดภาพตรวจ · ข้ามเมื่อปิด `coverage_check.enabled`, engine หลักคือตัวตรวจเอง หรือ variant `color` · ตัวอ่านเสริมใช้ไม่ได้ = พิมพ์แล้วข้าม ไม่ล้ม flow · ผลเดิมใช้ซ้ำเมื่อลายนิ้วมือผัง (และค่าตั้งตัวอ่านเสริม) ตรง · ตัวเลขผลวัด (ยอดเงินถูก 27 เป็น 33 ฯลฯ) อยู่ใน docstring ของไฟล์ ยังไม่ได้ตรวจซ้ำ
- **อ้างอิง:** docs/04-openthai-ocr.md §7 (ผลวัดที่ไฟล์อ้างถึง) · ตัวตรวจเส้นของ regions/lines.py (ดู 03-regions-layout.md)
- **ความสัมพันธ์:** เรียกใช้ extraction/patterns.py, io, paths.py, readers (`make_reader`, `TORCH_ENGINES`, lines), validation/tax_id.py, sections/read.py, sections/regions/{lines, run} (lazy) · ถูกใช้โดย cli.py, sections/read.py (lazy), scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_coverage.py, test_second_reader.py, test_supplement_tax_id.py · ออก: `<ไฟล์>_p1.coverage.json`, `.split.json` และ `.md`/`.chunks.json` ที่เขียนใหม่

<a id="p2-41"></a>
### src/fin_extractor/sections/compare.py
- **หน้าที่:** เทียบผลสกัดข้ามวิธีภาพ (luma/flat/bin/regions-luma) จาก manifest โดยปฏิเสธแถวที่เทียบกันไม่แฟร์
- **หลักการทำงาน:** `compare_variants` อ่าน `manifest.json` ของแต่ละวิธี และ `.sections.json` แล้วติดธงต่อไฟล์: `ไม่มีผล`, `ผลเก่ากว่าผัง` (mtime เทียบไฟล์ผัง ยกเว้น regions-luma ที่ผังเขียนใหม่ทุกรอบ), `drop-empty-rows` (index มีคีย์ `rows`), `ผังต่างกัน` (ลายนิ้วมือผังต่างกันระหว่างวิธี ไม่นับ regions-luma) ยอดรวมนับเฉพาะแถวไม่มีธง (ฟิลด์ขาด, เช็คไม่ผ่าน, incomplete) `to_markdown` ทำตาราง ไฟล์ระบุว่าวัดความครบ ไม่ใช่ความถูก
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ paths.py, sections/read.py · ถูกใช้โดย cli.py · ทดสอบโดย tests/test_sections_flow.py · เข้า: manifest.json + .sections.json ออก: dict/Markdown

<a id="p2-42"></a>
### src/fin_extractor/sections/combs.py
- **หน้าที่:** ขั้นอ่านกรอบเลข (ช่องกรอกเลขทีละหลัก เช่น เลขภาษี) ในขั้น ocr ของ flow หลัก: หากรอบจากภาพ final ด้วย contour แล้วอ่านทั้งแถวด้วยตัวอ่านบรรทัดบน CPU เก็บผลข้างข้อความดิบเป็น `<ไฟล์>_p1.combs.json`
- **หลักการทำงาน:** `read_dataset_combs` (cli.py เรียกหลัง `read_dataset` และ `check_dataset`) ต่อไฟล์: ภาพ final, `cm.normalize_map` (normalize แบบเดียวกับขั้น regions, dpi = `loader.pdf_dpi` x `scale`), `read_page_combs(img, lazy_reader, read_labels=(mode == "auto"), min_cells=comb_min_cells(cfg))` โดย `lazy_reader` โหลด `cpu_cell_reader` เมื่อมีกรอบให้อ่านจริงเท่านั้น (ไม่มีกรอบ = ไม่โหลดโมเดล เก็บผลว่าง) เขียน `{source, mode, signature, reads}` โดยตัดคีย์ `decision` ออก · `_signature` = JSON ของ `combs` + `openthai-text` ใน config ใช้ผลเดิมซ้ำเมื่อ `.combs.json` ไม่เก่ากว่าภาพ final และ signature ตรง (ข้ามได้ด้วย `redo`) · ต้องมี `<ไฟล์>_p1.md` อยู่แล้วจึงทำ · `combs_file`, `load_combs` (ไม่มีไฟล์ = `None`, มีไฟล์แต่ไม่พบกรอบ = `[]`, คืน `CombRead` โดยตัดคีย์ที่ไม่รู้จัก) · `comb_mode` (ใน pipeline.py): `combs.enabled: false` หรือ `mode: off` = ไม่ทำอะไร ค่าตั้งต้น `auto` · ข้อผิดพลาดใด ๆ ต่อไฟล์ถูกจับ พิมพ์เหตุผล แล้วข้ามไฟล์นั้น (flow หลักไม่ล้ม) · ขั้น extract ใน cli.py ส่งผลผ่าน `pipe.process_raw(..., comb_reads=load_combs(p))` เพื่อเติมฟิลด์ตาม `pipeline.apply_combs` และเป็นสัญญาณ ocr_agree ของ decision engine (ตรวจกับโค้ด 2026-12-17: cli.py ส่ง `comb_reads=load_combs(p)` → `pipeline.apply_combs` ติดแหล่ง `"comb"` และสร้าง `IndependentEvidence` agree/disagree/one_sided (`comb_signal` สำหรับเลขภาษี) ส่งต่อผ่าน `assess(extra_independent=...)` เข้า `review` → `decision/signals.ocr_signal` นับแหล่งที่ไม่ใช่ rules/llm เป็น ocr_agree โดย agree→agree, disagree→conflict ส่วน one_sided (มีแต่กรอบเลข ไม่มีข้อความให้เทียบ) ยังเป็น missing) ไฟล์นี้ (เพิ่มเมื่อ 2026-12-16) ทำให้ ocr_agree ใน service ไม่เป็น missing เสมออีกต่อไป
- **อ้างอิง:** docs/16-decision-engine.md, docs/05-extraction.md · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ extraction/comb_tax_id.py (`CombRead`, `read_page_combs`), io, paths.py, pipeline.py (`comb_mode`, `comb_min_cells`), stages.py, sections/build.py (`page_images`) · lazy import ในฟังก์ชัน: sections/regions/comb_measure, sections/regions/run (`RegionConfig`), readers/cell.py (ตรวจด้วยการไล่ AST 2026-12-17) · ถูกใช้โดย cli.py (lazy ทั้งขั้น ocr และ extract) · ทดสอบโดย tests/test_sections_combs.py · เข้า: `final/*_p1.png` + `<ไฟล์>_p1.md` ออก: `<ไฟล์>_p1.combs.json`

<a id="part3"></a>

## ส่วนที่ 3: ผังแบบ regions (sections/regions) และตัวหากรอบเลข

### ภาพรวมกลุ่ม

กลุ่มนี้คือขั้น 3 ของ pipeline ในโหมดค่าตั้งต้น (`sections --layout regions`): รับภาพ final ของขั้น 2 (ตั้งตรงแล้ว render 300 dpi) ย่อเป็น `ref_dpi` (200 dpi) เพื่อตรวจโครงหน้า แล้วแบ่งเป็น region/ตาราง/ช่อง ตัด crop จากภาพ final ความละเอียดเต็มส่งให้ขั้น OCR รายส่วน โค้ดส่วนใหญ่คัดลอกจากโปรเจกต์ `learning/preprocess_finance` โดยค่าคงที่วัดที่ 200 dpi นอกจากนี้มี `comb_contour.py` และ `comb_measure.py` ซึ่งเป็นตัวหา "กรอบเลข" (แถวช่องสี่เหลี่ยมกรอกตัวเลขทีละหลัก เช่น เลขประจำตัวผู้เสียภาษี) ที่ไม่ได้อยู่ในลำดับงานของ `run_page` แต่ถูกเรียกในขั้น ocr ของ flow หลักผ่าน `sections/combs.py` (`comb_measure.normalize_map` แล้ว `comb_contour.find_combs` ผ่าน `extraction/comb_tax_id.read_page_combs`) และจากสคริปต์ demo/eval (`comb_measure.measure` ยังเป็นตัววัดสำรวจเท่านั้น) ค่าของผังอยู่ที่ `configs/regions/pipeline.yaml` ไฟล์เดียวใช้กับทุกเอกสาร (ไม่มี template รายชนิด)

```
02_preprocess/<dataset>/<profile>/ (ภาพ final)
   -> run.run_page: ย่อ ref_dpi -> normalize -> mask QR/barcode -> regions (เส้นนอน/ช่องว่าง)
      -> tables (เส้นตั้ง) -> export (หดขอบ + ตัดท่อน + crop)
   -> 03_sections/<dataset>/<profile>/regions/<ไฟล์>/
        manifest.json, sections.json, crops/*.png, crops/index.json, 01..06_*.png
   -> ขั้น OCR รายส่วน (sections/read.py) อ่าน sections.json + crops/index.json

ภาพ final --> comb_measure.normalize_map --> comb_contour.find_combs (ตัวหากรอบเลขจริง)
          --> extraction/comb_tax_id.py --> sections/combs.py (ขั้น ocr ของ flow หลัก) --> .combs.json
ภาพ normalize --> comb_measure.measure   (ตัววัดสำรวจ)       --> scripts/eval, scripts/demo
```

<a id="p3-43"></a>
### configs/regions/pipeline.yaml

- **หน้าที่:** ค่าตั้งของผัง regions ทั้งหมด (พิกเซลที่ 200 dpi) โหลดโดย `run.RegionConfig`
- **หลักการทำงาน:** ส่วนหลักคือ `ref_dpi: 200` · `defaults` (`use_lines`, `mask_codes`) · `normalize.margin_frac` · `mask` (เกณฑ์หา QR/บาร์โค้ด: `min_size_frac`, `qr_min_density`, `barcode_min_vert_ratio`) · `lines` (`min_len_frac`, `v_min_len_frac`) · `tables` (`vline_cover`, `col_tol_px`, `max_header_h`, `split_row_min_h`, `row_gap_px`, `min_row_h`, `anchor_tol_px` ฯลฯ) · `regions.pad_frac` · `generic` (`min_lines`, `cut_min_len_frac`, `cut_search_px`, `keep_ruled_tables`, `min_strip_px`, `band_gap_frac`, `max_bands` ฯลฯ) · `export` (`min_ink_frac`, `min_text_components: 4`, `trim`, `variants: [luma]`, `max_piece_frac: 0.3`) คอมเมนต์ในไฟล์ระบุว่าค่าคัดลอกจาก preprocess_finance ที่วัดบนสแกนชุดทดสอบชุดเดียวกัน และ `min_text_components`/`max_piece_frac` มีที่มาเขียนไว้ (`max_piece_frac` ยืมจาก MAX_PIECE_FRAC ของผัง section เดิม ยังไม่ได้วัดค่าอื่นในโหมดนี้) ค่ากรอบเลข (`combs.min_cells`) ไม่อยู่ที่นี่ แต่อยู่ใน `configs/default.yaml`
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ไม่มี template หรือการตั้งค่ารายไฟล์", "ตัด region สูงเป็นท่อน", "ไม่ส่งท่อนที่ไม่มีข้อความเข้า OCR") · docs/03-sections.md · ที่มาของค่าคือ learning/preprocess_finance ของโครงงานเอง
- **ความสัมพันธ์:** ถูกอ่านโดย `src/fin_extractor/sections/regions/run.py` (`RegionConfig`, `CONFIG_DIR = PROJECT_ROOT / "configs" / "regions"`) และอ่านตรงโดย `sections/graphics.py` (`CONFIG`, ค่า `mask`/`ref_dpi`/`export.trim_pad_px`) · `RegionConfig().cfg` ถูกใช้ต่อใน `sections/coverage.py` (`split_column`, ค่า `lines`) และ `sections/combs.py` (ส่งให้ `comb_measure.normalize_map`) · ถูกส่งเป็น `rc_cfg`/`cfg` ให้ `comb_measure.normalize_map`/`existing_structure` ในสคริปต์ demo/eval

<a id="p3-44"></a>
### src/fin_extractor/sections/regions/__init__.py

- **หน้าที่:** docstring อธิบายแพ็กเกจเท่านั้น (ไม่มีโค้ด)
- **หลักการทำงาน:** สรุปว่าผัง regions รวมเทคนิค normalize, ระบาย QR/บาร์โค้ด, แถบตามเส้นนอน, ตาราง → ช่อง → key/value และตัด crop ให้เหลือข้อความ ลำดับงานอยู่ที่ `run.py`
- **อ้างอิง:** docs/03-regions.md
- **ความสัมพันธ์:** ไม่ import อะไร · ถูกอ้างเป็นแพ็กเกจโดย `comb_measure.py`, `run.py`, `split.py`, `sections/coverage.py`, `sections/graphics.py`, `sections/combs.py`, `extraction/comb_tax_id.py`, scripts/demo และ scripts/eval · ทดสอบโดย tests/test_regions.py, tests/test_regions_comb.py

<a id="p3-45"></a>
### src/fin_extractor/sections/regions/masks.py

- **หน้าที่:** หน้ากากหมึก/เส้น/ข้อความที่ใช้ตรวจโครงหน้า (ใช้ภายใน ไม่ส่งเข้า OCR)
- **หลักการทำงาน:** `ink_mask` = Gaussian blur 3x3 บนภาพเทา แล้ว Otsu แบบกลับด้าน (หมึก = 255) · `line_masks(mask, min_frac)` หาเส้นนอน/ตั้งยาวด้วย morphological opening (kernel ยาว `w*min_frac` และ `h*min_frac*0.5`, ขั้นต่ำ 10 px) · `text_mask` = หมึกลบเส้นยาว (min_frac 0.1) เหลือเฉพาะข้อความ/ลายมือ ค่าคงที่วัดที่ 200 dpi จึงใช้กับภาพที่ย่อเป็น 200 dpi เท่านั้น
- **อ้างอิง:** OpenCV (Otsu threshold, morphology) · คัดลอกจาก preprocess_finance (ตามที่ docstring ระบุ) · docs/03-regions.md
- **ความสัมพันธ์:** เรียกใช้ `preprocessing/enhance.py` (`to_gray`) · ถูกใช้โดย `codes.py`, `comb_contour.py`, `comb_measure.py`, `geometry.py`, `lines.py`, `run.py`, `split.py`, `sections/graphics.py`

<a id="p3-46"></a>
### src/fin_extractor/sections/regions/geometry.py

- **หน้าที่:** หากรอบอ้างอิงของหน้า (ขอบเขตเนื้อหา), ขยายกรอบ, ตัดภาพ และหดกล่องให้เหลือข้อความ
- **หลักการทำงาน:** `content_bbox` หา connected components ของ `ink_mask` (หลัง open 2x2) ทิ้งชิ้นที่เล็กกว่า `2e-5` ของพื้นที่หน้า และชิ้นที่ติดขอบ (ระยะ 8 px) ที่บาง-ยาวหรือทึบ (เงา/แถบดำของสแกนเนอร์) แล้วคืนกล่องรวมของที่เหลือ · `pad_box`/`crop` · `trim_box(text, box, pad_px=6, min_area=8)` หดกล่องตามชิ้นข้อความบนหน้ากากข้อความระดับหน้า ทิ้งชิ้นพื้นที่ < 8 และ "เศษเส้น" (ด้านสั้น ≤ 2 px และด้านยาว ≥ 15 px) ไม่เหลือ = None
- **อ้างอิง:** OpenCV `connectedComponentsWithStats` · docs/03-regions.md ("ลำดับงาน") · คัดลอกจาก preprocess_finance
- **ความสัมพันธ์:** เรียกใช้ `masks.py` · ถูกใช้โดย `codes.py`, `comb_measure.py` (`content_bbox`, `pad_box`, `crop`, `trim_box`), `run.py`, `split.py`, `sections/graphics.py` · ทดสอบโดย tests/test_regions.py

<a id="p3-47"></a>
### src/fin_extractor/sections/regions/lines.py

- **หน้าที่:** ตรวจเส้นตารางนอน/ตั้ง และหาแนวตัดที่ไม่ผ่าข้อความ
- **หลักการทำงาน:** `detect_hlines` (line_masks min_frac 0.08 + dilate 1x3, เก็บ component ที่ยาว ≥ `min_len_frac`×กว้าง และหนา ≤ 2% สูง, รวมเส้นที่ห่าง ≤ 8 px; ไม่ปิดช่องว่างโดยตั้งใจ เพื่อไม่ให้เส้นจุดไข่ปลากลายเป็นเส้น) · `detect_vlines` (open แนวตั้งยาว `min_len_frac`×กว้าง, ทิ้งเส้นที่สองข้างเป็นหมึกเกิน 50% เพราะเป็นแถบสีทึบ, รวมเส้นที่ x ห่าง ≤ 6 px) · `MIN_COLUMN_RULES = 3` และ `crosses_column_rule` ตัดสินว่าแนวตัด y อยู่กลางตารางที่มีคอลัมน์ไหม (นับเส้นตั้งที่พาดผ่าน y ห่างปลายเส้นเกิน tol) · `safe_cut` เลือก y ที่ตัดแล้วไม่ผ่าข้อความ ถ้าไม่ได้ค้นหาแถวว่างภายใน `search_px`
- **อ้างอิง:** docs/03-regions.md · docs/03-sections.md · คัดลอกจาก preprocess_finance
- **ความสัมพันธ์:** เรียกใช้ `masks.py` · ถูกใช้โดย `comb_measure.py`, `run.py`, `split.py`, `sections/coverage.py` · ทดสอบโดย tests/test_regions.py

<a id="p3-48"></a>
### src/fin_extractor/sections/regions/codes.py

- **หน้าที่:** หา QR/บาร์โค้ด ถอดรหัสเก็บใน manifest แล้วระบายขาวก่อนแบ่ง region
- **หลักการทำงาน:** `find_codes` ใช้ heuristic เรขาคณิตหาผู้สมัคร (close 15x15 แล้ว components) เพราะตัวตรวจ QR ของ OpenCV อย่างเดียวพลาดมาก: QR = สัดส่วน 0.7-1.4 และ density ≥ `qr_min_density`; บาร์โค้ด = สัดส่วน ≥ 2.5, อัตราส่วนพลังงานขอบตั้ง/นอน (Sobel) ≥ `barcode_min_vert_ratio` และ density ≥ 0.3 · `_bar_rows` หดกล่องบาร์โค้ดให้เหลือแถวที่มีการเปลี่ยนขาว/ดำมาก (คงเลขใต้แท่ง) · `_decode` ถอดรหัสด้วย `cv2.QRCodeDetector` / `cv2.barcode.BarcodeDetector` ที่สเกล 1x และ 2x · `blank` ระบายกล่อง (+pad 6 px) เป็นสีขาว
- **อ้างอิง:** OpenCV QRCodeDetector / barcode module · ตัวเลขเกณฑ์ที่ docstring อ้าง (ข้อความ ~0.25-0.37, QR ~0.55) เป็นค่าวัดของโครงงาน · docs/03-regions.md
- **ความสัมพันธ์:** เรียกใช้ `geometry.py`, `masks.py` · ถูกใช้โดย `run.py`, `sections/graphics.py` · ข้อมูลออก: รายการ `codes` ใน manifest (kind, box, data) · ไม่มีเทสต์ที่ import ไฟล์นี้ตรง ทดสอบทางอ้อมผ่าน tests/test_sections_flow.py (`test_qr_codes_are_blanked_before_the_layout_and_never_reach_ocr` ผ่าน `build_layouts` → `sections/graphics.py`)

<a id="p3-49"></a>
### src/fin_extractor/sections/regions/split.py

- **หน้าที่:** แบ่งหน้าเป็น region: แถบตามเส้นนอน หรือแถบตามช่องว่างเมื่อมีเส้นน้อย และรวมแถบที่คั่นด้วยเส้นตั้งของตาราง
- **หลักการทำงาน:** `generic_regions`: ถ้ามีเส้นนอนยาว ≥ `cut_min_len_frac` อย่างน้อย `min_lines` (3) เส้น เรียก `line_strips` (ตัดที่เส้นด้วย `lines.safe_cut`, ผสานแถบบางกว่า `min_strip_px`, ทิ้งแถบที่แทบไม่มีหมึก `min_strip_ink`; ชื่อ `strip_NN`, mode `generic:lines`) ไม่งั้นใช้ `whitespace_bands` + `merge_bands` (รวมคู่ที่ห่างน้อยสุดจนเหลือ ≤ `max_bands`; ชื่อ `band_NN`, mode `generic:bands`) แล้ว pad กล่อง · `merge_ruled` รวมแถบติดกันที่รอยต่อมีเส้นตั้งพาด (`lines.crosses_column_rule`) เป็น region เดียว เพื่อให้หัวคอลัมน์อยู่ภาพเดียวกับแถวข้อมูล เก็บ `header` (กล่องแถบแรก) ไว้แปะซ้ำเมื่อตารางถูกตัดตามความสูง
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ตารางที่มีคอลัมน์: อยู่กับหัวคอลัมน์เสมอ") · docs/03-sections.md
- **ความสัมพันธ์:** เรียกใช้ `lines.py`, `geometry.py`, `masks.py` (และ `__init__`) · ถูกใช้โดย `run.py`, `comb_measure.py` (ใน `existing_structure` แบบ lazy import) · ทดสอบโดย tests/test_regions.py

<a id="p3-50"></a>
### src/fin_extractor/sections/regions/tables.py

- **หน้าที่:** สร้างตารางจากแถบ: แถว x คอลัมน์ (เส้นตั้ง) → ช่อง และจับคู่ key/value ตามตำแหน่ง
- **หลักการทำงาน:** `separators` หา x ของเส้นตั้งที่พาดอย่างน้อย `vline_cover` ของความสูงแถว · `compatible` ตัดสินว่าสองแถวเป็นตารางเดียวกันจากเส้นตั้งด้านในที่ตรงกัน · `build_tables` จัดกลุ่มแถบที่มี ≥ 3 เส้นแบ่ง (≥ 2 ช่อง) เป็นตาราง (แถบหัวสีทึบ `_is_header_bar` เริ่มตารางใหม่หรือยืมคอลัมน์ของแถวล่าง) แถวแรก = หัว (key) แถวถัดไป = ค่า; key ของแต่ละช่องคือช่องหัวที่ซ้อนกันในแกน x มากสุด (ไม่ใช้ดัชนีคอลัมน์ เพื่อรองรับหัวที่รวมช่อง) · แถวสูงกว่า `split_row_min_h` ที่ไม่มีเส้นนอนคั่นถูกแยกเป็นรายการด้วย `split_rows` (คอลัมน์ "สมอ" ซ้ายสุดที่มีข้อความเป็นตัวเริ่มรายการ) · `_borrow_header_seps`, `_text_crosses` จัดการเส้นที่หัวตารางขาด · `header_evidence` ให้คะแนนหัวจาก 4 หลักฐานเรขาคณิต (แถวแรก, แรเงา, เติมทุกคอลัมน์, เตี้ยกว่าแถวข้อมูล) · `layout` = `grid` หรือ `boxes` · `_no_slivers` ทิ้งเศษเส้นคอลัมน์ (ใช้ซ้ำใน `pieces.py`)
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ลำดับงาน") · คัดลอกจาก preprocess_finance
- **ความสัมพันธ์:** เรียกใช้ `preprocessing/enhance.py` (`to_gray`) · ถูกใช้โดย `pieces.py`, `run.py`, `comb_measure.py` (lazy) · ทดสอบโดย tests/test_regions.py · ข้อมูลออก: `stages.tables` ใน manifest และ `kv_pairs`

<a id="p3-51"></a>
### src/fin_extractor/sections/regions/pieces.py

- **หน้าที่:** หดขอบและตัด region สูงเป็นท่อนก่อนส่ง OCR โดยไม่ตัดกลางรายการ (แทน `sections.layout.split_rows` ในโหมด regions)
- **หลักการทำงาน:** `ink_runs` ระบายแถบรอบเส้นตั้ง, ลบเศษเส้นด้วย `tables._no_slivers`, หาช่วงแถวที่มีหมึก (ทิ้งช่วงสูง ≤ `SLIVER_H` = 2) · `item_starts` หา y ของบรรทัดที่มีข้อความในคอลัมน์ซ้ายสุด (เลขข้อ = รายการใหม่) · `cut_region` หดขอบบน/ล่างตามหมึก (+pad) ถ้าไม่เกิน `max_h` ก็จบ (`method` = whole) ไม่งั้นเลือกจุดตัดที่กลางช่องว่าง (`items` ถ้ามีจุดเริ่มรายการ ≥ 2 ไม่งั้น `gaps`) ทีละจุดโดยท่อนต้องสูงครึ่งถึงเต็มเพดาน เลือกช่องว่างที่กว้างสุด ถ้าไม่มีจุดในช่วงใช้จุดแรกที่เลยไป (ท่อนสูงเกินดีกว่าตัดกลางรายการ) · ไม่มีค่าคงที่ใหม่ ใช้ `tables.min_row_h` และ `export.trim_pad_px`
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ตัด region สูงเป็นท่อน")
- **ความสัมพันธ์:** เรียกใช้ `tables.py` · ถูกใช้โดย `run.py` · ทดสอบโดย tests/test_regions.py

<a id="p3-52"></a>
### src/fin_extractor/sections/regions/draw.py

- **หน้าที่:** ภาพตรวจด้วยตา (overlay region/ตาราง, contact sheet)
- **หลักการทำงาน:** `draw_regions` วาดกล่อง/ชื่อ region สีตาม `PALETTE` พร้อมเส้นนอนที่ตรวจเจอ · `draw_tables` วาดเส้นตั้ง ช่องหัว (แดง) ช่องค่า (เขียว) · `contact_sheet` ต่อภาพย่อหลายใบเป็นภาพเดียว (6 คอลัมน์ กว้างภาพละ 400 px) ใช้ debug เท่านั้น
- **อ้างอิง:** OpenCV drawing · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (คัดลอกจาก preprocess_finance)
- **ความสัมพันธ์:** ไม่ import โมดูลของโครงงาน · ถูกใช้โดย `run.py` · ข้อมูลออก: 04_regions.png, 05_tables.png, 06_pieces.png, contact_sheet.png

<a id="p3-53"></a>
### src/fin_extractor/sections/regions/run.py

- **หน้าที่:** ลำดับงานของโหมด regions ต่อหนึ่งหน้า และวนทั้งชุดข้อมูล เขียนภาพตรวจ + crop + manifest
- **หลักการทำงาน:** `run_page`: ย่อภาพเป็น `ref_dpi` (ไม่ขยายภาพเล็ก) → `geometry.content_bbox` + pad = normalize → `codes.find_codes`/`blank` → `lines.detect_hlines/vlines` → `split.generic_regions` → `tables.build_tables` (เฉพาะเมื่อ mode เป็น `generic:lines`) → export: `split.merge_ruled` (เมื่อ `keep_ruled_tables`) → ต่อ region: `trim_box`, ข้ามถ้าหมึกน้อยกว่า `min_ink_frac`, `pieces.cut_region` ตัดท่อน, `has_text` นับชิ้นข้อความบนภาพท่อนจริงต้อง ≥ `min_text_components` ไม่งั้นข้าม (`skipped`), ท่อนต่อ ๆ ไปของตารางมีแถวหัวคอลัมน์แปะบน (`header`) · `write` เขียน crop ตาม `variants` (`VARIANT_FUNCS`: color/luma/flat/bin) · `write_ocr_index` เขียน `sections.json` (`source: regions`) และ `crops/index.json` ให้ขั้น OCR อ่านเฉพาะ region (ไม่อ่านช่องตาราง เพื่อไม่ให้ข้อความซ้อน) · `run_dataset` วนภาพจาก `paths.preprocess_final` เขียน `summary.json` และ `contact_sheet.png` เมื่อรันทั้งชุด · พิกัดใน manifest มีทั้งบนสำเนา ref_dpi (`box`) และภาพ final (`box_page`) · `RegionConfig` โหลด yaml ครั้งเดียว
- **อ้างอิง:** docs/03-regions.md ("ลำดับงาน", "ผลอยู่ที่ไหน") · docs/03-sections.md · PyYAML, OpenCV
- **ความสัมพันธ์:** เรียกใช้ `config.py`, `io`, `preprocessing`, `sections/images.py`, และ `codes/draw/geometry/lines/masks/pieces/split/tables` ของแพ็กเกจนี้ รวมถึง import ภายในฟังก์ชัน `run_dataset` (lazy): `io.read_image`, `stages.read_meta`, `sections/build.page_images` · ถูกใช้โดย `cli.py`, `sections/coverage.py` (lazy `RegionConfig`), `sections/combs.py` (lazy `RegionConfig`), scripts/demo/comb_view_app.py, ocr_demo_app.py, scripts/eval/measure_combs.py · ทดสอบโดย tests/test_regions.py, tests/test_coverage.py · ข้อมูลเข้า `02_preprocess/<dataset>/<profile>/` ออก `03_sections/<dataset>/<profile>/regions/<ไฟล์>/`

<a id="p3-54"></a>
### src/fin_extractor/sections/regions/comb_measure.py

- **หน้าที่:** ตัววัดผู้สมัครกรอบเลขแบบหลวม ๆ (เฟส 0) เพื่อให้คนดูเรขาคณิต ไม่ใช่ตัวตรวจจริง และเป็นที่อยู่ของ `normalize_map` ที่ flow หลักใช้เตรียมภาพก่อนหากรอบเลข (ผ่าน `sections/combs.py`)
- **หลักการทำงาน:** `measure` หา "ชิ้นเส้นตั้งสั้น" (`_vertical_pieces`: open แนวตั้ง) จัดแถวตามระดับปลายบน/ล่าง (`_rows`) ตัดเป็นชุดที่ระยะห่างศูนย์กลางเส้นสม่ำเสมอ (`_even_runs`) แล้ววัด pitch, cell_w, ความหนาเส้น, ความยาวเส้นขอบบน/ล่าง (`_edge_run_frac`) และจำนวนชิ้นข้อความต่อช่อง (`count_text_components`) · คีย์เวิร์ดของ `measure` เป็นแค่ตัวกรองสำรวจ ไม่ถูกเขียนลง pipeline.yaml · `normalize_map`/`normalize` ทำ normalize ซ้ำแบบเดียวกับ `run_page` พร้อมคืนสเกล/offset เพื่อแปลงพิกัดกลับ · `existing_structure` เรียกฟังก์ชันเดิม (vlines, ตาราง, region) และ `compare_existing` เทียบเส้นคั่นกับ vline เดิม (รายงานอย่างเดียว) · `thumbnail` ตัดภาพขยายให้คนดู
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "กรอบเลขช่องตัวเลข") · แผนเดิม docs/draft-13-comb-detector-tdd-plan.md (docstring ระบุว่าอยู่ใน git history) · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ `geometry.py`, `lines.py`, `masks.py` และ import ภายในฟังก์ชัน `existing_structure` (lazy) ของ `split.py`, `tables.py` · ถูกใช้โดย `sections/combs.py` (lazy, `normalize_map`), scripts/demo/comb_draw.py, comb_view_app.py, ocr_demo_app.py, scripts/eval/measure_combs.py · ทดสอบโดย tests/test_regions_comb.py

<a id="p3-55"></a>
### src/fin_extractor/sections/regions/comb_contour.py

- **หน้าที่:** ตัวหากรอบเลขจริง: หาแถวช่องสี่เหลี่ยมขนาดเท่ากันที่กรอกตัวเลขทีละหลัก (จำนวนช่อง/การจัดกลุ่มไม่ตายตัว) และเตรียมภาพรายช่อง/รายแถวให้ตัวอ่าน
- **หลักการทำงาน:** `find_cells` ใช้ `ink_mask` → close (kernel = `close_k`×ความหนาเส้น t) → `findContours(RETR_CCOMP)` เก็บ hole ที่ `approxPolyDP` (ε = t) ได้ 4 จุดและเต็มกล่อง (`min_fill` = 1 − t(w+h)/(wh)) · `stroke_thickness` วัด t จาก distance transform · เกณฑ์ทั้งหมดคิดเป็นเท่าของ t: `EDGE_TOL`=2, `SIZE_TOL`=1, `CELL_MIN_T`=6, `ROBUST_K`=3×1.4826 (3σ จาก MAD), `ROW_OVERLAP`=0.5 · `find_combs`: ลองหลายระดับ close (`close_ks` = 1.0, 0.5, 0.0, 2.0) และหลายวิธี (`cells` เส้นคั่นทึบ `_match_cells`, `boxes` เส้นประ `_match_boxes`/`_match_boxes_known`, `union` รวมระดับ, `template` กู้ช่องหายจากรูปแบบ `_template_combs`, และ `_fill_gaps`) ให้ผู้สมัครแข่งกันด้วย `_score` (ช่องมากสุด → เติมน้อยสุด → ความกว้างต่างน้อยสุด) ตัดกรอบที่ทับกัน แล้วเรียงบนลงล่าง · ผลต่อกรอบเลข: cells, groups, sizes, `structure` ("1-4-5-2-1" = เลขผู้เสียภาษี 13 หลัก `PATTERN`/`PATTERNS`, "equal", "unknown"), method, bbox, filled · `MIN_CELLS` = 8 (ที่มาของค่าวัดบนภาพ final 18 หน้า เขียนในคอมเมนต์ที่ตัวแปร; ส่งทับด้วย config `combs.min_cells` ได้) · ตัวช่วยอ่าน: `strip_dividers`/`cell_crops` (ลบเส้นคั่น), `digit_crops` (เก็บเฉพาะชิ้นเลข), `row_image` (ต่อทั้งกรอบเลขเป็นบรรทัดเดียว คั่น/ขอบ `ROW_MARGIN`=`ROW_GAP`=1.0 t), `cell_has_digit` (ใช้ตัดสินช่องว่าง ไม่ใช้อ่านเลข) · คอมเมนต์ที่ตัวแปรระบุว่า `ROW_MARGIN/ROW_GAP` ทดสอบกับตัวอ่าน OpenThai rec (CPU) 20 แบบแล้วอ่านได้เลข 13 หลักตรงกันทุกแบบ จึงเลือกค่ากลาง
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "กรอบเลขช่องตัวเลข (comb detector)", 2026-12-08) · OpenCV (`findContours`, `approxPolyDP`, `distanceTransform`) · MAD → σ (×1.4826) เป็นธรรมเนียมสถิติที่คอมเมนต์ในไฟล์อ้างเอง · รูปแบบ 1-4-5-2-1 = เลขประจำตัวผู้เสียภาษี 13 หลักบนแบบฟอร์มสรรพากรตามที่ไฟล์ระบุ · ส่วนที่เหลือออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ `masks.py` (`ink_mask`) · ถูกใช้โดย `extraction/comb_tax_id.py` (ซึ่ง `sections/combs.py` เรียกในขั้น ocr ของ flow หลัก), scripts/demo/comb_draw.py, ocr_demo_app.py · ทดสอบโดย tests/test_regions_comb.py · ข้อมูลเข้า = ภาพ normalize (จาก `comb_measure.normalize`) ออก = dict ของกรอบเลข/ภาพรายช่อง/ภาพบรรทัดส่งตัวอ่านเลข

<a id="part4"></a>

## ส่วนที่ 4: ขั้นสกัดฟิลด์ (src/fin_extractor/extraction/)

### ภาพรวมกลุ่ม
กลุ่มนี้คือขั้นที่ 5 ของ pipeline: รับข้อความดิบจากตัวอ่าน OCR (Markdown / ตาราง HTML) แปลงเป็นบรรทัด แล้วสกัดเป็น `InvoiceData` ด้วย rules (regex + ป้ายคำ) เป็นหลัก มี LLM เป็นทางเลือก (โหมด hybrid ให้ rules นำ LLM เติมเฉพาะช่องที่ยังไม่เสร็จและต้องผ่านด่านก่อนรับ) และมีส่วนอ่านกรอบเลข (ช่องกรอกเลขทีละหลักในภาพ) เพื่อเติมเลขภาษี/ฟิลด์รหัสของเอกสาร ผลทุกอย่างส่งต่อให้ขั้น validation/evidence/decision (ไม่อยู่ในกลุ่มนี้) รายละเอียดเชิงแนวคิดอยู่ที่ docs/05-extraction.md

```
ข้อความดิบ (markdown/HTML) --markdown_to_lines/chunk_lines--> บรรทัด + รหัส section
  --> rule_extractor.extract_fields (+ item_table, core_labels, party_blocks, profile_extractor) --> InvoiceData
  --> [ทางเลือก] llm_extractor (prompts) --> hybrid.merge_llm (ด่านตรวจ) --> InvoiceData รวม
ขั้น ocr: ภาพ final --sections/combs.py: comb_tax_id.read_page_combs (+ read_label_text)--> <ไฟล์>_p1.combs.json
ขั้น extract: load_combs --> pipeline.apply_combs (comb_field.decide_field) --> เติม tax_id / document_fields + IndependentEvidence
```

<a id="p4-56"></a>
### src/fin_extractor/extraction/__init__.py
- **หน้าที่:** re-export ฟังก์ชันสาธารณะของ rule_extractor
- **หลักการทำงาน:** `__all__ = ["extract_fields", "lines_with_chunks", "markdown_to_lines"]` ไม่มี logic
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ rule_extractor · ถูกใช้โดย pipeline.py และเทสต์หลายไฟล์ (test_amount_cells, test_core_labels, test_doctypes, test_evidence, test_extraction_validation, test_item_table, test_patterns ฯลฯ ตามกราฟ import)

<a id="p4-57"></a>
### src/fin_extractor/extraction/patterns.py
- **หน้าที่:** regex และตัว normalize กลางของข้อมูลการเงินไทย (เลขภาษี วันที่ ยอดเงิน) ที่ทุกไฟล์ในกลุ่มใช้ร่วมกัน
- **หลักการทำงาน:** `TAX_ID_RE` จับเลข 13 หลักที่อาจมีขีด/ช่องว่างคั่น, `normalize_tax_id`/`find_tax_ids` · `AMOUNT_RE` ต้องมีทศนิยม 2 ตำแหน่งหรือ comma หลักพัน (กันจับ "7" ของ VAT 7%), `find_amounts`, `parse_amount` (ผ่าน `str` เสมอ ไม่ใช้ `Decimal(float)`), `fix_ocr_numbers` (แก้ "106,250 .00" และ "1,234:50"), `find_numbers` + `BAHT_SATANG_RE` (ตารางบาท|สตางค์) ใช้ตรวจว่าค่าปรากฏในข้อความจริง · วันที่: `DATE_PATTERNS` 4 แบบ (ymd, dmy, เดือนไทย, เดือนอังกฤษ), `_normalize_year` (ปี >= 2400 ถือเป็น พ.ศ. ลบ 543; ปี 2 หลักเลือกระหว่าง พ.ศ./ค.ศ. ที่ใกล้ปีปัจจุบัน), `parse_date`, `find_dates` · `TAX_ID_LABEL_RE` (ป้ายเลขภาษี) ใช้ร่วมกับ comb_field
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "Regex สำคัญ (patterns.py)" · เป็น regex ของโครงงานเอง ไม่ได้อ้างมาตรฐานภายนอก
- **ความสัมพันธ์:** ไม่ import โมดูลของโปรเจกต์ (มีแต่ stdlib) · ถูกใช้โดย comb_field, comb_tax_id, core_labels, item_table, llm_extractor, party_blocks, profile_extractor, rule_extractor, sections/coverage.py, validation/checks.py, validation/evidence.py, validation/script_check.py, scripts/demo/ocr_demo_app.py, scripts/demo/review.py · ทดสอบโดย tests/test_patterns.py

<a id="p4-58"></a>
### src/fin_extractor/extraction/rule_extractor.py
- **หน้าที่:** ตัวสกัดหลักแบบ rules: จากบรรทัดข้อความ (และข้อความดิบถ้ามีตาราง HTML) ได้ `InvoiceData` ทั้งชุด เร็ว อธิบายได้ แต่เปราะกับ layout แปลก
- **หลักการทำงาน:** `markdown_to_lines` (normalize ไทย, ตัด escape ของ markdown, แถวตาราง = 1 บรรทัดคั่นช่องด้วย ` | `), `chunk_lines`/`lines_with_chunks` (อ่านคอมเมนต์ `<!-- sNN kind -->` เป็นรหัส section ต่อบรรทัด, ท่อน `repeat-header` ตัดหัวตารางที่ซ้ำ, ท่อน `supplement` แยกไว้) · `extract_fields` วนทีละบรรทัด: ชนิดเอกสาร (`kind_of`), ฝั่งผู้ซื้อเริ่มเมื่อเจอ `BUYER_RE` (ตัดป้ายสำเนา `COPY_MARK_RE` ก่อน) ก่อนหน้านั้นเป็นผู้ขาย, ชื่อผู้ขาย = บรรทัดบริษัทแรก (`COMPANY_RE`), เลขภาษีรับเฉพาะที่ผ่าน checksum, สาขา (`HEAD_OFFICE_RE`, `BRANCH_NO_RE`, `ISSUING_BRANCH_RE` ที่ชนะเสมอสำหรับผู้ขาย), วันที่, ยอดเงินจาก `_line_amounts`/`_cell_label` ตามลำดับ `AMOUNT_FIELDS` (เจาะจงก่อน; "Total"/"รวม" เปล่า ๆ เป็นยอดย่อยถ้ามาก่อน VAT/ยอดย่อย เป็นยอดรวมถ้ามาหลัง; ป้ายยาวเกิน `MAX_SUBTOTAL_LABEL`=30 ไม่รับเป็นยอดย่อย; ป้ายเดียวตามด้วยหลายค่าที่จับคู่ไม่ได้ = ไม่เดา) · ตามด้วย `_find_invoice_no` (เลือกป้ายเจาะจงสุด), `_find_book_no`, `derive_total`, ที่อยู่ (`assign_addresses`, `fill_vendor_address`, `strip_contact`), `unmix_parties`; รายการสินค้าใช้ `table_items` ถ้ามีตาราง HTML ไม่งั้น `_extract_items` ทีละบรรทัด · regex ส่วนใหญ่ตั้งจากตัวอย่างบนสแกนทดสอบตามคอมเมนต์ในไฟล์; ชนิดเอกสารอ่านจาก `document_kinds` ใน configs/default.yaml ผ่าน `default_kinds()` (lru_cache)
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5A (ลำดับการจำแนกบรรทัดยอดเงิน, หยิบค่าให้ป้าย, Items, เลขที่เอกสาร) · คอมเมนต์ในไฟล์อ้างประกาศอธิบดีกรมสรรพากร ฉ.39 ข้อ 8 เรื่องคำย่อ/รูปแบบสาขา ("สนญ" "HO" "HQ", "สาขาที่ ..", "Branch No. ..") ซึ่งยังไม่ได้ตรวจต้นฉบับประกาศ
- **ความสัมพันธ์:** เรียกใช้ config, doctypes, readers/lines, schema, validation/tax_id, item_table, patterns · ถูกใช้โดย `__init__`, item_table (lazy import `_cell_label` ในฟังก์ชัน `_is_summary` กันวน), llm_extractor, party_blocks, profile_extractor, pipeline.py, sections/read.py, scripts/demo/ocr_demo_app.py และเทสต์จำนวนมาก (test_amount_cells, test_branch_forms, test_coverage, test_hybrid ฯลฯ) · เข้า: ข้อความดิบ/บรรทัด · ออก: `InvoiceData`

<a id="p4-59"></a>
### src/fin_extractor/extraction/item_table.py
- **หน้าที่:** อ่านรายการสินค้าจากตาราง HTML ในข้อความดิบตามหัวคอลัมน์ แทนการเดาทีละบรรทัด (ตัวแบบบรรทัดไม่รู้ว่าเลขไหนอยู่คอลัมน์ไหน)
- **หลักการทำงาน:** `parse_tables` (แยก table/tr/td-th, ขยาย colspan เป็นหลายช่อง) → `_header_roles` ถือเป็นแถวหัวเมื่อไม่มียอดเงินและมีทั้งบทบาท description และ amount; บทบาทจาก `COLUMN_ROLES` (ตัวแรกที่ตรงชนะ: amount, unit_price, uom, qty, discount, code, no, description; ช่องต่อของหัว colspan ที่เป็นยอดเงิน = `satang`) → แถวหลังหัวคือรายการจนเจอแถวสรุป (`_is_summary`: ป้ายยอดเงินสั้น หรือจำนวนเงินตัวอักษร `_WORDS_AMOUNT_RE`) ซึ่งปิดตาราง → `_items_of_row` (ต่อสตางค์ด้านล่างเข้าบาท, ช่องเดียวหลายค่าแยกเป็นหลายรายการเมื่อทุกคอลัมน์ตัวเลขนับเท่ากัน) · `table_items` คืน `None` = ไม่มีตาราง HTML (ใช้ตัวแบบบรรทัด), `[]` = มีตารางแต่ไม่มีตารางรายการ (ไม่เดาจากบรรทัด)
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "Items" · ออกแบบเองของโครงงาน คำในหัวตารางมาจากเอกสารจริงตามคอมเมนต์ในไฟล์
- **ความสัมพันธ์:** เรียกใช้ patterns, readers/lines, schema, rule_extractor (lazy) · ถูกใช้โดย rule_extractor · ทดสอบโดย tests/test_item_table.py

<a id="p4-60"></a>
### src/fin_extractor/extraction/core_labels.py
- **หน้าที่:** อ่านชื่อผู้ซื้อ/ผู้ขาย (`buyer.name`, `vendor.name`) จากคู่ป้าย→ค่าที่พิมพ์บนเอกสาร (เช่น ใบสำคัญรับเงิน, 50 ทวิ) และแยก "(สำนักงานใหญ่)" ไปช่องสาขา
- **หลักการทำงาน:** ป้ายมาจาก config (`core_labels`, ทับต่อชนิดได้) ไม่ฝังในโค้ด; `_read` หาป้าย (`alias_regex`) ในแต่ละบรรทัด → `_clean` (ข้ามเซลล์ว่าง/เซลล์ป้ายล้วน, ตัดคำนำหน้าที่ OCR ต่อติด `_PREFIX`, ตัดที่คำหยุดแรก `_STOP`/เลขที่บ้าน/วงเล็บคำกำกับ/เลขภาษี) → `_valid` (ไม่ว่าง ต้องมีตัวอักษร ไม่ใช่รหัส ไม่ขึ้นต้นด้วยป้ายอื่น) ไม่ผ่านลองบรรทัดถัดไปตาม `next_line`/`next_line_caption` ของ `FieldSpec` · ไม่เจอหรือไม่ผ่าน = ไม่มีค่า · `split_branch`, `extract_party_name`
- **อ้างอิง:** docs/05-extraction.md · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, patterns · ถูกใช้โดย llm_extractor (`split_branch`), party_blocks (`_read`, `split_branch`), pipeline.py, validation/evidence.py · ทดสอบโดย tests/test_core_labels.py, tests/test_summary_amounts_and_vendor_block.py

<a id="p4-61"></a>
### src/fin_extractor/extraction/party_blocks.py
- **หน้าที่:** อ่านผู้ขาย/ผู้ซื้อจากบล็อกที่ฟอร์มพิมพ์ป้ายแยกฝ่ายไว้ (ตอนนี้ 50 ทวิ) ซึ่งฝ่ายถูกกำหนดด้วยป้ายบล็อก ไม่ใช่ตำแหน่ง
- **หลักการทำงาน:** `split_blocks` (บล็อกเริ่มที่บรรทัดที่ขึ้นต้นด้วยป้ายฝ่าย ใช้อันแรก; จบที่บล็อกอีกฝ่ายหรือคำสิ้นสุด `blocks.end`) → `_read_party`: เลขภาษี = เลข 13 หลักแรกในบล็อกที่ผ่าน checksum, ชื่อ = ใช้ `core_labels._read` กับป้าย "ชื่อ" (ข้ามบรรทัดขึ้นต้น "(" ซึ่งเป็นคำแนะนำฟอร์ม, ตัดจุดไข่ปลา) แล้ว `split_branch` · `fill_party_blocks` ตั้ง vendor/buyer ใหม่ทั้งก้อน ไม่คงค่าตามตำแหน่ง; ถ้าบล็อกแรกได้เลขไม่ครบ ลองบรรทัดป้ายที่ซ้ำภายหลัง · `tax_id_hints`: ฝ่ายที่ไม่มีเลขผ่าน checksum แต่บล็อกมีเลข 11-13 หลัก ให้คำใบ้ (กรณี 12 หลักและเป็นนิติบุคคล เสนอเติม 0 นำหน้าเมื่อผ่าน checksum) แต่ไม่เติมค่าให้เอง
- **อ้างอิง:** docs/05-extraction.md · ออกแบบเองของโครงงาน (ที่มาของรูปแบบเลขนิติบุคคลขึ้นต้น 0 ที่คอมเมนต์อ้างถึง ยังไม่ได้ตรวจแหล่งต้นฉบับ)
- **ความสัมพันธ์:** เรียกใช้ doctypes, core_labels, patterns, rule_extractor (`COMPANY_RE`), schema, validation/tax_id · ถูกใช้โดย pipeline.py · ทดสอบโดย tests/test_party_blocks.py, tests/test_tax_id_hints.py

<a id="p4-62"></a>
### src/fin_extractor/extraction/profile_extractor.py
- **หน้าที่:** สกัดฟิลด์เฉพาะชนิดเอกสาร (`document_fields`) และหมายเหตุ (`remark`) ตามโปรไฟล์ใน doctypes.py
- **หลักการทำงาน:** `normalize_value` ตามชนิดฟิลด์ (money, date, tax_id, percent เช่น 7% → 0.07, code ต้องมีตัวเลข, text) · `extract_document_fields`: ต่อ alias ตามลำดับความสำคัญ ป้ายแรกที่อ่านค่าได้ชนะ (`_read_value`: money รองรับ `nth`/`of` ถ้าจำนวนยอดในบรรทัดไม่ครบตาม `of` = ไม่ให้ค่า, text ตัดที่ป้ายของฟิลด์อื่น) · `extract_remark`: บรรทัดรูป "ป้าย: ค่า" (`_KV` ป้ายไม่เกิน 40 ตัวอักษร ค่านี้วัดจากชุดสแกนทดสอบตามคอมเมนต์ในไฟล์ และผูกกับชุดข้อมูลนั้น) ที่ไม่ใช่ป้ายของช่องใด และไม่ซ้ำค่าที่สกัดไว้ (`dedupe_remark`) · `extract_unmapped`: บรรทัดที่มียอดเงิน/วันที่/เลขภาษีผ่าน checksum ที่ไม่ตรงค่าใดที่สกัดไว้ เก็บเป็น remark ชนิด `unmapped` ป้าย `UNMAPPED_LABEL` แทนการทิ้ง
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "remark: ข้อมูลสำคัญที่ไม่มีช่อง ไม่ถูกทิ้ง" · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, patterns, rule_extractor (regex ป้ายต่าง ๆ), schema, validation/tax_id · ถูกใช้โดย llm_extractor (`normalize_value`), pipeline.py · ทดสอบโดย tests/test_doctypes.py, tests/test_unmapped_remark.py

<a id="p4-63"></a>
### src/fin_extractor/extraction/prompts.py
- **หน้าที่:** เก็บ prompt ของ LLM ตัวสกัดไว้ที่เดียวเพื่อปรับจูนง่าย
- **หลักการทำงาน:** `EXTRACTION_SYSTEM_PROMPT` (ตอบเป็น JSON เท่านั้น ห้ามเดา/คำนวณ ใส่ null ถ้าไม่พบ, นิยาม vendor/buyer, tax_id 13 หลักติดกัน, วันที่ ค.ศ. YYYY-MM-DD ลบ 543 ถ้า พ.ศ., นิยามยอดเงินแต่ละช่อง, remark เป็น label/value) และ `extraction_user_prompt(document_text, json_schema, document_kind, known, focus)` ประกอบ schema + บริบทค่าที่รู้แล้ว + ช่องที่ต้องหาเป็นพิเศษ + เนื้อหาใน `<document>`
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5B · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** ไม่ import โมดูลของโปรเจกต์ · ถูกใช้โดย llm_extractor และ tests/test_tax_id_hints.py

<a id="p4-64"></a>
### src/fin_extractor/extraction/llm_extractor.py
- **หน้าที่:** ให้ LLM แปลงข้อความ OCR เป็น JSON ตาม schema แล้ว normalize ให้เป็น `InvoiceData` (ผลยังต้องผ่าน validation เสมอ เพราะ LLM อาจแต่งตัวเลข)
- **หลักการทำงาน:** `profile_schema(profile, only)` สร้าง JSON schema ที่เล็กลงตามโปรไฟล์ (ตัดช่อง not_applicable, ใส่คำอธิบายบทบาท party_blocks, เพิ่ม `document_fields` ตามฟิลด์โปรไฟล์, `only` = ถามเฉพาะ property ที่ยังไม่เสร็จ) · `LLMExtractor.extract(text, profile, only, known, focus)` เรียก `ChatClient.chat(..., json_mode=True)` → `_parse_json` (ตัด code fence, fallback จับ `{...}`) → `normalize_llm_output` (tax_id 13 หลัก, ตัดเบอร์โทรจากที่อยู่, แยกสาขาจากชื่อผู้ซื้อ, parse วันที่/ยอดเงิน, vat_rate 7 → 0.07, items, remark, document_fields ผ่าน `normalize_value`; คีย์ที่ไม่ผ่านเก็บเป็นหมายเหตุ) → `InvoiceData.model_validate` ตอบไม่ตรง schema = `ValueError` · ต้องตั้ง `llm_extractor.model` ใน config
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5B (LLM → JSON) · ใช้ pydantic (validation) และ `llm_client.ChatClient` ของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, core_labels, patterns, profile_extractor, prompts, rule_extractor (`strip_contact`), llm_client, schema · ถูกใช้โดย pipeline.py · ทดสอบโดย tests/test_core_labels.py, test_doctypes.py, test_evidence.py, test_field_registry.py, test_party_blocks.py, test_summary_amounts_and_vendor_block.py

<a id="p4-65"></a>
### src/fin_extractor/extraction/hybrid.py
- **หน้าที่:** รวมผล rules กับ LLM แบบ rules นำ: LLM ถูกถามเฉพาะช่องที่ยังไม่เสร็จ และค่าที่ได้ต้องผ่านด่านก่อนรับ
- **หลักการทำงาน:** `unresolved_keys` = ช่องที่ชนิดเอกสารต้องมีแต่ว่าง + ช่องที่อยู่ใน check ที่ไม่ผ่าน (ไม่มีเกณฑ์ตัวเลขตั้งเอง) · `known_context` ส่งค่าที่ rules ได้และไม่ติดใจให้ LLM เป็นบริบท · `merge_llm` รับค่าจาก LLM เฉพาะช่องที่ยังไม่เสร็จ/ว่าง และปัดเมื่อ: ไม่ปรากฏในข้อความ (`field_grounding`), รูปสาขาไม่ถูก, เลขภาษีไม่ผ่าน checksum, ชื่อ/เลขภาษี/ที่อยู่ซ้ำกับอีกฝ่าย (`_other_party_has`); รายการสินค้ารับทั้งชุดหรือไม่รับเลย; ยอดเงิน/รายการที่ทำให้คะแนน check รวม (`score`) แย่ลงกว่า rules ล้วนถูกทิ้ง · คืน (ผลรวม, คีย์ที่รับ, [(คีย์, เหตุผลที่ปัด)], ผลเทียบสองแหล่ง `agree`) · remark ใช้ของ rules เท่านั้น
- **อ้างอิง:** docs/05-extraction.md หัวข้อ 5D (แบบ hybrid ทดลอง, `--llm hybrid`) พร้อมผลวัดบนสแกนจริง
- **ความสัมพันธ์:** เรียกใช้ doctypes, schema, validation/evidence, validation/scoring, validation/tax_id · ถูกใช้โดย pipeline.py · ทดสอบโดย tests/test_hybrid.py, tests/test_field_registry.py

<a id="p4-66"></a>
### src/fin_extractor/extraction/comb_field.py
- **หน้าที่:** ตัดสินว่ากรอบเลขแต่ละกรอบในภาพเป็นฟิลด์ไหน จากป้ายข้างกรอบเลขและรูปของเลขที่อ่านได้ (`combs.mode = auto`) ไม่ผูกแบบฟอร์ม
- **หลักการทำงาน:** `decide_field` ลำดับตัดสิน (ตัวแรกที่ตรงชนะ): (1) mode ระบุฟิลด์เอง → ฟิลด์นั้น (`mode`) (2) ป้ายตรงป้ายที่ระบบรู้ (`TAX_ID_LABEL_RE` และ alias ของฟิลด์โปรไฟล์ชนิด `FILLABLE_TYPES` = code, tax_id) → `label matched`; ป้ายตรงหลายอัน = อันที่จบใกล้กรอบเลขที่สุด เสมอกัน = เลขภาษี (3) ไม่มีป้ายแต่ได้เลขผ่าน checksum เลขภาษี → `tax_id` (`checksum shape`) (4) นอกนั้น `unknown` ไม่เติม ให้คำใบ้ · `label_boxes` สร้างแถบป้าย 2 แถบสูงเท่ากรอบเลข (ซ้ายก่อน แล้วเหนือกรอบเลข) และ `read_label_text` อ่านแถบซ้ายก่อน หยุดเมื่อพบป้ายเลขภาษี · ผลเป็น `CombDecision(field, reason, label, detail)` · ความสูงแถบเลือกเพราะบรรทัดข้อความหนึ่งบรรทัดสูงใกล้เคียงช่อง (เหตุผลเชิงโครงสร้าง ยังไม่ได้วัด ตามคอมเมนต์ในไฟล์) · ไม่มีเกณฑ์ตัวเลขอื่น
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "เลขภาษีจากกรอบเลขช่องตัวเลข: เติมฟิลด์จริง" · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ doctypes, patterns, validation/tax_id · ถูกใช้โดย comb_tax_id (lazy import `read_label_text` ใน `read_page_combs`), pipeline.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_comb_field.py · เข้า: ภาพ + `CombRead` + โปรไฟล์ · ออก: `CombDecision`

<a id="p4-67"></a>
### src/fin_extractor/extraction/comb_tax_id.py
- **หน้าที่:** อ่านค่าจากกรอบเลข (กี่ช่องก็ได้) แล้วกระทบยอดกับเลขภาษีที่สกัดจากข้อความ: เติมเมื่อค่าเดิมว่าง/ผิด checksum และสร้างคำใบ้/สัญญาณหลักฐานอิสระ
- **หลักการทำงาน:** `CombRead` (digits, bad_cells, empty, text, label_text, n_cells, decision) · `read_comb_row` อ่านทั้งแถวเป็นภาพบรรทัดเดียวด้วย reader ที่ส่งเข้ามา (CPU ไม่แตะ GPU) ตัดทุกอย่างที่ไม่ใช่เลข แปลงเลขไทย ได้ครบจำนวนช่อง (`cell_has_digit`) จึงนับเป็นค่า ไม่ครบ = ไม่มีค่าและชี้ช่องว่างใน `bad_cells` ไม่มีช่องที่มีเลขเลย = กรอบเลขว่าง (ไม่เรียก reader) · `read_comb` (อ่านทีละช่อง) ยังมีอยู่ ตามคอมเมนต์ในไฟล์ทีละช่องอ่านได้ราว 9/13 ส่วนทั้งแถว 13/13 บนตัวอย่าง 001307 · `read_page_combs` ใช้ `comb_contour.find_combs` (import ในฟังก์ชัน) · `reconcile_tax_id`: เติมเมื่อค่าเดิมว่าง/ไม่ผ่าน checksum และเลขจากกรอบเลขผ่าน checksum; ค่าเดิมที่ผ่าน checksum ไม่ถูกแทนที่ (ต่างกัน = คำใบ้ระบุช่องที่ต่าง) · `comb_hint` โหมดคำใบ้อย่างเดียวไม่เปลี่ยนค่า · `comb_signal` คืน `IndependentEvidence` สถานะ `one_sided` / `agree` (ไม่ได้แปลว่าถูก) / `disagree`
- **อ้างอิง:** docs/05-extraction.md หัวข้อ "เลขภาษีจากกรอบเลขช่องตัวเลข: เติมฟิลด์จริง" · checksum ใช้ `validation/tax_id.py` ของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ comb_field, patterns, schema, sections/regions (`comb_contour`, lazy ใน `read_page_combs`), validation/tax_id · ถูกใช้โดย sections/combs.py (`CombRead`, `read_page_combs` ในขั้น ocr ของ flow หลัก), pipeline.py (apply_combs), scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_comb_extraction.py, test_comb_field.py, test_evidence_signals.py, test_sections_combs.py · เข้า: ภาพหน้า + ฟังก์ชัน reader · ออก: `CombRead`, ค่าเลข/คำใบ้/`IndependentEvidence`

<a id="part5"></a>

## ส่วนที่ 5: Validation และ Evaluation

### ภาพรวมกลุ่ม

กลุ่มนี้มีสองส่วน ส่วน `validation/` ทำงานหลังขั้นสกัด: ตรวจว่าตัวเลขที่สกัดได้สอดคล้องกันเอง (check), ให้ระดับหลักฐานรายฟิลด์ (`review`), ตัดสินสถานะเอกสาร (`ready` / `check` / `incomplete`) และมีเครื่องมือสถิติ/รายงานสำหรับหน้าเดโมโดยไม่ต้องมีเฉลย ส่วน `evaluation/` เป็นเครื่องมือวัดผลแบบออฟไลน์ (CER, latency, รายงาน Markdown) ที่ต้องมีเฉลยที่คนกรอก ไม่อยู่ในเส้นทางประมวลผลเอกสาร รายละเอียดของ check และสถานะอยู่ที่ [docs/05-validation-output.md](../05-validation-output.md)

```
InvoiceData (จากขั้นสกัด)
  -> checks.run_checks ---------> ValidationCheck[]  (passed = true/false/null + fields)
  -> evidence.build_field_evidence + review_from_evidence -> FieldEvidence / review (ระดับ + เหตุผล)
  -> scoring.decide_status -----> (ฟิลด์ที่ขาด, status)
  data/05_extract/**/*.json -> evidence_report -> stats (Wilson, Rogan-Gladen) -> field_explain -> หน้าเดโม
  เฉลย (groundtruth) + ผลอ่าน + เวลา -> evaluation.report -> Markdown (field accuracy, CER, latency)
```

<a id="p5-68"></a>
### src/fin_extractor/validation/__init__.py
- **หน้าที่:** ส่งออก API ของแพ็กเกจ: `run_checks`, `decide_status`, `is_valid_thai_tax_id`
- **หลักการทำงาน:** re-export อย่างเดียว ไม่มีตรรกะ (`__all__` สามชื่อ) โมดูลอื่นเช่น `evidence`, `stats` ต้อง import จากโมดูลตรง
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ `checks.py`, `scoring.py`, `tax_id.py` · ถูกใช้โดย `pipeline.py` · ทดสอบโดย tests/test_doctypes.py, test_evidence.py, test_extraction_validation.py, test_field_registry.py, test_hybrid.py, test_patterns.py, test_summary_amounts_and_vendor_block.py

<a id="p5-69"></a>
### src/fin_extractor/validation/tax_id.py
- **หน้าที่:** ตรวจ checksum เลขประจำตัวผู้เสียภาษี/บัตรประชาชนไทย 13 หลัก (`is_valid_thai_tax_id`)
- **หลักการทำงาน:** หลักที่ 13 = (11 - (Σ d[i] x (13 - i), i = 0..11) mod 11) mod 10 ; ต้องเป็นสตริงตัวเลข 13 ตัวพอดี docstring บันทึกผลที่วัดด้วยการนับ (`stats.checksum_false_pass`): จับการแทนผิดหลักเดียวได้ราว 90.8% (ผ่านโดยไม่ถูกจับ 9.23%), หลักที่ 3 (น้ำหนัก 11) ตรวจไม่เจอเลย, สายเลขสุ่มผ่านราว 10% จึงผ่าน checksum ไม่ได้แปลว่าอ่านถูก
- **อ้างอิง:** docs/05-validation-output.md (5E) ; สูตรเป็นอัลกอริทึม checksum ของเลข 13 หลักที่ไฟล์ระบุเอง ไม่มีแหล่งภายนอกอ้างไว้ในไฟล์
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `validation/checks.py`, `evidence.py`, `stats.py`, `pipeline.py`, `extraction/` (comb_field, comb_tax_id, hybrid, party_blocks, profile_extractor, rule_extractor), `sections/coverage.py`, `decision/rules/field.py`, `scripts/demo/ocr_demo_app.py` · ทดสอบโดย tests/test_comb_extraction.py, test_supplement_tax_id.py, test_tax_id_hints.py, tests/decision/test_decision_merge.py

<a id="p5-70"></a>
### src/fin_extractor/validation/thai_amount.py
- **หน้าที่:** แปลงจำนวนเงินตัวอักษรไทย (เช่น "...บาทถ้วน") เป็น `Decimal` เพื่อเทียบกับช่องตัวเลข
- **หลักการทำงาน:** `words_to_amount` ลบวงเล็บ/ช่องว่าง/คำ "ถ้วน ตรง จำนวนเงิน ตัวอักษร รวม" แล้วแยกที่ "บาท" ส่วนบาทและสตางค์ (รับ "สดางค์" ที่ OCR อ่านเพี้ยน) ใช้ `_integer` (แยกที่ "ล้าน" คูณซ้อนได้) และ `_below_million` (token ด้วย regex จากตาราง `DIGITS`/`UNITS`: เอ็ด = 1, ยี่ = 2, "สิบ" เปล่า = 10) สตางค์ต้อง < 100 พบคำที่ไม่รู้จักหรือตัวเลขติดกันสองตัว = `None` ไม่เดา (check จึงเป็น "ตรวจไม่ได้" ไม่ใช่ "ไม่ผ่าน")
- **อ้างอิง:** หลักการอ่านตัวเลขไทยตามที่ docstring ระบุ ไม่มีแหล่งภายนอกเจาะจง ; docs/05-validation-output.md (check `amount_in_words`)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `validation/checks.py` · ทดสอบโดย tests/test_amount_words.py, tests/test_summary_amounts_and_vendor_block.py

<a id="p5-71"></a>
### src/fin_extractor/validation/checks.py
- **หน้าที่:** cross-check ตัวเลขที่สกัดได้ (ไม่ต้องมีเฉลย) คืนรายการ `ValidationCheck`
- **หลักการทำงาน:** `run_checks(d, tol, default_vat_rate, applicable, words)` รวมผลของ `_run_all_checks` กับ `amount_in_words`; แต่ละ check มี `passed` เป็น true/false/null และ `fields` (ช่องที่ใช้คำนวณ) ข้อที่ `applicable` ไม่รวมจะถูกแทนด้วย `passed=None` และ detail "ไม่ใช้กับเอกสารชนิดนี้" ชุด check: `vendor_tax_id_checksum`, `buyer_tax_id_checksum`, `items_sum`, `discount`, `before_vat_plus_vat`, `vat_rate`, `date_range`, `amount_in_words` ส่วน `income_rows_sum` (ฟังก์ชันแยก ต้องใช้บรรทัดข้อความ จึงถูกเรียกจาก `pipeline.assess`) ค่าคลาดเคลื่อนตั้งต้น 0.02 บาท, VAT ตั้งต้น 0.07 (กำหนดผ่าน config `validation.*`) ข้อมูลไม่พอ = null ไม่นับเป็นข้อผิด
- **อ้างอิง:** docs/05-validation-output.md (5E, ตารางสูตรแต่ละ check) ; ออกแบบเองของโครงงาน ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** เรียกใช้ `extraction/patterns.py`, `schema.py`, `tax_id.py`, `thai_amount.py` · ถูกใช้โดย `pipeline.py`, `validation/evidence.py`, `validation/__init__.py` · ทดสอบโดย tests/test_amount_words.py (และผ่าน tests/test_extraction_validation.py ทาง `__init__`)

<a id="p5-72"></a>
### src/fin_extractor/validation/evidence.py
- **หน้าที่:** ให้ระดับหลักฐานรายฟิลด์ (confidence แบบไม่ใช้เฉลย ไม่มีน้ำหนัก/threshold) และแปลงเป็น `review` ที่บันทึกในผลลัพธ์
- **หลักการทำงาน:** `flatten` แตก `InvoiceData` เป็นคีย์ เช่น `vendor.tax_id`, `items[0].amount` ; `build_field_evidence` คำนวณสัญญาณจริง/เท็จ/ไม่ทราบต่อฟิลด์ (รูปแบบ, อยู่ใน check ที่ไม่ผ่าน, `grounded` = ค่าปรากฏในข้อความ OCR ตรวจด้วย `_is_grounded`/`field_grounding`, rules กับ LLM เห็นตรงกันไหม, การอ่านอิสระ `independent`) แล้วตัดระดับตามกฎลำดับ: missing/not_applicable, conflict, verified (มี check ผ่านที่ยืนยันค่าได้อย่างน้อยหนึ่งข้อ), unverified `NOT_CORROBORATING` = `date_range` และ checksum เลขภาษี ซึ่งผ่านแล้วไม่นับเป็น verified; การอ่านอิสระ agree ไม่ทำให้ verified (engine อ่านภาพเดียวกันพลาดพร้อมกันได้) disagree ทำให้เป็น conflict `review_from_evidence` ทำระดับ + เหตุผลเป็นคำพูด เรียงตาม `REVIEW_ORDER` (conflict, missing, unverified, verified, not_applicable) `needs_attention` บอกว่าฟิลด์ถูกไฮไลต์ไหม ; `model_conf` เป็น None เสมอ (ยังไม่ส่งความมั่นใจระดับคำมาถึงขั้นสกัด)
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md, docs/16-decision-engine.md, docs/07-handwriting-and-field-confidence.md ; ออกแบบเองของโครงงาน ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** เรียกใช้ `doctypes.py`, `extraction/core_labels.py`, `extraction/patterns.py`, `schema.py`, `checks.py`, `tax_id.py` · ถูกใช้โดย `pipeline.py`, `decision/adapter.py`, `decision/engine.py`, `extraction/hybrid.py`, `validation/scoring.py` (lazy import ใน `decide_status`), `evidence_report.py`, `field_explain.py`, `scripts/demo/ocr_demo_app.py`, `scripts/demo/review.py`, `scripts/eval/edit_rates.py` · ทดสอบโดย tests/test_evidence.py, test_evidence_signals.py, test_doctypes.py, test_field_registry.py, test_tax_id_hints.py

<a id="p5-73"></a>
### src/fin_extractor/validation/scoring.py
- **หน้าที่:** ตัดสินสถานะเอกสารด้วยกฎ (ไม่รวมเป็นคะแนนถ่วงน้ำหนัก)
- **หลักการทำงาน:** `decide_status` คืน (ฟิลด์ที่ขาด, สถานะ) : `incomplete` เมื่อไม่มียอดหลัก (`primary_amount` ค่าตั้งต้น `total_amount`); `check` เมื่อฟิลด์ลายมือไม่มี check ยืนยัน (`uncorroborated`, ตาราง `CORROBORATING_CHECKS`) ; `ready` เมื่อไม่มีฟิลด์ขาด ไม่มี check ที่ไม่ผ่าน และมี check ที่ passed โดยไม่อยู่ใน `NOT_CORROBORATING` อย่างน้อยหนึ่งข้อ ; นอกนั้น `check` `missing_fields` ใช้ `required` ของโปรไฟล์ชนิดเอกสาร (ค่าตั้งต้น `KEY_FIELDS`) สถานะคือลำดับความเร่งในการตรวจ ไม่มีสถานะที่ข้ามการตรวจ และ `decide_status` ยังไม่ใช้สัญญาณ `grounded` ตามที่ docs ระบุ
- **อ้างอิง:** docs/05-validation-output.md (5F)
- **ความสัมพันธ์:** เรียกใช้ `doctypes.py`, `schema.py`, `evidence.py` (import ตอนเรียก) · ถูกใช้โดย `extraction/hybrid.py`, `validation/__init__.py` (pipeline ใช้ผ่าน `__init__`) · ทดสอบโดย tests/test_evidence.py

<a id="p5-74"></a>
### src/fin_extractor/validation/evidence_report.py
- **หน้าที่:** สรุปหลักฐานรายฟิลด์จากไฟล์ผลสกัดที่บันทึกไว้ (อ่าน JSON อย่างเดียว ไม่รัน OCR/LLM) เป็นตารางนับและ Markdown
- **หลักการทำงาน:** `load_pages` อ่าน `data/05_extract/.../*_p1.json`, `page_rows` ทำแถวต่อฟิลด์ (ระดับ, check ที่เกี่ยวข้องตาม `CHECK_KIND`, ผ่าน/ไม่ผ่าน/ไม่มี check, สถานะการอ่านอิสระจาก `review[key].independent` ไฟล์ก่อน schema 4.1 เดาได้แค่ disagree/one_sided), `summarize` นับด้วย Counter ต่อ (ชนิดเอกสาร, ฟิลด์) โดยใช้ `generic_key` รวมคีย์ทั่วไป, `render_markdown` เรียงตารางและส่วนสถิติ (import `stats` ตอนเรียกเพื่อเลี่ยง circular import) เป็นการนับล้วน ไม่ใช่อัตราความแม่นยำ
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md (ขั้น 2)
- **ความสัมพันธ์:** เรียกใช้ `schema.py`, `evidence.py`, `stats.py` (lazy) · ถูกใช้โดย `field_explain.py`, `stats.py` (`generic_key`), `scripts/eval/field_evidence_report.py` · ทดสอบโดย tests/test_evidence_report.py, tests/test_evidence_signals.py · ข้อมูลเข้า: โฟลเดอร์ผลสกัด JSON, ออก: Markdown/JSON รายงาน

<a id="p5-75"></a>
### src/fin_extractor/validation/stats.py
- **หน้าที่:** สถิติรายฟิลด์แบบฟังก์ชันล้วน (ไม่ใช้ scipy) ที่ใส่ช่วงความเชื่อมั่นให้ทุกตัวเลขเพราะ n เล็ก
- **หลักการทำงาน:**
  - `wilson(k, n, z=1.96)`: ช่วง Wilson 95% ของสัดส่วน p = k/n คือ ศูนย์กลาง = (p + z^2/2n) / (1 + z^2/n), ครึ่งช่วง = z sqrt(p(1-p)/n + z^2/4n^2) / (1 + z^2/n) ตัดเข้า [0,1]; n = 0 คืน None
  - `checksum_false_pass`: วัด f = P(ผ่าน checksum | อ่านผิด) ด้วยการนับ สุ่มเลขที่ถูกต้อง (seed คงที่, ค่าตั้งต้น 3000 เลข) แทนทีละหลักด้วยทุกตัวเลขอื่น ได้ `by_position`, `single_digit`, และ `random` (สายเลข 13 หลักสุ่ม 200,000 ชุด) ไม่ได้ตั้งค่า f เอง
  - `rogan_gladen(p, f)`: a = (p - f) / (1 - f) ตัดเข้า [0,1] ; p < f หรือ f >= 1 คืน None (ประมาณไม่ได้) `_rg` ใช้แผนที่เชิงเส้นเดียวกันกับปลายช่วง Wilson ของ p ข้อสมมติ: sensitivity = 1 (อ่านถูกย่อมผ่าน checksum), แบบจำลองข้อผิดไม่ทราบจริงจึงรายงาน f สองค่า (single_digit กับ random), แต่ละใบอิสระกัน, ค่าที่ระบบเลือก/เติมโดยดู checksum ทำให้ p สูงเกินจริงได้
  - `field_stats`: ฟิลด์เลขภาษีได้ช่วง checksum + ประมาณ Rogan-Gladen ; ฟิลด์อื่นรายงานเฉพาะอัตรา check ผ่าน (method = range/consistency) กับ verified และอัตราที่ถูกนักบัญชีแก้ (`edit_counts` อ่าน `edits.json` ที่ต้องมี `review`, ข้ามฟิลด์ not_applicable) ; `NOTE_TH` คือข้อความที่มา/ข้อสมมติที่แสดงคู่ตัวเลข `fmt_prop`/`fmt_rg` จัดรูปแสดงผล
- **อ้างอิง:** ตามที่ stats.py และ docs/draft-14-field-accuracy-no-labels-plan.md อ้างไว้: Wilson, E.B. (1927) JASA 22(158):209-212 ; Brown, L.D., Cai, T.T., DasGupta, A. (2001) Interval Estimation for a Binomial Proportion, Statistical Science 16(2):101-133, doi:10.1214/ss/1009213286 (แนะนำ Wilson เมื่อ n เล็ก) ; Rogan, W.J. & Gladen, B. (1978) Estimating prevalence from the results of a screening test, Am J Epidemiol 107(1):71-76 ; z = 1.96 คือควอนไทล์ 0.975 มาตรฐาน
- **ความสัมพันธ์:** เรียกใช้ `evidence_report.py` (`generic_key`), `tax_id.py` · ถูกใช้โดย `evidence_report.py` (lazy), `field_explain.py`, `scripts/demo/ocr_demo_app.py`, `scripts/eval/edit_rates.py`, `scripts/eval/field_evidence_report.py` · ทดสอบโดย tests/test_stats.py

<a id="p5-76"></a>
### src/fin_extractor/validation/field_explain.py
- **หน้าที่:** อธิบายหลักฐานรายฟิลด์สำหรับหน้าเดโม: check ไหนใช้กับฟิลด์นี้ ผลในเอกสารนี้ และยอดนับรวมจากรายงาน
- **หลักการทำงาน:** `load_report` อ่านรายงานที่ `field_evidence_report.py` เขียนไว้ (อ่านไม่ได้ = None ไม่ทำให้ขั้นล้ม) ; `explain_fields` ต่อฟิลด์ใน `review` รวบ check ที่อ้างฟิลด์นั้นผ่าน `fields`, ระบุ `can_verify` (มี check ที่ไม่อยู่ใน `NOT_CORROBORATING` และไม่ใช่ range_only), แหล่งอ่านอิสระที่เป็นไปได้ (`COMB_FIELDS` = เลขภาษีผู้ขาย/ผู้ซื้อ), `result` (fail/pass/n/a), เหตุผล `_why` และ `stats` จาก `field_stats` ใช้ `CHECK_KIND`/`generic_key` ซ้ำ ไม่มีตรรกะซ้ำ
- **อ้างอิง:** docs/draft-14-field-accuracy-no-labels-plan.md ; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ `evidence.py`, `evidence_report.py`, `stats.py` · ถูกใช้โดย `scripts/demo/ocr_demo_app.py` · ทดสอบโดย tests/test_demo_field_evidence.py

<a id="p5-77"></a>
### src/fin_extractor/validation/script_check.py
- **หน้าที่:** ตรวจเชิงโครงสร้างว่าข้อความที่ตัวอ่านตอบ "หน้าตาเหมือนอักษรที่ถูกต้อง" ไหม และให้คำใบ้เลขที่อ่านเพี้ยน (ตัวอักษรปนเลข)
- **หลักการทำงาน:** กฎจริง/เท็จต่อโทเคน ไม่มีคะแนน: `alien` (อักษรนอกไทย/ละติน/ตัวเลข/เครื่องหมายทั่วไป), `thai_orphan` (สระ/วรรณยุกต์ไม่มีพยัญชนะนำ), `latin_in_thai`, `thai_latin_mix` (แยกชนิดไว้เพราะ legit ได้ ให้ผู้เรียกตัดสิน), `lookalike_digits` (ช่องที่ควรเป็นเลข) `scan` คืน `Anomaly` ต่อโทเคน ; `repair_digits` แปลง O o I l S Z B E เป็น 0 0 1 1 5 2 8 3 แล้วเช็กว่าอ่านเป็นตัวเลขทั้งก้อนไหม ; `lookalike_hints` ให้คำใบ้เฉพาะฟิลด์เลขที่ไม่มีค่าหรือค่าไม่ปรากฏในข้อความ ไม่เปลี่ยนระดับและไม่แก้ค่าเอง ; `script_report` สรุปสำหรับหน้าเดโม
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ตาราง lookalike เป็นกฎของไฟล์เอง)
- **ความสัมพันธ์:** เรียกใช้ `extraction/patterns.py`, `schema.py` · ถูกใช้โดย `pipeline.py`, `scripts/demo/ocr_demo_app.py`, `scripts/eval/script_check_report.py` · ทดสอบโดย tests/test_script_check.py

<a id="p5-78"></a>
### src/fin_extractor/evaluation/__init__.py
- **หน้าที่:** ส่งออก `cer`, `latency_summary`, `report` (field accuracy ใช้ของ `groundtruth.py` ไม่คำนวณซ้ำ)
- **หลักการทำงาน:** re-export อย่างเดียว
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ `cer.py`, `latency.py`, `report.py` · ถูกใช้โดย `scripts/eval/evaluate_report.py` · ทดสอบโดย tests/test_evaluation_cer.py, test_evaluation_latency.py, test_evaluation_report.py

<a id="p5-79"></a>
### src/fin_extractor/evaluation/cer.py
- **หน้าที่:** Character Error Rate ระดับตัวอักษร
- **หลักการทำงาน:** CER = ระยะแก้ไข (แทน/แทรก/ลบ ตัวละ 1, `_edit_distance` DP แบบแถวเดียว) / จำนวนตัวอักษรของเฉลย ทั้งสองข้างผ่าน `normalize_thai` (นิคหิต+า = สระอำ) และรวมช่องว่างติดกัน (`_prepare`) ก่อนนับ เพราะเป็นความต่างของการสะกด/เว้นวรรค ค่าเกิน 1 ได้ ; เฉลยว่างและผลอ่านว่าง = 0.0, เฉลยว่างแต่ผลอ่านมีตัวอักษร = `ValueError` (ไม่หารศูนย์เงียบ ๆ)
- **อ้างอิง:** ตัวชี้วัด CER มาตรฐาน (ระยะแก้ไขแบบ Levenshtein) ไฟล์ไม่อ้างแหล่งภายนอก ; docs/10-project-status-and-plan.md (สถานะการวัด CER)
- **ความสัมพันธ์:** เรียกใช้ `readers/lines.py` (`normalize_thai`) · ถูกใช้โดย `evaluation/__init__.py`, `evaluation/report.py` · ทดสอบโดย tests/test_evaluation_cer.py

<a id="p5-80"></a>
### src/fin_extractor/evaluation/latency.py
- **หน้าที่:** สรุปเวลาประมวลผลต่อเอกสาร (วินาที)
- **หลักการทำงาน:** `latency_summary` คืน n, mean, p50, p95 ; percentile แบบ nearest-rank: ค่าอันดับ ceil(p/100 x n) ของข้อมูลเรียงน้อยไปมาก (`_nearest_rank`) ไม่สอดแทรกค่า จึงเป็นค่าที่วัดได้จริง ; เวลาติดลบ = `ValueError` ; ไม่มีข้อมูล = None ทุกช่อง (ไม่ใช่ 0)
- **อ้างอิง:** ออกแบบเองของโครงงาน (วิธี nearest-rank ตามที่ docstring ระบุ ไม่มีแหล่งอ้างอิงเฉพาะ)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · ถูกใช้โดย `evaluation/__init__.py`, `evaluation/report.py` · ทดสอบโดย tests/test_evaluation_latency.py

<a id="p5-81"></a>
### src/fin_extractor/evaluation/report.py
- **หน้าที่:** สร้างรายงานผลวัดเป็น Markdown สำหรับลงเล่ม พร้อมจำนวนตัวอย่างทุกตัวเลข
- **หลักการทำงาน:** `report(outcomes, cer_pairs, seconds)` ประกอบสามหัวข้อ: field accuracy (จาก `groundtruth.summarize` นิยามเดียวกับ scripts/eval/score_groundtruth.py แสดง accuracy = ถูก / ช่องที่เอกสารมีค่า, จำนวนไฟล์, ถูก/ผิด/ไม่ได้ค่า, spurious), CER เฉลี่ยต่อเอกสาร (n), latency (mean/p50/p95 nearest-rank, n) ไม่มีข้อมูลเขียน "ไม่มีข้อมูล" ไม่ใส่ 0 หรือ nan และไม่พิมพ์ค่าฟิลด์/ข้อความของเอกสาร พิมพ์แต่จำนวนและอัตรา
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก ; docs/10-project-status-and-plan.md
- **ความสัมพันธ์:** เรียกใช้ `evaluation/cer.py`, `evaluation/latency.py`, `groundtruth.py` · ถูกใช้โดย `evaluation/__init__.py`, `scripts/eval/evaluate_report.py` · ทดสอบโดย tests/test_evaluation_report.py · ข้อมูลเข้า: outcomes (ผลเทียบเฉลย), คู่ (เฉลย, ผลอ่าน), รายการวินาที ; ออก: สตริง Markdown

<a id="part6"></a>

## ส่วนที่ 6: Decision engine (src/fin_extractor/decision/)

### ภาพรวมกลุ่ม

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

<a id="p6-82"></a>
### src/fin_extractor/decision/__init__.py
- **หน้าที่:** export `decide` และ `DecisionInput` เป็น API ของแพ็กเกจ
- **หลักการทำงาน:** docstring สรุปหลักของ engine (ไม่ OCR ใหม่, suggestion ไม่เขียนทับ, ไม่ผ่อน `review`) ไม่มีตรรกะ
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports engine.py, models.py · imported_by src/fin_extractor/pipeline.py (lazy import ใน `apply_decision`), tests/decision/conftest.py

<a id="p6-83"></a>
### src/fin_extractor/decision/models.py
- **หน้าที่:** นิยามอินพุตของ `decide` คือ dataclass `DecisionInput`
- **หลักการทำงาน:** เก็บ `profile`, `data` (InvoiceData), `checks`, `review`, `status` เดิม, `candidates` ({คีย์: {"rules": ค่า, "llm": ค่า}} ว่าง = ไม่มีสองแหล่ง), `rejected`, `today` (ส่งเข้ามาเพื่อให้ `decide` ไม่เรียกนาฬิกาเอง ทดสอบกำหนดวันได้)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports doctypes.py, schema.py · imported_by decision/__init__.py, adapter.py, engine.py

<a id="p6-84"></a>
### src/fin_extractor/decision/adapter.py
- **หน้าที่:** แปลงผลที่บันทึกไว้ (`ExtractionResult`) เป็น `DecisionInput` และหาค่า rules/LLM แยกกันจากโฟลเดอร์พี่น้อง
- **หลักการทำงาน:** `profile_of` เลือกโปรไฟล์จาก `res.data.document_profile` (ไม่พบ = `GENERIC_PROFILE`) · `from_result` ประกอบ `DecisionInput` · `sibling_path` หาส่วนพาธ `rules`/`llm`/`hybrid` แล้วสลับเป็นโฟลเดอร์ของแหล่งที่ต้องการ (ไฟล์ไม่มี = None) · `candidates_for` อ่านไฟล์พี่น้อง `SIBLINGS = ("rules","llm")` แล้ว `flatten` เป็น {คีย์: {แหล่ง: ค่า}} ผลจาก pipeline สดไม่มีไฟล์พี่น้อง จึงได้ candidates ว่างและ engine ใช้ `review[*].independent` แทน
- **อ้างอิง:** docs/16-decision-engine.md (โครงโฟลเดอร์ผลดู paths.py ตามที่ docstring ระบุ)
- **ความสัมพันธ์:** imports decision/models.py, doctypes.py, schema.py, validation/evidence.py (`flatten`) · imported_by decision/cli.py, pipeline.py (lazy), ทดสอบโดย tests/decision/test_decision_cli.py, test_decision_engine.py (และ conftest.py) · ข้อมูลเข้า: JSON ใน data/05_extract/.../{rules,llm,hybrid}/

<a id="p6-85"></a>
### src/fin_extractor/decision/cli.py
- **หน้าที่:** คำสั่ง `fin-extractor decide <ไฟล์|โฟลเดอร์ผล>` รัน decision ซ้ำบนผลที่เก็บไว้ (ไม่ OCR ไม่ใช้ GPU)
- **หลักการทำงาน:** `result_files` เก็บ `*.json` ทั้งหมด (ยกเว้น `manifest.json`) · `cmd_decide` รวม `--disable-rule` เข้า `decision.disabled_rules`, เลือก mode จาก `--mode` หรือ config (`shadow`/`enabled` ไม่งั้น `shadow`), อ่านแต่ละไฟล์เป็น `ExtractionResult`, หา candidates (ข้ามได้ด้วย `--no-candidates`), เรียก `decide`, ถ้า `enabled` ใช้ `tighten_status` กับ `status` เดิม, นับระดับรายฟิลด์/สถานะทั้งใบ/จำนวนที่สถานะต่างจากเดิม แล้วพิมพ์สรุป ถ้ามี `--out` เขียน JSON ที่แนบ `decision` แล้วลงโฟลเดอร์ปลายทาง (คงโครงพาธย่อย)
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports decision/adapter.py, decision/engine.py, schema.py · imported_by src/fin_extractor/cli.py (lazy import ภายใน `cmd_decide` ของ cli.py ที่ลงทะเบียน subcommand `decide`), ทดสอบโดย tests/decision/test_decision_cli.py · ข้อมูลเข้า/ออก: โฟลเดอร์ผล JSON → โฟลเดอร์ `--out`

<a id="p6-86"></a>
### src/fin_extractor/decision/normalize.py
- **หน้าที่:** N1 แปลงค่าเป็นรูปมาตรฐานเพื่อเทียบสองแหล่งและแสดงผล (ไม่แก้ค่าใน `data`)
- **หลักการทำงาน:** `thai_to_arabic_digits` · `normalize_date` (รับ dd/mm/yyyy หรือ yyyy-mm-dd; ปี >= `BE_MIN_YEAR`=2400 ถือเป็น พ.ศ. ลบ `BE_OFFSET`=543; วันที่ไม่มีจริง = None) · `normalize_money` (ตัด `,` `฿` ปัดเป็น Decimal 2 ตำแหน่ง) · `normalize_name` (NFC, casefold, ตัดคำนำหน้า/ต่อท้ายนิติบุคคลใน `_COMPANY_WORDS` เรียงยาวไปสั้น เหลือเฉพาะตัวอักษร/ตัวเลข) · `normalize(kind, v)` แยกตาม kind money|percent|date|tax_id|name|text (แปลงไม่ได้คืนสตริงตัดช่องว่าง ไม่เดา) · `canonical` ให้สตริงแสดงผล (date = ISO ค.ศ., money = 2 ตำแหน่ง)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ส่วนต่าง พ.ศ./ค.ศ. 543 เป็นความรู้ทั่วไป เกณฑ์ 2400 มีเหตุผลเขียนไว้ในคอมเมนต์ของไฟล์)
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · imported_by decision/engine.py, merge.py, rules/cross.py, rules/field.py · ทดสอบโดย tests/decision/test_decision_normalize.py

<a id="p6-87"></a>
### src/fin_extractor/decision/signals.py
- **หน้าที่:** อ่านสัญญาณรายฟิลด์จาก `review[*].independent` เมื่อไม่มีค่า rules/LLM แยกกัน
- **หลักการทำงาน:** `ocr_signal` ให้ agree/conflict/missing จากแหล่งอ่านอิสระที่ไม่ใช่ `EXTRACTORS={"rules","llm"}` (กรอบเลข ตัวอ่านเสริม ข้อความอีกชุด) โดย `status` agree→agree, disagree→conflict, อื่น ๆ→missing · `rule_llm_signal` ให้ agree/conflict/single เมื่อ sources มีทั้ง rules และ llm ไม่ครบ = single
- **อ้างอิง:** docs/16-decision-engine.md (เหตุผลที่ rules/LLM ตรงกันไม่นับเป็นหลักฐาน อ้าง docs/08 §5 และ validation/evidence.py ตาม docstring)
- **ความสัมพันธ์:** imports schema.py · imported_by decision/engine.py, decision/merge.py

<a id="p6-88"></a>
### src/fin_extractor/decision/merge.py
- **หน้าที่:** M1 รวมค่าจาก rules กับ LLM ของฟิลด์เดียว
- **หลักการทำงาน:** `merge_candidates(kind, cand, review, check)` คืน dataclass `Merge(rule_llm, resolved, value, reason)` · มีค่าไม่ครบสองแหล่ง → ใช้ `rule_llm_signal(review)` (ถ้า conflict แต่ไม่รู้ค่าสองฝั่ง = `resolved=False`) · normalize แล้วตรงกัน = agree · ต่างกันแต่ผ่านกฎรายฟิลด์ข้างเดียว = conflict ที่ตัดสินได้ เลือกฝั่งที่ผ่าน · ผ่านทั้งคู่หรือไม่ผ่านทั้งคู่ = conflict ที่ตัดสินไม่ได้ (`resolved=False`) ไม่เดาค่า
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports decision/normalize.py, decision/signals.py · imported_by decision/engine.py · ทดสอบโดย tests/decision/test_decision_merge.py

<a id="p6-89"></a>
### src/fin_extractor/decision/confidence.py
- **หน้าที่:** แปลงสัญญาณเป็นระดับ confidence ของฟิลด์ และหาระดับต่ำสุดของทั้งใบ
- **หลักการทำงาน:** `field_confidence` v0 ไล่เงื่อนไขบนลงล่าง ไม่มีน้ำหนัก/threshold · low ถ้า ไม่มีค่า / `ocr_agree=conflict` / กฎรายฟิลด์ fail / กฎข้ามฟิลด์ fail / มี suggestion / rules-LLM ขัดกันและเลือกไม่ได้ / `review` เดิมเป็น conflict หรือ missing (คืนเหตุผลเป็นรายการ) · high ถ้าไม่ low และมีตัวยืนยัน (`cross_rules=pass` หรือ `ocr_agree=agree`) และไม่ใช่ conflict ที่ M1 ตัดสิน และ `rule_llm != conflict` · ที่เหลือ medium · `lowest` ใช้ `ORDER` (low<medium<high) · logprob ยังไม่ใช้ (ไม่มีผลวัดตั้งเกณฑ์)
- **อ้างอิง:** docs/16-decision-engine.md (หัวข้อระดับ confidence); docs/08 §5 ตามที่ docstring อ้าง
- **ความสัมพันธ์:** imports schema.py · imported_by decision/engine.py

<a id="p6-90"></a>
### src/fin_extractor/decision/engine.py
- **หน้าที่:** `decide(inp, cfg, mode)` ผลสกัดหนึ่งหน้า → `DecisionResult` (pure function)
- **หลักการทำงาน:** mode ต้องเป็น `shadow`/`enabled` (ไม่งั้น ValueError) · สร้าง `Ctx` (today, `validation.amount_tolerance`, `validation.default_vat_rate`, kinds จากโปรไฟล์) · รวมคีย์จาก `review` + ฟิลด์ที่แบน (`flatten`) + `required` ตัดฟิลด์ not_applicable · รัน cross rules ครั้งเดียวได้ `findings` แล้วต่อฟิลด์: รัน field rules ได้ passed/failed, หา cross_failed/cross_passed (เฉพาะ `corroborates`), `merge_candidates`, จัดการ conflict (ตัดสินไม่ได้ → `value=None`; ตัดสินได้และต่างจาก `data` → เสนอเป็น `suggested_value` ไม่เขียนทับ), ประกอบ `DecisionSignals` แล้วเรียก `field_confidence`, สถานะฟิลด์ `needs_review` เมื่อ low · ทั้งใบ: ขาดฟิลด์บังคับ → `incomplete`, ระดับต่ำสุดของฟิลด์บังคับเป็น low → `check`, ไม่งั้น `ready` · `tighten_status` เลือกสถานะที่เข้มกว่า (ready<check<incomplete) · `decision.disabled_rules` ปิดกฎทีละข้อเพื่อ ablation
- **อ้างอิง:** docs/16-decision-engine.md
- **ความสัมพันธ์:** imports confidence, merge, models, normalize, rules/__init__, rules/field (`kind_of_key`), signals, doctypes.py, schema.py, validation/evidence.py · imported_by decision/__init__.py, decision/cli.py, pipeline.py (lazy ใน `apply_decision`), ทดสอบโดย tests/decision/test_decision_engine.py · ผลลัพธ์ถูกแนบที่ `ExtractionResult.decision` (mode `enabled` ปรับ `status` ให้เข้มขึ้นเท่านั้น)

<a id="p6-91"></a>
### src/fin_extractor/decision/rules/__init__.py
- **หน้าที่:** import `cross` และ `field` เพื่อให้ `@rule` ลงทะเบียนกฎทั้งหมด แล้ว export `REGISTRY, Ctx, Finding, Rule, rules_of`
- **หลักการทำงาน:** ไม่มีตรรกะ การลงทะเบียนเกิดตอน import (ผลข้างเคียงที่ตั้งใจ)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports rules/cross.py, field.py, registry.py · imported_by decision/engine.py · ทดสอบโดย tests/decision/test_decision_rules.py

<a id="p6-92"></a>
### src/fin_extractor/decision/rules/registry.py
- **หน้าที่:** ทะเบียนกฎ + ชนิดข้อมูลที่กฎใช้ร่วมกัน
- **หลักการทำงาน:** `@rule(name, kind)` ลงทะเบียนฟังก์ชัน Python ใน `REGISTRY` (kind = `field` หรือ `cross`; ชื่อซ้ำหรือ kind ผิด = ValueError; พารามิเตอร์อยู่ใน config ไม่ใช้ eval/DSL) · `Rule` (name, kind, fn) · `Ctx` (today, tol, default_vat_rate, kinds) · `Finding` (name, passed [None = ข้อมูลไม่พอ], fields, detail, suggestions, `corroborates`) · `rules_of(kind, disabled)` คืนกฎตาม kind ที่ไม่ถูกปิด และ ValueError ถ้าชื่อใน disabled ไม่รู้จัก
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ · imported_by rules/__init__.py, cross.py, field.py · ทดสอบโดย tests/decision/test_decision_rules.py

<a id="p6-93"></a>
### src/fin_extractor/decision/rules/field.py
- **หน้าที่:** กฎรายฟิลด์ V1–V3 (ตรวจค่าเดียว ไม่ดูฟิลด์อื่น) และตัวระบุชนิดค่าของคีย์
- **หลักการทำงาน:** `kind_of_key` ให้ money/date/tax_id/percent/name/text จากชื่อคีย์ (`document_fields.*` ใช้ชนิดจากโปรไฟล์ใน `ctx.kinds`) · V1 `tax_id_checksum` ใช้ `is_valid_thai_tax_id` (13 หลัก+checksum; ผ่านไม่นับเป็นตัวยืนยัน) · V2 `date_valid` วันที่มีจริงและไม่เกิน `ctx.today` (แปลง พ.ศ.) · V3 `amount_non_negative` ยอดเงินอ่านเป็นตัวเลขและ >= 0 · กฎที่ไม่เกี่ยวกับชนิดฟิลด์คืน None
- **อ้างอิง:** docs/16-decision-engine.md; checksum เลขผู้เสียภาษีมาจาก validation/tax_id.py ของโปรเจกต์ (ยังไม่ได้ตรวจแหล่งภายนอกของสูตร)
- **ความสัมพันธ์:** imports decision/normalize.py, rules/registry.py, doctypes.py, schema.py (`MONEY_KEYS`), validation/tax_id.py · imported_by decision/engine.py, rules/__init__.py · ทดสอบโดย tests/decision/test_decision_rules.py

<a id="p6-94"></a>
### src/fin_extractor/decision/rules/cross.py
- **หน้าที่:** กฎข้ามฟิลด์ X1–X3 ใช้ผล `checks` ที่ validation/ คำนวณไว้แล้ว (ไม่เขียนสูตรซ้ำ) เพิ่มเฉพาะข้อเสนอค่าและการตรวจผู้ซื้อ ≠ ผู้ขาย
- **หลักการทำงาน:** X1 `arithmetic` ห่อ checks `items_sum, discount, before_vat_plus_vat, vat_rate` เป็น `Finding` และเพิ่ม `amount_suggestion` จาก `amount_suggestions` (สูตร ยอดรวม = ก่อน VAT + VAT + ยอดไม่เสียภาษี: เติมช่องว่างเมื่ออีกสองช่องมีค่า; ครบสามช่องแต่ไม่ลงตัว ดูว่าคู่ใดสอดคล้องกับอัตรา VAT (`vat_rate` หรือ `ctx.default_vat_rate`, tolerance `ctx.tol`) เสนอเมื่อสอดคล้องคู่เดียวเท่านั้น ไม่งั้นไม่เสนอ) · X2 `written_amounts` ห่อ checks `amount_in_words, income_rows_sum` · X3 `party_distinct` ถ้าเลขภาษีหรือชื่อ (หลัง normalize) ของผู้ซื้อ/ผู้ขายซ้ำกัน = fail ระบุฟิลด์ที่ซ้ำ; ผ่านแล้ว `corroborates=False` (ไม่ยืนยันค่าของฟิลด์ใด)
- **อ้างอิง:** docs/16-decision-engine.md; docs/05-validation-output.md (ที่มาของ checks)
- **ความสัมพันธ์:** imports decision/normalize.py, rules/registry.py, schema.py · imported_by rules/__init__.py · ทดสอบโดย tests/decision/test_decision_rules.py · ข้อมูลเข้า: `inp.checks` (ผลจาก validation/checks.py ผ่าน `ExtractionResult.checks`)

### branch exp/decision-engine (ไม่อยู่ใน branch นี้)

หัวข้อนี้อธิบายโค้ด**ทดลองที่พักไว้ ยังไม่ได้ merge** อ่านด้วย `git show exp/decision-engine:<พาธ>` (ดูรายการด้วย `git diff --name-status HEAD...exp/decision-engine`) คนละสายกับ decision ข้างบน: ที่นั่นเป็น **decision model** (OpenThai-SystemOne บน CPU, config `decision.enabled`, บันทึกใน `ExtractionResult.decisions`, shadow mode ไม่แตะ `data/review/status`) ตามแผน docs/draft-11-openthai-systemone-plan.md และ docs/08 ส่วน branch นี้เป็นกฎล้วน (config `decision.mode`, ผลใน `ExtractionResult.decision`) branch นั้นมี `decision/__init__.py` ของตัวเอง (`make_decider`) ที่ชื่อชนกับ `decision/__init__.py` ของ branch นี้ หากจะรวมต้องจัดโครงใหม่

#### src/fin_extractor/decision/client.py
- **หน้าที่:** ส่งคำถามให้ decision model แล้วแปลงคำตอบเป็น `Decision` (schema.py ฝั่ง exp)
- **หลักการทำงาน:** `Backend` (Protocol: `choice`, `nouls`) · `SystemOneBackend` โหลด `openthai_systemone` แบบ lazy บนเครื่อง (ไม่ส่งข้อมูลออก) · `orders(n)` ลำดับตัวเลือก เดิม/กลับด้าน/หมุนครึ่ง (ตายตัว ตัดซ้ำ) เพราะผล spike ว่าลำดับตัวเลือกมีผลกับคำตอบ · `Decider.ask` ถามคำถาม yes/no ที่ state เดียวกันรวมเป็นการเรียกเดียว และ choice ถามทุกลำดับแล้วเฉลี่ยความน่าจะเป็น บันทึก `agreed` (ทุกลำดับเลือกเหมือนกันไหม) · backend ล้ม = คืนรายการว่าง pipeline ไม่ล้ม · คำตอบ yes/no ใช้ p >= 1-p ไม่ใช่ threshold ที่ตั้ง
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md; ไลบรารี openthai-systemone (ตามที่ไฟล์อ้าง)
- **เทียบกับ branch นี้:** ไม่มีใน branch นี้ (branch นี้ไม่โหลดโมเดลเลย)

#### src/fin_extractor/decision/questions.py
- **หน้าที่:** สร้าง state + คำถามของแต่ละงาน (ที่เดียวที่กำหนดว่าป้อนอะไรเข้าโมเดล)
- **หลักการทำงาน:** `build(data, raw_text, profiles, cfg, missing)` ป้อนท่อนแรกของหน้า (`first_chunk` = region s00) + บรรทัด OCR ที่มีค่าที่สกัดได้ ไม่ป้อนทั้งหน้า · งาน `doc_type` (choice), `profile` (choice), `name_only` (yes/no: ช่องชื่อเป็นชื่อบริษัท/บุคคลล้วนไหม), `missing_hint` (เสนอค่าของฟิลด์ที่ขาดจากรูปแบบเงิน/วันที่/เลขภาษีในบรรทัด OCR + "ไม่พบในเอกสาร" เป็นข้อเสนอให้คนดูเท่านั้น ไม่เขียนลง data) · docstring บันทึกผลทดลอง (18 เคส) ว่าคำถามกว้าง "ค่านี้ถูกไหม" ไม่ต่างจากสุ่ม จึงตัดออก ตัวเลขเหล่านั้นอ้างตามไฟล์ ยังไม่ได้ตรวจซ้ำ
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md (หัวข้อ 4 ตาม docstring)
- **เทียบกับ branch นี้:** แนวคิด `missing_hint` ใกล้เคียง `suggested_value` ของ branch นี้ แต่ที่นี่ข้อเสนอมาจากสูตรยอด (X1) ไม่ใช่โมเดล และ branch นี้ไม่มีการถามโมเดลให้ตัดสินค่าฟิลด์

#### src/fin_extractor/validation/thai_amount.py
- **หน้าที่:** แปลงจำนวนเงินตัวอักษรไทย → ตัวเลข ใช้กับ check `amount_in_words`
- **หลักการทำงาน:** `words_to_amount` ตัดช่องว่าง/วงเล็บ/คำว่า ถ้วน ตรง ฯลฯ แบ่งที่ "บาท" (ส่วนสตางค์ต้อง < 100) · `_integer` แยกที่ "ล้าน" (คูณสะสมได้) · `_below_million` อ่านด้วย token `DIGITS` (เอ็ด=1, ยี่=2) และ `UNITS` (สิบ..แสน) ถ้ามีส่วนที่อ่านไม่ได้คืน None (ไม่เดา จึงให้ check เป็น "ตรวจไม่ได้" ไม่ใช่ "ไม่ผ่าน")
- **อ้างอิง:** หลักการอ่านตัวเลขไทยตาม docstring ของไฟล์ ไม่มีแหล่งภายนอกระบุไว้
- **เทียบกับ branch นี้:** branch นี้มีไฟล์ `validation/thai_amount.py` ที่ track อยู่แล้ว (อธิบายใน 05-validation-evaluation.md; `validation/checks.py` เรียกใช้ และ cross.py X2 ห่อผล check `amount_in_words`) `git diff --stat HEAD exp/decision-engine` ของไฟล์นี้ต่างกัน 5 บรรทัด (ตรวจ 2026-12-17)

#### scripts/eval/decision_p3.py
- **หน้าที่:** P3 ของ docs/draft-11 วัด decision model เทียบกฎเดิมจากผลที่บันทึกไว้ (ไม่รันโมเดลใหม่)
- **หลักการทำงาน:** T1 จำแนกชนิดเอกสารเทียบเฉลย (data/etc/groundtruth/...) 2 ระดับ ตรงตัว และกลุ่ม (withholding/voucher/tax_invoice/other) · T2 ไม่ใช้เฉลยที่คนกรอก เทียบผลที่เติมค่าแล้วกับก่อนเติม (ช่องขาด ข้อเสนอ ข้อเสนอที่ check ยืนยัน สถานะก่อน/หลัง และยืนยันว่าค่าเดิมไม่เปลี่ยน) · ส่วนที่เหลือของสคริปต์ยังไม่ได้อ่านละเอียด
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md
- **เทียบกับ branch นี้:** ไม่มีใน branch นี้ ใช้วัดโมเดล ไม่ใช่กฎล้วน

#### scripts/eval/edit_rates.py
- **หน้าที่:** อัตราที่คนตรวจแก้ค่าแยกตามระดับหลักฐาน จาก edits.json ของหน้าตรวจ
- **หลักการทำงาน:** นับ ถูกแก้/ทั้งหมด แยกตามระดับ, ระดับ x กลุ่มฟิลด์ (`group_of`), และ check ที่ยืนยัน · ช่วงความเชื่อมั่นด้วย `wilson` (Z95 = 1.959964) · ข้อจำกัด: เป็นขอบล่างของอัตราผิด; ไม่มีการแก้เลยใน n ช่อง ขอบบน ประมาณ 3/n
- **อ้างอิง:** ที่ไฟล์อ้างไว้เอง: rule of three (Hanley & Lippman-Hand 1983, JAMA 249:1743) และช่วง Wilson (Wilson 1927, JASA 22:209) ตามข้อความใน docstring ของไฟล์ (ยังไม่ได้ตรวจแหล่งต้นฉบับ)
- **เทียบกับ branch นี้:** มีใน branch นี้ด้วย (อธิบายใน 08-scripts.md) ฉบับ exp ต่างกัน 13 บรรทัดตาม `git diff --stat HEAD exp/decision-engine` (ตรวจ 2026-12-17) เป็นเครื่องมือประเมินระดับหลักฐานเดิม (นำเข้า `NOT_CORROBORATING` จาก validation/evidence.py) เกี่ยวกับแนวคิดระดับ confidence รายฟิลด์ที่ branch นี้กำหนดเป็น high/medium/low

#### scripts/eval/systemone_spike.py
- **หน้าที่:** P0 spike รัน OpenThai-SystemOne บน CPU กับผลที่เก็บไว้ 18 ใบ (ไม่ OCR ใหม่ ไม่แตะ src/)
- **หลักการทำงาน:** วัดเวลาโหลด หน่วยความจำ (psutil) เวลาต่อคำถาม ความน่าจะเป็น abstain และการพลิกของคำตอบเมื่อสลับลำดับตัวเลือก ด้วยงาน T1 (จำแนกชนิดเอกสาร 2 ชุดตัวเลือก) และ T2 (ชื่อผู้ขายเป็นชื่อจริงไหม) state = ท่อน s00 + ชื่อผู้ขาย/ผู้ซื้อ · มีเฉลยชนิดเอกสารฝังในสคริปต์ (ตามที่ผู้ใช้ระบุ) ไม่ได้คัดลอกมาในเอกสารนี้
- **อ้างอิง:** docs/draft-11-openthai-systemone-plan.md
- **เทียบกับ branch นี้:** ไม่มีใน branch นี้ เป็นผลวัดที่ client.py ใช้อ้างเหตุผลเรื่องการสลับลำดับ

### หมายเหตุ
- ไฟล์ .py ที่ track ใน branch นี้ในกลุ่มนี้มี 13 ไฟล์ (รวม rules/ 4 ไฟล์) ไม่มีไฟล์ว่าง
- tests ของกลุ่ม: tests/decision/{conftest,test_decision_cli,test_decision_engine,test_decision_merge,test_decision_normalize,test_decision_rules}.py

<a id="part7"></a>

## ส่วนที่ 7: API และการ deploy

### ภาพรวมกลุ่ม
กลุ่มนี้คือ HTTP service (FastAPI) ที่ห่อ pipeline OCR ไว้หลังคิวงานในหน่วยความจำ: รับไฟล์ ตรวจชนิด/ขนาด/จำนวนหน้า PDF เก็บเป็นงาน แล้ว worker thread เดียวรันทีละงาน (GPU เดียว) โดยสั่ง `python -m fin_extractor sections` เป็น child process ต่อหนึ่งงาน อ่าน JSON ผลที่ child เขียนไว้ ตรวจรูปด้วย `ExtractionResult` แล้วให้ผู้เรียกถามผลตาม task_id (หรือรับ webhook) งานที่จบแล้วถูกลบเมื่อเกิน TTL ส่วน Dockerfile / docker-compose.yml / configs/docker.yaml ใช้บรรจุ service นี้พร้อม UI รีวิว (ดู docs/14-fastapi-tdd-plan.md, docs/15-system-flow.md, docs/18-roadmap-gap-plan.md)

```mermaid
flowchart LR
  C[client / ui] -->|POST /api/v1/ocr/extract หรือ /tasks| A[app.py]
  A --> S[store.py TaskStore + worker thread]
  S --> R[runner.py SubprocessRunner]
  R -->|subprocess| CLI[fin_extractor sections]
  CLI -->|data/.../task_id/*.json| R
  S -->|on_finish| W[webhook.py ส่ง + เซ็น HMAC]
  C -->|GET /tasks/id| A
```

ค่า `api.*` อยู่ใน configs/default.yaml: `timeout_s: 120`, `max_upload_mb: 10`, `max_pages: 1`, `ttl_seconds: 1800`, `webhook.allowed_hosts: []` (ปิด), `extractor: hybrid` ไฟล์ config ระบุว่าผู้ใช้เป็นผู้เลือกค่าเหล่านี้เอง

<a id="p7-95"></a>
### src/fin_extractor/api/__init__.py
- **หน้าที่:** ไฟล์ประกาศแพ็กเกจ มีเพียง docstring บรรทัดเดียว
- **หลักการทำงาน:** ไม่มีโค้ด
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import อะไร และไม่มีไฟล์ import ตรง ๆ (ตามกราฟ)

<a id="p7-96"></a>
### src/fin_extractor/api/__main__.py
- **หน้าที่:** จุดเข้า `python -m fin_extractor.api [--port N] [--config PATH]` เปิด uvicorn
- **หลักการทำงาน:** `main()` อ่าน argument เรียก `resolve_host()` แล้วรัน `uvicorn.run(partial(create_cli_app, config_path=...), factory=True, host, port)` (import uvicorn แบบ lazy ภายใน `main` เมื่อไม่ได้ฉีด `run` ปลอม) host ตั้งต้นล็อกที่ `127.0.0.1` โดยตั้งใจเพราะ service ยังไม่มี auth ตั้ง env `FIN_API_HOST` ได้ (container ใช้ `0.0.0.0`) ถ้าค่าไม่ใช่ IP ที่ถูกต้อง `resolve_host` หยุดด้วย `SystemExit` ไม่ตกไปผูกทุกอินเทอร์เฟซเงียบ ๆ พอร์ตตั้งต้น `DEFAULT_PORT = 8000`
- **อ้างอิง:** ไลบรารี uvicorn; docs/14-fastapi-tdd-plan.md, docs/18-roadmap-gap-plan.md
- **ความสัมพันธ์:** เรียกใช้ `api/app.py` (`create_cli_app`) · ทดสอบโดย tests/test_api_main.py · เป็น CMD ของ Dockerfile

<a id="p7-97"></a>
### src/fin_extractor/api/app.py
- **หน้าที่:** สร้างแอป FastAPI นิยาม endpoint ตรวจไฟล์อัปโหลด และประกอบ store/runner/webhook จาก config
- **หลักการทำงาน:**
  - endpoint: `GET /health` · `POST /api/v1/ocr/extract` · `POST /api/v1/ocr/tasks` (202 + task_id รับ `callback_url` เป็น form) · `GET /api/v1/ocr/tasks/{task_id}` (ไม่พบ = 404)
  - `_read_upload`: นามสกุลต้องอยู่ใน `SUPPORTED_EXTS` (ไม่ตรง = 422) อ่านทีละ `CHUNK_BYTES` (64 KB) เกิน `max_upload_bytes` = 413 ไฟล์ว่าง = 422 ถ้าเป็น `.pdf` และตั้ง `max_pdf_pages` จะนับหน้าด้วย `pdf_page_count_from_bytes` เปิดไม่ได้หรือเกินจำนวนหน้า = 422 (ภาพ 1 ไฟล์ = 1 หน้าเสมอ ค่าตั้งต้นของ service คือ `api.max_pages: 1`)
  - `create_app(...)` ไม่ผูกกับ CLI (เทสต์ฉีด store/runner/sender ปลอมได้) · `always_wait=True` ทำให้ `/extract` ไม่มีพารามิเตอร์ `wait` รอจนงานจบแล้วตอบ 200 + TaskStatus เสมอ (poll ทุก `WAIT_POLL_S` = 0.05 วินาที กระทบ latency เท่านั้น) ส่วน `always_wait=False` ตอบ 202 และมี `?wait=true` เป็นทางเลือก
  - `/tasks` + `callback_url`: ตรวจ allowlist ด้วย `validate_callback_url` (ผิด = 422) และต้องมี `WEBHOOK_SECRET` (ไม่มี = 422 ไม่ส่งแบบไม่เซ็น) แล้วสร้าง hook ส่งเป็น `on_finish`
  - lifespan เปิด sweeper thread เรียก `store.expire()` ทุก `sweep_interval_s` (None = ไม่มี sweeper)
  - `create_cli_app`: โหลด config, `sweep_orphan_datasets`, สร้าง `TaskStore` ด้วย `make_cli_runner` + `ttl_seconds`, `max_upload_mb*1024*1024`, `sweep_interval_s` ตั้งต้น = `ttl_seconds` (งานที่จบแล้วอยู่ได้นานสุดราว 2 เท่าของ TTL), `webhook_secret` จาก `get_secret("WEBHOOK_SECRET")`, `webhook_timeout_s = api.timeout_s`, engine ตั้งต้น `openthai` (ผู้เรียกเลือก engine ทาง HTTP ไม่ได้), `always_wait=True`
- **อ้างอิง:** FastAPI/pydantic; docs/14-fastapi-tdd-plan.md, docs/15-system-flow.md, docs/18-roadmap-gap-plan.md (tasks/webhook)
- **ความสัมพันธ์:** imports `api/models.py`, `api/runner.py`, `api/store.py`, `api/webhook.py`, `config.py`, `io/loader.py` · imported_by `api/__main__.py` · ทดสอบโดย tests/test_api.py, test_api_duration.py, test_api_integration.py, test_api_main.py, test_api_webhook.py · ข้อมูลเข้า: ไฟล์ multipart ออก: JSON ตาม `TaskStatus`

<a id="p7-98"></a>
### src/fin_extractor/api/models.py
- **หน้าที่:** โมเดล pydantic ของ response เพื่อให้ OpenAPI/Swagger แสดงโครงสร้าง
- **หลักการทำงาน:** `ExtractAccepted{task_id}` และ `TaskStatus{task_id, status (queued|running|done|failed), results: list[ExtractionResult], error, webhook, duration_s}` มี `model_serializer(mode="wrap")` ตัดคีย์ระดับบน `results/error/duration_s/webhook` ออกเมื่อเป็น None (ไม่แตะ null ภายใน results) `webhook` เป็น dict `{status: sent|failed, error?}` และไม่เปลี่ยนสถานะงาน
- **อ้างอิง:** ไลบรารี pydantic; รูปแบบ response ออกแบบเองของโครงงาน (ดู docs/14-fastapi-tdd-plan.md)
- **ความสัมพันธ์:** imports `schema.py` (`ExtractionResult`) · imported_by `api/app.py` · ไม่มีเทสต์ import ตรง (ทดสอบผ่าน tests/test_api*.py)

<a id="p7-99"></a>
### src/fin_extractor/api/runner.py
- **หน้าที่:** รันงาน OCR เป็น child process แล้วรวบรวมผล JSON พร้อมล้างไฟล์ชั่วคราว
- **หลักการทำงาน:**
  - `SubprocessRunner.__call__(input_path, engine)`: สร้าง `out/` ข้างไฟล์ `Popen(argv_factory(...))` แล้ว `communicate(timeout=timeout_s)` หมดเวลา = `_kill_tree` (psutil ฆ่าลูกหลานทั้งต้น เพราะบน Windows ฆ่าได้แค่ลูกตรง) แล้ว `RuntimeError("child timed out ...")` exit code != 0 = `RuntimeError` พร้อมท้าย stderr 300 ตัวอักษร สำเร็จ = `collect` และ `finally` เรียก `cleanup` เสมอ
  - `make_cli_runner`: `timeout_s` ตั้งต้นจาก `cfg["api"]["timeout_s"]` · คำสั่งตั้งต้น `DEFAULT_BASE_ARGV = [python, -X utf8, -m fin_extractor, sections]` (ใส่ `--config` ก่อนคำสั่งย่อย) · `extractor` จาก `api.extractor` (`rules` หรือ `hybrid` อย่างอื่น = ValueError, hybrid เพิ่ม `--llm hybrid`) · แต่ละงานเป็น dataset ของตัวเอง `01_input/<task_id>/` · `collect` อ่าน `*.json` ใต้โฟลเดอร์ final เรียงด้วย `_page_key` (`<ไฟล์>_p<หน้า>.json` เรียงตามเลขหน้าจริง p2 ก่อน p10) · `cleanup` ลบ 5 โฟลเดอร์ข้อมูลของงานนั้น
  - `sweep_orphan_datasets(cfg)`: ตอนเริ่ม service ลบโฟลเดอร์ใต้ 5 โฟลเดอร์ข้อมูลที่ชื่อตรง `[0-9a-f]{32}` เป๊ะ (ค้างจากโปรเซสที่ถูกฆ่า) อย่างอื่นไม่แตะ
- **อ้างอิง:** ไลบรารี psutil และ subprocess (stdlib); docs/15-system-flow.md, docs/14-fastapi-tdd-plan.md
- **ความสัมพันธ์:** imports `paths.py`, `sections/read.py` (`REGIONS_VARIANT`) · imported_by `api/app.py` · ทดสอบโดย tests/test_api.py, test_cli_runner.py, test_runner.py · ข้อมูลเข้า: ไฟล์อัปโหลดใน temp ออก: list ของ dict ต่อหน้า (JSON ใต้ data/) · child ทำงานต่างโปรเซสผ่าน `-m fin_extractor sections` (เข้า cli.py) ซึ่งกราฟ import ไม่เห็น

<a id="p7-100"></a>
### src/fin_extractor/api/store.py
- **หน้าที่:** ที่เก็บงานในหน่วยความจำ + worker thread เดียว (ทีละงาน เพราะ GPU เดียว) + TTL
- **หลักการทำงาน:** `TaskStore.submit` สร้าง `task_id = uuid4().hex` เขียนไฟล์ลง `<root>/<task_id>/<basename>` สถานะ `queued` แล้วใส่คิว · `_work` (daemon thread) ดึงทีละงาน: `running` -> เรียก runner -> ตรวจทุกหน้าด้วย `ExtractionResult.model_validate` -> `done` พร้อม `duration_s` (นับตั้งแต่เริ่มรัน ไม่รวมรอคิว) exception ใดก็ตาม = `failed` + `error` โดยไม่ฆ่า worker · `_notify` เรียก `on_finish` หนึ่งครั้งและบันทึก `task["webhook"]` เป็น sent/failed โดยไม่เปลี่ยนสถานะงาน · `expire()` ลบงาน done/failed ที่เกิน `ttl_seconds` พร้อมโฟลเดอร์ (ttl None = ไม่หมดอายุ) · root ไม่ระบุ = `DEFAULT_ROOT` (`<temp>/fin_extractor_api`) และล้างของค้างตอนเริ่ม (root ที่ผู้เรียกส่งมาไม่ถูกล้าง) · ไม่มี runner = ไม่เปิด worker (ไว้ให้เทสต์) · สถานะงานอยู่ในหน่วยความจำ ปิดโปรเซสแล้วหาย
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ดู docs/14-fastapi-tdd-plan.md)
- **ความสัมพันธ์:** imports `schema.py` · imported_by `api/app.py` · ทดสอบโดย tests/test_api.py, test_api_duration.py, test_api_webhook.py

<a id="p7-101"></a>
### src/fin_extractor/api/webhook.py
- **หน้าที่:** ตรวจ URL ปลายทาง เซ็นข้อความ และส่ง webhook
- **หลักการทำงาน:** `validate_callback_url`: allowlist ว่าง = ปิด · ต้องเป็น http/https มี host · ห้ามมี user/password · host (ไม่สนตัวพิมพ์) ต้องอยู่ใน `allowed_hosts` (กัน SSRF) · `sign(secret, body)` = `"sha256=" + HMAC-SHA256` ใส่ header `X-Signature` · `default_sender(timeout_s)` ใช้ `httpx.post(..., follow_redirects=False).raise_for_status()` (import httpx แบบ lazy ภายใน `send`) ต้องระบุ timeout ส่งครั้งเดียวไม่ลองซ้ำ ผู้เรียก GET ซ้ำได้เสมอ
- **อ้างอิง:** HMAC-SHA256 ผ่าน stdlib `hmac`/`hashlib`, ไลบรารี httpx; docs/18-roadmap-gap-plan.md
- **ความสัมพันธ์:** ไม่ import โมดูลของโปรเจกต์ · imported_by `api/app.py` · ทดสอบผ่าน tests/test_api_webhook.py (ใช้ตัวส่งปลอม)

<a id="p7-102"></a>
### Dockerfile
- **หน้าที่:** image ของ OCR service (ต้องรันด้วย NVIDIA runtime ถึงจะใช้ GPU)
- **หลักการทำงาน:** ฐาน `python:3.13-slim` · ลง libgl1/libglib2.0-0 สำหรับ opencv · ลง `torch==2.11.0 torchvision==0.26.0` จาก index cu128 ก่อน (กัน pip ดึง CPU build มาทับ) · คัดลอก `pyproject.toml README.md src configs assets` · ลง `paddlepaddle` รุ่น CPU (ไว้จำแนกทิศทางหน้า ไม่ชน cuDNN ของ torch) แล้ว `pip install -e ".[openthai,api,paddle]" onnxruntime pyclipper` · สร้างผู้ใช้ `app` (ไม่รันเป็น root) `data/` เขียนได้ `models/` ไม่อยู่ใน image (mount เป็น volume) · `ENV FIN_API_HOST=0.0.0.0`, `EXPOSE 8000`, `CMD python -X utf8 -m fin_extractor.api --config configs/docker.yaml` · มี .dockerignore ประกอบ (ยังไม่ได้อ่านเนื้อหา)
- **อ้างอิง:** docs/00-setup-and-usage.md (รุ่น Python/torch ที่ทดสอบ), docs/15-system-flow.md, docs/18-roadmap-gap-plan.md
- **ความสัมพันธ์:** รัน `api/__main__.py` · ใช้ configs/docker.yaml · ถูกอ้างโดย docker-compose.yml (`build: .`) · ไฟล์เองระบุว่า "ยังไม่เคย build จริง"

<a id="p7-103"></a>
### docker-compose.yml
- **หน้าที่:** ประกอบ service ทั้งชุดเป็น 2 ชุด
- **หลักการทำงาน:** ชุดที่ 1 (ไม่ต้องมี GPU): `ui` (Flask พอร์ต `127.0.0.1:5000`), `worker` (RQ), `mongo:7`, `redis:7` โดย `API_URL` ตั้งต้น `http://host.docker.internal:8000` (OCR service รันบนเครื่อง host) · ชุดที่ 2 profile `ocr` (ต้องมี NVIDIA GPU + container toolkit): `api` (build จาก Dockerfile, map `127.0.0.1:8000:8000` เพราะไม่มี auth, mount `./models` แบบอ่านอย่างเดียว + volume `api_data`, `WEBHOOK_SECRET` จาก env, healthcheck เรียก `/health`, จอง GPU 1 ตัว) และ `ollama` (ไม่จอง GPU ใช้ CPU เพื่อไม่แย่ง VRAM) ต้อง `ollama pull qwen2.5:3b` หนึ่งครั้ง
- **อ้างอิง:** docs/17-review-ui.md, docs/18-roadmap-gap-plan.md, docs/00-setup-and-usage.md
- **ความสัมพันธ์:** ใช้ Dockerfile, `./ui` (build) และ configs/docker.yaml (ผ่าน CMD ใน image)

<a id="p7-104"></a>
### configs/docker.yaml
- **หน้าที่:** override ของ default.yaml เมื่อรันใน container
- **หลักการทำงาน:** ตั้งเพียง `llm_extractor.base_url: http://ollama:11434` (ใน container `localhost` คือตัว container เอง จึงต้องชี้ไป service `ollama`) ค่าอื่นใช้ configs/default.yaml
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ส่งผ่าน `--config` จาก CMD ของ Dockerfile -> `api/__main__.py` -> `load_config`

### สิ่งที่ยังไม่ได้ตรวจ
- `docker build` / `docker compose up` จริง (Dockerfile และ compose เองระบุว่ายังไม่เคย build/up จริง)
- การส่ง webhook ผ่านเครือข่ายจริง (เทสต์ใช้ตัวส่งปลอม ส่วน `default_sender` ยังไม่ได้ทดลองกับปลายทางจริง)
- เนื้อหา .dockerignore, การรัน GPU ใน container, และผล pytest ชุด API (รอบนี้อ่านโค้ดอย่างเดียว)

<a id="part8"></a>

## ส่วนที่ 8: scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล)

### ภาพรวมกลุ่ม

โฟลเดอร์ `scripts/` ไม่ใช่ส่วนของ service OCR ที่ deploy แต่เป็นเครื่องมือเสริมสี่กลุ่ม คือ `data/` (สร้างภาพสังเคราะห์ที่รู้เฉลย), `demo/` (เว็บเดโมเดิมสำหรับดูผลทีละขั้นของ flow), `eval/` (วัดผล/รายงานจากผลสกัดที่เก็บไว้แล้ว) และ `docs/` (สร้างเอกสารรวม `docs/code/ALL.md`) ไฟล์ใน `data/` `demo/` `eval/` เรียกใช้ฟังก์ชันใน `src/fin_extractor/` ไม่เขียนตรรกะสกัดซ้ำ (ยกเว้น `summarize_extract.py` ที่อ่าน JSON ล้วน) ส่วน `docs/` ไม่ใช้ `src/` เลย และไม่มีไฟล์ใดถูก `src/` import กลับ รวม 17 ไฟล์ที่ track (นับด้วย `git ls-files scripts` 2026-12-17)
**สถานะ:** กลุ่ม `demo/` เป็นเว็บเดโมเดิมที่อยู่นอกขอบเขตของรายงาน แต่ยังเป็นโค้ดที่ track ในรีโป สคริปต์ `eval/` ส่วนใหญ่อ่านไฟล์ผลใต้ `data/` (CPU, ไม่รัน OCR/GPU)

```
data/make_synthetic ---> data/01_input/synthetic (+ truth.json)
docs/build_code_reference ---> docs/code/ALL.md (ไม่ใช้ src/)
demo/*  (เว็บ http.server, ผูก 127.0.0.1)  --+
eval/*  (CLI พิมพ์ตาราง / เขียน .md)  -------+--> เรียก pipeline + sections + validation ใน src/fin_extractor
                                               อ่าน/เขียนใต้ data/ (05_extract, etc/groundtruth, etc/demo)
```

หมายเหตุกราฟ import: กราฟอัตโนมัติรุ่นแรกระบุว่า `scripts/demo/ocr_demo_app.py` import `ui/app/review.py` แต่จากโค้ดจริงบรรทัด `import review as R` ชี้ไปที่ `scripts/demo/review.py` (ไฟล์พี่น้องใน demo ผ่าน `sys.path`) ไม่ใช่ `ui/` สองส่วนนี้ไม่ได้ใช้โค้ดร่วมกัน ความสัมพันธ์ด้านล่างตรวจซ้ำด้วยการไล่ AST ของทุกไฟล์เมื่อ 2026-12-17 (รวม lazy import และ relative import) แต่การไล่นั้นยังไม่เห็น import ผ่าน `sys.path` ระหว่างไฟล์ใน demo (`import review`, `import comb_draw`) และ subprocess จึงเขียนสองอย่างนี้จากการอ่านโค้ด

<a id="p8-105"></a>
### scripts/data/make_synthetic_samples.py
- **หน้าที่:** สร้างใบกำกับภาษีสังเคราะห์ที่รู้เฉลย 1 ใบ แล้วทำให้เสียทีละปัจจัย (มุมเอียง สีหมึก แถบหัวสี ตรายาง เอฟเฟกต์สแกน การหมุน 90/180/270) เพื่อวัด preprocessing
- **หลักการทำงาน:** `render_page` วาดหน้า A4 (1654x2339, 200 dpi) ด้วย PIL + ฟอนต์ Sarabun ในโปรเจกต์; `tax_id` สร้างเลข 13 หลักที่ checksum ถูก (ข้อมูลสมมติ); `variants` นิยามชุดตัวแปรที่เปลี่ยนจาก baseline ทีละปัจจัยและชุด combo; `skew`, `scan_effects` (numpy rng seed ตายตัว ได้ภาพเดิมทุกครั้ง), `ROT_CODES` สำหรับหมุน; `main` เขียน `*.jpg` และ `truth.json` (มุม สี ค่าเงินจริง) ไปที่ `data/01_input/synthetic`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (docstring ระบุว่าไม่แทนการทดสอบกับสแกนจริง)
- **ความสัมพันธ์:** imports `src/fin_extractor/paths.py` (`font_path`) + cv2/numpy/PIL; imported_by: ไม่มี (รันเป็นสคริปต์)

<a id="p8-106"></a>
### scripts/demo/comb_draw.py
- **หน้าที่:** ส่วนกลางสำหรับหน้าดูกรอบเลขผู้เสียภาษี: หา วาดภาพซ้อน ตัดภาพรายช่อง (CPU ไม่เรียก OCR)
- **หลักการทำงาน:** `analyse` เรียก `comb_contour.find_combs` (ไม่เจอจึงเรียก `find_cells` เพื่อแสดงสี่เหลี่ยมที่ contour เจอ) แล้วนับส่วนประกอบข้อความต่อช่องด้วย `comb_measure.count_text_components` ว่าช่องมีตัวเลขหรือไม่; `overlay` วาดกรอบสีตามกลุ่ม (ช่องมีเลข = เส้นทึบ, ว่าง = เส้นประ, ช่องที่เติมเอง = เทา) แล้วครอปรอบกรอบเลขขยาย 2 เท่า; `crop`, `png`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ตรรกะหาอยู่ใน `docs/03-regions.md` และ `comb_contour.py`)
- **ความสัมพันธ์:** imports `sections/regions/__init__.py`, `comb_contour.py`, `comb_measure.py`; imported_by `comb_view_app.py`, `ocr_demo_app.py`

<a id="p8-107"></a>
### scripts/demo/comb_view_app.py
- **หน้าที่:** เว็บเล็ก (`http.server`, ผูก 127.0.0.1 พอร์ต 8767) ให้เลือกหน้าจากภาพ final แล้วดูผลหากรอบเลขด้วย contour เป็นต้นแบบของ `comb_contour.py`
- **หลักการทำงาน:** `page` โหลดภาพ final แล้ว normalize ด้วย `comb_measure`; `analyse`/`overlay`/`crop` ห่อฟังก์ชันของ `comb_draw`; `Handler` (`BaseHTTPRequestHandler`) ตอบหน้า JSON และ PNG; ไม่มีตัวปรับ เกณฑ์คิดจากภาพเอง
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `comb_draw.py`, `config.py`, `io`, `sections/build.py`, `sections/regions/{__init__,comb_measure,run}.py`, `stages.py`; imported_by ไม่มี

<a id="p8-108"></a>
### scripts/demo/ocr_demo_app.py
- **หน้าที่:** เว็บเดโมให้อัปโหลดเอกสาร 1 ไฟล์ แล้วดูผลทุกขั้นของ flow `sections` (อินพุต, preprocess, ผังแบ่งส่วน, กรอบเลข, ภาพรายส่วน, OCR, รวมข้อความ, สกัดฟิลด์, ตรวจ, JSON) พร้อมตรวจ/แก้รายฟิลด์
- **หลักการทำงาน:** เซิร์ฟเวอร์ `ThreadingHTTPServer` + `Handler` (เส้นทาง `/api/run`, `/api/job/<id>`, `/comb`, `/use`, `/review`, `/field-evidence`, `/api/latency` ตามที่ตรวจจากโค้ดและ `ocr_demo.html`) รันได้ทีละงาน; `run_job` เรียก `stage_*` ตามลำดับ ใช้ฟังก์ชันเดียวกับ pipeline จริง (`layout_sections`, `FinanceOCRPipeline`, `find_combs`, rule extractor) ไม่เขียนตรรกะใหม่; ขั้นที่โหลดโมเดลรันใน process แยกผ่าน `run_worker` (subprocess ของ `ocr_demo_worker.py`); `stage_comb`/`read_job_combs` อ่านกรอบเลขด้วยตัวอ่านบรรทัดบน CPU แล้วป้อนเข้าขั้นสกัด; `check_coverage` ตรวจความครบของข้อความ; `compare_modes`/`use_result` เทียบ rules/hybrid/winner; `review_request` + `review_eval` บันทึกการแก้ (ผลอยู่ที่ `data/etc/demo/<งาน>/`)
- **อ้างอิง:** ออกแบบเองของโครงงาน อ้างเอกสาร `docs/05-extraction.md`, `docs/03-regions.md` เท่านั้น ไม่มีงานวิจัยภายนอก (ยังไม่ได้ไล่ตรวจทุกฟังก์ชันภายในไฟล์ ~1,045 บรรทัด)
- **ความสัมพันธ์:** imports `comb_draw.py`, `review.py` (ของ demo), `pipeline.py`, `config.py`, `doctypes.py`, `groundtruth.py`, `paths.py`, `schema.py`, `extraction/*`, `preprocessing/*`, `readers/*`, `sections/*`, `validation/*`; imported_by ไม่มี; เสิร์ฟ `ocr_demo.html` และเรียก worker ทาง subprocess (กราฟไม่เห็น)

<a id="p8-109"></a>
### scripts/demo/ocr_demo.html
- **หน้าที่:** หน้าเว็บ single-page ของเดโม (ธีมสว่าง/มืด ฟอนต์ Sarabun) แสดงความคืบหน้ารายขั้น ภาพกลางทาง ตัวเลื่อนกรอบเลข และฟอร์มตรวจ/แก้
- **หลักการทำงาน:** JavaScript ล้วนใน HTML; `fetch` ไป `/api/info`, `POST /api/run` (ส่งไฟล์ใน body + header `X-Filename`), โพล `/api/job/<id>`, `/comb/json`, `/comb/read`, `/use`, `/review`, `/review/save`, `/field-evidence`, `/api/latency`; ยกเลิกงานด้วย `/cancel`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ถูกเสิร์ฟโดย `ocr_demo_app.py`; ไม่ import ไฟล์อื่น

<a id="p8-110"></a>
### scripts/demo/ocr_demo_worker.py
- **หน้าที่:** ขั้นที่ต้องโหลดโมเดลของเดโม รันแยก process ทีละขั้น พิมพ์ความคืบหน้าเป็น JSON ทีละบรรทัดทาง stdout
- **หลักการทำงาน:** `main` แยกคำสั่งย่อย `cmd_preprocess` (รวมตรวจทิศ), `cmd_ocr` (engine openthai/typhoon/paddle), `cmd_split` (อ่านภาพครึ่งซ้าย/ขวาเพื่อตรวจความครบ); `emit` พิมพ์เหตุการณ์ แยก process เพราะตัวตรวจทิศ (Paddle) กับ OpenThai (torch) ใช้ cuDNN คนละรุ่น (docstring อ้าง `preprocessing/orient.py`) และโมเดลล้มแล้วเซิร์ฟเวอร์ไม่ล้ม
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `io`, `preprocessing`, `readers`; ถูกเรียกเป็น subprocess โดย `ocr_demo_app.py` (กราฟไม่เห็น)

<a id="p8-111"></a>
### scripts/demo/review.py
- **หน้าที่:** ขั้นตรวจ/แก้รายฟิลด์ของเดโม: เรียงฟิลด์ที่ควรตรวจก่อน บอกเหตุผล ให้แก้ค่าแล้วตรวจใหม่ทันที
- **หลักการทำงาน:** `apply_edits` ใส่ค่าที่แก้ลง `InvoiceData` (`_set`, `_clean`) และคืนข้อผิดพลาดต่อช่อง; `build` ประกอบรายการรีวิวจาก `review` ของผล (schema 4.0, `validation/evidence.review_from_evidence`) เรียงตาม `PRIORITY` (conflict, missing, unverified, edited, verified ...); `corrected_result` สร้างผลใหม่หลังแก้ ไม่ใช้ decision engine
- **อ้างอิง:** อ้าง schema 4.0/evidence ของโปรเจกต์เท่านั้น ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** imports `doctypes.py`, `extraction/patterns.py`, `groundtruth.py`, `pipeline.py`, `schema.py`, `validation/evidence.py`; imported_by `ocr_demo_app.py`

<a id="p8-112"></a>
### scripts/docs/build_code_reference.py
- **หน้าที่:** รวมเอกสารโค้ดรายกลุ่ม `docs/code/01-…09-*.md` เป็นไฟล์เดียว `docs/code/ALL.md` (สารบัญ + ดัชนีไฟล์เรียงตามพาธ + เนื้อหาทุกกลุ่ม) ไฟล์รายกลุ่มเป็นต้นฉบับ ALL.md ถูกเขียนทับทุกครั้ง
- **หลักการทำงาน:** หาไฟล์ด้วย glob `[0-9][0-9]-*.md` เรียงตามชื่อ · `demote` ลดระดับหัวข้อทีละขั้น (`#` ของกลุ่ม → `## ส่วนที่ N` พร้อม anchor `partN`, หัวข้ออื่นลึกลงหนึ่งระดับ) โดยไม่แตะบรรทัดในโค้ดบล็อก (สลับสถานะเมื่อบรรทัดขึ้นต้นด้วยรั้วโค้ด backtick สามตัว) · หัวข้อไฟล์ที่ตรง `FILE_HEADING` (`## <พาธ>` ลงท้าย .py/.html/.js/.yaml/.yml/.json หรือ `Dockerfile`/`docker-compose.yml`) ได้ anchor `p<ส่วน>-<ลำดับ>` และเข้าดัชนีไฟล์ หัวข้อแบบกลุ่ม (เช่น `ui/app/templates/*.html`, `ui/tests/`) ไม่เข้าดัชนี · เขียน UTF-8 แล้วพิมพ์จำนวนส่วนและจำนวนไฟล์ในดัชนี · ตั้ง stdout `errors="replace"` กันคอนโซล Windows cp1252
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ (ใช้ `re`, `sys`, `pathlib`); imported_by ไม่มี · เข้า: `docs/code/NN-*.md` ออก: `docs/code/ALL.md` · คำสั่ง `.venv\Scripts\python.exe scripts\docs\build_code_reference.py`

<a id="p8-113"></a>
### scripts/eval/compare_file.py
- **หน้าที่:** เทียบผลสกัดของไฟล์เดียวรายฟิลด์ข้ามทุก engine/extractor ที่มีใน `data/05_extract/`
- **หลักการทำงาน:** อ่านผลที่มีอยู่ (`iter_results`, ค่าเริ่มต้น `DEFAULT_RUNS`) ไม่เรียก OCR/LLM; ถ้ามี `reference.json` (ค่าที่คนอ่านจากภาพ ไม่ใช่เฉลยทางการ) เทียบด้วย `same` (ตัดช่องว่าง ตัวเลขเทียบเป็นค่า) และ `cell` ใส่เครื่องหมายตรง/ไม่ตรง; เขียน `compare.md` และ `compare.json` ที่ `data/etc/compare/<ไฟล์>/`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `paths.py`, `schema.py`; imported_by ไม่มี

<a id="p8-114"></a>
### scripts/eval/edit_rates.py
- **หน้าที่:** คำนวณอัตราที่คนตรวจแก้ค่าของแต่ละระดับหลักฐาน จาก `edits.json` ที่หน้าตรวจบันทึกไว้ (ไม่ต้องกรอกเฉลยแยก)
- **หลักการทำงาน:** วน `edits.json` ใต้ `data/etc/demo`; ช่องที่อยู่ใน `edits` = ระบบผิด/ขาด ช่องอื่นถือว่าคงไว้; นับ ถูกแก้/ทั้งหมด ต่อระดับ, ระดับ x กลุ่มฟิลด์ (`group_of`), และต่อ check ที่ยืนยันช่อง verified; `rate` แสดงช่วง Wilson 95% (`wilson` จาก `validation/stats.py`) หรือกรณีไม่มีการแก้ใช้ขอบบน ~3/n; ระบุข้อจำกัดว่าเป็นขอบล่างของอัตราผิด
- **อ้างอิง:** docstring อ้าง rule of three (Hanley & Lippman-Hand 1983, JAMA 249:1743) และช่วง Wilson (Wilson 1927, JASA 22:209) ตามที่ไฟล์ระบุเอง
- **ความสัมพันธ์:** imports `validation/evidence.py`, `validation/stats.py`; imported_by ไม่มี

<a id="p8-115"></a>
### scripts/eval/evaluate_report.py
- **หน้าที่:** ตารางผลวัดลงเล่ม: field accuracy + CER + latency ของชุดผลสกัดหนึ่งชุด
- **หลักการทำงาน:** โหลด ground truth ที่ `done` (หรือรวมร่างด้วย `--include-drafts`), ให้คะแนนด้วย `groundtruth.score`, จับคู่ไฟล์ `.txt` เฉลย/ผลอ่านชื่อเดียวกันสำหรับ CER, อ่าน latency จากไฟล์ตัวเลขหรือ JSON (`read_seconds`) แล้วส่งให้ `evaluation.report.report`; ไม่มีเฉลยหรือ latency = รายงานว่าไม่มีข้อมูล ไม่เดา ไม่พิมพ์ค่าฟิลด์
- **อ้างอิง:** docstring ระบุว่าเป็น "เฟส 5" ของแผนโครงงาน (ดู `docs/10-project-status-and-plan.md`) สูตรอยู่ใน `fin_extractor.evaluation` (ยังไม่ได้ตรวจว่าอ้างงานภายนอกหรือไม่)
- **ความสัมพันธ์:** imports `config.py`, `doctypes.py`, `evaluation/{__init__,report}.py`, `groundtruth.py`, `paths.py`; imported_by ไม่มี

<a id="p8-116"></a>
### scripts/eval/field_evidence_report.py
- **หน้าที่:** รายงานหลักฐานรายฟิลด์จากผลสกัดที่มีอยู่ (อ่าน JSON อย่างเดียว)
- **หลักการทำงาน:** `main` รับ `<dataset> --engine --variant --extractor` เรียก `validation/evidence_report.py` (ตรรกะจริง) และ `stats.py` เขียน `report.md`/`report.json` ที่ `data/etc/field_evidence/<dataset>/` พร้อมพิมพ์ตารางสรุป
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `paths.py`, `validation/evidence_report.py`, `validation/stats.py`; imported_by ไม่มี

<a id="p8-117"></a>
### scripts/eval/groundtruth_app.py
- **หน้าที่:** เครื่องมือกรอก ground truth ในเครื่อง: แสดงภาพเอกสารคู่ฟอร์มฟิลด์ เติมค่าจากผลสกัดไว้ก่อน ให้คนยืนยัน/แก้แล้วบันทึก
- **หลักการทำงาน:** คลาส `App` (หน้า final จาก `page_images`, โปรไฟล์เอกสาร `load_profiles`, `docs`/`doc` เติมฟอร์มด้วย `G.prefill`), `handler(app)` สร้าง HTTP handler ผูก 127.0.0.1 พอร์ต 8765; ช่องว่าง + ติ๊ก "ไม่มี" = เอกสารไม่มีช่องนี้ (null); "บันทึกร่าง" (draft) ไม่นับคะแนน, "ตรวจเสร็จ" (done) นับ; บันทึกเป็น JSON ที่ `data/etc/groundtruth/<dataset>/<ไฟล์>.json` (รูปแบบใน `groundtruth.py`)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `doctypes.py`, `groundtruth.py`, `paths.py`, `sections/build.py`; imported_by ไม่มี; ผลถูกอ่านโดย `score_groundtruth.py`, `evaluate_report.py`

<a id="p8-118"></a>
### scripts/eval/measure_combs.py
- **หน้าที่:** วัดผู้สมัครช่องกรอบเลขบนภาพ final ทุกหน้า พิมพ์ตารางและบันทึก thumbnail ให้ผู้ใช้ติ๊กกรอบเลขจริง (เฟส 0 ของแผนกรอบเลข)
- **หลักการทำงาน:** วนภาพ final (`page_images`), normalize ด้วย `comb_measure.normalize` ตาม dpi, เรียก `cm.measure` กรองด้วย `--min-pieces/--min-len/--min-pitch`, เทียบกับโครงสร้างเดิมด้วย `existing_structure`/`compare_existing` (`on_vline`, `in_tables`) และเซฟ `thumbnail`
- **อ้างอิง:** `docs/03-regions.md` (ตามที่ docstring ระบุ) ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** imports `config.py`, `io`, `sections/build.py`, `sections/regions/{__init__,comb_measure,run}.py`, `stages.py`; imported_by ไม่มี

<a id="p8-119"></a>
### scripts/eval/score_groundtruth.py
- **หน้าที่:** ให้คะแนนผลสกัดเทียบ ground truth ที่คนกรอก วัดว่า "ถูก" ไม่ใช่แค่ "ครบ"
- **หลักการทำงาน:** รวมทุกผลใต้ `05_extract/<dataset>/` (`all_runs`) หรือตาม `--runs`; ใช้ `G.score` เทียบตรงทุกตัวหลัง normalize (ไม่มีเกณฑ์ความคล้าย) แล้ว `G.summarize`; accuracy = ถูก / (ถูก+ผิด+ไม่ได้ค่า), spurious = ใส่ค่าในช่องที่เอกสารไม่มี; `--by-field` แยกตามช่อง (นับอย่างเดียว ไม่พิมพ์ค่า); เขียน `score.md`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `doctypes.py`, `groundtruth.py`, `paths.py`; imported_by ไม่มี

<a id="p8-120"></a>
### scripts/eval/script_check_report.py
- **หน้าที่:** นับความผิดปกติเชิงโครงสร้างของข้อความที่ตัวอ่านตอบในทุกท่อนของ `.chunks.json` (ไม่มีเฉลย)
- **หลักการทำงาน:** วน `<root>/*/*.chunks.json` เรียก `script_check.scan` ต่อท่อน นับตามชนิด (`KINDS`) ต่อเอกสาร พร้อมตัวอย่างโทเคน; บอกว่าเจอรูปผิดปกติกี่จุด ไม่ได้บอกว่าอ่านผิดกี่จุด ใช้ตัดสินว่าคุ้มกับการอ่านซ้ำหรือไม่
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `validation/script_check.py`; imported_by ไม่มี

<a id="p8-121"></a>
### scripts/eval/summarize_extract.py
- **หน้าที่:** สรุปผล `extract` หลายโฟลเดอร์ (rules/llm/hybrid) เป็นตาราง Markdown เทียบกัน ไม่ต้องมีเฉลย
- **หลักการทำงาน:** `load` อ่านผลทั้งโฟลเดอร์, `stats` นับสถานะ ฟิลด์ขาด check ผ่าน/ไม่ผ่าน ค่าที่ไม่พบในข้อความ ฟิลด์ conflict ฟิลด์ที่มาจาก LLM ค่าที่ด่านปัดตก; `--detail` แสดงรายละเอียด; วัดแค่ความสอดคล้องภายใน ไม่ใช่ความถูกต้อง
- **อ้างอิง:** ตัวชี้วัดชุดเดียวกับตารางใน `docs/05-extraction.md` §5D
- **ความสัมพันธ์:** กราฟไม่แสดง import ภายในโปรเจกต์ (อ่านไฟล์ JSON ล้วน); imported_by ไม่มี

<a id="part9"></a>

## ส่วนที่ 9: ui/ (Flask review UI + Mongo + Redis/RQ)

### ภาพรวมกลุ่ม

`ui/` คือเว็บ Flask สำหรับ human-in-the-loop: นักบัญชีอัปโหลดเอกสาร, ระบบส่งต่อให้ OCR service ผ่าน `POST /api/v1/ocr/extract` ทางคิว (RQ ถ้ามี `REDIS_URL` ไม่มีก็ thread pool), แสดงผลสกัดเป็นฟอร์มที่ไฮไลต์ฟิลด์ที่ต้องตรวจ, แก้และอนุมัติลง ledger พร้อมบันทึก edit log ต่อฟิลด์เพื่อดูว่าระดับความมั่นใจเชื่อถือได้เพียงใด และส่งออก ledger เป็น `.xlsx` ได้
**สถานะ:** ส่วนนี้อยู่นอกขอบเขตบริการ OCR ตามที่ผู้ใช้ระบุ (เป็นต้นแบบ ไม่มีระบบล็อกอิน) รายละเอียดอยู่ที่ `docs/17-review-ui.md` และ `ui/README.md` ซึ่งระบุว่ายังไม่ได้ทดสอบกับ Mongo/Redis/docker compose จริง (เทสต์ใช้ mongomock/fakeredis)

```
เบราว์เซอร์ -> routes.py -> repo (Memory|Mongo) <- queueing.run_job <- RQ worker / thread pool
                  |                                      |
             review.py (view-model)               api_client -> FastAPI /api/v1/ocr/extract
             export.py (.xlsx)
```

หมายเหตุกราฟ import: กราฟอัตโนมัติรุ่นแรกไม่เห็น relative import แบบ `from . import x` จึงขาดความสัมพันธ์ภายใน `ui/app/` (เช่น `routes` ใช้ `review`, `queueing` ใช้ `api_client`) และบันทึกว่า `ui/app/review.py` ถูก `ocr_demo_app.py` ใช้ ซึ่งผิด (ดู 08-scripts.md) ความสัมพันธ์ด้านล่างอ่านจากโค้ดจริง และตรวจซ้ำด้วยการไล่ AST เมื่อ 2026-12-17 (ตรงกัน)

<a id="p9-122"></a>
### ui/app/__init__.py
- **หน้าที่:** โรงงานแอป `create_app(config, repo, redis_conn)`
- **หลักการทำงาน:** โหลด config, ตั้ง `MAX_CONTENT_LENGTH` = (MAX_UPLOAD_MB+1) MB, สร้าง repo (`make_repo`), `queueing.set_runtime`, สร้าง `Dispatcher` (`QUEUE_SYNC` ใช้กับเทสต์), ลงทะเบียน blueprint `bp`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ใช้รูปแบบ application factory ของ Flask)
- **ความสัมพันธ์:** imports `config`, `repo`, `routes`, `queueing` (lazy ในฟังก์ชัน); imported_by `wsgi.py`, `tests/conftest.py`

<a id="p9-123"></a>
### ui/app/config.py
- **หน้าที่:** โหลดค่า config จาก env พร้อม override ตรง ๆ
- **หลักการทำงาน:** `DEFAULTS` (API_URL, MONGO_URI/DB, REDIS_URL, UPLOAD_DIR, MAX_UPLOAD_MB, SECRET_KEY, API_TIMEOUT_S, STATS_MIN_N); `load_config` แปลงเลขเต็ม ตัด `/` ท้าย API_URL; `STATS_MIN_N` ว่าง = None (ตั้งใจไม่เดาเกณฑ์ ต้องมาจากข้อมูลที่วัดจริง)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import ไฟล์อื่นในโปรเจกต์; imported_by `__init__.py`, `queueing.py` (lazy)

<a id="p9-124"></a>
### ui/app/api_client.py
- **หน้าที่:** เรียก FastAPI backend แบบ blocking (ได้ถึง ~120 วินาที) จึงเรียกจาก worker เท่านั้น
- **หลักการทำงาน:** `extract` ส่ง multipart ด้วย `httpx` ไป `/api/v1/ocr/extract`; แปลง timeout / เชื่อมต่อไม่ได้ / HTTP >= 400 / JSON เสีย / ไม่มี `status` เป็น `ApiError` ข้อความไทยที่เก็บลง `documents.error` ได้เลย; รับ `transport` ไว้ฉีด mock ในเทสต์
- **อ้างอิง:** สัญญา endpoint ตาม `docs/17-review-ui.md` และ API ใน `src/fin_extractor/api/app.py`; ไลบรารี httpx
- **ความสัมพันธ์:** imports httpx เท่านั้น; imported_by `queueing.py`

<a id="p9-125"></a>
### ui/app/queueing.py
- **หน้าที่:** คิวงาน OCR: มี `REDIS_URL` ใช้ RQ ไม่มีใช้ `ThreadPoolExecutor(max_workers=2)`
- **หลักการทำงาน:** `run_job` ตั้ง status running, เรียก `api_client.extract`, ถ้า done เก็บ `results` และลบไฟล์อัปโหลด (ข้อมูลการเงิน) ถ้าล้มเหลวเป็น failed และเก็บไฟล์ไว้ให้ลองใหม่; ห้ามโยน exception ออก; `process_document` เป็น entry point ให้ RQ import ได้; `Dispatcher.enqueue` เลือก RQ queue `ocr` (timeout = API_TIMEOUT_S+60) หรือ thread pool; `_get_runtime` สร้าง repo/config จาก env ให้ worker คนละโปรเซส
- **อ้างอิง:** ไลบรารี RQ (python-rq) และ `docs/17-review-ui.md` ไม่มีงานวิจัย
- **ความสัมพันธ์:** imports `api_client`, `config`, `repo`; imported_by `__init__.py`, `worker.py`

<a id="p9-126"></a>
### ui/app/repo.py
- **หน้าที่:** ที่เก็บข้อมูล interface เดียวสองตัวเลือก: `MongoRepo` (จริง) และ `MemoryRepo` (dev/เทสต์)
- **หลักการทำงาน:** `Repo` (ABC) กำหนดเมธอดของ documents / ledger / edits; เวลาเก็บเป็น ISO string UTC (`now_iso`) ให้สองตัวทำงานเหมือนกัน; `mark_approved` เป็น atomic (Mongo: `update_one` ด้วย filter `approved != True` ใน op เดียว, Memory: lock) กัน approve ซ้ำ; `make_repo` เลือกตาม `MONGO_URI`
- **อ้างอิง:** ไลบรารี pymongo/mongomock; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports ไลบรารีมาตรฐาน + pymongo (lazy); imported_by `__init__.py`, `queueing.py`, `routes.py` (`now_iso`)

<a id="p9-127"></a>
### ui/app/review.py
- **หน้าที่:** view-model ล้วน (ไม่แตะ Flask/DB): สร้างฟอร์มรีวิว สีความมั่นใจ ตรวจและเทียบค่าตอน approve และสถิติการแก้
- **หลักการทำงาน:** `field_state` เลือกสีที่ "เข้มงวดกว่า" ระหว่าง `review.level` กับ `decision.confidence` (ไม่ลดระดับที่อีกฝั่งเตือน ผลเก่าไม่มี decision ใช้ review อย่างเดียว) และกำหนด `attention` เมื่อ `needs_review`/conflict/missing; `explain_signals` แปลงสัญญาณ decision engine (`field_rules`, `cross_rules`, `rule_llm`, `ocr_agree`) เป็นข้อความไทย + tone; `build_page`/`build_pages` จัดฟิลด์ตาม `SECTIONS` เรียงฟิลด์ที่ต้องตรวจขึ้นก่อน; `parse_form`, `validate_value`/`validate_page` (tax_id 13 หลัก วันที่ ISO ตัวเงินเป็นเลข ฟิลด์ missing ว่างได้เมื่อติ๊ก "ไม่มีในเอกสาร"), `normalize`; `build_diff` สร้างแถว edit log ทุกฟิลด์ (original/final/edited/confidence/review_level/needs_attention) รวมแถวสินค้าที่ถูกลบ; `final_values`; `edit_stats` นับอัตราแก้ต่อระดับ (`low_data` เมื่อ n < `min_n`); `apply_form` คืนค่าที่กรอกเมื่อ validate ไม่ผ่าน
- **อ้างอิง:** `docs/16-decision-engine.md` (ที่มาของ decision/signals) และ `docs/17-review-ui.md`; แนวคิดวัดว่าสีเชื่อถือได้เป็นของโครงงาน ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** ไม่ import ไฟล์อื่นของโปรเจกต์ (อ่านเฉพาะรูปแบบ JSON ผลลัพธ์จาก API); imported_by `routes.py`, `export.py`

<a id="p9-128"></a>
### ui/app/routes.py
- **หน้าที่:** blueprint `ui` ทุกหน้าและ endpoint ของเว็บ
- **หลักการทำงาน:** `/` (รายการเอกสาร + `attention_count`), `/how-it-works`, `POST /upload` (ตรวจนามสกุลใน `ALLOWED_EXT` ขนาด ไฟล์ว่าง บันทึกด้วย uuid สร้าง document status queued แล้ว `dispatcher.enqueue`), `/documents/<id>` (progress / ฟอร์มรีวิว / redirect ไป ledger ถ้าอนุมัติแล้ว), `/documents/<id>/status` (JSON ให้หน้าโพล), `/retry`, `POST /approve` (ตรวจชื่อผู้อนุมัติ + validate ทุกหน้า, `mark_approved` atomic, เขียน ledger และ edits), `/ledger`, `/ledger.xlsx`, `/ledger/<id>`, `/ledger/<id>/export.xlsx`, `/stats`, `/health`; ผู้ใช้มาจาก header `X-User` หรือช่องฟอร์ม (ไม่มี auth)
- **อ้างอิง:** Flask/Werkzeug; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports `review`, `export`, `repo` (`now_iso`); ใช้ `current_app.repo`/`dispatcher`; imported_by `__init__.py`

<a id="p9-129"></a>
### ui/app/export.py
- **หน้าที่:** ส่งออก ledger เป็น `.xlsx` (ล้วน ไม่แตะ Flask/DB)
- **หลักการทำงาน:** `build_workbook` สร้างสองชีต "เอกสาร" (หนึ่งแถวต่อหน้าที่อนุมัติ คอลัมน์ตาม `_columns`) และ "สินค้า" (หนึ่งแถวต่อรายการ); `_cell_value` เก็บเงิน/จำนวนเป็นเลขจริง (รูปแบบ `#,##0.00`) ส่วนเลขภาษี/รหัส/เลขที่เป็นข้อความ (กันเลข 0 นำหน้าหาย) และตั้ง `data_type="s"` กันข้อความขึ้นต้น `= + - @` ถูกตีเป็นสูตร; freeze แถวหัว
- **อ้างอิง:** ไลบรารี openpyxl; `docs/17-review-ui.md`
- **ความสัมพันธ์:** imports `review` + openpyxl; imported_by `routes.py`

<a id="p9-130"></a>
### ui/worker.py
- **หน้าที่:** entry point ของ RQ worker ใน container Linux (RQ ใช้ `fork` ไม่ทำงานบน Windows)
- **หลักการทำงาน:** `_get_runtime()` สร้าง repo/config จาก env, ต่อ Redis จาก `REDIS_URL`, รัน `Worker([Queue("ocr")])`
- **อ้างอิง:** ไลบรารี RQ; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports `app.queueing`; imported_by ไม่มี · docker-compose.yml service `worker` (`build: ./ui`, `command: python worker.py`) เป็นผู้รัน

<a id="p9-131"></a>
### ui/wsgi.py
- **หน้าที่:** WSGI entry สำหรับ gunicorn/flask: `app = create_app()`
- **หลักการทำงาน:** สามบรรทัด ใช้ใน `ui/Dockerfile` (`gunicorn wsgi:app`)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `app.create_app`; imported_by ไม่มี

<a id="p9-132"></a>
### ui/dev/fake_backend.py
- **หน้าที่:** backend ปลอมสำหรับลอง UI โดยไม่มี OCR
- **หลักการทำงาน:** Flask เล็กตอบ `POST /api/v1/ocr/extract` และ `/health`; เลือก fixture ตามชื่อไฟล์ที่อัปโหลด (`ui/tests/fixtures/<ชื่อ>.json`, ไม่รู้จักใช้ `conflict.json`); ถ้าชื่อตรงกับผลจริงใน `data/06_decide/finance_doc_scan/` จะตอบผลจริงนั้นแทน; หน่วงเวลา 1-3 วินาทีให้เห็นหน้า progress
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import ไฟล์ในโปรเจกต์ (อ่านไฟล์ fixture/ผลใน data); imported_by ไม่มี

### ui/app/templates/*.html
- **หน้าที่:** เทมเพลต Jinja ของเว็บ (README ระบุว่าใช้ Tailwind ผ่าน CDN ต้องมีอินเทอร์เน็ตจึงเห็นสไตล์)
- **หลักการทำงาน:** `base.html` (โครงหน้า), `_ui.html` (ไอคอน SVG ไม่ใช้ emoji + ป้ายความมั่นใจแบบไอคอนประกอบข้อความ ไม่พึ่งสีอย่างเดียว), `index.html` (อัปโหลด + ตารางเอกสาร), `progress.html` (สถานะ/ข้อผิดพลาด/ลองใหม่ + โพล `/documents/<id>/status` ด้วย `setInterval`), `review.html` (ฟอร์มรีวิว ปุ่ม "ใช้ค่าที่แนะนำ" เติมเฉพาะช่อง ไม่ apply เอง), `ledger.html`, `ledger_detail.html` (อ่านอย่างเดียว), `stats.html` (อัตราแก้ต่อระดับ), `how.html` (อธิบาย flow และที่มาของระดับความมั่นใจ)
- **อ้างอิง:** `how.html` เนื้อหาตรงกับ `docs/16-decision-engine.md` (ตาม docstring ของ route `how`); Tailwind CSS เป็นไลบรารีภายนอก
- **ความสัมพันธ์:** ถูก render โดย `routes.py` (`render_template`); รับตัวแปรจาก `review.build_pages`/`edit_stats`

### ui/Dockerfile, ui/requirements.txt, ui/README.md
- **หน้าที่:** ไฟล์สนับสนุนการ deploy/เอกสารของ UI (ไม่ใช่ `.py`)
- **หลักการทำงาน:** Dockerfile ใช้ `python:3.12-slim` ติดตั้ง requirements + gunicorn รัน `wsgi:app` พอร์ต 5000; requirements: flask openpyxl pymongo redis rq httpx pytest mongomock fakeredis; README บอกวิธีรัน env flow และข้อจำกัด
- **อ้างอิง:** `ui/README.md`, `docs/17-review-ui.md` (README ชี้ `docs/18` เรื่อง `docker compose --profile ocr up` และ `API_URL=http://api:8000`)
- **ความสัมพันธ์:** docker-compose.yml ที่รากโปรเจกต์ build `./ui` สำหรับ service `ui` และ `worker` (service `worker` รัน `python worker.py`) ดู 07-api-deployment.md

### ui/tests/ (เทสต์และ fixture)

มีฟังก์ชัน `test_*` รวม 48 ตัว (นับด้วย grep ซ้ำเมื่อ 2026-12-17 ตรงกัน; ยังไม่ได้รัน pytest เพื่อยืนยันผล) คำสั่งรัน `.venv\Scripts\python -m pytest ui/tests`

| ไฟล์ | จำนวนเทสต์ | ครอบคลุม (ตามชื่อไฟล์และการนับ ยังไม่ได้ไล่ทุกเคส) |
|---|---|---|
| `conftest.py` | - | ตั้ง `sys.path`, สร้างแอปด้วย `MemoryRepo`, `load_fixture` |
| `test_api_client.py` | 6 | `api_client.extract` และการแปลงข้อผิดพลาด |
| `test_export.py` | 8 | ส่งออก `.xlsx` (`app.export.build_workbook`; ใช้ตัวช่วย `form_from` จาก `test_routes.py`) |
| `test_queue.py` | 4 | `run_job` / `Dispatcher` |
| `test_repo.py` | 3 | Memory/Mongo repo |
| `test_review.py` | 12 | view-model ใน `review.py` |
| `test_routes.py` | 15 | route ผ่าน Flask test client |
| `fixtures/*.json` | - | ผลตัวอย่าง: conflict, green_receipt, multipage, old_no_decision (ผลเก่าไม่มี decision), withholding_50twi |

