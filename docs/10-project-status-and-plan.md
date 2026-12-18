# สถานะเทียบกับขอบเขตงาน และแผนต่อ

> เขียน 2026-11-20 เทียบโค้ดใน repo กับขอบเขตงาน 5 เฟสของหัวข้อ "Microservice-Based Intelligent OCR for Unstructured Financial Document Extraction"
> และไอเดีย pipeline (สแกน → preprocess → Gemini → decision engine → คน/Excel) ตัวเลขทุกตัวมาจากผลวัดในเอกสารที่อ้าง พร้อมวันที่วัดเดิม
> **อัปเดต 2026-11-26:** เก็บกวาดโค้ด: ลบ OXR, สคริปต์วัดแบบอ่านทั้งหน้า (`scripts/eval/benchmark.py`, `scripts/ocr/benchmark_cer.py` ฯลฯ), คำสั่ง `ocr` และตัวโหลดผลรุ่นเก่า (schema 2.x/3.x) ของที่ลบอยู่ในประวัติ git ถึง commit f6cc6eb · เลิกตั้งค่าผัง regions ตามชื่อไฟล์ (`doc_types.yaml`, template 50 ทวิ) ทุกเอกสารแบ่งแบบเดียวกัน: 50 ทวิดีขึ้น 3 ใบ แย่ลง 1 ใบ (1311) ดู [03-regions](03-regions.md) · check ใหม่ `amount_in_words` (จำนวนเงินตัวอักษร = ตัวเลข) `income_rows_sum` (50 ทวิ: แถวรวม = ผลรวมแถวรายการ) · เลขภาษีไม่นับเป็นยืนยันแล้ว (checksum ไม่บอกว่าเป็นของฝ่ายไหน) · `scripts/eval/edit_rates.py` อัตราการถูกแก้ต่อระดับจาก edits.json · decision model (OpenThai-SystemOne) ทดลองแล้วพักไว้บน branch exp/decision-engine (สรุปแผนอยู่ใน [08](08-decision-engine.md))
> **อัปเดต 2026-12-08:** เพิ่มกรอบเลขช่องตัวเลข (เลขภาษีจากกล่อง) ในเฟส 2 · ชั้นตรวจความครบนับยอดเงินซ้ำเป็นจำนวนครั้ง · กรอบเลขหาด้วย contour ไม่มีตัวเลื่อนปรับค่า (`min_cells` 8) ผูกกรอบเลขกับฝ่ายตามโปรไฟล์ (`comb_parties`) · สคริปต์รายงานหลักฐานรายฟิลด์ `scripts/eval/field_evidence_report.py` (ไม่มีเฉลย) · รวม/ย้ายเอกสาร draft: 07 และ 12 เป็นเอกสารถาวร, 08+09+11 รวมเป็น [08](08-decision-engine.md), แผนกรอบเลขรวมเข้า [03-regions](03-regions.md)
> **อัปเดต 2026-12-17 (ตรวจกับโค้ดบน branch `feature/decision-engine-ui`):** FastAPI service (เฟส 3), async + webhook (เฟส 1), decision engine แบบกฎ ([16](16-decision-engine.md)), หน้า review ของนักบัญชีพร้อม ledger และ export .xlsx (เฟส 4, [17](17-review-ui.md)), Dockerfile + compose และเครื่องมือ CER/latency (เฟส 5) ทำแล้ว **บน branch นี้เท่านั้น** (`main` ยังไม่มี `api/`, `ui/`, `decision/`) · กรอบเลขอ่านใน flow หลักของ `sections` แล้ว (commit `e23ce44`) จึงเกิดใน service ด้วย · เทสต์: 758 ผ่าน 1 ข้าม (`tests/`) + 57 ผ่าน (`ui/tests`)
> **ยังไม่มี ground truth ของสแกนจริง** (`data/etc/groundtruth/finance_doc_scan/` มีแค่ป้ายชนิดเอกสาร `doc_types.json` ที่ผู้ใช้ระบุ 2026-11-26 ไม่มีเฉลยรายฟิลด์) ตัวเลขผลบนสแกนจริงจึงวัด "ความครบ" (ฟิลด์ที่ขาด สถานะ) ไม่ใช่ "ความถูก"

## 1. สรุปสั้น

