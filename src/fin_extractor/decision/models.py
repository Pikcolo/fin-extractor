"""อินพุตของ ``decide``: ผลสกัดหนึ่งหน้า + โปรไฟล์ + (ถ้ามี) ค่าจาก rules/LLM แยกกัน."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ..doctypes import Profile
from ..schema import FieldReview, InvoiceData, RejectedValue, ValidationCheck


@dataclass
class DecisionInput:
    profile: Profile
    data: InvoiceData
    checks: list[ValidationCheck]
    review: dict[str, FieldReview]
    status: str  # status เดิมของผล (ใช้เทียบ/ทำให้เข้มขึ้น ไม่ใช้ตัดสินค่า)
    candidates: dict[str, dict[str, Any]] = field(default_factory=dict)  # {คีย์: {"rules": ค่า, "llm": ค่า}} ว่าง = ไม่มีสองแหล่งแยกกัน (ใช้ review[*].independent แทน)
    rejected: list[RejectedValue] = field(default_factory=list)
    model_scores: dict[str, float] = field(default_factory=dict)  # {คีย์: คะแนน 0-1 ของ decision model} แสดงผลอย่างเดียว
    model_checks: dict[str, str] = field(default_factory=dict)  # {คีย์: agree|disagree} จาก decision model (shadow) ว่าง = ไม่มี/ปิด (docs/22)
    today: date = field(default_factory=date.today)  # ส่งเข้ามาเพื่อให้ decide เป็น pure function (เทสต์กำหนดวันได้)
