"""ข้อมูลของขั้น decision + handoff ในเดโม (ฟังก์ชันล้วน ไม่เรียก OCR/GPU/เครือข่าย)"""

import importlib.util
from pathlib import Path

from fin_extractor.sections.reread import tax_id_findings
from fin_extractor.validation.tax_id import check_digit

_spec = importlib.util.spec_from_file_location("stage_details", Path(__file__).parents[1] / "scripts" / "demo" / "stage_details.py")
SD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SD)

BASE = "010555012345"
GOOD = BASE + str(check_digit(BASE))
BAD = BASE + str((check_digit(BASE) + 1) % 10)


def _out(decision=True, status="check"):
    r = {"source_file": "d.png", "page": 1, "engine": "paddle+rules", "data": {}, "status": status, "review": {}}
    if decision:
        r["decision"] = {"version": "1", "mode": "shadow", "document_confidence": "low", "status": "check", "needs_review": ["total_amount"],
                         "fields": {
                             "total_amount": {"value": None, "confidence": "low", "status": "needs_review", "reason": "ผลรวมไม่ตรง",
                                              "signals": {"cross_rules": "fail", "rule_names": ["before_vat_plus_vat"]}, "suggested_value": "107.00"},
                             "vendor.name": {"value": "บริษัท ก", "confidence": "medium", "status": "ok", "reason": "", "signals": {}},
                             "vendor.tax_id": {"value": GOOD, "confidence": "high", "status": "ok", "reason": "", "signals": {"field_rules": "pass"}}}}
    return r


def test_tax_id_findings_lists_each_id_with_checksum_result():
    assert tax_id_findings(f"a {GOOD} b {BAD}") == [{"digits": GOOD, "valid": True}, {"digits": BAD, "valid": False}]
    assert tax_id_findings("ไม่มีเลข") == []


def test_decision_view_counts_levels_keeps_needs_review_first_and_suggestion():
    v = SD.decision_view(_out(status="check"))
    assert v["present"] and v["mode"] == "shadow" and v["document_confidence"] == "low"
    assert v["status_before"] == "check" and v["status"] == "check"
    assert v["counts"] == {"high": 1, "medium": 1, "low": 1}
    assert v["needs_review"] == ["total_amount"]
    assert [f["key"] for f in v["fields"]][0] == "total_amount"  # ต้องตรวจขึ้นก่อน
    assert v["fields"][0]["suggested_value"] == "107.00" and v["fields"][0]["signals"]["cross_rules"] == "fail"


def test_decision_view_without_block_says_why_instead_of_inventing():
    v = SD.decision_view(_out(decision=False))
    assert v["present"] is False and "decision.mode" in v["why"]


def test_handoff_view_queue_item_webhook_outline_and_unsigned_note():
    cfg = {"api": {"engine_fallback": ["paddle"]}, "preprocessing": {"min_long_side": 1600}}
    v = SD.handoff_view(_out(), cfg, "openthai", [])
    assert v["review_queue"][0]["fields"][0]["key"] == "total_amount"
    assert v["webhook"]["body_keys"][:3] == ["task_id", "status", "results"]
    assert v["webhook"]["body_bytes"] > 0 and "WEBHOOK_SECRET" in v["webhook"]["signature_note"]
    assert v["fallback"] == {"engine": "openthai", "chain": ["openthai", "paddle"], "configured": True}


def test_handoff_view_queue_empty_and_fallback_off_by_default():
    v = SD.handoff_view(_out(decision=False, status="ready"), {"api": {}, "preprocessing": {"min_long_side": 1600}}, "openthai", [])
    assert v["review_queue"] == [] and v["fallback"] == {"engine": "openthai", "chain": ["openthai"], "configured": False}


def test_handoff_reread_preview_marks_pieces_that_would_trigger_and_config_state():
    secs = [{"id": "S1", "text": f"เลข {BAD}"}, {"id": "S2", "text": f"เลข {GOOD}"}, {"id": "S3", "text": "ไม่มี"}]
    off = SD.handoff_view(_out(), {"api": {}, "preprocessing": {"min_long_side": 1600}}, "openthai", secs)["reread"]
    assert off["enabled"] is False
    assert [(p["section"], p["would_trigger"]) for p in off["pieces"]] == [("S1", True), ("S2", False)]
    on = SD.handoff_view(_out(), {"api": {}, "preprocessing": {"min_long_side": 1600}, "reread": {"enabled": True, "variants": ["clahe"]}}, "openthai", secs)["reread"]
    assert on["enabled"] is True and on["variants"] == ["clahe"]