- **ทำไปแล้วลึกที่สุดคือเฟส 2** (preprocess, OCR, สกัด, ตรวจ) ซึ่งเป็นแกนของโปรเจกต์ มีผลวัดประกอบทุกการตัดสินใจ
- **Data contract (เฟส 1) มีแล้ว** เป็น JSON Schema 4.2 ที่สร้างจาก Pydantic (`schemas/invoice.schema.json`) มี endpoint แบบรอผล และแบบ async (202 + polling/webhook)
- **เฟส 3 ทำแล้ว:** FastAPI service ทำงานทีละงาน, runner เรียก `sections` เป็น subprocess (timeout 120 วินาที), จำกัดไฟล์ 10 MB และ PDF ไม่เกิน 1 หน้า, TTL 30 นาที พร้อมตัวกวาด, สกัดแบบ hybrid ยังไม่ทำ RQ/Redis ฝั่ง API (ผู้ใช้เลือกเลื่อน) ดู [15](15-system-flow.md) และ [14](14-fastapi-tdd-plan.md)
- **เฟส 4 ทำบางส่วน:** หน้า review (Flask + Mongo + Redis/RQ) มีไฮไลต์จาก decision engine, อนุมัติลง ledger, บันทึกการแก้ (edit log), export .xlsx และหน้าสถิติอัตราการถูกแก้ ยังไม่เชื่อมระบบบัญชีจริงและไม่มี auth
- **เฟส 5 ทำบางส่วน:** Dockerfile + compose มีแล้วแต่ **ยังไม่เคย build/up จริง** · เครื่องมือ CER, latency และ field accuracy มีแล้ว แต่ยังไม่มีเฉลยให้วัด
- **ลำดับที่แนะนำ:** กรอก ground truth ก่อน แล้วใช้มันปรับ preprocess → OCR → post-process ทีละตัวแปร

## 2. เทียบกับขอบเขตงาน 5 เฟส

### เฟส 1: สถาปัตยกรรมและการไหลของข้อมูล

| หัวข้อ | สถานะ | อยู่ที่ไหน / หมายเหตุ |
|---|---|---|
| Data contract (JSON Schema) | **ทำแล้ว** | `schemas/invoice.schema.json` สร้างจาก `src/fin_extractor/schema.py` (schema 4.2: แกนกลาง + `document_fields` ประจำชนิด + `remark` + `review` รายช่อง (+ `independent` ตั้งแต่ 4.1) + `decision` ไม่บังคับ ตั้งแต่ 4.2) |
| ช่อง `confidence_score` | **ทำแล้วในรูปอื่น** | ไม่ใช้คะแนนตัวเลขตัวเดียว ใช้ `review` รายช่อง (`verified` / `unverified` / `conflict` / `missing` / `not_applicable`) + `status` ของใบ และ `decision.fields[*].confidence` (`high` / `medium` / `low`) จาก decision engine แบบกฎ ([16](16-decision-engine.md)) เหตุผลใน [06](06-design-and-roadmap.md) หัวข้อ 4.3 |
| Sync REST / Async task + webhook/polling | **ทำแล้ว** (branch นี้) | `POST /api/v1/ocr/extract` รอจนงานจบ ตอบ 200 + `TaskStatus` · `POST /api/v1/ocr/tasks` ตอบ 202 + `task_id` ทันที ถามผลด้วย `GET /api/v1/ocr/tasks/{task_id}` หรือขอ webhook ด้วย `callback_url` (ต้องมีโฮสต์ใน `api.webhook.allowed_hosts` ค่าตั้งต้นว่าง = ปิด และต้องตั้ง env `WEBHOOK_SECRET` เซ็น HMAC ส่งครั้งเดียวไม่ลองซ้ำ) ดู [18](18-roadmap-gap-plan.md) งาน A |

### เฟส 2: Core OCR & Extraction Engine

