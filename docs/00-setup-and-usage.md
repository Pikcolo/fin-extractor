# ติดตั้งและวิธีใช้

## ติดตั้ง (เครื่องใหม่ตั้งแต่ clone)

ต้องมี Python 3.10 ขึ้นไป (ทดสอบกับ 3.13) ต้องลง `paddlepaddle` (ตัว framework) **ก่อน** แล้วค่อยลงโปรเจกต์ เพราะขั้น preprocess ใช้ตัวจำแนกทิศของ Paddle (`preprocessing/orient.py`) และ `--engine paddle` ใช้ PaddleOCR ส่วนตัวอ่านค่าตั้งต้น OpenThai ลงเพิ่มตามตาราง "ส่วนเสริม" (`.[all]` ไม่รวม)

```powershell
git clone https://github.com/Pikcolo/fin-extractor.git
cd fin-extractor
python -m venv .venv
.venv\Scripts\activate                 # Windows (Linux/macOS: source .venv/bin/activate)

# 1) paddlepaddle เลือกอย่างใดอย่างหนึ่ง
pip install paddlepaddle-gpu==3.4.0 -i https://www.paddlepaddle.org.cn/packages/stable/cu130/ --extra-index-url https://pypi.org/simple   # มี GPU
pip install paddlepaddle                                                                                                                  # ไม่มี GPU

# 2) โปรเจกต์ (all = paddleocr + vlm + pytest · api = FastAPI ซึ่งเทสต์ของ service ต้องใช้)
pip install -e ".[all,api]"

# 3) ตรวจ
python -c "import paddle; print(paddle.device.is_compiled_with_cuda())"   # ใช้ GPU ต้องได้ True
pytest                                                                     # ต้องผ่านทั้งหมด ไม่ต้องใช้ GPU/Ollama/ข้อมูลในโฟลเดอร์ data
```

- `pytest` เก็บเทสต์จาก `tests/` เท่านั้น (`testpaths` ใน `pyproject.toml`) ตรวจเมื่อ 2026-12-17 ด้วย `.venv`: 758 ผ่าน 1 ข้าม เทสต์ของ service (`tests/test_api*.py`, `test_runner.py`, `test_cli_runner.py`) import FastAPI โดยไม่มี `importorskip` ถ้าลงแค่ `.[all]` จะล้มที่ขั้น import
- extra อื่นใน `pyproject.toml`: `openthai` (ตัวอ่าน OpenThai ดูตารางส่วนเสริม) · `ui` / `ui-test` (หน้ารีวิวสำหรับนักบัญชี ดูหัวข้อ "หน้ารีวิว (Flask UI) และ Docker") · `dev` (pytest)

- `paddlepaddle-gpu` ไม่อยู่บน PyPI ต้องดึงจาก index ของ Paddle และต้องมี `--extra-index-url`
  ไว้ดึงแพ็กเกจ `nvidia-*` (cuBLAS, cuDNN) จาก PyPI ไม่งั้นล้มที่ `nvidia-cudnn-cu13`
  เลือก `cuXXX` ให้ตรงกับ driver (ดู `nvidia-smi` → `CUDA Version`)
- โปรเจกต์ใช้ `opencv-contrib-python` ไม่ใช่ `headless` เพราะ `paddlex` (ที่ PaddleOCR ใช้)
  บังคับรุ่น contrib — สองแพ็กเกจเขียนลงโฟลเดอร์ `cv2` เดียวกัน ห้ามลงคู่กัน
- รันครั้งแรกจะโหลดโมเดลของ Paddle (ช้ากว่าปกติ) เก็บไว้ที่ `models/paddlex/official_models/` **ในโปรเจกต์** (ไม่ commit) ไม่ใช่ `~/.paddlex` โค้ดตั้ง `PADDLE_PDX_CACHE_HOME` ให้เอง (ถ้าตั้งไว้เองก่อนแล้วจะไม่ทับ) ย้ายเครื่องแล้วคัดลอกโฟลเดอร์ `models/` ไปด้วยก็ไม่ต้องโหลดใหม่ ตั้ง
  `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True` เพื่อข้ามการเช็กเซิร์ฟเวอร์โมเดลทุกครั้งที่เริ่ม
  (PowerShell: `$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = "True"`)
- Windows: ใส่ `-X utf8` (`python -X utf8 -m fin_extractor ...`) ถ้าคอนโซลแสดงภาษาไทยเพี้ยนหรือ error `charmap`

### โหลดโมเดล (สคริปต์เดียว)

โมเดลไม่อยู่ใน git (`models/**` ถูก ignore) ใช้สคริปต์นี้โหลดจาก Hugging Face ลง `models/` ตามตำแหน่งที่ `configs/default.yaml` ชี้:

```powershell
python scripts/setup/download_models.py --list      # ดูว่ามีอะไรแล้ว ขนาดเท่าไร (ไม่โหลด)
python scripts/setup/download_models.py             # openthai (2.6 GB) + openthai-text (9 MB) ที่ service ต้องใช้
python scripts/setup/download_models.py --all       # รวม systemone (1.5 GB, decision model ทดลอง docs/08)
python scripts/setup/download_models.py --ollama    # ดึง LLM สกัด qwen2.5:3b ผ่าน ollama ด้วย (ต้องติดตั้ง Ollama ก่อน)
```

ข้ามตัวที่มีไฟล์ครบแล้ว (`--force` โหลดใหม่ · `--dry-run` ดูแผนเฉย ๆ) ต้องมี `huggingface_hub` (มากับ `pip install -e ".[openthai]"`) ไม่รวม torch/paddlepaddle (ต้องเลือกให้ตรง CUDA ของเครื่อง ดูตารางด้านล่าง) และโมเดล Paddle (paddleocr โหลดเองลง `models/paddlex/` ครั้งแรกที่ใช้) ขนาดในตารางวัดจากเครื่องผู้พัฒนา **ยังไม่ได้ทดสอบการดาวน์โหลดจริงด้วยสคริปต์นี้** (ตรวจแล้วเฉพาะ `--list` กับเทสต์ที่ฉีดตัวโหลดปลอม)

### ส่วนเสริม (ตามที่จะใช้)

| สิ่งที่ต้องมี | ใช้กับ | ติดตั้ง |
|---|---|---|
| Ollama + Typhoon OCR | `sections --engine typhoon` | `ollama pull scb10x/typhoon-ocr1.5-3b` |
| Ollama + LLM | การสกัดด้วย LLM (`extract --llm on\|hybrid`) | `ollama pull qwen2.5:3b` (เปลี่ยนรุ่นที่ `llm_extractor.model`) |
| OpenThai 2.0 OCR (iApp, 0.63B) | `sections --engine openthai` (ค่าตั้งต้น) | `pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128` แล้ว `pip install -e ".[openthai]"` และ `hf download iapp/OpenThai2.0-OCR-Markdown --local-dir models/OpenThai2.0-OCR-Markdown` (index cu128 มี torch สูงสุด 2.11; ถ้าลง torch จาก PyPI เฉย ๆ บน Windows จะได้รุ่น CPU) ทดสอบบน RTX 4050 6GB: VRAM สูงสุด ~2.4GB, 1 หน้า ~20 วินาที (รวมโหลดโมเดล) |
| OpenThai 2.1 OCR Markdown | `sections --engine openthai21` (ทดลอง ผลวัดดู [04-openthai-ocr.md](04-openthai-ocr.md) หัวข้อ 6) | ตัวอ่านและ torch ชุดเดียวกับ 2.0 แค่ดาวน์โหลด `hf download iapp/OpenThai2.1-OCR-Markdown-20261118 --local-dir models/OpenThai2.1-OCR-Markdown-20261118` (2.6 GB) VRAM ~1.4 GB |
| OpenThai 2.1 OCR Text (CPU) | ชั้นตรวจความครบของ `sections` (ค่าตั้งต้น `coverage_check.engine` ถ้าไม่มี onnxruntime หรือโมเดลจะข้ามพร้อมข้อความ ไม่ทำให้ flow ล้ม) และ `sections --engine openthai-text` | `pip install onnxruntime pyclipper` (ไม่อยู่ใน extra ใด ต้องลงเอง `readers/openthai_text.py` ต้องใช้ทั้งสองตัว) และ `hf download iapp/OpenThai2.1-OCR-Text-20261118 --local-dir models/OpenThai2.1-OCR-Text-20261118` (9 MB) ไม่ใช้ GPU |
| ฟอนต์ | `scripts/data/make_synthetic_samples.py`, หน้าเว็บเดโม `scripts/demo/ocr_demo_app.py` | **มากับโปรเจกต์แล้ว** ที่ `assets/fonts/` (Sarabun, SIL OFL) ไม่ใช้ฟอนต์ของเครื่อง ไม่ต้องติดตั้ง |

