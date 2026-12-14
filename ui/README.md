# UI รีวิวเอกสาร (Human-in-the-loop)

เว็บ Flask ให้นักบัญชีตรวจ/แก้ผลสกัดจาก backend (FastAPI) แล้วอนุมัติลงบัญชีแยกประเภท
ฟิลด์ที่ระบบไม่มั่นใจจะถูกไฮไลต์และเรียงขึ้นก่อน ทุกการแก้ไขถูกบันทึกเพื่อวัดว่าสีความมั่นใจเชื่อถือได้แค่ไหน

## วิธีรัน

### 1) dev แบบไม่ต้องมี infra (memory repo + thread pool)

```powershell
.venv/Scripts/python.exe -m pip install -r ui/requirements.txt
cd ui
$env:API_URL = "http://localhost:8000"      # backend FastAPI
../.venv/Scripts/python.exe -m flask --app wsgi run -p 5000
```

ไม่ตั้ง `MONGO_URI` = เก็บข้อมูลในหน่วยความจำ (หายเมื่อรีสตาร์ท), ไม่ตั้ง `REDIS_URL` = ประมวลผลใน thread ของโปรเซสเดียวกัน
ลองโดยไม่มี OCR จริง: `python dev/fake_backend.py 8000` (ตอบ fixture ตามชื่อไฟล์ เช่น `conflict.jpg`, `green_receipt.jpg`)

### 2) docker compose (mongo + redis + ui + worker)

```bash
docker compose up --build        # UI ที่ http://localhost:5000
API_URL=http://host.docker.internal:8000 docker compose up
```

compose ชุดตั้งต้น **ไม่รวม FastAPI/OCR service** — รัน backend บนเครื่อง host ที่พอร์ต 8000 หรือใช้ `docker compose --profile ocr up` (ต้องมี GPU NVIDIA + โมเดลที่ `./models`) พร้อม `API_URL=http://api:8000` ดู docs/18
container เรียกผ่าน `host.docker.internal` (ตั้ง `extra_hosts: host-gateway` ให้แล้ว)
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

- `/` อัปโหลด + ตารางเอกสาร (สถานะ, จำนวนฟิลด์ที่ต้องตรวจ)
- `/documents/<id>` progress / error + ลองใหม่ / ฟอร์มรีวิว (เอกสารที่อนุมัติแล้วจะพาไปหน้า ledger)
- `/documents/<id>/status` JSON สำหรับโพล, `POST /documents/<id>/approve`
- `/ledger`, `/ledger/<id>` บัญชีที่อนุมัติแล้ว (อ่านอย่างเดียว, แก้ย้อนหลังไม่ได้)
- `/stats` สถิติการแก้ไข, `/health`

### สีและ "ต้องตรวจ"

เอาตัวที่ **เข้มงวดกว่า** ระหว่าง `decision` กับ `review`: confidence low / level conflict,missing = แดง; medium / unverified = เหลือง;
high / verified = เขียว; not_applicable = เทา (ซ่อนถ้าว่าง) ฟิลด์ต้องตรวจเมื่อ `decision.status == needs_review` หรือ level เป็น conflict/missing
ผลรุ่นเก่าที่ไม่มี `decision` ใช้ review อย่างเดียว ปุ่ม "ใช้ค่าที่แนะนำ" เติมค่าลงช่องเท่านั้น ไม่ apply เอง

### ตอน approve

- tax_id ต้องเป็นเลข 13 หลักหรือว่าง, วันที่เป็น ISO (YYYY-MM-DD), ตัวเงิน/จำนวนเป็นตัวเลข
- ฟิลด์ที่ระบบรายงานว่า `missing` ถือเป็นฟิลด์จำเป็น ว่างได้ต่อเมื่อติ๊ก "ยืนยันว่าไม่มีในเอกสาร"
- อนุมัติซ้ำถูกบล็อก (atomic ด้วย `mark_approved`)

## Edit log กับการวัดความน่าเชื่อถือ

ทุกฟิลด์ในฟอร์มถูกบันทึกลงคอลเลกชัน `edits` หนึ่งแถว: `original_value`, `final_value`, `edited` (แก้หรือไม่),
`confidence` (decision), `review_level`, `needs_attention`, `user`, `ts` (แถวสินค้าที่ถูกลบนับเป็นแก้)
หน้า `/stats` นับอัตราการแก้ต่อระดับความมั่นใจ: ถ้า confidence สูงแต่ถูกแก้บ่อย แปลว่าสีนั้นเชื่อไม่ได้
ไม่มีการกำหนดเกณฑ์ผ่าน/ไม่ผ่านในโค้ด — ต้องดูข้อมูลจริงก่อนตัดสินใจ

## ข้อจำกัดที่ทราบ

- **ไม่มีระบบยืนยันตัวตน**: `approved_by` มาจากช่องชื่อในฟอร์มหรือ header `X-User` เท่านั้น (auth อยู่นอกขอบเขต)
- Tailwind โหลดผ่าน CDN ต้องมีอินเทอร์เน็ตจึงจะเห็นสไตล์
- ไฟล์ต้นฉบับถูกลบหลังประมวลผลสำเร็จ (ข้อมูลการเงิน) จึงไม่มีภาพเอกสารให้เทียบในหน้ารีวิว; ถ้า **ล้มเหลว** จะเก็บไฟล์ไว้เพื่อให้ "ลองใหม่" ได้
- memory repo ใช้ร่วมระหว่าง UI กับ worker คนละโปรเซสไม่ได้ — ถ้าใช้ `REDIS_URL` ต้องตั้ง `MONGO_URI` ด้วย
- ยังไม่ได้ทดสอบกับ Mongo/Redis จริงและ docker compose (เทสต์ใช้ mongomock/fakeredis)
- แถวสินค้าที่เพิ่มในฟอร์มยังไม่ผ่านการตรวจฟิลด์จำเป็น
