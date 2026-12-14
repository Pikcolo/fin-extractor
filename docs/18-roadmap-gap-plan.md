# แผน: ปิดช่องว่างกับโจทย์ 5 เฟส (async + webhook · Dockerfile · วัดผล)

> **สถานะ 2026-12-14:** ทำครบทั้ง A, B, C ตามแผน (ผู้ใช้ยืนยัน seam และการตัดสินใจ 3 ข้อแล้ว) เทสต์ใหม่ผ่านทั้งหมด **ยังไม่ได้ตรวจ:** `docker build`/`up` จริง (daemon ปิด + ต้องใช้ GPU) · webhook ส่งออกเครือข่ายจริง (เทสต์ใช้ตัวส่งปลอม) · ผลวัดจริง: เครื่องนี้ **ยังไม่มีเฉลยที่คนกรอกเสร็จ** `evaluate_report.py` จึงรายงาน "ไม่มีข้อมูล" และไม่มีเฉลยข้อความสำหรับ CER

เขียนก่อนลงมือ ทำแบบ TDD ทีละ slice (เทสต์ที่ล้มก่อน → โค้ดขั้นต่ำ → ถัดไป) ที่ **seam ที่ตกลงกันไว้เท่านั้น**
ที่มา: เทียบโจทย์ 5 เฟสกับโค้ด ณ commit `cc71b64` (docs/15 §11, docs/16, docs/17)

## 0. ช่องว่างที่ต้องปิด

| # | ช่องว่าง | เฟส | สถานะปัจจุบัน |
|---|---|---|---|
| A | async + webhook | 1 | `create_cli_app` รอจนจบเสมอ (ผู้ใช้เลือก 12 ธ.ค.) โหมด 202 + polling มีใน `create_app` แต่ไม่เปิด ไม่มี webhook |
| B | Dockerfile ของ service OCR | 5 | ไม่มี compose ปัจจุบันมีแค่ชุด UI และ API ผูก `127.0.0.1` ตายตัว (ตั้งใจ: ไม่มี auth) container จึงเข้าจากภายนอกไม่ได้ |
| C | วัดผล CER / field accuracy / latency | 5 | field accuracy มี (`groundtruth.py`, `scripts/eval/score_groundtruth.py`) · **CER ไม่มีเครื่องมือแล้ว** (docs/10) · latency ไม่มีใครวัด |

ไม่อยู่ในรอบนี้: GridFS/object storage (โจทย์ให้เลือกดิสก์ได้) · ล็อกอิน/auth ของ service · ต่อระบบบัญชีจริง · Tesseract (โปรเจกต์ใช้ OpenThai/Paddle ไม่ใช้ Tesseract)

## 1. หลักการ

- ไม่แตะพฤติกรรมเดิมที่ผู้ใช้ตัดสินแล้ว: `POST /api/v1/ocr/extract` ยัง **รอจนจบ ตอบ 200** เหมือนเดิม
- ไม่เดาตัวเลข (เพดานเวลา จำนวนลองซ้ำ ฯลฯ): ใช้ค่าที่ผู้ใช้เลือกไว้แล้ว (`api.timeout_s`) หรือไม่ทำฟีเจอร์นั้น
- เทสต์ไม่เรียก OCR/GPU/Ollama จริง ใช้ runner ปลอมและ `TestClient` ตามแบบเดิมของ `tests/test_api*.py`
- ส่วนที่ทดสอบอัตโนมัติไม่ได้ในเครื่องนี้ (docker build, GPU) ต้องบอกตรง ๆ ว่า **ยังไม่ได้ตรวจ** ไม่อ้างว่าผ่าน

## 2. งาน A: async + webhook

**การออกแบบ (เสนอ):**
- เพิ่ม `POST /api/v1/ocr/tasks` (multipart เหมือน extract + ฟิลด์ `callback_url` ไม่บังคับ) → **202** `{task_id}` ทันที · `GET /api/v1/ocr/tasks/{id}` มีอยู่แล้ว ใช้ polling ได้ทันที · `/extract` ไม่เปลี่ยน
- webhook: เมื่องาน done/failed ส่ง `POST callback_url` ด้วย body เดียวกับ `GET tasks/{id}` และ header `X-Signature: sha256=<HMAC ของ body>` (ความลับจาก env `WEBHOOK_SECRET`)
- กัน SSRF: `callback_url` ต้องมีโฮสต์ใน `api.webhook.allowed_hosts` (ว่าง = ปิด webhook: ขอ webhook แล้วได้ 422) · รับเฉพาะ http/https
- ส่งครั้งเดียว ไม่ลองซ้ำ (ไม่มีตัวเลข retry ให้เดา) timeout = `api.timeout_s` เดิม ผลส่งเก็บใน `task["webhook"] = {status, error}` ถามสถานะซ้ำด้วย GET ได้เสมอ
- ล้มเหลวของ webhook ห้ามกระทบสถานะงาน (งานยัง done)

