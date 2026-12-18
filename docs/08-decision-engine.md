# Decision model (Jev / Laya / OpenThai-SystemOne): พักไว้ (draft: ยังไม่ทำ)

> **สถานะ (ตรวจกับโค้ด 2026-12-17):** เอกสารนี้เป็นเรื่อง decision *model* (โมเดลที่คืนความน่าจะเป็นของตัวเลือก) ซึ่ง **ยังไม่มีโค้ดบน branch ที่ใช้งาน** (`main` และ `feature/decision-engine-ui`) ไม่ใช่ decision engine แบบกฎล้วนที่ทำแล้ว
> - decision engine แบบกฎ (ไม่ใช้โมเดล) อยู่บน branch `feature/decision-engine-ui`: แพ็กเกจ `src/fin_extractor/decision/` (`engine.py`, `confidence.py`, `signals.py`, `rules/` ฯลฯ), `DecisionResult` ใน `schema.py` (schema 4.2), คีย์ `decision: {mode: shadow, disabled_rules: []}` ใน `configs/default.yaml` และคำสั่ง `fin-extractor decide` ดู [16](16-decision-engine.md) · `main` ยังไม่มีทั้งสองแบบ
> - decision model ที่เคยทดลองรวมถึง P3/P4 (วัดกับกฎเดิม เติมฟิลด์ที่ว่างเฉพาะเมื่อ check เชิงความสัมพันธ์ยืนยันค่าที่โมเดลเสนอ) อยู่บน branch `exp/decision-engine` (มี `decision/__init__.py`, `decision/client.py`, `decision/questions.py`, `scripts/eval/decision_p3.py`, `tests/test_decision.py`, `docs/draft-08-decision-model.md`, `docs/draft-09-decision-engine-confidence-plan.md`) พักไว้ ยังไม่ได้ตัดสินว่าจะรวมกลับ
> - decision model อาจใช้เป็นชั้นเสริมของ decision engine แบบกฎในภายหลัง ตามกฎในหัวข้อ 6

รวมจาก draft-08 (concept) draft-09 (ข้อแย้ง ตัวชี้วัด แผนเป็นขั้น) และ draft-11 (แผน OpenThai-SystemOne) ที่เดิมแยกสามไฟล์ ไฟล์เดิมอยู่ในประวัติ git (`git log --follow -- docs/08-decision-engine.md`)
> ข้อมูลของ Jev/Laya มาจากบล็อกและไดเรกทอรีเป็นหลัก ส่วน SystemOne มาจาก model card ทางการ (อ่านเมื่อ 2026-11-24) ต้องตรวจซ้ำก่อนตัดสินใจ ไม่มีตัวเลขเกณฑ์ในเอกสารนี้โดยตั้งใจ

เอกสารที่เกี่ยวข้อง: การวัดความถูกต้องรายฟิลด์โดยไม่ต้องมีเฉลยทำมือ (ชั้นหลักฐาน ตัวชี้วัด recall/precision ของไฮไลต์) อยู่ที่ [draft-14](draft-14-field-accuracy-no-labels-plan.md) ซึ่งรับช่วงต่อตัวชี้วัดของ draft-09 · `model_conf` และ calibration อยู่ที่ [07](07-handwriting-and-field-confidence.md)

## 1. Decision model คืออะไร

โมเดลที่ **ไม่สร้างข้อความ** แต่รับสถานะที่เป็นโครงสร้างพร้อมคำถามที่กำหนดตัวเลือกไว้ล่วงหน้า แล้วคืนความน่าจะเป็นของแต่ละตัวเลือก

```
input:  state = {ฟิลด์ที่สกัดได้, ผล check, ระดับหลักฐาน}
        question = "หมวดค่าใช้จ่ายคืออะไร"  options = [ค่าเดินทาง, ค่าวัสดุ, ...]
output: {ค่าเดินทาง: p1, ค่าวัสดุ: p2, ...}
```

