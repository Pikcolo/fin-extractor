# แผน TDD: ตัวตรวจช่องตัวเลขแบบกล่อง (comb detector) ในผัง regions (ร่าง 2026-12-03)

> **ถูกแทนที่แล้ว (2026-12-08): ไฟล์นี้เหลือไว้เพื่อประวัติเท่านั้น ควรลบ (`git rm`)** ที่ทำจริงและสิ่งที่ยังค้างย้ายไปแล้วที่
> - ตัวตรวจ (contour ไม่ใช่ projection ตามเฟส 1-3 ของแผนนี้ ไม่มีไฟล์ `comb.py`/`combs.*` ใน `pipeline.yaml`): [03-regions.md](03-regions.md) หัวข้อ "หวีช่องตัวเลข"
> - อ่าน + เติมฟิลด์ (`readers/cell.py`, `extraction/comb_tax_id.py`, `comb_field.py`, `pipeline.apply_combs`): [05-extraction.md](05-extraction.md)
> - งานค้าง (เฟส 4 ต่อ `run_page`: `crops/combs/`, `07_combs.png`, manifest, เกณฑ์ผ่าน baseline, เฟส 5 config): [03-regions.md](03-regions.md) หัวข้อ "ยังไม่ทำ: ต่อหวีเข้า `run_page`"
> เนื้อหาด้านล่างเป็นแผนเดิม ไม่ได้ตรวจกับโค้ดและหลายส่วนเลิกใช้แล้ว

ที่มาของงาน: ฟอร์ม 50 ทวิ พิมพ์เลขประจำตัวผู้เสียภาษี 13 หลักเป็น "หวี" (comb) คือกล่องตัวเลขเรียงกันเป็นกลุ่ม 1-4-5-2-1 มีเส้นตั้งบาง ๆ คั่นทุกช่อง และขีดสั้นคั่นระหว่างกลุ่ม ตอนนี้ผัง regions ส่งทั้งแถวเข้า OCR พร้อมเส้นคั่น commit c0e30da ต้องเพิ่มคำเตือนผู้ตรวจเมื่อเลขภาษีของ 50 ทวิอ่านได้ไม่ครบ **สมมติฐาน (ยังไม่ได้ยืนยัน)**: เส้นคั่นถูกอ่านเป็น `1`/`|` หรือทำให้หลักหาย ให้ตรวจจากข้อความ OCR ของ 1307 ที่มีอยู่บนดิสก์ (อ่านไฟล์ ไม่รัน OCR) ในเฟส 0 ก่อนอ้างเป็นเหตุ บนสแกน 1307 เห็นหน้าละ 2 หวีต่อแถบ (แถบผู้จ่าย และแถบผู้ถูกหัก) หวีที่สองของแต่ละแถบอาจว่าง

เอกสารนี้เป็นแผนให้ session อื่นเขียนโค้ดตาม **ยังไม่มีโค้ดใด ๆ** ทุกตัวเลขเกณฑ์ในแผนเป็นชื่อคีย์ config (`combs.*`) ค่าจริงมาจากการวัดในเฟส 0 เท่านั้น (กฎของโปรเจกต์: ค่าคงที่ต้องมีที่มาหรือผลวัด ห้ามเดา) ทุกขั้นเป็น CPU ล้วน ไม่รัน Paddle/OCR (ขั้น `regions` เป็น OpenCV ล้วน `cli.py` บรรทัด 6 ระบุ "CPU ไม่ OCR" และ `regions/codes.py` import แค่ cv2/numpy ให้ตรวจซ้ำก่อนเริ่มว่า `cmd_regions` ไม่โหลดโมเดลใด)

## 1. เป้าหมาย / ไม่ใช่เป้าหมาย / เกณฑ์ผ่าน

เป้าหมาย
- ขั้นใหม่ `combs` ใน `run_page` หา หวี → แยกกลุ่ม → แยกช่อง แล้วเขียน crop รายช่อง + crop ทั้งหวีที่ลบเส้นคั่นแล้ว + ข้อมูลใน `manifest.json`
- opt-in: เงื่อนไขไม่ครบ = ไม่ตรวจพบ = พฤติกรรมเดิมทุกอย่าง (แถวยังถูกส่ง OCR ทั้งแถวเหมือนเดิม)

ไม่ใช่เป้าหมาย
- ไม่แก้ region, ตาราง, `vlines`, `hlines`, `06_pieces`, `sections.json`, `crops/index.json` ขั้น combs **อ่าน** `img`/`text`/`vlines` อย่างเดียว ไม่เขียนกลับ นี่คือสิ่งที่รับประกันว่าผลเดิมไม่เปลี่ยน
- ไม่ OCR ช่อง (ยกเว้นเฟส 6 ซึ่งเป็นทางเลือก) ไม่ป้อนผลเข้า extraction ในแผนนี้
- ไม่ทำ template รายฟอร์ม (สอดคล้องกับ "ไม่มี template หรือการตั้งค่ารายไฟล์" ใน docs/03-regions.md)