| หัวข้อ | สถานะ | ผลวัด / หมายเหตุ |
|---|---|---|
| Preprocess: deskew / rotate | **ทำแล้ว ใช้อยู่** | หมุนด้วยตัวจำแนกทิศของ Paddle (แยก 90° กับ 270° ได้), deskew [02](02-preprocessing.md) |
| Preprocess: denoise / binarize / CLAHE | **ทำแล้ว ปิดไว้** | วัดแล้วไม่ช่วย binarize ทำให้อ่านเลขภาษีได้น้อยลง ([02](02-preprocessing.md) หัวข้อ 2.6–2.8) ค่าตั้งต้น `preprocessing.binarize: none` |
| แบ่งหน้าเป็นส่วนก่อน OCR | **ทำแล้ว** (เกินขอบเขต) | **ค่าตั้งต้นเป็นผัง regions ตั้งแต่ 2026-11-24** ([03-regions](03-regions.md): กรอบชิดข้อความ ตารางตามเส้น ระบาย QR/บาร์โค้ด ท่อนที่ไม่มีข้อความไม่ส่ง OCR) ผู้ใช้เลือกหลังดูภาพ ทั้งที่ผลวัดเดิมขาดฟิลด์ 20 เทียบผัง section 14 (ไม่มีเฉลย ต้องวัดซ้ำ) ผัง section แบบเดิมยังใช้ได้ด้วย `--layout sections` ([03-sections](03-sections.md)) |
| OCR engine | **ทำแล้ว 5 ตัว** | `--engine openthai` (OpenThai 2.0 ค่าตั้งต้น), `openthai21` (2.1 Markdown ≈ 2.0 บน 18 ใบ), `openthai-text` (2.1 Text บน CPU ไม่มีตาราง ลายมือแย่ ใช้เป็นตัวอ่านเสริมของชั้นตรวจความครบและตัวอ่านกรอบเลข), `typhoon`, `paddle` · OXR ลองแล้วอ่านไทยไม่ได้ ลบออก 2026-11-26 ผลเทียบ [04-openthai-ocr](04-openthai-ocr.md) หัวข้อ 6 |
| Regex เลขภาษี / วันที่ / ยอดเงิน | **ทำแล้ว** | `extraction/` + โปรไฟล์ชนิดเอกสาร ([05-extraction](05-extraction.md)) |
| กรอบเลขช่องตัวเลข (เลขภาษี 13 ช่องเป็นกล่อง) | **ทำแล้ว อยู่ใน flow หลัก** | หาด้วย contour (`sections/regions/comb_contour.py`) อ่านบน CPU ด้วยตัวอ่านบรรทัด OpenThai 2.1 เติม tax_id ที่ว่าง/ไม่ผ่าน checksum ตั้งแต่ commit `e23ce44` (2026-12-16) ขั้น ocr ของ `sections` อ่านกรอบเลขและเก็บ `<ไฟล์>_p1.combs.json` (`sections/combs.py`) ขั้น extract อ่านไปเติมฟิลด์ จึงทำงานใน service ด้วย และเป็นแหล่งของสัญญาณ `ocr_agree` ของ decision engine · ปิดได้ด้วย `combs.mode: off` · วัดจริงแค่ 1307/1321/1323 ก่อนต่อเข้า flow หลัก ยังไม่ได้วัดบน 18 ใบหลังต่อ ([05](05-extraction.md) หัวข้อ "เลขภาษีจากกรอบเลขช่องตัวเลข") · ภาพ debug/manifest ของกรอบเลขใน `run_page` ยังไม่ทำ (G1) |
| Cross-check ตัวเลข | **ทำแล้ว** | checksum เลขภาษี, ผลรวมรายการ, ส่วนลด, ก่อน VAT + VAT = รวม, อัตรา VAT, ช่วงวันที่, จำนวนเงินตัวอักษร, ผลรวมแถว 50 ทวิ ([05-validation-output](05-validation-output.md)) |
| LLM ช่วยสกัด | **ทำแล้ว** CLI ปิดเป็นค่าตั้งต้น · service เปิด hybrid | `sections --llm` / `extract --llm` (`off` / `on` / `auto` / `hybrid`) ค่าตั้งต้น `off` ใช้ Ollama ในเครื่อง (`qwen2.5:3b`) · service ใช้ `api.extractor: hybrid` (ผู้ใช้เลือก 2026-12-12) Ollama ล่ม = ตกกลับเป็นผล rules และ `engine` ลงท้าย `+llm-failed:<โมเดล>` · วัดบนผัง regions 2026-11-26: winner แต่งค่า 33 ค่า (หลังเลิก template) · hybrid auto 5 → 6 (failed เท่า rules: 1311, 1312) ไม่มีค่าที่ไม่อยู่ในข้อความ ([05-extraction](05-extraction.md) §5D) rules ยังนำ |
| Decision engine | **ทำแล้ว** (branch นี้ แบบกฎ ไม่ใช่โมเดล) | `decision/` confidence `high`/`medium`/`low` รายฟิลด์ + signals + `suggested_value` จากหลักฐานที่มี ไม่ OCR ใหม่ · `decision.mode: shadow` เป็นค่าตั้งต้น (ไม่เปลี่ยน `status`) `enabled` = ทำให้ `status` เข้มขึ้นได้อย่างเดียว · `fin-extractor decide` รันซ้ำบนผลที่เก็บไว้ ([16](16-decision-engine.md)) · decision model (SystemOne/Jev/Laya) ยังพักไว้ ([08](08-decision-engine.md)) |

### เฟส 3: FastAPI Microservice — **ทำแล้ว** (branch นี้)