ตอบได้แค่ตัวเลือกที่กำหนด จึงไม่แต่งค่าใหม่ แต่ **ยังตอบผิดได้**

## 2. ตัวเลือก

| | Jev | Laya | OpenThai-SystemOne |
|---|---|---|---|
| ผู้พัฒนา | TypeSafe AI | Convai Innovations | iApp (OpenThai) |
| รูปแบบ | cloud (early access ราว ก.ย. 2026) | open-weight Apache 2.0 รันในเครื่องได้ | open-weight Apache-2.0 รันในเครื่องได้ |
| ขนาด | ไม่เปิดเผย | ราว 421M (EN) / 322M (multilingual) | 0.8B (text tower Qwen3.5-0.8B-Base, decision head 256 ช่อง ช่อง 255 = abstain), 1.5 GB BF16, GGUF Q8_0/Q4_K_M |
| ชนิดคำถาม | Choice, Score, Yes/No | typed decisions | `choice` (≤255) · `score` (2-10 ระดับ) · `noul` (yes/no) |
| ภาษาไทย | ไม่พบข้อมูล | มีรุ่น multilingual ไม่มีผลวัดไทย | ฝึกไทยต่อ ~5B token มีผลวัดชุดไทย (MASSIVE-th 90.0, Prachathai 98.1) จุดอ่อน banking77 45.4 ไม่มีชุดการเงิน/บัญชี/ภาษี |
| ข้อมูลออกนอกเครื่อง | ใช่ | ไม่ (local) | ไม่ (transformers หรือ Ollama ≥ 0.35) |
| ข้อควรระวัง | ถูกหลอกได้ถ้าข้อมูลเข้าถูกดัดแปลง | zero-shot แม่นกว่าสุ่มไม่มาก ตัวเลขดีมาจากรุ่น fine-tune | ไม่ใช่ reasoning model ไม่ทำเลขคณิต · คำตอบพลิก 5-12% เมื่อสลับลำดับตัวเลือก (มีโหมด order-invariant) · รุ่น Ollama ไม่มี abstain/order-invariant · ECE ที่การ์ดบอกเป็นของชุดผู้พัฒนา ไม่ใช่ของเรา |

ตัวเลขความแม่นที่อ้างทั้งหมดเป็นของผู้พัฒนาบน benchmark ทั่วไป ไม่บอกว่าจะทำได้กับเอกสารบัญชีไทย ต้องวัดเอง SystemOne ตรงโจทย์ที่สุด (local + ไทย + abstain ตรงกับ HITL) Jev ใช้กับสแกนจริงไม่ได้ถ้าห้ามข้อมูลออกนอกเครื่อง

## 3. ตำแหน่งใน pipeline: ท่อนหลัง

ก่อน OCR มีแค่ภาพ แต่ decision model รับข้อความ/โครงสร้าง ไม่รับภาพ จึงวางหลัง validation และ `review` (ระดับหลักฐาน) ซึ่งตรงกับรูปแบบ input ปัจจุบันตำแหน่งนี้มี decision engine แบบกฎอยู่แล้ว (`FinanceOCRPipeline.apply_decision` ท้าย `build_result`) decision model จึงต้องต่อเป็นสัญญาณเพิ่มของชั้นนี้ ไม่แทนที่

```mermaid
flowchart TD
    C["Extract: rules + LLM"] --> D["Validation"]
    D --> E["review (ระดับหลักฐาน)"]
    E --> R["Decision engine แบบกฎ<br/>(ทำแล้ว ดู 16)"]
    R --> F["Decision model<br/>(shadow ก่อน ยังไม่ทำ)"]
    F --> G["Review UI: คำแนะนำ + สีที่เข้มขึ้น"]
    G --> H{"นักบัญชี"}
    H --> I["edit log (Mongo ของ ui/) / edits.json ของเดโม"]
    I -. "วัดว่าโมเดลช่วยจริงไหม" .-> F
```

