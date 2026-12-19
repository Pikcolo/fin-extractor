from app import review as rv
from conftest import load_fixture


def rvw(level, reasons=()):
    return {"k": {"level": level, "reasons": list(reasons)}}


def dec(conf, status="ok", **kw):
    return {"fields": {"k": {"confidence": conf, "status": status, "reason": kw.get("reason", ""),
                             "suggested_value": kw.get("sug")}}}


def test_review_only_colors():
    assert rv.field_state("k", rvw("conflict"), None)["color"] == "red"
    assert rv.field_state("k", rvw("missing"), None)["color"] == "red"
    assert rv.field_state("k", rvw("unverified"), None)["color"] == "amber"
    assert rv.field_state("k", rvw("verified"), None)["color"] == "green"
    assert rv.field_state("k", rvw("not_applicable"), None)["color"] == "grey"
    assert rv.field_state("k", {}, None)["color"] == "grey"


def test_decision_only_colors():
    assert rv.field_state("k", None, dec("low"))["color"] == "red"
    assert rv.field_state("k", None, dec("medium"))["color"] == "amber"
    assert rv.field_state("k", None, dec("high"))["color"] == "green"


def test_stricter_of_decision_and_review():
    assert rv.field_state("k", rvw("conflict"), dec("high"))["color"] == "red"
    assert rv.field_state("k", rvw("verified"), dec("low"))["color"] == "red"
    assert rv.field_state("k", rvw("unverified"), dec("high"))["color"] == "amber"
    assert rv.field_state("k", rvw("verified"), dec("medium"))["color"] == "amber"
    assert rv.field_state("k", rvw("not_applicable"), dec("high"))["color"] == "green"


def test_attention_rules():
    assert rv.field_state("k", None, dec("high", "needs_review"))["attention"] is True
    assert rv.field_state("k", rvw("conflict"), dec("high", "ok"))["attention"] is True
    assert rv.field_state("k", rvw("missing"), None)["attention"] is True
    assert rv.field_state("k", rvw("unverified"), dec("medium", "ok"))["attention"] is False


def test_reasons_and_suggestion():
    st = rv.field_state("k", rvw("conflict", ["เหตุผล review"]),
                        dec("low", "needs_review", reason="เหตุผล decision", sug="9"))
    assert st["reasons"] == ["เหตุผล review", "เหตุผล decision"] and st["suggested"] == "9"


def test_page_conflict_fixture():
    p = rv.build_page(load_fixture("conflict")[0], 0)
    keys = [f["key"] for f in p["attention"]]
    assert {"vendor.tax_id", "invoice_no", "total_amount", "items[0].amount"} <= set(keys)
    vendor = next(s for s in p["sections"] if s["title"] == "ผู้ขาย")["fields"]
    assert vendor[0]["key"] == "vendor.tax_id" and vendor[0]["suggested"] == "3900300247092"  # attention ขึ้นก่อน
    assert next(f for f in vendor if f["key"] == "vendor.name")["color"] == "amber"  # review unverified เข้มกว่า decision high
    assert p["document_confidence"] == "low"


def test_page_old_without_decision():
    p = rv.build_page(load_fixture("old_no_decision")[0], 0)
    assert p["has_decision"] is False and p["decision_status"] is None
    assert [f["key"] for f in p["attention"]] == ["vendor.tax_id"]


def test_green_receipt_hides_not_applicable():
    p = rv.build_page(load_fixture("green_receipt")[0], 0)
    assert p["attention_count"] == 0
    assert not any(f["key"].startswith("buyer.") for s in p["sections"] for f in s["fields"])


def test_document_fields_section():
    p = rv.build_page(load_fixture("withholding_50twi")[0], 0)
    sec = next(s for s in p["sections"] if s["title"] == "ฟิลด์เฉพาะชนิดเอกสาร")
    assert sec["fields"][0]["key"] == "document_fields.total_tax_withheld"  # attention ก่อน


def test_multipage():
    assert len(rv.build_pages(load_fixture("multipage"))) == 2
    assert rv.attention_count(load_fixture("multipage")) == 1


def test_validate_value():
    assert rv.validate_value("vendor.tax_id", "123") and not rv.validate_value("vendor.tax_id", "3900300247091")
    assert not rv.validate_value("vendor.tax_id", "")
    assert rv.validate_value("date", "05/10/2026") and not rv.validate_value("date", "2026-10-05")
    assert rv.validate_value("total_amount", "abc") and not rv.validate_value("total_amount", "1,234.50")
    assert rv.validate_value("items[0].amount", "x")


def test_edit_stats():
    edits = [{"key": "items[0].amount", "edited": True, "confidence": "low", "review_level": "conflict"},
             {"key": "items[1].amount", "edited": False, "confidence": "low", "review_level": None},
             {"key": "total_amount", "edited": False, "confidence": None, "review_level": "verified"}]
    st = rv.edit_stats(edits, min_n=3)
    low = next(r for r in st["by_confidence"] if r["name"] == "low")
    assert low["n"] == 2 and low["edited"] == 1 and low["rate"] == 0.5 and low["low_data"] is True
    assert st["top_fields"][0]["key"] == "items[*].amount"
    assert rv.edit_stats(edits)["by_confidence"][0]["low_data"] is False


def test_model_score_shows_as_an_extra_row_that_never_changes_the_color():
    dec = {"fields": {"k": {"confidence": "medium", "status": "ok", "reason": "", "signals": {}, "model_score": 0.37}}}
    st = rv.field_state("k", rvw("unverified"), dec)
    row = next(s for s in st["signals"] if s["name"] == "model_score")
    assert "0.37" in row["text"] and row["tone"] == "neutral"
    base = rv.field_state("k", rvw("unverified"), {"fields": {"k": {"confidence": "medium", "status": "ok", "reason": "", "signals": {}}}})
    assert st["color"] == base["color"] and not any(s["name"] == "model_score" for s in base["signals"])
