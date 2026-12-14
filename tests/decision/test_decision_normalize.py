"""N1: พ.ศ.→ค.ศ., เลขไทย, จุลภาค, ชื่อบริษัท."""

from datetime import date
from decimal import Decimal

import pytest

from fin_extractor.decision.normalize import canonical, normalize, normalize_date, normalize_money, normalize_name


@pytest.mark.parametrize("raw,expected", [
    ("05/10/2569", date(2026, 10, 5)),      # พ.ศ. วัน/เดือน/ปี
    ("๐๕/๑๐/๒๕๖๙", date(2026, 10, 5)),      # เลขไทย
    ("2026-10-05", date(2026, 10, 5)),      # ISO
    ("2569-10-05", date(2026, 10, 5)),      # ISO แต่เป็น พ.ศ.
    ("29/02/2567", date(2024, 2, 29)),      # ปีอธิกสุรทิน (พ.ศ. 2567 = ค.ศ. 2024)
    ("29/02/2568", None),                   # 2025 ไม่มี 29 ก.พ.
    ("31/04/2569", None),                   # เดือนที่ไม่มีวันที่ 31
    ("abc", None),
])
def test_normalize_date(raw, expected):
    assert normalize_date(raw) == expected


def test_christian_year_is_not_shifted():
    assert normalize_date("05/10/2023") == date(2023, 10, 5)  # < 2400 = ค.ศ. อยู่แล้ว
    assert normalize_date("05/10/2500") == date(1957, 10, 5)  # พ.ศ. 2500 (ขอบ: เกิน BE_MIN_YEAR ถือเป็น พ.ศ.)


@pytest.mark.parametrize("raw,expected", [("1,234.5", "1234.50"), ("฿๑,๒๓๔", "1234.00"), ("0", "0.00"), ("107", "107.00")])
def test_normalize_money(raw, expected):
    assert normalize_money(raw) == Decimal(expected)


def test_normalize_money_unreadable_is_none():
    assert normalize_money("หนึ่งร้อย") is None


def test_company_name_ignores_legal_form_spacing_and_digits():
    base = normalize_name("ตัวอย่าง")
    assert normalize_name("บริษัท ตัวอย่าง จำกัด") == base
    assert normalize_name("บริษัท ตัวอย่าง จำกัด (มหาชน)") == base
    assert normalize_name("ห้างหุ้นส่วนจำกัด ตัวอย่าง") == base
    assert normalize_name("บริษัท  ตัวอย่าง  จำกัด") == normalize_name("บริษัทตัวอย่างจำกัด")
    assert normalize_name("ตัวอย่าง ๒") == normalize_name("ตัวอย่าง 2")


def test_different_companies_stay_different():
    assert normalize_name("บริษัท เอ จำกัด") != normalize_name("บริษัท บี จำกัด")


def test_normalize_by_kind():
    assert normalize("tax_id", "0-1055-59117-128") == "0105559117128"
    assert normalize("money", "1,000.00") == normalize("money", "1000")
    assert normalize("date", "05/10/2569") == date(2026, 10, 5)
    assert normalize("text", None) is None and normalize("text", "") is None
    assert normalize("money", "n/a") == "n/a"  # แปลงไม่ได้ = สตริงเดิม ไม่เดา


def test_canonical():
    assert canonical("date", date(2026, 10, 5)) == "2026-10-05"
    assert canonical("money", "1,234.5") == "1234.50"
    assert canonical("text", None) is None