## 4. งานที่ใช้ได้ (เรียงจากเสี่ยงน้อย)

ทุกงานเป็น **คำแนะนำหรือสัญญาณที่ทำให้เข้มขึ้นได้อย่างเดียว** ไม่เปลี่ยนค่าที่สกัด ไม่ผ่อนระดับหลักฐาน ไม่ข้ามนักบัญชี

| # | งาน | คำถาม | baseline | ปัญหาจริงที่เจอ |
|---|---|---|---|---|
| T1 | จำแนกชนิดเอกสาร | `choice` จากโปรไฟล์ใน `document_types` + `generic` (ป้อนป้ายหัวเอกสาร + ฟิลด์ที่สกัดได้ ไม่ป้อนทั้งหน้า) | `doctypes.classify` | ใบที่ OCR อ่านป้ายหัวเพี้ยนแล้วตกเป็น `generic` |
| T2 | ค่าสมเหตุสมผลไหม | `noul` ต่อฟิลด์ข้อความ เช่น "เป็นชื่อบริษัท/บุคคลไหม" "ผู้ซื้อกับผู้ขายสลับกันไหม" | ระดับ `unverified` | 1306 `vendor.name` เป็นข้อความที่ OCR แต่ง ยังเป็น `unverified` เหมือนชื่อจริง |
| T3 | ป้ายยอดเงินกำกวมหมายถึงช่องไหน | `choice` subtotal/before_vat/vat/total/อื่น | keyword + เลขคณิต | ใช้เฉพาะเมื่อเลขคณิตตัดสินไม่ได้ ห้ามทับผลที่เลขคณิตยืนยันแล้ว |
| T4 | บรรทัดที่ไม่มีช่องรองรับไปช่องไหน | `choice` ฟิลด์ใน schema/โปรไฟล์ หรือ remark | `extract_unmapped` | ข้อมูลสำคัญที่ตกไป remark |
| T5 | แนะนำรหัสบัญชี | `choice` จากผังบัญชี | (ยังไม่มีในระบบ) | ติดผังบัญชีจริงจากฝ่ายบัญชี และจุดอ่อน banking77 |
| T6 | จัดคิวตรวจ / ค่าผิดปกติเทียบประวัติผู้ขาย | `score` | | ต้องมีประวัติจาก ledger / ReviewRecord ก่อน |

**ไม่ทำ:** ตรวจผลรวม/VAT/checksum (กฎทำแล้วแม่นกว่า) · แก้ข้อความ OCR · อ่านข้อความทั้งหน้าแทน rules · ตัดสิน `status` แทน `decide_status`

## 5. ข้อแย้ง (ทำไมไม่ใช่ตัวสร้าง confidence หลัก)

1. **โมเดลไม่เห็นภาพ:** ข้อผิดพลาดหลักคืออ่านภาพผิด (เลขหลักเดียว ลายมือ) บอกไม่ได้ว่า "1" ควรเป็น "7" ตัดสินได้แค่ความสมเหตุสมผลของค่า
2. **ความน่าจะเป็นยังไม่ calibrate กับงานเรา** ต้องวัดเอง
3. **ภาษาไทย:** Laya/Jev ไม่มีหลักฐาน (SystemOne มีของผู้พัฒนาแต่ไม่มีชุดบัญชี)
4. **ตัวเลขที่อ้างกันเชื่อไม่ได้:** ไม่พบการประเมินอิสระของ Jev/Laya บนงานสกัดเอกสาร (ค้น 2026-11-11)
5. **งานเชิงความสมเหตุสมผลหลายอย่างเขียนเป็นกฎได้** (ผู้ซื้อ = ผู้ขาย ชื่อเป็นคำป้าย) และอธิบายได้กว่า ใช้โมเดลเมื่อกฎเขียนไม่ได้เท่านั้น
6. **ถูกหลอกได้:** ป้อนเฉพาะฟิลด์/บรรทัดที่เกี่ยวข้อง ไม่ป้อนข้อความดิบทั้งหน้า

