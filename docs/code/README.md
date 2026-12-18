# เอกสารโค้ดรายไฟล์

อธิบายว่าแต่ละไฟล์ทำงานส่วนไหน หลักการทำงาน อ้างอิงอะไร และเกี่ยวข้องกับไฟล์ใด เขียนจาก branch `feature/decision-engine-ui` ซึ่งมีประวัติครอบคลุมทุก branch ในรีโปยกเว้น `exp/decision-engine` (โค้ดทดลองของ branch นั้นอธิบายแยกท้ายไฟล์ 06)

เอกสารนี้อธิบาย "โค้ดรายไฟล์" ส่วนเอกสารตามหัวข้อ (เหตุผลการออกแบบ ผลวัด) อยู่ที่ `docs/00-…18-*.md` ดู [docs/README.md](../README.md)

**อ่านทุกไฟล์ในที่เดียว: [ALL.md](ALL.md)** (รวม 9 ส่วนด้านล่าง พร้อมสารบัญและดัชนีไฟล์เรียงตามพาธ สร้างด้วย `scripts/docs/build_code_reference.py` ห้ามแก้ตรง ๆ)

## ลำดับอ่าน และขอบเขต

| ไฟล์ | ครอบคลุม | อยู่ในบริการ OCR |
|---|---|---|
| [01-core-io-preprocessing](01-core-io-preprocessing.md) | `cli`, `pipeline`, `schema`, `config`, `paths`, `stages`, `io/`, `preprocessing/`, `configs/default.yaml`, `schemas/` | ใช่ |
| [02-readers-sections](02-readers-sections.md) | `readers/` (ตัวอ่าน OCR), `sections/` (flow หลัก, ชั้นตรวจความครบ, ขั้นอ่านกรอบเลข `combs.py` ซึ่งอยู่ใน flow หลักตั้งแต่ 2026-12-16 ทำให้ `ocr_agree` ไม่เป็น missing เสมอ) | ใช่ |
| [03-regions-layout](03-regions-layout.md) | `sections/regions/` (แบ่งหน้าเป็นส่วน, ตาราง, ตัวหากรอบเลข), `configs/regions/` | ใช่ |
| [04-extraction](04-extraction.md) | `extraction/` (rules, LLM, hybrid, กรอบเลข) | ใช่ |
| [05-validation-evaluation](05-validation-evaluation.md) | `validation/` (checksum, check ข้ามฟิลด์, หลักฐานรายฟิลด์, สถิติ), `evaluation/` (CER, latency, report) | ใช่ ยกเว้น `evaluation/` และ `validation/{evidence_report,stats,field_explain}.py` ซึ่งถูกใช้เฉพาะโดยสคริปต์วัดผล/เดโม (ตามการไล่ import) |
| [06-decision-engine](06-decision-engine.md) | `decision/` (กฎล้วน) และโค้ดทดลองของ branch `exp/decision-engine` | ใช่ (`decision.mode: shadow` ใน configs/default.yaml: แนบผลแต่ไม่เปลี่ยน `status`) ส่วนทดลองไม่อยู่ใน branch นี้ |
| [07-api-deployment](07-api-deployment.md) | `api/` (FastAPI: `/extract`, งาน async `/tasks` + webhook เซ็น HMAC, จำกัดหน้า PDF ด้วย `api.max_pages`), Dockerfile, docker-compose, configs/docker.yaml | ใช่ |
| [08-scripts](08-scripts.md) | `scripts/` (เครื่องมือวัดผลรวม `evaluate_report.py`, สร้างข้อมูลสังเคราะห์, เว็บเดโมเดิม, สร้าง ALL.md) | เครื่องมือ ไม่ใช่ตัวบริการ |
| [09-ui-review](09-ui-review.md) | `ui/` (Flask review UI, ส่งออก ledger เป็น `.xlsx`) | ไม่ใช่ (อยู่นอกขอบเขตตามที่ผู้ใช้ระบุ) |

## ภาพรวมการไหลของข้อมูล

```mermaid
flowchart LR
    A[ไฟล์ภาพ/PDF 1 หน้า] --> API[api/ FastAPI]
    API -->|subprocess| CLI[cli sections]
    CLI --> PRE[preprocessing/ ภาพ final]
    PRE --> REG[sections/regions/ แบ่งส่วน + หากรอบเลข]
    REG --> RD[readers/ OCR ทีละส่วน]
    RD --> COV[sections/coverage ชั้นตรวจความครบ]
    PRE --> CMB[sections/combs.py อ่านกรอบเลข CPU]
    COV --> RAW[(ข้อความดิบ .md)]
    CMB --> CJ[(.combs.json)]
    RAW --> EXT[cli extract: extraction/ rules + LLM]
    CJ --> EXT
    EXT --> VAL[validation/ check + หลักฐานรายฟิลด์]
    VAL --> DEC[decision/ ระดับ confidence รายฟิลด์]
    DEC --> OUT[JSON schema 4.2]
    OUT --> API
```

