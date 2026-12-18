# ผังแบบ regions (sections/regions) และตัวหากรอบเลข

## ภาพรวมกลุ่ม

กลุ่มนี้คือขั้น 3 ของ pipeline ในโหมดค่าตั้งต้น (`sections --layout regions`): รับภาพ final ของขั้น 2 (ตั้งตรงแล้ว render 300 dpi) ย่อเป็น `ref_dpi` (200 dpi) เพื่อตรวจโครงหน้า แล้วแบ่งเป็น region/ตาราง/ช่อง ตัด crop จากภาพ final ความละเอียดเต็มส่งให้ขั้น OCR รายส่วน โค้ดส่วนใหญ่คัดลอกจากโปรเจกต์ `learning/preprocess_finance` โดยค่าคงที่วัดที่ 200 dpi นอกจากนี้มี `comb_contour.py` และ `comb_measure.py` ซึ่งเป็นตัวหา "กรอบเลข" (แถวช่องสี่เหลี่ยมกรอกตัวเลขทีละหลัก เช่น เลขประจำตัวผู้เสียภาษี) ที่ไม่ได้อยู่ในลำดับงานของ `run_page` แต่ถูกเรียกในขั้น ocr ของ flow หลักผ่าน `sections/combs.py` (`comb_measure.normalize_map` แล้ว `comb_contour.find_combs` ผ่าน `extraction/comb_tax_id.read_page_combs`) และจากสคริปต์ demo/eval (`comb_measure.measure` ยังเป็นตัววัดสำรวจเท่านั้น) ค่าของผังอยู่ที่ `configs/regions/pipeline.yaml` ไฟล์เดียวใช้กับทุกเอกสาร (ไม่มี template รายชนิด)

```
02_preprocess/<dataset>/<profile>/ (ภาพ final)
   -> run.run_page: ย่อ ref_dpi -> normalize -> mask QR/barcode -> regions (เส้นนอน/ช่องว่าง)
      -> tables (เส้นตั้ง) -> export (หดขอบ + ตัดท่อน + crop)
   -> 03_sections/<dataset>/<profile>/regions/<ไฟล์>/
        manifest.json, sections.json, crops/*.png, crops/index.json, 01..06_*.png
   -> ขั้น OCR รายส่วน (sections/read.py) อ่าน sections.json + crops/index.json

ภาพ final --> comb_measure.normalize_map --> comb_contour.find_combs (ตัวหากรอบเลขจริง)
          --> extraction/comb_tax_id.py --> sections/combs.py (ขั้น ocr ของ flow หลัก) --> .combs.json
ภาพ normalize --> comb_measure.measure   (ตัววัดสำรวจ)       --> scripts/eval, scripts/demo
```

## configs/regions/pipeline.yaml

- **หน้าที่:** ค่าตั้งของผัง regions ทั้งหมด (พิกเซลที่ 200 dpi) โหลดโดย `run.RegionConfig`
- **หลักการทำงาน:** ส่วนหลักคือ `ref_dpi: 200` · `defaults` (`use_lines`, `mask_codes`) · `normalize.margin_frac` · `mask` (เกณฑ์หา QR/บาร์โค้ด: `min_size_frac`, `qr_min_density`, `barcode_min_vert_ratio`) · `lines` (`min_len_frac`, `v_min_len_frac`) · `tables` (`vline_cover`, `col_tol_px`, `max_header_h`, `split_row_min_h`, `row_gap_px`, `min_row_h`, `anchor_tol_px` ฯลฯ) · `regions.pad_frac` · `generic` (`min_lines`, `cut_min_len_frac`, `cut_search_px`, `keep_ruled_tables`, `min_strip_px`, `band_gap_frac`, `max_bands` ฯลฯ) · `export` (`min_ink_frac`, `min_text_components: 4`, `trim`, `variants: [luma]`, `max_piece_frac: 0.3`) คอมเมนต์ในไฟล์ระบุว่าค่าคัดลอกจาก preprocess_finance ที่วัดบนสแกนชุดทดสอบชุดเดียวกัน และ `min_text_components`/`max_piece_frac` มีที่มาเขียนไว้ (`max_piece_frac` ยืมจาก MAX_PIECE_FRAC ของผัง section เดิม ยังไม่ได้วัดค่าอื่นในโหมดนี้) ค่ากรอบเลข (`combs.min_cells`) ไม่อยู่ที่นี่ แต่อยู่ใน `configs/default.yaml`
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ไม่มี template หรือการตั้งค่ารายไฟล์", "ตัด region สูงเป็นท่อน", "ไม่ส่งท่อนที่ไม่มีข้อความเข้า OCR") · docs/03-sections.md · ที่มาของค่าคือ learning/preprocess_finance ของโครงงานเอง
- **ความสัมพันธ์:** ถูกอ่านโดย `src/fin_extractor/sections/regions/run.py` (`RegionConfig`, `CONFIG_DIR = PROJECT_ROOT / "configs" / "regions"`) และอ่านตรงโดย `sections/graphics.py` (`CONFIG`, ค่า `mask`/`ref_dpi`/`export.trim_pad_px`) · `RegionConfig().cfg` ถูกใช้ต่อใน `sections/coverage.py` (`split_column`, ค่า `lines`) และ `sections/combs.py` (ส่งให้ `comb_measure.normalize_map`) · ถูกส่งเป็น `rc_cfg`/`cfg` ให้ `comb_measure.normalize_map`/`existing_structure` ในสคริปต์ demo/eval

