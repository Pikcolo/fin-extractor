# ui/ (Flask review UI + Mongo + Redis/RQ)

## ภาพรวมกลุ่ม

`ui/` คือเว็บ Flask สำหรับ human-in-the-loop: นักบัญชีอัปโหลดเอกสาร, ระบบส่งต่อให้ OCR service ผ่าน `POST /api/v1/ocr/extract` ทางคิว (RQ ถ้ามี `REDIS_URL` ไม่มีก็ thread pool), แสดงผลสกัดเป็นฟอร์มที่ไฮไลต์ฟิลด์ที่ต้องตรวจ, แก้และอนุมัติลง ledger พร้อมบันทึก edit log ต่อฟิลด์เพื่อดูว่าระดับความมั่นใจเชื่อถือได้เพียงใด และส่งออก ledger เป็น `.xlsx` ได้
**สถานะ:** ส่วนนี้อยู่นอกขอบเขตบริการ OCR ตามที่ผู้ใช้ระบุ (เป็นต้นแบบ ไม่มีระบบล็อกอิน) รายละเอียดอยู่ที่ `docs/17-review-ui.md` และ `ui/README.md` ซึ่งระบุว่ายังไม่ได้ทดสอบกับ Mongo/Redis/docker compose จริง (เทสต์ใช้ mongomock/fakeredis)

```
เบราว์เซอร์ -> routes.py -> repo (Memory|Mongo) <- queueing.run_job <- RQ worker / thread pool
                  |                                      |
             review.py (view-model)               api_client -> FastAPI /api/v1/ocr/extract
             export.py (.xlsx)
```

หมายเหตุกราฟ import: กราฟอัตโนมัติรุ่นแรกไม่เห็น relative import แบบ `from . import x` จึงขาดความสัมพันธ์ภายใน `ui/app/` (เช่น `routes` ใช้ `review`, `queueing` ใช้ `api_client`) และบันทึกว่า `ui/app/review.py` ถูก `ocr_demo_app.py` ใช้ ซึ่งผิด (ดู 08-scripts.md) ความสัมพันธ์ด้านล่างอ่านจากโค้ดจริง และตรวจซ้ำด้วยการไล่ AST เมื่อ 2026-12-17 (ตรงกัน)

## ui/app/__init__.py
- **หน้าที่:** โรงงานแอป `create_app(config, repo, redis_conn)`
- **หลักการทำงาน:** โหลด config, ตั้ง `MAX_CONTENT_LENGTH` = (MAX_UPLOAD_MB+1) MB, สร้าง repo (`make_repo`), `queueing.set_runtime`, สร้าง `Dispatcher` (`QUEUE_SYNC` ใช้กับเทสต์), ลงทะเบียน blueprint `bp`
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (ใช้รูปแบบ application factory ของ Flask)
- **ความสัมพันธ์:** imports `config`, `repo`, `routes`, `queueing` (lazy ในฟังก์ชัน); imported_by `wsgi.py`, `tests/conftest.py`

## ui/app/config.py
- **หน้าที่:** โหลดค่า config จาก env พร้อม override ตรง ๆ
- **หลักการทำงาน:** `DEFAULTS` (API_URL, MONGO_URI/DB, REDIS_URL, UPLOAD_DIR, MAX_UPLOAD_MB, SECRET_KEY, API_TIMEOUT_S, STATS_MIN_N); `load_config` แปลงเลขเต็ม ตัด `/` ท้าย API_URL; `STATS_MIN_N` ว่าง = None (ตั้งใจไม่เดาเกณฑ์ ต้องมาจากข้อมูลที่วัดจริง)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import ไฟล์อื่นในโปรเจกต์; imported_by `__init__.py`, `queueing.py` (lazy)

## ui/app/api_client.py
- **หน้าที่:** เรียก FastAPI backend แบบ blocking (ได้ถึง ~120 วินาที) จึงเรียกจาก worker เท่านั้น
- **หลักการทำงาน:** `extract` ส่ง multipart ด้วย `httpx` ไป `/api/v1/ocr/extract`; แปลง timeout / เชื่อมต่อไม่ได้ / HTTP >= 400 / JSON เสีย / ไม่มี `status` เป็น `ApiError` ข้อความไทยที่เก็บลง `documents.error` ได้เลย; รับ `transport` ไว้ฉีด mock ในเทสต์
- **อ้างอิง:** สัญญา endpoint ตาม `docs/17-review-ui.md` และ API ใน `src/fin_extractor/api/app.py`; ไลบรารี httpx
- **ความสัมพันธ์:** imports httpx เท่านั้น; imported_by `queueing.py`

