"""หาช่องกรอบเลข (แถวช่องสี่เหลี่ยมเท่ากันกรอกตัวเลขทีละหลัก จำนวนกี่ช่อง/จัดกลุ่มแบบไหนก็ได้) ด้วย contour ทีละช่อง — ต้นแบบ ต่อจาก comb_measure.py

ขั้น: หน้า normalize → ink_mask → close ช่องโหว่เล็กของเส้นกล่อง → ``findContours(RETR_CCOMP)``
→ contour ด้านในของกรอบ (hole = ช่องว่างในกล่อง) ที่เป็นสี่เหลี่ยม = 1 ช่อง → จัดแถวตาม y → ช่องขนาดเท่ากัน (ความกว้าง+สูง) → เรียง x
→ ตัดแถวที่ช่องว่างกว้างเท่าช่อง (ไม่ใช่กรอบเลขเดียวกัน เช่น กล่องติ๊กห่าง ๆ) → ตรวจระยะห่างสม่ำเสมอ → แยกกลุ่มจากช่องว่างที่เห็นในภาพ (``groups``)

ไม่มีค่าที่ผู้ใช้ปรับและไม่ผูกกับจำนวนช่อง/รูปแบบกลุ่ม ทุกเกณฑ์วัดจากภาพนั้นเอง:
- ความหนาเส้น t (distance transform) = ความคลาดของตำแหน่งขอบหนึ่งขอบ → ขนาด/ตำแหน่งที่วัดจากสองขอบ (กว้าง สูง ระยะห่าง) เทียบกันที่ ``EDGE_TOL`` × t = 2t
- kernel close = ``close_k`` × t · ε ของ approxPolyDP = t px (เส้นขอบตรงเบี่ยงได้ไม่เกินความหนาเส้น) · ``min_fill`` ของช่อง = 1 − t(w+h)/(wh) (พื้นที่แถบหนา t ตามสองด้านของกล่อง = ที่เสียไปได้เมื่อภาพเอียง/มุมมน)
- ช่องว่างระหว่างช่องแบ่งเป็นสองกลุ่มที่ "ช่องว่างคั่นกลุ่ม" ห่างกว่า "ช่องว่างปกติ" เกิน 2t และแต่ละกลุ่มสม่ำเสมอ (ช่วงกว้างไม่เกิน max(2t, 3σ ทนทานจาก MAD)) = มีกลุ่มคั่น ไม่งั้นต้องสม่ำเสมอทั้งแถว
- หลายระดับ close + หลายวิธี (cells/boxes/union/template) แข่งกันด้วยความครบ: ช่องมากสุด → เติมน้อยสุด → ความกว้างต่างกันน้อยสุด (ไม่ใช่ลำดับที่เจอก่อน)
ค่าคงที่ที่เหลือ: ``MIN_CELLS`` (ที่มาที่ตัวแปร) · ``ROW_OVERLAP`` · ``ROBUST_K``"""

from __future__ import annotations

import cv2
import numpy as np

from .masks import ink_mask

PATTERN = (1, 4, 5, 2, 1)
# รูปแบบกลุ่มที่รู้จัก: ใช้ (1) ติดป้าย ``structure`` เมื่อกลุ่มที่ตรวจเจอตรงรูปแบบ ไม่งั้น "equal" (กลุ่มเดียว) / "unknown" และ (2) กู้กรอบเลขที่ช่องหาย/เส้นประ
# (``_template_combs``/fill) ซึ่งต้องรู้รูปแบบ ไม่ใช่เงื่อนไขของจำนวนช่อง: กรอบเลขที่ไม่ตรงรูปแบบใดก็หาเจอจากภาพตรง ๆ
# 1-4-5-2-1 = เลขประจำตัวผู้เสียภาษี 13 หลักบนแบบฟอร์มสรรพากร · เพิ่มรูปแบบของฟอร์มอื่นได้ที่ ``patterns`` ของ ``find_combs``
PATTERNS = (PATTERN,)
# จำนวนช่องขั้นต่ำของกรอบเลข (config ``combs.min_cells`` ส่งทับได้). ค่าที่เลือก = 8. วัดภาพ final 18 หน้า (ตรวจหาอย่างเดียว 2026-12-08): กรอบเลขจริงเล็กสุด 10 ช่อง (แถวว่าง 50 ทวิ ตรวจได้ 10 ใน 13) / 13 ช่อง (แถวกรอกเลข) ·
# หลังด่านรูปทรงทั้งหมด (ช่องขนาดเท่ากัน ≥ CELL_MIN_T×t ไม่กว้างกว่าสูง ระยะสม่ำเสมอ ไม่เป็นกริด) ตั้ง min_cells = 3 ก็ไม่เจอแถวผิดสักแถวใน 18 หน้า (จึงตัวเลขนี้ไม่ได้ถูกบังคับด้วยข้อมูล) ·
# ก่อนด่านรูปทรง แถวช่องเท่ากันที่ไม่ใช่กรอบเลขมากสุด 7 ช่อง (001308 กว้าง 22 px ห่าง 7 px) และ 8-9 ช่องในตาราง 001310/1306 (กว้าง ≥ 124 px) · เลือก 8 = เกินแถวผิดสูงสุด 7 เป็นขอบกันชนเส้นใต้/ตารางเล็กของเอกสารอื่น
# และต่ำกว่ากรอบเลขจริงเล็กสุด (10) · เปลี่ยนที่ config combs.min_cells ได้ (ฟอร์มที่มีกรอบเลขสั้นกว่านี้)
MIN_CELLS = 8
EDGE_TOL = 2.0  # เท่าของความหนาเส้น: ขนาด/ระยะที่วัดจากสองขอบ แต่ละขอบคลาดได้ ≈ หนึ่งความหนาเส้น (เหตุผลเชิงโครงสร้าง; บน 001307 t=3.82 px → 7.6 px ครอบความกว้างช่อง 33 px ที่แกว่ง ±5 px)
# ขนาดช่อง (กว้าง/สูง) ที่ถือว่าเท่ากัน = ต่างกันไม่เกิน 1 × t. วัดบนกรอบเลขจริง 001307/001321/001323 (t = 3.82 px): กว้าง 32-33 px สูง 38-41 px (ต่างกันไม่เกิน 3 px) ส่วนชิ้นเลข/ตัวอักษรที่เป็น hole เล็ก กว้าง 7-13 px
SIZE_TOL = 1.0
# ช่องเลขต้องกว้างและสูงอย่างน้อย CELL_MIN_T × t (เล็กกว่านี้ = hole ของตัวอักษร/ลายเส้น ไม่ใช่ช่องกรอกเลข). วัดบน 18 หน้า (t = 3.82 px): ช่องกรอบเลขจริงเล็กสุด 32 px = 8.4 t · hole ที่ไม่ใช่กรอบเลขใหญ่สุดที่ยังขนาดเท่ากันเป็นแถว
# = 22 px = 5.8 t (001308) และ ≤ 13 px = 3.4 t (ชิ้นเลข/ตัวอักษร) จึงเลือก 6 (ระหว่าง 5.8 กับ 8.4 · ค่านี้เทียบเป็นเท่าของความหนาเส้น จึงใช้กับภาพความละเอียดอื่นหลัง normalize)
CELL_MIN_T = 6.0
ROW_OVERLAP = 0.5  # ช่องแถวเดียวกัน: ศูนย์กลาง y ห่างไม่เกินครึ่งความสูง (คาบเกี่ยวกันเกินครึ่ง ใช้ได้กับภาพเอียงเล็กน้อย)
ROBUST_K = 3 * 1.4826  # 3σ ทนทาน: MAD × 1.4826 ≈ σ ของข้อมูลปกติ × 3 (ธรรมเนียมตัดค่าผิดปกติ)
# ภาพบรรทัดของทั้งกรอบเลข (row_image): ขอบบน/ล่างของแถบเลข (ROW_MARGIN) และช่องคั่นระหว่างช่อง (ROW_GAP) เป็นเท่าของความหนาเส้น t
# วัดบน 001307 / 001323 ด้วยตัวอ่าน OpenThai rec (CPU) กริด margin {0, .5, 1, 2, 4} × gap {0, .5, 1, 2} = 20 แบบ: ทุกแบบอ่านได้เลข 13 หลักตรงกันและผ่าน checksum
# (001307 = 3900300247091, 001323 = 1909802996432) เห็นแต่ว่าก่อนเก็บเฉพาะชิ้นเลข (ภาพที่ยังมีเส้นประคั่น) อ่านตกเป็น 'l'/'o'/',' ปนในทุกแบบ จึงเลือกกลางที่ราบ 1.0 / 1.0
ROW_MARGIN = 1.0
ROW_GAP = 1.0
Cell = tuple[int, int, int, int]  # x0, y0, x1, y1


