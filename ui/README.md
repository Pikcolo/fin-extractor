# UI รีวิวเอกสาร (Human-in-the-loop)

เว็บ Flask ให้นักบัญชีตรวจ/แก้ผลสกัดจาก backend (FastAPI) แล้วอนุมัติลงบัญชีแยกประเภท
ฟิลด์ที่ระบบไม่มั่นใจจะถูกไฮไลต์และเรียงขึ้นก่อน ทุกการแก้ไขถูกบันทึกเพื่อวัดว่าสีความมั่นใจเชื่อถือได้แค่ไหน บัญชีที่อนุมัติแล้วส่งออกเป็น Excel ได้
ภาพรวมการออกแบบอยู่ที่ [docs/17-review-ui.md](../docs/17-review-ui.md) และ [docs/16-decision-engine.md](../docs/16-decision-engine.md) · ตรวจกับโค้ดเมื่อ 2026-12-17

## วิธีรัน

### 1) dev แบบไม่ต้องมี infra (memory repo + thread pool)

```powershell
.venv/Scripts/python.exe -m pip install -r ui/requirements.txt
cd ui
$env:API_URL = "http://localhost:8000"      # backend FastAPI
../.venv/Scripts/python.exe -m flask --app wsgi run -p 5000
```

ไม่ตั้ง `MONGO_URI` = เก็บข้อมูลในหน่วยความจำ (หายเมื่อรีสตาร์ท), ไม่ตั้ง `REDIS_URL` = ประมวลผลใน thread ของโปรเซสเดียวกัน
ลองโดยไม่มี OCR จริง: `../.venv/Scripts/python.exe dev/fake_backend.py 8000` (ตอบ fixture ใน `tests/fixtures/` ตามชื่อไฟล์ เช่น `conflict.jpg`, `green_receipt.jpg`; ถ้าชื่อไฟล์ตรงกับใบที่มีผลใน `data/06_decide/finance_doc_scan/<ชื่อไฟล์>/` จะตอบผลนั้นแทน)

### 2) docker compose (mongo + redis + ui + worker)

```bash
docker compose up --build        # UI ที่ http://localhost:5000 (ผูกเฉพาะ 127.0.0.1 เพราะยังไม่มี auth)
```

compose ชุดตั้งต้น **ไม่รวม FastAPI/OCR service** — รัน backend บนเครื่อง host ที่พอร์ต 8000 (ค่าตั้งต้นของ `API_URL` ใน compose คือ `http://host.docker.internal:8000`) หรือใช้ `API_URL=http://api:8000 docker compose --profile ocr up` ซึ่งเพิ่ม service `api` และ `ollama` (ต้องมี GPU NVIDIA + nvidia-container-toolkit + โมเดลที่ `./models`, ยังไม่เคย build จริง) ดู docs/18
container เรียกผ่าน `host.docker.internal` (ตั้ง `extra_hosts: host-gateway` ให้แล้ว) · image ของ UI รันด้วย gunicorn (`ui/Dockerfile`)
`worker` ต้องรันใน Linux container เท่านั้น เพราะ RQ Worker ใช้ `fork` ไม่ทำงานบน Windows host

### เทสต์

```powershell
.venv/Scripts/python.exe -m pytest ui/tests      # หรือ cd ui; ../.venv/Scripts/python.exe -m pytest
```

## ตัวแปร env

| ตัวแปร | ค่าเริ่มต้น | ความหมาย |
|---|---|---|
| `API_URL` | `http://localhost:8000` | backend FastAPI |
| `API_TIMEOUT_S` | `150` | timeout เรียก backend (request ใช้ได้ถึง ~120 วินาที) |
| `MONGO_URI` / `MONGO_DB` | ว่าง / `fin_extractor_ui` | ว่าง = memory repo |
| `REDIS_URL` | ว่าง | ว่าง = thread pool ในโปรเซส; มีค่า = RQ queue `ocr` |
| `UPLOAD_DIR` | `uploads` | ที่พักไฟล์อัปโหลดระหว่างประมวลผล |
| `MAX_UPLOAD_MB` | `10` | ขนาดไฟล์สูงสุด |
| `SECRET_KEY` | ค่า dev | ใช้กับ flash message — ต้องเปลี่ยนใน production |
| `STATS_MIN_N` | ว่าง | เกณฑ์ n ที่ถือว่า "ข้อมูลยังน้อย" ในหน้าสถิติ; ไม่ตั้ง = ไม่เดาตัวเลข ต้องกำหนดจากข้อมูลที่วัดจริง |

## Flow

```mermaid
sequenceDiagram
    participant U as นักบัญชี
    participant F as Flask UI
    participant Q as Queue (RQ / thread)
    participant W as Worker
    participant A as FastAPI backend
    participant D as Mongo / memory
    U->>F: POST /upload
    F->>D: documents(status=queued)
    F->>Q: enqueue process_document(id)
    F-->>U: redirect /documents/id (หน้า progress)
    Q->>W: process_document(id)
    W->>A: POST /api/v1/ocr/extract (blocking ได้ ~120 วินาที)
    A-->>W: 200 {status, results[]}
    W->>D: results + status=done/failed, ลบไฟล์อัปโหลด
    U->>F: โพล /documents/id/status ทุก 2 วินาที
    F-->>U: ฟอร์มรีวิว
    U->>F: POST /documents/id/approve
    F->>D: ledger + edits (log ทุกฟิลด์), approved=true
```

## หน้าเว็บ

