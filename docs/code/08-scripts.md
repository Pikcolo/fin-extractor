# scripts/ (สคริปต์ข้อมูล เดโม และประเมินผล)

## ภาพรวมกลุ่ม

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

## scripts/data/make_synthetic_samples.py
- **หน้าที่:** สร้างใบกำกับภาษีสังเคราะห์ที่รู้เฉลย 1 ใบ แล้วทำให้เสียทีละปัจจัย (มุมเอียง สีหมึก แถบหัวสี ตรายาง เอฟเฟกต์สแกน การหมุน 90/180/270) เพื่อวัด preprocessing
- **หลักการทำงาน:** `render_page` วาดหน้า A4 (1654x2339, 200 dpi) ด้วย PIL + ฟอนต์ Sarabun ในโปรเจกต์; `tax_id` สร้างเลข 13 หลักที่ checksum ถูก (ข้อมูลสมมติ); `variants` นิยามชุดตัวแปรที่เปลี่ยนจาก baseline ทีละปัจจัยและชุด combo; `skew`, `scan_effects` (numpy rng seed ตายตัว ได้ภาพเดิมทุกครั้ง), `ROT_CODES` สำหรับหมุน; `main` เขียน `*.jpg` และ `truth.json` (มุม สี ค่าเงินจริง) ไปที่ `data/01_input/synthetic`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (docstring ระบุว่าไม่แทนการทดสอบกับสแกนจริง)
- **ความสัมพันธ์:** imports `src/fin_extractor/paths.py` (`font_path`) + cv2/numpy/PIL; imported_by: ไม่มี (รันเป็นสคริปต์)

## scripts/demo/comb_draw.py
- **หน้าที่:** ส่วนกลางสำหรับหน้าดูกรอบเลขผู้เสียภาษี: หา วาดภาพซ้อน ตัดภาพรายช่อง (CPU ไม่เรียก OCR)
- **หลักการทำงาน:** `analyse` เรียก `comb_contour.find_combs` (ไม่เจอจึงเรียก `find_cells` เพื่อแสดงสี่เหลี่ยมที่ contour เจอ) แล้วนับส่วนประกอบข้อความต่อช่องด้วย `comb_measure.count_text_components` ว่าช่องมีตัวเลขหรือไม่; `overlay` วาดกรอบสีตามกลุ่ม (ช่องมีเลข = เส้นทึบ, ว่าง = เส้นประ, ช่องที่เติมเอง = เทา) แล้วครอปรอบกรอบเลขขยาย 2 เท่า; `crop`, `png`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ตรรกะหาอยู่ใน `docs/03-regions.md` และ `comb_contour.py`)
- **ความสัมพันธ์:** imports `sections/regions/__init__.py`, `comb_contour.py`, `comb_measure.py`; imported_by `comb_view_app.py`, `ocr_demo_app.py`

## scripts/demo/comb_view_app.py
- **หน้าที่:** เว็บเล็ก (`http.server`, ผูก 127.0.0.1 พอร์ต 8767) ให้เลือกหน้าจากภาพ final แล้วดูผลหากรอบเลขด้วย contour เป็นต้นแบบของ `comb_contour.py`
- **หลักการทำงาน:** `page` โหลดภาพ final แล้ว normalize ด้วย `comb_measure`; `analyse`/`overlay`/`crop` ห่อฟังก์ชันของ `comb_draw`; `Handler` (`BaseHTTPRequestHandler`) ตอบหน้า JSON และ PNG; ไม่มีตัวปรับ เกณฑ์คิดจากภาพเอง
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `comb_draw.py`, `config.py`, `io`, `sections/build.py`, `sections/regions/{__init__,comb_measure,run}.py`, `stages.py`; imported_by ไม่มี

