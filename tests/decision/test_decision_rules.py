"""V1–V3 (รายฟิลด์) และ X1–X3 (ข้ามฟิลด์) + ทะเบียนกฎ."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from fin_extractor.decision.rules import REGISTRY, Ctx, rules_of
from fin_extractor.decision.rules import cross, field
from fin_extractor.decision.rules.registry import rule
from fin_extractor.doctypes import GENERIC_PROFILE
from fin_extractor.schema import InvoiceData, Party

CTX = Ctx(today=date(2026, 12, 14), tol=Decimal("0.02"), default_vat_rate=Decimal("0.07"),
          kinds={"document_fields.total_paid": "money", "document_fields.paid_on": "date"})


def test_tax_id_checksum():
    f = field.tax_id_checksum
    assert f("vendor.tax_id", "0105559117128", CTX) is True
    assert f("vendor.tax_id", "0105559117129", CTX) is False       # checksum ผิดหลักเดียว
    assert f("buyer.tax_id", "010555911712", CTX) is False          # 12 หลัก
    assert f("invoice_no", "0105559117128", CTX) is None            # ไม่ใช่ฟิลด์เลขภาษี


@pytest.mark.parametrize("value,expected", [
    (date(2024, 2, 29), True), ("29/02/2567", True), ("29/02/2568", False),  # 29 ก.พ.
    (date(2026, 12, 14), True), (date(2026, 12, 15), False),                   # วันนี้ได้ พรุ่งนี้ไม่ได้
    ("05/10/2569", True), ("05/10/2500", True),                                # พ.ศ. 2569 / 2500 → ค.ศ. 2026 / 1957
    ("ไม่ใช่วันที่", False),
])
def test_date_valid(value, expected):
    assert field.date_valid("date", value, CTX) is expected


def test_date_rule_applies_to_profile_date_fields_only():
    assert field.date_valid("document_fields.paid_on", date(2027, 1, 1), CTX) is False
    assert field.date_valid("invoice_no", date(2027, 1, 1), CTX) is None


@pytest.mark.parametrize("key,value,expected", [
    ("total_amount", Decimal("0"), True), ("total_amount", "-0.01", False), ("vat_amount", "x", False),
    ("items[0].amount", "5", True), ("document_fields.total_paid", "-1", False), ("date", "-1", None),
])
def test_amount_non_negative(key, value, expected):
    assert field.amount_non_negative(key, value, CTX) is expected


def _inp(**kw):
    return SimpleNamespace(data=InvoiceData(**kw), checks=[], profile=GENERIC_PROFILE)


@pytest.mark.parametrize("kw,expected", [
    (dict(amount_before_vat="100", vat_amount="7"), {"total_amount": "107.00"}),                           # เติมช่องว่าง
    (dict(amount_before_vat="100", total_amount="107"), {"vat_amount": "7.00"}),
    (dict(vat_amount="7", total_amount="107"), {"amount_before_vat": "100.00"}),
    (dict(amount_before_vat="100", non_taxable_amount="50", vat_amount="7"), {"total_amount": "157.00"}),  # ยอดไม่เสียภาษีอยู่ในยอดรวม
    (dict(amount_before_vat="100", vat_amount="7", total_amount="170"), {"total_amount": "107.00"}),       # ยอดรวมผิด (ก่อน VAT+VAT สอดคล้องกัน)
    (dict(amount_before_vat="100", vat_amount="70", total_amount="107"), {"vat_amount": "7.00"}),          # VAT ผิด
    (dict(amount_before_vat="1000", vat_amount="7", total_amount="107"), {"amount_before_vat": "100.00"}),  # ก่อน VAT ผิด
    (dict(subtotal="100", vat_amount="7", total_amount="170"), {"total_amount": "107.00"}),                # ไม่มี amount_before_vat ใช้ subtotal เป็นฐาน
    (dict(amount_before_vat="100", vat_amount="9", total_amount="120"), {}),                               # ไม่มีคู่ไหนสอดคล้อง = ไม่เดา
    (dict(amount_before_vat="100", vat_amount="7.01", total_amount="107.01"), {}),                         # ลงตัวภายใน tolerance
    (dict(amount_before_vat="100", vat_amount="7", total_amount="107"), {}),                               # ลงตัวอยู่แล้ว
    # ราคารวม VAT แล้ว: subtotal ไม่ใช่ฐาน (เหมือน checks.py) ฐานที่ขาดจึงเสนอเป็น 100.00 (engine แสดงเฉพาะฟิลด์ที่มีค่าหรือบังคับ ฟิลด์ไม่บังคับที่ไม่มีไม่ถูกเสนอ)
    (dict(subtotal="107", vat_amount="7", total_amount="107"), {"amount_before_vat": "100.00"}),
])
def test_amount_suggestions(kw, expected):
    assert cross.amount_suggestions(InvoiceData(**kw), CTX) == expected


def test_party_distinct():
    same = cross.party_distinct(_inp(vendor=Party(tax_id="0105559117128", name="บริษัท ก จำกัด"), buyer=Party(tax_id="0105559117128", name="บริษัท ข จำกัด")), CTX)[0]
    assert same.passed is False and set(same.fields) == {"vendor.tax_id", "buyer.tax_id"}
    same_name = cross.party_distinct(_inp(vendor=Party(name="บริษัท ก จำกัด"), buyer=Party(name="ก")), CTX)[0]
    assert same_name.passed is False and set(same_name.fields) == {"vendor.name", "buyer.name"}  # ต่างแค่รูปนิติบุคคล = รายเดียวกัน
    diff = cross.party_distinct(_inp(vendor=Party(tax_id="0105559117128"), buyer=Party(tax_id="0905564002794")), CTX)[0]
    assert diff.passed is True and diff.corroborates is False and diff.fields == ()  # ไม่ซ้ำกัน ไม่ได้ยืนยันค่าของฟิลด์ใด
    assert cross.party_distinct(_inp(), CTX)[0].passed is None


def test_registry_has_all_documented_rules():
    assert {"tax_id_checksum", "date_valid", "amount_non_negative", "arithmetic", "written_amounts", "party_distinct"} <= set(REGISTRY)
    assert {r.name for r in rules_of("field")} >= {"tax_id_checksum", "date_valid", "amount_non_negative"}


def test_disabling_and_unknown_rule():
    assert "date_valid" not in {r.name for r in rules_of("field", disabled=["date_valid"])}
    with pytest.raises(ValueError, match="ไม่รู้จักกฎ"):
        rules_of("field", disabled=["no_such_rule"])


def test_duplicate_or_bad_kind_registration_is_rejected():
    with pytest.raises(ValueError, match="ซ้ำ"):
        rule("date_valid", "field")(lambda *a: None)
    with pytest.raises(ValueError, match="kind"):
        rule("x_new", "weird")