## ui/app/queueing.py
- **หน้าที่:** คิวงาน OCR: มี `REDIS_URL` ใช้ RQ ไม่มีใช้ `ThreadPoolExecutor(max_workers=2)`
- **หลักการทำงาน:** `run_job` ตั้ง status running, เรียก `api_client.extract`, ถ้า done เก็บ `results` และลบไฟล์อัปโหลด (ข้อมูลการเงิน) ถ้าล้มเหลวเป็น failed และเก็บไฟล์ไว้ให้ลองใหม่; ห้ามโยน exception ออก; `process_document` เป็น entry point ให้ RQ import ได้; `Dispatcher.enqueue` เลือก RQ queue `ocr` (timeout = API_TIMEOUT_S+60) หรือ thread pool; `_get_runtime` สร้าง repo/config จาก env ให้ worker คนละโปรเซส
- **อ้างอิง:** ไลบรารี RQ (python-rq) และ `docs/17-review-ui.md` ไม่มีงานวิจัย
- **ความสัมพันธ์:** imports `api_client`, `config`, `repo`; imported_by `__init__.py`, `worker.py`

## ui/app/repo.py
- **หน้าที่:** ที่เก็บข้อมูล interface เดียวสองตัวเลือก: `MongoRepo` (จริง) และ `MemoryRepo` (dev/เทสต์)
- **หลักการทำงาน:** `Repo` (ABC) กำหนดเมธอดของ documents / ledger / edits; เวลาเก็บเป็น ISO string UTC (`now_iso`) ให้สองตัวทำงานเหมือนกัน; `mark_approved` เป็น atomic (Mongo: `update_one` ด้วย filter `approved != True` ใน op เดียว, Memory: lock) กัน approve ซ้ำ; `make_repo` เลือกตาม `MONGO_URI`
- **อ้างอิง:** ไลบรารี pymongo/mongomock; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports ไลบรารีมาตรฐาน + pymongo (lazy); imported_by `__init__.py`, `queueing.py`, `routes.py` (`now_iso`)

## ui/app/review.py
- **หน้าที่:** view-model ล้วน (ไม่แตะ Flask/DB): สร้างฟอร์มรีวิว สีความมั่นใจ ตรวจและเทียบค่าตอน approve และสถิติการแก้
- **หลักการทำงาน:** `field_state` เลือกสีที่ "เข้มงวดกว่า" ระหว่าง `review.level` กับ `decision.confidence` (ไม่ลดระดับที่อีกฝั่งเตือน ผลเก่าไม่มี decision ใช้ review อย่างเดียว) และกำหนด `attention` เมื่อ `needs_review`/conflict/missing; `explain_signals` แปลงสัญญาณ decision engine (`field_rules`, `cross_rules`, `rule_llm`, `ocr_agree`) เป็นข้อความไทย + tone; `build_page`/`build_pages` จัดฟิลด์ตาม `SECTIONS` เรียงฟิลด์ที่ต้องตรวจขึ้นก่อน; `parse_form`, `validate_value`/`validate_page` (tax_id 13 หลัก วันที่ ISO ตัวเงินเป็นเลข ฟิลด์ missing ว่างได้เมื่อติ๊ก "ไม่มีในเอกสาร"), `normalize`; `build_diff` สร้างแถว edit log ทุกฟิลด์ (original/final/edited/confidence/review_level/needs_attention) รวมแถวสินค้าที่ถูกลบ; `final_values`; `edit_stats` นับอัตราแก้ต่อระดับ (`low_data` เมื่อ n < `min_n`); `apply_form` คืนค่าที่กรอกเมื่อ validate ไม่ผ่าน
- **อ้างอิง:** `docs/16-decision-engine.md` (ที่มาของ decision/signals) และ `docs/17-review-ui.md`; แนวคิดวัดว่าสีเชื่อถือได้เป็นของโครงงาน ไม่มีแหล่งภายนอก
- **ความสัมพันธ์:** ไม่ import ไฟล์อื่นของโปรเจกต์ (อ่านเฉพาะรูปแบบ JSON ผลลัพธ์จาก API); imported_by `routes.py`, `export.py`

## ui/app/routes.py
- **หน้าที่:** blueprint `ui` ทุกหน้าและ endpoint ของเว็บ
- **หลักการทำงาน:** `/` (รายการเอกสาร + `attention_count`), `/how-it-works`, `POST /upload` (ตรวจนามสกุลใน `ALLOWED_EXT` ขนาด ไฟล์ว่าง บันทึกด้วย uuid สร้าง document status queued แล้ว `dispatcher.enqueue`), `/documents/<id>` (progress / ฟอร์มรีวิว / redirect ไป ledger ถ้าอนุมัติแล้ว), `/documents/<id>/status` (JSON ให้หน้าโพล), `/retry`, `POST /approve` (ตรวจชื่อผู้อนุมัติ + validate ทุกหน้า, `mark_approved` atomic, เขียน ledger และ edits), `/ledger`, `/ledger.xlsx`, `/ledger/<id>`, `/ledger/<id>/export.xlsx`, `/stats`, `/health`; ผู้ใช้มาจาก header `X-User` หรือช่องฟอร์ม (ไม่มี auth)
- **อ้างอิง:** Flask/Werkzeug; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports `review`, `export`, `repo` (`now_iso`); ใช้ `current_app.repo`/`dispatcher`; imported_by `__init__.py`