## src/fin_extractor/sections/regions/__init__.py

- **หน้าที่:** docstring อธิบายแพ็กเกจเท่านั้น (ไม่มีโค้ด)
- **หลักการทำงาน:** สรุปว่าผัง regions รวมเทคนิค normalize, ระบาย QR/บาร์โค้ด, แถบตามเส้นนอน, ตาราง → ช่อง → key/value และตัด crop ให้เหลือข้อความ ลำดับงานอยู่ที่ `run.py`
- **อ้างอิง:** docs/03-regions.md
- **ความสัมพันธ์:** ไม่ import อะไร · ถูกอ้างเป็นแพ็กเกจโดย `comb_measure.py`, `run.py`, `split.py`, `sections/coverage.py`, `sections/graphics.py`, `sections/combs.py`, `extraction/comb_tax_id.py`, scripts/demo และ scripts/eval · ทดสอบโดย tests/test_regions.py, tests/test_regions_comb.py

## src/fin_extractor/sections/regions/masks.py

- **หน้าที่:** หน้ากากหมึก/เส้น/ข้อความที่ใช้ตรวจโครงหน้า (ใช้ภายใน ไม่ส่งเข้า OCR)
- **หลักการทำงาน:** `ink_mask` = Gaussian blur 3x3 บนภาพเทา แล้ว Otsu แบบกลับด้าน (หมึก = 255) · `line_masks(mask, min_frac)` หาเส้นนอน/ตั้งยาวด้วย morphological opening (kernel ยาว `w*min_frac` และ `h*min_frac*0.5`, ขั้นต่ำ 10 px) · `text_mask` = หมึกลบเส้นยาว (min_frac 0.1) เหลือเฉพาะข้อความ/ลายมือ ค่าคงที่วัดที่ 200 dpi จึงใช้กับภาพที่ย่อเป็น 200 dpi เท่านั้น
- **อ้างอิง:** OpenCV (Otsu threshold, morphology) · คัดลอกจาก preprocess_finance (ตามที่ docstring ระบุ) · docs/03-regions.md
- **ความสัมพันธ์:** เรียกใช้ `preprocessing/enhance.py` (`to_gray`) · ถูกใช้โดย `codes.py`, `comb_contour.py`, `comb_measure.py`, `geometry.py`, `lines.py`, `run.py`, `split.py`, `sections/graphics.py`

## src/fin_extractor/sections/regions/geometry.py