| หัวข้อ | สถานะ / หมายเหตุ |
|---|---|
| Endpoint | `GET /health` · `POST /api/v1/ocr/extract` (service จริงรอจนจบ ตอบ 200 + `TaskStatus`) · `POST /api/v1/ocr/tasks` (202 + `task_id`, `callback_url` ไม่บังคับ) · `GET /api/v1/ocr/tasks/{task_id}` (404 ถ้าไม่พบ) · response model `ExtractionResult` แสดงใน Swagger |
| คิวและ runner | ทำทีละงานในโปรเซส · runner เรียก `python -m fin_extractor sections` เป็น subprocess ต่องาน (timeout `api.timeout_s` = 120 วินาที ฆ่าทั้ง process tree ด้วย `psutil`) · ลบข้อมูลของงานใต้ `data/` เมื่อจบ |
| ขีดจำกัด | ไฟล์ ≤ `api.max_upload_mb` = 10 MB (413) · PDF ≤ `api.max_pages` = 1 หน้า (422, ผู้ใช้เลือก 2026-12-16) · TTL `api.ttl_seconds` = 1800 วินาที พร้อมตัวกวาด · `duration_s` ใน `TaskStatus` เมื่องานจบ |
| เริ่ม service | `python -m fin_extractor.api [--port N] [--config PATH]` ผูก `127.0.0.1` เป็นค่าตั้งต้น ตั้ง env `FIN_API_HOST` เป็น IP อื่นได้ (container ใช้ `0.0.0.0`) ค่าไม่ใช่ IP = หยุด |
| ผลรันจริง | integration test บน `BITKUB-001.jpg` (`FIN_API_INTEGRATION=1`) ได้ `done` ใน ~52 วินาที (บันทึก 2026-12-12 ใน [14](14-fastapi-tdd-plan.md) ไม่ได้รันซ้ำ) |
| ยังไม่ทำ | RQ + Redis ฝั่ง API (สถานะงานอยู่ในหน่วยความจำ restart แล้วหาย ผู้ใช้เลือกเลื่อน) · auth |

### เฟส 4: เชื่อมระบบบัญชี + Human-in-the-loop — **ทำบางส่วน** (branch นี้)

- ระดับหลักฐานรายช่อง (`review` ใน schema 4.x เดิมชื่อ `field_evidence`) และ `decision` สำหรับไฮไลต์มีแล้ว
- **หน้า review (`ui/`, [17](17-review-ui.md)):** Flask + MongoDB + Redis/RQ worker เรียก `POST /api/v1/ocr/extract` · route หลัก: `/` (อัปโหลด/รายการ), `/upload`, `/documents/<id>` (ตรวจ/แก้), `/documents/<id>/approve`, `/documents/<id>/retry`, `/ledger`, `/ledger/<id>`, `/ledger.xlsx` และ `/ledger/<id>/export.xlsx` (export Excel), `/stats` (อัตราการถูกแก้ต่อฟิลด์จาก edit log), `/how-it-works`
- บันทึกการแก้ของนักบัญชีเก็บใน Mongo (`edits`) เป็นรูปแบบเริ่มต้นของ ReviewRecord · หน้า demo ในเครื่อง (`scripts/demo/`) ยังบันทึก `corrected.json` + `edits.json` ได้เหมือนเดิม ([00-setup-and-usage](00-setup-and-usage.md))
- **ยังไม่ทำ:** เชื่อมระบบบัญชีจริง, auth ของ UI (compose เปิดพอร์ตเฉพาะ `127.0.0.1`)
- เครื่องมือกรอก ground truth (`scripts/eval/groundtruth_app.py`) ยังใช้เป็นเครื่องมือแยก

### เฟส 5: Deployment, Testing, Documentation

| หัวข้อ | สถานะ |
|---|---|
| Dockerfile / docker-compose | **มีไฟล์แล้ว ยังไม่เคย build/up จริง** `Dockerfile` (Python 3.13, torch 2.11.0 cu128, `paddlepaddle` รุ่น CPU, extra `openthai,api,paddle` + `onnxruntime` `pyclipper`) · `docker-compose.yml`: ชุด UI (`ui`, `worker`, `mongo`, `redis`) ไม่ต้องมี GPU · profile `ocr` เพิ่ม `api` (GPU) + `ollama` · override `configs/docker.yaml` · Paddle กับ torch ใช้ cuDNN คนละรุ่น อยู่ใน process เดียวกันไม่ได้ (แก้ด้วยการแยก process และใช้ Paddle รุ่น CPU ใน image) |
| CER | **มีเครื่องมือ ไม่มีเฉลย** `fin_extractor.evaluation.cer` (Levenshtein ระดับตัวอักษร) + `scripts/eval/evaluate_report.py --cer-ref --cer-hyp` · ยังไม่มีข้อความเฉลยระดับส่วน (A3) |
| Field-level accuracy | **มีเครื่องมือ รอข้อมูล** `scripts/eval/groundtruth_app.py` + `score_groundtruth.py` + `evaluate_report.py` |
| Latency | **มีเครื่องมือ** `TaskStatus.duration_s` + `evaluation.latency_summary` (n, mean, p50, p95 แบบ nearest-rank) · ตัวเลขที่วัดไว้เดิม: OCR รายส่วน 18 ใบ OpenThai 3.4–3.8 นาที (โหมด regions, VRAM 1.4 GB), Typhoon 8.1 นาที (ผัง section) ยังไม่มีชุดตัวเลขต่อหน้าแบบเป็นระบบ |
| Unit tests | **ทำแล้ว** 758 ผ่าน 1 ข้าม (integration ที่ต้องเปิดด้วย env) ใน `tests/` และ 57 ผ่านใน `ui/tests` (รันด้วย `.venv` 2026-12-17) |
| เอกสาร | **ทำแล้ว** `docs/` เรียงตามขั้น + `docs/code/` อธิบายรายไฟล์ · Swagger UI ของ FastAPI ที่ `/docs` |

