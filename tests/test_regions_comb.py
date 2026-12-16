"""ตัววัดผู้สมัครช่องกรอบเลข (sections/regions/comb_measure.py) เฟส 0 ของ docs/03-regions.md หัวข้อ "กรอบเลขช่องตัวเลข"

เทสต์วาดกรอบเลขด้วย cv2 บนภาพ numpy (ไม่อ่าน data/) เรขาคณิตที่วาดเป็นข้อมูลเข้าที่เทสต์เลือกเอง ไม่ใช่เกณฑ์ของตัวตรวจ
ความคลาดเคลื่อน ±1 px = ความละเอียดของการ rasterize."""

import cv2
import numpy as np

from fin_extractor.sections.regions import comb_measure


def _draw_comb(img, x, y, n_cells, pitch, cell_h, thick):
    """กรอบเลข n_cells ช่อง: เส้นคั่นตั้ง n_cells+1 เส้นห่างกัน pitch + ขอบบน/ล่าง คืนกล่องนอก (x0, y0, x1, y1)."""
    x1, y1 = x + n_cells * pitch, y + cell_h
    # เส้นคั่นเป็นสี่เหลี่ยมทึบกว้าง thick px พอดี (cv2.line ความหนา t ได้เส้นกว้างกว่า t จึงไม่ใช้)
    for k in range(n_cells + 1):
        cv2.rectangle(img, (x + k * pitch, y), (x + k * pitch + thick - 1, y1 + thick - 1), (0, 0, 0), -1)
    for yy in (y, y1):
        cv2.rectangle(img, (x, yy), (x1 + thick - 1, yy + thick - 1), (0, 0, 0), -1)
    return x, y, x1 + thick, y1 + thick


def test_measure_combs_reports_cell_pitch_of_a_drawn_comb():
    img = np.full((500, 900, 3), 255, np.uint8)
    n_cells, pitch, cell_h, thick = 13, 37, 41, 3
    x0, y0, x1, y1 = _draw_comb(img, 113, 201, n_cells, pitch, cell_h, thick)
    found = comb_measure.measure(img)
    assert len(found) == 1
    c = found[0]
    assert c["n_dividers"] == n_cells + 1
    assert abs(float(np.median(c["pitch"])) - pitch) <= 1
    assert abs(c["cell_w"] - (pitch - thick)) <= 1
    assert abs(c["div_thickness"] - thick) <= 1
    bx0, by0, bx1, by1 = c["bbox"]
    assert abs(bx0 - x0) <= thick and abs(bx1 - x1) <= thick and abs(by0 - y0) <= thick and abs(by1 - y1) <= thick


def test_measure_combs_finds_no_candidate_on_a_blank_page():
    assert comb_measure.measure(np.full((400, 600, 3), 255, np.uint8)) == []


# ---- ตัวหาช่องกรอบเลขด้วย contour (comb_contour.py): กรอบเลข 1-4-5-2-1 ทีละช่อง ----
from fin_extractor.sections.regions import comb_contour  # noqa: E402

PAT = (1, 4, 5, 2, 1)


def _rect(img, x, y, w, h, thick=3):
    """กรอบสี่เหลี่ยมโปร่ง กว้าง w สูง h (เส้นหนา thick พอดี)."""
    cv2.rectangle(img, (x, y), (x + w - 1, y + h - 1), (0, 0, 0), -1)
    cv2.rectangle(img, (x + thick, y + thick), (x + w - 1 - thick, y + h - 1 - thick), (255, 255, 255), -1)


def _solid_comb(img, x, y, pitch=40, h=44, dash=14, skip=()):
    """กรอบเลข 13 ช่อง เส้นคั่นทึบ ช่องกว้าง pitch ติดกัน (ใช้เส้นร่วม) กลุ่มห่างกัน dash px; skip = ดัชนีช่องที่ไม่วาด."""
    k = 0
    for gi, n in enumerate(PAT):
        for _ in range(n):
            if k not in skip:
                _rect(img, x, y, pitch + 3, h)
            x += pitch
            k += 1
        x += dash
    return k


