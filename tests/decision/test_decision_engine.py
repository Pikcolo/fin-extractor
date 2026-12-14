"""engine: invariants ("เข้มขึ้นอย่างเดียว"), สถานะทั้งใบ, golden ว่า shadow ไม่เปลี่ยนค่าเดิม."""

import copy
import json
from pathlib import Path

import pytest

from fin_extractor.decision.adapter import candidates_for, from_result
from fin_extractor.decision.engine import STATUS_ORDER, decide, tighten_status
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import ExtractionResult, IndependentEvidence

from .conftest import BAD_TOTAL, GOOD, TODAY

REAL = Path(__file__).resolve().parents[2] / "data" / "05_extract" / "finance_doc_scan" / "openthai" / "regions-luma" / "hybrid"


def test_verified_amount_is_high_and_unchecked_text_is_medium(make, run):
    d = run(make())
    assert d.fields["total_amount"].confidence == "high" and d.fields["total_amount"].signals.cross_rules == "pass"
    assert d.fields["vendor.name"].confidence == "medium"  # ไม่มี check ใดยืนยันชื่อ (เหมือน unverified ของชั้นหลักฐานเดิม)
    assert d.fields["vendor.tax_id"].confidence == "medium"  # checksum ผ่านไม่ได้ยืนยันว่าอ่านถูก (ไม่ใช่ตัวยืนยัน)
    assert d.document_confidence == "medium" and d.status == "ready" and d.needs_review == []


def test_cross_check_failure_is_low_with_a_suggestion_but_data_is_untouched(make, run):
    res = make(BAD_TOTAL)
    before = res.model_dump()
    d = run(res)
    f = d.fields["total_amount"]
    assert f.confidence == "low" and f.status == "needs_review" and f.signals.cross_rules == "fail"
    assert str(res.data.total_amount) == "170.00" and res.model_dump() == before  # decide ไม่แก้อินพุต
    assert "total_amount" in d.needs_review


def test_suggested_value_comes_from_the_formula(cfg, make, run):
    res = make(BAD_TOTAL)
    res.data.amount_before_vat = res.data.subtotal  # ให้มีฐานก่อน VAT ชัดเจน
    f = run(res).fields["total_amount"]
    assert f.suggested_value == "107.00" and f.confidence == "low"


def test_missing_required_field_is_null_low_and_makes_the_document_incomplete(make, run):
    res = make(GOOD.replace("เลขที่ INV-001\n", ""))
    d = run(res)
    f = d.fields["invoice_no"]
    assert f.value is None and f.confidence == "low" and f.status == "needs_review"
    assert d.status == "incomplete" and d.document_confidence == "low"


def test_never_high_when_review_says_conflict_or_missing(make, run):
    """ทำให้เข้มขึ้นอย่างเดียว: ฟิลด์ที่หลักฐานเดิมว่า conflict/missing ห้ามได้ high (ถึงสัญญาณอื่นดี)."""
    for text in (GOOD, BAD_TOTAL, GOOD.replace("เลขที่ INV-001\n", "")):
        res = make(text)
        for key, rv in res.review.items():
            if rv.independent is None:
                rv.independent = IndependentEvidence(status="agree", sources=["comb"])  # สัญญาณดีที่สุดที่เป็นไปได้
        d = run(res)
        for key, f in d.fields.items():
            if res.review.get(key) and res.review[key].level in ("conflict", "missing"):
                assert f.confidence == "low", (key, res.review[key].level)


def test_independent_agreement_alone_can_make_a_field_high(make, run):
    res = make()
    res.review["vendor.tax_id"].independent = IndependentEvidence(status="agree", sources=["comb"])
    assert run(res).fields["vendor.tax_id"].confidence == "high"


def test_independent_conflict_is_low(make, run):
    res = make()
    res.review["vendor.tax_id"].independent = IndependentEvidence(status="disagree", sources=["comb"])
    f = run(res).fields["vendor.tax_id"]
    assert f.confidence == "low" and f.signals.ocr_agree == "conflict"


def test_rules_and_llm_agreeing_is_not_proof(make, run):
    res = make()
    res.review["vendor.name"].independent = IndependentEvidence(status="agree", sources=["rules", "llm"])
    f = run(res).fields["vendor.name"]
    assert f.signals.rule_llm == "agree" and f.confidence == "medium"  # สองตัวอ่านข้อความชุดเดียวกัน


def test_llm_off_single_source_can_still_be_high(make, run):
    f = run(make()).fields["total_amount"]
    assert f.signals.rule_llm == "single" and f.confidence == "high"