ขั้น ocr ของ `sections` โหลดตัวอ่านหลักบน GPU ส่วนขั้นอ่านกรอบเลขและชั้นตรวจความครบใช้ CPU ขั้น extract ไม่โหลดโมเดล OCR (สกัดซ้ำจากข้อความดิบได้โดยไม่รัน OCR ใหม่)

## วิธีอ่านแต่ละหัวข้อ

ทุกไฟล์มี 4 ส่วน: **หน้าที่**, **หลักการทำงาน**, **อ้างอิง**, **ความสัมพันธ์**

- **อ้างอิง** มีเฉพาะเอกสารในรีโป และแหล่งที่ตัวโค้ดหรือ docs ของโปรเจกต์อ้างไว้เอง ถ้าไม่มีจะเขียนว่าเป็นการออกแบบเองของโครงงาน แหล่งภายนอกทุกรายการอ้างตามที่โค้ดเขียน ผู้เขียนเอกสารยังไม่ได้ตรวจกับต้นฉบับ
- **ความสัมพันธ์** (เรียกใช้ / ถูกใช้โดย) สร้างจากการวิเคราะห์ `import` ในโค้ดจริงแล้วตรวจกับโค้ดทีละกลุ่ม กราฟอัตโนมัติรุ่นแรกมองไม่เห็น import แบบ lazy ในฟังก์ชัน, import แบบ `from . import x`, และ subprocess (`-m fin_extractor sections`) เมื่อ 2026-12-17 ตรวจซ้ำด้วยการไล่ AST ของทุกไฟล์ใน `src/`, `scripts/`, `ui/` ซึ่งเห็น lazy และ relative import แล้ว ส่วนที่ยังมองไม่เห็นคือ subprocess และ import ผ่าน `sys.path` ระหว่างสคริปต์ (`import review`, `import comb_draw` ใน scripts/demo) ซึ่งเขียนจากการอ่านโค้ด

## ข้อจำกัดที่ต้องรู้

- เขียนด้วยการอ่านโค้ด ไม่ได้รัน OCR และไม่ได้วัดตัวเลขเอง ตัวเลขผลวัดที่ยกมาเป็นของคอมเมนต์หรือ docs เดิม
- ผู้เขียนบางกลุ่มอ่านไฟล์ขนาดใหญ่ไม่ครบทุกบรรทัด และจดไว้ในเอกสารเป็นคำว่า "ยังไม่ได้ตรวจ" (เช่น `ocr_demo_app.py`, `rule_extractor.py`, `evidence.py`, `script_check.py`)
- ไฟล์ทดสอบ (`tests/`) ระบุเป็น "ทดสอบโดย" จากการ import ซึ่งอาจไม่ครบ เทสต์ที่เรียกผ่าน `__init__` ไม่ขึ้นในกราฟ
- เอกสารนี้เขียนตามโค้ด ณ วันที่ 2026-12-16 และตรวจซ้ำ ณ 2026-12-17 (commit 34224d1) เฉพาะเรื่องต่อไปนี้: ทุกไฟล์ที่ track ใน `src/`, `scripts/`, `ui/`, `configs/` (154 ไฟล์ นับด้วย `git ls-files`) มีหัวข้อครั้งเดียวและยังมีอยู่จริง, ความสัมพันธ์ import (ไล่ AST), จำนวนเทสต์ของ `ui/tests`, และค่า `api.*` ใน configs/default.yaml เนื้อหา "หลักการทำงาน" ส่วนอื่นยังเป็นของ 2026-12-16 เมื่อโค้ดเปลี่ยน ต้องแก้เอกสารตามเอง
- นับหัวข้อ: ดัชนีไฟล์ใน ALL.md นับเฉพาะหัวข้อรายไฟล์ ไฟล์ที่อธิบายรวมเป็นกลุ่ม (`ui/app/templates/*.html` 9 ไฟล์, `ui/tests/` 12 ไฟล์, `ui/Dockerfile`/`requirements.txt`/`README.md` 3 ไฟล์) จึงไม่อยู่ในดัชนีทีละไฟล์ ไฟล์นอกขอบเขตข้างต้นที่ไม่มีหัวข้อแยก: `pyproject.toml`, `.dockerignore`