- **หน้าที่:** หากรอบอ้างอิงของหน้า (ขอบเขตเนื้อหา), ขยายกรอบ, ตัดภาพ และหดกล่องให้เหลือข้อความ
- **หลักการทำงาน:** `content_bbox` หา connected components ของ `ink_mask` (หลัง open 2x2) ทิ้งชิ้นที่เล็กกว่า `2e-5` ของพื้นที่หน้า และชิ้นที่ติดขอบ (ระยะ 8 px) ที่บาง-ยาวหรือทึบ (เงา/แถบดำของสแกนเนอร์) แล้วคืนกล่องรวมของที่เหลือ · `pad_box`/`crop` · `trim_box(text, box, pad_px=6, min_area=8)` หดกล่องตามชิ้นข้อความบนหน้ากากข้อความระดับหน้า ทิ้งชิ้นพื้นที่ < 8 และ "เศษเส้น" (ด้านสั้น ≤ 2 px และด้านยาว ≥ 15 px) ไม่เหลือ = None
- **อ้างอิง:** OpenCV `connectedComponentsWithStats` · docs/03-regions.md ("ลำดับงาน") · คัดลอกจาก preprocess_finance
- **ความสัมพันธ์:** เรียกใช้ `masks.py` · ถูกใช้โดย `codes.py`, `comb_measure.py` (`content_bbox`, `pad_box`, `crop`, `trim_box`), `run.py`, `split.py`, `sections/graphics.py` · ทดสอบโดย tests/test_regions.py

## src/fin_extractor/sections/regions/lines.py

- **หน้าที่:** ตรวจเส้นตารางนอน/ตั้ง และหาแนวตัดที่ไม่ผ่าข้อความ
- **หลักการทำงาน:** `detect_hlines` (line_masks min_frac 0.08 + dilate 1x3, เก็บ component ที่ยาว ≥ `min_len_frac`×กว้าง และหนา ≤ 2% สูง, รวมเส้นที่ห่าง ≤ 8 px; ไม่ปิดช่องว่างโดยตั้งใจ เพื่อไม่ให้เส้นจุดไข่ปลากลายเป็นเส้น) · `detect_vlines` (open แนวตั้งยาว `min_len_frac`×กว้าง, ทิ้งเส้นที่สองข้างเป็นหมึกเกิน 50% เพราะเป็นแถบสีทึบ, รวมเส้นที่ x ห่าง ≤ 6 px) · `MIN_COLUMN_RULES = 3` และ `crosses_column_rule` ตัดสินว่าแนวตัด y อยู่กลางตารางที่มีคอลัมน์ไหม (นับเส้นตั้งที่พาดผ่าน y ห่างปลายเส้นเกิน tol) · `safe_cut` เลือก y ที่ตัดแล้วไม่ผ่าข้อความ ถ้าไม่ได้ค้นหาแถวว่างภายใน `search_px`
- **อ้างอิง:** docs/03-regions.md · docs/03-sections.md · คัดลอกจาก preprocess_finance
- **ความสัมพันธ์:** เรียกใช้ `masks.py` · ถูกใช้โดย `comb_measure.py`, `run.py`, `split.py`, `sections/coverage.py` · ทดสอบโดย tests/test_regions.py

## src/fin_extractor/sections/regions/codes.py

- **หน้าที่:** หา QR/บาร์โค้ด ถอดรหัสเก็บใน manifest แล้วระบายขาวก่อนแบ่ง region
- **หลักการทำงาน:** `find_codes` ใช้ heuristic เรขาคณิตหาผู้สมัคร (close 15x15 แล้ว components) เพราะตัวตรวจ QR ของ OpenCV อย่างเดียวพลาดมาก: QR = สัดส่วน 0.7-1.4 และ density ≥ `qr_min_density`; บาร์โค้ด = สัดส่วน ≥ 2.5, อัตราส่วนพลังงานขอบตั้ง/นอน (Sobel) ≥ `barcode_min_vert_ratio` และ density ≥ 0.3 · `_bar_rows` หดกล่องบาร์โค้ดให้เหลือแถวที่มีการเปลี่ยนขาว/ดำมาก (คงเลขใต้แท่ง) · `_decode` ถอดรหัสด้วย `cv2.QRCodeDetector` / `cv2.barcode.BarcodeDetector` ที่สเกล 1x และ 2x · `blank` ระบายกล่อง (+pad 6 px) เป็นสีขาว
- **อ้างอิง:** OpenCV QRCodeDetector / barcode module · ตัวเลขเกณฑ์ที่ docstring อ้าง (ข้อความ ~0.25-0.37, QR ~0.55) เป็นค่าวัดของโครงงาน · docs/03-regions.md
- **ความสัมพันธ์:** เรียกใช้ `geometry.py`, `masks.py` · ถูกใช้โดย `run.py`, `sections/graphics.py` · ข้อมูลออก: รายการ `codes` ใน manifest (kind, box, data) · ไม่มีเทสต์ที่ import ไฟล์นี้ตรง ทดสอบทางอ้อมผ่าน tests/test_sections_flow.py (`test_qr_codes_are_blanked_before_the_layout_and_never_reach_ocr` ผ่าน `build_layouts` → `sections/graphics.py`)

