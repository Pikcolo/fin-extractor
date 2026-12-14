"""M1: รวมค่าจาก rules กับ LLM ของฟิลด์เดียว (ใช้เมื่อมีค่าสองแหล่งแยกกัน เช่น อ่านจากโฟลเดอร์ rules/ + llm/ ของผลที่เก็บไว้).

| rules vs LLM (หลัง normalize) | ผล |
| ตรงกัน                         | agree ใช้ได้เลย |
| ต่างกัน แต่ผ่านกฎรายฟิลด์ข้างเดียว | conflict ที่ตัดสินได้: ค่าคือฝั่งที่ผ่าน (confidence ไม่เกิน medium) |
| ต่างกัน ผ่านทั้งคู่ / ไม่ผ่านทั้งคู่ | conflict ที่ตัดสินไม่ได้: ``value=None`` + ต้องให้คนดู (ไม่เดา) |
| มีแหล่งเดียว                    | single |
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .normalize import canonical, normalize
from .signals import rule_llm_signal


@dataclass(frozen=True)
class Merge:
    rule_llm: str  # agree | conflict | single
    resolved: bool = True  # False = สองแหล่งขัดกันและเลือกเองไม่ได้ → value=None
    value: Any = None  # ค่าที่ M1 เลือก (เมื่อ rule_llm=conflict และ resolved) ไม่มี = ใช้ค่าใน data
    reason: str = ""


def merge_candidates(kind: str, cand: dict[str, Any] | None, review, check: Callable[[Any], bool | None]) -> Merge:
    """``cand`` = {"rules": ค่า, "llm": ค่า} (ไม่มีฝั่งไหนก็ไม่ใส่คีย์) · ``check`` = กฎรายฟิลด์ของค่าหนึ่ง (True/False/None)
    ไม่มีค่าสองแหล่งให้เทียบ → ใช้ผลเทียบที่ pipeline บันทึกไว้ใน ``review[*].independent``."""
    have = {s: v for s, v in (cand or {}).items() if s in ("rules", "llm") and v not in (None, "")}
    if len(have) < 2:
        sig = rule_llm_signal(review)
        # รู้แค่ว่าขัดกัน ไม่รู้ว่าสองค่าคืออะไร จึงเลือกให้ไม่ได้
        return Merge(sig, resolved=sig != "conflict", reason="rules กับ LLM ได้ค่าไม่ตรงกัน (ไม่มีค่าของแต่ละฝั่งให้เทียบ)" if sig == "conflict" else "")
    norm = {s: normalize(kind, v) for s, v in have.items()}
    if norm["rules"] == norm["llm"]:
        return Merge("agree")
    ok = {s: check(v) for s, v in have.items()}
    show = f"rules={canonical(kind, have['rules'])} · LLM={canonical(kind, have['llm'])}"
    if ok["rules"] is True and ok["llm"] is False:
        return Merge("conflict", True, canonical(kind, have["rules"]), f"rules กับ LLM ได้ค่าต่างกัน ({show}) ค่าของ LLM ไม่ผ่านกฎรายฟิลด์")
    if ok["llm"] is True and ok["rules"] is False:
        return Merge("conflict", True, canonical(kind, have["llm"]), f"rules กับ LLM ได้ค่าต่างกัน ({show}) ค่าของ rules ไม่ผ่านกฎรายฟิลด์")
    return Merge("conflict", False, None, f"rules กับ LLM ได้ค่าต่างกัน ({show}) กฎรายฟิลด์ตัดสินไม่ได้ ไม่เดาค่า")