**อะไรอยู่ในโปรเจกต์ อะไรอยู่นอก:**

| ของ | ที่อยู่ | หมายเหตุ |
|---|---|---|
| ฟอนต์ | `assets/fonts/` (commit) | ไม่ใช้ `C:/Windows/Fonts` |
| โมเดล Paddle (detection, recognition, orientation) | `models/paddlex/` (ไม่ commit) | ตั้งผ่าน `PADDLE_PDX_CACHE_HOME` อัตโนมัติ |
| โมเดล OpenThai 2.0 OCR | `models/OpenThai2.0-OCR-Markdown/` (ไม่ commit) | ดาวน์โหลดด้วย `hf download` ตามตารางส่วนเสริม |
| โมเดล OpenThai 2.1 (Markdown, Text) | `models/OpenThai2.1-OCR-Markdown-20261118/` · `models/OpenThai2.1-OCR-Text-20261118/` (ไม่ commit) | ตำแหน่งตั้งที่ `openthai21.model_dir` และ `openthai-text.model_dir` ใน `configs/default.yaml` |
| ไลบรารี Python | `.venv/` | |
| ข้อมูล ผลลัพธ์ cache | `data/` | |
| โมเดลของ Ollama (Typhoon, qwen) | **นอกโปรเจกต์** (ที่เก็บของ Ollama เอง เช่น `~/.ollama`) | Ollama เป็นบริการแยก ย้ายได้ด้วยตัวแปรแวดล้อม `OLLAMA_MODELS` ฝั่งเซิร์ฟเวอร์ของ Ollama โปรเจกต์ตั้งให้ไม่ได้ |

**ใช้ Typhoon API บน cloud แทน Ollama:** คัดลอก `.env.example` เป็น `.env` ใส่ `TYPHOON_API_KEY` แล้วตั้ง `typhoon.provider: openai` และ
`typhoon.base_url: https://api.opentyphoon.ai/v1` (ส่งเอกสารการเงินออกนอกเครื่อง ตรวจนโยบายข้อมูลก่อน) engine อื่น (`openthai*`, `paddle`) กับ `--llm off` ไม่ต้องใช้ทั้ง Ollama และ key

## ข้อมูลตัวอย่าง

ทุกโฟลเดอร์ใต้ `data/` อยู่ใน git เพียงแค่ `.gitkeep` เนื้อหาข้างในถูก `.gitignore` ไว้ (เอกสารจริงอาจมีข้อมูลภาษีและข้อมูลส่วนบุคคล)
หลัง clone จึงไม่มีเอกสารให้รัน มีสองทาง

1. **สแกนจริง:** รับชุดสแกนจากเจ้าของโปรเจกต์นอก git แล้ววางที่ `data/01_input/finance_doc_scan/` (ไฟล์ `.pdf`, `.jpg`, `.png`, `.tif`, `.bmp`, `.webp`)
2. **ชุดสังเคราะห์** (ไม่ต้องรอข้อมูลจริง): `python scripts/data/make_synthetic_samples.py` ได้ใบกำกับภาษีสมมติ 21 ใบพร้อมเฉลยที่ `data/01_input/synthetic/` (วาดด้วยฟอนต์ Sarabun ใน `assets/fonts/` ชุดที่สร้างไว้ก่อน 2026-11-11 ใช้ Tahoma ภาพจึงต่างจากชุดใหม่เล็กน้อย ตัวเลข CER บนชุดสังเคราะห์ในเอกสาร (บันทึกเก่า) มาจากชุด Tahoma เดิม)

## รันครั้งแรก

```powershell
python scripts/data/make_synthetic_samples.py                      # ถ้ายังไม่มีเอกสาร
python -m fin_extractor sections data/01_input/synthetic --engine paddle   # Paddle ทีละท่อน + rules ไม่ต้องใช้ Ollama
```

ได้ผลที่ `data/05_extract/synthetic/paddle/regions-luma/rules/` (ข้อความรายส่วนที่ `04_ocr/synthetic/paddle/regions-luma/` ดูโครงข้างล่าง) และบนหน้าจอจะแสดง status กับผล check ของแต่ละใบ
ตัวโหลดไฟล์กรองเฉพาะนามสกุลภาพ/PDF จึงไม่หยิบ `truth.json` ในโฟลเดอร์เดียวกัน

**ห้ามอ่านทั้งหน้า:** ทุก engine (`openthai` ตั้งต้น · `openthai21` · `openthai-text` · `typhoon` · `paddle`) อ่านทีละท่อนผ่าน `sections` เท่านั้น (ไม่มีคำสั่ง `ocr` แล้ว)
Typhoon ต้องเปิด Ollama ก่อน:

```powershell
python -m fin_extractor sections data/01_input/finance_doc_scan --engine typhoon
```

## โครงเก็บผลลัพธ์

ข้อมูลทุกอย่างอยู่ใต้ `data/` และไม่ถูก commit (เก็บเฉพาะ `.gitkeep`) ตำแหน่งทั้งหมดกำหนดที่เดียวใน `src/fin_extractor/paths.py`
ชื่อไฟล์ผลของทุกขั้นเป็น `<ไฟล์>_p<หน้า>` เหมือนกัน จึงดูไฟล์เดียวข้ามขั้น/ข้าม engine ได้ และลบ engine ที่ไม่ใช้ได้ด้วยการลบโฟลเดอร์เดียว

```
data/
├── 01_input/<dataset>/                         ไฟล์อินพุต (dataset = ชื่อโฟลเดอร์ เช่น finance_doc_scan, synthetic)
├── 02_preprocess/<dataset>/<profile>/          ผล preprocess หนึ่งชุดตั้งค่า (profile ตั้งต้นชื่อ default)
│   ├── final/<ไฟล์>_p<หน้า>.png                ภาพสุดท้ายที่ส่งให้ OCR/VLM ทุกตัว ใช้ร่วมกัน (ไม่ preprocess ซ้ำ)
│   ├── steps/                                  ภาพทีละขั้น (เมื่อใส่ --steps)
│   └── settings.json · manifest.json
├── 03_sections/<dataset>/<profile>/            แบ่งเป็นส่วนจาก final/
│   ├── regions/<ไฟล์>/                         ค่าตั้งต้น (docs/03-regions): 01_normalize … 06_pieces.png · crops/ (ภาพที่ส่ง OCR + index.json) · sections.json · manifest.json
│   ├── layout/<ไฟล์>.json · <ไฟล์>_layout.png  ผังแบบเดิม (--layout sections, docs/03-sections): ผังแบ่ง + ภาพกรอบสี
│   └── images/<luma|flat|bin>/<ไฟล์>/sNN.png   ผังแบบเดิม: ภาพรายส่วนก่อน OCR + index.json
├── 04_ocr/<dataset>/<engine>/                  engine = openthai | openthai21 | openthai-text | typhoon | paddle
│   ├── regions-luma/<ไฟล์>/                    อ่านทีละท่อน (ค่าตั้งต้น): .md .sections.json (รวมกรอบบล็อกของ OpenThai) .chunks.json (ที่มาของแต่ละท่อน) .combs.json (ผลอ่านกรอบเลข) .coverage.json · .split.json (ชั้นตรวจความครบ)
│   └── <luma|flat|bin|color>/<ไฟล์>/           อ่านทีละ section ของผังแบบเดิม
├── 05_extract/<dataset>/<engine>/<วิธี>/<extractor>/<ไฟล์>_p<หน้า>.json   ผลตาม schema (extractor = rules | llm | hybrid) + manifest.json
├── 06_decide/<dataset>/                        ผลของ `decide --out` (ชื่อโฟลเดอร์เป็นข้อตกลงในเอกสาร ไม่ได้กำหนดใน paths.py ดู docs/16-decision-engine.md)
└── etc/                                        งานที่ข้าม engine/ข้ามไฟล์
    ├── compare/<เลขไฟล์>/                      เทียบรายไฟล์ + ค่าอ้างอิงที่คนอ่านจากภาพ
    ├── groundtruth/<dataset>/<ไฟล์>.json       ค่าที่ถูกตามเอกสาร คนกรอกในเครื่อง (scripts/eval/groundtruth_app.py)
    ├── field_evidence/<dataset>/               รายงานหลักฐานรายฟิลด์ (scripts/eval/field_evidence_report.py)
    ├── combs/                                  thumbnail ผู้สมัครกรอบเลข (scripts/eval/measure_combs.py ค่าตั้งต้นของ --out)
    └── demo/<งาน>/                             ผลของหน้าเว็บเดโม
```

