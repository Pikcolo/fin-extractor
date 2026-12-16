"""ตัววัดผู้สมัครช่องกรอบเลข (ช่องกรอกตัวเลขทีละหลัก) — เฟส 0 ของ docs/03-regions.md หัวข้อ "กรอบเลขช่องตัวเลข" (แผนเดิมอยู่ใน git ที่ docs/draft-13-comb-detector-tdd-plan.md)

ไม่ใช่ตัวตรวจจริง: แค่หาผู้สมัครแบบหลวม ๆ (ชิ้นเส้นตั้งสั้นที่เรียงเป็นแถวระยะห่างสม่ำเสมอ) แล้ววัดเรขาคณิตออกมาให้คนดู
ค่า keyword ของ ``measure`` เป็นแค่ตัวกรองสำรวจ ไม่ใช่ค่าคงที่ของระบบ และไม่ถูกเขียนลง pipeline.yaml ค่าที่ใช้จริงมาจากการวัดบนกรอบเลขที่ผู้ใช้ยืนยัน
ทุกกล่องเป็นพิกัดภาพที่ส่งเข้ามา (สำเนา normalize ที่ ref_dpi เมื่อเรียกจาก scripts/eval/measure_combs.py) ใช้ฟังก์ชันเดิมของแพ็กเกจนี้ทั้งหมด"""

from __future__ import annotations

import cv2
import numpy as np

from . import geometry, lines
from .masks import ink_mask, text_mask

Piece = tuple[int, int, int, int]  # x, y0, w, h ของชิ้นเส้นตั้ง


def normalize_map(full: np.ndarray, src_dpi: float, rc_cfg: dict) -> tuple[np.ndarray, float, tuple[int, int]]:
    """``normalize`` + การแปลงพิกัดกลับ: (ภาพ normalize, scale ที่ย่อ, (ox, oy) มุมซ้ายบนของภาพที่ตัดบนภาพที่ย่อแล้ว)
    พิกัดบนภาพ final = ((x + ox) / scale, (y + oy) / scale) ใช้ชี้ว่ากรอบเลขอยู่ในส่วน (section) ไหนของผังที่พิกัดอยู่บนภาพ final."""
    scale = min(1.0, rc_cfg["ref_dpi"] / src_dpi)
    work = cv2.resize(full, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else full
    cb = geometry.content_bbox(work)
    nbox = geometry.pad_box(cb, work.shape, int(rc_cfg["normalize"]["margin_frac"] * work.shape[1]))
    return geometry.crop(work, nbox), scale, (nbox[0], nbox[1])


def normalize(full: np.ndarray, src_dpi: float, rc_cfg: dict) -> np.ndarray:
    """ภาพ final → สำเนา normalize ตามขั้นเดียวกับ run_page (ย่อเป็น ref_dpi, ตัดเหลือขอบเขตเนื้อหา + ขอบขาว) พิกัดจึงตรงกับ manifest."""
    return normalize_map(full, src_dpi, rc_cfg)[0]


def _cx(p: Piece) -> float:
    return p[0] + p[2] / 2.0


def _vertical_pieces(ink: np.ndarray, min_len: int, max_len: int, max_w: int) -> list[Piece]:
    """ชิ้นเส้นตั้งสั้น: open แนวตั้งความยาว min_len แล้วเก็บชิ้นที่ไม่กว้างเกิน max_w ไม่ยาวเกิน max_len."""
    vert = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, min_len)))
    _n, _lab, st, _c = cv2.connectedComponentsWithStats(vert, connectivity=8)
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h, _a in st[1:] if w <= max_w and h <= max_len]


def _rows(pieces: list[Piece], tol: int) -> list[list[Piece]]:
    """ชิ้นที่ปลายบน/ล่างอยู่ระดับเดียวกัน (ห่างไม่เกิน tol px) = แถวเดียวกัน เรียงตาม x."""
    rows: list[list[Piece]] = []
    for p in sorted(pieces, key=lambda p: (p[1], p[0])):
        r = next((r for r in rows if abs(r[0][1] - p[1]) <= tol and abs(r[0][1] + r[0][3] - p[1] - p[3]) <= tol), None)
        if r is None:
            rows.append([p])
        else:
            r.append(p)
    return [sorted(r) for r in rows]