## src/fin_extractor/sections/regions/split.py

- **หน้าที่:** แบ่งหน้าเป็น region: แถบตามเส้นนอน หรือแถบตามช่องว่างเมื่อมีเส้นน้อย และรวมแถบที่คั่นด้วยเส้นตั้งของตาราง
- **หลักการทำงาน:** `generic_regions`: ถ้ามีเส้นนอนยาว ≥ `cut_min_len_frac` อย่างน้อย `min_lines` (3) เส้น เรียก `line_strips` (ตัดที่เส้นด้วย `lines.safe_cut`, ผสานแถบบางกว่า `min_strip_px`, ทิ้งแถบที่แทบไม่มีหมึก `min_strip_ink`; ชื่อ `strip_NN`, mode `generic:lines`) ไม่งั้นใช้ `whitespace_bands` + `merge_bands` (รวมคู่ที่ห่างน้อยสุดจนเหลือ ≤ `max_bands`; ชื่อ `band_NN`, mode `generic:bands`) แล้ว pad กล่อง · `merge_ruled` รวมแถบติดกันที่รอยต่อมีเส้นตั้งพาด (`lines.crosses_column_rule`) เป็น region เดียว เพื่อให้หัวคอลัมน์อยู่ภาพเดียวกับแถวข้อมูล เก็บ `header` (กล่องแถบแรก) ไว้แปะซ้ำเมื่อตารางถูกตัดตามความสูง
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ตารางที่มีคอลัมน์: อยู่กับหัวคอลัมน์เสมอ") · docs/03-sections.md
- **ความสัมพันธ์:** เรียกใช้ `lines.py`, `geometry.py`, `masks.py` (และ `__init__`) · ถูกใช้โดย `run.py`, `comb_measure.py` (ใน `existing_structure` แบบ lazy import) · ทดสอบโดย tests/test_regions.py

## src/fin_extractor/sections/regions/tables.py

- **หน้าที่:** สร้างตารางจากแถบ: แถว x คอลัมน์ (เส้นตั้ง) → ช่อง และจับคู่ key/value ตามตำแหน่ง
- **หลักการทำงาน:** `separators` หา x ของเส้นตั้งที่พาดอย่างน้อย `vline_cover` ของความสูงแถว · `compatible` ตัดสินว่าสองแถวเป็นตารางเดียวกันจากเส้นตั้งด้านในที่ตรงกัน · `build_tables` จัดกลุ่มแถบที่มี ≥ 3 เส้นแบ่ง (≥ 2 ช่อง) เป็นตาราง (แถบหัวสีทึบ `_is_header_bar` เริ่มตารางใหม่หรือยืมคอลัมน์ของแถวล่าง) แถวแรก = หัว (key) แถวถัดไป = ค่า; key ของแต่ละช่องคือช่องหัวที่ซ้อนกันในแกน x มากสุด (ไม่ใช้ดัชนีคอลัมน์ เพื่อรองรับหัวที่รวมช่อง) · แถวสูงกว่า `split_row_min_h` ที่ไม่มีเส้นนอนคั่นถูกแยกเป็นรายการด้วย `split_rows` (คอลัมน์ "สมอ" ซ้ายสุดที่มีข้อความเป็นตัวเริ่มรายการ) · `_borrow_header_seps`, `_text_crosses` จัดการเส้นที่หัวตารางขาด · `header_evidence` ให้คะแนนหัวจาก 4 หลักฐานเรขาคณิต (แถวแรก, แรเงา, เติมทุกคอลัมน์, เตี้ยกว่าแถวข้อมูล) · `layout` = `grid` หรือ `boxes` · `_no_slivers` ทิ้งเศษเส้นคอลัมน์ (ใช้ซ้ำใน `pieces.py`)
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ลำดับงาน") · คัดลอกจาก preprocess_finance
- **ความสัมพันธ์:** เรียกใช้ `preprocessing/enhance.py` (`to_gray`) · ถูกใช้โดย `pieces.py`, `run.py`, `comb_measure.py` (lazy) · ทดสอบโดย tests/test_regions.py · ข้อมูลออก: `stages.tables` ใน manifest และ `kv_pairs`