def test_find_combs_finds_13_cells_grouped_1_4_5_2_1():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 120)
    found = comb_contour.find_combs(img)
    assert len(found) == 1
    c = found[0]
    assert len(c["cells"]) == 13 and c["sizes"] == [1, 4, 5, 2, 1]
    assert [len(g) for g in c["groups"]] == [1, 4, 5, 2, 1]
    xs = [b[0] for b in c["cells"]]
    assert xs == sorted(xs)
    assert c["group_gap"] > c["intra_gap"] and c["width_ratio"] <= 1.15


def test_find_combs_boxed_groups_with_dotted_dividers_are_subdivided_into_cells():
    img = np.full((1000, 900, 3), 255, np.uint8)
    pitch, x = 40, 100
    for n in PAT:
        w = n * pitch + 3
        _rect(img, x, 120, w, 44)
        for k in range(1, n):  # เส้นประในกลุ่ม: จุดสั้น ๆ เว้นระยะ (ไม่ต่อเนื่อง)
            for yy in range(126, 160, 8):
                cv2.rectangle(img, (x + k * pitch, yy), (x + k * pitch + 1, yy + 2), (0, 0, 0), -1)
        x += w + 14
    c = comb_contour.find_combs(img, close_ks=(0.0,))[0]
    assert c["method"] == "boxes" and c["sizes"] == [1, 4, 5, 2, 1] and len(c["cells"]) == 13


def test_find_combs_fills_one_cell_the_contour_missed_and_marks_it():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 120, skip=(1,))
    c = comb_contour.find_combs(img)[0]
    assert c["sizes"] == [1, 4, 5, 2, 1] and len(c["filled"]) == 1


def test_find_combs_blank_page_has_no_comb():
    assert comb_contour.find_combs(np.full((400, 600, 3), 255, np.uint8)) == []


def test_find_combs_ruled_table_is_not_a_comb():
    img = np.full((400, 900, 3), 255, np.uint8)
    for r in range(4):
        for c in range(6):
            _rect(img, 50 + c * 120, 50 + r * 60, 123, 63)
    assert comb_contour.find_combs(img) == []


def test_find_combs_row_of_13_equal_cells_without_dashes_is_a_comb_of_equal_cells():
    """ไม่มีขีดคั่นกลุ่ม (ฟอร์มที่ไม่ใช้ 1-4-5-2-1): ยังได้ 13 ช่อง structure='equal' ให้การอ่าน+checksum ตัดสิน."""
    img = np.full((1000, 900, 3), 255, np.uint8)
    for i in range(13):
        _rect(img, 100 + i * 40, 120, 43, 44)
    found = comb_contour.find_combs(img)
    assert len(found) == 1 and len(found[0]["cells"]) == 13 and found[0]["structure"] == "equal"


def test_find_combs_row_of_6_equal_cells_is_below_min_cells_but_found_when_min_cells_allows():
    """จำนวนช่องไม่ผูกกับ 13: 6 ช่องต่ำกว่า MIN_CELLS (หลักฐานที่ตัวแปร) จึงไม่เป็นกรอบเลขโดยตั้งต้น · ตั้ง min_cells ลดลงแล้วเจอ."""
    img = np.full((400, 900, 3), 255, np.uint8)
    for i in range(6):
        _rect(img, 100 + i * 40, 120, 43, 44)
    assert comb_contour.find_combs(img) == []
    assert len(comb_contour.find_combs(img, min_cells=6)[0]["cells"]) == 6


def _grouped_comb(img, x, y, pattern, pitch=40, h=44, dash=14):
    for n in pattern:
        for _ in range(n):
            _rect(img, x, y, pitch + 3, h)
            x += pitch
        x += dash


def test_find_combs_unknown_group_pattern_is_returned_with_structure_unknown():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _grouped_comb(img, 100, 120, (3, 3, 3, 4))
    found = comb_contour.find_combs(img)
    assert len(found) == 1 and found[0]["sizes"] == [3, 3, 3, 4] and found[0]["structure"] == "unknown"