## 6. กฎที่ต้องยึด

1. ทำให้เข้มขึ้นได้ ห้ามผ่อนลง (เขียว/เหลือง → แดงได้ แดง → เขียวไม่ได้ ฟิลด์ที่ไม่มี check ยืนยันห้ามขึ้น `verified` เพราะโมเดลบอกว่า "น่าจะถูก")
2. ไม่ข้ามคน: ทุกใบยังผ่านนักบัญชี คำตอบของโมเดลเป็นคำแนะนำ
3. ไม่ตั้ง threshold แบบเดา: เกณฑ์ต้องมาจากผลวัด
4. นโยบายข้อมูลมาก่อน: cloud (Jev) ใช้ได้ต่อเมื่ออนุญาตส่งเอกสารการเงินออกนอกเครื่อง สแกนจริงห้ามออกนอกเครื่อง
5. มีทางถอย: โมเดลล่ม/ตอบไม่ได้/ตอบผิดรูป ระบบทำงานต่อด้วยระดับหลักฐานเดิม ไม่ล้ม pipeline

## 6b. ผลลอง P0 บน CPU (2026-12-18)

สคริปต์ `scripts/eval/decision_model_spike.py` (เทสต์ `tests/test_decision_model_spike.py`) รัน OpenThai-SystemOne บน **CPU** (float32, ไม่ใช้ GPU) กับข้อความ OCR ที่เก็บไว้ของสแกนจริง 18 ใบ ไม่ OCR ใหม่ งาน T1 จำแนกชนิดเอกสาร ตัวเลือก 11 ตัว (ชนิดใน `document_kinds` + โปรไฟล์ใน `document_types`) ถามสามลำดับตัวเลือก (เดิม · กลับ · หมุนครึ่ง) แล้วเฉลี่ย ป้อนต้นเอกสาร N บรรทัด

| ป้อน (`--lines`) | ต่อใบ | คำตอบเสถียรทุกลำดับ | โมเดลเข้ากันกับชนิดที่ผู้ใช้ระบุ | กฎเข้ากัน | โมเดลตรงกับกฎ (ใบที่กฎระบุชนิด) |
|---|---|---|---|---|---|---|
| 6 | 2.7 วินาที | 14/18 | 15/18 | 10/18 | 6/13 |
| 12 | 4.1 วินาที | 16/18 | 16/18 | 10/18 | 8/13 |
| 24 | 6.8 วินาที | 14/18 | 14/18 | 10/18 | 7/13 |

