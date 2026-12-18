"""คำตอบของ decision model → สัญญาณรายฟิลด์ ``model_check`` ของ decision engine (docs/22)

``agree``    มีคำถามของฟิลด์นั้นอย่างน้อยหนึ่งข้อที่โมเดลตอบตรงกับ ``expected`` (คำตอบที่ค่าของระบบบ่งชี้)
``disagree`` ทุกคำถามของฟิลด์นั้นตอบต่างจาก ``expected`` **และ** ทุกคำตอบเหมือนกันทุกลำดับตัวเลือก (``agreed``)
ไม่เข้าสองข้อ (คำตอบพลิกตามลำดับ / ไม่มี expected) = ไม่มีสัญญาณ (ไม่ใส่คีย์) ไม่มีเกณฑ์ความน่าจะเป็น: เทียบคำตอบสูงสุดกับ expected เท่านั้น
สัญญาณใช้ทำให้ confidence เข้มขึ้นได้อย่างเดียว (``decision/confidence.py``) ตรงกันไม่ได้ทำให้สูงขึ้น เพราะความน่าจะเป็นยังไม่ได้ calibrate
"""

from __future__ import annotations

from collections.abc import Iterable

from ..schema import ModelDecision


def model_checks(decisions: Iterable[ModelDecision]) -> dict[str, str]:
    by_key: dict[str, list[ModelDecision]] = {}
    for d in decisions:
        if d.expected is not None:
            by_key.setdefault(d.key, []).append(d)
    out: dict[str, str] = {}
    for key, ds in by_key.items():
        if any(d.answer == d.expected for d in ds):
            out[key] = "agree"
        elif all(d.agreed for d in ds):
            out[key] = "disagree"
    return out