def test_unresolved_rule_llm_conflict_gives_null_and_needs_review(make, run):
    res = make()
    d = run(res, candidates={"invoice_no": {"rules": "INV-001", "llm": "BI-9"}})
    f = d.fields["invoice_no"]
    assert f.value is None and f.confidence == "low" and f.signals.rule_llm == "conflict"
    assert "INV-001" in f.reason and "BI-9" in f.reason
    assert str(res.data.invoice_no) == "INV-001"  # ค่าใน data ไม่ถูกแตะ


def test_resolved_conflict_suggests_the_passing_value_and_is_never_high(make, run):
    d = run(make(), candidates={"vendor.tax_id": {"rules": "0105559117129", "llm": "0105559117128"}})
    f = d.fields["vendor.tax_id"]
    assert f.signals.rule_llm == "conflict" and f.value == "0105559117128" and f.confidence != "high"


def test_disabled_rule_is_not_applied(make, run):
    res = make(GOOD.replace("15/10/2569", "15/10/2570"))  # อนาคต
    assert run(res).fields["date"].signals.field_rules == "fail"
    f = run(res, disabled_rules=["date_valid"]).fields["date"]
    assert f.signals.field_rules == "na"


def test_decide_is_deterministic_and_pure(make, cfg):
    res = make(BAD_TOTAL)
    inp = from_result(res, cfg, today=TODAY)
    snapshot = copy.deepcopy(inp)
    assert decide(inp, cfg, "shadow").model_dump() == decide(inp, cfg, "shadow").model_dump()
    assert inp.data == snapshot.data and inp.review == snapshot.review and inp.checks == snapshot.checks


def test_invalid_mode(make, cfg):
    with pytest.raises(ValueError, match="mode"):
        decide(from_result(make(), cfg), cfg, "off")


def test_tighten_status_never_loosens():
    for a in STATUS_ORDER:
        for b in STATUS_ORDER:
            assert STATUS_ORDER[tighten_status(a, b)] >= STATUS_ORDER[a]
    assert tighten_status("check", "ready") == "check" and tighten_status("ready", "incomplete") == "incomplete"


# --- golden: ต่อกับ pipeline ---------------------------------------------------------------------

def _pipeline(cfg, mode):
    c = {**cfg, "decision": {**cfg["decision"], "mode": mode}}
    return FinanceOCRPipeline(c, engine="paddle", use_llm=False)


@pytest.mark.parametrize("text", [GOOD, BAD_TOTAL, GOOD.replace("เลขที่ INV-001\n", "")])
def test_shadow_mode_leaves_everything_else_byte_identical(cfg, text):
    off = _pipeline(cfg, "off").process_raw("a.pdf", 1, text)
    shadow = _pipeline(cfg, "shadow").process_raw("a.pdf", 1, text)
    assert off.decision is None and shadow.decision is not None and shadow.decision.mode == "shadow"
    assert shadow.model_dump_json(exclude={"decision"}) == off.model_dump_json()


@pytest.mark.parametrize("text", [GOOD, BAD_TOTAL, GOOD.replace("เลขที่ INV-001\n", "")])
def test_enabled_mode_only_tightens_status_and_keeps_data(cfg, text):
    off = _pipeline(cfg, "off").process_raw("a.pdf", 1, text)
    on = _pipeline(cfg, "enabled").process_raw("a.pdf", 1, text)
    assert on.data == off.data and on.review == off.review and on.checks == off.checks
    assert STATUS_ORDER[on.status] >= STATUS_ORDER[off.status]


def test_off_mode_has_no_decision_key_in_json(cfg):
    assert "decision" not in json.loads(_pipeline(cfg, "off").process_raw("a.pdf", 1, GOOD).model_dump_json())


def test_old_results_without_decision_still_load():
    old = {"schema_version": "4.1", "source_file": "x.jpg", "engine": "e", "data": {}, "status": "check"}
    assert ExtractionResult.model_validate(old).decision is None


@pytest.mark.skipif(not REAL.is_dir(), reason="ไม่มีผลสแกนจริงในเครื่องนี้ (data/ ไม่ได้อยู่ใน git)")
def test_invariants_hold_on_every_stored_real_result(cfg):
    files = sorted(p for p in REAL.rglob("*.json") if p.name != "manifest.json")
    assert files
    for path in files:
        res = ExtractionResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
        for cands in ({}, candidates_for(path)):
            d = decide(from_result(res, cfg, cands, today=TODAY), cfg, "shadow")
            for key, f in d.fields.items():
                rv = res.review.get(key)
                if rv is not None and rv.level in ("conflict", "missing"):
                    assert f.confidence == "low", (path.name, key)
                assert (f.status == "needs_review") == (f.confidence == "low")
            assert set(d.needs_review) == {k for k, f in d.fields.items() if f.confidence == "low"}
