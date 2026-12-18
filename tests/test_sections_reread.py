"""อ่านซ้ำท่อนที่เลขภาษีไม่ผ่าน checksum (docs/20 งาน 4): ตัวอ่านปลอม ภาพสังเคราะห์ ไม่เรียก OCR/GPU จริง"""

import numpy as np

from fin_extractor.sections.reread import reread_config, reread_tax_ids
from fin_extractor.validation.tax_id import check_digit

BASE = "010555012345"
GOOD = BASE + str(check_digit(BASE))
BAD = BASE + str((check_digit(BASE) + 1) % 10)  # ผิดที่หลักตรวจ: ไม่มีทางผ่าน
OTHER_BASE = "010555054321"
OTHER_GOOD = OTHER_BASE + str(check_digit(OTHER_BASE))
CFG = {"preprocessing": {"min_long_side": 1600}, "reread": {"enabled": True, "variants": ["upscale", "clahe"]}}
SMALL = np.full((40, 200, 3), 200, np.uint8)  # ด้านยาว < 1600: upscale เปลี่ยนภาพ


class Reader:
    """recognize ตอบตามลำดับที่เรียก (item เป็น str = ข้อความ, Exception = โยน)"""

    def __init__(self, *replies):
        self.replies, self.imgs = list(replies), []

    def __call__(self, img):
        self.imgs.append(img)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_config_is_off_unless_enabled_and_names_only_known_variants():
    assert reread_config({}) is None
    assert reread_config({"reread": {"enabled": False, "variants": ["upscale"]}}) is None
    assert reread_config(CFG)["variants"] == ["upscale", "clahe"]
    try:
        reread_config({"reread": {"enabled": True, "variants": ["sharpen"]}})
    except ValueError as e:
        assert "sharpen" in str(e)
    else:
        raise AssertionError("ต้องปฏิเสธชื่อ variant ที่ไม่รู้จัก")


def test_no_trigger_when_no_id_or_id_passes_checksum_and_reader_not_called():
    rd = Reader()
    assert reread_tax_ids("ไม่มีเลขภาษี", SMALL, rd, reread_config(CFG)) is None
    assert reread_tax_ids(f"เลขประจำตัว {GOOD}", SMALL, rd, reread_config(CFG)) is None
    assert rd.imgs == []


def test_accepts_variant_read_that_passes_checksum_and_changes_only_the_id():
    rd = Reader(f"x {GOOD} y", f"{BAD}")
    out = reread_tax_ids(f"ผู้ขาย เลขประจำตัว {BAD} สาขา", SMALL, rd, reread_config(CFG))
    assert out["text"] == f"ผู้ขาย เลขประจำตัว {GOOD} สาขา"
    info = out["reread"]
    assert info["trigger"] == "tax_id_checksum" and info["accepted"] is True
    assert info["changes"] == [{"from": BAD, "to": GOOD, "variants": ["upscale"]}]
    assert info["tried"] == ["upscale", "clahe"]


def test_conflicting_valid_reads_from_two_variants_keep_original():
    rd = Reader(GOOD, OTHER_GOOD)
    text = f"เลข {BAD}"
    out = reread_tax_ids(text, SMALL, rd, reread_config(CFG))
    assert out["text"] == text
    assert out["reread"]["accepted"] is False and out["reread"]["changes"] == []


def test_two_variants_agreeing_on_the_same_valid_id_are_accepted_with_both_named():
    rd = Reader(GOOD, GOOD)
    out = reread_tax_ids(f"เลข {BAD}", SMALL, rd, reread_config(CFG))
    assert out["reread"]["changes"] == [{"from": BAD, "to": GOOD, "variants": ["upscale", "clahe"]}]


def test_variant_with_different_candidate_count_is_ignored_and_errors_do_not_stop_the_rest():
    rd = Reader(f"{GOOD} {OTHER_GOOD}", RuntimeError("boom"))
    out = reread_tax_ids(f"เลข {BAD}", SMALL, rd, reread_config(CFG))
    assert out["reread"]["accepted"] is False
    assert out["reread"]["errors"] == ["clahe"]


def test_thai_digits_in_original_are_found_and_replaced_in_place():
    thai = BAD.translate(str.maketrans("0123456789", "๐๑๒๓๔๕๖๗๘๙"))
    out = reread_tax_ids(f"เลข {thai} จบ", SMALL, Reader(GOOD, BAD), reread_config(CFG))
    assert out["text"] == f"เลข {GOOD} จบ"


def test_upscale_skipped_when_image_already_large_enough_and_clahe_keeps_shape():
    big = np.full((100, 1700, 3), 200, np.uint8)
    rd = Reader(GOOD)
    out = reread_tax_ids(f"เลข {BAD}", big, rd, reread_config(CFG))
    assert out["reread"]["tried"] == ["clahe"]
    assert len(rd.imgs) == 1 and rd.imgs[0].shape == big.shape


def test_upscale_uses_min_long_side_from_config():
    rd = Reader(GOOD, GOOD)
    reread_tax_ids(f"เลข {BAD}", SMALL, rd, reread_config(CFG))
    assert max(rd.imgs[0].shape[:2]) == 1600