## src/fin_extractor/sections/regions/pieces.py

- **หน้าที่:** หดขอบและตัด region สูงเป็นท่อนก่อนส่ง OCR โดยไม่ตัดกลางรายการ (แทน `sections.layout.split_rows` ในโหมด regions)
- **หลักการทำงาน:** `ink_runs` ระบายแถบรอบเส้นตั้ง, ลบเศษเส้นด้วย `tables._no_slivers`, หาช่วงแถวที่มีหมึก (ทิ้งช่วงสูง ≤ `SLIVER_H` = 2) · `item_starts` หา y ของบรรทัดที่มีข้อความในคอลัมน์ซ้ายสุด (เลขข้อ = รายการใหม่) · `cut_region` หดขอบบน/ล่างตามหมึก (+pad) ถ้าไม่เกิน `max_h` ก็จบ (`method` = whole) ไม่งั้นเลือกจุดตัดที่กลางช่องว่าง (`items` ถ้ามีจุดเริ่มรายการ ≥ 2 ไม่งั้น `gaps`) ทีละจุดโดยท่อนต้องสูงครึ่งถึงเต็มเพดาน เลือกช่องว่างที่กว้างสุด ถ้าไม่มีจุดในช่วงใช้จุดแรกที่เลยไป (ท่อนสูงเกินดีกว่าตัดกลางรายการ) · ไม่มีค่าคงที่ใหม่ ใช้ `tables.min_row_h` และ `export.trim_pad_px`
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "ตัด region สูงเป็นท่อน")
- **ความสัมพันธ์:** เรียกใช้ `tables.py` · ถูกใช้โดย `run.py` · ทดสอบโดย tests/test_regions.py

## src/fin_extractor/sections/regions/draw.py

- **หน้าที่:** ภาพตรวจด้วยตา (overlay region/ตาราง, contact sheet)
- **หลักการทำงาน:** `draw_regions` วาดกล่อง/ชื่อ region สีตาม `PALETTE` พร้อมเส้นนอนที่ตรวจเจอ · `draw_tables` วาดเส้นตั้ง ช่องหัว (แดง) ช่องค่า (เขียว) · `contact_sheet` ต่อภาพย่อหลายใบเป็นภาพเดียว (6 คอลัมน์ กว้างภาพละ 400 px) ใช้ debug เท่านั้น
- **อ้างอิง:** OpenCV drawing · ออกแบบเองของโครงงาน ไม่มีแหล่งอ้างอิงภายนอก (คัดลอกจาก preprocess_finance)
- **ความสัมพันธ์:** ไม่ import โมดูลของโครงงาน · ถูกใช้โดย `run.py` · ข้อมูลออก: 04_regions.png, 05_tables.png, 06_pieces.png, contact_sheet.png

## src/fin_extractor/sections/regions/run.py