เกณฑ์ผ่าน (วัดบนสแกน 18 ใบ ไม่มีเฉลย ตัวเทียบคือรายการที่ **ผู้ใช้ยืนยัน**)
1. รายการคาดหวัง: ไฟล์ `docs/draft-13-comb-measurements.md` (สร้างในเฟส 0) มีตาราง หน้า → หวีที่มีจริง (แถบ, ลำดับในแถบ, โครงกลุ่ม, ว่างหรือไม่) ซึ่งผู้ใช้ติ๊กยืนยันแล้ว
2. หวีที่ยืนยันแล้วถูกตรวจพบครบ และจำนวนช่องต่อกลุ่มตรงกับโครงที่ยืนยัน
3. หน้าที่ไม่มีหวี: ตรวจพบ 0 หวี (ไม่มี false positive เลย)
4. ทั้ง 18 หน้า (รวมหน้าที่มีหวี) เทียบกับ baseline ของเฟส 0:
   - `sections.json` และ `crops/index.json` เหมือนทุกไบต์ ผลที่ตามมา: ลายนิ้วมือผัง `sections/read.py::fingerprint` (l.46–49 ใช้แค่ `id` + `bbox` + `masked` ของส่วนที่ `keep` จาก sections.json) ไม่เปลี่ยน ผล OCR เดิมจึงยังใช้ได้ ไม่มีการอ่าน OCR ใหม่ (ไม่แตะ GPU)
   - sha256 ของ crop region (`crops/*.png` ชั้นบนสุด) และ `crops/tables/**` เหมือนเดิม ไฟล์ใหม่อยู่ใต้ `crops/combs/` เท่านั้น
   - ไม่เทียบ `manifest.json` ทั้งไฟล์ (`elapsed_s` เปลี่ยนทุกครั้ง, `n_files` โตบนหน้าที่มีหวี) แต่เทียบ `stages` อื่นนอกจาก `combs` และรายการใน `export.files` ที่ไม่ใช่หวี
5. ผู้ใช้ดู `07_combs.png` ของหน้าที่มีหวีแล้วยืนยันว่ากรอบช่องตรง (ตรวจด้วยตา ไม่ใช่เฉลยที่ Claude ติดป้ายเอง)

## 2. การออกแบบ

### 2.1 ตำแหน่งในลำดับงาน
`run.py` ตอนนี้: normalize (l.76) → mask (l.99) → regions (l.113) → tables (l.123–133) → export (l.135–) ตรวจเลขบรรทัดซ้ำก่อนแก้
- ตรวจหวีหลัง tables (หลัง `m["stages"]["tables"] = ...` l.133) บนสำเนา `img` ที่ ref_dpi (200 dpi) ใช้ `text` (l.124) และ `vlines` (l.116) ที่มีอยู่แล้ว
- เขียนไฟล์ในช่วง export **หลังวง region และตาราง** (หลัง l.229 ก่อน `m["stages"]["export"] = ...` l.230) และต้องเขียนด้วยรายการแยก (`comb_files`) ไม่ใส่ใน `files` หรือถ้าใส่ใน `files` ต้องไม่มีคีย์ `"region"` (ตัวกรองของ `write_ocr_index` l.250 และ `shown` l.233–234 ใช้ `"region" in f`) แนะนำ: ใส่ใน `files` ได้ (n_files นับรวม) แต่ meta มีแค่ `{"comb": id, "cell": k, ...}` ไม่มี `region` แล้วมีเทสต์คุมไว้
- `07_combs.png` = `draw.draw_combs(pieces_overlay, combs)` ต้องวางหลัง `pieces_overlay` ถูกสร้าง (l.235) คือหลัง `snap("06_pieces", ...)` l.236 ก่อนเขียน manifest l.238 เรียก `snap` เฉพาะเมื่อ `combs` ไม่ว่าง ไฟล์เก่าถูกล้างโดย glob `[0-9][0-9]_*.png` (l.62) อยู่แล้ว ไม่ต้องแก้ส่วนล้าง
- `save_image` (`io/loader.py` l.28–30) สร้างโฟลเดอร์แม่เอง `crops/combs/` จึงไม่ต้อง mkdir

