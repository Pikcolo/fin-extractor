# ตัวอ่านภาพ (readers/) และขั้นแบ่งส่วน-OCR รายส่วน (sections/)

## ภาพรวมกลุ่ม

กลุ่มนี้คือขั้น 3-4 ของ flow หลัก (`python -m fin_extractor sections`) `sections/` แบ่งหน้าที่ preprocess แล้วเป็นส่วน (section) ตัดภาพรายส่วน ส่งให้ตัวอ่านใน `readers/` ทีละภาพ เก็บข้อความดิบพร้อมที่มา แล้วมีชั้นเสริมสองชั้นคือตรวจความครบ (`coverage.py`) และอ่านกรอบเลข (`combs.py`) ก่อนส่งต่อให้ขั้น extract ส่วนการแบ่งแบบค่าตั้งต้น (โหมด regions) อยู่ในโฟลเดอร์ `sections/regions/` ซึ่งอธิบายไว้ที่ [03-regions-layout.md](03-regions-layout.md) ไม่ซ้ำที่นี่

```
02_preprocess/<ds>/<profile>/final/*_p1.png
   |-- layout.py/build.py --> 03_sections/<ds>/<profile>/layout/<ไฟล์>.json (+ _layout.png)
   |-- images.py/build.py --> 03_sections/.../images/<luma|flat|bin>/<ไฟล์>/sNN.png + index.json
   |-- (หรือ regions/ --> regions/<ไฟล์>/sections.json + crops/  [variant regions-luma])
   v
read.py + readers/*  --> 04_ocr/<ds>/<engine>/<variant>/<ไฟล์>/<ไฟล์>_p1.{sections.json, md, chunks.json}
   v
coverage.py (ตัวอ่านเสริม CPU)  --> .coverage.json, .split.json, เขียน .md ใหม่
combs.py (CPU)                  --> .combs.json  (ข้างไฟล์ .md)
   v
ขั้น extract: อ่าน .md และ .combs.json
```

ลำดับขั้นและกติกา "ข้ามถ้าผลเดิมยังใช้ได้" รวมอยู่ใน `flow.py` เอกสารอ้างอิงรวมของกลุ่ม: docs/03-sections.md, docs/04-ocr.md, docs/04-openthai-ocr.md, docs/15-system-flow.md

# ส่วนที่ 1: readers/

## src/fin_extractor/readers/__init__.py
- **หน้าที่:** จุดเข้าเดียวของตัวอ่านทุก engine: `make_reader(engine, cfg).recognize(ภาพ BGR) -> ReadResult` และ `reader_label` (ชื่อ `<ชนิด>:<โมเดล>` ที่บันทึกในผล โดยไม่ต้องสร้างตัวอ่าน)
- **หลักการทำงาน:** `ENGINES = (openthai, openthai21, openthai-text, typhoon, paddle)`, `TORCH_ENGINES = (openthai, openthai21)` `make_reader` เลือกคลาสตามชื่อ engine และ import ภายในฟังก์ชัน (lazy) จึงไม่โหลด torch/paddle ของ engine ที่ไม่ได้เลือก `openthai21` ใช้คลาส `OpenThaiOCR` เดียวกับ `openthai` แค่ชี้คีย์ config `openthai21` (weights ใหม่) ชื่อไม่รู้จักให้ `ValueError`
- **อ้างอิง:** docs/04-ocr.md, docs/04-openthai-ocr.md · ตัว factory ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ readers/base.py และ (lazy ใน `make_reader`) openthai, openthai_text, typhoon, paddle · ถูกใช้โดย cli.py, pipeline.py, sections/read.py, sections/coverage.py, scripts/demo/ocr_demo_app.py, ocr_demo_worker.py · ทดสอบโดย tests/test_section_readers.py, tests/test_stages.py · import แบบ lazy ที่กราฟอาจไม่เห็น: 4 ตัวอ่านข้างต้น

## src/fin_extractor/readers/base.py
- **หน้าที่:** นิยามผลลัพธ์ร่วมของตัวอ่านทุกตัว
- **หลักการทำงาน:** dataclass `ReadResult(engine, text, finish_reason, confidence, blocks)` `text` เป็น Markdown (ตารางเป็น HTML) หรือบรรทัดล้วนแล้วแต่ engine · `finish_reason == "length"` = ชนเพดาน token (ข้อความอาจขาด) ผ่านพร็อพเพอร์ตี `truncated` · `confidence` มีเฉพาะ engine ที่รายงานเอง (Paddle = ค่าเฉลี่ยคำ, openthai-text = ค่าเฉลี่ยบรรทัด) · `blocks` = กรอบ+คลาสของบล็อก (OpenThai เท่านั้น)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ ถูกใช้โดย readers/__init__, openthai, openthai_text, paddle, typhoon · ข้อมูลออก: ออบเจกต์ในหน่วยความจำ ไม่เขียนไฟล์

