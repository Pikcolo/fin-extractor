"""X1–X3: กฎข้ามฟิลด์ ใช้ผล ``checks`` ของ validation/ ที่คำนวณไว้แล้ว (ไม่เขียนสูตรซ้ำ) แล้วเพิ่มเฉพาะส่วนที่ validation/ ไม่ทำ:
เสนอค่าที่ควรเป็น (``suggestions``) เมื่อสูตรบอกได้ว่าช่องไหนผิด และตรวจผู้ซื้อ ≠ ผู้ขาย."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from ...schema import InvoiceData, ValidationCheck
from ..normalize import normalize
from .registry import Ctx, Finding, rule

ARITHMETIC = ("items_sum", "discount", "before_vat_plus_vat", "vat_rate")
WRITTEN = ("amount_in_words", "income_rows_sum")


def _fmt(v: Decimal) -> str:
    return str(v.quantize(Decimal("0.01")))


def _close(a: Decimal, b: Decimal, tol: Decimal) -> bool:
    return abs(a - b) <= tol


def amount_suggestions(d: InvoiceData, ctx: Ctx) -> dict[str, str]:
    """ยอดที่ควรเป็นตามสูตร ยอดรวม = ก่อน VAT + VAT + ยอดไม่เสียภาษี (เสนอเมื่อได้ค่าเดียวที่สอดคล้องกับอัตรา VAT เท่านั้น ไม่เดา).

    ช่องว่าง: เติมได้ตรง ๆ เมื่ออีกสองช่องมีค่า · ครบสามช่องแต่ไม่ลงตัว: ดูว่าคู่ไหนสอดคล้องกับอัตรา VAT แล้วเสนอช่องที่เหลือ
    (คู่ที่สอดคล้องไม่ชัดเจน/สอดคล้องหลายคู่ = ไม่เสนอ ให้คนตัดสิน)."""
    v, t = d.vat_amount, d.total_amount
    nt = d.non_taxable_amount or Decimal(0)
    rate = d.vat_rate if d.vat_rate is not None else ctx.default_vat_rate
    # ฐานก่อน VAT ตามที่ validation/checks.py ข้อ 4 ใช้: amount_before_vat ถ้ามี ไม่งั้น subtotal (ไม่มีส่วนลด และไม่เท่ายอดรวม = ราคารวม VAT แล้ว ไม่ใช่ฐาน)
    if d.amount_before_vat is not None:
        bkey, b = "amount_before_vat", d.amount_before_vat
    elif d.subtotal is not None and not d.discount and (t is None or not _close(d.subtotal, t, ctx.tol)):
        bkey, b = "subtotal", d.subtotal
    else:
        bkey, b = "amount_before_vat", None
    out: dict[str, str] = {}
    if b is not None and v is not None and t is None:
        out["total_amount"] = _fmt(b + v + nt)
    elif b is not None and t is not None and v is None:
        out["vat_amount"] = _fmt(t - nt - b)
    elif v is not None and t is not None and b is None:
        out["amount_before_vat"] = _fmt(t - nt - v)
    elif b is not None and v is not None and t is not None and not _close(b + v + nt, t, ctx.tol):
        bv_ok = _close(v, b * rate, ctx.tol)  # ก่อน VAT กับ VAT สอดคล้องกันเอง → ยอดรวมน่าจะผิด
        bt_ok = _close(t - nt, b * (1 + rate), ctx.tol)  # ก่อน VAT กับยอดรวมสอดคล้องกัน → VAT น่าจะผิด
        vt_ok = rate > 0 and _close(t - nt, v / rate * (1 + rate), ctx.tol)  # VAT กับยอดรวมสอดคล้องกัน → ก่อน VAT น่าจะผิด
        if sum([bv_ok, bt_ok, vt_ok]) == 1:
            if bv_ok:
                out["total_amount"] = _fmt(b + v + nt)
            elif bt_ok:
                out["vat_amount"] = _fmt(t - nt - b)
            else:
                out[bkey] = _fmt(t - nt - v)
    return out


def _from_checks(inp: Any, names: tuple[str, ...]) -> list[ValidationCheck]:
    return [c for c in inp.checks if c.name in names]


@rule("arithmetic", "cross")
def arithmetic(inp: Any, ctx: Ctx) -> list[Finding]:
    """X1: ผลรวมรายการ / ส่วนลด / ก่อน VAT + VAT = ยอดรวม / อัตรา VAT (ผลจาก validation/checks) + เสนอยอดที่ควรเป็น."""
    out = [Finding(c.name, c.passed, tuple(c.fields), c.detail) for c in _from_checks(inp, ARITHMETIC)]
    sugg = {k: v for k, v in amount_suggestions(inp.data, ctx).items() if k not in inp.profile.not_applicable}
    if sugg:
        out.append(Finding("amount_suggestion", None, tuple(sugg), "สูตรยอดรวม = ก่อน VAT + VAT + ยอดไม่เสียภาษี บอกค่าที่ควรเป็นได้", sugg))
    return out


@rule("written_amounts", "cross")
def written_amounts(inp: Any, ctx: Ctx) -> list[Finding]:
    """X2: จำนวนเงินตัวอักษรตรงกับตัวเลข / ผลรวมแถวรายการของ 50 ทวิ (ผลจาก validation/checks)."""
    return [Finding(c.name, c.passed, tuple(c.fields), c.detail) for c in _from_checks(inp, WRITTEN)]


@rule("party_distinct", "cross")
def party_distinct(inp: Any, ctx: Ctx) -> list[Finding]:
    """X3: ผู้ซื้อกับผู้ขายต้องไม่ใช่รายเดียวกัน (เลขภาษีเดียวกันหรือชื่อเดียวกันหลัง normalize = สลับ/อ่านซ้ำฝั่งเดียว) ไม่ตัดสินว่าฝั่งไหนผิด."""
    v, b = inp.data.vendor, inp.data.buyer
    same_tax = bool(v.tax_id and b.tax_id and normalize("tax_id", v.tax_id) == normalize("tax_id", b.tax_id))
    same_name = bool(v.name and b.name and normalize("name", v.name) == normalize("name", b.name))
    if not (v.tax_id and b.tax_id) and not (v.name and b.name):
        return [Finding("party_distinct", None)]
    fields = tuple(k for k, hit in (("vendor.tax_id", same_tax), ("buyer.tax_id", same_tax), ("vendor.name", same_name), ("buyer.name", same_name)) if hit)
    if fields:
        return [Finding("party_distinct", False, fields, "ผู้ซื้อกับผู้ขายเป็นรายเดียวกัน: ตรวจว่าสลับฝั่งหรืออ่านซ้ำ")]
    # ผ่านแล้วไม่ยืนยันค่าของฟิลด์ใด (แค่ไม่ซ้ำกัน) จึงไม่นับเป็นตัวยืนยัน
    return [Finding("party_distinct", True, (), corroborates=False)]