**โฟลเดอร์ย่อยต่อไฟล์:** ถ้ารันหนึ่งครั้งมีไฟล์อินพุต **มากกว่า 2 ไฟล์** ผลของแต่ละไฟล์ (`02_preprocess/…/final/` และ `steps/`, `04_ocr/…/<วิธี>/`, `05_extract/…/<extractor>/`) จะอยู่ในโฟลเดอร์ย่อยชื่อไฟล์ เช่น `04_ocr/finance_doc_scan/openthai/regions-luma/BRWAC50DE3689DA_001312/BRWAC50DE3689DA_001312_p1.md` ถ้าไม่เกิน 2 ไฟล์ (เช่นลองไฟล์เดียว) จะวางตรง ๆ ใต้โฟลเดอร์นั้น ค่า 2 อยู่ที่ `NEST_OVER` ใน `src/fin_extractor/paths.py` ตัวอ่าน (`extract`, สคริปต์เทียบ) หาได้ทั้งสองแบบ ผลที่ปนกันจึงอ่านได้ และ `manifest.json` ใช้พาธ `<ไฟล์>/<ไฟล์>_p1.json` ในช่อง `output`

| คำสั่ง | เขียนที่ | ข้างใน |
|---|---|---|
| `preprocess` | `data/02_preprocess/<dataset>/<profile>/` | `final/` ภาพสุดท้าย + `<ไฟล์>_p<หน้า>.meta.json` (มุมหมุน มุมเอียง `orientation_error` ฯลฯ), `steps/` เมื่อใส่ `--steps`, `settings.json` (ค่าที่ทำให้ได้ภาพนี้), `manifest.json` |
| `sections` ขั้น ocr | `data/04_ocr/<dataset>/<engine>/<วิธี>/<ไฟล์>/` | `.sections.json` (ผลรายส่วน + `blocks` กรอบบล็อกของ OpenThai) · `.md` (ต่อทุกส่วน + ข้อความเสริมจากชั้นตรวจความครบ) · `.chunks.json` (ท่อนข้อความ ↔ ภาพ section) · `.combs.json` (ผลอ่านกรอบเลขบน CPU จาก `sections/combs.py` ขั้น extract อ่านไปเติมฟิลด์) |
| `extract` (หรือ `sections` ขั้น extract) | `data/05_extract/<dataset>/<engine>/<วิธี>/<extractor>/` (อ่านข้อความจาก `data/04_ocr/<dataset>/<engine>/<วิธี>/`) | `<ไฟล์>_p<หน้า>.json` ตาม `schemas/invoice.schema.json` + `manifest.json` |
| `sections` ขั้น layout (หรือคำสั่ง `regions`) | `data/03_sections/<dataset>/<profile>/regions/<ไฟล์>/` | ภาพแต่ละขั้น · `crops/` ภาพที่ส่ง OCR · `sections.json` (ผัง) · `manifest.json` (QR ที่ถอดได้ ท่อนที่ไม่ส่ง) |
| `sections --layout sections` (รันทีละขั้นด้วย `--to layout\|images\|ocr`) | `data/03_sections/<dataset>/<profile>/` | ผังแบบเดิม: `layout/<ไฟล์>.json` + `_layout.png` และ `images/<luma\|flat\|bin>/<ไฟล์>/` ภาพย่อยแยกโฟลเดอร์ตามวิธี (ขั้นอ่านเขียนที่ `04_ocr/<dataset>/<engine>/<วิธี>/` ขั้นสกัดที่ `05_extract/…`) |

- **engine** ในชื่อโฟลเดอร์ = ค่าของ `--engine` (`openthai` `openthai21` `openthai-text` `typhoon` `paddle`) · **วิธี** = `regions-luma` (ค่าตั้งต้น) หรือ `--variant` ของผังแบบเดิม (`luma` `flat` `bin` `color`) · **extractor**: `llm` เมื่อใช้ LLM สกัด, `hybrid` เมื่อ `--llm hybrid`, ไม่งั้น `rules`
- **OCR ครั้งเดียว สกัดได้หลายแบบ:** ขั้น ocr เก็บข้อความรายส่วนไว้ที่ `04_ocr/<dataset>/<engine>/<วิธี>/` แล้ว `extract --engine <ตัวเดิม>` สกัดซ้ำจากข้อความนั้น (เปลี่ยน rules ↔ LLM, แก้ขั้นสกัดแล้วลองใหม่) **โดยไม่อ่านภาพและไม่ใช้ GPU**
- **ภาพ preprocess ใช้ร่วมกันทุก engine:** ถ้าตั้งค่า preprocess เปลี่ยนจากที่เก็บไว้ ระบบจะไม่ปนภาพคนละตั้งค่า ให้ใช้ `--profile <ชื่อใหม่>` หรือ `--force` (ล้างโฟลเดอร์ profile นั้นแล้วทำใหม่)
- รันซ้ำด้วยอินพุตและวิธีเดิมจะเขียนทับ `extract --out <โฟลเดอร์>` อ่านข้อความจาก `<โฟลเดอร์>/04_ocr/<วิธี>/` และเขียนผลที่ `<โฟลเดอร์>/05_extract/<วิธี>/<extractor>/` แทน (`sections` ไม่มี `--out`)
- `manifest.json` เขียนตอนจบ ถ้ารันล้มกลางทางจะมี `"status": "failed"` พร้อมไฟล์ที่ทำเสร็จแล้ว

## คำสั่ง

