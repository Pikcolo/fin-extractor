"""N1: รูปมาตรฐานของค่า ใช้เทียบสองแหล่งและแสดงผล (ค่าใน ``data`` ไม่ถูกแก้ ส่งค่าดิบใน ``value`` ตามเดิม).

พ.ศ. → ค.ศ., เลขไทย → อารบิก, ตัดจุลภาคในตัวเลข, ชื่อบริษัทตัดคำนำหน้า/ต่อท้ายนิติบุคคลและช่องว่าง
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
BE_OFFSET = 543
# ปีที่ ≥ 2400 ถือเป็น พ.ศ. (= ค.ศ. 1857 ขึ้นไป ก่อนหน้านั้นไม่มีเอกสารบัญชีที่ใช้งาน) ที่น้อยกว่านั้นถือเป็น ค.ศ. อยู่แล้ว
BE_MIN_YEAR = 2400
# ตัดจากยาวไปสั้น: "จำกัด (มหาชน)" ต้องถูกตัดก่อน "จำกัด" ไม่งั้นเหลือเศษ
_COMPANY_WORDS = ("ห้างหุ้นส่วนจำกัด", "จำกัด (มหาชน)", "(มหาชน)", "company limited", "co., ltd.", "co.,ltd.", "co.,ltd", "บริษัท", "จำกัด", "บจก.", "บจก", "หจก.", "หจก", "ltd.")
_DATE_RE = re.compile(r"(\d{1,4})[/\-.](\d{1,2})[/\-.](\d{1,4})")


def thai_to_arabic_digits(text: str) -> str:
    return text.translate(THAI_DIGITS)


def normalize_date(v: Any) -> date | None:
    """date / สตริง dd/mm/yyyy หรือ yyyy-mm-dd (ปี พ.ศ. หรือ ค.ศ.) → date; อ่านไม่ได้/ไม่มีจริงในปฏิทิน = None."""
    if isinstance(v, date):
        return v
    m = _DATE_RE.search(thai_to_arabic_digits(str(v)))
    if not m:
        return None
    a, b, c = (int(x) for x in m.groups())
    y, mo, d = (a, b, c) if a > 31 else (c, b, a)  # ปีมาก่อน (ISO) หรือมาหลัง (วัน/เดือน/ปี)
    if y >= BE_MIN_YEAR:
        y -= BE_OFFSET
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def normalize_money(v: Any) -> Decimal | None:
    s = thai_to_arabic_digits(str(v)).replace(",", "").replace("฿", "").strip()
    try:
        return Decimal(s).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def normalize_name(v: Any) -> str:
    s = unicodedata.normalize("NFC", thai_to_arabic_digits(str(v))).casefold()
    for w in _COMPANY_WORDS:
        s = s.replace(w, " ")
    return "".join(ch for ch in s if ch.isalnum())


def normalize(kind: str, v: Any) -> Any:
    """ค่าที่เทียบกันได้ตามชนิด (kind: money | date | tax_id | percent | name | text) ที่แปลงไม่ได้คืนสตริงตัดช่องว่าง (ไม่เดา)."""
    if v in (None, ""):
        return None
    if kind in ("money", "percent"):
        n = normalize_money(str(v).replace("%", ""))
        return n if n is not None else "".join(str(v).split())
    if kind == "date":
        d = normalize_date(v)
        return d if d is not None else "".join(str(v).split())
    if kind == "tax_id":
        return "".join(ch for ch in thai_to_arabic_digits(str(v)) if ch.isdigit())
    if kind == "name":
        return normalize_name(v)
    return "".join(thai_to_arabic_digits(str(v)).split()).casefold()


def canonical(kind: str, v: Any) -> str | None:
    """สตริงมาตรฐานของค่าที่ใช้แสดง/ส่งออก (date = ISO ค.ศ., money = 2 ตำแหน่ง ที่เหลือคงเดิม)."""
    if v in (None, ""):
        return None
    if isinstance(v, date):
        return v.isoformat()
    if kind == "money":
        n = normalize_money(v)
        return str(n) if n is not None else str(v)
    return str(v)