## scripts/demo/ocr_demo_app.py
- **หน้าที่:** เว็บเดโมให้อัปโหลดเอกสาร 1 ไฟล์ แล้วดูผลทุกขั้นของ flow `sections` (อินพุต, preprocess, ผังแบ่งส่วน, กรอบเลข, ภาพรายส่วน, OCR, รวมข้อความ, สกัดฟิลด์, ตรวจ, JSON) พร้อมตรวจ/แก้รายฟิลด์
- **หลักการทำงาน:** เซิร์ฟเวอร์ `ThreadingHTTPServer` + `Handler` (เส้นทาง `/api/run`, `/api/job/<id>`, `/comb`, `/use`, `/review`, `/field-evidence`, `/api/latency` ตามที่ตรวจจากโค้ดและ `ocr_demo.html`) รันได้ทีละงาน; `run_job` เรียก `stage_*` ตามลำดับ ใช้ฟังก์ชันเดียวกับ pipeline จริง (`layout_sections`, `FinanceOCRPipeline`, `find_combs`, rule extractor) ไม่เขียนตรรกะใหม่; ขั้นที่โหลดโมเดลรันใน process แยกผ่าน `run_worker` (subprocess ของ `ocr_demo_worker.py`); `stage_comb`/`read_job_combs` อ่านกรอบเลขด้วยตัวอ่านบรรทัดบน CPU แล้วป้อนเข้าขั้นสกัด; `check_coverage` ตรวจความครบของข้อความ; `compare_modes`/`use_result` เทียบ rules/hybrid/winner; `review_request` + `review_eval` บันทึกการแก้ (ผลอยู่ที่ `data/etc/demo/<งาน>/`)
- **อ้างอิง:** ออกแบบเองของโครงงาน อ้างเอกสาร `docs/05-extraction.md`, `docs/03-regions.md` เท่านั้น ไม่มีงานวิจัยภายนอก (ยังไม่ได้ไล่ตรวจทุกฟังก์ชันภายในไฟล์ ~1,045 บรรทัด)
- **ความสัมพันธ์:** imports `comb_draw.py`, `review.py` (ของ demo), `pipeline.py`, `config.py`, `doctypes.py`, `groundtruth.py`, `paths.py`, `schema.py`, `extraction/*`, `preprocessing/*`, `readers/*`, `sections/*`, `validation/*`; imported_by ไม่มี; เสิร์ฟ `ocr_demo.html` และเรียก worker ทาง subprocess (กราฟไม่เห็น)

## scripts/demo/ocr_demo.html
- **หน้าที่:** หน้าเว็บ single-page ของเดโม (ธีมสว่าง/มืด ฟอนต์ Sarabun) แสดงความคืบหน้ารายขั้น ภาพกลางทาง ตัวเลื่อนกรอบเลข และฟอร์มตรวจ/แก้
- **หลักการทำงาน:** JavaScript ล้วนใน HTML; `fetch` ไป `/api/info`, `POST /api/run` (ส่งไฟล์ใน body + header `X-Filename`), โพล `/api/job/<id>`, `/comb/json`, `/comb/read`, `/use`, `/review`, `/review/save`, `/field-evidence`, `/api/latency`; ยกเลิกงานด้วย `/cancel`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ถูกเสิร์ฟโดย `ocr_demo_app.py`; ไม่ import ไฟล์อื่น

## scripts/demo/ocr_demo_worker.py
- **หน้าที่:** ขั้นที่ต้องโหลดโมเดลของเดโม รันแยก process ทีละขั้น พิมพ์ความคืบหน้าเป็น JSON ทีละบรรทัดทาง stdout
- **หลักการทำงาน:** `main` แยกคำสั่งย่อย `cmd_preprocess` (รวมตรวจทิศ), `cmd_ocr` (engine openthai/typhoon/paddle), `cmd_split` (อ่านภาพครึ่งซ้าย/ขวาเพื่อตรวจความครบ); `emit` พิมพ์เหตุการณ์ แยก process เพราะตัวตรวจทิศ (Paddle) กับ OpenThai (torch) ใช้ cuDNN คนละรุ่น (docstring อ้าง `preprocessing/orient.py`) และโมเดลล้มแล้วเซิร์ฟเวอร์ไม่ล้ม
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `io`, `preprocessing`, `readers`; ถูกเรียกเป็น subprocess โดย `ocr_demo_app.py` (กราฟไม่เห็น)

