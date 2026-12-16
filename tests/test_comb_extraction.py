"""ผลอ่านกรอบเลขภาษี 13 ช่อง → ผู้สมัครค่าของ tax_id + คำใบ้หน้าตรวจ (ตัวอ่านเป็นฟังก์ชันปลอม ไม่ OCR จริง)."""

import numpy as np

from fin_extractor.extraction.comb_tax_id import read_comb, reconcile_tax_id
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import InvoiceData
from fin_extractor.validation.tax_id import is_valid_thai_tax_id


def make_id(first12: str) -> str:
    return first12 + str((11 - sum(int(d) * (13 - i) for i, d in enumerate(first12)) % 11) % 10)


GOOD = make_id("010000000001")
OTHER = make_id("390000000001")
CELLS = [np.zeros((4, 4), np.uint8) for _ in range(13)]


def fake_reader(text: str):
    """คืนอักขระทีละใบตามลำดับที่ถูกเรียก (ช่องว่าง = ช่องว่าง)."""
    it = iter(text)
    return lambda _img: next(it)


def test_read_comb_all_digits():
    r = read_comb(CELLS, fake_reader(GOOD))
    assert r.digits == GOOD and r.bad_cells == [] and not r.empty


def test_read_comb_marks_unreadable_cells():
    r = read_comb(CELLS, fake_reader(GOOD[:3] + " " + GOOD[4:12] + "x"))
    assert r.digits is None and r.bad_cells == [3, 12] and not r.empty


def test_read_comb_empty():
    r = read_comb(CELLS, fake_reader(" " * 13))
    assert r.empty and r.digits is None


def test_fills_missing():
    v, hint = reconcile_tax_id(None, read_comb(CELLS, fake_reader(GOOD)))
    assert v == GOOD and "กรอบเลข" in hint


def test_fills_on_bad_checksum():
    bad = GOOD[:12] + str((int(GOOD[12]) + 1) % 10)
    assert not is_valid_thai_tax_id(bad)
    v, _ = reconcile_tax_id(bad, read_comb(CELLS, fake_reader(GOOD)))
    assert v == GOOD


def test_keeps_valid_existing_and_hints_on_disagreement():
    v, hint = reconcile_tax_id(OTHER, read_comb(CELLS, fake_reader(GOOD)))
    assert v == OTHER and "ไม่ตรง" in hint and GOOD in hint


def test_same_value_no_hint():
    assert reconcile_tax_id(GOOD, read_comb(CELLS, fake_reader(GOOD))) == (GOOD, None)


def test_comb_read_failing_checksum_is_ignored():
    bad = GOOD[:12] + str((int(GOOD[12]) + 1) % 10)
    v, hint = reconcile_tax_id(OTHER, read_comb(CELLS, fake_reader(bad)))
    assert (v, hint) == (OTHER, None)
    v, hint = reconcile_tax_id(None, read_comb(CELLS, fake_reader(bad)))
    assert v is None and "checksum" in hint  # ไม่เติม แต่บอกคนตรวจ


def test_missing_and_unreadable_cells_hint_names_indices():
    v, hint = reconcile_tax_id(None, read_comb(CELLS, fake_reader(GOOD[:3] + " " + GOOD[4:])))
    assert v is None and "4" in hint  # ช่องที่ 4 (นับจาก 1)


def test_empty_comb_no_candidate_no_change():
    r = read_comb(CELLS, fake_reader(" " * 13))
    assert reconcile_tax_id(OTHER, r) == (OTHER, None)
    assert reconcile_tax_id(None, r) == (None, None)


def test_no_comb_is_a_noop():
    assert reconcile_tax_id(OTHER, None) == (OTHER, None)


def _pipe():
    from fin_extractor.config import load_config
    return FinanceOCRPipeline(load_config())


def test_pipeline_apply_comb_fills_party_and_returns_hint_key():
    p, d = _pipe(), InvoiceData()
    hints = p.apply_comb_tax_id(d, "vendor", read_comb(CELLS, fake_reader(GOOD)))
    assert d.vendor.tax_id == GOOD and list(hints) == ["vendor.tax_id"]


def test_pipeline_apply_comb_none_leaves_data():
    p, d = _pipe(), InvoiceData()
    assert p.apply_comb_tax_id(d, "vendor", None) == {} and d.vendor.tax_id is None


def test_comb_hint_reaches_review_via_assess():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = OTHER
    hints = p.apply_comb_tax_id(d, "vendor", read_comb(CELLS, fake_reader(GOOD)))
    ev = p.assess(d, [], extra_hints=hints)[3]
    assert ev["vendor.tax_id"].hint == hints["vendor.tax_id"]


