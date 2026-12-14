"""M1: ค่าจาก rules กับ LLM ของฟิลด์เดียว — ครบทุกกรณี."""

from fin_extractor.decision.merge import merge_candidates
from fin_extractor.schema import FieldReview, IndependentEvidence
from fin_extractor.validation.tax_id import is_valid_thai_tax_id

GOOD_ID, OTHER_GOOD_ID, BAD_ID = "0105559117128", "0905564002794", "0105559117129"


def _check(v):
    return is_valid_thai_tax_id(str(v))


def test_agree_after_normalization():
    m = merge_candidates("money", {"rules": "1,000.00", "llm": "1000"}, None, lambda v: True)
    assert m.rule_llm == "agree" and m.resolved


def test_differ_one_passes_picks_the_passing_one():
    m = merge_candidates("tax_id", {"rules": BAD_ID, "llm": GOOD_ID}, None, _check)
    assert (m.rule_llm, m.resolved, m.value) == ("conflict", True, GOOD_ID)
    m = merge_candidates("tax_id", {"rules": GOOD_ID, "llm": BAD_ID}, None, _check)
    assert (m.rule_llm, m.resolved, m.value) == ("conflict", True, GOOD_ID)


def test_differ_both_pass_cannot_choose():
    m = merge_candidates("tax_id", {"rules": GOOD_ID, "llm": OTHER_GOOD_ID}, None, _check)
    assert (m.rule_llm, m.resolved, m.value) == ("conflict", False, None)
    assert GOOD_ID in m.reason and OTHER_GOOD_ID in m.reason  # คนเห็นทั้งสองค่า


def test_differ_both_fail_cannot_choose():
    m = merge_candidates("tax_id", {"rules": BAD_ID, "llm": "0105559117120"}, None, _check)
    assert (m.rule_llm, m.resolved, m.value) == ("conflict", False, None)


def test_single_source():
    assert merge_candidates("text", {"rules": "x"}, None, lambda v: True).rule_llm == "single"
    assert merge_candidates("text", None, None, lambda v: True).rule_llm == "single"
    assert merge_candidates("text", {"rules": "x", "llm": None}, None, lambda v: True).rule_llm == "single"  # LLM ปิด/ไม่ได้ค่า


def _review(status):
    return FieldReview(level="unverified", independent=IndependentEvidence(status=status, sources=["rules", "llm"]))


def test_without_candidates_uses_recorded_comparison():
    assert merge_candidates("text", None, _review("agree"), lambda v: True).rule_llm == "agree"
    m = merge_candidates("text", None, _review("disagree"), lambda v: True)
    assert (m.rule_llm, m.resolved) == ("conflict", False)  # รู้ว่าขัดกันแต่ไม่รู้ว่าสองค่าคืออะไร เลือกให้ไม่ได้
    assert merge_candidates("text", None, _review("none"), lambda v: True).rule_llm == "single"
