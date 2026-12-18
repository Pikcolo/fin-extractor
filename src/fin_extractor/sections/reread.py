"""อ่านซ้ำท่อนที่เลขภาษีไม่ผ่าน checksum ด้วยภาพที่ปรับต่างออกไป (docs/20 งาน 4).

ตัวกระตุ้น = ท่อนมีเลข 13 หลักที่ checksum ไม่ผ่าน · ตัวแปรของภาพใช้เฉพาะขั้นที่โปรเจกต์มีอยู่แล้วและไม่มีตัวเลขใหม่:
``upscale`` (ไปที่ ``preprocessing.min_long_side``) · ``clahe`` (ค่าตั้งต้นของ ``enhance.clahe``)
รับค่าที่อ่านใหม่เมื่อ **ผ่าน checksum และทุกตัวแปรที่อ่านได้ค่าที่ผ่านต่างก็ได้ค่าเดียวกัน** ขัดกัน/ไม่ผ่าน = คงข้อความเดิม
ข้อจำกัดที่รู้: checksum สายเลขสุ่มผ่าน ≈10% และตรวจหลักที่ 3 ไม่ได้เลย (validation/tax_id.py) ผ่านจึงไม่ได้แปลว่าอ่านถูก
จึงเก็บข้อความเดิมและรายละเอียดไว้ใน ``reread`` ของท่อนเสมอ · ปิดเป็นค่าตั้งต้น และ **ยังไม่ได้วัดบนสแกนจริง** (ต้องรัน OCR บน GPU).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ..decision.normalize import thai_to_arabic_digits
from ..extraction.patterns import TAX_ID_RE
from ..preprocessing.enhance import clahe, upscale
from ..validation.tax_id import is_valid_thai_tax_id

VARIANTS = ("upscale", "clahe")
TRIGGER = "tax_id_checksum"


def reread_config(cfg: dict) -> dict | None:
    """``cfg["reread"]`` ที่เปิดใช้ (+ ``min_long_side``) · None = ปิด · ชื่อตัวแปรที่ไม่รู้จัก = ValueError."""
    rc = cfg.get("reread") or {}
    if not rc.get("enabled"):
        return None
    variants = list(rc.get("variants") or VARIANTS)
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        raise ValueError(f"reread.variants มีชื่อที่ไม่รู้จัก {unknown} เลือกจาก {VARIANTS}")
    return {"variants": variants, "min_long_side": cfg["preprocessing"]["min_long_side"]}


def _spans(text: str) -> list[tuple[int, int, str]]:
    """(เริ่ม, จบ, เลข 13 หลัก) ของแต่ละเลขภาษีในข้อความ (แปลงเลขไทยแล้ว ความยาวเท่าเดิม ตำแหน่งจึงใช้กับข้อความเดิมได้)."""
    norm = thai_to_arabic_digits(text)
    return [(m.start(), m.end(), "".join(c for c in m.group() if c.isdigit())) for m in TAX_ID_RE.finditer(norm)]


def tax_id_findings(text: str) -> list[dict[str, Any]]:
    """เลขภาษี 13 หลักทุกตัวในข้อความ + ผล checksum (ให้หน้าเดโมดูว่าท่อนไหนจะเข้าตัวกระตุ้น ไม่ OCR ซ้ำ)."""
    return [{"digits": d, "valid": is_valid_thai_tax_id(d)} for _, _, d in _spans(text)]


def _variant_image(name: str, img: np.ndarray, min_long_side: int) -> np.ndarray | None:
    if name == "upscale":
        out, scale = upscale(img, min_long_side)
        return None if scale == 1.0 else out
    return clahe(img)


def reread_tax_ids(text: str, img: np.ndarray, recognize: Callable[[np.ndarray], str], rc: dict) -> dict[str, Any] | None:
    """None = ไม่เข้าตัวกระตุ้น (ไม่เรียก recognize) · ไม่ใช่ = ``{"text": ข้อความ (แก้เฉพาะเลขที่รับ), "reread": รายละเอียด}``."""
    original = _spans(text)
    bad = [i for i, (_, _, d) in enumerate(original) if not is_valid_thai_tax_id(d)]
    if not bad:
        return None
    tried: list[str] = []
    errors: list[str] = []
    found: dict[int, dict[str, list[str]]] = {i: {} for i in bad}  # ตำแหน่งเลข → เลขที่ผ่าน → ตัวแปรที่อ่านได้
    for name in rc["variants"]:
        variant_img = _variant_image(name, img, rc["min_long_side"])
        if variant_img is None:
            continue
        tried.append(name)
        try:
            reread = _spans(recognize(variant_img))
        except Exception:  # noqa: BLE001 - ตัวแปรหนึ่งล้มต้องไม่ล้มท่อน (ความผิดพลาดของ context GPU จะโผล่ที่ท่อนถัดไปตามเดิม)
            errors.append(name)
            continue
        if len(reread) != len(original):  # จับคู่ตามลำดับได้ต่อเมื่อจำนวนเท่ากัน
            continue
        for i in bad:
            digits = reread[i][2]
            if is_valid_thai_tax_id(digits):
                found[i].setdefault(digits, []).append(name)
    new_text, changes = text, []
    for i in sorted(bad, reverse=True):  # แก้จากท้ายไปหน้า ตำแหน่งก่อนหน้าไม่เลื่อน
        if len(found[i]) != 1:
            continue
        (digits, names), = found[i].items()
        start, end, old = original[i]
        new_text = new_text[:start] + digits + new_text[end:]
        changes.append({"from": old, "to": digits, "variants": names})
    changes.reverse()
    info: dict[str, Any] = {"trigger": TRIGGER, "tried": tried, "accepted": bool(changes), "changes": changes}
    if errors:
        info["errors"] = errors
    return {"text": new_text, "reread": info}