# ---- โหมดคำใบ้อย่างเดียว: ผลกรอบเลขไม่เติม/ไม่เปลี่ยนค่าใดเลย ไม่ผูกกับฝ่าย ----
from fin_extractor.extraction.comb_tax_id import comb_hint  # noqa: E402


def test_comb_hint_valid_read_differs_from_current():
    h = comb_hint(OTHER, read_comb(CELLS, fake_reader(GOOD)))
    assert GOOD in h and "ไม่ตรง" in h


def test_comb_hint_valid_read_for_missing_value_does_not_fill():
    h = comb_hint(None, read_comb(CELLS, fake_reader(GOOD)))
    assert GOOD in h and "ไม่ได้เติม" in h


def test_comb_hint_same_value_or_empty_or_none_gives_nothing():
    assert comb_hint(GOOD, read_comb(CELLS, fake_reader(GOOD))) is None
    assert comb_hint(None, read_comb(CELLS, fake_reader(" " * 13))) is None
    assert comb_hint(None, None) is None


def test_comb_hint_unreadable_names_cells_only_when_current_not_valid():
    r = read_comb(CELLS, fake_reader(GOOD[:3] + " " + GOOD[4:]))
    assert "4" in comb_hint(None, r)
    assert comb_hint(OTHER, r) is None


def test_pipeline_hint_comb_leaves_data_untouched_and_covers_both_tax_id_fields():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = OTHER
    hints = p.hint_comb_tax_id(d, read_comb(CELLS, fake_reader(GOOD)))
    assert d.vendor.tax_id == OTHER and d.buyer.tax_id is None
    assert set(hints) == {"vendor.tax_id", "buyer.tax_id"} and all(GOOD in h for h in hints.values())
    assert p.assess(d, [], extra_hints=hints)[3]["buyer.tax_id"].hint == hints["buyer.tax_id"]
    assert d.vendor.tax_id == OTHER


def test_pipeline_hint_comb_none_is_empty():
    assert _pipe().hint_comb_tax_id(InvoiceData(), None) == {}


# ---- อ่านทั้งแถวเป็นบรรทัดเดียว (ตัวอ่านหลัก) + ใช้กรอบเลขเติมฟิลด์จริง ----
import cv2  # noqa: E402

from fin_extractor.extraction.comb_tax_id import CombRead, read_comb_row, read_page_combs  # noqa: E402

WT = "withholding_certificate"


def _digits_comb(img, x, y, pattern=(1, 4, 5, 2, 1), pitch=40, h=44, dash=14, digits=True):
    """วาดกรอบเลขกรอบทึบ + (ถ้า digits) ตัวเลข 8 ในทุกช่อง (ข้อมูลเข้าของเทสต์: ไม่ใช่เกณฑ์ของตัวตรวจ)."""
    for n in pattern:
        for _ in range(n):
            cv2.rectangle(img, (x, y), (x + pitch + 2, y + h - 1), (0, 0, 0), -1)
            cv2.rectangle(img, (x + 3, y + 3), (x + pitch - 1, y + h - 4), (255, 255, 255), -1)
            if digits:
                cv2.putText(img, "8", (x + 10, y + h - 10), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 3)
            x += pitch
        x += dash


def _page(*specs):
    img = np.full((1000, 900, 3), 255, np.uint8)
    for y, digits in specs:
        _digits_comb(img, 100, y, digits=digits)
    return img


def test_read_comb_row_strips_separators_and_reads_once():
    calls = []
    r = read_comb_row([True] * 13, np.zeros((4, 4), np.uint8), lambda im: calls.append(1) or " - ".join(GOOD))
    assert r.digits == GOOD and r.bad_cells == [] and not r.empty and len(calls) == 1


def test_read_comb_row_all_cells_empty_does_not_call_reader():
    r = read_comb_row([False] * 13, np.zeros((4, 4), np.uint8), lambda im: 1 / 0)
    assert r.empty and r.digits is None


def test_read_comb_row_wrong_length_names_empty_cells():
    r = read_comb_row([True, False] + [True] * 11, np.zeros((4, 4), np.uint8), lambda im: GOOD[:12])
    assert r.digits is None and r.bad_cells == [1] and not r.empty


def test_read_page_combs_one_read_per_comb_in_order():
    img = _page((120, True), (500, False))
    seen = []
    reads = read_page_combs(img, lambda im: seen.append(1) or GOOD)
    assert len(reads) == 2 and reads[0].digits == GOOD and reads[1].empty and len(seen) == 1  # กรอบเลขว่างไม่เรียกตัวอ่าน


def test_read_page_combs_no_comb_is_empty_list():
    assert read_page_combs(np.full((400, 600, 3), 255, np.uint8), lambda im: 1 / 0) == []