## src/fin_extractor/readers/cell.py
- **หน้าที่:** ตัวอ่านภาพช่องเดียว (เลขหนึ่งหลักในกรอบเลข) สำหรับ `extraction/comb_tax_id.read_comb` คืนฟังก์ชัน `reader(ภาพ) -> ข้อความ`
- **หลักการทำงาน:** `cpu_cell_reader(cfg)` สร้าง `OpenThaiTextOCR(cfg["openthai-text"])` แล้วเรียกเฉพาะตัวอ่านบรรทัด (`_load().recognize([img])[0][0]`) ข้ามตัวตรวจจับบรรทัด เพราะภาพช่องเดียวไม่ใช่บรรทัด ภาพเทาถูกซ้อนเป็น 3 ช่อง ONNX บน CPU เท่านั้น โหลดโมเดลตอนอ่านภาพแรก ไม่แตะ Paddle/torch
- **อ้างอิง:** docs/04-openthai-ocr.md §6 (OpenThai 2.1 Text) · onnxruntime ผ่านโค้ดในโฟลเดอร์โมเดลของ iApp
- **ความสัมพันธ์:** เรียกใช้ readers/openthai_text.py · ถูกใช้โดย scripts/demo/ocr_demo_app.py และ sections/combs.py (lazy import ภายใน `lazy_reader` ของ flow หลัก ตรวจด้วยการไล่ AST 2026-12-17) · เข้า: ภาพช่อง/แถวของกรอบเลข ออก: สตริง

## src/fin_extractor/readers/lines.py
- **หน้าที่:** โครงข้อมูลคำ/บรรทัดของ engine ที่คืนกล่องคำ (Paddle) และ `normalize_thai` ที่ขั้นสกัดใช้ร่วม
- **หลักการทำงาน:** `OCRWord(text, confidence, bbox)` · `OCRLine.text` ต่อคำโดยเว้นวรรคเมื่อช่องว่างระหว่างกล่อง > ความสูงบรรทัด x อัตราส่วน (`thai_space_ratio = 0.5` ไทย-ไทย, `latin_space_ratio = 0.1` อังกฤษ/ตัวเลข) กันผลอย่าง "บ ร ิ ษั ท" · `OCRResult.text` / `mean_confidence` · `group_into_lines` จัดคำเป็นบรรทัดเมื่อความสูงซ้อนกัน >= `y_overlap` (0.5) ของกล่องที่เตี้ยกว่า · `polygon_to_bbox` · `normalize_thai` แทน นิคหิต+า (U+0E4D U+0E32) ด้วย "ำ" (ค่า 0.5/0.1/0.5 เป็นค่าตั้งต้นในโค้ด ยังไม่ได้ตรวจว่าวัดจากข้อมูลใด)
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ ถูกใช้โดย readers/paddle.py, sections/coverage.py, pipeline.py, groundtruth.py, evaluation/cer.py, extraction/item_table.py, extraction/rule_extractor.py · ทดสอบโดย tests/test_section_readers.py

## src/fin_extractor/readers/openthai.py
- **หน้าที่:** ตัวอ่าน OpenThai 2.0/2.1 OCR Markdown (iApp, ฟายน์จูนไทยจาก Nemotron Parse) อ่านภาพส่วนเป็น Markdown (ตารางเป็น HTML) พร้อมกรอบ+คลาสบล็อก เป็นตัวอ่านหลักค่าตั้งต้นของ flow
- **หลักการทำงาน:** `OpenThaiOCR._load` เพิ่ม `model_dir` เข้า `sys.path` เพื่อใช้ `nemotron_parse` ที่มากับโมเดล (ไม่ต้อง pip install) สร้าง `DocumentParser` แบบ greedy (`temperature=0, top_k=1`, `repetition_penalty` ค่าตั้งต้น 1.1, `max_tokens` ค่าตั้งต้น 8744) backend ตาม `backend:` ใน config คือ `transformers` (โหลดในโปรเซส bfloat16 บน cuda หรือ float32 บน cpu ครอบ `TransformersBackend` ให้ใส่ "\n" นำหน้า prompt เหมือน vLLM) หรือ `vllm` (เรียก `base_url`) · `recognize` แปลง BGR เป็น RGB แล้ว `parser.parse`; ถ้า `GenerationError` (ตอบไม่จบ) กู้ข้อความจาก `raw_out` ด้วย `clean_raw_output` + `postprocess_document` แล้วติด `finish_reason="length"` · `_blocks` แปลง `bbox_pixels` เป็น `[x, y, w, h]`
- **อ้างอิง:** docs/04-openthai-ocr.md · โมเดล iapp/OpenThai2.0-OCR-Markdown (ตามคำสั่ง hf download ใน docstring ของไฟล์) · torch/transformers
- **ความสัมพันธ์:** เรียกใช้ config.py (`resolve_path`), readers/base.py · ถูกใช้โดย readers/__init__ (lazy) เท่านั้น · import ภายนอกแบบ lazy: `nemotron_parse` (จากโฟลเดอร์โมเดล), torch, transformers · เข้า: ภาพ BGR ของหนึ่งส่วน ออก: `ReadResult` (text + blocks)