| คำสั่ง | ขั้นที่ทำ | ผลลัพธ์ |
|---|---|---|
| `python -m fin_extractor preprocess <input> [--profile P] [--steps] [--force] [--orientation 0\|90\|180\|270] [--out DIR]` | 1 → 2 (`--orientation` สั่งมุมหมุนเองแทนตัวตรวจทิศ ทำใหม่ไฟล์นั้นทันทีและไม่เก็บลง `settings.json` · `--out` = โฟลเดอร์ profile เอง) | `data/02_preprocess/<dataset>/<profile>/` |
| `python -m fin_extractor extract <input> [--engine openthai\|openthai21\|openthai-text\|typhoon\|paddle] [--variant regions-luma\|luma\|flat\|bin\|color] [--llm off\|on\|auto\|hybrid] [--only 1309 …]` | 5 (สกัดซ้ำจากข้อความรายส่วนที่มี ไม่อ่านภาพ) | `data/05_extract/<dataset>/<engine>/<วิธี>/<extractor>/` |
| `python -m fin_extractor sections <input> [--variant luma\|flat\|bin\|color] [--engine openthai\|openthai21\|openthai-text\|typhoon\|paddle] [--from ขั้น] [--to ขั้น] [--only 1309 …] [--redo] [--no-coverage-check] [--layout regions\|sections] [--table-mode whole\|cells\|bands\|rows] [--max-piece-frac F] [--fill-aware] [--dotted-rules] [--no-mask-codes] [--trim-sections all\|text-lr] [--drop-empty-rows] [--llm off\|on\|auto\|hybrid] [--profile P]` | flow หลัก: preprocess → layout → images → ocr (+ ชั้นตรวจความครบ + อ่านกรอบเลขบน CPU) → extract (`--llm` ส่งต่อให้ขั้น extract ค่าตั้งต้น `off` = rules อย่างเดียว) (ชื่อขั้นใน `--from`/`--to`: `preprocess` `layout` `images` `ocr` `extract`) ผังค่าตั้งต้น `regions` (ไม่มีขั้น images ผลที่ `<engine>/regions-luma/`) · `--no-coverage-check` ปิดชั้นตรวจความครบ · `--layout sections` = ผังแบบเดิม ตัวเลือก `--variant` `--table-mode` `--max-piece-frac` `--fill-aware` `--dotted-rules` `--no-mask-codes` `--trim-sections` `--drop-empty-rows` ใช้กับแบบเดิมเท่านั้น (เขียนทีละ variant ต่อการรัน) | `data/02_preprocess` … `data/05_extract` ตามขั้น |
| `python -m fin_extractor regions <input> [--only 1307 …] [--no-debug-images] [--profile P]` | ขั้น 3 (ผัง regions ค่าตั้งต้นของ `sections`) รันขั้นนี้อย่างเดียว: region (แถบตามเส้น/ช่องว่าง) + ตาราง → ช่อง + key/value + ระบาย QR จากภาพ final (CPU ไม่ OCR ไม่แตะผังเดิม) ตั้งค่าที่ `configs/regions/` ดู [03-regions.md](03-regions.md) | `data/03_sections/<dataset>/<profile>/regions/` |
| `python -m fin_extractor compare <input> [--engine openthai] [--variants luma flat bin color regions-luma] [--out ไฟล์.md]` | — | ตารางเทียบผลสกัดข้ามวิธี (ค่าตั้งต้น `luma flat bin`) พิมพ์ที่หน้าจอ (ใส่ `--out` เขียน .md ด้วย) แถวที่เทียบไม่แฟร์ถูกติดธงและไม่นับในยอดรวม |
| `python -m fin_extractor decide <ไฟล์ผล.json หรือโฟลเดอร์ผล> [--out DIR] [--mode shadow\|enabled] [--disable-rule NAME …] [--no-candidates]` | หลังขั้น 5 (ไม่ OCR ใหม่) | decision engine: confidence รายฟิลด์จากผลสกัดที่เก็บไว้ ไม่ใส่ `--out` = พิมพ์สรุปอย่างเดียว · `--mode` ค่าตั้งต้นตาม `decision.mode` ใน config (`shadow`) · `--disable-rule` ปิดกฎทีละข้อเพื่อทำ ablation · `--no-candidates` ไม่อ่านผล `rules/` `llm/` ข้างกัน รายละเอียดใน [16-decision-engine.md](16-decision-engine.md) |
| `python -m fin_extractor schema` | — | `schemas/invoice.schema.json` (generate จาก `schema.py` ห้ามแก้ไฟล์ตรง ๆ) |
| `pytest` | รันเทสต์ | |

ตัวเลือกของ `sections` ที่เกี่ยวกับสิ่งที่ส่งเข้า OCR:

| ตัวเลือก | ความหมาย |
|---|---|
| (ค่าตั้งต้น) ชั้นตรวจความครบ · `--no-coverage-check` ปิด | หลังขั้น ocr ให้ OpenThai 2.1 Text (CPU, `coverage_check` ใน config) อ่านภาพย่อยซ้ำ ภาพที่ตัวอ่านหลักอ่านไม่ครบ: แยกซ้าย/ขวาให้ตัวอ่านหลักอ่านใหม่ หรือแนบข้อความเสริมใน `.md` ไม่มี onnxruntime/โมเดลก็ข้าม ([04-openthai-ocr.md](04-openthai-ocr.md)) |
| (ผังแบบเดิม ค่าตั้งต้น) ระบาย QR/บาร์โค้ด · `--no-mask-codes` ปิด | หา QR/บาร์โค้ดแล้วระบายขาวก่อนแบ่ง ไม่ส่งเข้า OCR ข้อความในรหัสเก็บใน `masked_codes` ของผัง ([03-sections.md](03-sections.md)) |
| `--trim-sections all\|text-lr` | หดกรอบส่วนให้เหลือแค่ข้อความ วัดกับ OpenThai แล้วไม่ดีขึ้นทั้งสองแบบ จึงไม่เปิดเป็นค่าตั้งต้น ([03-sections.md](03-sections.md)) |

**หน้าเว็บลอง OCR ทีละขั้น** (`scripts/demo/ocr_demo_app.py`): อัปโหลดเอกสาร 1 ไฟล์ แล้วดูผลทุกขั้นของ flow หลัก (preprocess → ผังแบ่งส่วนพร้อมภาพกลางทาง → กรอบเลขภาษี (อ่านบน CPU ป้อนข้อความเอกสารและขั้นสกัด) → ภาพรายส่วน → OCR ทีละส่วน → บรรทัด → ฟิลด์ → check/สถานะ → ระดับความมั่นใจ (decision engine: ระดับ เหตุผล สัญญาณ ค่าแนะนำรายฟิลด์) → ตรวจ/แก้รายฟิลด์ → ส่งต่อระบบภายนอก (คิวรอตรวจ · webhook · ลำดับ engine สำรอง · ท่อนที่จะเข้าตัวกระตุ้นอ่านซ้ำ ตามที่ API จะเห็น ไม่ส่งออกจริง) → JSON) คลิกรหัสส่วนเพื่อตามส่วนนั้นข้ามทุกขั้น

```bash
python -X utf8 scripts/demo/ocr_demo_app.py          # เปิด http://127.0.0.1:8766 (เฉพาะเครื่องนี้)
```