### 2.2 อัลกอริทึม (ทุกค่าเป็นคีย์ใน `combs:` ของ pipeline.yaml หน่วย px ที่ 200 dpi, `_frac` = สัดส่วนความกว้างหน้า)
1. **หน้ากาก** ใช้ `ink = ink_mask(img)` (ไม่ใช่ `text` เพราะ text_mask ลบเส้นยาวเกิน 10% ของหน้า ซึ่งขอบบน/ล่างของหวีอาจยาวถึง) ตรวจซ้ำในเฟส 0 ว่าขอบหวียาวกี่ % ของหน้า
2. **เส้นนอนสั้น** `detect_hlines` ทิ้งเส้นสั้นกว่า 25% ของหน้า จึงหาเองด้วย morphological open แนวนอน kernel ยาว `combs.rule_min_len_px` บน `ink` ได้ชิ้นเส้นนอนสั้น
3. **กล่องกลุ่มผู้สมัคร** จับคู่เส้นนอนบน/ล่างที่ x ซ้อนกันอย่างน้อย `combs.pair_overlap_frac` และห่างกันในช่วง `[cell_h_min_px, cell_h_max_px]` ทางเลือกที่ต้องตัดสินในเฟส 0: ถ้ากลุ่มมีกรอบปิดครบ ใช้ `cv2.findContours(RETR_LIST)` บนหน้ากากเส้น (นอน ∪ ตั้งสั้น) แล้วกรองสี่เหลี่ยมตามขนาดแทน เลือกวิธีตามที่เห็นบนสแกนจริง
4. **จัดแถว** กลุ่มที่ `|y0_a − y0_b| ≤ combs.row_tol_px` และสูงใกล้กัน = หวีแถวเดียวกัน เรียงตาม x กลุ่มที่ห่างกันเกิน `combs.max_group_gap_px` = คนละหวี (สองหวีในแถบเดียวกัน)
5. **เส้นคั่นช่องด้วย vertical projection** ในกล่องกลุ่ม:
   - ตัดขอบบน/ล่างออก `combs.rule_inset_px` (ไม่ให้เส้นขอบนอนนับเป็นหมึกทุกคอลัมน์)
   - นับหมึกต่อคอลัมน์ คอลัมน์ที่หมึก ≥ `combs.divider_cover` ของความสูงช่อง = ผู้สมัครเส้นคั่น
   - รวมคอลัมน์ติดกัน (ความหนา ≤ `combs.divider_max_w_px`) เป็นเส้นเดียว x = กึ่งกลาง
   - ตัวเลขแตะเส้นคั่น: ตัวเลขไม่ครอบความสูงทั้งช่อง จึงไม่ผ่านเกณฑ์ cover แต่ทำให้คอลัมน์ข้าง ๆ หนาขึ้น ใช้ "แนวแคบที่สุดที่ครอบเต็มความสูง" ไม่ใช่ความกว้างของชิ้นหมึก
   - เส้นขาด/สแกนจาง: ถ้าเส้นคั่นที่คาดไว้ (จากระยะห่างช่องเฉลี่ย) หายไป ให้เติมจากตำแหน่งที่คาดถ้าอยู่ในช่วง `combs.pitch_tol_px` ของเส้นข้างเคียง
   - เอียงเล็กน้อย: ขั้น 2 แก้เอียงแล้ว แต่ยอมให้เส้นเอียงได้ด้วยการหา projection ในหน้าต่างแนวตั้งหลายช่วง (บน/กลาง/ล่าง) แล้วรับเส้นที่ x ต่างกัน ≤ `combs.skew_tol_px`
6. **ตรวจโครงกลุ่ม** จำนวนช่องของแต่ละกลุ่มต้องตรงกับหนึ่งในรายการ `combs.group_patterns` (ค่าเริ่มคือโครงที่ผู้ใช้ยืนยันในเฟส 0 เช่นโครงเลข 13 หลัก ไม่ฝังในโค้ด) ถ้าเจอเป็นแถบเดียวไม่มีขีดคั่นกลุ่ม แต่ช่องกว้างเท่ากัน (ส่วนต่าง ≤ ช่วงที่วัดได้) และจำนวนช่องรวมตรงกับผลรวมของ pattern ใด → แบ่งกลุ่มตาม pattern นั้น (equal-width fallback) และบันทึก `structure: "equal_width"`
7. **ช่องว่าง** ภาพช่องย่อ (inset จากเส้นคั่น `combs.cell_inset_px`) ใช้ **เฉพาะตัวกรองชิ้น** ของ `has_text` (run.py l.186–196: พื้นที่ ≥ 8 px และด้านสั้น > 2 px) ห้ามใช้ `export.min_text_components` (= 4) เป็นเกณฑ์จำนวน เพราะค่านั้นวัดบนท่อน OCR ทั้งท่อน ตัวเลขหนึ่งหลักมีราว 1 ชิ้น จะถูกนับว่าว่างทุกช่อง เกณฑ์จำนวนชิ้นต่อช่อง `combs.cell_min_components` มาจากเฟส 0 (จำนวนชิ้นในช่องว่างเทียบช่องที่มีเลข)
8. **ล้มเหลว → ไม่ตรวจพบ** (ไม่ต้องมี fallback ใหม่ เพราะ region เดิมยังส่งแถวทั้งแถวอยู่แล้ว) ทิ้งผู้สมัครและบันทึกเหตุผลใน `m["stages"]["combs"]["rejected"]` เมื่อ:
   - ไม่มีกล่องผู้สมัคร หรือจำนวนช่องไม่ตรง pattern ใด
   - ความกว้างช่องแกว่งเกินช่วงที่วัด
   - อยู่ในตารางที่คอลัมน์**ไม่ใช่**เส้นคั่นของหวีเอง (เงื่อนไขนี้ใส่ก็ต่อเมื่อเฟส 0 ยืนยันว่า: เส้นคั่นของหวีจริงอยู่หรือไม่อยู่ใน `vlines`/`tbls` ถ้าเส้นคั่นยาวถึง `v_min_len_frac` `build_tables` อาจห่อหวีเป็นตารางของตัวเอง กฎ "อยู่ในตาราง = ทิ้ง" แบบหยาบจะทิ้งเป้าหมายจริง)
