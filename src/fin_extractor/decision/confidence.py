"""สัญญาณ → ระดับ confidence ของฟิลด์ และของทั้งใบ (v0: ไล่จากบนลงล่าง ข้อแรกที่เข้าเงื่อนไขคือผล ไม่มีน้ำหนักหรือ threshold).

low     ไม่มีค่า · ผลอ่านจากภาพขัดกัน · กฎรายฟิลด์ไม่ผ่าน · กฎข้ามฟิลด์ไม่ผ่าน · มีค่าที่แนะนำให้แก้ · rules/LLM ขัดกันและเลือกเองไม่ได้
        · ``review`` เดิมเป็น conflict/missing (ทำให้เข้มขึ้นได้อย่างเดียว: ฟิลด์ที่หลักฐานเดิมว่าขัดแย้งห้ามได้ high)
high    ไม่เข้าเงื่อนไข low และมีตัวยืนยัน: กฎข้ามฟิลด์ผ่านและใช้ฟิลด์นี้ (= verified ของชั้นหลักฐานเดิม) หรืออ่านอิสระจากภาพตรงกัน
        และ rules/LLM ไม่ขัดกัน
medium  ที่เหลือ เช่น ไม่มี check ใดยืนยัน (ข้อความ ชื่อ ที่อยู่ ส่วนใหญ่) หรือ rules/LLM ขัดกันแต่กฎรายฟิลด์ตัดสินได้

เหตุที่ high ไม่ได้มาจาก rules/LLM ตรงกันอย่างเดียว: สองตัวอ่านข้อความ OCR ชุดเดียวกัน พลาดพร้อมกันได้ (docs/08 §5 · validation/evidence.py)
logprob ไม่ใช้ในเวอร์ชันนี้ (ยังไม่เก็บ และยังไม่มีผลวัดให้ตั้งเกณฑ์: ห้ามเดา) ``signals.min_logprob`` จึงเป็น null
"""

from __future__ import annotations

from ..schema import Confidence, DecisionSignals

ORDER = {"low": 0, "medium": 1, "high": 2}


def _base_confidence(*, has_value: bool, signals: DecisionSignals, review_level: str | None, suggested: bool,
                     unresolved: bool, resolved_conflict: bool) -> tuple[Confidence, list[str]]:
    """(ระดับ, เหตุผลที่ทำให้ต่ำ ว่างถ้าไม่ต่ำ) ``unresolved`` = M1 เลือกระหว่างสองค่าไม่ได้ · ``resolved_conflict`` = M1 เลือกได้จากกฎรายฟิลด์."""
    why: list[str] = []
    if not has_value:
        why.append("ไม่มีค่า")
    if signals.ocr_agree == "conflict":
        why.append("การอ่านอิสระจากภาพขัดกับค่านี้")
    if signals.field_rules == "fail":
        why.append("ไม่ผ่านกฎรายฟิลด์: " + ", ".join(signals.rule_names))
    if signals.cross_rules == "fail":
        why.append("ไม่ผ่านกฎข้ามฟิลด์: " + ", ".join(signals.rule_names))
    if suggested:
        why.append("มีค่าที่น่าจะเป็นแนะนำ")
    if unresolved:
        why.append("rules กับ LLM ขัดกันและเลือกเองไม่ได้")
    if review_level in ("conflict", "missing"):
        why.append("หลักฐานเดิม (review) ระบุว่า" + ("ขัดแย้ง" if review_level == "conflict" else "ไม่พบค่า"))
    if why:
        return "low", why
    corroborated = signals.cross_rules == "pass" or signals.ocr_agree == "agree"
    if corroborated and not resolved_conflict and signals.rule_llm != "conflict":
        return "high", []
    return "medium", []


def field_confidence(*, has_value: bool, signals: DecisionSignals, review_level: str | None, suggested: bool,
                     unresolved: bool, resolved_conflict: bool) -> tuple[Confidence, list[str]]:
    """ระดับจากหลักฐานเดิม แล้ว decision model ตอบต่างจากค่าที่ระบบเลือก (``signals.model_check == "disagree"``) ลดลงหนึ่งขั้น (high→medium, medium→low)
    ตรงกันหรือไม่ได้ถามไม่เปลี่ยนอะไร: สัญญาณนี้ทำให้เข้มขึ้นได้อย่างเดียว ไม่ผ่อนระดับ ความน่าจะเป็นของโมเดลยังไม่ได้ calibrate (docs/22)"""
    level, why = _base_confidence(has_value=has_value, signals=signals, review_level=review_level, suggested=suggested,
                                  unresolved=unresolved, resolved_conflict=resolved_conflict)
    if signals.model_check == "disagree" and level != "low":
        level = "medium" if level == "high" else "low"
        why = [*why, "decision model ตอบต่างจากค่าที่ระบบเลือก (ทุกลำดับตัวเลือกตอบตรงกัน) ลดระดับลงหนึ่งขั้น"]
    return level, why


def lowest(levels: list[Confidence]) -> Confidence | None:
    return min(levels, key=ORDER.__getitem__) if levels else None