def test_find_combs_known_pattern_list_labels_the_structure():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _grouped_comb(img, 100, 120, (3, 3, 3, 4))
    found = comb_contour.find_combs(img, patterns=((1, 4, 5, 2, 1), (3, 3, 3, 4)))
    assert found[0]["structure"] == "3-3-3-4"


def test_find_combs_standard_pattern_structure_label():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 120)
    assert comb_contour.find_combs(img)[0]["structure"] == "1-4-5-2-1"


def test_find_combs_returns_every_comb_top_to_bottom():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 500)  # วาดล่างก่อน
    _solid_comb(img, 100, 120)
    found = comb_contour.find_combs(img)
    assert len(found) == 2
    assert found[0]["bbox"][1] < found[1]["bbox"][1]
    assert all(len(c["cells"]) == 13 and c["sizes"] == [1, 4, 5, 2, 1] for c in found)


def test_find_combs_second_comb_of_other_structure_also_found():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 120)
    for i in range(13):
        _rect(img, 100 + i * 40, 400, 43, 44)
    found = comb_contour.find_combs(img)
    assert [c["structure"] for c in found] == ["1-4-5-2-1", "equal"]


def test_row_image_is_one_line_without_dividers():
    img = np.full((600, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 120)
    c = comb_contour.find_combs(img)[0]
    row = comb_contour.row_image(img, c)
    h, w = row.shape[:2]
    gray = row if row.ndim == 2 else row.min(axis=2)
    assert w > 13 * 30 and h < 80
    assert (gray < 128).sum() == 0  # ว่าง: เส้นคั่นถูกลบหมด


# ---- ลบเส้นคั่นช่องก่อนอ่านเลข: ลบเฉพาะพิกเซลเส้นบางในแถบขอบ ไม่ลบทั้งคอลัมน์ ----
from fin_extractor.sections.regions import comb_contour as _cc  # noqa: E402


def _cell_with_dividers(h=60, w=40, t=3, pad=5):
    img = np.full((h, w, 3), 255, np.uint8)
    img[:, :t] = 0           # เส้นคั่นซ้าย
    img[:, w - t:] = 0       # เส้นคั่นขวา
    return img, t, pad


def test_strip_dividers_removes_plain_dividers():
    img, t, pad = _cell_with_dividers()
    out = _cc.strip_dividers(img, t, pad)
    assert (out == 255).all()


def test_strip_dividers_keeps_digit_touching_divider():
    img, t, pad = _cell_with_dividers()
    img[28:32, 3:30] = 0     # ขีดนอนของเลขที่ชนเส้นคั่นซ้าย
    img[10:50, 20:24] = 0    # ขีดตั้งกลางช่อง
    out = _cc.strip_dividers(img, t, pad)
    assert (out[28:32, t + 1:30] == 0).all() and (out[10:50, 20:24] == 0).all()
    assert (out[5:25, :t] == 255).all() and (out[:, -t:] == 255).all()  # เส้นคั่นส่วนที่ไม่ชนเลขหายหมด


def test_strip_dividers_does_not_mutate_input_and_ignores_inner_lines():
    img, t, pad = _cell_with_dividers()
    img[10:50, 20:24] = 0    # ขีดตั้งยาวกลางช่อง (นอกแถบขอบ) ต้องอยู่
    before = img.copy()
    out = _cc.strip_dividers(img, t, pad)
    assert (img == before).all() and (out[10:50, 20:24] == 0).all()


def test_filled_cells_sit_where_the_missing_boxes_really_are():
    """ช่องที่เติม (contour หาไม่เจอ) วางตามระยะของช่องข้างเคียง ตรงกล่องจริงภายใน 2 px แม้หายหลายช่อง (กลางกลุ่มและท้ายกรอบเลข)."""
    full = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(full, 100, 120)
    ref = comb_contour.find_combs(full)[0]["cells"]
    img = np.full((1000, 900, 3), 255, np.uint8)
    _solid_comb(img, 100, 120, skip=(2, 3, 11, 12))
    c = comb_contour.find_combs(img)[0]
    assert sorted(c["filled"]) == [2, 3, 11, 12]
    for i in c["filled"]:
        assert all(abs(a - b) <= 2 for a, b in zip(c["cells"][i], ref[i]))


# ---- กรอบเลขทุกจำนวนช่อง/ทุกการจัดกลุ่ม: ไม่ส่งพารามิเตอร์ใด ๆ (ทุกเกณฑ์คิดจากภาพ) ----
def _row_of(img, groups, x=100, y=120, pitch=40, h=44, dash=14, thick=3):
    """แถวช่องทึบ: ช่องกว้าง pitch+thick ติดกัน (ใช้เส้นร่วม) กลุ่มห่างกัน dash px (dash=0 = ไม่มีกลุ่ม)."""
    for n in groups:
        for _ in range(n):
            _rect(img, x, y, pitch + thick, h, thick)
            x += pitch
        x += dash


def _find(groups, **kw):
    img = np.full((600, 1400, 3), 255, np.uint8)
    _row_of(img, groups, **kw)
    return comb_contour.find_combs(img)


def test_find_combs_10_cells_grouped_3_3_4_with_unknown_structure():
    f = _find((3, 3, 4))
    assert len(f) == 1 and len(f[0]["cells"]) == 10 and f[0]["sizes"] == [3, 3, 4] and f[0]["structure"] == "unknown"


def test_find_combs_8_cells_without_groups_is_equal():
    f = _find((8,))
    assert len(f) == 1 and len(f[0]["cells"]) == 8 and f[0]["sizes"] == [8] and f[0]["structure"] == "equal"


def test_find_combs_15_cells_grouped_5_5_5():
    f = _find((5, 5, 5))
    assert len(f) == 1 and f[0]["sizes"] == [5, 5, 5] and len(f[0]["cells"]) == 15


def test_find_combs_known_structure_name_for_1_4_5_2_1():
    f = _find((1, 4, 5, 2, 1))
    assert f[0]["structure"] == "1-4-5-2-1" and f[0]["sizes"] == [1, 4, 5, 2, 1]


def test_find_combs_other_cell_size_and_line_thickness_need_no_tuning():
    f = _find((4, 4, 4, 4), pitch=28, h=34, dash=10, thick=2)
    g = _find((4, 4, 4, 4), pitch=60, h=70, dash=22, thick=5)
    assert [len(c["cells"]) for c in f + g] == [16, 16] and f[0]["sizes"] == g[0]["sizes"] == [4, 4, 4, 4]


def test_find_combs_slightly_skewed_row_is_found():
    img = np.full((600, 1000, 3), 255, np.uint8)
    _row_of(img, (3, 3, 4))
    M = cv2.getRotationMatrix2D((500, 300), 0.8, 1.0)
    img = cv2.warpAffine(img, M, (1000, 600), borderValue=(255, 255, 255))
    f = comb_contour.find_combs(img)
    assert len(f) == 1 and f[0]["sizes"] == [3, 3, 4]


def test_find_combs_checkbox_row_with_large_gaps_is_not_a_comb():
    img = np.full((400, 1000, 3), 255, np.uint8)
    for i in range(12):
        _rect(img, 40 + i * 70, 100, 24, 24, 2)
    assert comb_contour.find_combs(img) == []


def test_find_combs_square_cell_grid_is_not_a_comb():
    img = np.full((400, 900, 3), 255, np.uint8)
    for r in range(3):
        for c in range(12):
            _rect(img, 50 + c * 40, 50 + r * 40, 43, 43)
    assert comb_contour.find_combs(img) == []


def test_find_combs_text_underline_row_is_not_a_comb():
    img = np.full((300, 900, 3), 255, np.uint8)
    cv2.line(img, (50, 150), (850, 150), (0, 0, 0), 3)
    assert comb_contour.find_combs(img) == []