## scripts/demo/review.py
- **หน้าที่:** ขั้นตรวจ/แก้รายฟิลด์ของเดโม: เรียงฟิลด์ที่ควรตรวจก่อน บอกเหตุผล ให้แก้ค่าแล้วตรวจใหม่ทันที
- **หลักการทำงาน:** `apply_edits` ใส่ค่าที่แก้ลง `InvoiceData` (`_set`, `_clean`) และคืนข้อผิดพลาดต่อช่อง; `build` ประกอบรายการรีวิวจาก `review` ของผล (schema 4.0, `validation/evidence.review_from_evidence`) เรียงตาม `PRIORITY` (conflict, missing, unverified, edited, verified ...); `corrected_result` สร้างผลใหม่หลังแก้ ไม่ใช้ decision engine
- **อ้างอิง:** อ้าง schema 4.0/evidence ของโปรเจกต์เท่านั้น ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** imports `doctypes.py`, `extraction/patterns.py`, `groundtruth.py`, `pipeline.py`, `schema.py`, `validation/evidence.py`; imported_by `ocr_demo_app.py`

## scripts/docs/build_code_reference.py
- **หน้าที่:** รวมเอกสารโค้ดรายกลุ่ม `docs/code/01-…09-*.md` เป็นไฟล์เดียว `docs/code/ALL.md` (สารบัญ + ดัชนีไฟล์เรียงตามพาธ + เนื้อหาทุกกลุ่ม) ไฟล์รายกลุ่มเป็นต้นฉบับ ALL.md ถูกเขียนทับทุกครั้ง
- **หลักการทำงาน:** หาไฟล์ด้วย glob `[0-9][0-9]-*.md` เรียงตามชื่อ · `demote` ลดระดับหัวข้อทีละขั้น (`#` ของกลุ่ม → `## ส่วนที่ N` พร้อม anchor `partN`, หัวข้ออื่นลึกลงหนึ่งระดับ) โดยไม่แตะบรรทัดในโค้ดบล็อก (สลับสถานะเมื่อบรรทัดขึ้นต้นด้วยรั้วโค้ด backtick สามตัว) · หัวข้อไฟล์ที่ตรง `FILE_HEADING` (`## <พาธ>` ลงท้าย .py/.html/.js/.yaml/.yml/.json หรือ `Dockerfile`/`docker-compose.yml`) ได้ anchor `p<ส่วน>-<ลำดับ>` และเข้าดัชนีไฟล์ หัวข้อแบบกลุ่ม (เช่น `ui/app/templates/*.html`, `ui/tests/`) ไม่เข้าดัชนี · เขียน UTF-8 แล้วพิมพ์จำนวนส่วนและจำนวนไฟล์ในดัชนี · ตั้ง stdout `errors="replace"` กันคอนโซล Windows cp1252
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import โมดูลในโปรเจกต์ (ใช้ `re`, `sys`, `pathlib`); imported_by ไม่มี · เข้า: `docs/code/NN-*.md` ออก: `docs/code/ALL.md` · คำสั่ง `.venv\Scripts\python.exe scripts\docs\build_code_reference.py`

## scripts/eval/compare_file.py
- **หน้าที่:** เทียบผลสกัดของไฟล์เดียวรายฟิลด์ข้ามทุก engine/extractor ที่มีใน `data/05_extract/`
- **หลักการทำงาน:** อ่านผลที่มีอยู่ (`iter_results`, ค่าเริ่มต้น `DEFAULT_RUNS`) ไม่เรียก OCR/LLM; ถ้ามี `reference.json` (ค่าที่คนอ่านจากภาพ ไม่ใช่เฉลยทางการ) เทียบด้วย `same` (ตัดช่องว่าง ตัวเลขเทียบเป็นค่า) และ `cell` ใส่เครื่องหมายตรง/ไม่ตรง; เขียน `compare.md` และ `compare.json` ที่ `data/etc/compare/<ไฟล์>/`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `paths.py`, `schema.py`; imported_by ไม่มี