- `/` อัปโหลด (`POST /upload`: .jpg .jpeg .png .pdf .tif .tiff .bmp .webp) + ตารางเอกสาร (สถานะ, จำนวนฟิลด์ที่ต้องตรวจ)
- `/documents/<id>` progress (รายการขั้นตอน) / error + ลองใหม่ (`POST /documents/<id>/retry`) / ฟอร์มรีวิว (เอกสารที่อนุมัติแล้วจะพาไปหน้า ledger)
- `/documents/<id>/status` JSON สำหรับโพล, `POST /documents/<id>/approve`
- `/ledger`, `/ledger/<id>` บัญชีที่อนุมัติแล้ว (อ่านอย่างเดียว, แก้ย้อนหลังไม่ได้)
- `/ledger.xlsx` (ทั้งหมด), `/ledger/<id>/export.xlsx` (รายเอกสาร) ส่งออก Excel ดูหัวข้อ "ส่งออก Excel"
- `/stats` สถิติการแก้ไข
- `/how-it-works` อธิบาย flow ทั้งระบบและที่มาของระดับความมั่นใจ (อิง docs/16-decision-engine.md)
- `/health`

### สีและ "ต้องตรวจ"

เอาตัวที่ **เข้มงวดกว่า** ระหว่าง `decision` กับ `review`: confidence low / level conflict,missing = แดง; medium / unverified = เหลือง;
high / verified = เขียว; not_applicable = เทา (ซ่อนถ้าว่าง) ฟิลด์ต้องตรวจเมื่อ `decision.status == needs_review` หรือ level เป็น conflict/missing
ผลรุ่นเก่าที่ไม่มี `decision` ใช้ review อย่างเดียว ปุ่ม "ใช้ค่าที่แนะนำ" เติมค่าลงช่องเท่านั้น ไม่ apply เอง
ป้ายสีมีไอคอนและข้อความ ("ต้องตรวจ" / "ควรดู" / "ยืนยันแล้ว" / "ไม่ระบุความมั่นใจ") ไม่พึ่งสีอย่างเดียว
แต่ละฟิลด์มีส่วนพับได้ "ทำไมได้ระดับ …" แสดงสัญญาณของ decision (`field_rules`, `cross_rules`, `rule_llm`, `ocr_agree`) เป็นข้อความภาษาไทยพร้อมชื่อกฎ (`app/review.py → SIGNAL_TEXT`)

### ส่งออก Excel

`app/export.py` (openpyxl) สร้างไฟล์ .xlsx สองชีต: "เอกสาร" หนึ่งแถวต่อหน้าที่อนุมัติ และ "สินค้า" หนึ่งแถวต่อรายการสินค้า
ยอดเงิน/จำนวนเป็นตัวเลขจริง (รูปแบบ `#,##0.00`) เลขประจำตัวผู้เสียภาษีและเลขที่เอกสารเป็นข้อความ (เลข 0 นำหน้าไม่หาย) ข้อความที่ขึ้นต้นด้วย `= + - @` ไม่ถูกตีเป็นสูตร คอลัมน์ที่ไม่มีค่าเลยถูกตัดออก

### ตอน approve

- tax_id ต้องเป็นเลข 13 หลักหรือว่าง, วันที่เป็น ISO (YYYY-MM-DD), ตัวเงิน/จำนวนเป็นตัวเลข
- ฟิลด์ที่ระบบรายงานว่า `missing` ถือเป็นฟิลด์จำเป็น ว่างได้ต่อเมื่อติ๊ก "ยืนยันว่าไม่มีในเอกสาร"
- อนุมัติซ้ำถูกบล็อก (atomic ด้วย `mark_approved`)

## Edit log กับการวัดความน่าเชื่อถือ

ทุกฟิลด์ในฟอร์มถูกบันทึกลงคอลเลกชัน `edits` หนึ่งแถว: `original_value`, `final_value`, `edited` (แก้หรือไม่),
`confidence` (decision), `review_level`, `needs_attention`, `user`, `ts` (แถวสินค้าที่ถูกลบนับเป็นแก้)
หน้า `/stats` นับอัตราการแก้ต่อระดับความมั่นใจ (และต่อระดับ review พร้อมฟิลด์ที่ถูกแก้บ่อยสุด 20 อันดับ): ถ้า confidence สูงแต่ถูกแก้บ่อย แปลว่าสีนั้นเชื่อไม่ได้
ไม่มีการกำหนดเกณฑ์ผ่าน/ไม่ผ่านในโค้ด — ต้องดูข้อมูลจริงก่อนตัดสินใจ

## ข้อจำกัดที่ทราบ

- **ไม่มีระบบยืนยันตัวตน**: `approved_by` มาจากช่องชื่อในฟอร์มหรือ header `X-User` เท่านั้น (auth อยู่นอกขอบเขต)
- Tailwind และฟอนต์ IBM Plex Sans Thai / IBM Plex Mono (Google Fonts) โหลดผ่าน CDN ต้องมีอินเทอร์เน็ตจึงจะเห็นสไตล์
- ไฟล์ต้นฉบับถูกลบหลังประมวลผลสำเร็จ (ข้อมูลการเงิน) จึงไม่มีภาพเอกสารให้เทียบในหน้ารีวิว; ถ้า **ล้มเหลว** จะเก็บไฟล์ไว้เพื่อให้ "ลองใหม่" ได้
- memory repo ใช้ร่วมระหว่าง UI กับ worker คนละโปรเซสไม่ได้ — ถ้าใช้ `REDIS_URL` ต้องตั้ง `MONGO_URI` ด้วย
- ยังไม่ได้ทดสอบกับ Mongo/Redis จริงและ docker compose (เทสต์ใช้ mongomock/fakeredis)
- แถวสินค้าที่เพิ่มในฟอร์มยังไม่ผ่านการตรวจฟิลด์จำเป็น