- ขั้นกรอบเลขมีรายการเลือกโหมด (หน้าเว็บเลือกได้ `auto` ตัดสินจากป้ายข้างกรอบเลข + รูปเลข | `off` | `tax_id` ถือว่าทุกกรอบเลขเป็นเลขภาษี; `document_fields.<key>` ตั้งได้เฉพาะใน config `combs.mode`; `combs.enabled: false` = `off`) เปลี่ยนแล้วรันเฉพาะขั้นกรอบเลขใหม่ ผลและเหตุผลต่อกรอบเลขแสดงในตารางของขั้นและในคำใบ้หน้าตรวจ (รายละเอียด docs/05-extraction.md) · ขั้นกรอบเลขหากรอบเลขช่องตัวเลขทุกกรอบเลขในภาพ (ไม่ผูกแบบฟอร์ม โครงสร้างกลุ่มตรวจจากภาพ) แล้ว **อ่านอัตโนมัติ** ทั้งแถวของแต่ละกรอบเลขด้วยตัวอ่านบรรทัด OpenThai2.1 (ONNX, CPU เท่านั้น, `readers/cell.py`, ทีละภาพใต้ล็อกงานเดิม) ผลเข้าเอกสารสองทาง: ข้อความเลข 13 หลักถูกต่อท้ายส่วนที่กรอบเลขอยู่ในขั้น "รวมข้อความ" และผลอ่านถูกส่งให้ขั้น "สกัดฟิลด์" เติม `vendor/buyer.tax_id` ที่ว่างหรือไม่ผ่าน checksum (ไม่แทนที่ค่าที่ผ่านอยู่แล้ว; คำใบ้ "เติมจากกรอบเลข" ขึ้นที่หน้าตรวจ ที่มา `comb`) เอกสารไม่มีกรอบเลข = ไม่เปลี่ยนอะไร ปิดทั้งหมดที่ `combs.enabled: false` ใน `configs/default.yaml` · ปุ่ม **อ่านกรอบเลขใหม่ (CPU)** แค่รันการอ่านซ้ำ (ไม่รันขั้นรวมข้อความ/สกัดใหม่) และอัปเดตคำใบ้ที่ขั้นตรวจ · กติกาและตัวเลขที่วัด: [05-extraction.md](05-extraction.md) หัวข้อ "เลขภาษีจากกรอบเลขช่องตัวเลข"
- ข้อจำกัดที่ยังเหลือ: ทดลองจริงบนหน้า 1307/1321/1323 เท่านั้น · ตัวอ่านหลักของ demo (อาจเป็น GPU) ยังไม่ได้ลองกับภาพแถว จึงอ่านกรอบเลขด้วยตัวอ่านบรรทัด CPU เสมอ · CLI `extract` ไม่อ่านภาพหน้า จึงไม่อ่านกรอบเลขเอง แต่อ่านผลที่ขั้น ocr ของ `sections` เก็บไว้เป็น `<ไฟล์>_p1.combs.json` (`load_combs`) มาเติมฟิลด์ ถ้าไม่มีไฟล์นี้ = ไม่เติมจากกรอบเลข
- ขั้นตรวจมีส่วน **หลักฐานรายฟิลด์**: ตารางว่าแต่ละฟิลด์ตรวจข้ามด้วย check อะไรได้ ผลในเอกสารนี้ และยอดนับรวมจากรายงาน 18 ใบ (`/api/job/<งาน>/field-evidence` อ่าน JSON อย่างเดียว) ต้องสร้างรายงานก่อนด้วย `scripts/eval/field_evidence_report.py <ชุดข้อมูล>` ถ้าไม่มีจะแสดงคำสั่งให้แทน
- ตั้งค่าเป็นค่าตั้งต้นของ `sections` ให้เอง (`FLOW_DEFAULTS` ในสคริปต์: ผัง regions) เลือกได้แค่ตัวอ่านและวิธีสกัด ผังแบบเดิมยังดูได้โดยเปลี่ยน `FLOW_DEFAULTS["layout"]` เป็น `"sections"`
- ตัวเลือก **สกัดฟิลด์**: rules อย่างเดียว (ค่าตั้งต้น) · hybrid · winner เหมือน `extract --llm off|hybrid|on` (ต้องเปิด Ollama และมีโมเดลตาม `llm_extractor.model`) ขั้นสกัดแสดงค่าที่ต่างจาก rules อย่างเดียวพร้อมที่มา ค่าที่ด่านของ hybrid ปัดตก และแจ้งเมื่อเรียก LLM ไม่ได้ (ถอยไปใช้ rules) ค่าจาก LLM มีป้าย "LLM" ทั้งในขั้นสกัดและหน้าตรวจ · **ทั้ง 3 แบบ เทียบกัน** = สกัด rules / hybrid / winner จากข้อความชุดเดียวกัน แสดงสรุปต่อแบบ (สถานะ ฟิลด์ขาด check ค่าที่ไม่พบในข้อความ ค่าที่ด่านปัดตก เวลา) และค่ารายฟิลด์ข้างกัน ฟิลด์ที่ได้ค่าต่างกันขึ้นก่อน ขั้นตรวจ/แก้และ JSON ใช้ rules ก่อน กด "ใช้แบบนี้" เพื่อสลับโดยไม่สกัดใหม่
- หัวหน้าเว็บแสดง branch/commit ที่เซิร์ฟเวอร์เปิดมา หน้าเว็บอ่านไฟล์ครั้งเดียวตอนเริ่ม **สลับ git branch แล้วต้องรีสตาร์ตเซิร์ฟเวอร์**
- `scripts/demo/comb_view_app.py` (พอร์ต 8767, CPU อย่างเดียว ไม่มีตัวเลื่อนปรับค่า) หน้าเว็บเล็กดูผลตัวตรวจกรอบเลขบนภาพ final ทีละหน้า ใช้ `scripts/demo/comb_draw.py` วาดกรอบร่วมกับ `ocr_demo`
- ขั้นตรวจ/แก้: ช่องชื่อ ที่อยู่ รายละเอียดรายการ และฟิลด์ข้อความของโปรไฟล์ใช้กล่องหลายบรรทัด
- ขั้น **OCR ทีละส่วน** วาดกรอบบล็อกที่ OpenThai บอกเองว่าอ่านจากตรงไหน (กรอบ + ชนิด เช่น Text/Table มากับคำตอบของโมเดล `ReadResult.blocks`) ตรงที่มีข้อความแต่ไม่มีกรอบ = ไม่ได้อ่าน · flow หลักเก็บกรอบไว้ใน `.sections.json` (`blocks`) ด้วย ตัวอ่านอื่นไม่มีกรอบ
- ขั้น **ตรวจ/แก้รายฟิลด์** (`scripts/demo/review.py`): เรียงฟิลด์ตามที่ควรตรวจก่อน (ขัดแย้ง → หาไม่เจอ → ไม่มีตัวยืนยัน → ยืนยันแล้ว) พร้อมเหตุผลเป็นคำพูดจากหลักฐานที่ระบบมี (ไม่ใช้ decision engine) แก้ค่า/รายการสินค้าแล้วตรวจใหม่ทันทีผ่าน `FinanceOCRPipeline.assess` บันทึกได้เป็น `corrected.json` (ผลหลังแก้) + `edits.json` (ค่าเดิม → ค่าที่แก้) ในโฟลเดอร์งาน
- ขั้นที่โหลดโมเดล (preprocess ที่ใช้ตัวตรวจทิศของ Paddle และ OCR) รันใน `scripts/demo/ocr_demo_worker.py` แยก process รันได้ทีละงาน ใช้หน้าแรกของ PDF
- ผลแต่ละงานอยู่ที่ `data/etc/demo/<งาน>/` (ไม่ commit) ใช้ฟังก์ชันเดียวกับ pipeline จริง ไม่ได้เขียนตรรกะใหม่

ตัวเลือกของ `extract`:

| ตัวเลือก | ความหมาย |
|---|---|
| `--engine` | ตัวอ่านที่สร้างข้อความรายส่วน (`openthai` ตั้งต้น · `openthai21` · `openthai-text` · `typhoon` · `paddle`) อ่านจาก `04_ocr/<dataset>/<engine>/<วิธี>/` |
| `--variant regions-luma\|luma\|flat\|bin\|color` | ภาพรายส่วนแบบที่ใช้ตอนอ่าน (`regions-luma` ตั้งต้น = flow หลัก · ที่เหลือ = ผัง section แบบเดิม) ผลเขียนที่ `05_extract/…/<วิธี>/<extractor>/` |
| `--llm off\|on\|auto\|hybrid` | `off` = rules อย่างเดียว (ตั้งต้น) · `on`/`auto` = rules และ LLM สกัดแยก เลือกชุดที่ check ดีกว่า · `hybrid` = rules นำ LLM เติมเฉพาะช่องที่ยังไม่เสร็จ (ผลลง `…/hybrid/`) |
| `--profile` | ชื่อชุดตั้งค่า preprocess (ใช้หาไฟล์ ไม่แตะภาพ) |
| `--only` | สกัดเฉพาะไฟล์ที่ชื่อลงท้ายด้วยเลขเหล่านี้ เช่น `--only 1309 1310` (ไม่ใส่ = ทุกไฟล์) |
| `--keep-raw` | เก็บข้อความดิบใน JSON ผลสุดท้ายด้วย (ตั้งต้นเก็บเฉพาะใน `04_ocr/…`) |
| `--out` | โฟลเดอร์เอง: อ่านข้อความจาก `<out>/04_ocr/<วิธี>/` เขียนผลที่ `<out>/05_extract/<วิธี>/<extractor>/` |
| `--config` | YAML ที่ override `configs/default.yaml` (วางก่อนชื่อคำสั่ง) |
| `-v` | แสดง log (วางก่อนชื่อคำสั่ง เช่น `python -m fin_extractor -v extract ...`) |

