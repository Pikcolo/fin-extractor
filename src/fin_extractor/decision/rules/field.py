"""V1–V3: กฎรายฟิลด์ (ตรวจค่าเดียว ไม่ดูฟิลด์อื่น)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from ...doctypes import DOC_PREFIX
from ...schema import MONEY_KEYS
from ...validation.tax_id import is_valid_thai_tax_id
from ..normalize import normalize_date, normalize_money
from .registry import Ctx, rule

_MONEY = set(MONEY_KEYS)


def kind_of_key(key: str, ctx: Ctx) -> str:
    """ชนิดค่าของฟิลด์ (money/date/tax_id/percent/name/text) จากชื่อคีย์ และจากโปรไฟล์สำหรับ document_fields.*"""
    leaf = key.rsplit(".", 1)[-1]
    if key.startswith(DOC_PREFIX):
        t = ctx.kinds.get(key, "text")
        return t if t != "text" else ("name" if leaf.endswith("name") else "text")
    if leaf == "tax_id":
        return "tax_id"
    if key == "date":
        return "date"
    if key in _MONEY or key.startswith("items[") and leaf in ("amount", "unit_price", "quantity"):
        return "money"
    if key == "vat_rate":
        return "percent"
    return "name" if leaf == "name" else "text"


@rule("tax_id_checksum", "field")
def tax_id_checksum(key: str, value: Any, ctx: Ctx) -> bool | None:
    """V1: เลขประจำตัวผู้เสียภาษี 13 หลักและ checksum ผ่าน (ผ่านไม่ได้แปลว่าอ่านถูก: ไม่ใช่ตัวยืนยัน)."""
    if kind_of_key(key, ctx) != "tax_id":
        return None
    return is_valid_thai_tax_id(str(value))


@rule("date_valid", "field")
def date_valid(key: str, value: Any, ctx: Ctx) -> bool | None:
    """V2: เป็นวันที่ที่มีจริงในปฏิทินและไม่เป็นอนาคต (ปี พ.ศ. แปลงเป็น ค.ศ. ก่อน)."""
    if kind_of_key(key, ctx) != "date":
        return None
    d: date | None = normalize_date(value)
    return d is not None and d <= ctx.today


@rule("amount_non_negative", "field")
def amount_non_negative(key: str, value: Any, ctx: Ctx) -> bool | None:
    """V3: ยอดเงินอ่านเป็นตัวเลขได้และ ≥ 0 (ใบลดหนี้ที่ยอดติดลบถูกต้องยังไม่อยู่ในขอบเขตของชนิดเอกสารที่รองรับ)."""
    if kind_of_key(key, ctx) != "money":
        return None
    n: Decimal | None = normalize_money(value)
    return n is not None and n >= 0