**TDD slice (seam = HTTP ผ่าน `TestClient` + `TaskStore` ด้วย runner ปลอม + ตัวส่ง webhook ที่ฉีดเข้ามา):**
1. POST tasks → 202 + task_id, สถานะเริ่ม queued/running แล้ว done เมื่อ runner จบ (polling)
2. /extract ยังรอจบและตอบ 200 เหมือนเดิม (กันถดถอย)
3. `callback_url` โฮสต์ไม่อยู่ใน allowlist / allowlist ว่าง / scheme แปลก → 422 และไม่สร้างงาน
4. งานจบ → ตัวส่งถูกเรียกหนึ่งครั้งด้วย body = `TaskStatus` และลายเซ็นที่คำนวณจากตัวอย่างค่ารู้ล่วงหน้า (known-answer)
5. งาน failed ก็ส่ง (status failed + error)
6. ตัวส่งโยน error → งานยัง done, `task["webhook"]` บันทึกข้อผิดพลาด
7. ไม่มี `WEBHOOK_SECRET` แต่ขอ webhook → 422 (ไม่ส่งแบบไม่เซ็น)

## 3. งาน B: Dockerfile + compose

**ปัญหาออกแบบที่ต้องแก้ก่อน:** `api/__main__.py` ผูก `127.0.0.1` โดยตั้งใจ ใน container ต้องผูก `0.0.0.0` พอร์ตจึงจะ map ได้
**เสนอ:** อ่านโฮสต์จาก env `FIN_API_HOST` ค่าตั้งต้นยัง `127.0.0.1` (ไม่เปลี่ยนพฤติกรรมนอก container) และ compose map พอร์ตเป็น `127.0.0.1:8000:8000` เท่านั้น เพื่อยังไม่เปิดออกเครือข่าย

**TDD slice (seam = `api.__main__.main` ด้วย `run` ปลอม):**
1. ไม่มี env → host `127.0.0.1` (พฤติกรรมเดิม)
2. `FIN_API_HOST=0.0.0.0` → ส่ง host นั้นให้ `run`
3. ค่าว่าง/ไม่ใช่ IP → ปฏิเสธ (SystemExit) ไม่ตกไปผูกทุกอินเทอร์เฟซเงียบ ๆ

**ไฟล์ (ตรวจด้วยการอ่านเทียบกับ `docs/00-setup-and-usage.md` ไม่มีเทสต์อัตโนมัติ):**
- `Dockerfile` ฐาน Python + torch CUDA ตามรุ่นที่ docs/00 ระบุ (`torch==2.11.0`+cu128) · `pip install .[openthai,api]` · รันด้วยผู้ใช้ไม่ใช่ root · โมเดล `models/` mount เป็น volume ไม่ฝังใน image (ไม่ commit และใหญ่)
- compose: เพิ่ม `api` (GPU ผ่าน `deploy.resources.reservations.devices`) และ `ollama` ใต้ profile `ocr` · `ui` ชี้ `API_URL=http://api:8000` · ชุด mongo/redis/ui/worker เดิมยังรันได้โดยไม่ต้องมี GPU
- **ยังไม่ได้ตรวจ:** `docker build`/`up` (daemon เครื่องนี้ปิด และต้องใช้ GPU) บอกผู้ใช้ตรง ๆ ในรายงาน

## 4. งาน C: วัดผล

มีแล้ว: field accuracy (`groundtruth.score`) ใช้ต่อ · ขาด: CER และ latency และรายงานรวมเป็นตารางลงเล่ม