- **หน้าที่:** ลำดับงานของโหมด regions ต่อหนึ่งหน้า และวนทั้งชุดข้อมูล เขียนภาพตรวจ + crop + manifest
- **หลักการทำงาน:** `run_page`: ย่อภาพเป็น `ref_dpi` (ไม่ขยายภาพเล็ก) → `geometry.content_bbox` + pad = normalize → `codes.find_codes`/`blank` → `lines.detect_hlines/vlines` → `split.generic_regions` → `tables.build_tables` (เฉพาะเมื่อ mode เป็น `generic:lines`) → export: `split.merge_ruled` (เมื่อ `keep_ruled_tables`) → ต่อ region: `trim_box`, ข้ามถ้าหมึกน้อยกว่า `min_ink_frac`, `pieces.cut_region` ตัดท่อน, `has_text` นับชิ้นข้อความบนภาพท่อนจริงต้อง ≥ `min_text_components` ไม่งั้นข้าม (`skipped`), ท่อนต่อ ๆ ไปของตารางมีแถวหัวคอลัมน์แปะบน (`header`) · `write` เขียน crop ตาม `variants` (`VARIANT_FUNCS`: color/luma/flat/bin) · `write_ocr_index` เขียน `sections.json` (`source: regions`) และ `crops/index.json` ให้ขั้น OCR อ่านเฉพาะ region (ไม่อ่านช่องตาราง เพื่อไม่ให้ข้อความซ้อน) · `run_dataset` วนภาพจาก `paths.preprocess_final` เขียน `summary.json` และ `contact_sheet.png` เมื่อรันทั้งชุด · พิกัดใน manifest มีทั้งบนสำเนา ref_dpi (`box`) และภาพ final (`box_page`) · `RegionConfig` โหลด yaml ครั้งเดียว
- **อ้างอิง:** docs/03-regions.md ("ลำดับงาน", "ผลอยู่ที่ไหน") · docs/03-sections.md · PyYAML, OpenCV
- **ความสัมพันธ์:** เรียกใช้ `config.py`, `io`, `preprocessing`, `sections/images.py`, และ `codes/draw/geometry/lines/masks/pieces/split/tables` ของแพ็กเกจนี้ รวมถึง import ภายในฟังก์ชัน `run_dataset` (lazy): `io.read_image`, `stages.read_meta`, `sections/build.page_images` · ถูกใช้โดย `cli.py`, `sections/coverage.py` (lazy `RegionConfig`), `sections/combs.py` (lazy `RegionConfig`), scripts/demo/comb_view_app.py, ocr_demo_app.py, scripts/eval/measure_combs.py · ทดสอบโดย tests/test_regions.py, tests/test_coverage.py · ข้อมูลเข้า `02_preprocess/<dataset>/<profile>/` ออก `03_sections/<dataset>/<profile>/regions/<ไฟล์>/`

## src/fin_extractor/sections/regions/comb_measure.py

- **หน้าที่:** ตัววัดผู้สมัครกรอบเลขแบบหลวม ๆ (เฟส 0) เพื่อให้คนดูเรขาคณิต ไม่ใช่ตัวตรวจจริง และเป็นที่อยู่ของ `normalize_map` ที่ flow หลักใช้เตรียมภาพก่อนหากรอบเลข (ผ่าน `sections/combs.py`)
- **หลักการทำงาน:** `measure` หา "ชิ้นเส้นตั้งสั้น" (`_vertical_pieces`: open แนวตั้ง) จัดแถวตามระดับปลายบน/ล่าง (`_rows`) ตัดเป็นชุดที่ระยะห่างศูนย์กลางเส้นสม่ำเสมอ (`_even_runs`) แล้ววัด pitch, cell_w, ความหนาเส้น, ความยาวเส้นขอบบน/ล่าง (`_edge_run_frac`) และจำนวนชิ้นข้อความต่อช่อง (`count_text_components`) · คีย์เวิร์ดของ `measure` เป็นแค่ตัวกรองสำรวจ ไม่ถูกเขียนลง pipeline.yaml · `normalize_map`/`normalize` ทำ normalize ซ้ำแบบเดียวกับ `run_page` พร้อมคืนสเกล/offset เพื่อแปลงพิกัดกลับ · `existing_structure` เรียกฟังก์ชันเดิม (vlines, ตาราง, region) และ `compare_existing` เทียบเส้นคั่นกับ vline เดิม (รายงานอย่างเดียว) · `thumbnail` ตัดภาพขยายให้คนดู
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "กรอบเลขช่องตัวเลข") · แผนเดิม docs/draft-13-comb-detector-tdd-plan.md (docstring ระบุว่าอยู่ใน git history) · ออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ `geometry.py`, `lines.py`, `masks.py` และ import ภายในฟังก์ชัน `existing_structure` (lazy) ของ `split.py`, `tables.py` · ถูกใช้โดย `sections/combs.py` (lazy, `normalize_map`), scripts/demo/comb_draw.py, comb_view_app.py, ocr_demo_app.py, scripts/eval/measure_combs.py · ทดสอบโดย tests/test_regions_comb.py

## src/fin_extractor/sections/regions/comb_contour.py

