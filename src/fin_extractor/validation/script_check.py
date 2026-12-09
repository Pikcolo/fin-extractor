"""ตรวจว่าข้อความที่ตัวอ่านตอบ "หน้าตาเหมือนอักษรที่ถูกต้อง" ไหม (ฟังก์ชันล้วน ไม่ใช้ threshold ไม่ใช้เฉลย)

ทุกชนิดเป็นกฎเชิงโครงสร้าง จริง/เท็จต่อโทเคน ไม่มีคะแนน:
- ``alien``          อักษรที่ไม่ใช่ไทย/ละติน/ตัวเลข/เครื่องหมายทั่วไป (จีน ซีริลลิก กรีก อาหรับ ตัวแทน U+FFFD ฯลฯ) → เอกสารไทยไม่ควรมี
- ``thai_orphan``    สระบน/ล่าง วรรณยุกต์ หรือไม้ไต่คู้ ที่ไม่มีพยัญชนะนำหน้า (ต้นโทเคน ต่อจากตัวที่ไม่ใช่พยัญชนะ) หรือวรรณยุกต์ซ้อนกัน → สะกดไทยเป็นไปไม่ได้
- ``latin_in_thai``  อักษรละตินที่ **มีอักษรไทยล้อมทั้งสองด้าน** ในโทเคนเดียว (เช่น ``การชำsะเงิน`` = ร อ่านเป็น s) → ตัวอ่านผิดแน่ ป้ายสองภาษาที่ติดกันไม่เข้ากฎนี้ (ละตินอยู่ปลายคำ)
- ``thai_latin_mix`` โทเคนเดียวที่มีทั้งอักษรไทยและอักษรละติน (ไม่มีช่องว่างคั่น) แต่ไม่เข้า ``latin_in_thai`` → ส่วนใหญ่เป็นป้ายสองภาษาที่ตัวอ่านไม่ใส่ช่องว่าง (Paddle: ``วันที่Issue``) เป็นข้อสังเกตไม่ใช่ความผิด
- ``lookalike_digits`` ใช้กับช่องที่ *ควรเป็นตัวเลข* เท่านั้น: มีตัวอักษรที่ OCR สับสนกับตัวเลข (O I l S Z B E) ปนกับตัวเลข เช่น ``81-SO-EZOZ`` แทน ``2023-05-18``

ชนิดที่ legit ได้ในเอกสารจริง (``thai_latin_mix``) ถูกแยกชนิดไว้ ให้ผู้เรียกตัดสินเองว่าจะนับอย่างไร ฟังก์ชันนี้แค่รายงาน
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ..extraction.patterns import AMOUNT_RE, find_dates, normalize_tax_id
from ..schema import MONEY_KEYS

_TAG = re.compile(r"<[^>]+>")
_LATIN_IN_THAI = re.compile(r"[฀-๿][A-Za-z]+[฀-๿]")
THAI_CONSONANTS = {chr(c) for c in range(0x0E01, 0x0E2F)}  # ก-ฮ (ไม่รวมฯ)
THAI_MARKS = {chr(c) for c in (0x0E31, *range(0x0E34, 0x0E3B), *range(0x0E47, 0x0E4F))}  # ั ิ-ฺ ็-๎
THAI_TONES = {chr(c) for c in range(0x0E48, 0x0E4C)}  # ่ ้ ๊ ๋
# ใช้ตัดสินว่า "ถ้าแก้เป็นเลขแล้วอ่านเป็นตัวเลขทั้งก้อนไหม" · E→3 มาจากกรณีจริงใน configs/default.yaml: "2023-05-18" ที่ตัวจำแนกทิศรายบรรทัดหมุนกลับหัวถูกอ่านเป็น "81-SO-EZOZ"
_DIGITLIKE = str.maketrans("OoIlSZBE", "00115283")
_LOOKALIKE_LETTERS = set("OoIlSZBE")


@dataclass(frozen=True)
class Anomaly:
    kind: str
    token: str


def _is_thai(c: str) -> bool:
    return "฀" <= c <= "๿"


def _is_latin_letter(c: str) -> bool:
    return c.isascii() and c.isalpha()


def _is_alien(c: str) -> bool:
    if c == "�" or unicodedata.category(c) == "Co":  # ตัวแทนของอักขระที่ถอดรหัสไม่ได้ / private use
        return True
    if not c.isalpha():
        return False
    return not (_is_thai(c) or _is_latin_letter(c))  # ตัวอักษรอื่นนอกไทย/ละติน (ไม่ตัดอักษรละตินมีขีด ฯลฯ ออก: ถือว่า alien เช่นกัน)


def tokens(text: str) -> list[str]:
    """โทเคนคั่นด้วยช่องว่าง หลังตัดแท็ก HTML ของตาราง."""
    return _TAG.sub(" ", text or "").split()


def _thai_orphan(tok: str) -> bool:
    prev = ""
    for c in tok:
        if c in THAI_MARKS:
            if prev not in THAI_CONSONANTS and prev not in THAI_MARKS:  # วางบนพยัญชนะ (หรือซ้อนบนสระที่วางบนพยัญชนะ)
                return True
        if c in THAI_TONES and prev in THAI_TONES:
            return True
        prev = c
    return False


def token_anomalies(tok: str) -> list[str]:
    kinds = []
    if any(_is_alien(c) for c in tok):
        kinds.append("alien")
    if any(_is_thai(c) for c in tok) and _thai_orphan(tok):
        kinds.append("thai_orphan")
    if _LATIN_IN_THAI.search(tok):
        kinds.append("latin_in_thai")
    elif any(_is_thai(c) for c in tok) and any(_is_latin_letter(c) for c in tok):
        kinds.append("thai_latin_mix")
    return kinds


def scan(text: str) -> list[Anomaly]:
    """ความผิดปกติเชิงโครงสร้างของข้อความที่ตัวอ่านตอบ (ทุกโทเคน)."""
    return [Anomaly(k, t) for t in tokens(text) for k in token_anomalies(t)]


def repair_digits(value: str) -> str | None:
    """ช่องที่ควรเป็นตัวเลข: ถ้ามีตัวอักษรหน้าตาคล้ายเลข (O I l S Z B E) ปนกับตัวเลข/เครื่องหมาย และแก้เป็นเลขแล้วอ่านเป็นตัวเลขทั้งก้อน
    คืนสตริงที่แก้แล้ว ไม่งั้น None (ถ้าแก้แล้วยังมีตัวอักษรอื่นเหลือ ถือว่าเป็นข้อความธรรมดา ไม่ใช่เลขที่อ่านผิด)."""
    v = _TAG.sub(" ", value or "").strip()
    if not v or not any(c in _LOOKALIKE_LETTERS for c in v) or not any(c.isdigit() for c in v):
        return None
    fixed = v.translate(_DIGITLIKE)
    return fixed if all(c.isdigit() or c in " -/.,:" for c in fixed) else None


def lookalike_digits(value: str) -> bool:
    return repair_digits(value) is not None


def _kind_of(key: str, kinds: dict[str, str]) -> str | None:
    """ชนิดของฟิลด์ที่ใช้ตัดสินรูปตัวเลข: tax_id | date | money (None = ไม่ใช่ฟิลด์ตัวเลข)."""
    if key.endswith("tax_id") or kinds.get(key) == "tax_id":
        return "tax_id"
    if key == "date" or kinds.get(key) == "date":
        return "date"
    if key in MONEY_KEYS or kinds.get(key) == "money":
        return "money"
    return None


def _matches(kind: str, repaired: str, value: Any) -> bool:
    """สตริงที่แก้แล้วเป็นค่าเดียวกับ ``value`` ของฟิลด์ (value = None: แค่ตรวจว่ามีรูปแบบของชนิดนั้นหรือไม่)."""
    if kind == "tax_id":
        d = normalize_tax_id(repaired)
        return d is not None and (value is None or d == value)
    if kind == "date":
        found = find_dates(repaired)
        return bool(found) and (value is None or value in found)
    m = AMOUNT_RE.fullmatch(repaired.replace(" ", ""))
    return m is not None and (value is None or Decimal(m.group().replace(",", "")) == Decimal(str(value)))


def lookalike_hints(text: str, flat: dict[str, Any], grounded: dict[str, bool | None], keys: Collection[str],
                    kinds: dict[str, str] | None = None) -> dict[str, str]:
    """คำใบ้ให้คนตรวจ: ฟิลด์ตัวเลข (เลขภาษี/วันที่/ยอดเงิน) ที่ **ไม่มีค่า** หรือ **ค่าไม่ปรากฏในข้อความ** ทั้งที่ข้อความมีโทเคนที่เป็นเลขอ่านเพี้ยน
    (ตัวอักษรปนเลข) ไม่เปลี่ยนระดับของฟิลด์ (ใส่เหตุผลอย่างเดียว) และไม่แก้ค่าให้เอง ระบบไม่รู้ว่าโทเคนนั้นเป็นของช่องไหนถ้าช่องไม่มีค่า
    ช่องที่มีค่าแต่ไม่ปรากฏในข้อความ จะบอกก็ต่อเมื่อโทเคนที่แก้แล้วเท่ากับค่านั้นพอดี"""
    kinds = kinds or {}
    cands = {(t, r) for t in tokens(text) if (r := repair_digits(t)) is not None}
    out: dict[str, str] = {}
    for key in keys:
        kind = _kind_of(key, kinds)
        if kind is None:
            continue
        has_value = key in flat
        if has_value and grounded.get(key) is not False:
            continue
        value = flat[key] if has_value else None
        hit = sorted(t for t, r in cands if _matches(kind, r, value))
        if hit:
            shown = ", ".join(f"'{t}'" for t in hit)
            out[key] = (f"ในข้อความ OCR มีตัวเลขที่อ่านเพี้ยนเป็นตัวอักษร {shown} (ตัวอักษรคล้ายเลข เช่น O→0 l→1 S→5) ตรวจเทียบกับภาพ"
                        if not has_value else f"ค่านี้ตรงกับ {shown} ในข้อความหลังแก้ตัวอักษรที่คล้ายเลขเป็นเลข ตรวจเทียบกับภาพ")
    return out


def lookalike_candidates(text: str) -> list[dict[str, Any]]:
    """โทเคนที่เป็นเลขอ่านเพี้ยน (ตัวอักษรปนเลข) พร้อมชนิดตัวเลขที่รูปแบบหลังแก้ตรง (tax_id / date / money) ว่างได้ = ไม่ตรงชนิดใดเลย (มักเป็นเลขที่เอกสารปนอักษรตามปกติ)."""
    out = []
    for t in dict.fromkeys(tokens(text)):
        if (r := repair_digits(t)) is not None:
            out.append({"token": t, "repaired": r.strip(), "kinds": [k for k in ("tax_id", "date", "money") if _matches(k, r, None)]})
    return out


def script_report(sections: list[dict[str, Any]]) -> dict[str, Any]:
    """สรุปไว้แสดงในหน้าเดโม: ความผิดปกติเชิงโครงสร้าง + โทเคนเลขอ่านเพี้ยน ต่อส่วน (``sections`` = [{id, text}] ข้อความของตัวอ่านหลัก)."""
    anomalies, lookalikes = [], []
    for s in sections:
        text = s.get("text") or ""
        anomalies += [{"section": s["id"], "kind": a.kind, "token": a.token} for a in scan(text)]
        lookalikes += [{"section": s["id"], **c} for c in lookalike_candidates(text)]
    return {"anomalies": anomalies, "lookalikes": lookalikes}