## Script วัดผล

ไม่ใช่ส่วนของ pipeline ใช้สร้างข้อมูลทดสอบและเทียบผลสกัด พาธในตารางนับจาก `scripts/` (โฟลเดอร์ย่อย: `data` · `demo` (หน้าเว็บเดโม ดูหัวข้อก่อนหน้า) · `eval` (05))

สคริปต์วัดผลแบบอ่านทั้งหน้า (`eval/benchmark.py`, `eval/compare_modes.py`, `ocr/benchmark_cer.py`, `ocr/visualize_bbox.py`, `ocr/oxr/*`, `preprocess/benchmark_preprocessing.py`, `preprocess/benchmark_real_scans.py`, `preprocess/organize_preprocess_results.py`, `preprocess/make_preprocess_notebooks.py`) และ `sections/make_section_layouts.py` · `make_clean_sections.py` · `run_sections.py` ลบแล้ว (อยู่ในประวัติ git ถึง commit f6cc6eb) ผลวัดที่สร้างไว้ในเอกสารเป็นบันทึกของรอบนั้น

| Script | ทำอะไร | ต้องมีมาก่อน | ผลลัพธ์ |
|---|---|---|---|
| `data/make_synthetic_samples.py` | สร้างใบกำกับภาษีสังเคราะห์ 21 ใบ พร้อมเฉลย | — | `data/01_input/synthetic/` (ภาพ + `truth.json`) |
| `eval/compare_file.py <เลขไฟล์>` | เทียบผลสกัดของไฟล์เดียวรายฟิลด์ ข้าม engine/extractor (ไม่ใช้ GPU) มีคอลัมน์อ้างอิงถ้าใส่ `reference.json` | ผล `extract` ของแต่ละ engine | `data/etc/compare/<ไฟล์>/` |
| `eval/groundtruth_app.py <input>` | หน้าเว็บในเครื่อง (`127.0.0.1` เท่านั้น) กรอก ground truth: ภาพเอกสารคู่ฟอร์มฟิลด์ เติมค่าจากผลสกัด (`--prefill`, ค่าตั้งต้น `openthai/regions-luma/rules`) คนยืนยันหรือแก้ ช่องที่ต่างจากระบบเป็นสีเหลือง | ภาพ final + ผล `extract` | `data/etc/groundtruth/<dataset>/<ไฟล์>.json` |
| `eval/summarize_extract.py <โฟลเดอร์ผล>… [--detail]` | สรุปผล `extract` หลายชุด (เช่น rules / llm / hybrid) เทียบกันโดยไม่ต้องมีเฉลย: สถานะ, ฟิลด์ขาด, check, ค่าที่ไม่พบในข้อความ, conflict, ฟิลด์จาก LLM, ค่าที่ด่านปัดตก `--detail` = รายใบ | ผล `extract` | พิมพ์ตาราง Markdown |
| `eval/score_groundtruth.py <input> [--runs …] [--by-field]` | ให้คะแนนผลสกัดทุกชุดเทียบ ground truth ที่ตรวจเสร็จ: accuracy = ถูก / ช่องที่เอกสารมีค่า, ผิด, ไม่ได้ค่า, ใส่เกิน พิมพ์แค่จำนวนนับ ไม่พิมพ์ค่า | ground truth + ผล `extract` | `data/etc/groundtruth/<dataset>/score.md` |
| `eval/field_evidence_report.py <dataset> [--engine openthai] [--variant regions-luma] [--extractor hybrid]` | นับหลักฐานรายฟิลด์รายชนิดเอกสารจากผลสกัดที่เก็บไว้ (อ่าน JSON อย่างเดียว ไม่มีเฉลย): มีค่าไหม ระดับ `review` อะไร ตรวจด้วย check ชนิดไหน ผ่าน/ไม่ผ่าน/ไม่มี check มีการอ่านอิสระมาเทียบไหม ติดธงฟิลด์ที่ `verified` โดยไม่มี check อิสระ และฟิลด์ที่เติมจากกรอบเลข (ตรรกะใน `validation/evidence_report.py` ไม่ใช่ตัวชี้วัดความถูก) | ผล `extract` | `data/etc/field_evidence/<dataset>/report.md` + `report.json` |
| `eval/evaluate_report.py <โฟลเดอร์อินพุต> --run openthai/regions-luma/hybrid [--cer-ref DIR --cer-hyp DIR] [--latency ไฟล์]` | ตารางผลวัดลงเล่ม: field accuracy (ต้องมี ground truth) + CER + latency ของชุดผลสกัดหนึ่งชุด ไม่มีเฉลย CER/latency = รายงานว่าไม่มีข้อมูล ตรรกะอยู่ใน `fin_extractor.evaluation` | ผล `extract` (+ ground truth ถ้ามี) | พิมพ์ที่หน้าจอ |
| `eval/script_check_report.py <โฟลเดอร์ 04_ocr/…/regions-luma> [--examples N]` | นับความผิดปกติเชิงโครงสร้างของข้อความที่ตัวอ่านตอบ ทุกท่อนใน `.chunks.json` (CPU ไม่อ่านภาพ ไม่มีเฉลย บอกจำนวนจุดผิดปกติ ไม่ใช่จำนวนที่อ่านผิด) ตรรกะใน `validation/script_check.py` | ผล ocr | พิมพ์ที่หน้าจอ |
| `docs/build_code_reference.py` | รวม `docs/code/01-…09-*.md` เป็นไฟล์เดียว `docs/code/ALL.md` | ไฟล์รายกลุ่มใน `docs/code/` | `docs/code/ALL.md` |
| `eval/edit_rates.py [--root data/etc/demo]` | อัตราที่คนตรวจแก้ค่าของแต่ละระดับหลักฐานจาก `edits.json` ที่หน้าตรวจ/แก้บันทึกไว้ (ขอบล่างของอัตราผิดจริง ไม่ใช่เฉลย) | `edits.json` จากหน้าเว็บ demo | stdout |
| `eval/measure_combs.py <โฟลเดอร์ภาพ final> [--only …] [--out DIR] [--min-pieces 4]` | วัดผู้สมัครช่องกรอบเลขบนภาพ final ทุกหน้า (CPU อ่านแค่ PNG) พิมพ์ตารางและบันทึก thumbnail ให้ตรวจด้วยตา ตรรกะใน `sections/regions/comb_measure.py` (ตัววัดเฟส 0 ของแผนเดิม ไม่ใช่ตัวตรวจที่ใช้งาน ตัวตรวจคือ `comb_contour.py`) | ภาพ final ของ `preprocess` | thumbnail ใน `--out` |

ตัวอย่างแผนทดลองเทียบ engine บนสแกนจริง (ทุกตัวอ่านทีละท่อนจากผังและภาพชุดเดียวกัน):

```powershell
python -m fin_extractor sections data/01_input/finance_doc_scan                      # OpenThai → 05_extract/finance_doc_scan/openthai/regions-luma/rules/
python -m fin_extractor sections data/01_input/finance_doc_scan --engine typhoon     # → 05_extract/finance_doc_scan/typhoon/regions-luma/rules/ (ข้ามขั้นที่ผลยังใช้ได้)
python -m fin_extractor extract data/01_input/finance_doc_scan --engine typhoon --llm on   # LLM จากข้อความ Typhoon เดิม ใช้แค่ Ollama → …/typhoon/regions-luma/llm/
python scripts/eval/compare_file.py 001312                                          # เทียบรายฟิลด์ข้าม engine
```

## โครงสร้างโปรเจกต์

โครงโฟลเดอร์และหน้าที่ของแต่ละไฟล์อยู่ใน [README หลัก](../README.md) หัวข้อ "โครงสร้างโฟลเดอร์" (ที่เดียว ไม่ซ้ำที่นี่)