- **หน้าที่:** ตัวหากรอบเลขจริง: หาแถวช่องสี่เหลี่ยมขนาดเท่ากันที่กรอกตัวเลขทีละหลัก (จำนวนช่อง/การจัดกลุ่มไม่ตายตัว) และเตรียมภาพรายช่อง/รายแถวให้ตัวอ่าน
- **หลักการทำงาน:** `find_cells` ใช้ `ink_mask` → close (kernel = `close_k`×ความหนาเส้น t) → `findContours(RETR_CCOMP)` เก็บ hole ที่ `approxPolyDP` (ε = t) ได้ 4 จุดและเต็มกล่อง (`min_fill` = 1 − t(w+h)/(wh)) · `stroke_thickness` วัด t จาก distance transform · เกณฑ์ทั้งหมดคิดเป็นเท่าของ t: `EDGE_TOL`=2, `SIZE_TOL`=1, `CELL_MIN_T`=6, `ROBUST_K`=3×1.4826 (3σ จาก MAD), `ROW_OVERLAP`=0.5 · `find_combs`: ลองหลายระดับ close (`close_ks` = 1.0, 0.5, 0.0, 2.0) และหลายวิธี (`cells` เส้นคั่นทึบ `_match_cells`, `boxes` เส้นประ `_match_boxes`/`_match_boxes_known`, `union` รวมระดับ, `template` กู้ช่องหายจากรูปแบบ `_template_combs`, และ `_fill_gaps`) ให้ผู้สมัครแข่งกันด้วย `_score` (ช่องมากสุด → เติมน้อยสุด → ความกว้างต่างน้อยสุด) ตัดกรอบที่ทับกัน แล้วเรียงบนลงล่าง · ผลต่อกรอบเลข: cells, groups, sizes, `structure` ("1-4-5-2-1" = เลขผู้เสียภาษี 13 หลัก `PATTERN`/`PATTERNS`, "equal", "unknown"), method, bbox, filled · `MIN_CELLS` = 8 (ที่มาของค่าวัดบนภาพ final 18 หน้า เขียนในคอมเมนต์ที่ตัวแปร; ส่งทับด้วย config `combs.min_cells` ได้) · ตัวช่วยอ่าน: `strip_dividers`/`cell_crops` (ลบเส้นคั่น), `digit_crops` (เก็บเฉพาะชิ้นเลข), `row_image` (ต่อทั้งกรอบเลขเป็นบรรทัดเดียว คั่น/ขอบ `ROW_MARGIN`=`ROW_GAP`=1.0 t), `cell_has_digit` (ใช้ตัดสินช่องว่าง ไม่ใช้อ่านเลข) · คอมเมนต์ที่ตัวแปรระบุว่า `ROW_MARGIN/ROW_GAP` ทดสอบกับตัวอ่าน OpenThai rec (CPU) 20 แบบแล้วอ่านได้เลข 13 หลักตรงกันทุกแบบ จึงเลือกค่ากลาง
- **อ้างอิง:** docs/03-regions.md (หัวข้อ "กรอบเลขช่องตัวเลข (comb detector)", 2026-12-08) · OpenCV (`findContours`, `approxPolyDP`, `distanceTransform`) · MAD → σ (×1.4826) เป็นธรรมเนียมสถิติที่คอมเมนต์ในไฟล์อ้างเอง · รูปแบบ 1-4-5-2-1 = เลขประจำตัวผู้เสียภาษี 13 หลักบนแบบฟอร์มสรรพากรตามที่ไฟล์ระบุ · ส่วนที่เหลือออกแบบเองของโครงงาน
- **ความสัมพันธ์:** เรียกใช้ `masks.py` (`ink_mask`) · ถูกใช้โดย `extraction/comb_tax_id.py` (ซึ่ง `sections/combs.py` เรียกในขั้น ocr ของ flow หลัก), scripts/demo/comb_draw.py, ocr_demo_app.py · ทดสอบโดย tests/test_regions_comb.py · ข้อมูลเข้า = ภาพ normalize (จาก `comb_measure.normalize`) ออก = dict ของกรอบเลข/ภาพรายช่อง/ภาพบรรทัดส่งตัวอ่านเลข