def _even_runs(row: list[Piece], rel_tol: float, min_tol: int) -> list[list[Piece]]:
    """ตัดแถวเป็นชุดที่ระยะห่างศูนย์กลางเส้นเท่ากัน (ต่างจากมัธยฐานของชุดไม่เกิน max(min_tol, rel_tol × มัธยฐาน))."""
    out, i = [], 0
    while i < len(row) - 1:
        run, gaps = [row[i], row[i + 1]], [_cx(row[i + 1]) - _cx(row[i])]
        for p in row[i + 2:]:
            g, med = _cx(p) - _cx(run[-1]), float(np.median(gaps))
            if abs(g - med) > max(min_tol, rel_tol * med):
                break
            run.append(p)
            gaps.append(g)
        out.append(run)
        i += len(run) - 1  # ชิ้นปลายชุดเป็นชิ้นแรกของชุดถัดไปได้ (กรอบเลขสองตัวชิดกัน)
    return out


def _edge_run_frac(ink: np.ndarray, y: int, x: int, band: int) -> float:
    """ความยาวเส้นนอนต่อเนื่องที่ผ่านจุด x ในแถบ y±band เป็นสัดส่วนของความกว้างหน้า (ขอบบน/ล่างของกรอบเลขยาวกี่ % ของหน้า
    ใช้ตัดสินว่า text_mask ลบทิ้งไหม)."""
    h, w = ink.shape
    best = 0
    for yy in range(max(0, y - band), min(h, y + band + 1)):
        row = ink[yy] > 0
        if not row[min(w - 1, x)]:
            continue
        a = x
        while a > 0 and row[a - 1]:
            a -= 1
        b = x
        while b < w - 1 and row[b + 1]:
            b += 1
        best = max(best, b - a + 1)
    return round(best / w, 3)


def count_text_components(img: np.ndarray, box: tuple[int, int, int, int]) -> int:
    """จำนวนชิ้นข้อความในกล่อง (ตัวกรองเดียวกับ has_text ของ run.py: พื้นที่ ≥ 8 px และด้านสั้น > 2 px; text_mask หาเทียบกับ crop เอง)."""
    x0, y0, x1, y1 = box
    sub = img[max(0, y0):y1, max(0, x0):x1]
    if sub.size == 0:
        return 0
    _n, _lab, st, _c = cv2.connectedComponentsWithStats(text_mask(ink_mask(sub)), connectivity=8)
    st = st[1:]
    return int(((st[:, cv2.CC_STAT_AREA] >= 8) & (np.minimum(st[:, cv2.CC_STAT_WIDTH], st[:, cv2.CC_STAT_HEIGHT]) > 2)).sum())


def thumbnail(img: np.ndarray, bbox, pad: int = 12, zoom: int = 3) -> np.ndarray:
    """ภาพตัดรอบผู้สมัคร (+ขอบ pad px) ขยาย zoom เท่าให้คนดูได้."""
    x0, y0, x1, y1 = bbox
    sub = img[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]
    return cv2.resize(sub, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST)