## src/fin_extractor/readers/openthai_text.py
- **หน้าที่:** ตัวอ่าน OpenThai 2.1 OCR Text แบบบรรทัด (ตัวตรวจบรรทัด + ตัวอ่าน CTC ฝึกไทย, ONNX ~9 MB) รันบน CPU คืนข้อความรายบรรทัดพร้อมความมั่นใจ ไม่มีตารางและไม่มีเพดาน token
- **หลักการทำงาน:** `_load` เพิ่ม `model_dir` เข้า `sys.path` แล้ว import `runtime.line_engine.LineOCR` ของโมเดล (`threads` ตาม config) · `read` คืนผลเต็มของ `LineOCR.read`; ถ้าตัวตรวจไม่เจอบรรทัดเลยและตั้ง `retry_empty_det_limit` จะอ่านซ้ำหนึ่งครั้งโดยขยาย `det.limit` ชั่วคราว (คืนค่าเดิมใน `finally`) · `recognize` คืน `ReadResult` โดย `confidence` = ค่าเฉลี่ยความมั่นใจของบรรทัด · ตาม docstring: model card ระบุว่าอ่านลายมือได้แย่ และตราประทับออกมาเป็นข้อความ
- **อ้างอิง:** docs/04-openthai-ocr.md §6 · โมเดล iapp/OpenThai2.1-OCR-Text-20261118 · onnxruntime (หรือ openvino) + pyclipper ตามที่ docstring ระบุ
- **ความสัมพันธ์:** เรียกใช้ config.py, readers/base.py · ถูกใช้โดย readers/__init__ (lazy), readers/cell.py · ทดสอบโดย tests/test_second_reader.py · lazy import: `runtime.line_engine`

## src/fin_extractor/readers/paddle.py
- **หน้าที่:** ตัวอ่าน PaddleOCR (ตรวจ+อ่านพร้อมความมั่นใจรายคำ) และฟังก์ชันเตรียมสภาพแวดล้อม Paddle
- **หลักการทำงาน:** `PaddleEngine` รองรับ paddleocr v3 (`predict`) และ v2 (`ocr`) ตามเลขเวอร์ชัน ปิด orientation/unwarp ของ Paddle เพราะทำใน preprocessing แล้ว · `PaddleReader` ห่อให้เป็นอินเตอร์เฟซเดียวกับตัวอ่านอื่น (โหลดตอนอ่านภาพแรก, `finish_reason=None`, ความมั่นใจ = ค่าเฉลี่ยคำ) · `use_project_model_cache` ตั้ง `PADDLE_PDX_CACHE_HOME` ไปที่ `models/paddlex/` · `_expose_nvidia_dlls` (Windows) เพิ่ม DLL ของ CUDA จาก `site-packages/nvidia` เข้า `add_dll_directory` และ PATH · `without_modelscope` ใส่ modelscope ตัวหลอกระหว่าง import เพื่อไม่ให้ torch ถูกโหลดพ่วง เพราะ torch (cuDNN 9.19) กับ paddlepaddle-gpu (cuDNN 9.15) ใช้ชื่อ DLL เดียวกันอยู่ใน process เดียวกันไม่ได้ (ตามเหตุผลในโค้ด)
- **อ้างอิง:** docs/04-ocr.md · ไลบรารี PaddleOCR/PaddleX (paddlepaddle-gpu)
- **ความสัมพันธ์:** เรียกใช้ paths.py (`model_dir`), readers/base.py, readers/lines.py · ถูกใช้โดย readers/__init__ (lazy), preprocessing/orient.py (lazy import `prepare_paddle_env`, `without_modelscope`), tests/test_paths.py, tests/test_section_readers.py · lazy import: paddleocr ภายใน `PaddleEngine.__init__`

