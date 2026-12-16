"""สัญญาณรายฟิลด์ที่อ่านจากผลสกัดที่บันทึกไว้ (``review[*].independent``) เมื่อไม่มีค่าจาก rules/LLM แยกกัน.

``review[*].independent.sources`` ต่อสัญญาณมาจากหลายที่ แยกเป็นสองกลุ่ม: rules/llm = สองผู้สกัดอ่านข้อความชุดเดียวกัน (→ ``rule_llm``)
ส่วน comb/secondary_reader/text = อ่านจากภาพอีกทางหนึ่ง (→ ``ocr_agree``) ตรงกันไม่ได้แปลว่าถูก แต่ขัดกันคือสัญญาณที่ชัด
"""

from __future__ import annotations

from ..schema import FieldReview

EXTRACTORS = {"rules", "llm"}


def _sources(review: FieldReview | None) -> set[str]:
    return set(review.independent.sources) if review is not None and review.independent is not None else set()


def ocr_signal(review: FieldReview | None) -> str:
    """agree / conflict / missing จากการอ่านอิสระที่ไม่ใช่ rules/LLM (กรอบเลข ตัวอ่านเสริม ข้อความอีกชุด)."""
    ind = review.independent if review is not None else None
    if ind is None or not (_sources(review) - EXTRACTORS):
        return "missing"
    return {"agree": "agree", "disagree": "conflict"}.get(ind.status, "missing")


def rule_llm_signal(review: FieldReview | None) -> str:
    """agree / conflict / single จากการเทียบ rules กับ LLM ที่ pipeline บันทึกไว้ (ไม่มีสองแหล่ง = single)."""
    ind = review.independent if review is not None else None
    if ind is None or not ({"rules", "llm"} <= _sources(review)):
        return "single"
    return {"agree": "agree", "disagree": "conflict"}.get(ind.status, "single")