## แก้ไฟล์แล้วต้องรันอะไร

| แก้อะไร | รันอะไร |
|---|---|
| โค้ดทั่วไป | `pytest` |
| `schema.py` | `pytest` + `python -m fin_extractor schema` (เพิ่ม `SCHEMA_VERSION` ถ้าโครงเปลี่ยน) |
| extraction / validation / prompt | `pytest` + ลอง `extract` กับเอกสารจริงอย่างน้อยหนึ่งใบ (prompt/LLM ต้องลอง `extract --llm on\|hybrid` ด้วย เทสต์ไม่ครอบพฤติกรรมของ LLM) |
| `configs/default.yaml` | ลอง `extract` ถ้าแก้ preprocessing หรือ `document_types` |
| ขั้นสกัด / `document_types` | `python -m fin_extractor extract <input> --engine <ตัวที่อ่าน>` (ไม่อ่านภาพ) สกัดและตรวจซ้ำจากข้อความดิบใน `04_ocr/` ไม่เรียก OCR/GPU (วินาทีเดียว) เทียบก่อน/หลังบนข้อความเดิมได้ |
| `src/fin_extractor/api/` | `pytest` (ต้องลง extra `api`) |
| `ui/` | `.venv\Scripts\python.exe -m pytest ui/tests` (ต้องลง extra `ui-test`) |
| `docs/code/01-…09-*.md` | `.venv\Scripts\python.exe scripts/docs/build_code_reference.py` (สร้าง `ALL.md` ใหม่) |
| `make_synthetic_samples.py` | ระวัง: ผลวัดใน [02](02-preprocessing.md) อ้างภาพชุดปัจจุบัน สร้างใหม่แล้วตัวเลขเดิมอาจเทียบไม่ได้ |
| docs | ไม่ต้องรัน แต่ตัวเลขผลวัดต้องตรงกับผลจริงล่าสุดใน `data/05_extract/` (ผลวัดเก่าจากสคริปต์ที่ลบแล้วให้ระบุว่าเป็นบันทึกของรอบนั้น) |

## ข้อจำกัดที่ยังไม่ได้ทดสอบ

- **PaddleOCR** รันจริงแล้วบนเอกสาร 2 ใบ (RTX 4050, CUDA 13), ชุดสังเคราะห์ 21 ใบ และสแกนจริง 18 ใบ (ตอนอ่านทั้งหน้าแบบเดิม ราว 2–5 วินาที/ใบ ไม่นับใบแรกที่โหลดโมเดล) ผลเทียบ engine ที่เคยลองดู
  อยู่ใน [04-ocr.md](04-ocr.md) — ยังน้อยเกินกว่าจะสรุป