## src/fin_extractor/readers/typhoon.py
- **หน้าที่:** ตัวอ่าน Typhoon OCR อ่านภาพเป็น Markdown ผ่าน Ollama / vLLM / Typhoon API (ไม่มีกรอบและไม่มีความมั่นใจ)
- **หลักการทำงาน:** `TyphoonOCR.recognize` ส่ง `TYPHOON_OCR_PROMPT` (อิง prompt ของ Typhoon OCR 1.5 ตามคอมเมนต์ ให้เทียบ model card ใหม่เมื่อเปลี่ยนรุ่น) พร้อมภาพผ่าน `ChatClient.chat` แล้ว `_strip_wrappers` ลอกรั้ว ```markdown และ JSON `{"natural_text": ...}` ที่บางรุ่นห่อผล คืน `finish_reason` ของ API
- **อ้างอิง:** docs/04-ocr.md · model card ของ scb10x/typhoon-ocr1.5-3b (ตามที่ไฟล์อ้าง)
- **ความสัมพันธ์:** เรียกใช้ llm_client.py (`ChatClient`), readers/base.py · ถูกใช้โดย readers/__init__ (lazy)

# ส่วนที่ 2: sections/ (ไม่รวม regions/)

## src/fin_extractor/sections/__init__.py
- **หน้าที่:** docstring อธิบายขั้น 3-4 (ไม่มีโค้ด)
- **หลักการทำงาน:** บอกว่า `regions/` เป็นค่าตั้งต้น ส่วน `layout`/`images`/`build` เป็นผังแบบเดิม แล้วต่อด้วย `read` และ `coverage`
- **อ้างอิง:** docs/03-sections.md, docs/03-regions.md
- **ความสัมพันธ์:** ไม่เรียกใคร ถูก import (ระดับแพ็กเกจ) โดย scripts/demo/ocr_demo_app.py, sections/build.py, sections/regions/run.py · ทดสอบโดย tests/test_binarize_sections.py, test_section_layout.py, test_sections_dotted.py

## src/fin_extractor/sections/layout.py
- **หน้าที่:** แบ่งหน้าเป็นส่วน (section) ตามตารางด้วยภาพล้วน (OpenCV) ไม่เรียก OCR เรียงตามลำดับอ่าน
- **หลักการทำงาน:** ทำงานบนสำเนาด้านยาว `WORK = 1600` px (`resize_to_work`) แล้วตัดภาพจริงด้วย `crop_full` · `line_masks` หาเส้นตารางด้วย morphological opening (kernel = ด้านภาพ/30) · `text_ink` ตัดเส้นตารางออกจากหมึก · `table_regions` หาก้อนเส้นที่มีทั้งสองทิศและใหญ่ >= 2% ของหน้า · `drop_frames` ตัดตารางที่เป็นกรอบครอบตารางอื่น (`FRAME_INSIDE = 0.9`) · `layout_sections` มี `table_mode` 4 แบบ ค่าตั้งต้น `rows` = แถบแนวนอนเต็มความกว้าง ตัดที่ขอบตาราง+เส้นแบ่งแถว (`table_rules`, `RULE_COVER = 0.8`) เฉพาะแถวที่ว่างตลอดความกว้าง (`band_cuts`, `EMPTY_ROW = 0.002`), ที่เหลือคือ `bands`, `whole`, `cells` · ส่วนสูงกว่า `MAX_PIECE_FRAC = 0.3` ของหน้าถูกตัดเป็นท่อนที่แถวว่าง (`split_rows` ติด `part/parts`) · `dotted=True` นับเส้นประเป็นเส้นแบ่งแถว (`thin_joined`, `dotted_rules`, `cuts_below_rules`) · ส่วนที่ไม่มีชิ้นหมึกเลย (ชิ้น >= 8 px) ติด `keep=False` · `draw_sections` วาดภาพตรวจ · ค่าคงที่เป็นค่าทดลองจากชุดสแกนทดสอบ ไม่มีเฉลย (ตามที่ไฟล์ระบุ ผลวัดของ `MAX_PIECE_FRAC` อยู่ในคอมเมนต์ของไฟล์)
- **อ้างอิง:** docs/03-sections.md · OpenCV (morphology, connectedComponentsWithStats) · ย้ายมาจาก notebooks/preprocess_lab/labkit.py ตามที่ docstring ระบุ
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ · ถูกใช้โดย sections/build.py, crops.py, read.py, cli.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_section_layout.py, tests/test_sections_dotted.py · ออก: รายการ dict `{id, kind (cell|text|table), bbox, table, keep, ink_ratio, components, part?, parts?}`

## src/fin_extractor/sections/images.py
- **หน้าที่:** เตรียมภาพรายส่วนก่อน OCR สามวิธี (`VARIANTS = luma | flat | bin`) และหน้ากากพื้นสี
- **หลักการทำงาน:** `gray_value_channel` เทาแบบ max(B,G,R) ให้สีที่ไม่ใช่หมึกดำเกือบขาว · `flatten_background` หารด้วยพื้นหลังจาก morphological closing (kernel = 4% ของด้านสั้น ขั้นต่ำ 15) · `binarize_inverted` ตัวอักษรขาวบนดำ ตัดสินจากระยะสี Lab จากสีพื้นรอบข้าง (median `BG_KERNEL = 31` บนภาพย่อ `BG_SCALE = 4`) เกณฑ์ = max(Otsu, `BIN_FLOOR = 28`) · `fill_masks` หาพื้นสีและตัวอักษรบนพื้นสี เพื่อไม่ให้ผังตัดผ่าแถบสี · `table_columns` + `drop_empty_rows` + `drop_empty_rows_by_table` ทาดำแถวตารางที่ช่องค่าว่าง (ฟอร์มพิมพ์รายการล่วงหน้า เช่น 50 ทวิ) โดยนับชิ้นหมึกที่ไม่ใช่จุดไข่ปลา/เศษเส้น (`DOT_MAX_H=10, MAX_GLYPH_H=40, MIN_GLYPH_AREA=60, MIN_GLYPH_W=3, MIN_RULE_H=80, MIN_RULES=4`) · ค่าคงที่วัดจากชุดสแกนทดสอบไม่กี่ใบ ไม่ใช่ค่าที่พิสูจน์แล้ว (ตามที่ไฟล์ระบุ)
- **อ้างอิง:** docs/03-sections.md · OpenCV (Otsu, Lab, medianBlur) · ย้ายมาจาก labkit.py ตามที่ docstring ระบุ
- **ความสัมพันธ์:** ไม่เรียกโมดูลในโปรเจกต์ · ถูกใช้โดย sections/build.py, sections/regions/run.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_binarize_sections.py · ออก: ภาพ uint8 (ไม่เขียนไฟล์เอง)

## src/fin_extractor/sections/graphics.py
- **หน้าที่:** ส่วนที่ไม่ส่งเข้า OCR: ระบาย QR/บาร์โค้ดก่อนแบ่งส่วน และ (ทางเลือก) หดกรอบส่วนให้เหลือแค่ข้อความ
- **หลักการทำงาน:** `find_codes` ย่อภาพเป็น `ref_dpi` ของ `configs/regions/pipeline.yaml` แล้วเรียก `regions.codes.find_codes` ขยายกล่องด้วย `PAD_PX = 6` คืนกล่องพิกัดภาพเต็ม + ข้อความที่ถอดได้ · `blank` ระบายขาว · `mark_sections` ใส่คีย์ `masked` ให้ส่วนที่ทับกล่อง (ใช้ในลายนิ้วมือผัง ผล OCR เก่าจึงใช้ต่อไม่ได้) · `trim_sections` (`TRIM_MODES = all | text-lr`) ใช้ `regions.geometry.trim_box` กับหน้ากากข้อความระดับหน้า เก็บกรอบเดิมใน `band` · ตาม docstring: ไม่ตรวจโลโก้/ตรายางทั่วไป เพราะแยกจากลายมือสีน้ำเงินไม่ได้
- **อ้างอิง:** docs/03-sections.md, docs/03-regions.md · ค่าใน configs/regions/pipeline.yaml · ตัวถอดรหัสอยู่ใน regions/codes.py (ดู 03-regions-layout.md)
- **ความสัมพันธ์:** เรียกใช้ sections/regions/{codes, geometry, masks} (geometry/masks แบบ lazy ใน `trim_sections`) และอ่านไฟล์ yaml · ถูกใช้โดย sections/build.py, sections/crops.py, scripts/demo/ocr_demo_app.py

## src/fin_extractor/sections/crops.py
- **หน้าที่:** ตัดภาพส่วนจากภาพ final ตามผังที่บันทึกไว้ (ขั้น 3 ใช้ในขั้น 4)
- **หลักการทำงาน:** `load_final_image` หา `<ไฟล์>_p1.png` ใต้ `preprocess_final` · `masked_final` ระบาย QR/บาร์โค้ดตาม `masked_codes` ในผัง (ภาพเดียวกับที่ใช้แบ่ง) · `iter_section_crops` อ่าน `layout/<ไฟล์>.json` แล้ว yield `(section, crop ความละเอียดเต็ม)` เฉพาะ `keep` (ปรับด้วย `keep_only`) โดยแปลงพิกัดสำเนา 1600 px กลับด้วย `crop_full` ไม่มีภาพ final = `FileNotFoundError`
- **อ้างอิง:** docs/03-sections.md (ออกแบบเองของโครงงาน)
- **ความสัมพันธ์:** เรียกใช้ io, paths.py, sections/graphics.py, sections/layout.py · ถูกใช้โดย sections/build.py, sections/read.py · ทดสอบโดย tests/test_sections_flow.py

## src/fin_extractor/sections/build.py
- **หน้าที่:** ขั้น 3a-3b: สร้างผัง (`build_layouts`) และภาพรายส่วน (`build_images`) ลงดิสก์ ใช้ CPU ไม่เรียก OCR
- **หลักการทำงาน:** `page_images` ค้น `*_p1.png` ใต้ `final/` · `build_layouts` ต่อไฟล์: อ่านภาพ, (ถ้า `mask_codes`) `G.find_codes` + `G.blank`, `resize_to_work`, Otsu, (ถ้า `fill_text`) `fill_masks`, `L.layout_sections`, `G.mark_sections`, (ถ้า `trim`) `G.trim_sections` แล้วเขียน `layout/<ไฟล์>.json` เฉพาะคีย์ `layout, layout_sections, layout_params, masked_codes` (คีย์อื่นคงเดิม) และ `<ไฟล์>_layout.png` (น้ำเงิน=ตาราง ส้ม=ข้อความ เขียว=ช่อง แดง=ว่าง) · dpi ของภาพ = `pdf_dpi` x `scale` จาก meta · `build_images` ต่อไฟล์/วิธี สร้าง `images/<วิธี>/<ไฟล์>/sNN.png` + `index.json` (โฟลเดอร์เดิมของวิธีนั้นถูกลบก่อน) และ `drop_empty_rows` ทาดำแถวเฉพาะแบบ bin
- **อ้างอิง:** docs/03-sections.md, docs/15-system-flow.md
- **ความสัมพันธ์:** เรียกใช้ io, paths.py, preprocessing/{binarize, enhance}, sections/{graphics, images, layout, crops}, stages.py (lazy `read_meta`) · ถูกใช้โดย cli.py, sections/flow.py, sections/combs.py, sections/regions/run.py, scripts/demo/comb_view_app.py, scripts/eval/{groundtruth_app, measure_combs}.py · ทดสอบโดย tests/test_sections_flow.py · เข้า: `02_preprocess/.../final/` ออก: `03_sections/<ds>/<profile>/{layout, images}/`

## src/fin_extractor/sections/flow.py
- **หน้าที่:** ตัดสินว่าขั้นใดของ flow ห้าขั้น (`STAGES = preprocess, layout, images, ocr, extract`) ของแต่ละไฟล์ "ยังใช้ได้" จึงข้ามได้
- **หลักการทำงาน:** `layout_is_current` = ไฟล์ผังมี ใหม่กว่าภาพ final และพารามิเตอร์ใน `layout_params` (table_mode, max_piece_frac, fill_text_ink, dotted_rules, mask_codes, trim_sections) ตรงกับที่สั่ง (ผังเก่าไม่มีคีย์ = ค่าแบบเดิม) · `images_are_current` = `index.json` ของทุกวิธีใหม่กว่าผังและ (id, bbox) ตรงกับ `kept_layout` · `orientation_flags` รายงานหน้าที่ตรวจทิศไม่ได้ (`orientation_error` ใน meta) · `stems_needing`, `final_stems` · ขั้น ocr ตรวจใน `read_dataset` ส่วน extract ทำใหม่ทุกครั้ง · ไฟล์นี้ไม่ตัดสินขั้น combs (combs.py ตัดสินข้ามด้วยตัวเอง)
- **อ้างอิง:** docs/15-system-flow.md
- **ความสัมพันธ์:** เรียกใช้ paths.py, sections/build.py, sections/read.py, stages.py (lazy) · ถูกใช้โดย cli.py · ทดสอบโดย tests/test_sections_flow.py

## src/fin_extractor/sections/read.py
- **หน้าที่:** ขั้น 4: ส่งภาพรายส่วนให้ตัวอ่านทีละภาพ เก็บข้อความ+ที่มา และประกอบ `.md` ที่ขั้น extract อ่าน
- **หลักการทำงาน:** `read_dataset` ตรวจอินพุตทุกไฟล์ก่อนโหลดโมเดล (ภาพย่อยไม่ตรงผัง = `sys.exit` ผ่าน `clean_index`) ข้ามถ้าทุกไฟล์ `_is_done` (complete + ลายนิ้วมือผังตรง) ต่อไฟล์: ผลเดิมลายนิ้วมือไม่ตรง = ทำใหม่ทั้งไฟล์ ถ้าค้างให้ต่อจากส่วนที่เสร็จ แล้วอ่านส่วน `keep` ด้วย `make_reader(...).recognize` (variant `color` ตัดจากภาพ final ในหน่วยความจำ) บันทึก `.sections.json` ทุกภาพ ถ้าตัวอ่าน error จะบันทึกแล้ว `sys.exit` ให้รันซ้ำเพื่อต่อ (เหตุผลในโค้ด: CUDA context มักเสีย) ปล่อย VRAM ด้วย `torch.cuda.empty_cache()` เฉพาะ `TORCH_ENGINES` · `fingerprint` = (id, bbox, `masked`) ของส่วนที่เก็บ · `write_markdown` รวมผลแยกซ้าย/ขวา (`.split.json`) และข้อความเสริม (`.coverage.json`) เมื่อลายนิ้วมือตรง เขียน `.md` (คอมเมนต์ `<!-- sNN kind -->` นำแต่ละท่อน) + `.chunks.json` (`chunks_of`, `script_mix`) · `markdown_blocks` รองรับท่อนเสริมต่อท้ายหน้า (`supplement`) และ `inline_supplement` (ท่อนเสริมวางต่อท้ายท่อนของส่วนนั้นทันที ตามคอมเมนต์คือกรอบเลขภาษี) · `REGIONS_VARIANT = "regions-luma"` สลับไปอ่าน crops ของ regions · ไฟล์นี้อ่าน `inline_supplement` แต่ไม่มีโค้ดใน `src/` ตั้งค่านี้ ผู้ตั้งค่าคือเว็บเดโม `scripts/demo/ocr_demo_app.py` (`merge_comb_text`) เท่านั้น เส้นทาง `sections` ของ service ไม่ตั้งค่านี้ (ผลกรอบเลขเข้าทาง `combs.json` ที่ขั้น extract แทน)
- **อ้างอิง:** docs/04-ocr.md, docs/04-openthai-ocr.md, docs/15-system-flow.md
- **ความสัมพันธ์:** เรียกใช้ extraction/rule_extractor.py (`SUPPLEMENT`), io, paths.py, readers, sections/{crops, layout}, sections/coverage.py (lazy `normalize_digits` เพราะ coverage import read กลับ) · ถูกใช้โดย cli.py, api/runner.py, sections/{compare, coverage, flow}.py, scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_comb_extraction.py, test_coverage.py, test_regions.py, test_second_reader.py, test_section_layout.py, test_sections_flow.py · ออก: `04_ocr/<ds>/<engine>/<variant>/<ไฟล์>/<ไฟล์>_p1.{sections.json, md, chunks.json}`

## src/fin_extractor/sections/coverage.py
- **หน้าที่:** ชั้นตรวจความครบของ OCR รายส่วนหลังตัวอ่านหลัก: ใช้ตัวอ่านบรรทัดบน CPU เป็นตัวตรวจ ถ้าพบค่าที่ตัวอ่านหลักไม่เห็นก็อ่านใหม่แบบแยกซ้าย/ขวาหรือแนบข้อความเสริม
- **หลักการทำงาน:** (1) `check_dataset` ให้ตัวอ่านเสริม (`coverage_check.engine` ค่าตั้งต้น `openthai-text`) อ่านภาพชุดเดียวกัน แล้ว `missing_values` เทียบยอดเงิน (เทียบเป็นตัวเลข quantize 0.01 และนับจำนวนครั้ง) วันที่ และรหัสยาว (>= `MIN_CODE_LEN = 10` ตัว มีตัวเลข) ที่ตัวอ่านเสริมเห็นแต่ตัวอ่านหลักไม่เห็น หลัง `normalize_digits` (แก้ O ติดเลข) (2) ส่วนที่ขาด: `split_column` หาแนวว่างตลอดความสูงใกล้กึ่งกลาง ให้ตัวอ่านหลัก (โหลดเฉพาะเมื่อจำเป็น) อ่านครึ่งซ้าย/ขวา รับผลเมื่อค่าที่ขาดลดลงเท่านั้น (`accepted`) (3) ส่วนที่ยังขาดยอดเงิน วันที่ หรือเลขภาษี 13 หลักที่ผ่าน checksum (`new_tax_ids` ไม่นับเลขที่ต่างจากที่ตัวอ่านหลักอ่านได้หนึ่งหลัก) ติดธง `flagged` และ `write_markdown` แนบข้อความเสริมต่อท้าย `.md` รหัสทั่วไปไม่ใช้ตัดสินเพราะ O/0 I/1 เพี้ยน · `word_coverage` ให้กรอบคำที่ไม่พบ ไว้วาดภาพตรวจ · ข้ามเมื่อปิด `coverage_check.enabled`, engine หลักคือตัวตรวจเอง หรือ variant `color` · ตัวอ่านเสริมใช้ไม่ได้ = พิมพ์แล้วข้าม ไม่ล้ม flow · ผลเดิมใช้ซ้ำเมื่อลายนิ้วมือผัง (และค่าตั้งตัวอ่านเสริม) ตรง · ตัวเลขผลวัด (ยอดเงินถูก 27 เป็น 33 ฯลฯ) อยู่ใน docstring ของไฟล์ ยังไม่ได้ตรวจซ้ำ
- **อ้างอิง:** docs/04-openthai-ocr.md §7 (ผลวัดที่ไฟล์อ้างถึง) · ตัวตรวจเส้นของ regions/lines.py (ดู 03-regions-layout.md)
- **ความสัมพันธ์:** เรียกใช้ extraction/patterns.py, io, paths.py, readers (`make_reader`, `TORCH_ENGINES`, lines), validation/tax_id.py, sections/read.py, sections/regions/{lines, run} (lazy) · ถูกใช้โดย cli.py, sections/read.py (lazy), scripts/demo/ocr_demo_app.py · ทดสอบโดย tests/test_coverage.py, test_second_reader.py, test_supplement_tax_id.py · ออก: `<ไฟล์>_p1.coverage.json`, `.split.json` และ `.md`/`.chunks.json` ที่เขียนใหม่

## src/fin_extractor/sections/compare.py
- **หน้าที่:** เทียบผลสกัดข้ามวิธีภาพ (luma/flat/bin/regions-luma) จาก manifest โดยปฏิเสธแถวที่เทียบกันไม่แฟร์
- **หลักการทำงาน:** `compare_variants` อ่าน `manifest.json` ของแต่ละวิธี และ `.sections.json` แล้วติดธงต่อไฟล์: `ไม่มีผล`, `ผลเก่ากว่าผัง` (mtime เทียบไฟล์ผัง ยกเว้น regions-luma ที่ผังเขียนใหม่ทุกรอบ), `drop-empty-rows` (index มีคีย์ `rows`), `ผังต่างกัน` (ลายนิ้วมือผังต่างกันระหว่างวิธี ไม่นับ regions-luma) ยอดรวมนับเฉพาะแถวไม่มีธง (ฟิลด์ขาด, เช็คไม่ผ่าน, incomplete) `to_markdown` ทำตาราง ไฟล์ระบุว่าวัดความครบ ไม่ใช่ความถูก
- **อ้างอิง:** ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ paths.py, sections/read.py · ถูกใช้โดย cli.py · ทดสอบโดย tests/test_sections_flow.py · เข้า: manifest.json + .sections.json ออก: dict/Markdown

## src/fin_extractor/sections/combs.py
- **หน้าที่:** ขั้นอ่านกรอบเลข (ช่องกรอกเลขทีละหลัก เช่น เลขภาษี) ในขั้น ocr ของ flow หลัก: หากรอบจากภาพ final ด้วย contour แล้วอ่านทั้งแถวด้วยตัวอ่านบรรทัดบน CPU เก็บผลข้างข้อความดิบเป็น `<ไฟล์>_p1.combs.json`
- **หลักการทำงาน:** `read_dataset_combs` (cli.py เรียกหลัง `read_dataset` และ `check_dataset`) ต่อไฟล์: ภาพ final, `cm.normalize_map` (normalize แบบเดียวกับขั้น regions, dpi = `loader.pdf_dpi` x `scale`), `read_page_combs(img, lazy_reader, read_labels=(mode == "auto"), min_cells=comb_min_cells(cfg))` โดย `lazy_reader` โหลด `cpu_cell_reader` เมื่อมีกรอบให้อ่านจริงเท่านั้น (ไม่มีกรอบ = ไม่โหลดโมเดล เก็บผลว่าง) เขียน `{source, mode, signature, reads}` โดยตัดคีย์ `decision` ออก · `_signature` = JSON ของ `combs` + `openthai-text` ใน config ใช้ผลเดิมซ้ำเมื่อ `.combs.json` ไม่เก่ากว่าภาพ final และ signature ตรง (ข้ามได้ด้วย `redo`) · ต้องมี `<ไฟล์>_p1.md` อยู่แล้วจึงทำ · `combs_file`, `load_combs` (ไม่มีไฟล์ = `None`, มีไฟล์แต่ไม่พบกรอบ = `[]`, คืน `CombRead` โดยตัดคีย์ที่ไม่รู้จัก) · `comb_mode` (ใน pipeline.py): `combs.enabled: false` หรือ `mode: off` = ไม่ทำอะไร ค่าตั้งต้น `auto` · ข้อผิดพลาดใด ๆ ต่อไฟล์ถูกจับ พิมพ์เหตุผล แล้วข้ามไฟล์นั้น (flow หลักไม่ล้ม) · ขั้น extract ใน cli.py ส่งผลผ่าน `pipe.process_raw(..., comb_reads=load_combs(p))` เพื่อเติมฟิลด์ตาม `pipeline.apply_combs` และเป็นสัญญาณ ocr_agree ของ decision engine (ตรวจกับโค้ด 2026-12-17: cli.py ส่ง `comb_reads=load_combs(p)` → `pipeline.apply_combs` ติดแหล่ง `"comb"` และสร้าง `IndependentEvidence` agree/disagree/one_sided (`comb_signal` สำหรับเลขภาษี) ส่งต่อผ่าน `assess(extra_independent=...)` เข้า `review` → `decision/signals.ocr_signal` นับแหล่งที่ไม่ใช่ rules/llm เป็น ocr_agree โดย agree→agree, disagree→conflict ส่วน one_sided (มีแต่กรอบเลข ไม่มีข้อความให้เทียบ) ยังเป็น missing) ไฟล์นี้ (เพิ่มเมื่อ 2026-12-16) ทำให้ ocr_agree ใน service ไม่เป็น missing เสมออีกต่อไป
- **อ้างอิง:** docs/16-decision-engine.md, docs/05-extraction.md · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก
- **ความสัมพันธ์:** เรียกใช้ extraction/comb_tax_id.py (`CombRead`, `read_page_combs`), io, paths.py, pipeline.py (`comb_mode`, `comb_min_cells`), stages.py, sections/build.py (`page_images`) · lazy import ในฟังก์ชัน: sections/regions/comb_measure, sections/regions/run (`RegionConfig`), readers/cell.py (ตรวจด้วยการไล่ AST 2026-12-17) · ถูกใช้โดย cli.py (lazy ทั้งขั้น ocr และ extract) · ทดสอบโดย tests/test_sections_combs.py · เข้า: `final/*_p1.png` + `<ไฟล์>_p1.md` ออก: `<ไฟล์>_p1.combs.json`