## ui/app/export.py
- **หน้าที่:** ส่งออก ledger เป็น `.xlsx` (ล้วน ไม่แตะ Flask/DB)
- **หลักการทำงาน:** `build_workbook` สร้างสองชีต "เอกสาร" (หนึ่งแถวต่อหน้าที่อนุมัติ คอลัมน์ตาม `_columns`) และ "สินค้า" (หนึ่งแถวต่อรายการ); `_cell_value` เก็บเงิน/จำนวนเป็นเลขจริง (รูปแบบ `#,##0.00`) ส่วนเลขภาษี/รหัส/เลขที่เป็นข้อความ (กันเลข 0 นำหน้าหาย) และตั้ง `data_type="s"` กันข้อความขึ้นต้น `= + - @` ถูกตีเป็นสูตร; freeze แถวหัว
- **อ้างอิง:** ไลบรารี openpyxl; `docs/17-review-ui.md`
- **ความสัมพันธ์:** imports `review` + openpyxl; imported_by `routes.py`

## ui/worker.py
- **หน้าที่:** entry point ของ RQ worker ใน container Linux (RQ ใช้ `fork` ไม่ทำงานบน Windows)
- **หลักการทำงาน:** `_get_runtime()` สร้าง repo/config จาก env, ต่อ Redis จาก `REDIS_URL`, รัน `Worker([Queue("ocr")])`
- **อ้างอิง:** ไลบรารี RQ; ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** imports `app.queueing`; imported_by ไม่มี · docker-compose.yml service `worker` (`build: ./ui`, `command: python worker.py`) เป็นผู้รัน

## ui/wsgi.py
- **หน้าที่:** WSGI entry สำหรับ gunicorn/flask: `app = create_app()`
- **หลักการทำงาน:** สามบรรทัด ใช้ใน `ui/Dockerfile` (`gunicorn wsgi:app`)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** imports `app.create_app`; imported_by ไม่มี

## ui/dev/fake_backend.py
- **หน้าที่:** backend ปลอมสำหรับลอง UI โดยไม่มี OCR
- **หลักการทำงาน:** Flask เล็กตอบ `POST /api/v1/ocr/extract` และ `/health`; เลือก fixture ตามชื่อไฟล์ที่อัปโหลด (`ui/tests/fixtures/<ชื่อ>.json`, ไม่รู้จักใช้ `conflict.json`); ถ้าชื่อตรงกับผลจริงใน `data/06_decide/finance_doc_scan/` จะตอบผลจริงนั้นแทน; หน่วงเวลา 1-3 วินาทีให้เห็นหน้า progress
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่ import ไฟล์ในโปรเจกต์ (อ่านไฟล์ fixture/ผลใน data); imported_by ไม่มี

## ui/app/templates/*.html
- **หน้าที่:** เทมเพลต Jinja ของเว็บ (README ระบุว่าใช้ Tailwind ผ่าน CDN ต้องมีอินเทอร์เน็ตจึงเห็นสไตล์)
- **หลักการทำงาน:** `base.html` (โครงหน้า), `_ui.html` (ไอคอน SVG ไม่ใช้ emoji + ป้ายความมั่นใจแบบไอคอนประกอบข้อความ ไม่พึ่งสีอย่างเดียว), `index.html` (อัปโหลด + ตารางเอกสาร), `progress.html` (สถานะ/ข้อผิดพลาด/ลองใหม่ + โพล `/documents/<id>/status` ด้วย `setInterval`), `review.html` (ฟอร์มรีวิว ปุ่ม "ใช้ค่าที่แนะนำ" เติมเฉพาะช่อง ไม่ apply เอง), `ledger.html`, `ledger_detail.html` (อ่านอย่างเดียว), `stats.html` (อัตราแก้ต่อระดับ), `how.html` (อธิบาย flow และที่มาของระดับความมั่นใจ)
- **อ้างอิง:** `how.html` เนื้อหาตรงกับ `docs/16-decision-engine.md` (ตาม docstring ของ route `how`); Tailwind CSS เป็นไลบรารีภายนอก
- **ความสัมพันธ์:** ถูก render โดย `routes.py` (`render_template`); รับตัวแปรจาก `review.build_pages`/`edit_stats`

## ui/Dockerfile, ui/requirements.txt, ui/README.md
- **หน้าที่:** ไฟล์สนับสนุนการ deploy/เอกสารของ UI (ไม่ใช่ `.py`)
- **หลักการทำงาน:** Dockerfile ใช้ `python:3.12-slim` ติดตั้ง requirements + gunicorn รัน `wsgi:app` พอร์ต 5000; requirements: flask openpyxl pymongo redis rq httpx pytest mongomock fakeredis; README บอกวิธีรัน env flow และข้อจำกัด
- **อ้างอิง:** `ui/README.md`, `docs/17-review-ui.md` (README ชี้ `docs/18` เรื่อง `docker compose --profile ocr up` และ `API_URL=http://api:8000`)
- **ความสัมพันธ์:** docker-compose.yml ที่รากโปรเจกต์ build `./ui` สำหรับ service `ui` และ `worker` (service `worker` รัน `python worker.py`) ดู 07-api-deployment.md

## ui/tests/ (เทสต์และ fixture)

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