9. **ลบเส้นคั่น** สำหรับ crop ทั้งหวี: ทำหน้ากากเส้นจากชิ้นเส้นตั้งที่ยาว ≥ `combs.divider_min_len_px` ใน x-band ของเส้นคั่นเท่านั้น (open แนวตั้ง) + เส้นขอบบน/ล่าง + ขีดคั่นกลุ่ม แล้วระบายเป็นสีพื้นเฉพาะพิกเซลในหน้ากากนั้น **ห้าม** ระบายทั้งคอลัมน์ ตัวเลขที่แตะเส้นต้องเหลืออยู่ (มีเทสต์)

### 2.3 พิกัดและโครงข้อมูล (`src/fin_extractor/sections/regions/comb.py` ใหม่)
ทุกกล่องใน comb.py เป็นพิกัดสำเนา normalize (เหมือน `box` ของ region) แปลงเป็นภาพเต็มด้วย `to_page` ใน run.py เท่านั้น

```python
@dataclass
class CombCell:
    index: int                # 0.. ทั้งหวี
    group: int
    box: Box                  # ภายในเส้นคั่น (inset แล้ว)
    empty: bool

@dataclass
class Comb:
    id: int
    box: Box                  # ครอบทุกกลุ่ม
    groups: list[Box]
    pattern: tuple[int, ...]  # เช่นโครงที่ยืนยันในเฟส 0
    structure: str            # "dashes" | "equal_width"
    dividers: list[int]       # x ของเส้นคั่น
    cells: list[CombCell]

def short_hrules(ink: np.ndarray, cfg: dict) -> list[dict]            # {y, x0, x1}
def group_candidates(ink: np.ndarray, cfg: dict) -> list[Box]
def cluster_rows(groups: list[Box], cfg: dict) -> list[list[Box]]     # หนึ่งรายการ = หนึ่งหวี
def find_dividers(ink: np.ndarray, group: Box, cfg: dict) -> list[int]
def match_pattern(cell_counts: list[int], widths: list[int], cfg: dict) -> tuple[tuple[int, ...], str] | None
def is_empty_cell(text: np.ndarray, box: Box, min_components: int) -> bool  # min_components = combs.cell_min_components
def detect_combs(img: np.ndarray, text: np.ndarray, vlines: list[dict], tables: list[dict], cfg: dict) -> tuple[list[Comb], list[dict]]  # (combs, rejected)
def rule_mask(ink: np.ndarray, comb: Comb, cfg: dict) -> np.ndarray   # 255 = เส้นคั่น/ขอบ/ขีด (พิกัดสำเนา ขนาดเท่ากล่องหวี)
```

ใน run.py: แปลง `rule_mask` เป็นขนาดภาพเต็มด้วย `cv2.resize(..., INTER_NEAREST)` ตามกล่อง `to_page(comb.box)` แล้ว dilate ด้วยความกว้างขอบเบลอของเส้น (`combs.rule_fringe_px` วัดในเฟส 0 บนภาพ 300 dpi) เพราะขอบ anti-alias ของเส้นที่ความละเอียดเต็มกว้างกว่าหน้ากากที่ขยายมา จากนั้นสร้าง `sub` ที่ระบายขาวตรงหน้ากาก **ก่อน** เรียก `VARIANT_FUNCS` ทางที่ง่ายที่สุด: เพิ่มพารามิเตอร์ `src: np.ndarray | None = None` ให้ `write()` (ค่าเริ่ม = `page`) แล้วส่งสำเนา page ที่ระบายเฉพาะกล่องหวีแล้วเข้าไป ไม่แก้ `page` ตัวหลัก

ไฟล์: `crops/combs/c<ID>_cell<KK>__<variant>.png` (เฉพาะช่องไม่ว่าง ตามแบบช่องตาราง `c["empty"]` l.219) และ `crops/combs/c<ID>__<variant>.png` (ทั้งหวี ลบเส้นแล้ว) variant = `export.comb_variants` (ค่าเริ่มเท่ากับ `cell_variants` จนกว่าจะวัด)
manifest (รูปเดียวเสมอ): `m["stages"]["combs"] = {"enabled": bool, "combs": [asdict + "crop", cell "crop"], "rejected": [...]}` ปิดตัวตรวจ = `{"enabled": false, "combs": [], "rejected": []}` ไม่มีตัวอ่าน manifest.json ภายนอก (ตรวจซ้ำด้วย grep `manifest.json` ก่อนแก้)

## 3. เฟส TDD

ไฟล์เทสต์: `tests/test_regions_comb.py` ใหม่ (แบนราบ ไม่มี conftest ฟิกซ์เจอร์อยู่ในไฟล์ ใช้ numpy + `cv2.rectangle/line/putText` + `tmp_path` ห้ามอ่าน `data/`) docstring/คอมเมนต์ภาษาไทย ฟังก์ชันวาดภาพหลักอยู่ในไฟล์นี้:

```python
G = RegionConfig().cfg["combs"]["synthetic"]  # เรขาคณิตที่วัดในเฟส 0 (ที่เดียว) ไม่พิมพ์ตัวเลขซ้ำในเทสต์
def _comb(img, x, y, pattern, digits=None, *, dashes=True, divider_px=None, broken=(), skew_px=0) -> list[Box]
def _page_with_combs(...) -> np.ndarray      # หน้าสี 300 dpi เหมือน _invoice_page (ย่อเหลือ 200 dpi ใน run_page)
```
ค่าคลาดเคลื่อน (tolerance) ใน assert ได้จากช่วง min/max ที่วัดในเฟส 0 ไม่ใช่เปอร์เซ็นต์ที่ตั้งเอง

