"""กรอบเลขที่พบ: ตัดสินเองว่าจะอ่านไหมและเป็นฟิลด์ไหน (combs.mode) จากป้ายข้างกรอบเลข + รูปเลขที่อ่านได้ — ตัวอ่านเป็นฟังก์ชันปลอม ข้อความ/พิกัดเป็นค่าตายตัว."""

import numpy as np

from fin_extractor.config import load_config
from fin_extractor.extraction.comb_field import decide_field, label_boxes
from fin_extractor.extraction.comb_tax_id import CombRead, read_page_combs
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import InvoiceData
from fin_extractor.doctypes import FieldSpec, Profile
from test_comb_extraction import GOOD, OTHER, _digits_comb, make_id

TAX_LABEL = "เลขประจำตัวผู้เสียภาษี"
TEN = "1234567890"


def _rd(digits, label=""):
    r = CombRead(digits, [], False, n_cells=len(digits) if digits else 0)
    r.label_text = label
    return r


def _pipe(mode=None, **combs):
    p = FinanceOCRPipeline(load_config())
    p.cfg["combs"] = {**({"mode": mode} if mode else {}), **combs}
    return p


def _profile():
    return Profile(name="x", fields=(FieldSpec(key="ref_no", label="เลขที่อ้างอิง", type="code", aliases=("เลขที่อ้างอิง",)),
                                     FieldSpec(key="paid", label="ยอดจ่าย", type="money", aliases=("ยอดจ่าย",))))


# ---- ตัดสินฟิลด์ ----
def test_label_for_tax_id_beside_comb_maps_to_tax_id():
    d = decide_field(_rd(GOOD), TAX_LABEL, None, "auto")
    assert d.field == "tax_id" and d.reason == "label matched" and "เลขประจำตัว" in d.label


def test_label_of_another_registered_field_maps_to_that_field():
    d = decide_field(_rd(TEN), "เลขที่อ้างอิง", _profile(), "auto")
    assert d.field == "document_fields.ref_no" and d.reason == "label matched"


def test_label_of_other_field_wins_over_checksum_shape():
    d = decide_field(_rd(GOOD), "เลขที่อ้างอิง", _profile(), "auto")
    assert d.field == "document_fields.ref_no"


def test_no_label_but_valid_13_digits_is_tax_id_by_shape():
    d = decide_field(_rd(GOOD), "", None, "auto")
    assert d.field == "tax_id" and d.reason == "checksum shape"


def test_no_label_and_other_length_is_unknown():
    d = decide_field(_rd(TEN), "", None, "auto")
    assert d.field is None and d.reason == "unknown"


def test_label_of_unregistered_field_is_unknown_for_ten_digits():
    d = decide_field(_rd(TEN), "รหัสไปรษณีย์", None, "auto")
    assert d.field is None and d.reason == "unknown"


def test_explicit_mode_targets_the_field_without_label():
    d = decide_field(_rd(GOOD), "", None, "tax_id")
    assert d.field == "tax_id" and d.reason == "mode"


def test_explicit_mode_with_unregistered_target_is_unknown():
    assert decide_field(_rd(TEN), "", _profile(), "document_fields.nope").field is None


def test_label_nearest_to_the_comb_wins_when_two_match():
    d = decide_field(_rd(TEN), f"{TAX_LABEL} เลขที่อ้างอิง", _profile(), "auto")
    assert d.field == "document_fields.ref_no"


# ---- ป้ายข้างกรอบเลข (พิกัด) ----
def test_label_boxes_are_left_of_and_above_the_comb_in_its_own_height_units():
    left, above = label_boxes((300, 200, 800, 240), (1000, 900))
    assert left == (0, 200, 300, 240) and above == (0, 160, 800, 200)


def test_label_boxes_clip_to_the_page():
    left, above = label_boxes((0, 10, 500, 50), (1000, 900))
    assert left is None and above == (0, 0, 500, 10)


# ---- อ่านทั้งหน้า ----
def _page_with_comb():
    img = np.full((600, 900, 3), 255, np.uint8)
    _digits_comb(img, 300, 300)
    return img


def test_read_page_combs_reads_label_strips_after_the_digits_and_stops_at_first_match():
    calls = []
    seq = iter([GOOD, TAX_LABEL, "ไม่ควรอ่านถึงตรงนี้"])
    reads = read_page_combs(_page_with_comb(), lambda im: calls.append(im.shape) or next(seq), read_labels=True)
    assert reads[0].digits == GOOD and TAX_LABEL in reads[0].label_text and len(calls) == 2


def test_read_page_combs_does_not_read_labels_unless_asked():
    calls = []
    read_page_combs(_page_with_comb(), lambda im: calls.append(1) or GOOD)
    assert len(calls) == 1