def measure(img: np.ndarray, *, min_len: int = 15, max_len: int = 120, max_w: int = 10, row_tol: int = 3,
            pitch_rel_tol: float = 0.15, pitch_min_tol: int = 2, min_pieces: int = 2) -> list[dict]:
    """ผู้สมัครกรอบเลข: ชิ้นเส้นตั้งสั้น ≥ ``min_pieces`` ชิ้นในแถวเดียวกันที่ระยะห่างสม่ำเสมอ (ค่า keyword เป็นแค่ตัวกรองสำรวจ ดูหัวไฟล์).

    แต่ละรายการ: bbox (x0, y0, x1, y1) · n_dividers · xs (x ศูนย์กลางเส้นคั่น) · pitch (ระยะห่างติดกัน) · cell_w (= pitch กลาง − ความหนาเส้น)
    · cell_h/div_len (ความยาวชิ้นเส้นตั้ง ซึ่งรวมความหนาขอบ) · div_thickness (มัธยฐานความกว้างชิ้น) · top_rule_frac/bottom_rule_frac
    · cell_components (ชิ้นข้อความต่อช่อง) · page_w."""
    ink = ink_mask(img)
    out = []
    for row in _rows(_vertical_pieces(ink, min_len, max_len, max_w), row_tol):
        for run in _even_runs(row, pitch_rel_tol, pitch_min_tol):
            if len(run) < min_pieces:
                continue
            xs = [_cx(p) for p in run]
            pitch = [round(b - a, 1) for a, b in zip(xs, xs[1:])]
            thick = float(np.median([p[2] for p in run]))
            y0, y1 = min(p[1] for p in run), max(p[1] + p[3] for p in run)
            x0, x1 = min(p[0] for p in run), max(p[0] + p[2] for p in run)
            inset = int(np.ceil(thick)) + 1
            cells = [count_text_components(img, (int(a) + inset, y0 + inset, int(b) - inset, y1 - inset)) for a, b in zip(xs, xs[1:])]
            half, band = int(np.ceil(thick / 2)), int(np.ceil(thick))
            h = float(np.median([p[3] for p in run]))
            out.append({"bbox": (x0, y0, x1, y1), "n_dividers": len(run), "xs": [round(x, 1) for x in xs], "pitch": pitch,
                        "cell_w": round(float(np.median(pitch)) - thick, 1), "cell_h": h, "div_len": h, "div_thickness": thick,
                        "top_rule_frac": _edge_run_frac(ink, y0 + half, x0 + int(thick // 2), band),
                        "bottom_rule_frac": _edge_run_frac(ink, y1 - half - 1, x0 + int(thick // 2), band),
                        "cell_components": cells, "page_w": int(ink.shape[1])})
    return out


def existing_structure(img: np.ndarray, cfg: dict) -> dict:
    """ผลเดิมของ run_page บนภาพเดียวกัน (เรียกฟังก์ชันเดียวกัน ไม่ตั้งค่าใหม่): vlines + ตาราง + region เพื่อดูว่าเส้นคั่นกรอบเลขซ้อนกับของเดิมไหม."""
    from . import split, tables
    opts, lc = cfg["defaults"], cfg["lines"]
    frame = geometry.content_bbox(img)
    hlines = lines.detect_hlines(img, lc["min_len_frac"]) if opts.get("use_lines", True) else []
    vlines = lines.detect_vlines(img, lc["v_min_len_frac"]) if opts.get("use_lines", True) else []
    regs = split.generic_regions(img, frame, {**cfg["regions"], **cfg["generic"]}, hlines)
    text = text_mask(ink_mask(img))

    def trim(box):
        return geometry.trim_box(text, box, cfg["export"]["trim_pad_px"]) if cfg["export"]["trim"] else box

    tbls = (tables.build_tables(img, text, regs, vlines, cfg["tables"], trim)
            if regs and regs[0]["mode"] == "generic:lines" and opts.get("tables", True) else [])
    return {"vlines": vlines, "tables": tbls, "regions": regs}


def compare_existing(cand: dict, existing: dict) -> dict:
    """เส้นคั่นของผู้สมัครเทียบกับของเดิม (รายงานอย่างเดียว): ระยะ x ถึง vline ใกล้สุดของแต่ละเส้นคั่น (None = ไม่มี vline ที่ช่วง y ซ้อน)
    · n_on_vline = จำนวนเส้นคั่นที่ห่าง vline ไม่เกิน 3 px · id ตารางที่ครอบกรอบเลข · region ที่ครอบกล่องกรอบเลข."""
    x0, y0, x1, y1 = cand["bbox"]
    near = []
    for x in cand["xs"]:
        ds = [abs(v["x"] - x) for v in existing["vlines"] if v["y0"] <= y1 and v["y1"] >= y0]
        near.append(round(min(ds), 1) if ds else None)
    inside = [t["id"] for t in existing["tables"]
              if t["box"][0] <= x0 and x1 <= t["box"][2] and t["box"][1] <= y0 and y1 <= t["box"][3]]
    regs = [r["name"] for r in existing["regions"] if r["box"][1] <= y0 and y1 <= r["box"][3]]
    return {"vline_dx": near, "n_on_vline": sum(d is not None and d <= 3 for d in near), "in_tables": inside, "regions": regs}