### เฟส 0: baseline + วัด (ก่อนโค้ดตรวจหวีทุกบรรทัด)
ขั้นตอน
1. **เก็บ baseline ก่อน** (run_page ล้าง page_dir ทุกครั้ง ผลเดิมจะหายทันทีที่รันโค้ดใหม่ และอาจเก่ากว่า HEAD): ที่ HEAD รัน `.venv\Scripts\python.exe -m fin_extractor regions data/01_input/finance_doc_scan --no-debug-images` แล้วคัดลอก `sections.json`, `crops/index.json`, `manifest.json` ของทุกหน้า + sha256 ของทุก `crops/**/*.png` ไปไว้ใน scratchpad (ไม่ commit)
2. ตรรกะการวัดอยู่ใน `src/fin_extractor/sections/regions/comb_measure.py` (`measure(img) -> list[dict]` เทสต์ import ได้ตรง ๆ: ไม่มีเทสต์เดิมที่ import โมดูลจาก `scripts/` แบบปกติ มีแต่ `importlib.util.spec_from_file_location` ใน test_groundtruth.py) ส่วน `scripts/eval/measure_combs.py` เป็นแค่ CLI บาง ๆ (CPU): อ่าน `data/02_preprocess/finance_doc_scan/default/final/<stem>/<stem>_p1.png` + `.meta.json` ย่อเป็น ref_dpi ด้วย `pdf_dpi × meta scale` และ normalize ด้วย `geometry.content_bbox` + `pad_box` แบบเดียวกับ `run_page` (เรียกฟังก์ชันเดิม ไม่คัดลอกโค้ด) พิกัดจึงตรงกับ manifest
3. ตัวหาผู้สมัครแบบหลวม (ไม่ใช่ตัวตรวจจริง): ชิ้นเส้นตั้งสั้นที่เรียงเป็นแถวระยะห่างสม่ำเสมอ ≥ 2 ชิ้น พิมพ์ตาราง + บันทึก thumbnail ต่อผู้สมัครที่ `scratchpad/combs/<stem>_<k>.png`
4. **ผู้ใช้ติ๊ก** ว่าผู้สมัครใดเป็นหวีจริง และโครงกลุ่มของแต่ละหวี (หวีที่สองของแถบเป็นเลขอะไร โครงเดียวกันหรือไม่) บันทึกใน `docs/draft-13-comb-measurements.md`
5. วัดเฉพาะหวีที่ยืนยัน แล้วพิมพ์ min/median/max ของ:
   - เรขาคณิต: ความสูง/กว้างช่อง, ระยะ pitch ของเส้นคั่น, ความหนาและความยาวเส้นคั่น, ช่องว่างระหว่างกลุ่ม, ขนาดขีดคั่นกลุ่ม, ช่องว่างระหว่างหวีสองตัวในแถบเดียว, ความยาวขอบบน/ล่างเทียบความกว้างหน้า (เกิน 10% ไหม = text_mask ลบออกไหม), มุมเอียงที่เหลือ
   - ความกว้างขอบเบลอของเส้นบนภาพ final 300 dpi (สำหรับ `rule_fringe_px`)
   - จำนวนชิ้นข้อความ (ตัวกรองของ has_text) ในช่องว่างเทียบช่องที่มีเลข
   - ความสัมพันธ์กับผลเดิม: เส้นคั่นอยู่ใน `vlines` ไหม (ยาวถึง `v_min_len_frac × width` ไหม), หวีอยู่ใน `tbls` ไหม, ระยะจาก vline ใกล้สุด (`pieces.ink_runs` blank ±6 px รอบ vline), region ที่ครอบหวีถูก `has_text` ทิ้งไหม
   - ข้อความ OCR เดิมของแถวหวีบนดิสก์ (ยืนยัน/ล้มสมมติฐานในบทนำ)
6. เขียนผลลง `docs/draft-13-comb-measurements.md` แล้วเพิ่มส่วน `combs:` ใน pipeline.yaml **ตอนท้ายเฟสนี้** ทุกค่ามีคอมเมนต์ที่มา (หน้าไหน, ค่าที่วัด, เหตุผลที่เลือก เช่น "min ของที่วัด − ส่วนต่าง max−median") และ `combs.synthetic` สำหรับฟิกซ์เจอร์ ตั้ง `defaults.combs: false` ไว้ก่อน

RED (เทสต์ของสคริปต์ ใน `tests/test_regions_comb.py`)
- `test_measure_combs_reports_cell_pitch_of_a_drawn_comb` วาดหวีด้วยค่าสุ่มที่เทสต์กำหนดเอง (เป็นข้อมูลเข้า ไม่ใช่เกณฑ์) assert สคริปต์รายงานความกว้างช่อง/ความหนาเส้นตรงกับที่วาด ±1 px (ความละเอียดของการ rasterize)
- `test_measure_combs_finds_no_candidate_on_a_blank_page`