def test_read_page_combs_with_other_group_pattern_still_reads():
    img = np.full((1000, 900, 3), 255, np.uint8)
    _digits_comb(img, 100, 120, pattern=(3, 3, 3, 4))
    reads = read_page_combs(img, lambda im: GOOD)
    assert len(reads) == 1 and reads[0].digits == GOOD


def _rd(d):
    return CombRead(d, [], False) if d else CombRead(None, [], True)


def _wt():
    d = InvoiceData()
    d.document_profile = WT
    return d


def test_apply_combs_50twi_first_comb_is_payer_buyer_second_is_payee_vendor():
    p, d = _pipe(), _wt()
    hints = p.apply_combs(d, [_rd(GOOD), _rd(OTHER)])
    assert d.buyer.tax_id == GOOD and d.vendor.tax_id == OTHER
    assert "จากกรอบเลข" in hints["buyer.tax_id"] and "จากกรอบเลข" in hints["vendor.tax_id"]


def test_apply_combs_50twi_two_combs_per_party_use_first_valid_of_each_block():
    p, d = _pipe(), _wt()
    p.apply_combs(d, [_rd(None), _rd(GOOD), _rd(OTHER), _rd(None)])
    assert d.buyer.tax_id == GOOD and d.vendor.tax_id == OTHER


def test_apply_combs_50twi_blank_payee_comb_changes_nothing():
    p, d = _pipe(), _wt()
    p.apply_combs(d, [_rd(GOOD), _rd(None)])
    assert d.buyer.tax_id == GOOD and d.vendor.tax_id is None


def test_apply_combs_50twi_odd_comb_count_is_hint_only():
    p, d = _pipe(), _wt()
    hints = p.apply_combs(d, [_rd(GOOD), _rd(OTHER), _rd(GOOD)])
    assert d.buyer.tax_id is None and d.vendor.tax_id is None and hints


def test_apply_combs_never_overrides_valid_existing_value():
    p, d = _pipe(), _wt()
    d.buyer.tax_id = OTHER
    hints = p.apply_combs(d, [_rd(GOOD), _rd(None)])
    assert d.buyer.tax_id == OTHER and "ไม่ตรง" in hints["buyer.tax_id"]


def test_apply_combs_fills_over_a_checksum_failing_existing_value():
    p, d = _pipe(), _wt()
    d.buyer.tax_id = GOOD[:12] + str((int(GOOD[-1]) + 1) % 10)
    p.apply_combs(d, [_rd(GOOD), _rd(None)])
    assert d.buyer.tax_id == GOOD


def test_apply_combs_ignores_read_failing_checksum():
    p, d = _pipe(), _wt()
    bad = GOOD[:12] + str((int(GOOD[-1]) + 1) % 10)
    p.apply_combs(d, [CombRead(bad, [], False), _rd(None)])
    assert d.buyer.tax_id is None


def test_apply_combs_other_doctype_fills_only_the_single_missing_party():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = OTHER
    p.apply_combs(d, [_rd(GOOD)])
    assert d.buyer.tax_id == GOOD and d.vendor.tax_id == OTHER


def test_apply_combs_other_doctype_both_missing_is_hint_only():
    p, d = _pipe(), InvoiceData()
    hints = p.apply_combs(d, [_rd(GOOD)])
    assert d.buyer.tax_id is None and d.vendor.tax_id is None and hints


def test_apply_combs_other_doctype_comb_equal_to_the_other_party_is_not_copied():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = GOOD
    p.apply_combs(d, [_rd(GOOD)])
    assert d.buyer.tax_id is None


def test_apply_combs_other_doctype_two_valid_combs_for_one_gap_is_hint_only():
    p, d = _pipe(), InvoiceData()
    d.vendor.tax_id = make_id("550000000001")
    p.apply_combs(d, [_rd(GOOD), _rd(OTHER)])
    assert d.buyer.tax_id is None


def test_apply_combs_no_comb_or_disabled_leaves_document_untouched():
    p, d = _pipe(), _wt()
    assert p.apply_combs(d, []) == {} and p.apply_combs(d, None) == {}
    assert d.buyer.tax_id is None and d.vendor.tax_id is None
    p.cfg["combs"] = {"enabled": False}
    assert p.apply_combs(d, [_rd(GOOD), _rd(OTHER)]) == {} and d.buyer.tax_id is None


RAW_50 = "หนังสือรับรองการหักภาษี ณ ที่จ่าย ตามมาตรา 50 ทวิ\nผู้มีหน้าที่หักภาษี ณ ที่จ่าย\nชื่อ บริษัท ก จำกัด\nผู้ถูกหักภาษี ณ ที่จ่าย\nชื่อ นายสมชาย ใจดี\nลำดับที่\nรวมเงินที่จ่ายและภาษีที่หักนำส่ง 2,000.00 60.00\n"


