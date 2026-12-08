"""ตารางหลักฐานรายฟิลด์ของเดโม: ผูก check ที่ใช้ได้กับฟิลด์ + นับรวมจากรายงาน 18 ใบ (ข้อมูลตัวอย่างเขียนเอง ไม่อ่านไฟล์จริง)"""
import json

from fin_extractor.validation.field_explain import explain_fields, load_report

CHECKS = [
    {"name": "vendor_tax_id_checksum", "passed": True, "detail": "", "fields": ["vendor.tax_id"]},
    {"name": "items_sum", "passed": True, "detail": "", "fields": ["items[0].amount", "subtotal"]},
    {"name": "amount_in_words", "passed": None, "detail": "", "fields": ["grand_total"]},
]
EV = {
    "vendor.tax_id": {"level": "unverified", "reasons": [], "independent": {"status": "one_sided", "sources": ["comb"], "reason": "x"}},
    "subtotal": {"level": "verified", "reasons": []},
    "grand_total": {"level": "unverified", "reasons": []},
    "vendor.name": {"level": "unverified", "reasons": []},
    "items[0].amount": {"level": "verified", "reasons": []},
}
REPORT = {"summary": {"n_pages": 18, "by_field": {
    "vendor.name": {"n": 18, "n_present": 17, "unverified": 17, "no_check": 17, "check_failed": 0, "disagree": 1},
    "items[].amount": {"n": 40, "n_present": 40, "verified": 30, "unverified": 10, "no_check": 10, "disagree": 0}}}}


def rows(report=REPORT):
    return {r["key"]: r for r in explain_fields(EV, CHECKS, report)}


def test_checks_mapped_to_field_and_kinds():
    r = rows()
    assert r["subtotal"]["kinds"] == ["row_sum"] and r["subtotal"]["result"] == "pass" and r["subtotal"]["can_verify"]
    assert r["grand_total"]["kinds"] == ["amount_in_words"] and r["grand_total"]["result"] == "n/a"


def test_tax_id_checksum_is_not_verifying_and_comb_possible():
    t = rows()["vendor.tax_id"]
    assert t["kinds"] == ["checksum"] and not t["can_verify"] and "comb" in t["independent"]
    assert "ไม่ยืนยัน" in t["why"]


def test_field_without_check():
    n = rows()["vendor.name"]
    assert n["kinds"] == [] and n["result"] == "n/a" and not n["can_verify"] and "ไม่มี" in n["why"]


def test_aggregate_joined_by_generic_key():
    r = rows()
    assert r["items[0].amount"]["aggregate"] == {"n": 40, "n_present": 40, "verified": 30, "no_check": 10, "disagree": 0, "chk_pass": 0, "chk_fail": 0}
    assert r["vendor.name"]["aggregate"]["disagree"] == 1 and r["subtotal"]["aggregate"] is None


def test_missing_report_does_not_fail(tmp_path):
    assert load_report(tmp_path / "nope.json") is None
    assert all(x["aggregate"] is None for x in explain_fields(EV, CHECKS, None))
    p = tmp_path / "r.json"
    p.write_text(json.dumps(REPORT), encoding="utf-8")
    assert load_report(p)["summary"]["n_pages"] == 18