GREEN: `comb_measure.measure` + CLI บาง ๆ ใน scripts/eval REFACTOR: ย้ายตัวช่วยที่ใช้ซ้ำได้จริงไป comb.py ในเฟส 1 เท่านั้น

### เฟส 1: เส้นนอนสั้น + กล่องกลุ่ม + จัดแถว
RED
- `test_short_hrules_finds_rules_shorter_than_detect_hlines_keeps` วาดขอบบน/ล่างของหวีหนึ่งกลุ่ม assert `short_hrules` คืน 2 เส้นที่ y ตรง และ `lines.detect_hlines` คืน 0 (ยืนยันว่าต้องมีตัวหาเอง)
- `test_short_hrules_ignores_dotted_leaders` ใช้ลายจุดเดียวกับ `test_detect_hlines_ignores_dotted_leaders`
- `test_group_candidates_returns_one_box_per_group` วาดกลุ่มตาม pattern ที่ยืนยัน assert จำนวนกล่อง = จำนวนกลุ่ม และกล่องครอบขอบที่วาด
- `test_group_candidates_rejects_boxes_outside_measured_height` กล่องสูงกว่า `cell_h_max_px` และเตี้ยกว่า `cell_h_min_px` ไม่ถูกเลือก
- `test_cluster_rows_separates_two_combs_on_one_strip` สองหวีในแถบเดียว ห่างกันมากกว่า `max_group_gap_px` → 2 รายการ
- `test_cluster_rows_keeps_groups_of_one_comb_together`
GREEN: open แนวนอน + จับคู่บน/ล่าง หรือ findContours ตามที่เฟส 0 เลือก REFACTOR: รวมการอ่าน cfg ไว้ที่ dataclass `CombConfig.from_dict`

### เฟส 2: แยกช่องด้วย projection
RED
- `test_find_dividers_on_a_clean_group` dividers = ตำแหน่งที่วาด (±ความหนาเส้นที่วัด)
- `test_find_dividers_with_a_digit_touching_a_divider` putText ตัวเลขชิดเส้นจนหมึกติดกัน assert จำนวนและตำแหน่งเส้นไม่เปลี่ยน
- `test_find_dividers_fills_a_broken_divider` เว้นช่วงกลางเส้นหนึ่ง (`broken=`) ให้ขาดจน cover ต่ำกว่าเกณฑ์ assert ยังได้ครบ
- `test_find_dividers_tolerates_measured_skew` วาดเส้นเอียงด้วย `skew_px = combs.skew_tol_px` ผ่าน และ `skew_tol_px + ความหนาเส้น` ไม่ผ่าน
- `test_digit_one_is_not_a_divider` ช่องที่มีเลข `1` ตัวพิมพ์ (ไม่เต็มความสูงช่อง) ไม่เพิ่มเส้น
- `test_rule_mask_keeps_digit_pixels_that_touch_a_divider` หลังระบายตาม `rule_mask` พิกเซลของตัวเลขที่ซ้อนกับเส้นนอกช่วงความยาวเส้นยังอยู่ และไม่มีชิ้นเส้นยาว ≥ `divider_min_len_px` เหลือ
GREEN: projection หลายหน้าต่าง + เติมเส้นที่หายตาม pitch REFACTOR: แยก `_column_cover()`

### เฟส 3: ตรวจโครง + fallback + เทสต์ฝั่งลบ
RED
- `test_match_pattern_accepts_confirmed_group_structure` ทุก pattern ใน `combs.group_patterns`
- `test_match_pattern_equal_width_fallback_without_dashes` วาดหวีไม่มีขีดคั่นกลุ่ม ช่องกว้างเท่ากัน → `structure == "equal_width"` และ pattern ตรงจำนวนช่องรวม
- `test_match_pattern_rejects_wrong_cell_count` ขาด/เกินหนึ่งช่อง → `None` และมีเหตุผลใน rejected
- `test_match_pattern_rejects_uneven_cell_widths` ความกว้างแกว่งเกินช่วงที่วัด
- `test_is_empty_cell_true_for_blank_and_speck` ช่องว่าง + จุดเล็กกว่ากฎ has_text
- `test_is_empty_cell_false_for_a_digit` ทุกหลัก 0–9 ทีละหลัก (กันการใช้ `min_text_components` ผิดที่ ซึ่งจะทำให้เลขหลักเดียวว่าง)
- `test_detect_combs_marks_second_empty_comb_cells_empty` สองหวี หวีที่สองไม่มีตัวเลข → ตรวจพบทั้งสอง ช่องหวีที่สองเป็น empty ทั้งหมด
- `test_detect_combs_ignores_a_ruled_table` ใช้ `_invoice_page()` จาก test_regions (คัดลอกฟังก์ชันวาดมา หรือ import) → 0 หวี
- `test_detect_combs_ignores_form_checkbox_row` แถวกล่องติ๊กสี่เหลี่ยมจัตุรัสห่างกัน (แบบช่อง ☐ ของ 50 ทวิ) → 0
- `test_detect_combs_ignores_text_lines_and_underlined_fields` บรรทัดข้อความ + เส้นใต้ "......" + ข้อความมี `|` → 0
- `test_detect_combs_ignores_a_comb_inside_a_table_cell` (ถ้าเฟส 0 พบว่าหวีจริงไม่อยู่ในตาราง) → 0 และ rejected บอกเหตุ
GREEN: `detect_combs` ประกอบเฟส 1–3 REFACTOR: เหตุผล rejected เป็นค่าคงที่สตริงชุดเดียว