- **Prompt ของ Typhoon OCR** (`TYPHOON_OCR_PROMPT` ใน `readers/typhoon.py`) อิงรูปแบบใน model card ควรเทียบกับ model card ของรุ่นที่ใช้อีกครั้ง
- **Typhoon API บน cloud**: มี config แล้วแต่ยังไม่ได้เรียกจริง
- **rules ถูกปรับให้เข้ากับ `BITKUB-001.jpg`** ชุดสแกนจริง 18 ใบ (`data/01_input/finance_doc_scan`) มีเอกสารหลายชนิดนอกใบกำกับภาษี (หนังสือรับรอง 50 ทวิ, ใบสำคัญรับเงินลายมือ, ใบเสร็จศุลกากร)
  ผล OpenThai ผัง regions + rules ล่าสุด (2026-11-26 ไม่มีเฉลย): 11 `check` · 5 `ready` · 2 `incomplete` — `ready` ไม่ได้แปลว่าค่าถูก (ผ่านได้ด้วย checksum เลขภาษีอย่างเดียว ควรตรวจมือก่อนเชื่อ)
  ตัวเลขและเหตุผลอยู่ใน [05-extraction.md](05-extraction.md) เกณฑ์สถานะใน [05-validation-output.md](05-validation-output.md) และผล preprocess ใน [02-preprocessing.md](02-preprocessing.md#ผลวัดบนสแกนจริง)
- **LLM ขนาด 3B** ยังสลับ field ยอดเงินได้ ใช้รุ่นใหญ่ขึ้นจะเสถียรกว่า
- **วันที่:** ถ้าช่องวันที่ถูกบังหรือว่าง ระบบจะหยิบวันที่แรกในเอกสาร ซึ่งอาจไม่ใช่วันที่ออกเอกสาร

## รัน service (FastAPI) และ Swagger UI

ต้องลง extra `api` ก่อน (`pip install -e ".[api]"`) สถานะและแผน: [14-fastapi-tdd-plan.md](14-fastapi-tdd-plan.md)

```powershell
.venv\Scripts\python.exe -X utf8 -m uvicorn fin_extractor.api.app:create_cli_app --factory   # http://127.0.0.1:8000
```

หรือแบบสั้น: `python -m fin_extractor.api [--port 8000] [--config my.yaml]` ฟังที่ `127.0.0.1` เป็นค่าตั้งต้นโดยตั้งใจ (service ไม่มี login) เปลี่ยน host ได้เฉพาะผ่านตัวแปรแวดล้อม `FIN_API_HOST` ซึ่งต้องเป็นที่อยู่ IP ที่ถูกต้อง ไม่เช่นนั้นโปรแกรมหยุด (Dockerfile ตั้งเป็น `0.0.0.0` เพราะพอร์ตต้องเปิดออกจาก container ส่วน `docker-compose.yml` map พอร์ตเฉพาะ `127.0.0.1` ของเครื่อง host)

service ใช้ engine `openthai` เสมอ (ไม่มีช่อง `engine` ใน request) และสกัดแบบ **hybrid** เป็นค่าตั้งต้น (rules นำ LLM เติมเฉพาะช่องที่ค้าง) จึงต้องเปิด **Ollama** และมีโมเดล `qwen2.5:3b` (`ollama pull qwen2.5:3b`) ถ้า Ollama ไม่ขึ้นงานยังจบ `done` ด้วยผล rules ล้วน (เห็นแค่ warning ใน log ของ child) · ดูว่า LLM ทำงานหรือไม่ได้จาก `engine` ในผลของแต่ละหน้า: `…+llm:<โมเดล>` = ทำงาน, `…+llm-failed:<โมเดล>` = ล่มในหน้านั้น (ผลเป็น rules ล้วน) · เปลี่ยนเป็น rules ล้วนโดยตั้ง `api.extractor: rules` ใน `configs/default.yaml` หรือไฟล์ที่ส่งด้วย `--config`

เปิด `http://127.0.0.1:8000/docs` (Swagger UI) ลองตามลำดับ: `GET /health` → `POST /api/v1/ocr/extract` (ไฟล์ใน field `file`) รอจนได้ผลในคำขอเดียว (ดูหัวข้อถัดไป) หรือ `POST /api/v1/ocr/tasks` แบบ async (ดูหัวข้อ "แบบ async และ webhook")

- `create_cli_app` เรียก `fin_extractor sections` จริงเป็น subprocess ต่อหนึ่งงาน (โหลดโมเดล ใช้ GPU) timeout ต่องานอยู่ที่ `api.timeout_s` ใน `configs/default.yaml` (120 วินาที ผู้ใช้เลือก)
- ค่าใน `configs/default.yaml` หัวข้อ `api`: `timeout_s: 120` · `max_upload_mb: 10` (เกิน = 413) · `max_pages: 1` (PDF เกินจำนวนหน้าหรือเปิดไม่ได้ = 422 ภาพ 1 ไฟล์ = 1 หน้าเสมอ) · `ttl_seconds: 1800` · `webhook.allowed_hosts: []` · `extractor: hybrid` ชนิดไฟล์ที่รับคือนามสกุลเดียวกับตัวโหลดใน [01-input.md](01-input.md) นามสกุลอื่นหรือไฟล์ว่าง = 422
- ผลของแต่ละงานใต้ `data/01_input … 05_extract` ถูกลบหลังงานจบ (`cleanup` ใน `api/runner.py`) ไฟล์อัปโหลดอยู่ใต้โฟลเดอร์ temp ของระบบ (`fin_extractor_api`) และถูกลบเมื่อเกิน TTL โดย thread กวาดที่ทำงานทุก `ttl_seconds` (งานที่จบแล้วจึงอยู่ได้นานสุดราว 2 เท่าของ TTL) ตอนเริ่ม service จะล้างของค้างจากโปรเซสที่ถูกปิดกะทันหัน (โฟลเดอร์ temp ของ service และโฟลเดอร์ dataset ใต้ `data/` ที่ชื่อเป็น task id)
- ฟังที่ `127.0.0.1` เท่านั้น ไม่มี login ห้ามเปิดออกเครือข่าย

### service รอผลให้เสมอ (คำขอเดียว)

ผู้ใช้เลือกเมื่อ 2026-12-12: `POST /api/v1/ocr/extract` ถือการเชื่อมต่อไว้จนงานจบแล้วตอบ body แบบเดียวกับ `GET /tasks/{id}` (`{"task_id", "status": "done", "results": [...]}` หรือ `{"task_id", "status": "failed", "error": ...}`) ด้วย HTTP 200 ทั้งสองกรณี (ผลของงานดูที่ `status`) ไม่มีพารามิเตอร์ `wait` ผู้เรียกเลือกไม่ได้

ลองผ่าน Swagger UI (ปุ่ม "Try it out" เลือกไฟล์ใน field `file`) หรือ HTTP client อื่น ตัวอย่างด้วย PowerShell 7 ขึ้นไป (Windows PowerShell 5.1 ไม่มีพารามิเตอร์ `-Form`):

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/ocr/extract" -Form @{ file = Get-Item .\x.pdf } -TimeoutSec 600
```

- การเชื่อมต่อเปิดค้างนาน: ที่วัดบนเครื่องนี้ราว 1 นาทีต่อหน้า (`BITKUB-001.jpg` ~52 วินาที) งานที่เข้าคิวหลังงานอื่นต้องรองานก่อนหน้าจบก่อน ไม่มี timeout เพิ่ม (ใช้ `api.timeout_s` ต่องานเดิม) · client ต้องตั้ง timeout ของตัวเองให้ยาวพอ
- ตรวจไฟล์ (422/413) ก่อนรอเหมือนเดิม · ถ้า client ตัดการเชื่อมต่อ งานยังรันต่อ
- `GET /api/v1/ocr/tasks/{task_id}` ยังใช้อ่านผลซ้ำได้ภายใน TTL (`api.ttl_seconds`) หลังนั้น 404
- `api.engine_fallback` (ค่าตั้งต้นว่าง = ปิด): engine ที่ลองต่อเมื่อ engine แรกล้มทั้งงาน เช่น `[typhoon, paddle]` `timeout_s` นับต่อ engine ที่ลอง engine ที่ใช้จริงอยู่ที่ `results[].engine` ([20](20-review-queue-fallback-plan.md))
- โหมด 202 + `task_id` ที่ `POST /api/v1/ocr/extract` (มีพารามิเตอร์ `wait` ให้เลือกรอ) มีเฉพาะใน `create_app` ที่ไม่ได้ส่ง `always_wait=True` (ใช้ในเทสต์/ผู้เรียกอื่น) service จริง (`create_cli_app`) ไม่มีพารามิเตอร์ `wait` ที่ endpoint นี้ ต้องการแบบไม่รอให้ใช้ `/api/v1/ocr/tasks` ด้านล่างแทน

### แบบ async และ webhook

`POST /api/v1/ocr/tasks` (multipart: field `file` และ `callback_url` ไม่บังคับ) ตอบ **202** `{"task_id": ...}` ทันที มีใน service จริงด้วย ผู้เรียกถามผลซ้ำด้วย `GET /api/v1/ocr/tasks/{task_id}` (สถานะ `queued` → `running` → `done` | `failed` หลัง TTL ได้ 404) ตรวจไฟล์ชุดเดียวกับ `/extract` (422/413)

- ถ้าส่ง `callback_url` service จะส่งผลกลับด้วย `POST` เมื่องานจบ ต้องผ่านเงื่อนไขทั้งหมดไม่เช่นนั้นได้ 422: โฮสต์อยู่ใน `api.webhook.allowed_hosts` (ค่าตั้งต้นว่าง = ปิด webhook เพราะการส่งข้อมูลการเงินออกนอกเครื่องต้องเปิดเอง) · เป็น http/https ที่ไม่มีชื่อผู้ใช้/รหัสผ่านใน URL · ตั้งตัวแปรแวดล้อม `WEBHOOK_SECRET` ไว้ (ไม่มีจะไม่ส่งแบบไม่เซ็น)
- body เป็น JSON แบบเดียวกับ `GET /tasks/{id}` เซ็นด้วย HMAC-SHA256 ใน header `X-Signature: sha256=<hex>` ส่งครั้งเดียว ไม่ลองซ้ำ (ใช้ `api.timeout_s` เป็น timeout) ถ้าส่งไม่สำเร็จสถานะงานไม่เปลี่ยน ผู้เรียกถามผลด้วย GET ได้เสมอ
- ดูแผนและเหตุผลใน [18-roadmap-gap-plan.md](18-roadmap-gap-plan.md)

## หน้ารีวิว (Flask UI) และ Docker

หน้ารีวิวสำหรับนักบัญชีอยู่ที่ `ui/` (Flask + RQ worker + Mongo + Redis) เรียก service ข้างต้นผ่าน `API_URL` วิธีรัน ตัวแปรแวดล้อม และหน้าเว็บทั้งหมดดู [`ui/README.md`](../ui/README.md) และ [17-review-ui.md](17-review-ui.md) เทสต์ของ UI แยกจาก `pytest` ของโปรเจกต์ (`pytest` ที่รากเก็บเฉพาะ `tests/`) รันด้วย `.venv\Scripts\python.exe -m pytest ui/tests`

```powershell
docker compose up --build                                                  # ชุดที่ 1 ไม่ต้องมี GPU: mongo + redis + ui (127.0.0.1:5000) + worker
$env:API_URL = "http://api:8000"; docker compose --profile ocr up --build  # ชุดที่ 2 เพิ่ม api (127.0.0.1:8000) + ollama ต้องมี GPU NVIDIA และ nvidia-container-toolkit
```

- ชุดที่ 1 ไม่รวม OCR service: `API_URL` ค่าตั้งต้นคือ `http://host.docker.internal:8000` จึงต้องรัน service บนเครื่อง host ตามหัวข้อก่อนหน้า
- ชุดที่ 2 (profile `ocr`) build จาก `Dockerfile` (Python 3.13, torch 2.11.0 cu128, ใช้ `configs/docker.yaml` ที่ชี้ Ollama ไปที่ service `ollama`) โมเดลต้องอยู่ที่ `./models` (mount แบบอ่านอย่างเดียว) และต้องดึงโมเดล LLM ครั้งเดียวด้วย `docker compose exec ollama ollama pull qwen2.5:3b`
- **ยังไม่เคย build/up จริง** ทั้งสองชุด (ตามหมายเหตุใน `docker-compose.yml` และ `Dockerfile`) ตัวแปร `WEBHOOK_SECRET`, `MAX_UPLOAD_MB`, `SECRET_KEY`, `API_TIMEOUT_S` ส่งผ่าน environment ของ compose

## เอกสารโค้ดรายไฟล์

คำอธิบายว่าแต่ละไฟล์ใต้ `src/`, `scripts/`, `ui/` ทำอะไร อ้างอิงอะไร อยู่ที่ [docs/code/README.md](code/README.md) (รวมไฟล์เดียวที่ [docs/code/ALL.md](code/ALL.md) สร้างด้วย `scripts/docs/build_code_reference.py` ห้ามแก้ตรง ๆ)