def test_build_result_fills_tax_ids_from_comb_reads_and_marks_source_and_hint():
    p = _pipe()
    base = p.process_raw("x.png", 1, RAW_50)
    assert base.data.buyer.tax_id is None
    res = p.build_result("x.png", 1, p.lines_from_raw(RAW_50), RAW_50, None, [], comb_reads=[_rd(GOOD), _rd(OTHER)])
    assert res.data.buyer.tax_id == GOOD and res.data.vendor.tax_id == OTHER
    assert res.review["buyer.tax_id"].source == "comb"
    assert any("จากกรอบเลข" in r for r in res.review["buyer.tax_id"].reasons)


def test_build_result_without_comb_reads_is_identical_to_before():
    p = _pipe()
    a = p.process_raw("x.png", 1, RAW_50)
    b = p.build_result("x.png", 1, p.lines_from_raw(RAW_50), RAW_50, None, [], comb_reads=[])
    assert a.model_dump() == b.model_dump()


# ---- ข้อความของกรอบเลขเข้าเอกสารที่ตำแหน่งอ่านจริง แล้วขั้นสกัดเดิมเห็นเลขเอง ----
from fin_extractor.sections.read import markdown_of  # noqa: E402


def _doc(buyer_inline=None, vendor_inline=None):
    return {"sections": [
        {"id": "s1", "kind": "text", "text": "หนังสือรับรองการหักภาษี ณ ที่จ่าย ตามมาตรา 50 ทวิ"},
        {"id": "s2", "kind": "text", "text": "ผู้มีหน้าที่หักภาษี ณ ที่จ่าย\nชื่อ บริษัท ก จำกัด\nเลขประจำตัวผู้เสียภาษีอากร 0 9 0 5", **({"inline_supplement": {"engine": "comb", "text": buyer_inline}} if buyer_inline else {})},
        {"id": "s3", "kind": "text", "text": "ผู้ถูกหักภาษี ณ ที่จ่าย\nชื่อ นายสมชาย ใจดี", **({"inline_supplement": {"engine": "comb", "text": vendor_inline}} if vendor_inline else {})},
        {"id": "s4", "kind": "table", "text": "ลำดับที่\nรวมเงินที่จ่ายและภาษีที่หักนำส่ง 2,000.00 60.00"},
    ]}


def test_inline_supplement_sits_right_after_its_own_section_not_at_the_end():
    md = markdown_of(_doc(buyer_inline=GOOD))
    assert md.index(GOOD) > md.index("<!-- s2") and md.index(GOOD) < md.index("<!-- s3")
    assert "supplement comb" in md


def test_extraction_reads_party_tax_ids_from_comb_text_in_position():
    p = _pipe()
    md = markdown_of(_doc(buyer_inline=GOOD, vendor_inline=OTHER))
    res = p.process_raw("x.png", 1, md)
    assert res.data.buyer.tax_id == GOOD and res.data.vendor.tax_id == OTHER
    assert res.review["buyer.tax_id"].source == "comb"


def test_comb_text_with_wrong_checksum_is_not_taken_as_tax_id():
    p = _pipe()
    bad = GOOD[:12] + str((int(GOOD[-1]) + 1) % 10)
    res = p.process_raw("x.png", 1, markdown_of(_doc(buyer_inline=bad)))
    assert res.data.buyer.tax_id is None


def _rn(d, n):
    return CombRead(d, [], not d, n_cells=n)


def test_apply_combs_50twi_blank_non_tax_row_does_not_break_the_even_split():
    p, d = _pipe(), _wt()
    p.apply_combs(d, [_rn(GOOD, 13), _rn(None, 10), _rn(OTHER, 13)])
    assert d.buyer.tax_id == GOOD and d.vendor.tax_id == OTHER


def test_apply_combs_50twi_blank_non_tax_row_even_when_payee_comb_blank():
    p, d = _pipe(), _wt()
    p.apply_combs(d, [_rn(GOOD, 13), _rn(None, 10), _rn(None, 13)])
    assert d.buyer.tax_id == GOOD and d.vendor.tax_id is None


def test_apply_combs_blank_non_tax_row_gives_no_hint_beyond_empty():
    p, d = _pipe(), _wt()
    blank = _rn(None, 10)
    hints = p.apply_combs(d, [_rn(GOOD, 13), blank, _rn(OTHER, 13)])
    assert not any(k.startswith("comb.") for k in hints) and blank.decision.reason == "empty"
