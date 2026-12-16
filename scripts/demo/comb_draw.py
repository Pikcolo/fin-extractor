"""ส่วนกลางของหน้าดูช่องกรอบเลขผู้เสียภาษี: หา + วาดภาพซ้อน + ตัดภาพรายช่อง จากภาพที่ normalize แล้ว (ใช้ร่วมกันระหว่าง
``comb_view_app.py`` กับขั้น "กรอบเลขภาษี" ของ ``ocr_demo_app.py``) CPU อย่างเดียว ไม่เรียก OCR และไม่แตะผลสกัด."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from fin_extractor.sections.regions import comb_contour as cc, comb_measure as cm  # noqa: E402

GROUP_BGR = [(200, 80, 0), (0, 160, 0), (0, 0, 220), (200, 0, 200), (0, 150, 220)]  # สีกลุ่ม 1..5 (BGR)
# ไม่มีตัวปรับ: ตัวหากรอบเลขคิดเกณฑ์จากภาพนั้นเอง (ดู comb_contour.py หัวไฟล์) · ``min_cells`` มาจาก config combs.min_cells ผู้เรียกส่งเข้ามา ไม่ใช่ตัวเลื่อน


def analyse(img: np.ndarray, min_cells: int | None = None) -> dict:
    combs = cc.find_combs(img, **({"min_cells": min_cells} if min_cells else {}))
    rects = cc.find_cells(img) if not combs else []
    rows = []
    comb = combs[0] if combs else None
    if comb:
        inset = int(np.ceil(cc.stroke_thickness(cc.ink_mask(img)))) + 1
        for i, (x0, y0, x1, y1) in enumerate(comb["cells"]):
            g = next(k for k, idx in enumerate(comb["groups"]) if i in idx)
            n = cm.count_text_components(img, (x0 + inset, y0 + inset, x1 - inset, y1 - inset))
            rows.append({"i": i + 1, "group": g + 1, "box": [x0, y0, x1, y1], "components": n, "digit": n > 0, "filled": i in comb["filled"]})
    return {"size": [img.shape[1], img.shape[0]], "found": bool(comb), "rects": rects, "cells": rows,
            "comb": None if not comb else {k: comb[k] for k in ("method", "close_k", "bbox", "sizes", "intra_gap", "group_gap", "width_ratio")}}


def overlay(img: np.ndarray, a: dict, full: bool = False) -> np.ndarray:
    img = img.copy()
    for x0, y0, x1, y1 in a["rects"]:
        cv2.rectangle(img, (x0, y0), (x1, y1), (150, 150, 150), 2)
    for c in a["cells"]:
        x0, y0, x1, y1 = c["box"]
        col = (128, 128, 128) if c["filled"] else GROUP_BGR[(c["group"] - 1) % 5]
        if c["digit"]:
            cv2.rectangle(img, (x0, y0), (x1, y1), col, 2)
        else:  # ช่องว่าง = เส้นประ
            for xx in range(x0, x1, 6):
                cv2.line(img, (xx, y0), (min(xx + 3, x1), y0), col, 2)
                cv2.line(img, (xx, y1), (min(xx + 3, x1), y1), col, 2)
            for yy in range(y0, y1, 6):
                cv2.line(img, (x0, yy), (x0, min(yy + 3, y1)), col, 2)
                cv2.line(img, (x1, yy), (x1, min(yy + 3, y1)), col, 2)
        cv2.putText(img, str(c["i"]), (x0 + 2, y0 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1, cv2.LINE_AA)
    if a["found"] and not full:
        x0, y0, x1, y1 = a["comb"]["bbox"]
        pad = 60  # ตัดรอบกรอบเลขให้ดูง่าย แล้วขยาย 2 เท่า
        sub = img[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]
        return cv2.resize(sub, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    return img


def crop(img: np.ndarray, a: dict, i: int) -> np.ndarray:
    x0, y0, x1, y1 = a["cells"][i - 1]["box"]
    pad = 6
    sub = img[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]
    return cv2.resize(sub, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)


def png(a: np.ndarray) -> bytes:
    return cv2.imencode(".png", a)[1].tobytes()