### เฟส 4: ต่อเข้า run_page
RED (ใน `tests/test_regions_comb.py` ใช้ `run_page` + `tmp_path` แบบ test_regions)
- `test_run_page_without_combs_writes_identical_layout_with_detector_on_or_off` รัน `_invoice_page()` สองครั้ง (`rc.cfg["defaults"]["combs"] = False` / `True` dict ของ RegionConfig แก้ได้) assert `sections.json`, `crops/index.json` เหมือนกันทุกไบต์ ไม่มี `crops/combs/` ไม่มี `07_combs.png` และทั้งสองรอบ `m["stages"]["combs"]["combs"] == []` (`enabled` ต่างกันตามที่ตั้ง)
- `test_run_page_with_combs_keeps_the_layout_fingerprint` หน้าที่มีหวี เปิด/ปิดตัวตรวจ: `read.fingerprint(layout)` เท่ากัน
- `test_run_page_writes_comb_cell_and_whole_comb_crops` หน้าที่มีหวี: ไฟล์ `crops/combs/c00_cell00__luma.png` …, `c00__luma.png` มีอยู่ ช่องว่างไม่มีไฟล์ จำนวนไฟล์ช่อง = ช่องไม่ว่าง
- `test_run_page_comb_files_never_carry_a_region_key` ทุก entry ใน `files` ที่ path ขึ้นต้น `crops/combs/` ไม่มีคีย์ `region`
- `test_run_page_with_combs_keeps_layout_the_section_reader_accepts` `clean_index` ผ่าน, index ไม่มี `combs/` และ `sections.json` เท่ากับรันที่ปิดตัวตรวจ
- `test_run_page_comb_box_page_maps_to_full_resolution` กล่อง `box_page` ของช่องครอบตัวเลขที่วาดบนภาพ 300 dpi (แบบ assert ช่อง (1, 2) ในเทสต์เดิม)
- `test_whole_comb_crop_has_no_divider_left` (จับขอบ anti-alias ที่หน้ากาก INTER_NEAREST พลาดด้วย) ในภาพ `c00__luma.png` ไม่มีชิ้นเส้นตั้งยาว ≥ `divider_min_len_px × (src/ref dpi)` และจำนวนชิ้นตัวเลขเท่าที่วาด
- `test_run_page_writes_07_combs_only_when_found`
GREEN: แก้ run.py ตาม 2.1/2.3 (`write(..., src=)`), `draw.draw_combs` (กรอบหวี + เส้นคั่น + ช่องว่างสีต่าง), เขียน `m["stages"]["combs"]` เสมอ (ว่างเมื่อไม่พบ หรือ `{"enabled": false}` เมื่อปิด) REFACTOR: ห่อการเขียนหวีเป็นฟังก์ชัน `_export_combs(...)` ใน run.py ไม่ให้ `run_page` ยาวขึ้นมาก
ตรวจจริง (ไม่ใช่ pytest): เปิด `defaults.combs: true` ชั่วคราว รัน regions ทั้ง 18 ใบ เทียบกับ baseline ตามเกณฑ์ผ่านข้อ 2–4 ด้วยสคริปต์ diff สั้น ๆ ใน scratchpad ส่ง `07_combs.png` ของหน้าที่มีหวีให้ผู้ใช้ดู

### เฟส 5: config + เอกสาร
- เปิด `defaults.combs: true` เมื่อผู้ใช้ยืนยันผลเฟส 4 แล้วเท่านั้น เพิ่ม `export.comb_variants`
- ตรวจคอมเมนต์ทุกค่าใน `combs:` อ้างหน้า/ผลวัด
- docs/03-regions.md: เพิ่มหัวข้อ "ช่องตัวเลขแบบกล่อง (`sections/regions/comb.py`)" + แถว `07_combs.png` และ `crops/combs/` ในหัวข้อ "ผลอยู่ที่ไหน" + docstring หัวไฟล์ run.py (l.9–13) + ข้อจำกัดที่เหลือในหัวข้อ "ยังไม่ได้ทำ / ข้อจำกัด"
- RED: `test_pipeline_yaml_combs_values_have_a_source_comment` (อ่านไฟล์ yaml เป็นข้อความ ทุกบรรทัดคีย์ใต้ `combs:` มี `#`)

