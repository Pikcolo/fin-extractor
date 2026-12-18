"""ตรวจ checksum เลขประจำตัวผู้เสียภาษี/เลขบัตรประชาชนไทย 13 หลัก.

หลักที่ 13 = (11 - (Σ d[i] * (13 - i), i=0..11) mod 11) mod 10
จับการแทนที่ผิดหลักเดียวได้ ~90.8% (วัดด้วยการนับ validation/stats.py::checksum_false_pass: ผ่านโดยไม่ถูกจับ 9.23%)
- หลักที่ 3 (index 2) น้ำหนัก 11 ≡ 0 mod 11 จึงตรวจไม่เจอเลย (ผ่าน 100%) · หลักที่ 13 (check digit) ที่ผิดไม่เคยผ่าน
- หลักอื่นผ่านโดยไม่ถูกจับ ≈1.8% ต่อหลัก · สายเลข 13 หลักสุ่มผ่าน ≈10%
ผ่าน checksum จึงไม่ได้แปลว่าอ่านถูก (โดยเฉพาะหลักที่ 3)
"""

from __future__ import annotations


def check_digit(first12) -> int:
    """หลักที่ 13 จาก 12 หลักแรก (ลำดับของ int หรือสตริงตัวเลข)."""
    total = sum(int(d) * (13 - i) for i, d in enumerate(first12))
    return (11 - total % 11) % 10


def is_valid_thai_tax_id(tax_id: str | None) -> bool:
    if not tax_id or len(tax_id) != 13 or not tax_id.isdigit():
        return False
    return check_digit(tax_id[:12]) == int(tax_id[12])