# ---- pipeline ----
def test_mode_off_never_calls_the_reader_and_enabled_false_is_the_same():
    for p in (_pipe("off"), _pipe(enabled=False)):
        assert p.combs_mode == "off"
        assert p.read_combs(_page_with_comb(), lambda im: 1 / 0) == []


def test_enabled_true_without_mode_is_auto():
    assert _pipe(enabled=True).combs_mode == "auto" and _pipe().combs_mode == "auto"


def test_page_without_comb_unchanged():
    p, d = _pipe("auto"), InvoiceData()
    assert p.read_combs(np.full((400, 600, 3), 255, np.uint8), lambda im: 1 / 0) == []
    assert p.apply_combs(d, []) == {} and d.model_dump() == InvoiceData().model_dump()


def test_apply_labelled_tax_id_comb_fills_and_records_reason_in_hint():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = OTHER
    hints = p.apply_combs(d, [_rd(GOOD, TAX_LABEL)])
    assert d.buyer.tax_id == GOOD and "label matched" in hints["buyer.tax_id"]


def test_apply_shape_tax_id_records_checksum_shape_reason():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = OTHER
    hints = p.apply_combs(d, [_rd(GOOD)])
    assert d.buyer.tax_id == GOOD and "checksum shape" in hints["buyer.tax_id"]


def test_apply_unknown_comb_fills_nothing_and_hints_with_the_digits():
    p, d = _pipe(), InvoiceData()
    hints = p.apply_combs(d, [_rd(TEN)])
    assert d.model_dump() == InvoiceData().model_dump()
    assert any("พบกล่องตัวเลข 10 ช่อง อ่านได้ " + TEN in h and "unknown" in h for h in hints.values())


def test_apply_registered_field_comb_fills_document_field_only_when_missing():
    p, d = _pipe(), InvoiceData()
    d.document_profile = "customs_receipt"
    hints = p.apply_combs(d, [_rd("1234567890123", "เลขที่ใบขนสินค้า")])
    assert d.document_fields["entry_no"] == "1234567890123" and "label matched" in hints["document_fields.entry_no"]
    hints = p.apply_combs(d, [_rd("999", "เลขที่ใบขนสินค้า")])
    assert d.document_fields["entry_no"] == "1234567890123" and "ไม่ตรง" in hints["document_fields.entry_no"]


def test_apply_label_of_other_field_does_not_touch_tax_ids():
    p, d = _pipe(), InvoiceData()
    d.document_profile = "customs_receipt"
    p.apply_combs(d, [_rd(GOOD, "เลขที่ใบขนสินค้า")])
    assert d.buyer.tax_id is None and d.vendor.tax_id is None and d.document_fields["entry_no"] == GOOD


def test_apply_mode_off_is_inert_and_explicit_tax_id_mode_ignores_labels():
    d = InvoiceData()
    assert _pipe("off").apply_combs(d, [_rd(GOOD, TAX_LABEL)]) == {} and d.buyer.tax_id is None
    d = InvoiceData()
    d.vendor.tax_id = OTHER
    hints = _pipe("tax_id").apply_combs(d, [_rd(GOOD, "เลขที่ใบขนสินค้า")])
    assert d.buyer.tax_id == GOOD and "mode" in hints["buyer.tax_id"]


def test_ten_cell_comb_with_registered_field_label_fills_that_field():
    p, d = _pipe(), InvoiceData()
    d.document_profile = "customs_receipt"
    hints = p.apply_combs(d, [_rd(TEN, "เลขที่ใบขนสินค้า")])
    assert d.document_fields["entry_no"] == TEN and "label matched" in hints["document_fields.entry_no"] and d.buyer.tax_id is None


def test_ten_cell_comb_without_label_fills_nothing_and_hint_names_cell_count():
    p, d = _pipe(), InvoiceData()
    hints = p.apply_combs(d, [_rd(TEN)])
    assert d.model_dump() == InvoiceData().model_dump() and "พบกล่องตัวเลข 10 ช่อง อ่านได้ " + TEN in hints["comb.1"]


def test_ten_cell_comb_reads_through_the_whole_path_from_the_image():
    """กรอบเลข 10 ช่อง 3-3-4 วาดจริง → find_combs → read_comb_row ได้ 10 หลัก (ตัวอ่านปลอม) โดยไม่มี 13 ในทางอ่าน."""
    import cv2
    img = np.full((400, 900, 3), 255, np.uint8)
    x = 60
    for n in (3, 3, 4):
        for _ in range(n):
            cv2.rectangle(img, (x, 100), (x + 42, 143), (0, 0, 0), 3)
            cv2.putText(img, "7", (x + 10, 134), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)
            x += 40
        x += 14
    reads = read_page_combs(img, lambda im: TEN)
    assert len(reads) == 1 and reads[0].digits == TEN and reads[0].n_cells == 10