### เฟส 6 (ทางเลือก แยกงาน ต้องให้ผู้ใช้อนุมัติก่อน): อ่านรายช่อง + checksum
- อ่านภาพ `c<ID>__luma.png` (ทั้งหวีลบเส้นแล้ว) หรือรายช่อง ด้วยตัวอ่านที่มีอยู่ **ทีละใบ** ไม่รันทั้งชุดบน GPU (แล็ปท็อปเคยล่ม) ถ้าต้องรันหลายใบให้ใช้ CPU หรือขอผู้ใช้ก่อน
- ตรวจด้วย `validation/tax_id.py::is_valid_thai_tax_id` และทำให้เป็นรูปเดียวด้วย `extraction/patterns.py::normalize_tax_id` เมื่อหวีมี 13 ช่อง
- ผลเป็น "คำใบ้" ให้ UI ผู้ตรวจ (ไฮไลต์ช่องที่ checksum ไม่ผ่าน / ช่องที่ว่างผิดที่) ไม่ใช่ป้ายเฉลย ไม่แก้ค่าที่ extraction ได้โดยอัตโนมัติ
- RED: `test_comb_digits_pass_checksum_hint` / `test_comb_digits_failing_checksum_flag_review` (ใช้ข้อความหลักที่กำหนดในเทสต์ ไม่ OCR จริง)

## 4. ความเสี่ยง / คำถามถึงผู้ใช้
1. หวีมีใน 18 ใบกี่หน้า (draft-12 พูดถึง 50 ทวิ 1307/1311/1321) ต้องให้ผู้ใช้ยืนยันรายการในเฟส 0 ข้อ 4
2. หวีที่สองของแต่ละแถบคือเลขอะไร (โครงกลุ่มเดียวกันไหม) → กำหนด `group_patterns`
3. หวีว่างทั้งหวี: เขียน crop ทั้งหวีหรือไม่ (แผนนี้ตั้งเป็น: เขียน entry ใน manifest `all_empty: true` ไม่เขียนไฟล์ รอผู้ใช้ตัดสิน)
4. เส้นคั่นของหวีอาจยาวพอเป็น `vlines` แล้ว → `tables.build_tables` หรือ `pieces.ink_runs` (blank ±6 px รอบ vline) อาจกระทบหวีอยู่แล้วในผลเดิม เฟส 0 วัดก่อน ถ้ากระทบ การแก้ตรงนั้นเปลี่ยน `sections.json` ซึ่งอยู่นอกขอบเขตแผนนี้ ต้องขอผู้ใช้แยกงาน
5. `has_text` อาจตัด region ที่มีแต่หวีจางทิ้ง (`skipped: no text`) — ตัวตรวจหวีไม่ขึ้นกับ region จึงยังหาเจอ แต่ต้องรายงานให้ผู้ใช้ทราบ
6. ขอบหวีจาง/เส้นขาดในสแกนจริงอาจทำให้กล่องกลุ่มไม่ปิด → เลือกวิธีกล่องผู้สมัคร (เส้นคู่ vs contour) จากเฟส 0
7. ตัวอย่างหวีจริงมีน้อย เกณฑ์ที่วัดได้อาจ overfit ฟอร์มเดียว เทสต์ฝั่งลบในเฟส 3 คือตัวกัน false positive

## 5. Definition of done + คำสั่ง
- เทสต์เฟส 0–5 ผ่าน ไม่มีเทสต์เดิมพัง เทสต์ไม่อ่าน `data/`
- เกณฑ์ผ่านข้อ 1–5 ในหัวข้อ 1 ผ่าน และผู้ใช้ยืนยันแล้ว `docs/draft-13-comb-measurements.md` มีผลวัด + รายการที่ยืนยัน
- ทุกค่าใน `combs:` มีคอมเมนต์ที่มา, docs/03-regions.md อัปเดตแล้ว
- ไม่มีการรัน GPU

```
.venv\Scripts\python.exe -m pytest tests/test_regions_comb.py tests/test_regions.py -q
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts/eval/measure_combs.py data/02_preprocess/finance_doc_scan/default/final
.venv\Scripts\python.exe -m fin_extractor regions data/01_input/finance_doc_scan --no-debug-images
.venv\Scripts\python.exe -m fin_extractor regions data/01_input/finance_doc_scan --only 1307
```
(ใช้ `.venv` ของโปรเจกต์เสมอ python ของเครื่องไม่มี pypdfium2)

## 6. แบ่งงาน
เหมาะกับโมเดลที่เก่งกว่า (ออกแบบ/ตีความ/รีวิว)
- ตีความผลวัดเฟส 0 → เลือกค่าใน `combs:` และเขียนเหตุผลในคอมเมนต์ เลือกวิธีกล่องผู้สมัคร
- `find_dividers` (ตัวเลขแตะเส้น, เส้นขาด, เอียง), `match_pattern` + equal-width fallback, `rule_mask`
- ประเมินความเสี่ยงข้อ 4 (vlines/pieces) และรีวิว diff ของ run.py ว่าไม่มีทางเปลี่ยน `sections.json`
- รีวิวผล diff 18 ใบก่อนเสนอผู้ใช้เปิด `defaults.combs`

เหมาะกับโมเดลกลาง/เร็ว (งานตามสเปกชัด)
- ฟิกซ์เจอร์ `_comb` / `_page_with_combs` และเทสต์ RED ตามรายชื่อในเฟส 1–5
- โครงสคริปต์ `measure_combs.py` (อ่านภาพ, ย่อ, normalize, พิมพ์ตาราง, บันทึก thumbnail) และสคริปต์ diff baseline
- `draw.draw_combs`, `snap("07_combs")`, manifest, `write(..., src=)`, yaml plumbing, อัปเดต docs/03-regions.md