## scripts/eval/edit_rates.py
- **หน้าที่:** คำนวณอัตราที่คนตรวจแก้ค่าของแต่ละระดับหลักฐาน จาก `edits.json` ที่หน้าตรวจบันทึกไว้ (ไม่ต้องกรอกเฉลยแยก)
- **หลักการทำงาน:** วน `edits.json` ใต้ `data/etc/demo`; ช่องที่อยู่ใน `edits` = ระบบผิด/ขาด ช่องอื่นถือว่าคงไว้; นับ ถูกแก้/ทั้งหมด ต่อระดับ, ระดับ x กลุ่มฟิลด์ (`group_of`), และต่อ check ที่ยืนยันช่อง verified; `rate` แสดงช่วง Wilson 95% (`wilson` จาก `validation/stats.py`) หรือกรณีไม่มีการแก้ใช้ขอบบน ~3/n; ระบุข้อจำกัดว่าเป็นขอบล่างของอัตราผิด
- **อ้างอิง:** docstring อ้าง rule of three (Hanley & Lippman-Hand 1983, JAMA 249:1743) และช่วง Wilson (Wilson 1927, JASA 22:209) ตามที่ไฟล์ระบุเอง
- **ความสัมพันธ์:** imports `validation/evidence.py`, `validation/stats.py`; imported_by ไม่มี

## scripts/eval/evaluate_report.py
- **หน้าที่:** ตารางผลวัดลงเล่ม: field accuracy + CER + latency ของชุดผลสกัดหนึ่งชุด
- **หลักการทำงาน:** โหลด ground truth ที่ `done` (หรือรวมร่างด้วย `--include-drafts`), ให้คะแนนด้วย `groundtruth.score`, จับคู่ไฟล์ `.txt` เฉลย/ผลอ่านชื่อเดียวกันสำหรับ CER, อ่าน latency จากไฟล์ตัวเลขหรือ JSON (`read_seconds`) แล้วส่งให้ `evaluation.report.report`; ไม่มีเฉลยหรือ latency = รายงานว่าไม่มีข้อมูล ไม่เดา ไม่พิมพ์ค่าฟิลด์
- **อ้างอิง:** docstring ระบุว่าเป็น "เฟส 5" ของแผนโครงงาน (ดู `docs/10-project-status-and-plan.md`) สูตรอยู่ใน `fin_extractor.evaluation` (ยังไม่ได้ตรวจว่าอ้างงานภายนอกหรือไม่)
- **ความสัมพันธ์:** imports `config.py`, `doctypes.py`, `evaluation/{__init__,report}.py`, `groundtruth.py`, `paths.py`; imported_by ไม่มี

## scripts/eval/field_evidence_report.py
- **หน้าที่:** รายงานหลักฐานรายฟิลด์จากผลสกัดที่มีอยู่ (อ่าน JSON อย่างเดียว)
- **หลักการทำงาน:** `main` รับ `<dataset> --engine --variant --extractor` เรียก `validation/evidence_report.py` (ตรรกะจริง) และ `stats.py` เขียน `report.md`/`report.json` ที่ `data/etc/field_evidence/<dataset>/` พร้อมพิมพ์ตารางสรุป
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `paths.py`, `validation/evidence_report.py`, `validation/stats.py`; imported_by ไม่มี

## scripts/eval/groundtruth_app.py
- **หน้าที่:** เครื่องมือกรอก ground truth ในเครื่อง: แสดงภาพเอกสารคู่ฟอร์มฟิลด์ เติมค่าจากผลสกัดไว้ก่อน ให้คนยืนยัน/แก้แล้วบันทึก
- **หลักการทำงาน:** คลาส `App` (หน้า final จาก `page_images`, โปรไฟล์เอกสาร `load_profiles`, `docs`/`doc` เติมฟอร์มด้วย `G.prefill`), `handler(app)` สร้าง HTTP handler ผูก 127.0.0.1 พอร์ต 8765; ช่องว่าง + ติ๊ก "ไม่มี" = เอกสารไม่มีช่องนี้ (null); "บันทึกร่าง" (draft) ไม่นับคะแนน, "ตรวจเสร็จ" (done) นับ; บันทึกเป็น JSON ที่ `data/etc/groundtruth/<dataset>/<ไฟล์>.json` (รูปแบบใน `groundtruth.py`)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `doctypes.py`, `groundtruth.py`, `paths.py`, `sections/build.py`; imported_by ไม่มี; ผลถูกอ่านโดย `score_groundtruth.py`, `evaluate_report.py`

