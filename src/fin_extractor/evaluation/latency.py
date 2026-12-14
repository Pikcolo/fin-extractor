"""สรุปเวลาประมวลผลต่อเอกสาร (วินาที): จำนวน ค่าเฉลี่ย p50 p95.

percentile แบบ nearest-rank: ค่าอันดับที่ ceil(p/100 * n) ของข้อมูลเรียงน้อย→มาก (ไม่สอดแทรกค่า จึงเป็นค่าที่วัดได้จริงเสมอ)
ไม่มีข้อมูล = None ทุกช่อง (ไม่ใช่ 0: ไม่ได้วัด ≠ เร็วเป็นศูนย์)
"""

from __future__ import annotations

import math
from collections.abc import Iterable


def _nearest_rank(sorted_values: list[float], p: float) -> float:
    return sorted_values[max(1, math.ceil(p / 100 * len(sorted_values))) - 1]


def latency_summary(seconds: Iterable[float]) -> dict:
    values = sorted(seconds)
    if any(v < 0 for v in values):
        raise ValueError("เวลาติดลบ: ข้อมูล latency ผิดปกติ")
    if not values:
        return {"n": 0, "mean": None, "p50": None, "p95": None}
    return {"n": len(values), "mean": sum(values) / len(values),
            "p50": _nearest_rank(values, 50), "p95": _nearest_rank(values, 95)}
