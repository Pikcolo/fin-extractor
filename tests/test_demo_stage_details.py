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


# ---- decision model (shadow, docs/22) ----
def _md(task, key, answer, p=0.8, agreed=True, **over):
    return {"task": task, "key": key, "type": "choice", "answer": answer, "probabilities": {answer: p, "b": round((1 - p) * 0.7, 4), "c": round((1 - p) * 0.3, 4)},
            "abstain": 0.02, "orders": 3, "agreed": agreed, "model": "systemone:fake", **over}


def test_decision_view_carries_model_section_even_without_rule_decision_block():
    out = _out(decision=False)
    out["data"] = {"document_type": "receipt", "document_profile": "generic"}
    out["model_decisions"] = [_md("doc_type", "document_type", "tax_invoice", p=0.6, agreed=False),
                              _md("missing_hint", "total_amount", "107.00")]
    v = SD.decision_view(out)
    assert v["present"] is False and v["model"]["present"] is True
    rows = v["model"]["rows"]
    assert [r["task"] for r in rows] == ["doc_type", "missing_hint"]
    assert rows[0]["answer"] == "tax_invoice" and rows[0]["probability"] == 0.6 and rows[0]["agreed"] is False
    assert rows[0]["expected"] is None and rows[0]["matches"] is None  # คำถามที่ไม่ได้ส่ง expected มา = ไม่เทียบ
    assert [k for k, _ in rows[0]["top"]] == ["tax_invoice", "b", "c"]
    assert v["model"]["counts"] == {"total": 2, "disagree": 1, "mismatch": 0}


def test_model_section_explains_absence_instead_of_inventing():
    v = SD.decision_view(_out())
    assert v["model"]["present"] is False and "decision_model.enabled" in v["model"]["why"]


def test_handoff_queue_items_include_model_hints_when_present():
    out = _out()
    out["model_decisions"] = [_md("missing_hint", "total_amount", "107.00", p=0.9), _md("doc_type", "document_type", "receipt")]
    cfg = {"api": {}, "preprocessing": {"min_long_side": 1600}}
    [item] = SD.handoff_view(out, cfg, "openthai", [])["review_queue"]
    assert item["model_hints"] == [{"task": "missing_hint", "key": "total_amount", "answer": "107.00", "probability": 0.9, "agreed": True}]


def test_model_rows_show_expected_and_whether_the_model_matched_the_system():
    out = _out(decision=False)
    out["model_decisions"] = [_md("money_label", "total_amount", "total_amount", expected="total_amount"),
                              _md("money_label", "vat_amount", "other_money", expected="vat_amount"),
                              _md("missing_hint", "total_amount", "107.00")]
    rows = SD.decision_view(out)["model"]["rows"]
    assert [(r["expected"], r["matches"]) for r in rows] == [("total_amount", True), ("vat_amount", False), (None, None)]
    assert SD.decision_view(out)["model"]["counts"]["mismatch"] == 1


def test_doc_type_answer_keeps_the_key_and_adds_the_thai_label_from_config():
    out = _out(decision=False)
    out["model_decisions"] = [_md("doc_type", "document_type", "invoice", expected="receipt")]
    row = SD.decision_view(out, {"invoice": "ใบแจ้งหนี้", "receipt": "ใบเสร็จ"})["model"]["rows"][0]
    assert row["task"] == "doc_type" and row["answer"] == "invoice" and row["answer_th"] == "ใบแจ้งหนี้" and row["expected_th"] == "ใบเสร็จ"
    assert SD.decision_view(out)["model"]["rows"][0]["answer_th"] is None  # ไม่ส่งป้ายมา = ไม่แปลเอง


def test_score_rows_and_per_field_model_score_are_exposed_for_the_demo():
    out = _out()
    out["decision"]["fields"]["total_amount"]["model_score"] = 0.42
    out["model_decisions"] = [{"task": "money_label", "key": "total_amount", "type": "score", "answer": "น่าจะใช่", "score": 0.42,
                               "probabilities": {"น่าจะใช่": 0.5, "ไม่แน่ใจ": 0.3, "ใช่แน่นอน": 0.2}, "orders": 1, "agreed": True, "model": "fake"}]
    v = SD.decision_view(out)
    assert next(f for f in v["fields"] if f["key"] == "total_amount")["model_score"] == 0.42
    assert next(f for f in v["fields"] if f["key"] == "vendor.name")["model_score"] is None
    row = v["model"]["rows"][0]
    assert row["type"] == "score" and row["score"] == 0.42 and row["matches"] is None