- **อ่านอย่างระวัง:** เป็นจำนวนใบ ไม่ใช่ความแม่นยำ ชนิดที่ผู้ใช้ระบุ (`doc_types.json`) มีหลายชนิดในใบเดียวบ่อย (เช่น ใบเสร็จรับเงิน/ใบกำกับภาษี) จึงนับ "เข้ากัน" เมื่อ alias/title ของตัวเลือกปรากฏในข้อความที่ผู้ใช้ระบุ ไม่ใช่เฉลยตายตัว กฎไม่ระบุชนิด 5 ใบจากทั้งหมด 18 ใบ
- **ผลไวต่อจำนวนบรรทัดที่ป้อน** (ตัวเลข 6/12/24 เป็นค่าของ spike นี้ ยังไม่ได้ปรับให้เหมาะ) และลำดับตัวเลือกเปลี่ยนคำตอบได้ 2–4 ใบจาก 18 ตามที่ model card เตือน
- **สิ่งที่ยืนยันได้:** รันบน CPU ได้เร็วพอสำหรับงานคำแนะนำ (เฉลี่ยไม่กี่วินาทีต่อใบ) และกับ 5 ใบที่กฎจำแนกชนิดไม่ได้ โมเดลให้คำตอบ **ยังไม่รู้ว่าถูกกี่ใบ** (ต้องมีเฉลยชนิดที่ตรวจแล้ว)
- **ยังไม่ได้ทำ:** T2–T4, P2 (ต่อเข้า schema/pipeline แบบ shadow) และ P3 อย่างเต็ม ผลชุดนี้ไม่พอจะตัดสินว่าควรใช้หรือเลิก ([8](#8-สิ่งที่ต้องตัดสินใจ) ยังรอผู้ใช้)

## 6c. ต่อเข้า pipeline แล้ว (2026-12-18)

P2 (shadow) ทำแล้วบน branch ปัจจุบันภายใต้ชื่อ `decision_model/` และ `ExtractionResult.model_decisions` (schema 4.3) ไม่ใช่ `decision/` ที่เป็นกฎล้วน รายละเอียดและผลบนสแกนจริง 18 ใบดู [22](22-decision-model-plan.md) งานที่ถาม: `doc_type` (T1) · `name_only` (T2 แบบแคบ) · `missing_hint` (T3 ตามแบบ `exp/decision-engine` ไม่ใช่ "ป้ายกำกวม" ในตาราง T3) · `unmapped_line` (T4) · รอบสอง: ถามรายฟิลด์ (`money_label`, `tax_id_owner`, `invoice_no`) และใช้ผลเป็นสัญญาณลดระดับ confidence ได้อย่างเดียว (22) · **ยังไม่ทำ:** P4 (เติมค่าลง `data`), T5/T6, ตั้งเกณฑ์จากผลวัด · ปิดเป็นค่าตั้งต้น (`decision_model.enabled: false`)

## 7. แผนเป็นขั้น (draft: ยังไม่ทำ)

> สถานะ 2026-12-17: ไม่มีขั้นใดทำบน branch ที่ใช้งาน (P0-P3 เคยทดลองบน `exp/decision-engine`) มีจุดหยุด: ไม่ดีกว่าการไม่ใช้โมเดล = หยุด
> **ข้อควรระวังเมื่อจะทำต่อ:** ชื่อที่ออกแบบไว้ด้านล่าง (`decision/{client,questions}.py`, คีย์ config `decision: {enabled, backend, ...}`, ฟิลด์ `decisions` ใน schema, ตัวเลือก `extract --decision on`) ชนหรือใกล้กับของที่มีอยู่แล้วของ decision engine แบบกฎ (แพ็กเกจ `decision/`, คีย์ `decision: {mode, disabled_rules}`, ฟิลด์ `decision` schema 4.2) ต้องตั้งชื่อใหม่ก่อนลงมือ

| ขั้น | งาน | เสร็จเมื่อ |
|---|---|---|
| P0 spike | สคริปต์ใน `scripts/eval/` รันโมเดลบน CPU กับผลสกัดที่เก็บไว้ 18 ใบ (ไม่ OCR ใหม่) ลอง backend systemone และ ollama Q8/Q4 วัดเวลา/หน่วยความจำจริงของเครื่องนี้ (เครื่องเคยดับตอนงาน GPU หนัก) | ตัดสินว่า backend ไหน และ abstain/order-invariant มีจริงตามการ์ดไหม |
| P1 เฉลยเล็ก | T1: ชนิดของ 18 ใบ (ดูด้วยตา) · T2/T3: ใช้ค่าจากหน้า ground truth (`scripts/eval/groundtruth_app.py`) | มีเฉลยของงานที่จะวัด ระบุผู้ยืนยัน |
| P2 shadow | `decision/` + `decisions` (ไม่บังคับ) ใน schema + เทสต์ด้วย backend ปลอม (ไม่โหลดโมเดลใน pytest) + การ์ดในหน้า demo `decisions` ไม่แตะ `review`/`status` | `extract --decision on` เขียน `decisions` โดยผลอื่นเหมือนเดิมทุกไบต์ |
| P3 วัด | เทียบกฎเดิม บน 18 ใบ (เล็กมาก รายงานเป็นจำนวนใบ ไม่ใช่เปอร์เซ็นต์ลอย ๆ) T1: ใบที่ชนิดถูก, ใบที่กฎผิดแต่โมเดลถูกและกลับกัน, abstain · T2: ฟิลด์ที่ชี้แล้วผิดจริง, ฟิลด์ผิดที่ไม่ชี้ · T3: จำนวนครั้งที่ขัดกับเลขคณิต (ต้องเป็น 0) · ทุกงาน: คำตอบพลิกเมื่อสลับลำดับ, reliability diagram แบบหยาบ | ตัดสินจากตัวเลขว่าเปิดงานไหน |
| P4 เปิดเป็นสัญญาณ | ต่อเข้า `build_field_evidence` หรือเป็นสัญญาณเพิ่มของ decision engine แบบกฎ แบบทำให้เข้มขึ้นเท่านั้น วัดต่อเมื่อมีเอกสารใหม่/บันทึกการแก้ของนักบัญชี (edit log ของ `ui/`) | นักบัญชีเห็นสัญญาณและการแก้ถูกเก็บไว้เทียบ |

ออกแบบในโค้ด (เมื่อทำ): `decision/{__init__,client,questions}.py` — `make_decider(cfg)` คืน `None` เมื่อปิด · `Decider.ask(state, questions)` · `questions.py` ที่เดียวที่กำหนดว่าป้อนอะไรเข้าโมเดล (มีเทสต์ว่าไม่ป้อน `raw_text` ทั้งหน้า) · config `decision: {enabled: false, backend: systemone|ollama, model, device: cpu, order_invariant, tasks: [doc_type]}` · ล็อก revision ของโมเดลและบันทึกใน `Decision.model`

## 8. สิ่งที่ต้องตัดสินใจ

| เรื่อง | ใคร |
|---|---|
| ยังต้องการ decision model อยู่ไหม (เมื่อมี decision engine แบบกฎแล้ว) หรือเลิกและลบ branch `exp/decision-engine` | ผู้ใช้ |
| งานแรก (เสนอ T1 แล้ว T2) และงบจำนวนฟิลด์ไฮไลต์ต่อใบ | ทีม / ฝ่ายบัญชี |
| ผังบัญชีจริงสำหรับ T5 | ฝ่ายบัญชี |
| ส่งเอกสารจริงไป cloud (Jev) ได้ไหม · โหลด SystemOne (1.5 GB) ลงเครื่องได้ไหม | องค์กร / ทีม |

## แหล่งข้อมูล

ส่วนใหญ่เป็นบล็อก ใช้เป็นเหตุผลให้ต้องวัดเอง ไม่ใช่หลักฐานว่าดีหรือไม่ดี (ค้น 2026-11-06 ถึง 2026-11-24)

- [iapp/OpenThai-SystemOne (model card)](https://huggingface.co/iapp/OpenThai-SystemOne) · [ไฟล์ในรีโป](https://huggingface.co/iapp/OpenThai-SystemOne/tree/main) · ยังไม่ได้อ่าน `modeling.py`/`formatting.py` และ repo GGUF `iapp/OpenThai-SystemOne-Ollama`
- [Laya AI (eesel)](https://www.eesel.ai/blog/laya-ai) · [Laya System 1 (i-scoop)](https://www.i-scoop.eu/laya-system-1-decision-model/) · [Laya Models (llmreference)](https://www.llmreference.com/model-family/laya)
- [Jev vs LLMs (Towards Data Science)](https://towardsdatascience.com/jev-vs-llms-when-ai-moves-from-generation-to-decision-making/) · [An introduction to Jev](https://levelup.gitconnected.com/an-introduction-to-jev-1d9e35a257c5)
- [laya vs jev benchmark (Wavect)](https://wavect.io/blog/laya-vs-jev-benchmark-ai-startup-moat/) ระบุว่าตัวเลข Jev ยืมจากการวัดอื่น · [TypeSafe: Jev for document item matching](https://dev.classmethod.jp/en/articles/typesafe-jev-cross-match/)