**การออกแบบ:**
- `fin_extractor/evaluation/`: `cer(ref, hyp)` (Levenshtein ระดับตัวอักษร ÷ ความยาวเฉลย หลัง normalize เหมือน `readers/lines.normalize_thai`) · `latency_summary(seconds)` → n, mean, p50, p95 (วิธี percentile ระบุชัด) · `report(...)` รวม field accuracy จาก `groundtruth` + CER + latency เป็น Markdown
- latency: `TaskStore` บันทึกเวลาเริ่ม/จบจริงของงาน → `TaskStatus.duration_s` (optional ไม่ทำให้ผู้ใช้ API เดิมพัง) ดึงผ่าน API ได้
- CLI `fin-extractor evaluate` อ่าน ground truth ที่มี (`data/etc/groundtruth/`) และข้อความเฉลยระดับ section ของบางใบ (docs/10 A3) เป็นเฉลยของ CER
- ไม่แสดงค่าของเอกสารจริงในรายงาน (ตามที่ `score_groundtruth.py` ทำอยู่ พิมพ์แต่จำนวน)

**TDD slice (seam = ฟังก์ชันสาธารณะของ `evaluation` + `TaskStatus.duration_s` ผ่าน HTTP):**
1. `cer("abc","abc")=0` · `cer("abc","abd")=1/3` · ว่างทั้งคู่ · เฉลยว่างแต่ตอบมี (นิยามให้ชัด ไม่หารศูนย์) · ภาษาไทยที่สระ/วรรณยุกต์ซ้อน (normalize ก่อน) — ค่าคาดมาจากตัวอย่างที่คำนวณมือ ไม่ใช่การเรียกฟังก์ชันซ้ำ
2. `latency_summary` กับชุดตัวเลขรู้คำตอบ (เช่น 1..100 → p50, p95 ตามนิยามที่เขียนไว้) · ชุดว่าง · ชุดมีตัวเดียว
3. `duration_s` ปรากฏเมื่องานจบ (clock ปลอมที่ฉีดเข้า store) และไม่ปรากฏตอน queued/running
4. `report` ใช้ field accuracy จาก `groundtruth.score` โดยไม่คำนวณซ้ำ (ทดสอบด้วยเฉลยเล็ก ๆ สังเคราะห์) และไม่พิมพ์ค่าฟิลด์จริง

**ข้อจำกัดที่ต้องรายงานตรง ๆ:** จำนวนใบที่มีเฉลยน้อย (18 ใบ ข้อความเฉลยบางใบ) ตัวเลขเป็น "จำนวนใบ/ช่อง" ไม่ใช่เปอร์เซ็นต์ที่อ้างความแม่นยำโดยรวม ไม่รัน OCR ใหม่เพื่อวัด latency จริงถ้าไม่ได้รับอนุญาต (GPU)

## 5. ลำดับและเกณฑ์เสร็จ

| ลำดับ | งาน | เสร็จเมื่อ |
|---|---|---|
| 1 | C (CER, latency, duration_s) | เทสต์ slice 1–4 ผ่าน + `evaluate` รันบนเฉลยที่มีได้ |
| 2 | A (async + webhook) | slice 1–7 ผ่าน + เทสต์ API เดิมผ่านทั้งหมด |
| 3 | B (host env + Dockerfile + compose) | slice 1–3 ผ่าน + ไฟล์ตรวจด้วยการอ่าน |
| 4 | เอกสาร | อัปเดต docs/15, 10, README ของ docs และแก้ artifact อธิบาย |

แต่ละ slice commit แยก (เทสต์ + โค้ดของ slice เดียวกัน) เทสต์ทั้งชุด `.venv` ต้องไม่แย่ลงจากเดิม (ล้มอยู่ก่อนแล้ว 1 ตัว: `test_evidence_signals` เรื่อง cp1252)

## 6. ความเสี่ยง

| เรื่อง | รับมือ |
|---|---|
| SSRF ผ่าน callback_url | allowlist โฮสต์ ว่าง = ปิด · จำกัด scheme |
| webhook ส่งข้อมูลการเงินออกนอกเครื่อง | ต้องตั้ง allowlist และความลับเองจึงใช้ได้ ค่าตั้งต้นปิด |
| Dockerfile build ไม่ผ่านตอนผู้ใช้ลองจริง | บอกตรง ๆ ว่ายังไม่ได้ build · เทียบรุ่นแพ็กเกจกับ docs/00 |
| CER ไม่มีเฉลยพอ | รายงานจำนวนตัวอย่างคู่กับตัวเลขเสมอ |
