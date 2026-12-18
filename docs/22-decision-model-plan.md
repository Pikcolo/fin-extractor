# แผน: ต่อ decision model (OpenThai-SystemOne) เข้า pipeline แบบ shadow + FastAPI + OCR demo

> **สถานะ (branch `feature/model-setup-systemone` 2026-12-18):** ทำครบ slice 1–8 เทสต์ทั้งชุด 833 ผ่าน 1 ข้าม · schema 4.3 · ค่าตั้งต้นปิด · **ตรวจแล้ว:** รันกับข้อความ OCR จริง 18 ใบบน CPU (ผลหัวข้อ "ผลบนสแกนจริง") · **ยังไม่ได้ตรวจ:** เส้นทาง FastAPI ที่เปิดโมเดลจริง (child process + timeout) · หน้า OCR demo ที่รันจริงพร้อมติ๊กเปิดโมเดล (ตรวจแค่ตัวสร้างข้อมูล, JS parse ได้, `/api/info`) · ความแม่นยำของคำตอบ (ไม่มีเฉลย)

ที่มา: ผู้ใช้สั่ง (2026-12-18) "ต่อโมเดลนี้เข้า pipeline (P2) และงานอื่น (T2–T4) … มีโค้ดเก่าบน `exp/decision-engine`" แล้วเพิ่ม "อัปเดต OCR demo และ FastAPI ด้วย" ผลลอง P0 บน CPU อยู่ที่ [08](08-decision-engine.md) หัวข้อ 6b

## ทำไมพอร์ตใหม่ ไม่ merge branch เก่า

`exp/decision-engine` ฐานเก่า (schema 4.0) และชื่อชนกับของที่ main มีแล้ว: แพ็กเกจ `decision/` (กฎล้วน, [16](16-decision-engine.md)) และฟิลด์ `ExtractionResult.decision` จึงพอร์ตเฉพาะส่วนที่ใช้ภายใต้ชื่อใหม่ **`decision_model/`** และ **`model_decisions`**

## หลักการ

- **shadow เท่านั้น:** บันทึกคำตอบไว้ใน `model_decisions` ไม่เปลี่ยน `data` / `review` / `decision` / `status` (กฎของ [08](08-decision-engine.md) หัวข้อ 6)
- **ค่าตั้งต้นปิด** (`decision_model.enabled: false`): ผลเหมือนเดิมทุกไบต์ ไม่โหลดโมเดล · เปิดแล้วโมเดลล้ม/ตอบผิดรูป = ไม่มีคีย์ ไม่ล้ม pipeline
- **CPU เท่านั้น** (`device: cpu`, float32) · เทสต์ไม่โหลดโมเดล ใช้ backend ปลอม
- **ไม่เดาตัวเลข:** ไม่มี threshold · ตัวเลือกชนิดเอกสารมาจาก config (`document_kinds` + `document_types`) · ข้อความหัวเอกสาร = ท่อน `s00` (ท่อนบนสุดของผัง ไม่ใช่จำนวนบรรทัดที่ตั้งเอง)
- ไม่ป้อนข้อความทั้งหน้า (ข้อความในเอกสารไว้ใจไม่ได้) ป้อนเฉพาะท่อนหัวและบรรทัดที่เกี่ยวข้อง
- schema เปลี่ยน (ฟิลด์ใหม่ optional) → `SCHEMA_VERSION` 4.3 + export `schemas/invoice.schema.json` ใหม่ + README

## งานที่ถามโมเดล (ตรงกับ docs/08 หัวข้อ 4 แค่ไหน)

| task | ชนิดคำถาม | ตรงกับ | หมายเหตุ |
|---|---|---|---|
| `doc_type` | choice | T1 | ตัวเลือก = ชนิด + โปรไฟล์จาก config (ผลลอง P0 ใช้ตัวเลือกชุดเดียวกัน) ไม่ถามถ้าไม่มีท่อน `s00` |
| `name_only` | noul (yes/no) | T2 (แคบ) | ค่าในช่องชื่อผู้ขาย/ผู้ซื้อเป็นชื่อล้วนไหม · เดิมทดลองแล้วว่าคำถามกว้าง "ค่าถูกไหม" ตอบผิดเกือบทุกเคส จึงไม่ถาม |
| `missing_hint` | choice | T3 (**ไม่ใช่ตัวเดียวกับในเอกสาร**) | ฟิลด์เงิน/วันที่/เลขภาษีที่ review เป็น `missing`: ให้เลือกค่าที่เป็นไปได้จากบรรทัด OCR (หรือ "ไม่พบ") · ส่วน "ป้ายยอดเงินกำกวม" ใน docs/08 T3 ยังไม่ทำ |
| `unmapped_line` | choice | T4 | รายการ `remark` ชนิด `unmapped` (บรรทัดที่มียอดแต่ไม่มีช่อง): ให้เลือกช่องเงินที่เป็นไปได้ หรือ "คงเป็นหมายเหตุ" |

**ไม่พอร์ตรอบนี้:** `confirm_hints` / `apply_hints` / `fill_confirmed` (P4: เติมค่าลง `data` เมื่อ check เชิงความสัมพันธ์ยืนยัน) เพราะแก้ `data` และพึ่ง `RELATIONAL_CHECKS` ที่ main ยังไม่มี · งาน T5/T6 ที่ docs/08 ระบุ · ปรับเกณฑ์จากผลวัด

## การออกแบบ