## 3. ไอเดีย pipeline: ความเห็นทีละข้อ

| ข้อ | ไอเดีย | ความเห็นของผู้เสนอ (`-->`) | สิ่งที่ทำแล้ว | ความเห็น |
|---|---|---|---|---|
| 1 | Invoice ไฟล์ใดก็ได้ | ส่วนใหญ่เป็นภาพสแกน | รับ PDF/JPG/PNG render PDF ที่ 300 dpi ([01](01-input.md)) service รับ PDF ไม่เกิน 1 หน้า | ตรงกับข้อมูลจริง: 18 ใบเป็นภาพสแกนใน PDF ไม่มี text layer ควรเพิ่มทางลัดภายหลัง: PDF ที่มี text layer ดึงข้อความได้ตรง ไม่ต้อง OCR |
| 2 | preprocess ด้วย Python (greyscale) ก่อนเข้า LLM | ไม่แน่ใจว่าทำไมต้องเข้า LLM อาจสลับลำดับตอน OCR | preprocess → **OCR** → สกัด เป็นลำดับที่ใช้อยู่ ภาพทั้งหน้าคงสี ภาพรายส่วนที่ส่ง OCR เป็นเทา (`luma`) | ความเห็นของผู้เสนอถูก: ภาพควรเข้า **OCR** ไม่ใช่ LLM ส่วน LLM (ถ้าใช้) รับข้อความหลัง OCR greyscale เป็นตัวเลือกที่วัดแล้วดีที่สุดกับ OpenThai (ฟิลด์ขาด luma 14 · flat 16 · bin 28) แต่ทั้งหน้าคงสีไว้เพราะตัวอ่านภาพอ่านภาพสีได้ดีกว่า |
| 3 | Gemini 1.5 Flash API ขอ raw JSON | ไม่แน่ใจ ใช้โมเดล OCR แทนจะไม่เสีย cost | ใช้ OpenThai / Typhoon ในเครื่องแทน ไม่มี cost ต่อหน้า ข้อมูลไม่ออกนอกเครื่อง | เห็นด้วยกับผู้เสนอ เหตุผลหลักไม่ใช่แค่ราคา: ส่งเอกสารการเงินขึ้น cloud ต้องมีนโยบายข้อมูลอนุญาตก่อน และการขอ JSON ตรงจากโมเดลเคยวัดแล้วได้ฟิลด์ถูก 28.6% เทียบกับ 92.9% เมื่ออ่านเป็นข้อความแล้วสกัดแยก ([04](04-ocr.md)) รุ่น 1.5 เป็นรุ่นเก่า ควรเช็คว่ายังเปิดให้ใช้ไหม ถ้าจะเทียบกับ cloud ให้ใช้เป็น baseline บนชุดสังเคราะห์เท่านั้น |
| 4 | Decision engine ด้วย Jev API | อาจเทียบกับ Laya เพราะไม่เสีย cost | ทำ decision engine **แบบกฎ** แล้ว ([16](16-decision-engine.md)) · decision model (Jev/Laya/SystemOne) พักไว้ ([08](08-decision-engine.md)) | decision model ใช้ได้เป็นสัญญาณเสริมหลังขั้นสกัด ไม่ใช่ตัวตัดสินว่าค่าถูก (มันไม่เห็นภาพ) Jev เป็น cloud ใช้กับสแกนจริงไม่ได้ถ้าห้ามข้อมูลออก Laya รันในเครื่องได้แต่ยังไม่มีหลักฐานภาษาไทย งานที่คุ้มสุดคือแนะนำรหัสบัญชีและจัดคิวตรวจ ไม่ควรทำก่อนมี ground truth |
| 5 | Human flag หรือ auto-populate ลง Excel | เป็นประเด็นที่น่าคิด | `review` + `decision` + `status` ไฮไลต์ในหน้า review นักบัญชีอนุมัติก่อนลง ledger แล้ว export .xlsx ([17](17-review-ui.md)) | ทำตามลำดับนี้แล้ว: คนตรวจก่อนเข้าบัญชีเสมอ ไม่ auto-populate ลงบัญชีโดยไม่มีคนยืนยัน ผลวัดเดิม: rules บนผัง regions ได้ `ready` 5 จาก 18 ใบ ([05-extraction](05-extraction.md) §5D, 2026-11-26) ซึ่งแปลว่าตัวเลขสอดคล้องกันเอง ไม่ได้แปลว่าถูก |

