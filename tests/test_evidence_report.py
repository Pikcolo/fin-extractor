"""รายงานหลักฐานรายฟิลด์จากผลสกัดที่บันทึกไว้ (validation/evidence_report.py): นับล้วน ๆ ไม่ใช่ความถูกต้อง
ผลสกัดในเทสต์เป็น dict สั้น ๆ รูปเดียวกับไฟล์ใน data/05_extract"""

from fin_extractor.validation.evidence_report import page_rows, render_markdown, summarize


def result(data=None, checks=None, review=None, profile="generic"):
    return {"data": {"document_profile": profile, **(data or {})}, "checks": checks or [], "review": review or {}, "status": "ready"}


def row(rows, field):
    return next(r for r in rows if r["field"] == field)


def test_verified_field_names_the_independent_check_and_its_result():
    r = result({"total_amount": "107.00"},
               [{"name": "before_vat_plus_vat", "passed": True, "detail": "", "fields": ["total_amount"]}],
               {"total_amount": {"level": "verified", "reasons": ["ยืนยันแล้วด้วย before_vat_plus_vat"]}})
    x = row(page_rows(r, "p1"), "total_amount")
    assert (x["value_present"], x["level"], x["result"], x["checks"]) == (True, "verified", "pass", ["before_vat_plus_vat"])


def test_checksum_passing_does_not_make_a_tax_id_verified_and_is_reported_as_such():
    r = result({"vendor": {"tax_id": "0905564002794"}},
               [{"name": "vendor_tax_id_checksum", "passed": True, "detail": "", "fields": ["vendor.tax_id"]}],
               {"vendor.tax_id": {"level": "unverified", "reasons": ["ไม่มี check ที่ยืนยันค่านี้ได้ ให้ดูเทียบกับภาพ"]}})
    x = row(page_rows(r, "p1"), "vendor.tax_id")
    assert (x["level"], x["result"], x["checks"], x["non_corroborating"]) == ("unverified", "pass", [], ["vendor_tax_id_checksum"])


def test_field_without_any_check_is_not_applicable_for_checks():
    r = result({"invoice_no": "A1"}, [], {"invoice_no": {"level": "unverified", "reasons": ["ไม่มี check ที่ยืนยันค่านี้ได้ ให้ดูเทียบกับภาพ"]}})
    x = row(page_rows(r, "p1"), "invoice_no")
    assert (x["result"], x["checks"], x["agreement"]) == ("n/a", [], "not_recorded")


def test_rules_llm_disagreement_is_reported():
    r = result({"invoice_no": "A1"}, [], {"invoice_no": {"level": "conflict", "reasons": ["rules กับ LLM ได้ค่าไม่ตรงกัน"]}})
    assert row(page_rows(r, "p1"), "invoice_no")["agreement"] == "disagree"


def test_empty_field_is_separate_from_failed_field():
    r = result({"total_amount": "100.00"},
               [{"name": "before_vat_plus_vat", "passed": False, "detail": "", "fields": ["total_amount"]}],
               {"date": {"level": "missing", "reasons": ["เอกสารชนิดนี้ต้องมี แต่ระบบหาไม่เจอ ให้กรอกจากภาพ"]},
                "total_amount": {"level": "conflict", "reasons": ["check before_vat_plus_vat ไม่ผ่าน (x)"]}})
    rows = page_rows(r, "p1")
    assert (row(rows, "date")["value_present"], row(rows, "date")["result"]) == (False, "n/a")
    assert (row(rows, "total_amount")["value_present"], row(rows, "total_amount")["result"]) == (True, "fail")


def test_comb_sourced_field_is_flagged_as_one_independent_reading():
    r = result({"document_fields": {"payer_tax_id": "0905564002794"}}, [],
               {"document_fields.payer_tax_id": {"level": "unverified", "source": "comb",
                                                 "reasons": ["เติมจากกรอบเลขในภาพ (0905564002794) ตรวจกับภาพอีกครั้ง"]}})
    x = row(page_rows(r, "p1"), "document_fields.payer_tax_id")
    assert x["source"] == "comb" and "comb source, one independent reading" in x["flags"]
    assert x["agreement"] == "one_sided" and x["hints"]


def test_summary_counts_and_lists_verified_fields_without_independent_check():
    ok = result({"total_amount": "1.00"}, [{"name": "items_sum", "passed": True, "detail": "", "fields": ["total_amount"]}],
                {"total_amount": {"level": "verified", "reasons": []}})
    bad = result({"total_amount": "2.00"}, [], {"total_amount": {"level": "verified", "reasons": []}})
    rows = page_rows(ok, "a") + page_rows(bad, "b")
    s = summarize(rows)
    cell = s["by_doctype"]["generic"]["total_amount"]
    assert (cell["n_present"], cell["verified"], cell["no_check"]) == (2, 2, 1)
    assert [(x["page"], x["field"]) for x in s["verified_without_check"]] == [("b", "total_amount")]
    assert "total_amount" in render_markdown(s, rows)
