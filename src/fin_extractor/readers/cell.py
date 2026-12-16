"""ตัวอ่านภาพช่องเดียว (เลขหลักเดียวในกรอบเลข) สำหรับ ``extraction/comb_tax_id.read_comb``: ``reader(ภาพ) -> ข้อความ``

ใช้เฉพาะตัวอ่านบรรทัด (rec) ของ OpenThai2.1 OCR Text ข้ามตัวตรวจจับบรรทัด (ภาพช่องเดียวไม่ใช่บรรทัด) · ONNX บน **CPU เท่านั้น** (onnxruntime ไม่มี GPU)
ไม่แตะ Paddle/torch · อ่านทีละภาพ โหลดโมเดลตอนอ่านภาพแรก."""

from __future__ import annotations

from typing import Callable

import numpy as np

from .openthai_text import OpenThaiTextOCR


def cpu_cell_reader(cfg: dict) -> Callable[[np.ndarray], str]:
    """``cfg`` = ``load_config()`` เต็ม (ใช้คีย์ ``openthai-text``)."""
    engine = OpenThaiTextOCR(cfg["openthai-text"])

    def read(img: np.ndarray) -> str:
        if img.ndim == 2:
            img = np.stack([img] * 3, axis=-1)
        return engine._load().recognize([img])[0][0]

    return read
