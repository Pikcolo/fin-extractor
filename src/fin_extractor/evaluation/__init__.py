"""วัดผลสำหรับรายงาน (เฟส 5): CER, latency, และรายงานรวม (field accuracy ใช้ของ groundtruth.py ไม่คำนวณซ้ำ)."""

from .cer import cer

__all__ = ["cer"]