## 4. ความเห็นภาพรวม

1. **โปรเจกต์ทำได้และน่าสนใจ** จุดที่ต่างจากงานทั่วไปคือ (ก) ภาษาไทยในเอกสารสแกนจริง (ข) เอกสารไม่มี pattern ตายตัว (ค) ข้อมูลห้ามออกนอกเครื่อง ทั้งสามข้อทำให้ "ส่งเข้า cloud LLM แล้วจบ" ใช้ไม่ได้ และเป็นเนื้อหาที่ดีสำหรับเล่มรายงาน
2. **คุณภาพถูกกำหนดที่ OCR มากที่สุด** ผลวัดที่ผ่านมาชี้ว่าใบที่พลาดส่วนใหญ่ไม่ได้พลาดที่ preprocess ([02](02-preprocessing.md) "ความล้มเหลวส่วนใหญ่ไม่ได้มาจาก preprocess") แต่พลาดที่ตัวอ่านหรือที่ rules จับคู่ป้ายกับค่าไม่ได้ (เช่น 1306 กล่องยอดรวม, 1323 บาทกับสตางค์แยกเป็นสองช่องตาราง)
3. **ตัววัดปัจจุบันยังไม่พอตัดสินใจ** "ฟิลด์ที่ขาด" บอกว่าครบ ไม่บอกว่าถูก ทุกการตัดสินใจต่อจากนี้ควรใช้ field accuracy จาก ground truth
4. **GPU เป็นข้อจำกัดหลักของ service** ตัวอ่านใช้ GPU และ Paddle/torch อยู่ process เดียวกันไม่ได้ service ปัจจุบันจึงทำทีละงานและแยก subprocess ต่องาน (โหลดโมเดลใหม่ทุกงาน)

## 5. แผนต่อ (เน้น preprocess → OCR → post-process)

กติกาทุกขั้น: เปลี่ยนทีละตัวแปร วัดด้วย field accuracy บนชุดเดิม ตัวเลขคงที่ทุกตัวต้องมีที่มาหรือผลวัด ข้อมูลสแกนไม่ออกนอกเครื่อง

### A. วางฐานการวัด (ทำก่อนทุกอย่าง)

| # | งาน | เสร็จเมื่อ | สถานะ 2026-12-17 |
|---|---|---|---|
| A1 | กรอก ground truth 18 ใบด้วย `scripts/eval/groundtruth_app.py` | ทุกใบสถานะ "เสร็จ" | ยังไม่ทำ (มีแค่ป้ายชนิดเอกสาร) |
| A2 | Baseline: `score_groundtruth.py --by-field` (หรือ `evaluate_report.py`) กับทุกชุดผลที่มี (OpenThai/Typhoon/Paddle × luma/regions) | ตาราง accuracy รายช่องต่อชุด บันทึกใน docs | รอ A1 |
| A3 | ข้อความเฉลยระดับ section ของบางใบ (เลือกช่องยาก: ลายมือ ตาราง) เพื่อวัด CER ของ OCR แยกจากการสกัด | แยกได้ว่าผิดเพราะอ่านหรือเพราะสกัด | เครื่องมือ CER มีแล้ว ยังไม่มีเฉลย |
| A4 | หาเอกสารเพิ่ม (ถ้าทำได้) โดยเฉพาะชนิดที่มีน้อย 18 ใบน้อยเกินจะสรุปรายชนิด | ชุดทดสอบใหญ่ขึ้น | ยังไม่ทำ |

### B. Preprocess (วัดด้วย A)