## scripts/eval/measure_combs.py
- **หน้าที่:** วัดผู้สมัครช่องกรอบเลขบนภาพ final ทุกหน้า พิมพ์ตารางและบันทึก thumbnail ให้ผู้ใช้ติ๊กกรอบเลขจริง (เฟส 0 ของแผนกรอบเลข)
- **หลักการทำงาน:** วนภาพ final (`page_images`), normalize ด้วย `comb_measure.normalize` ตาม dpi, เรียก `cm.measure` กรองด้วย `--min-pieces/--min-len/--min-pitch`, เทียบกับโครงสร้างเดิมด้วย `existing_structure`/`compare_existing` (`on_vline`, `in_tables`) และเซฟ `thumbnail`
- **อ้างอิง:** `docs/03-regions.md` (ตามที่ docstring ระบุ) ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** imports `config.py`, `io`, `sections/build.py`, `sections/regions/{__init__,comb_measure,run}.py`, `stages.py`; imported_by ไม่มี

## scripts/eval/score_groundtruth.py
- **หน้าที่:** ให้คะแนนผลสกัดเทียบ ground truth ที่คนกรอก วัดว่า "ถูก" ไม่ใช่แค่ "ครบ"
- **หลักการทำงาน:** รวมทุกผลใต้ `05_extract/<dataset>/` (`all_runs`) หรือตาม `--runs`; ใช้ `G.score` เทียบตรงทุกตัวหลัง normalize (ไม่มีเกณฑ์ความคล้าย) แล้ว `G.summarize`; accuracy = ถูก / (ถูก+ผิด+ไม่ได้ค่า), spurious = ใส่ค่าในช่องที่เอกสารไม่มี; `--by-field` แยกตามช่อง (นับอย่างเดียว ไม่พิมพ์ค่า); เขียน `score.md`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `config.py`, `doctypes.py`, `groundtruth.py`, `paths.py`; imported_by ไม่มี

## scripts/eval/script_check_report.py
- **หน้าที่:** นับความผิดปกติเชิงโครงสร้างของข้อความที่ตัวอ่านตอบในทุกท่อนของ `.chunks.json` (ไม่มีเฉลย)
- **หลักการทำงาน:** วน `<root>/*/*.chunks.json` เรียก `script_check.scan` ต่อท่อน นับตามชนิด (`KINDS`) ต่อเอกสาร พร้อมตัวอย่างโทเคน; บอกว่าเจอรูปผิดปกติกี่จุด ไม่ได้บอกว่าอ่านผิดกี่จุด ใช้ตัดสินว่าคุ้มกับการอ่านซ้ำหรือไม่
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `validation/script_check.py`; imported_by ไม่มี

## scripts/eval/summarize_extract.py
- **หน้าที่:** สรุปผล `extract` หลายโฟลเดอร์ (rules/llm/hybrid) เป็นตาราง Markdown เทียบกัน ไม่ต้องมีเฉลย
- **หลักการทำงาน:** `load` อ่านผลทั้งโฟลเดอร์, `stats` นับสถานะ ฟิลด์ขาด check ผ่าน/ไม่ผ่าน ค่าที่ไม่พบในข้อความ ฟิลด์ conflict ฟิลด์ที่มาจาก LLM ค่าที่ด่านปัดตก; `--detail` แสดงรายละเอียด; วัดแค่ความสอดคล้องภายใน ไม่ใช่ความถูกต้อง
- **อ้างอิง:** ตัวชี้วัดชุดเดียวกับตารางใน `docs/05-extraction.md` §5D
- **ความสัมพันธ์:** กราฟไม่แสดง import ภายในโปรเจกต์ (อ่านไฟล์ JSON ล้วน); imported_by ไม่มี