def stroke_thickness(ink: np.ndarray) -> float:
    """ความหนาเส้นโดยประมาณ = 2 × มัธยฐานของค่า distance transform บนจุดสันกลางเส้น (จุดที่เป็นค่าสูงสุดเฉพาะที่ในหน้าต่าง 3x3)."""
    dt = cv2.distanceTransform(ink, cv2.DIST_L2, 3)
    ridge = (dt == cv2.dilate(dt, np.ones((3, 3), np.uint8))) & (dt > 0)
    return float(2 * np.median(dt[ridge])) if ridge.any() else 1.0


def _mad(v) -> float:
    a = np.asarray(v, float)
    return float(np.median(np.abs(a - np.median(a)))) if len(a) else 0.0


def _spread_ok(v, t: float) -> bool:
    """ค่าชุดนี้สม่ำเสมอ: ทุกค่าห่างมัธยฐานไม่เกิน max(2t, 3σ ทนทาน ของชุดเอง)."""
    if len(v) < 2:
        return True
    m = float(np.median(v))
    return max(abs(x - m) for x in v) <= max(EDGE_TOL * t, ROBUST_K * _mad(v))


def find_cells(img: np.ndarray, *, close_k: float = 1.0, eps_frac: float | None = None, min_fill: float | None = None,
               max_cell_frac: float = 0.5) -> list[Cell]:
    """ช่องสี่เหลี่ยมทุกช่องที่ล้อมด้วยหมึก: hole ของ CCOMP ที่ approxPolyDP ได้ 4 จุดและเต็มกล่อง bbox.

    close_k × ความหนาเส้น = ขนาด kernel close (อุดช่องโหว่เส้นขาด) · max_cell_frac = ช่องหรือกล่องกลุ่มกว้าง/สูงไม่เกินสัดส่วนนี้ของหน้า (ตัดกรอบหน้า/ตารางใหญ่)
    ε ของ approxPolyDP = t px และ min_fill = 1 − t(w+h)/(wh) คิดเองจากความหนาเส้น t ของภาพ (ดูหัวไฟล์) · ``eps_frac``/``min_fill`` ใส่เองได้ (ทดสอบ/เทียบ) ไม่ใช้ในเดโม."""
    ink = ink_mask(img)
    t = stroke_thickness(ink)
    k = int(round(close_k * t)) | 1
    closed = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))) if close_k > 0 else ink
    cnts, hier = cv2.findContours(closed, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hier is None:
        return []
    H, W = ink.shape
    out: list[Cell] = []
    for c, h in zip(cnts, hier[0]):
        if h[3] < 0:  # ไม่ใช่ hole
            continue
        x, y, w, hh = cv2.boundingRect(c)
        if w < 3 or hh < 3 or w > max_cell_frac * W or hh > max_cell_frac * H:
            continue
        eps = eps_frac * cv2.arcLength(c, True) if eps_frac is not None else t
        approx = cv2.approxPolyDP(c, eps, True)
        need = min_fill if min_fill is not None else max(0.0, 1 - t * (w + hh) / (w * hh))
        if len(approx) != 4 or cv2.contourArea(c) < need * w * hh:
            continue
        out.append((x, y, x + w, y + hh))
    return out


def _rows(cells: list[Cell]) -> list[list[Cell]]:
    """จัดแถวตามศูนย์กลาง y: ห่างมัธยฐานของแถวไม่เกิน ``ROW_OVERLAP`` × ความสูงมัธยฐาน (ขนาดแยกทีหลังใน ``_size_clusters``)."""
    rows: list[list[Cell]] = []
    for c in sorted(cells, key=lambda c: ((c[1] + c[3]) / 2, c[0])):
        cy = (c[1] + c[3]) / 2
        for r in rows:
            if abs(cy - float(np.median([(b[1] + b[3]) / 2 for b in r]))) <= ROW_OVERLAP * float(np.median([b[3] - b[1] for b in r])):
                r.append(c)
                break
        else:
            rows.append([c])
    return [sorted(r) for r in rows]


def _size_clusters(row: list[Cell], tol: float, by_width: bool = True) -> list[list[Cell]]:
    """แยกช่องในแถวเป็นกลุ่มขนาดเท่ากัน: เชื่อมช่องที่ความสูง (และกว้าง) ต่างกันไม่เกิน tol (single-linkage) · กลุ่มละ ≥ 2 ช่อง เรียง x."""
    n = len(row)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            a, b = row[i], row[j]
            if abs((a[3] - a[1]) - (b[3] - b[1])) <= tol and (not by_width or abs((a[2] - a[0]) - (b[2] - b[0])) <= tol):
                parent[find(i)] = find(j)
    groups: dict[int, list[Cell]] = {}
    for i, c in enumerate(row):
        groups.setdefault(find(i), []).append(c)
    return [sorted(g) for g in groups.values() if len(g) >= 2]


def _gap_cuts(gaps: list[float], t: float) -> list[bool] | None:
    """ช่องว่างระหว่างช่องแต่ละที่เป็นรอยคั่นกลุ่มหรือไม่ (จากภาพแถวนั้นเอง) · None = ระยะห่างไม่สม่ำเสมอ (ไม่ใช่กรอบเลข).
    หารอยแยกใหญ่สุดของช่องว่างที่เรียงแล้ว: ถ้าห่างกว่า 2t และสองฝั่งสม่ำเสมอเอง = ฝั่งบนคือช่องว่างคั่นกลุ่ม · ไม่มีรอยแยก = ต้องสม่ำเสมอทั้งแถว (ไม่แบ่งกลุ่ม)."""
    if not gaps:
        return []
    g = sorted(gaps)
    if len(g) > 1:
        i = max(range(len(g) - 1), key=lambda k: g[k + 1] - g[k])
        if g[i + 1] - g[i] > EDGE_TOL * t and _spread_ok(g[:i + 1], t) and _spread_ok(g[i + 1:], t):
            cut = (g[i] + g[i + 1]) / 2
            return [x > cut for x in gaps]
    return [False] * len(gaps) if _spread_ok(g, t) else None


def _dedupe(cells: list[Cell]) -> list[Cell]:
    """ตัดช่องซ้ำ (กรอบซ้อนสองชั้นให้ hole ซ้อนกัน): เก็บช่องที่ไม่ถูกช่องอื่นครอบอยู่ทั้งกล่อง (เก็บอันนอกสุดไม่ได้ จึงเก็บอันในสุด)."""
    keep = []
    for c in cells:
        if not any(o != c and c[0] <= o[0] and c[1] <= o[1] and o[2] <= c[2] and o[3] <= c[3] for o in cells):
            keep.append(c)
    return keep


def _result(seg: list[Cell], idx: list[list[int]], method: str, ck: float, ws: list[int], intra: list[float], inter: list[float]) -> dict:
    return {"cells": seg, "groups": idx, "sizes": [len(g) for g in idx], "method": method, "close_k": ck,
            "bbox": (min(c[0] for c in seg), min(c[1] for c in seg), max(c[2] for c in seg), max(c[3] for c in seg)),
            "widths": ws, "intra_gap": float(np.median(intra)) if intra else 0.0, "group_gap": float(np.median(inter)) if inter else 0.0,
            "width_ratio": round(max(ws) / min(ws), 3)}


def _fill_gaps(row: list[Cell]) -> list[tuple[list[Cell], set[Cell]]]:
    """เติมช่องที่ contour หาไม่เจอ: ช่องว่างระหว่างช่องติดกันที่กว้างพอใส่ช่องได้ (g ≥ ความกว้างช่องมัธยฐาน wm) → k = round((g − dash) / wm) ช่อง
    โดย dash = มัธยฐานของช่องว่างที่แคบกว่า wm แต่กว้างกว่าช่องว่างปกติ (ขีดคั่นกลุ่ม) ถ้าไม่มีให้ใช้ 0 · ช่องที่เติมกว้าง wm สูงเท่าเพื่อนบ้าน
    วางชิดซ้ายหรือชิดขวาของช่องว่าง (ไม่รู้ว่าขีดคั่นอยู่ฝั่งไหน จึงคืนทุกแบบ ≤ 2^4 แบบ ผู้เรียกเลือกแบบที่ตรง pattern) ระยะระหว่างช่องที่เติม = ช่องว่างมัธยฐาน
    คืน list ของ (แถวใหม่, เซตช่องที่เติม) — ซ่อมแบบฮิวริสติก ผู้เรียกต้องแสดงว่าเป็นช่องที่เติม."""
    if len(row) < 2:
        return [(row, set())]
    wm = float(np.median([c[2] - c[0] for c in row]))
    gaps = [b[0] - a[2] for a, b in zip(row, row[1:])]
    small = float(np.median(gaps))
    dashes = [g for g in gaps if small + 1 < g < wm]
    dash = float(np.median(dashes)) if dashes else 0.0
    holes = [(i, int(round((g - dash) / wm))) for i, g in enumerate(gaps) if g >= wm]
    holes = [(i, k) for i, k in holes if k > 0][:4]
    variants = []
    for mask in range(2 ** len(holes)):
        side = {i: (mask >> n) & 1 for n, (i, _k) in enumerate(holes)}  # 0 = ชิดซ้าย 1 = ชิดขวา
        ks = dict(holes)
        out, filled = [row[0]], set()
        for i, (a, b) in enumerate(zip(row, row[1:])):
            for j in range(ks.get(i, 0)):
                step = wm + small
                x0 = a[2] + j * step if side[i] == 0 else b[0] - (ks[i] - j) * step + small
                c = (int(round(x0)), a[1], int(round(x0 + wm)), a[3])
                out.append(c)
                filled.add(c)
            out.append(b)
        variants.append((out, filled))
    return variants


def _label(sizes: list[int], patterns) -> str:
    """ป้ายโครงสร้างกลุ่ม (ไม่ใช่เงื่อนไข): ตรงรูปแบบที่รู้จัก = ชื่อรูปแบบ เช่น "1-4-5-2-1" · กลุ่มเดียว (ไม่มีขีดคั่น) = "equal" · แยกกลุ่มได้แต่ไม่ตรงรูปแบบใด = "unknown"."""
    for p in patterns:
        if tuple(sizes) == tuple(p):
            return "-".join(map(str, p))
    return "equal" if len(sizes) == 1 else "unknown"


def _stacked(run: list[Cell], allcells: list[Cell], t: float) -> bool:
    """แถวนี้เป็นตารางกริด: ≥ ครึ่งของช่องมีช่องอื่นขอบซ้ายขวาตรงกัน (± 2t) ต่อขอบบน/ล่างติดกัน (ห่าง ≤ 2t = ใช้เส้นร่วม) · กรอบเลขสองแถวที่วางห่างกันไม่ติดกัน."""
    tol = EDGE_TOL * t
    n = sum(any(o != c and abs(o[0] - c[0]) <= tol and abs(o[2] - c[2]) <= tol and (abs(o[1] - c[3]) <= tol or abs(c[1] - o[3]) <= tol) for o in allcells)
            for c in run)
    return 2 * n >= len(run)


def _combs_from_row(sub: list[Cell], t: float, min_cells: int, allcells: list[Cell], patterns, method: str, ck: float,
                    filled: set | frozenset = frozenset(), known_only: bool = False) -> list[dict]:
    """กรอบเลขที่อ่านได้จากช่องขนาดเท่ากันที่เรียง x แล้ว (หลายกรอบเลขได้ถ้ามีช่องว่างกว้างเท่าช่องคั่น) ·
    ``known_only`` = รับเฉพาะกรอบเลขที่กลุ่มตรงรูปแบบใน patterns (การเติมช่องเดาตำแหน่งขีดคั่นจากรูปแบบ)."""
    wm = float(np.median([c[2] - c[0] for c in sub]))
    hm = float(np.median([c[3] - c[1] for c in sub]))
    if wm > hm + t:  # ช่องกรอกเลขสูงเท่าหรือสูงกว่ากว้าง: ช่องกว้างกว่าสูง = ช่องตาราง/หัวคอลัมน์ ไม่ใช่ช่องเลข
        return []
    runs: list[list[Cell]] = [[sub[0]]]
    for a, b in zip(sub, sub[1:]):
        if b[0] - a[2] >= wm:  # ช่องว่างใหญ่พอใส่ช่องได้อีกช่อง = ไม่ใช่กรอบเลขเดียวกัน (กล่องติ๊ก/กรอบเลขอื่นข้างกัน) ที่ช่องหายไปจริงให้ template/fill กู้ผ่านรูปแบบ
            runs.append([])
        runs[-1].append(b)
    out = []
    for run in runs:
        if len(run) < min_cells:
            continue
        gaps = [b[0] - a[2] for a, b in zip(run, run[1:])]
        cuts = _gap_cuts(gaps, t)
        if cuts is None or _stacked(run, allcells, t):
            continue
        idx, k = [[0]], 1
        for cut in cuts:
            if cut:
                idx.append([])
            idx[-1].append(k)
            k += 1
        sizes = [len(g) for g in idx]
        label = _label(sizes, patterns)
        if known_only and label in ("equal", "unknown"):
            continue
        bounds = {g[-1] for g in idx[:-1]}
        res = _result(run, idx, method, ck, [c[2] - c[0] for c in run], [g for i, g in enumerate(gaps) if i not in bounds],
                      [g for i, g in enumerate(gaps) if i in bounds])
        res["filled"] = [i for i, c in enumerate(run) if c in filled]
        res["structure"] = label
        out.append(res)
    return out


def _match_cells(cells: list[Cell], t: float, min_cells: int, patterns, method: str, ck: float, fill: bool = False) -> list[dict]:
    """กรอบเลขเส้นคั่นทึบ: ช่องเดี่ยวขนาดเท่ากันติดกันในแถว (ไม่รู้จำนวน/กลุ่มล่วงหน้า) · ``fill`` = เติมช่องที่ contour หาไม่เจอ (ยอมรับเฉพาะรูปแบบที่รู้จัก)."""
    out: list[dict] = []
    for row in _rows(cells):
        for variant, filled in (_fill_gaps(row) if fill else [(row, set())]):
            for sub in (_size_clusters(variant, SIZE_TOL * t) if not fill else [variant]):
                out += _combs_from_row(sorted(sub), t, min_cells, cells, patterns, method, ck, filled, known_only=fill)
    return out


def _match_boxes(rects: list[Cell], t: float, min_cells: int, patterns, ck: float) -> list[dict]:
    """กรอบเลขที่เส้นคั่นในกลุ่มเป็นเส้นประ (contour ได้กล่องกลุ่ม ไม่ใช่ช่อง): กล่องสูงเท่ากันติดกันในแถว กว้าง w_i ≈ n_i·p + t'
    (p = ความกว้างต่อช่อง ตั้งต้นจากกล่องแคบสุด = 1 ช่อง; n_i = round((w_i − t')/p) แล้ว least squares ปรับ p, t') ผิดจากเส้นไม่เกิน 2t
    ช่องว่างระหว่างกล่อง (ขีดสั้น) ต้องเป็นบวกและน้อยกว่า p · แบ่งแต่ละกล่องเป็น n_i ช่องกว้างเท่ากัน (ยังไม่หาเส้นประจริง) ·
    ข้อจำกัด: ถ้ากลุ่มที่เล็กสุดมี ≥ 2 ช่อง จะประมาณ p เป็นทวีคูณ (นับช่องน้อยเกิน) · ต้องมีกล่อง ≥ 2 ช่อง (ไม่งั้นเป็นกรอบเลขทึบ ``_match_cells``) และกล่อง 1 ช่องอย่างน้อยสองกล่อง (หลักยึดของ p: กันกล่องข้อความ/ตารางที่กว้างเป็นทวีคูณโดยบังเอิญ) ช่องว่างระหว่างกล่องสม่ำเสมอ.
    กรอบเลขเส้นประที่ไม่มีกลุ่ม 1 ช่องสองกลุ่ม (เช่น 3-3-4) ใช้ได้ทางเดียวคือรู้รูปแบบ (``_match_boxes_known``)."""
    out: list[dict] = []
    for row in _rows(rects):
        for sub in _size_clusters(row, SIZE_TOL * t, by_width=False):
            sub = sorted(sub)
            p0 = float(min(c[2] - c[0] for c in sub)) - t
            if p0 <= 0:
                continue
            runs: list[list[Cell]] = [[sub[0]]]
            for a, b in zip(sub, sub[1:]):
                if not 0 < b[0] - a[2] < p0:
                    runs.append([])
                runs[-1].append(b)
            for seg in runs:
                if len(seg) < 2:
                    continue
                ws = np.array([c[2] - c[0] for c in seg], float)
                n = np.maximum(1, np.round((ws - t) / p0)).astype(int)
                if n.max() < 2 or n.sum() < min_cells or (n == 1).sum() < 2 or not _spread_ok([b[0] - a[2] for a, b in zip(seg, seg[1:])], t):
                    continue
                A = np.stack([n, np.ones(len(n))], axis=1).astype(float)
                (p, tt), *_ = np.linalg.lstsq(A, ws, rcond=None)
                if p <= 0 or np.abs(A @ np.array([p, tt]) - ws).max() > EDGE_TOL * t or p > seg[0][3] - seg[0][1] + t:
                    continue
                cells, idx = [], []
                for (x0, y0, x1, y1), k in zip(seg, n):
                    idx.append(list(range(len(cells), len(cells) + int(k))))
                    xs = np.linspace(x0, x1, int(k) + 1)
                    cells += [(int(round(a)), y0, int(round(b)), y1) for a, b in zip(xs, xs[1:])]
                gaps = [b[0] - a[2] for a, b in zip(seg, seg[1:])]
                res = _result(cells, idx, "boxes", ck, [c[2] - c[0] for c in cells], [], gaps)
                res["filled"], res["structure"] = [], _label([len(g) for g in idx], patterns)
                out.append(res)
    return out


def _match_boxes_known(rects: list[Cell], t: float, patterns, ck: float) -> list[dict]:
    """กรอบเลขเส้นประที่รู้รูปแบบกลุ่ม (``patterns``): กล่องติดกัน len(pattern) กล่อง กว้าง w_i ≈ n_i·p + t' (least squares หา p, t') ผิดไม่เกิน 2t
    ช่องว่างระหว่างกล่อง (ขีดสั้น) ต้องเป็นบวกและน้อยกว่า p · แบ่งแต่ละกล่องเป็น n_i ช่องกว้างเท่ากัน."""
    out: list[dict] = []
    for pattern in patterns:
        m = len(pattern)
        A = np.array([[n, 1.0] for n in pattern])
        for row in _rows(rects):
            for sub in _size_clusters(row, SIZE_TOL * t, by_width=False):
                s = 0
                while s <= len(sub) - m:
                    seg = sub[s:s + m]
                    ws = np.array([c[2] - c[0] for c in seg], float)
                    (p, tt), *_ = np.linalg.lstsq(A, ws, rcond=None)
                    gaps = [b[0] - a[2] for a, b in zip(seg, seg[1:])]
                    if p <= 0 or np.abs(A @ np.array([p, tt]) - ws).max() > EDGE_TOL * t or min(gaps) <= 0 or max(gaps) >= p:
                        s += 1
                        continue
                    cells, idx = [], []
                    for (x0, y0, x1, y1), n in zip(seg, pattern):
                        idx.append(list(range(len(cells), len(cells) + n)))
                        xs = np.linspace(x0, x1, n + 1)
                        cells += [(int(round(a)), y0, int(round(b)), y1) for a, b in zip(xs, xs[1:])]
                    out.append({**_result(cells, idx, "boxes", ck, [c[2] - c[0] for c in cells], [], gaps), "filled": [], "structure": "-".join(map(str, pattern))})
                    s += m
    return out


def _template_combs(cells: list[Cell], t: float, patterns, ck: float) -> list[dict]:
    """กรอบเลขที่ช่องหายไปมากจนจับคู่ตรง ๆ ไม่ได้ (เลขชนกรอบทำให้ hole ไม่ปิด เช่น กรอบเลขผู้หักของ 001307 หายท้ายกรอบเลข): ทำนายตำแหน่งทุกช่องจากรูปแบบที่รู้จัก
    แล้วเทียบกับช่องที่หาเจอ (ต้องมี ``patterns``). ในแถวหนึ่ง: wm = ความกว้างช่องมัธยฐาน · ช่องว่างในกลุ่ม = มัธยฐานช่องว่างที่แคบกว่า wm · ขีดคั่นกลุ่ม = มัธยฐานของช่องว่างระหว่าง
    (ช่องว่างในกลุ่ม, wm) ไม่มี = ไม่ทำนาย · ลองสมมติว่าช่องที่หาเจอแต่ละช่องคือช่องลำดับ k ของรูปแบบ แล้วนับช่องอื่นที่ตรงตำแหน่งทำนาย (ผิดไม่เกิน t = ``SIZE_TOL``: ตำแหน่งขอบซ้ายของช่องเดียวกันบนกรอบเลขจริงต่างจากที่ทำนายไม่เกินราว 3 px ที่ t = 3.82; ถ้าหลวมกว่านี้ ขีดคั่น 10-14 px ไม่ถูกจับผิด)
    รับเมื่อช่องที่ตรง **เกินครึ่งหนึ่งของกรอบเลข** (ข้างมาก: ข้อกำหนดขั้นต่ำให้ตำแหน่งที่ทำนายเชื่อได้ ไม่ใช่ค่าที่ปรับจากข้อมูล) และไม่มีช่องที่หาเจอในช่วงกรอบเลขที่ไม่ตรงตำแหน่งทำนาย
    ช่องที่เหลือทำนายเติม (y ยืมจากช่องที่หาเจอใกล้สุด เพราะภาพสแกนเอียง) แล้วถือเป็น ``filled`` · ช่องที่ใช้แล้วไม่ถูกใช้ซ้ำ จึงได้หลายกรอบเลขในแถวเดียว (กรอบเลขซ้ายและขวา).
    ผลต้องผ่านการอ่าน + checksum อีกชั้น จึงไม่ใช่หลักฐานเดี่ยว."""
    out: list[dict] = []
    tol = SIZE_TOL * t
    for row in _rows(cells):
        for sub in _size_clusters(row, SIZE_TOL * t):
            for pattern in patterns:
                left = sorted(sub)
                n = sum(pattern)
                while len(left) > n // 2:
                    wm = float(np.median([c[2] - c[0] for c in left]))
                    gaps = [b[0] - a[2] for a, b in zip(left, left[1:])]
                    small = float(np.median([g for g in gaps if g < wm])) if any(g < wm for g in gaps) else 0.0
                    dashes = [g for g in gaps if small + 1 < g < wm]
                    if not dashes:
                        break
                    dash = float(np.median(dashes))
                    grp = [gi for gi, size in enumerate(pattern) for _ in range(size)]
                    pos = [m * (wm + small) + grp[m] * (dash - small) for m in range(n)]
                    best = None
                    for j, c in enumerate(left):
                        for k in range(n):
                            pred = [c[0] + pos[m] - pos[k] for m in range(n)]
                            hit = {}
                            for i, o in enumerate(left):
                                m = next((m for m in range(n) if abs(o[0] - pred[m]) <= tol), None)
                                if m is not None and m not in hit.values():
                                    hit[i] = m
                            lo, hi = pred[0] - tol, pred[-1] + wm + tol
                            stray = any(lo <= o[0] <= hi and i not in hit for i, o in enumerate(left))
                            if len(hit) > n // 2 and not stray and (best is None or len(hit) > len(best[0])):
                                best = (hit, pred)
                    if best is None:
                        break
                    hit, pred = best
                    found = {m: left[i] for i, m in hit.items()}
                    seg: list[Cell] = []
                    have = sorted(found)
                    for m in range(n):
                        if m in found:
                            seg.append(found[m])
                            continue
                        lo = max((q for q in have if q < m), default=None)
                        hi = min((q for q in have if q > m), default=None)
                        if lo is not None and hi is not None:  # อยู่ระหว่างช่องที่หาเจอสองข้าง: แบ่งตามสัดส่วนตำแหน่งในแบบ (x, y) ได้ตรงกล่องจริงแม้ภาพเอียง
                            f = (pos[m] - pos[lo]) / (pos[hi] - pos[lo])
                            a, b = found[lo], found[hi]
                            x = a[0] + f * (b[0] - a[0])
                            y0, y1 = a[1] + f * (b[1] - a[1]), a[3] + f * (b[3] - a[3])
                            seg.append((int(round(x)), int(round(y0)), int(round(x + wm)), int(round(y1))))
                        else:  # ต้น/ท้ายกรอบเลข: ต่อจากช่องที่หาเจอใกล้สุดด้วยระยะในแบบที่วัดจากช่องจริง
                            near = min(found.values(), key=lambda o: abs(o[0] - pred[m]))
                            seg.append((int(round(pred[m])), near[1], int(round(pred[m] + wm)), near[3]))
                    idx, k = [], 0
                    for size in pattern:
                        idx.append(list(range(k, k + size)))
                        k += size
                    ws = [c[2] - c[0] for c in seg]
                    bounds = {i[-1] for i in idx[:-1]}
                    g2 = [b[0] - a[2] for a, b in zip(seg, seg[1:])]
                    res = _result(seg, idx, "template", ck, ws, [g for i, g in enumerate(g2) if i not in bounds], [g for i, g in enumerate(g2) if i in bounds])
                    res["filled"] = [m for m in range(n) if m not in found]
                    res["structure"] = "-".join(map(str, pattern))
                    out.append(res)
                    used = set(hit)
                    left = [o for i, o in enumerate(left) if i not in used]
    return out


def _union(cells_by_scale: list[list[Cell]]) -> list[Cell]:
    """รวมช่องจากหลายระดับ close: ช่องที่ศูนย์กลางห่างกันน้อยกว่าครึ่งความกว้างช่อง = ช่องเดียวกัน (เก็บอันจากระดับก่อน)."""
    out: list[Cell] = []
    for cells in cells_by_scale:
        for c in cells:
            if not any(abs((c[0] + c[2]) - (o[0] + o[2])) / 2 < 0.5 * (c[2] - c[0]) and abs((c[1] + c[3]) - (o[1] + o[3])) / 2 < 0.5 * (c[3] - c[1])
                       for o in out):
                out.append(c)
    return out


def _overlap(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _score(c: dict) -> tuple:
    """ความครบของกรอบเลขที่พบ (ใหญ่กว่าดีกว่า): ช่องมากสุด → เติมน้อยสุด → ความกว้างช่องต่างกันน้อยสุด (width_ratio)."""
    return (len(c["cells"]), -len(c["filled"]), -c["width_ratio"])


_OBSOLETE = ("size_tol", "width_tol", "gap_ratio", "row_tol_frac")  # ตัวปรับเดิม: ตอนนี้คิดจากภาพเอง ยอมรับแล้วไม่ใช้ (ผู้เรียกเก่ายังเรียกได้)


def find_combs(img: np.ndarray, *, patterns: tuple[tuple[int, ...], ...] = PATTERNS, min_cells: int | None = None,
               close_ks: tuple[float, ...] = (1.0, 0.5, 0.0, 2.0), **cell_params) -> list[dict]:
    """กรอบเลขช่องตัวเลขทุกกรอบเลขในหน้า เรียงบนลงล่าง (ที่ y บนสุดของกรอบ) · หน้าที่มี 50 ทวิจะได้กรอบเลขผู้หักก่อนแล้วกรอบเลขผู้ถูกหัก (กรอบเลขล่างอาจว่าง)
    กรอบเลข = แถวช่องสี่เหลี่ยมขนาดเท่ากัน ระยะห่างสม่ำเสมอ อยู่แนวเดียวกัน ≥ ``min_cells`` ช่อง (ค่าตั้งต้น ``MIN_CELLS``; config ``combs.min_cells``) ไม่ผูกกับจำนวนช่อง
    หรือรูปแบบกลุ่ม: โครงสร้างกลุ่มตรวจจากช่องว่างในภาพ (ดูหัวไฟล์) · ไม่มีตัวปรับขนาด/ช่องว่าง/ความเต็มกล่อง: ทุกเกณฑ์คิดจากความหนาเส้นและการกระจายของภาพนั้นเอง
    แต่ละรายการ: cells (เรียง x) · groups (ดัชนีช่องต่อกลุ่ม) · sizes (ขนาดกลุ่ม) · structure (ชื่อรูปแบบเมื่อตรง ``patterns`` เช่น "1-4-5-2-1" · "equal" = ไม่มีขีดคั่นกลุ่ม ·
    "unknown" = แยกกลุ่มได้แต่ไม่ตรงรูปแบบ) · method (cells = เส้นคั่นทึบ · boxes = เส้นประ · union = รวมหลายระดับ close · template = กู้จากรูปแบบ) · close_k · bbox ·
    widths · intra_gap/group_gap (มัธยฐาน px) · width_ratio (max/min) · filled (ดัชนีช่องที่เติมเอง).

    ลองทุกระดับ close ตาม ``close_ks`` (× ความหนาเส้น; 0 = ไม่ close) ทุกวิธีให้ผู้สมัครกรอบเลขมาแข่งกัน แล้วเลือกตาม ``_score`` ตัดกรอบเลขที่กรอบทับกัน (เก็บอันที่ครบกว่า)."""
    for k in _OBSOLETE:
        cell_params.pop(k, None)
    min_cells = MIN_CELLS if min_cells is None else min_cells
    t = stroke_thickness(ink_mask(img))
    floor = CELL_MIN_T * t
    scales = [(ck, [c for c in find_cells(img, close_k=ck, **cell_params) if min(c[2] - c[0], c[3] - c[1]) >= floor]) for ck in close_ks]
    cands: list[dict] = []
    for ck, rects in scales:
        cands += _match_cells(_dedupe(rects), t, min_cells, patterns, "cells", ck)
        cands += _match_boxes(rects, t, min_cells, patterns, ck) + _match_boxes_known(rects, t, patterns, ck)
    pooled = _union([_dedupe(r) for _ck, r in scales])
    cands += _match_cells(pooled, t, min_cells, patterns, "union", -1.0)
    if patterns:  # กู้กรอบเลขที่ช่องหาย: ต้องรู้รูปแบบ
        cands += _template_combs(pooled, t, patterns, -1.0)
        cands += _match_cells(pooled, t, min_cells, patterns, "union", -1.0, fill=True)
    found: list[dict] = []
    for c in sorted(cands, key=_score, reverse=True):  # ครบสุดก่อน (เสมอ: ลำดับที่เจอ)
        if not any(_overlap(c["bbox"], f["bbox"]) for f in found):
            found.append(c)
    return sorted(found, key=lambda c: c["bbox"][1])



def _spanning_runs(line: np.ndarray, tol: int) -> np.ndarray:
    """mask ของ run หมึก 1 มิติที่พาดตลอดความยาว (เริ่ม ≤ tol จากต้นและจบ ≥ ท้าย - tol) = เส้นคั่น."""
    out = np.zeros_like(line)
    d = np.diff(np.concatenate(([0], line.astype(np.int8), [0])))
    for s, e in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
        if s <= tol and e >= len(line) - tol:
            out[s:e] = True
    return out


def strip_dividers(crop: np.ndarray, t: float, band: int) -> np.ndarray:
    """ลบเส้นคั่นช่องออกจากภาพช่องเดียว (คืนสำเนา ไม่แก้ต้นฉบับ): ในแถบกว้าง ``band`` px ริมขอบทั้ง 4 ด้าน ลบเฉพาะพิกเซลหมึกที่อยู่ใน
    run ตรงที่พาดขอบถึงขอบ (± ceil(t) px = ความเอียงของเส้น) ของแถวหรือคอลัมน์นั้น · เลขที่ชนเส้นคั่นมีหมึกเลยเส้นเข้ามาเป็นแค่ run สั้น จึงอยู่ครบ
    (ที่ที่เลขซ้อนบนเส้นพอดีจะเหลือรอยเส้นหรือกินเลขไปราว ความหนาเส้น: ไม่ได้วัด) ไม่ลบทั้งคอลัมน์/แถว."""
    out = crop.copy()
    gray = crop if crop.ndim == 2 else cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    ink = ink_mask(gray) > 0
    h, w = ink.shape
    tol = int(np.ceil(t))
    kill = np.zeros_like(ink)
    for x in list(range(min(band, w))) + list(range(max(0, w - band), w)):
        kill[:, x] |= _spanning_runs(ink[:, x], tol)
    for y in list(range(min(band, h))) + list(range(max(0, h - band), h)):
        kill[y, :] |= _spanning_runs(ink[y, :], tol)
    out[kill] = 255
    return out


def cell_crops(img: np.ndarray, comb: dict, pad: int | None = None) -> list[np.ndarray]:
    """ภาพรายช่องของกรอบเลขที่ ``find_combs`` พบ (เรียง x) ขยายกรอบด้วย ``pad`` px (ค่าเริ่มต้น ceil(ความหนาเส้น)+1; ลบ = หดเข้า) แล้วลบเส้นคั่น
    (``strip_dividers`` แถบกว้าง max(pad, ceil(t)+1)) ภาพขาวพื้นหลัง. ใช้บอกว่าช่องไหนว่าง (``cell_has_digit``) ไม่ใช่ตัวอ่านหลัก."""
    t = stroke_thickness(ink_mask(img))
    band = int(np.ceil(t)) + 1
    pad = band if pad is None else pad
    H, W = img.shape[:2]
    out = []
    for x0, y0, x1, y1 in comb["cells"]:
        sub = img[max(0, y0 - pad):min(H, y1 + pad), max(0, x0 - pad):min(W, x1 + pad)]
        out.append(strip_dividers(sub, t, max(pad, band)))
    return out


def digit_crops(img: np.ndarray, comb: dict) -> list[tuple[np.ndarray, tuple[int, int, int, int] | None]]:
    """ภายในช่อง (กรอบ hole ของ ``find_combs``) เก็บเฉพาะ "ชิ้นเลข" แล้วระบายส่วนที่เหลือขาว: [(ภาพเกรย์ภายในช่อง, bbox ชิ้นเลขรวม (x0,y0,x1,y1) | None เมื่อช่องว่าง)].

    ชิ้นเลข = ชิ้นหมึก (หลังตัดแถบริมขอบกว้าง ceil(t) px ทั้ง 4 ด้านทิ้ง) ที่กว้างและสูงกว่าความหนาเส้น t (วัดจากภาพ) และไม่พาดขอบตรงข้ามของช่อง (ซ้าย-ขวาหรือบน-ล่าง ชิดได้ ± ceil(t) px = เส้นกรอบ/เส้นคั่นเอียง)
    เส้นประคั่นในกลุ่มเหลือเป็นจุดกว้าง ≤ t หรือขีดตั้งกว้าง ≤ t ซึ่งไม่ถึงเกณฑ์ (วัดบน 001307/001321/001323 ที่ t=3.82 px: จุด/ขีดเศษเส้นประกว้าง 1-3 px สูง 1-22 px
    เลขกว้าง 7-15 px สูง 16-17 px ที่ช่องสูง 39-41 px; กรอบเลขว่างของ 001321 ไม่มีชิ้นเลขเลยสักช่อง) จึงลบเศษเส้นประได้โดยไม่ต้องตั้งเลขขนาดคงที่."""
    t = stroke_thickness(ink_mask(img))
    tol = int(np.ceil(t))  # ความเอียงของเส้น (เหมือน strip_dividers): ชิ้นที่ชิดขอบตรงข้ามภายใน tol ก็นับว่าพาด
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    out = []
    for x0, y0, x1, y1 in comb["cells"]:
        sub = gray[y0:y1, x0:x1]
        H, W = sub.shape
        ink = ink_mask(sub) > 0
        kill = np.zeros_like(ink)  # run หมึกที่พาดเต็มความกว้าง/สูงของช่องทั้งแถวหรือคอลัมน์ = เส้นกรอบ (เลขไม่กว้างเท่าช่อง) ลบเฉพาะ run นั้น: เลขที่ติดเส้นกรอบเหลือส่วนที่อยู่เหนือ/ใต้เส้น
        for y in range(H):
            kill[y] |= _spanning_runs(ink[y], tol)
        for x in range(W):
            kill[:, x] |= _spanning_runs(ink[:, x], tol)
        ink &= ~kill
        ink[:, :tol] = ink[:, W - tol:] = False  # แถบริมขอบกว้าง tol = ที่ของเส้นกรอบ/เส้นคั่นเอียง (run ไม่ครบทั้งแถว) เลขที่ชนเส้นคั่นเหลือส่วนที่อยู่ในช่อง
        ink[:tol] = ink[H - tol:] = False
        ink = ink.astype(np.uint8) * 255
        _n, lab, st, _c = cv2.connectedComponentsWithStats(ink, connectivity=8)
        keep = np.zeros(sub.shape, bool)
        boxes = []
        for i, (x, y, w, h, _a) in enumerate(st[1:], 1):
            if w <= t or h <= t or (x <= tol and x + w >= W - tol) or (y <= tol and y + h >= H - tol):
                continue
            keep |= lab == i
            boxes.append((x, y, x + w, y + h))
        crop = np.where(keep, sub, 255).astype(np.uint8)
        out.append((crop, (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)) if boxes else None))
    return out


def row_image(img: np.ndarray, comb: dict, margin: int | None = None, gap: int | None = None) -> np.ndarray:
    """ภาพบรรทัดเดียวของทั้งกรอบเลข (ภาพเกรย์): ภายในแต่ละช่องเก็บเฉพาะชิ้นเลข (``digit_crops``) ต่อกันซ้าย→ขวา คั่นแถบขาวกว้าง ``gap`` px
    ตัดแนวตั้งให้พอดีแถบเลขของทั้งแถว (บนสุด-ล่างสุดของชิ้นเลขทุกช่อง) เพิ่ม ``margin`` px บน/ล่าง (ไม่เกินความสูงช่อง) และขอบขาว ``gap`` px รอบนอก
    ตัวอ่านบรรทัดเห็นเลขข้างเคียงเป็นบริบท จึงเสถียรกว่าอ่านทีละช่อง · ไม่มีเลขในช่องใดเลย = ใช้ความสูงช่องเต็ม.
    ค่าเริ่มต้นของ margin/gap = ``ROW_MARGIN``/``ROW_GAP`` × ความหนาเส้น (ดูที่มาของค่าที่ตัวแปร)."""
    t = stroke_thickness(ink_mask(img))
    margin = int(round(ROW_MARGIN * t)) if margin is None else margin
    gap = int(round(ROW_GAP * t)) if gap is None else gap
    cells = digit_crops(img, comb)
    H = max(c.shape[0] for c, _b in cells)
    boxes = [b for _c, b in cells if b]
    y0, y1 = (max(0, min(b[1] for b in boxes) - margin), min(H, max(b[3] for b in boxes) + margin)) if boxes else (0, H)
    sep = np.full((y1 - y0 + 2 * gap, gap), 255, np.uint8)
    parts = [sep]
    for c, _b in cells:
        band = c[y0:y1]
        canvas = np.full((y1 - y0 + 2 * gap, c.shape[1]), 255, np.uint8)
        canvas[gap:gap + band.shape[0]] = band
        parts += [canvas, sep]
    return np.hstack(parts)


def cell_has_digit(img: np.ndarray, comb: dict) -> list[bool]:
    """ช่องไหนมีชิ้นเลข (``digit_crops``) ใช้ตัดสินกรอบเลขว่าง/ช่องว่าง ไม่ได้ใช้อ่านเลข."""
    return [b is not None for _c, b in digit_crops(img, comb)]