| # | การทดลอง | เหตุผล |
|---|---|---|
| B1 | ลบเส้นสกปรกจากเครื่องสแกน (`preprocessing.remove_streaks` ปิดอยู่ใน config) | เจอใน 1320/1322 มีโค้ดแล้ว ยังไม่ได้วัดผลต่อ OCR |
| B2 | ความละเอียดภาพที่ส่ง OCR (ขยายภาพ section เล็ก / ย่อภาพใหญ่) | ภาพรายส่วนตอนนี้ตัดที่ 300 dpi ไม่เคยวัดว่าขนาดไหนดีสุดกับ OpenThai |
| B3 | `color` เทียบ `luma` เทียบ `flat` สำหรับใบพื้นสี/ลายน้ำ (1308/1309/1317–1319) | `color` ยังไม่เคยวัด `flat` อาจช่วยเฉพาะใบพื้นสี |
| B4 | ผัง section เทียบ regions ด้วย field accuracy (เดิมเทียบแค่ฟิลด์ที่ขาด 14 กับ 20) | **ตัดสินแล้ว** regions เป็นค่าตั้งต้นตั้งแต่ 2026-11-24 (ผู้ใช้เลือกหลังดูภาพ) ยังควรวัดซ้ำด้วย field accuracy |
| B5 | ตัวตรวจทิศล้ม → แจ้งเตือนแล้ว ยังไม่มีทางสำรองอัตโนมัติ | 1315 เคยตะแคงเงียบ ๆ |

### C. OCR (วัดด้วย A)

| # | งาน | เหตุผล / สถานะ |
|---|---|---|
| C1 | ตาราง accuracy รายช่องต่อ engine (OpenThai / Typhoon / Paddle) | เลือก engine ต่อชนิดช่องหรือชนิดเอกสารจากตัวเลข (รอ A1) |
| C2 | สัญญาณการอ่านอิสระเข้า `review` | **ทำบางส่วน:** `review[*].independent` (schema 4.1) และ `decision...signals.ocr_agree` จากกรอบเลข/ตัวอ่านเสริม · ยังไม่มีการเทียบ OCR engine หลักสองตัวทั้งหน้า (OpenThai กับ Typhoon) |
| C3 | Escalation: ใบที่เช็คไม่ผ่านหรือช่องขาด ส่งอ่านซ้ำด้วย engine ที่สอง | ยังไม่ทำ ลดงานคนโดยไม่รัน 2 engine ทุกใบ |
| C4 | ความมั่นใจของ OCR ลงถึงช่อง (`model_conf`, `min_logprob`) แล้ววัดว่าสัมพันธ์กับความถูกไหม | ยังไม่ทำ ถ้าไม่สัมพันธ์ให้เลิก ([07](07-handwriting-and-field-confidence.md) §4 และ [draft-14](draft-14-field-accuracy-no-labels-plan.md)) |

### D. Post-process (วัดด้วย A)

| # | งาน | กรณีที่เจอ |
|---|---|---|
| D1 | จับคู่ป้ายกับค่าเมื่อ OCR อ่านป้ายเป็นบรรทัดและค่าเป็นตาราง | 1306 กล่องยอดรวม |
| D2 | ยอดที่บาทกับสตางค์อยู่คนละช่องตาราง (`106,250 \| .00`) ส่วนแบบมีช่องว่าง (`106,250 .00`) แก้แล้วใน `markdown_to_lines` | 1323 (50 ทวิ) และไล่สาเหตุของ 1321 ซึ่งยังไม่ทราบ |
| D3 | จำแนกชนิดเอกสารผิด | 1323 ถูกจัดเป็นใบกำกับภาษี |
| D4 | วัดว่า `review`/`decision` ไฮไลต์ถูกไหม: นับช่อง `verified`/`high` ที่จริงผิด (ต้องเป็นศูนย์) และช่องผิดที่ถูกไฮไลต์ | เกณฑ์ HITL ([draft-14](draft-14-field-accuracy-no-labels-plan.md) หัวข้อ 3) |
| D5 | วัด `--llm hybrid` ด้วย ground truth | service เปิด hybrid แล้วตามที่ผู้ใช้เลือก ยังไม่ได้วัดความถูก |

### E. Service และการใช้งาน