- `decision_model/questions.py` `build(...) -> list[dict]` (ที่เดียวที่กำหนดว่าป้อนอะไร) · `options(cfg)` ใช้ร่วมกับสคริปต์ spike
- `decision_model/client.py` `Decider(cfg, backend)` · `SystemOneBackend` (CPU) · ถามทุกลำดับตัวเลือก (เดิม · กลับ · หมุนครึ่ง) เฉลี่ยความน่าจะเป็น บันทึก `agreed` · `make_decider(cfg)` คืน `None` เมื่อปิด
- `schema.py`: `ModelDecision` (task, key, type, answer, probabilities, abstain, orders, agreed, model, instructions, state) · `ExtractionResult.model_decisions` ตัดทิ้งจาก JSON เมื่อว่าง
- `pipeline.build_result` ท้ายสุดหลัง `apply_decision` → `apply_model_decisions(result, raw_text)` (จึงครอบ `extract`, `sections`, service และเดโมพร้อมกัน)
- config `decision_model: {enabled, model, device, tasks}` · CLI `extract --decision-model on|off` ทับ config
- **FastAPI:** `results[].model_decisions` ไหลผ่านโมเดลตอบเดิมอยู่แล้ว (ตรวจด้วยเทสต์) · `review-queue` เพิ่ม `model_hints` ต่อรายการ (task/key/answer/agreed ของ `missing_hint` และ `unmapped_line`) · service เปิดผ่าน config เท่านั้น (child อ่านไฟล์ config เดียวกัน) · **โหลดโมเดลทุกงานเพิ่ม ~ไม่กี่วินาทีบน CPU** (จากผลลอง P0: โหลด ~3 วินาที, ใบละ ~4 วินาที) ซึ่งอยู่ใน `api.timeout_s`
- **OCR demo:** ขั้น "ระดับความมั่นใจ (decision engine)" เพิ่มส่วน "decision model (shadow)" (ตารางคำตอบ ความน่าจะเป็น ลำดับเปลี่ยนคำตอบไหม) · ขั้น "ส่งต่อระบบภายนอก" แสดง `model_hints` · demo เปิด/ปิดตาม config เช่นกัน

## TDD slice

1. schema: `ModelDecision` + `model_decisions` (ว่าง = ไม่มีคีย์) · `SCHEMA_VERSION` 4.3 · export schema + README ผ่านเทสต์ drift
2. `questions.build`: `doc_type` (ตัวเลือกจาก config, ข้ามเมื่อไม่มี `s00`) · `name_only` (เฉพาะช่องที่มีค่า) · `missing_hint` (ค่าที่เป็นไปได้จากบรรทัด + "ไม่พบ", ข้ามฟิลด์ข้อความ) · `unmapped_line` · เปิดทีละ task ผ่าน `tasks` · ไม่ป้อนทั้งหน้า
3. `Decider`: ลำดับตัวเลือก 3 แบบ · เฉลี่ย + `agreed` · noul ถามรวมบน state เดียว · backend ล้ม = ลิสต์ว่าง ไม่ throw
4. `apply_model_decisions` + `make_decider`: ปิด = ผลเหมือนเดิมทุกไบต์ · เปิดด้วย backend ปลอม = แนบ `model_decisions` และ `data/review/decision/status/checks` ไม่เปลี่ยน
5. config + CLI `--decision-model`
6. FastAPI: `results[].model_decisions` ออกใน GET · `review-queue` มี `model_hints`
7. เดโม: `model_decisions_view` (ฟังก์ชันล้วน) + หน้าเว็บ
8. เอกสาร (08, 00, 15, README) + รันบนข้อความจริง 18 ใบด้วย CPU (`extract --decision-model on` ไม่ OCR ใหม่) รายงานเป็นจำนวน

## ไม่อยู่ในรอบนี้

P4 (เติมค่าลง `data`) · T3 ตามนิยามเอกสาร (ป้ายกำกวม) · T5/T6 · ปรับเกณฑ์/ตั้ง threshold · วัดความแม่นยำ (ไม่มีเฉลย) · หน้า `ui/` (Flask) แสดงผลโมเดล

## ผลบนสแกนจริง (2026-12-18, CPU, in-process, ไม่เขียนไฟล์)

รัน `FinanceOCRPipeline.process_raw` กับข้อความ OCR ที่เก็บไว้ 18 ใบ สองครั้งต่อใบ (ปิด/เปิดโมเดล) ตรวจว่าเปิดโมเดลแล้วผลอื่นไม่เปลี่ยน:

| ตัวชี้วัด | ผล |
|---|---|
| ผลเหมือนเดิมทุกไบต์เมื่อไม่นับ `model_decisions` | 18/18 |
| เวลารวม (รวมโหลดโมเดลครั้งเดียว + รัน rules ทั้งสองแบบ) | 170 วินาที ≈ 9 วินาทีต่อใบ |
| คำถามที่ถาม | `doc_type` 18 · `name_only` 27 · `unmapped_line` 35 · `missing_hint` 1 |
| คำตอบพลิกตามลำดับตัวเลือก | `doc_type` 2/18 · `unmapped_line` **9/35** · `name_only` 0/27 · `missing_hint` 0/1 |
| `doc_type` ตรงกับ `document_type` ของกฎ (ใบที่กฎระบุชนิด) | 8/13 |

- เป็นจำนวนคำถาม/ใบ ไม่ใช่ความแม่นยำ (ไม่มีเฉลย) · `missing_hint` ถามแค่ 1 ครั้งเพราะใบจริงส่วนใหญ่ไม่ขาดฟิลด์เงิน/วันที่/เลขภาษีที่หาตัวเลือกได้
- `unmapped_line` พลิกตามลำดับถึง 9 จาก 35 คำถาม จึงเป็นสัญญาณที่เชื่อถือน้อยที่สุดของสี่งาน (ตัวเลือกเยอะและไม่มีคำอธิบายชัด)
