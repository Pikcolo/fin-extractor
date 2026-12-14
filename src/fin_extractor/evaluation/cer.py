"""Character Error Rate = ระยะแก้ไข (แทน/แทรก/ลบ ตัวละ 1) ระดับตัวอักษร ÷ จำนวนตัวอักษรของเฉลย.

ทั้งสองข้างผ่าน ``normalize_thai`` (นิคหิต+า = สระอำ) และรวมช่องว่างติดกันเป็นช่องเดียว ก่อนนับ:
สองอย่างนี้เป็นความต่างของการสะกด/การเว้นวรรคของ OCR ไม่ใช่ตัวอักษรที่อ่านผิด
ค่ามากกว่า 1 ได้ (ตอบยาวกว่าเฉลยมาก) เฉลยว่างแต่ตอบมีตัวอักษร = ไม่นิยาม (ValueError) ไม่หารศูนย์เงียบ ๆ
"""

from __future__ import annotations

from ..readers.lines import normalize_thai


def _prepare(text: str) -> str:
    return " ".join(normalize_thai(text).split())


def _edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(reference: str, hypothesis: str) -> float:
    ref, hyp = _prepare(reference), _prepare(hypothesis)
    if not ref:
        if hyp:
            raise ValueError("เฉลยว่าง: CER ไม่นิยามเมื่อเฉลยไม่มีตัวอักษรแต่ผลอ่านมี")
        return 0.0
    return _edit_distance(ref, hyp) / len(ref)