| # | งาน | สถานะ 2026-12-17 (branch นี้) |
|---|---|---|
| E1 | FastAPI: extract, tasks, health ใช้ `ExtractionResult` เป็น response model | **ทำแล้ว** (เฟส 3 ข้างบน) |
| E2 | คิวงาน + worker แยกต่อ engine, webhook หรือ polling | **ทำบางส่วน:** คิวในโปรเซสทีละงาน + subprocess ต่องาน, polling และ webhook ทำแล้ว · RQ/Redis ฝั่ง API และ worker ต่อ engine ยังไม่ทำ (UI ใช้ RQ ของตัวเอง) |
| E3 | ที่เก็บไฟล์ชั่วคราว + ลบอัตโนมัติ (ไฟล์การเงิน) | **ทำแล้ว** TTL + ตัวกวาด + ล้างซากตอนเริ่ม |
| E4 | Export Excel พร้อมคอลัมน์สถานะและระดับหลักฐาน | **ทำบางส่วน:** export .xlsx ของ ledger ที่อนุมัติแล้วใน `ui/` (ชีต "เอกสาร" และ "สินค้า": ค่าฟิลด์ ผู้อนุมัติ เวลาอนุมัติ) ไม่มีคอลัมน์สถานะหรือระดับหลักฐาน เพราะส่งออกเฉพาะใบที่คนอนุมัติแล้ว ([17](17-review-ui.md)) |
| E5 | หน้าตรวจของนักบัญชี + ReviewRecord | **ทำแล้ว** หน้า review + edit log ใน Mongo |
| E6 | Dockerfile + docker-compose (GPU) | **มีไฟล์ ยังไม่เคย build/up จริง** |
| E7 | Decision model (Laya/SystemOne ในเครื่อง) แบบ shadow mode ตามแผนใน [08](08-decision-engine.md) | ยังไม่ทำ (decision engine แบบกฎทำแล้วแทน [16](16-decision-engine.md)) เปิดใช้โมเดลเมื่อวัดแล้วดีกว่าไม่ใช้เท่านั้น |

### F. เล่มรายงาน

CER (section ที่มีเฉลย), field accuracy รายช่อง/รายชนิด/ราย engine, latency ต่อหน้า (`evaluate_report.py` รวมทั้งสามเป็นตาราง Markdown), ผลการทดลอง preprocess (รวมที่ "ไม่ช่วย" เช่น binarize), ข้อจำกัด (ตัวอย่างน้อย ไม่มีเฉลยตอนใช้งานจริง)

### G. งานค้างจากเอกสารแผนย่อย (รวมไว้ที่เดียว)

| # | งาน | ที่มา / รายละเอียด |
|---|---|---|
| G1 | ภาพ debug และ manifest ของกรอบเลขใน `run_page` (`crops/combs/`, `07_combs.png`, `stages.combs`, เทียบ baseline ว่า layout ไม่เปลี่ยน) **ยังไม่ทำ** · ส่วนการอ่านกรอบเลขใน flow หลักทำแล้วผ่าน `sections/combs.py` (2026-12-16) | [03-regions](03-regions.md) หัวข้อ "ยังไม่ทำ: ต่อกรอบเลขเข้า `run_page`" |
| G2 | วัดความถูกต้องรายฟิลด์โดยไม่มีเฉลย ขั้น 1, 5, 6 ที่เหลือ: ขั้น 1 ต้องให้ฝ่ายบัญชียืนยัน "ผิด" ต่อฟิลด์และงบฟิลด์ไฮไลต์ต่อใบ · ขั้น 5 หน้า review และ edit log มีแล้ว แต่ยังไม่มีข้อมูลการแก้จริงและยังไม่ได้วัด · ขั้น 2-4 ทำแล้ว 2026-12-08 (`review[*].independent` schema 4.1, `tests/test_evidence_signals.py` ฉีดข้อผิดพลาด recall 6/6 precision 6/14 verified-but-wrong 0 บนข้อมูลที่สร้างขึ้น ไม่ใช่ความถูกต้องจริง) | [draft-14](draft-14-field-accuracy-no-labels-plan.md) |
| G3 | ตัวตรวจบริเวณลายมือ + อ่านลายมือเป็นช่อง + ส่ง `handwritten_fields` เข้า `decide_status` + `model_conf` (ต้องเก็บชุดฟอร์มลายมือและเฉลยก่อน) | [07](07-handwriting-and-field-confidence.md) หัวข้อ 3-4 |
| G4 | ตัดสินใจเรื่อง decision model (ทำต่อบน `exp/decision-engine` หรือเลิก) | [08](08-decision-engine.md) หัวข้อ 8 |
| G5 | เพิ่มฟิลด์จากการค้นคว้าเอกสาร: สำเนา/ต้นฉบับ, อ้างอิงเอกสารเดิมและเหตุผลใบลดหนี้, โปรไฟล์ 50 ทวิรายแถว (ประเภทเงินได้/วันที่จ่าย/อัตรา), โปรไฟล์ใบลดหนี้/ใบเพิ่มหนี้, ชื่อผู้ขายที่ไม่มี "บริษัท/จำกัด" | [12](12-document-fields-research.md) หัวข้อ 5 (ต้องยก schema version) |
| G6 | รวม branch `feature/decision-engine-ui` (API, UI, decision engine, Docker, evaluation) เข้า `main` | ยังไม่ทำ (`main` ยังไม่มีโค้ดเฟส 3-5) |
