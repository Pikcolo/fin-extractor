"""Decision engine: ตัดสินค่ารายฟิลด์จากหลักฐานที่มีอยู่แล้ว (ไม่ OCR ใหม่ ไม่แตะภาพ ไม่เรียกโมเดล).

รับผลสกัดที่บันทึกไว้ (+ ค่าจาก rules/LLM แยกกันถ้ามี) แล้วให้ confidence high/medium/low รายฟิลด์ พร้อม signals เหตุผล
และ ``suggested_value`` เมื่อ check ข้ามฟิลด์บอกได้ว่าค่าควรเป็นอะไร **เป็นคำแนะนำอย่างเดียว**: ไม่เขียนทับ ``data``
ไม่ผ่อนระดับหลักฐานของ ``review`` (ทำให้เข้มขึ้นได้อย่างเดียว) ดู docs/16-decision-engine.md
"""

from .engine import decide
from .models import DecisionInput

__all__ = ["DecisionInput", "decide"]
