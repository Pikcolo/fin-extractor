"""หน้าเว็บลอง OCR ทีละขั้น: อัปโหลดเอกสาร 1 ไฟล์ แล้วดูผลของทุกขั้นใน flow หลักจนได้ JSON สุดท้าย

    .venv/Scripts/python -X utf8 scripts/demo/ocr_demo_app.py
    .venv/Scripts/python -X utf8 scripts/demo/ocr_demo_app.py --port 8766

เปิด http://127.0.0.1:8766 (ผูกกับ 127.0.0.1 เท่านั้น ไม่มีอะไรส่งออกนอกเครื่อง ยกเว้น LLM ที่ตั้ง provider เป็น API)
ขั้นที่แสดง = flow ของคำสั่ง ``sections`` ด้วยค่าตั้งต้นเสมอ (``FLOW_DEFAULTS``: ผัง regions) เลือกได้แค่ตัวอ่าน และวิธีสกัด (rules / hybrid / winner เหมือน ``extract --llm``) ใช้ฟังก์ชันเดียวกับ pipeline จริง ไม่ได้เขียนตรรกะใหม่
    1 อินพุต → 2 preprocess* → 3 ผังแบ่งส่วน → 4 กรอบเลขภาษี → 5 ภาพรายส่วน → 6 OCR ทีละส่วน* → 7 รวมข้อความ → 8 สกัดฟิลด์ → 9 ตรวจ/สถานะ → 10 JSON
    (* รันใน ``ocr_demo_worker.py`` แยก process: Paddle กับ torch อยู่ process เดียวกันไม่ได้ และโมเดลล้มแล้วเซิร์ฟเวอร์ไม่ล้มตาม)
ขั้น 3 วาดภาพกลางทาง (เส้นตาราง หมึก จุดตัด) จากฟังก์ชันใน ``sections/layout.py`` ส่วนผังจริงมาจาก ``layout_sections`` ตัวเดียวกับ flow หลัก
ขั้น 4 ผลของขั้นนี้ป้อนเข้า OCR และขั้นสกัด: หากรอบเลขช่องตัวเลขทุกกรอบเลขด้วย ``regions/comb_contour.find_combs`` บนภาพ final ที่ normalize แล้ว (โครงสร้างกลุ่มตรวจจากภาพ ไม่ผูกแบบฟอร์ม) แล้วอ่านทั้งแถวของแต่ละกรอบเลขเป็นภาพบรรทัดเดียว
(``row_image``) ด้วยตัวอ่านบรรทัด OpenThai บน **CPU** (ไม่ใช้ GPU) ข้อความที่อ่านได้เข้าเอกสารที่ตำแหน่งอ่านจริง (ท่อนเสริม ``comb`` ต่อท้ายส่วนที่กรอบเลขอยู่ ในขั้น "รวมข้อความ") ให้ขั้นสกัดเดิมเห็นเลขเอง
และผลอ่านถูกส่งให้ขั้นสกัดเติมฟิลด์ที่ว่าง/ไม่ผ่าน checksum (``combs.enabled``) · ตัวเลื่อนบนหน้าเรียก ``/api/job/<งาน>/comb`` หาใหม่เฉพาะส่วนแสดงผล (โค้ดวาดอยู่ใน ``comb_draw.py`` ใช้ร่วมกับ ``comb_view_app.py``) ปุ่มอ่านใหม่ = รันการอ่านซ้ำ
อ่านเฉพาะหน้าแรกของ PDF · รันได้ทีละงาน (กัน GPU สองงานพร้อมกัน) · ผลของแต่ละงานอยู่ที่ ``data/etc/demo/<งาน>/``
"""

from __future__ import annotations

import argparse
import json
import logging
import mimetypes
import re
import subprocess
import sys
import threading
import time
import traceback
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from fin_extractor.config import load_config  # noqa: E402
from fin_extractor import groundtruth as GT  # noqa: E402
from fin_extractor.doctypes import DOC_PREFIX, squash  # noqa: E402
from fin_extractor.extraction.rule_extractor import chunk_lines  # noqa: E402
from fin_extractor.extraction.patterns import find_dates, find_numbers, find_percents  # noqa: E402
from fin_extractor.io import load_pages, read_image, save_image  # noqa: E402
from fin_extractor.io.loader import SUPPORTED_EXTS  # noqa: E402
from fin_extractor.paths import DataPaths, slug  # noqa: E402
from fin_extractor.pipeline import FinanceOCRPipeline, comb_min_cells, comb_mode  # noqa: E402
from fin_extractor.preprocessing import binarize as bin_ops  # noqa: E402
from fin_extractor.preprocessing import enhance  # noqa: E402
from fin_extractor.readers import ENGINES, make_reader  # noqa: E402
from fin_extractor.sections import graphics as G  # noqa: E402
from fin_extractor.sections import images as I  # noqa: E402,E741
from fin_extractor.sections import layout as L  # noqa: E402
from fin_extractor.sections.coverage import missing_values, n_missing, normalize_digits, review_flags, split_column, word_coverage  # noqa: E402
from fin_extractor.sections.regions.run import RegionConfig  # noqa: E402
from fin_extractor.sections.read import markdown_of  # noqa: E402
from fin_extractor.schema import ValidationCheck  # noqa: E402
from fin_extractor.validation.evidence import flatten  # noqa: E402
from fin_extractor.validation.script_check import script_report  # noqa: E402
from fin_extractor.validation.field_explain import explain_fields, load_report  # noqa: E402
from fin_extractor.validation.stats import NOTE_TH, checksum_false_pass, edit_counts  # noqa: E402

import comb_draw as CD  # noqa: E402  (scripts/demo/comb_draw.py)
import review as R  # noqa: E402  (scripts/demo/review.py)
import stage_details as SD  # noqa: E402  (scripts/demo/stage_details.py)
from fin_extractor.decision_model import override as dm_override  # noqa: E402
from fin_extractor.decision_model.questions import options as dm_options  # noqa: E402

WORKER = Path(__file__).with_name("ocr_demo_worker.py")
PAGE = Path(__file__).with_name("ocr_demo.html").read_bytes()  # อ่านครั้งเดียวตอนเริ่ม: สลับ git branch ขณะเซิร์ฟเวอร์รัน หน้าเว็บกับเซิร์ฟเวอร์ยังมาจากรุ่นเดียวกัน


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:  # noqa: BLE001
        return "?"


CODE_VERSION = {"branch": _git("rev-parse", "--abbrev-ref", "HEAD"), "commit": _git("rev-parse", "--short", "HEAD")}  # ตอนเริ่มเซิร์ฟเวอร์
FONTS = ROOT / "assets" / "fonts"
MAX_UPLOAD = 50 * 2**20
# ตั้งค่าของขั้น preprocess/แบ่งส่วน = ค่าตั้งต้นของคำสั่ง sections (ไม่ให้เลือกบนหน้าเว็บ): ตรวจทิศอัตโนมัติ · ไม่ใช้ --fill-aware / --dotted-rules · ระบาย QR/บาร์โค้ด
# layout = ผังที่ใช้ (ค่าตั้งต้นของ flow = regions) · ตัวเลือกที่เหลือใช้กับผัง sections แบบเดิมเท่านั้น (เปลี่ยน layout เป็น "sections" เพื่อดูแบบเดิม)
LLM_MODES = ("off", "hybrid", "on")  # เหมือน extract --llm (auto = on) · หน้าเว็บมี "all" = สกัดทั้งสามแบบเทียบกัน
# ค่าตั้งต้นตามเล่มรายงาน (docs/report/วัตถุดิบบทที่3.md): ตัวอ่านหลัก OpenThai OCR Markdown 2.0 · สกัดแบบกฎนำ + LLM เติมช่องที่ขาด (hybrid เหมือน api.extractor)
# ตัวอ่านในเดโมมีเฉพาะที่เล่มใช้ (openthai · openthai-text = ตัวอ่านเสริม CPU · paddle = ทางเลือกตามโจทย์) typhoon/openthai21 ยังอยู่ใน readers/ ของ CLI แต่ไม่แสดงที่นี่
DEMO_ENGINES = ("openthai", "openthai-text", "paddle")
DEFAULT_ENGINE = "openthai"
DEFAULT_LLM = "hybrid"
FLOW_DEFAULTS = {"layout": "regions", "orientation": "auto", "fill": False, "dotted": False, "codes": True, "trim": None}

STAGES = [("input", "อินพุต"), ("preprocess", "ปรับภาพ (preprocess)"), ("layout", "แบ่งเป็นส่วน (layout)"),
          ("comb", "กรอบเลขภาษี (อ่านด้วย CPU ป้อน OCR/สกัด)"), ("crops", "ภาพรายส่วนก่อน OCR"), ("ocr", "OCR ทีละส่วน"), ("text", "รวมข้อความ → บรรทัด"),
          ("extract", "สกัดฟิลด์"), ("validate", "ตรวจความสอดคล้อง + สถานะ"), ("decision", "ระดับความมั่นใจ (decision engine)"),
          ("review", "ตรวจ/แก้รายฟิลด์"), ("handoff", "ส่งต่อระบบภายนอก (API)"), ("result", "JSON สุดท้าย")]

state_lock = threading.RLock()  # กันอ่านสถานะงาน (หน้าเว็บ poll) ระหว่างที่เธรดงานกำลังแก้ (RLock: ขั้น 8–10 ประกาศพร้อมกันในล็อกเดียว)
run_lock = threading.Lock()  # ทีละงาน: OCR สองงานพร้อมกันบน GPU 6 GB ไม่ไหว
JOBS: dict[str, dict] = {}


class StageError(Exception):
    pass


# ---------------------------------------------------------------- ภาพ

def save_view(path: Path, img: np.ndarray, side: int = 1400) -> None:
    s = min(1.0, side / max(img.shape[:2]))
    save_image(path, cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img)


def ink_view(mask: np.ndarray) -> np.ndarray:
    """หน้ากากหมึก (255 = หมึก) → ดำบนขาวให้ดูง่าย."""
    return 255 - mask


def lines_view(horiz: np.ndarray, vert: np.ndarray, bw: np.ndarray) -> np.ndarray:
    """ภาพขาวดำจาง ๆ + เส้นแนวนอนสีแดง เส้นตั้งสีน้ำเงิน."""
    out = cv2.cvtColor(np.where(bw > 0, 255, 215).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    out[horiz > 0] = (40, 40, 220)
    out[vert > 0] = (220, 90, 20)
    return out


# ---------------------------------------------------------------- ขั้นที่รันใน process นี้ (CPU)

def stage_input(job: dict, d: Path, cfg: dict) -> dict:
    src = next(d.glob("source.*"))  # ไฟล์ที่อัปโหลด (input.jpg ข้าง ๆ เป็นภาพย่อไว้แสดงเท่านั้น)
    pages = load_pages(src, cfg["loader"]["pdf_dpi"])
    save_view(d / "input.jpg", pages[0])
    h, w = pages[0].shape[:2]
    return {"file": job["file"], "ext": src.suffix.lower(), "bytes": src.stat().st_size, "pages": len(pages),
            "size": [w, h], "dpi": cfg["loader"]["pdf_dpi"] if src.suffix.lower() == ".pdf" else None, "image": "input.jpg"}


def stage_layout_regions(job: dict, d: Path, cfg: dict, src_dpi: float) -> dict:
    """ผังแบบ regions (คำสั่ง ``regions`` / ``sections --layout regions``): ``regions/run.run_page`` ตัวเดียวกัน ภาพกลางทางของมันเอง
    region = กรอบชิดข้อความ (หดขอบแล้ว) ตาราง = แบ่งตามเส้น · ชนิดเอกสาร (template 50 ทวิ ฯลฯ) จำแนกจากชื่อไฟล์ตาม configs/regions/doc_types.yaml."""
    from fin_extractor.sections.regions.run import RegionConfig, run_page

    full = read_image(d / "final.png")
    m = run_page(full, Path(job["file"]).stem, src_dpi, RegionConfig(), d / "regions", debug_images=True)
    m.pop("_overlay", None)
    secs = json.loads((d / "regions" / "sections.json").read_text(encoding="utf-8"))["layout_sections"]
    (d / "layout.json").write_text(json.dumps({"layout_sections": secs, "masked_codes": [], "mode": "regions"}, ensure_ascii=False), encoding="utf-8")
    save_view(d / "lay_final.jpg", full)
    regs = m["stages"]["regions"]["regions"]
    tables = m["stages"]["tables"]["tables"]
    images = {k: f"regions/{k}.png" for k in ("01_normalize", "02_mask", "04_regions", "05_tables", "06_pieces") if (d / "regions" / f"{k}.png").exists()}
    return {"mode": "regions", "work_size": [int(full.shape[1]), int(full.shape[0])], "full_size": [int(full.shape[1]), int(full.shape[0])],
            "sections": secs, "region_mode": regs[0]["mode"] if regs else None, "regions": len(regs),
            "tables": len(tables), "cells": sum(len(t.get("cells", [])) for t in tables),
            "merged": [r for r in m["stages"]["regions"].get("ocr_regions", []) if r["merged"] > 1],
            "codes": [{"kind": c["kind"], "data": c["data"]} for c in m["stages"]["mask"]["codes"]],
            "elapsed": m.get("elapsed_s"), "images": {"final": "lay_final.jpg", **images}}


def stage_layout(job: dict, d: Path, cfg: dict) -> dict:
    """ผังแบ่งส่วนแบบเดียวกับ ``build_layouts`` + ภาพกลางทางของแต่ละขั้นย่อย (หรือแบบ regions ถ้าเลือก)."""
    opts = job["options"]
    if opts.get("layout") == "regions":
        src_dpi = cfg["loader"]["pdf_dpi"] * float(job_stage(job, "preprocess")["data"]["meta"].get("scale", 1.0))
        return stage_layout_regions(job, d, cfg, src_dpi)
    full = read_image(d / "final.png")
    src_dpi = cfg["loader"]["pdf_dpi"] * float(job_stage(job, "preprocess")["data"]["meta"].get("scale", 1.0))
    found = G.find_codes(full, src_dpi) if opts["codes"] else []  # ระบาย QR/บาร์โค้ดก่อนแบ่ง เหมือน build_layouts
    before, scale = L.resize_to_work(full)
    full = G.blank(full, found)
    work, _ = L.resize_to_work(full)
    gray = enhance.to_gray(work)
    otsu_t, _ = cv2.threshold(cv2.GaussianBlur(gray, (3, 3), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bw = bin_ops.otsu(gray)
    horiz, vert = L.line_masks(bw)
    ink = L.text_ink(bw)
    region, text_on_fill = I.fill_masks(work) if opts["fill"] else (None, None)
    ink_all = cv2.bitwise_or(ink, text_on_fill) if text_on_fill is not None else ink
    cut_ink = cv2.bitwise_or(ink_all, region) if region is not None else ink_all

    raw_tables = L.table_regions(bw)
    tables = L.drop_frames(raw_tables)
    cands: dict[int, str] = {}
    for t in tables:
        tx, ty, tw, th = t
        for y in L.table_rules(horiz, t):
            cands.setdefault(y, "rule")
        cands[ty], cands[ty + th] = "edge", "edge"
    if opts["dotted"]:
        joined = L.thin_joined(bw)
        for t in tables:
            for y in L.cuts_below_rules(cut_ink, joined, L.dotted_rules(joined, t)):
                cands.setdefault(y, "dotted")
    cuts = L.band_cuts(cut_ink, set(cands))
    secs = L.layout_sections(bw, max_piece_frac=L.MAX_PIECE_FRAC, fill_region=region, fill_text=text_on_fill, dotted=opts["dotted"])
    G.mark_sections(secs, found, full.shape, work.shape)
    if opts.get("trim"):
        G.trim_sections(full, work, secs, src_dpi, opts["trim"])

    save_image(d / "lay_work.jpg", work)
    save_image(d / "lay_before.jpg", before)
    save_image(d / "lay_gray.jpg", gray)
    save_image(d / "lay_bw.png", bw)
    save_image(d / "lay_lines.png", lines_view(horiz, vert, bw))
    save_image(d / "lay_ink.png", ink_view(ink_all))
    if region is not None:
        save_image(d / "lay_fill.png", ink_view(region))
    hh, ww = bw.shape
    profile = (cut_ink > 0).mean(axis=1)
    (d / "layout.json").write_text(json.dumps({"layout_sections": secs, "masked_codes": found}, ensure_ascii=False), encoding="utf-8")
    return {
        "work_size": [ww, hh], "full_size": [int(full.shape[1]), int(full.shape[0])], "scale": round(scale, 4), "work_side": L.WORK,
        "otsu": float(otsu_t), "line_kernel": [max(ww // 30, 3), max(hh // 30, 3)],
        "raw_tables": [list(t) for t in raw_tables], "tables": [list(t) for t in tables],
        "candidates": sorted([y, k] for y, k in cands.items()), "cuts": cuts,
        "profile": [round(float(v), 4) for v in profile], "empty_row": L.EMPTY_ROW,
        "max_piece_frac": L.MAX_PIECE_FRAC, "max_piece_px": round(L.MAX_PIECE_FRAC * hh),
        "sections": secs, "fill": region is not None, "dotted": opts["dotted"], "codes_on": opts["codes"], "src_dpi": src_dpi,
        "codes": [{"kind": c["kind"], "data": c["data"], "box": [round(v * scale) for v in c["box"]]} for c in found],
        "images": {"work": "lay_work.jpg", "before": "lay_before.jpg", "gray": "lay_gray.jpg", "bw": "lay_bw.png", "lines": "lay_lines.png",
                   "ink": "lay_ink.png", **({"fill": "lay_fill.png"} if region is not None else {})},
    }


def comb_image(job: dict, d: Path, cfg: dict | None = None) -> np.ndarray:
    """ภาพ final ของงานนี้ที่ normalize เหมือนขั้น regions (200 dpi ตัดขอบ) เก็บไว้ใน ``job["comb_img"]`` ให้ตัวเลื่อนหาใหม่โดยไม่ normalize ซ้ำ
    พร้อมการแปลงพิกัดกลับเป็นพิกัดภาพ final (``job["comb_map"]`` = (scale, ox, oy)) ใช้ชี้ว่ากรอบเลขอยู่ในส่วนไหนของผัง.
    ใช้แค่ ``final.png`` + ``meta.scale`` ของขั้น preprocess ไม่ต้องรอ OCR/ผัง."""
    if job.get("comb_img") is None:
        from fin_extractor.sections.regions import comb_measure as cm

        cfg = cfg or load_config()
        meta = (job_stage(job, "preprocess").get("data") or {}).get("meta") or {}
        src_dpi = cfg["loader"]["pdf_dpi"] * float(meta.get("scale", 1.0))
        job["comb_img"], scale, (ox, oy) = cm.normalize_map(read_image(d / "final.png"), src_dpi, RegionConfig().cfg)
        job["comb_map"] = (scale, ox, oy)
    return job["comb_img"]


COMB_MODES = ("auto", "off", "tax_id")  # ตัวเลือกในรายการเลือกของขั้นกรอบเลข (config ยังตั้ง document_fields.<key> ได้)


def comb_cfg(cfg: dict, job: dict) -> dict:
    """config ที่ใช้กับงานนี้: ``combs.mode`` ที่ผู้ใช้เลือกในขั้นกรอบเลข (``job["comb_mode"]``) ทับค่าใน config · ไม่เลือก = ตาม config
    (``combs.enabled: false`` ของเดิมยังเป็น off เสมอ ดู ``FinanceOCRPipeline.combs_mode``)."""
    mode = job.get("comb_mode")
    cfg = dm_override(cfg, (job.get("options") or {}).get("decision_model"))  # decision model (shadow) เปิด/ปิดต่องาน ไม่ระบุ = ตาม config
    return cfg if not mode else {**cfg, "combs": {**(cfg.get("combs") or {}), "mode": mode}}


_CELL_READER = None  # ตัวอ่านบรรทัด OpenThai (CPU, ONNX) โหลดครั้งแรกที่มีกรอบเลขให้อ่าน


def cell_reader(cfg: dict):
    global _CELL_READER
    if _CELL_READER is None:
        from fin_extractor.readers.cell import cpu_cell_reader

        _CELL_READER = cpu_cell_reader(cfg)
    return _CELL_READER


def read_job_combs(job: dict, d: Path, cfg: dict) -> list[dict]:
    """หากรอบเลขทุกกรอบเลขแล้วอ่านทีละกรอบเลข (ทั้งแถว) ด้วย CPU ทีละภาพ เก็บผลใน ``job["comb_reads"]`` (ผลอ่าน) / ``job["comb_boxes"]`` (กรอบบนภาพ final xywh)
    และภาพแถวที่อ่านใน ``<งาน>/combs/comb<i>.png`` · mode ``auto`` อ่านป้ายข้างกรอบเลข (ซ้าย/เหนือ) ด้วยตัวอ่านเดียวกันแล้วตัดสินฟิลด์ (``comb_field.decide_field``
    ที่นี่ยังไม่รู้ชนิดเอกสาร จึงเทียบป้ายเลขภาษี + รูปเลขเท่านั้น: ตัดสินจริงตอนสกัดตามโปรไฟล์) · ``off`` หรือไม่พบกรอบเลข = ไม่โหลดโมเดล คืน []."""
    import time

    from fin_extractor.extraction.comb_field import decide_field, read_label_text
    from fin_extractor.extraction.comb_tax_id import read_comb_row
    from fin_extractor.sections.regions import comb_contour as cc
    from fin_extractor.validation.tax_id import is_valid_thai_tax_id

    job["comb_reads"], job["comb_boxes"] = [], []
    cfg = comb_cfg(cfg, job)
    mode = comb_mode(cfg)
    if mode == "off":
        return []
    img = comb_image(job, d, cfg)
    scale, ox, oy = job["comb_map"]
    combs = cc.find_combs(img, **({"min_cells": comb_min_cells(cfg)} if comb_min_cells(cfg) else {}))
    out = []
    reads, boxes = [], []
    (d / "combs").mkdir(exist_ok=True)
    for i, comb in enumerate(combs):
        x0, y0, x1, y1 = comb["bbox"]
        boxes.append([round((x0 + ox) / scale), round((y0 + oy) / scale), round((x1 - x0) / scale), round((y1 - y0) / scale)])
        t0 = time.perf_counter()
        row = cc.row_image(img, comb)
        save_image(d / "combs" / f"comb{i + 1}.png", row)
        r = read_comb_row(cc.cell_has_digit(img, comb), row, cell_reader(cfg))
        if mode == "auto" and not r.empty:
            r.label_text = read_label_text(img, comb["bbox"], cell_reader(cfg))
        dec = None if r.empty else decide_field(r, r.label_text, None, mode)
        reads.append(r)
        out.append({"i": i + 1, "structure": comb["structure"], "cells": len(comb["cells"]), "read": True, "method": comb["method"], "bbox": comb["bbox"],
                    "digits": r.digits, "text": r.text, "empty": r.empty, "bad_cells": [c + 1 for c in r.bad_cells],
                    "checksum": None if not r.digits or len(r.digits) != 13 else is_valid_thai_tax_id(r.digits),
                    "label_text": r.label_text, "field": dec.field if dec else None, "reason": dec.reason if dec else None, "why": str(dec) if dec else None,
                    "seconds": round(time.perf_counter() - t0, 2)})
    job["comb_reads"], job["comb_boxes"] = reads, boxes
    return out


def merge_comb_text(job: dict, secs: list[dict], doc: dict) -> list[dict]:
    """ใส่ข้อความกรอบเลขที่อ่านครบ 13 หลักเข้าส่วน (section) ที่กรอบเลขอยู่ ``inline_supplement`` ของส่วนนั้น (ตำแหน่งอ่านจริง) ส่วน = กรอบเล็กสุดในผัง (พิกัดภาพ final)
    ที่ครอบจุดกลางของกรอบเลข · ไม่มีส่วนครอบ = ไม่ใส่ (ขั้นสกัดยังเติมจากผลอ่านโดยตรง) ผังที่ไม่ใช่โหมด regions ไม่มีพิกัดบนภาพ final จึงไม่ใส่."""
    merged = []
    by_id = {s["id"]: s for s in doc["sections"]}
    for i, (r, b) in enumerate(zip(job.get("comb_reads") or [], job.get("comb_boxes") or [])):
        if r is None or not r.digits:
            continue
        cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2
        hit = [s for s in secs if "bbox" in s and s["bbox"][0] <= cx <= s["bbox"][0] + s["bbox"][2] and s["bbox"][1] <= cy <= s["bbox"][1] + s["bbox"][3]]
        if not hit:
            continue
        sec = min(hit, key=lambda s: s["bbox"][2] * s["bbox"][3])
        target = by_id[sec["id"]]
        prev = (target.get("inline_supplement") or {}).get("text")
        target["inline_supplement"] = {"engine": "comb", "text": f"{prev}\n{r.digits}" if prev else r.digits}
        merged.append({"comb": i + 1, "section": sec["id"], "text": r.digits})
    return merged


def stage_comb(job: dict, d: Path, cfg: dict) -> dict:
    """หากรอบเลขช่องตัวเลขด้วย contour (``comb_contour.find_combs``) แล้วอ่านทั้งแถวของทุกกรอบเลขด้วยตัวอ่านบรรทัด CPU (``read_job_combs``) ผลเข้าขั้น "รวมข้อความ" (ข้อความเอกสาร)
    และขั้นสกัด (เติม tax_id) · ล้มเหลวก็ไม่ทำให้งานล้ม (คืน ``error`` ให้หน้าเว็บแสดงแทน) ไม่ใช้ GPU."""
    try:
        a = CD.analyse(comb_image(job, d, cfg), comb_min_cells(cfg))
    except Exception as e:  # noqa: BLE001 — ขั้นเสริม ต้องไม่ขวางขั้น OCR/สกัด
        logging.getLogger(__name__).exception("stage_comb")
        return {"found": False, "cells": [], "rects": [], "error": f"{type(e).__name__}: {e}"}
    try:
        a["reads"] = read_job_combs(job, d, cfg)
    except Exception as e:  # noqa: BLE001 — โมเดล/ภาพเสีย: งานไปต่อโดยไม่มีผลกรอบเลข
        logging.getLogger(__name__).exception("read_job_combs")
        job["comb_reads"], job["comb_boxes"] = [], []
        a["reads"], a["read_error"] = [], f"{type(e).__name__}: {e}"
    return {**a, "mode": comb_mode(comb_cfg(cfg, job)), "modes": list(COMB_MODES)}


def comb_request(job: dict, q: dict, kind: str = "json") -> tuple[bytes, str]:
    """ตอบคำขอภาพ/ตารางของขั้นกรอบเลข: ``json`` (ผลหา+ตาราง) · ``overlay`` (ภาพซ้อน PNG) · ``crop`` (ภาพรายช่อง ``i``) ด้วยค่าปรับจาก query."""
    img = comb_image(job, Path(job["dir"]))
    a = CD.analyse(img)
    if kind == "overlay":
        return CD.png(CD.overlay(img, a, "full" in q)), "image/png"
    if kind == "crop":
        i = int(q["i"][0])
        if not 1 <= i <= len(a["cells"]):
            raise ValueError("ไม่มีช่องนี้")
        return CD.png(CD.crop(img, a, i)), "image/png"
    return json.dumps(a, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"


def comb_read_request(job: dict, q: dict) -> dict:
    """ปุ่ม \"อ่านกรอบเลขใหม่ (CPU)\" = รันการอ่านกรอบเลขของงานนี้ซ้ำ (ค่าปรับของตัวเลื่อนจาก query) ผลอ่านใหม่แทนผลเดิมใน ``job["comb_reads"]`` และคำใบ้ไปอยู่ที่ขั้นตรวจ + หน้าตรวจ
    การเติมฟิลด์/ข้อความเอกสารเกิดตอนรันงานตามปกติ (ขั้นรวมข้อความ/สกัด) ปุ่มนี้ไม่รันสองขั้นนั้นใหม่ (ขั้นรวมข้อความอาจเรียกตัวอ่านหลักบน GPU)."""
    import time

    cfg = load_config()
    if q.get("mode"):  # รายการเลือกโหมดในขั้นกรอบเลข: รันเฉพาะขั้นกรอบเลขใหม่ด้วยโหมดนี้ (ค่าเลือกค้างไว้กับงาน ขั้นสกัดที่รันต่อไปใช้ด้วย)
        mode = q["mode"][0]
        if mode not in COMB_MODES and not mode.startswith("document_fields."):
            raise ValueError(f"โหมดกรอบเลข {mode!r} ไม่รู้จัก (ใช้ได้: {', '.join(COMB_MODES)})")
        job["comb_mode"] = mode
    t0 = time.perf_counter()
    reads = read_job_combs(job, Path(job["dir"]), cfg)
    out = {"found": bool(reads), "mode": comb_mode(comb_cfg(cfg, job)), "seconds": round(time.perf_counter() - t0, 2), "reads": reads}
    _apply_comb_hints(job)
    out["hints"] = job.get("comb_hints") or {}
    return out


def _apply_comb_hints(job: dict) -> None:
    """ใส่คำใบ้จากกรอบเลขเป็น hint เพิ่มของ tax_id ในขั้นตรวจและหน้าตรวจ (ค่าฟิลด์/JSON ไม่เปลี่ยน) ทำซ้ำได้: อ่านคำใบ้เดิมจากคำใบ้ที่ขั้นสกัดตั้งไว้."""
    ctx = job.get("review_ctx")
    if not ctx or not job.get("comb_reads"):
        return
    cfg = comb_cfg(load_config(), job)
    pipe = FinanceOCRPipeline(cfg, engine=ctx["engine"], use_llm=False)
    data, _err = R.apply_edits(ctx["base"]["data"], {})
    hints = pipe.apply_combs(data.model_copy(deep=True), [r for r in job["comb_reads"] if r is not None])  # สำเนา: ที่นี่ได้คำใบ้อย่างเดียว ค่าฟิลด์ไม่เปลี่ยน
    job["comb_hints"] = hints
    ctx["comb_hints"] = hints
    ctx["comb_signals"] = pipe.last_comb_signals  # สัญญาณอ่านอิสระของกรอบเลข (agree/disagree/one_sided) ไปหน้าตรวจ
    with state_lock:
        ev = job_stage(job, "validate").get("data", {}).get("evidence")
        orig = ctx.setdefault("orig_hints", {k: (ev or {}).get(k, {}).get("hint") for k in ("vendor.tax_id", "buyer.tax_id")})  # ev ใช้อ็อบเจ็กต์เดียวกับ base: เก็บคำใบ้เดิมไว้ก่อนแก้
        for k in ("vendor.tax_id", "buyer.tax_id"):
            if ev is not None and k in ev:
                ev[k]["hint"] = " · ".join(x for x in (orig[k], hints.get(k)) if x) or None
        job["rev"] += 1
    extra = [ValidationCheck(**c) for c in ctx["extra"]]
    set_stage(job, "review", "done", R.build(pipe, data, ctx["lines"], extra, set(), ctx["sections"], ctx["original"], ctx["sources"], hints))


def stage_crops(job: dict, d: Path, cfg: dict) -> dict:
    """ภาพรายส่วนแบบ luma (ค่าตั้งต้นของ flow) ตัดจากภาพ final ความละเอียดเต็มเหมือน ``build_images``."""
    lay = json.loads((d / "layout.json").read_text(encoding="utf-8"))
    full = G.blank(read_image(d / "final.png"), lay["masked_codes"])  # ภาพเดียวกับที่ใช้แบ่ง (QR/บาร์โค้ดระบายแล้ว)
    work, _ = L.resize_to_work(full)
    secs = lay["layout_sections"]
    out = d / "sections"
    out.mkdir(exist_ok=True)
    if lay.get("mode") == "regions":  # ภาพ luma ที่ regions เขียนไว้แล้ว (หดขอบ + ระบาย QR) + ภาพสีจากกรอบบนภาพ final
        src = {e["id"]: e for e in json.loads((d / "regions" / "crops" / "index.json").read_text(encoding="utf-8"))["sections"]}
        index = []
        for s in secs:
            e = src[s["id"]]
            x, y, w, h = s["bbox"]
            gray = cv2.imdecode(np.fromfile(str(d / "regions" / "crops" / e["file"]), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
            save_image(out / f"{s['id']}.png", gray)
            save_image(out / f"{s['id']}_color.jpg", full[y:y + h, x:x + w])
            index.append({"id": s["id"], "kind": s["kind"], "bbox": s["bbox"], "table": None,
                          **({"part": s["part"], "parts": s["parts"]} if s.get("part") else {}),
                          "size": [int(gray.shape[1]), int(gray.shape[0])], "file": f"{s['id']}.png", "color": f"{s['id']}_color.jpg"})
        (out / "index.json").write_text(json.dumps({"sections": index}, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"sections": index, "blank": [], "variant": "luma"}
    index, blank = [], []
    for s in secs:
        if not s["keep"]:
            blank.append({"id": s["id"], "kind": s["kind"], "bbox": s["bbox"]})
            continue
        crop = L.crop_full(full, work, s)
        if not crop.size:
            continue
        save_image(out / f"{s['id']}.png", enhance.to_gray(crop))
        save_image(out / f"{s['id']}_color.jpg", crop)
        index.append({"id": s["id"], "kind": s["kind"], "bbox": s["bbox"], "table": s["table"],
                      **({"part": s["part"], "parts": s["parts"]} if s.get("part") else {}),
                      "size": [int(crop.shape[1]), int(crop.shape[0])], "file": f"{s['id']}.png", "color": f"{s['id']}_color.jpg"})
    (out / "index.json").write_text(json.dumps({"sections": index}, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"sections": index, "blank": blank, "variant": "luma"}


def stage_text(job: dict, d: Path, cfg: dict) -> dict:
    secs = json.loads((d / "layout.json").read_text(encoding="utf-8"))["layout_sections"]
    read = {r["id"]: r for r in job_stage(job, "ocr")["data"]["sections"]}
    doc = {"sections": [{"id": s["id"], "kind": s["kind"], **({"part": s["part"], "parts": s["parts"]} if s.get("part") else {}),
                         "repeat_header": s.get("repeat_header"), "text": (read.get(s["id"]) or {}).get("text")} for s in secs]}
    coverage = check_coverage(job, d, cfg, doc)
    comb_merged = merge_comb_text(job, secs, doc) if secs and "bbox" in secs[0] else []
    md = markdown_of(doc)
    (d / "page.md").write_text(md, encoding="utf-8")
    return {"markdown": md, "lines": [{"text": t, "section": c, **({"supplement": s} if s else {})} for t, c, s in chunk_lines(md)],
            "coverage": coverage, "comb_merged": comb_merged, "script_check": script_report(doc["sections"])}


_check_reader = None


def check_coverage(job: dict, d: Path, cfg: dict, doc: dict) -> dict:
    """ชั้นตรวจความครบแบบเดียวกับ flow หลัก (sections/coverage.py: check_dataset) แก้ ``doc`` ในที่ คืนสรุปไว้แสดง:
    1. ตัวอ่านเสริมบน CPU อ่านภาพย่อยซ้ำ ชี้ส่วนที่มียอดเงิน/วันที่/รหัสยาวที่ตัวอ่านหลักไม่เห็น
    2. ส่วนที่ถูกชี้และหาจุดแยกได้: ตัวอ่านหลักอ่านครึ่งซ้าย/ขวาใน worker (GPU) ใช้ผลเมื่อค่าที่ขาดลดลงเท่านั้น
    3. ส่วนที่ยังขาดยอดเงิน/วันที่: ``supplement`` (ข้อความเสริมต่อท้าย .md)."""
    global _check_reader
    cc = cfg.get("coverage_check") or {}
    engine = cc.get("engine", "openthai-text")
    if not cc.get("enabled", True):
        return {"skipped": "ปิดใน config (coverage_check.enabled)"}
    if job["options"]["engine"] == engine:
        return {"skipped": f"ตัวอ่านหลักคือ {engine} เอง"}
    try:
        if _check_reader is None:
            _check_reader = make_reader(engine, cfg)
            _check_reader._load()
    except Exception as e:  # noqa: BLE001 — ไม่มีโมเดล/onnxruntime: ข้าม ไม่ทำให้งานล้ม
        return {"skipped": f"{engine} ใช้ไม่ได้: {type(e).__name__}: {str(e)[:120]}"}
    files = {e["id"]: e["file"] for e in json.loads((d / "sections" / "index.json").read_text(encoding="utf-8"))["sections"]}
    by_id = {s["id"]: s for s in doc["sections"]}
    t0, checks, images, lines = time.perf_counter(), {}, {}, {}
    for s in doc["sections"]:
        if not s.get("text") or s["id"] not in files:
            continue
        images[s["id"]] = cv2.imdecode(np.fromfile(str(d / "sections" / files[s["id"]]), np.uint8), cv2.IMREAD_COLOR)
        r = _check_reader.read(images[s["id"]])  # ผลเต็มของ LineOCR: ข้อความ + กรอบรายบรรทัด/รายคำ (ไว้วาดว่าตัวอ่านหลักอ่านส่วนไหน)
        checks[s["id"]], lines[s["id"]] = r.get("text", ""), r.get("lines", [])
    seconds = round(time.perf_counter() - t0, 1)
    first = {sid: by_id[sid]["text"] for sid in checks}

    # 2) แยกซ้าย/ขวา ส่วนที่ถูกชี้ (สัญญาณใดก็ได้) แล้วให้ตัวอ่านหลักอ่านใหม่ใน worker
    before = {sid: missing_values(by_id[sid]["text"], t) for sid, t in checks.items()}
    rcfg = RegionConfig().cfg
    plan, todo = {}, []
    (d / "split").mkdir(exist_ok=True)
    for sid, m in before.items():
        if not n_missing(m):
            continue
        x = split_column(images[sid], rcfg)
        plan[sid] = {"id": sid, "split": x, "missing_before": n_missing(m)}
        if x is None:
            continue
        for side, part in (("left", images[sid][:, :x]), ("right", images[sid][:, x:])):
            name = f"{sid}_{side}.png"
            cv2.imencode(".png", part)[1].tofile(str(d / "split" / name))
            todo.append({"id": sid, "side": side, "file": name})
            plan[sid][f"{side}_image"] = f"split/{name}"
    split_seconds = None
    if todo:
        (d / "split" / "index.json").write_text(json.dumps(todo, ensure_ascii=False), encoding="utf-8")
        halves: dict[tuple[str, str], str] = {}
        t1 = time.perf_counter()
        run_worker(job, d, "split", ["--engine", job["options"]["engine"]],
                   lambda ev: halves.__setitem__((ev["id"], ev["side"]), ev["text"]) if ev["event"] == "half" else None)
        split_seconds = round(time.perf_counter() - t1, 1)
        for sid, p in plan.items():
            if p["split"] is None or (sid, "left") not in halves or (sid, "right") not in halves:
                continue
            merged = halves[(sid, "left")].strip() + "\n\n" + halves[(sid, "right")].strip()
            after = n_missing(missing_values(merged, checks[sid]))
            p.update(missing_after=after, accepted=after < p["missing_before"],
                     left=halves[(sid, "left")], right=halves[(sid, "right")])
            if p["accepted"]:
                by_id[sid]["text"], by_id[sid]["split"] = merged, p["split"]

    # 3) ส่วนที่ยังขาดยอดเงิน/วันที่ หลังใช้ผลที่แยก: แนบข้อความเสริม
    flagged = []
    for sid, t in checks.items():
        m = review_flags(by_id[sid]["text"], t)
        if m["money"] or m["dates"] or m["tax_ids"]:
            by_id[sid]["supplement"] = {"engine": engine, "text": normalize_digits(t)}
            flagged.append({"id": sid, "money": m["money"], "dates": m["dates"], "tax_ids": m["tax_ids"]})
    # ภาพ: คำของตัวอ่านเสริม (กรอบ) พบ/ไม่พบในข้อความของตัวอ่านหลัก ก่อนแยก และหลังใช้ผลที่แยก
    sections = []
    for sid in checks:
        before_w = word_coverage(lines[sid], first[sid])
        row = {"id": sid, "size": [int(images[sid].shape[1]), int(images[sid].shape[0])], "words": before_w}
        if by_id[sid].get("split"):
            row["words_after"] = word_coverage(lines[sid], by_id[sid]["text"])
        sections.append(row)
    return {"engine": engine, "checked": len(checks), "seconds": seconds, "flagged": flagged,
            "splits": list(plan.values()), "split_seconds": split_seconds, "sections": sections}


def found_in(key: str, value, kind: str | None, lines: list[str]) -> list[int]:
    """เลขบรรทัด (นับจาก 0) ที่ค่านี้ปรากฏ — ไว้ชี้ให้ดูเทียบ ไม่ได้บอกว่า rules หยิบจากบรรทัดไหน (หลายบรรทัดอาจมีค่าเดียวกัน)."""
    if value in (None, ""):
        return []
    try:
        if isinstance(value, date) or kind == "date":
            want = value if isinstance(value, date) else date.fromisoformat(str(value))
            hit = lambda ln: want in find_dates(ln)  # noqa: E731
        elif key == "vat_rate" or kind == "percent":
            want = Decimal(str(value)) * 100
            hit = lambda ln: want in find_percents(ln) or Decimal(str(value)) in find_numbers(ln)  # noqa: E731
        elif isinstance(value, Decimal) or kind == "money":
            want = Decimal(str(value))
            hit = lambda ln: want in find_numbers(ln)  # noqa: E731
        elif key.endswith("tax_id") or kind == "tax_id":
            hit = lambda ln: str(value) in re.sub(r"\D", "", ln)  # noqa: E731
        else:
            want = squash(str(value))
            hit = lambda ln: bool(want) and want in squash(ln)  # noqa: E731
    except (ValueError, InvalidOperation):
        return []
    return [i for i, ln in enumerate(lines) if hit(ln)][:6]


class _Collect(logging.Handler):
    """เก็บ warning ของ pipeline ระหว่างสกัด: LLM ล่ม/ตอบผิด schema แล้ว pipeline ถอยไปใช้ rules โดยแค่ log ไว้."""

    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record):
        self.messages.append(record.getMessage())


MODE_LABEL = {"off": "rules", "hybrid": "hybrid", "on": "winner"}


def stage_extract(job: dict, d: Path, cfg: dict) -> None:
    cfg = comb_cfg(cfg, job)
    """ขั้น 8–10 จาก ``build_result`` ตัวเดียวกับคำสั่ง extract ``options.llm``: off = rules ล้วน · hybrid · on (winner) เหมือน ``extract --llm``
    · all = สกัดทั้งสามแบบเทียบกัน แบบที่ใช้กับขั้นตรวจ/JSON เลือกสลับได้ในหน้าเว็บ (``use_result``) ค่าตั้งต้น rules
    เมื่อใช้ LLM สกัดแบบ rules ล้วนด้วยเสมอ (ไม่ถึงวินาที) ไว้แสดงว่า LLM เปลี่ยนค่าไหน."""
    md = job_stage(job, "text")["data"]["markdown"]
    ocr = job_stage(job, "ocr")["data"]
    mode = job["options"].get("llm", "off")
    engine = job["options"]["engine"]
    base = FinanceOCRPipeline(cfg, engine=engine)
    lines = base.lines_from_raw(md)
    confs = [r["confidence"] for r in ocr["sections"] if r.get("confidence") is not None]
    extra = [base._incomplete_check()] if any(r.get("truncated") for r in ocr["sections"]) else []
    args = (job["file"], 1, lines, md, sum(confs) / len(confs) if confs else None, extra)
    modes = list(LLM_MODES) if mode == "all" else list(dict.fromkeys(["off", mode]))
    results = {}
    for m in modes:
        pipe = base if m == "off" else FinanceOCRPipeline(cfg, engine=engine, use_llm=True, strategy="hybrid" if m == "hybrid" else "winner")
        collect, logger = _Collect(), logging.getLogger("fin_extractor.pipeline")
        logger.addHandler(collect)
        t = time.perf_counter()
        try:
            res = pipe.build_result(*args, comb_reads=job.get("comb_reads"))
        finally:
            logger.removeHandler(collect)
        results[m] = {"res": res, "seconds": round(time.perf_counter() - t, 1), "errors": collect.messages}
    job["extract_ctx"] = {"lines": lines, "results": results, "dir": str(d), "model": cfg["llm_extractor"]["model"]}
    use_result(job, "off" if mode == "all" else mode)


def _flat_str(res) -> dict[str, str]:
    return {k: "" if v is None else str(v) for k, v in flatten(res.data).items()}


def _not_in_text(res) -> list[str]:
    return [k for k, rv in res.review.items() if any("ไม่ปรากฏในข้อความ" in x for x in rv.reasons)]


def compare_modes(ctx: dict) -> dict | None:
    """ตารางเทียบผลทุกแบบที่สกัดไว้: สรุปต่อแบบ + ค่ารายฟิลด์ (เฉพาะฟิลด์แกนกลาง/ประจำชนิด ไม่รวม remark)."""
    results = ctx["results"]
    if len(results) < 2:
        return None
    flats = {m: _flat_str(r["res"]) for m, r in results.items()}
    keys = [k for k in dict.fromkeys(k for f in flats.values() for k in f) if not k.startswith("remark[")]
    summary = []
    for m, r in results.items():
        res = r["res"]
        summary.append({"mode": m, "label": MODE_LABEL[m], "status": res.status, "missing": len(res.missing_fields),
                        "pass": sum(c.passed is True for c in res.checks), "fail": sum(c.passed is False for c in res.checks),
                        "not_in_text": _not_in_text(res), "from_llm": [k for k, rv in res.review.items() if rv.source == "llm"],
                        "rejected": [x.model_dump() for x in res.rejected], "seconds": r["seconds"], "errors": r["errors"]})
    rows = []
    for k in keys:
        cells = {m: {"value": flats[m].get(k, ""), "source": (results[m]["res"].review[k].source if k in results[m]["res"].review else None) or "rules",
                     "level": results[m]["res"].review[k].level if k in results[m]["res"].review else None} for m in results}
        rows.append({"key": k, "cells": cells, "differs": len({c["value"] for c in cells.values()}) > 1})
    rows.sort(key=lambda r: not r["differs"])  # ฟิลด์ที่ได้ค่าต่างกันขึ้นก่อน
    return {"modes": list(results), "summary": summary, "rows": rows}


def use_result(job: dict, mode: str) -> None:
    """ตั้งขั้น 8–10 จากผลของแบบ ``mode`` ที่สกัดไว้แล้ว (ไม่สกัดใหม่ ไม่เรียก LLM) ใช้ทั้งตอนจบขั้นสกัดและตอนผู้ใช้สลับแบบ."""
    ctx = job["extract_ctx"]
    cfg = comb_cfg(load_config(), job)
    d, lines = Path(ctx["dir"]), ctx["lines"]
    pipe = FinanceOCRPipeline(cfg, engine=job["options"]["engine"])
    entry = ctx["results"][mode]
    res = entry["res"]
    llm_info = None
    if mode != "off":
        rules = ctx["results"]["off"]["res"]
        before, after = flatten(rules.data), flatten(res.data)
        llm_info = {"mode": mode, "model": ctx["model"], "seconds": entry["seconds"],
                    "errors": entry["errors"], "rules_status": rules.status,
                    "changes": [{"key": k, "rules": "" if before.get(k) is None else str(before.get(k)),
                                 "final": "" if after.get(k) is None else str(after.get(k)),
                                 "source": (res.review[k].source if k in res.review else None) or "rules"}
                                for k in dict.fromkeys([*before, *after]) if str(before.get(k)) != str(after.get(k))
                                and not (k.startswith("remark[") and (res.review[k].source if k in res.review else None) != "llm")],  # remark ของ rules แค่เลื่อนลำดับ (dedupe) ไม่ใช่การเปลี่ยนค่า
                    "rejected": [r.model_dump() for r in res.rejected]}
    data = res.data
    profile = pipe.profile_for(data)
    sq = squash("\n".join(lines))
    kinds = {DOC_PREFIX + f.key: f.type for f in profile.fields}
    labels = {**profile.party_labels(), **{DOC_PREFIX + f.key: f.label for f in profile.fields}}
    flat = flatten(data)
    fields = [{"key": k, "label": labels.get(k), "value": str(v), "found": found_in(k, v, kinds.get(k), lines),
               "source": (res.review[k].source if k in res.review else None) or "rules"} for k, v in flat.items()]
    out = json.loads(res.model_dump_json())
    (d / "result.json").write_text(res.model_dump_json(indent=2), encoding="utf-8")

    with state_lock:  # ขั้น 8–10 ปรากฏพร้อมกัน หน้าเว็บจะไม่เห็นผลสกัดที่ยังไม่มีระดับหลักฐาน
        set_stage(job, "extract", "done", {
            "profile": {"name": profile.name, "title": profile.title,
                        "matched": [a for a in profile.aliases if squash(a) and squash(a) in sq],
                        "required": list(profile.required), "primary_amount": profile.primary_amount,
                        "not_applicable": sorted(profile.not_applicable), "checks": list(profile.checks) if profile.checks else None,
                        "fields": [{"key": f.key, "label": f.label, "type": f.type} for f in profile.fields]},
            "document_type": data.document_type, "fields": fields, "items": out["data"]["items"], "remark": out["data"]["remark"],
            "lines": lines, "llm": llm_info, "used": mode, "compare": compare_modes(ctx),
        })
        checks = res.checks
        primary = profile.primary_amount
        na = set(profile.not_applicable)
        has_primary = not primary or primary in na or flat.get(primary) not in (None, "")
        set_stage(job, "validate", "done", {
            "checks": out["checks"], "evidence": out["review"], "missing": res.missing_fields, "status": res.status,
            "rules": [
                {"rule": f"มียอดหลัก ({primary or 'ไม่กำหนด'})", "ok": has_primary, "fail_to": "incomplete"},
                {"rule": "ฟิลด์ที่ต้องมีครบ", "ok": not res.missing_fields, "fail_to": "check"},
                {"rule": "ไม่มี check ที่ไม่ผ่าน", "ok": all(c.passed is not False for c in checks), "fail_to": "check"},
                {"rule": "มี check ที่ผ่านอย่างน้อย 1 ข้อ", "ok": any(c.passed is True for c in checks), "fail_to": "check"},
            ],
        })
        set_stage(job, "decision", "done", SD.decision_view(out, dm_options(cfg)))
        set_stage(job, "handoff", "done", SD.handoff_view(out, cfg, job["options"]["engine"], job_stage(job, "ocr")["data"]["sections"]))
        set_stage(job, "result", "done", {"json": out, "path": (d / "result.json").relative_to(ROOT).as_posix()})
        text_lines = job_stage(job, "text")["data"]["lines"]
        sections = {f["key"]: sorted({text_lines[i]["section"] for i in f["found"] if text_lines[i]["section"]}) for f in fields}
        original = {k: "" if v is None else str(v) for k, v in flat.items()}
        extra_checks = [c for c in res.checks if c.name == "reader_complete"]
        sources = {k: rv.source for k, rv in res.review.items() if rv.source}  # llm / ตัวอ่านเสริม: คงไว้ตอนตรวจใหม่หลังคนแก้
        job["review_ctx"] = {"engine": job["options"]["engine"], "lines": lines, "extra": [c.model_dump() for c in extra_checks],
                             "base": out, "sections": sections, "original": original, "sources": sources}
        set_stage(job, "review", "done", R.build(pipe, data, lines, extra_checks, set(), sections, original, sources))


# ---------------------------------------------------------------- ขั้นที่รันใน worker (โหลดโมเดล)

def run_worker(job: dict, d: Path, stage: str, args: list[str], on_event) -> None:
    cmd = [sys.executable, "-X", "utf8", str(WORKER), stage, str(d), *args]
    log = (d / f"worker_{stage}.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8", errors="replace", cwd=ROOT)
    with state_lock:
        job["proc"] = proc
    err = None
    for raw in proc.stdout:
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue  # ข้อความของ library ที่พิมพ์ลง stdout
        if ev.get("event") == "error":
            err = ev["error"]
        else:
            on_event(ev)
    proc.wait()
    log.close()
    with state_lock:
        job.pop("proc", None)
    if job.get("cancelled"):
        raise StageError("หยุดโดยผู้ใช้")
    if err or proc.returncode:
        tail = (d / f"worker_{stage}.log").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-8:]
        raise StageError((err or f"worker จบด้วยรหัส {proc.returncode}") + ("\n" + "\n".join(tail) if tail else ""))


def stage_preprocess(job: dict, d: Path, cfg: dict) -> dict:
    out: dict = {}
    o = job["options"]["orientation"]

    def on_event(ev):
        if ev["event"] == "done":
            out.update({k: v for k, v in ev.items() if k != "event"})

    run_worker(job, d, "preprocess", [] if o == "auto" else ["--orientation", str(o)], on_event)
    return out


def stage_ocr(job: dict, d: Path, cfg: dict) -> dict:
    index = json.loads((d / "sections" / "index.json").read_text(encoding="utf-8"))["sections"]
    data = {"engine": job["options"]["engine"], "reader": None, "load_seconds": None, "total": len(index), "current": None, "sections": []}
    set_stage(job, "ocr", "running", data)

    def on_event(ev):
        with state_lock:
            if ev["event"] == "loaded":
                data.update(reader=ev["reader"], load_seconds=ev["seconds"])
            elif ev["event"] == "start":
                data["current"] = ev["id"]
            elif ev["event"] == "section":
                data["sections"].append({k: v for k, v in ev.items() if k != "event"})
                data["current"] = None
            job["rev"] += 1

    run_worker(job, d, "ocr", ["--engine", job["options"]["engine"]], on_event)
    return data


# ---------------------------------------------------------------- งาน

def job_stage(job: dict, key: str) -> dict:
    return next(s for s in job["stages"] if s["key"] == key)


def set_stage(job: dict, key: str, status: str, data: dict | None = None, **extra) -> None:
    with state_lock:
        s = job_stage(job, key)
        s["status"] = status
        if data is not None:
            s["data"] = data
        s.update(extra)
        job["rev"] += 1


RUNNERS = {"input": stage_input, "preprocess": stage_preprocess, "layout": stage_layout, "comb": stage_comb, "crops": stage_crops,
           "ocr": stage_ocr, "text": stage_text}


def run_job(job: dict) -> None:
    d = Path(job["dir"])
    cfg = load_config()
    try:
        for key, _title in STAGES:
            if key in ("validate", "decision", "review", "handoff", "result"):
                continue  # เขียนพร้อมกับ extract
            set_stage(job, key, "running", started=time.time())
            t = time.perf_counter()
            try:
                if key == "extract":
                    stage_extract(job, d, cfg)
                else:
                    set_stage(job, key, "done", RUNNERS[key](job, d, cfg))
            except StageError as e:
                set_stage(job, key, "error", error=str(e))
                return
            except Exception as e:  # noqa: BLE001 — แสดงบนหน้าเว็บ ไม่ให้เธรดตายเงียบ
                set_stage(job, key, "error", error=f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}")
                return
            set_stage(job, key, job_stage(job, key)["status"], seconds=round(time.perf_counter() - t, 2))
    finally:
        write_timings(job)
        with state_lock:
            job["finished"] = True
            job["rev"] += 1
        run_lock.release()


def write_timings(job: dict) -> None:
    """เวลาแต่ละขั้นของงานนี้ลง ``timings.json`` ในโฟลเดอร์งาน (``latency_summary`` เอาไปเฉลี่ย) งานที่ไม่จบครบทุกขั้นเขียน ok=false."""
    try:
        o = job_stage(job, "ocr").get("data") or {}
        rec = {"file": job["file"], "engine": job["options"].get("engine"), "llm": job["options"].get("llm"),
               "ok": all(s["status"] == "done" for s in job["stages"]),
               "stages": {s["key"]: s["seconds"] for s in job["stages"] if s.get("seconds") is not None},
               "load_seconds": o.get("load_seconds") or 0, "sections": len(o.get("sections") or [])}
        (Path(job["dir"]) / "timings.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:  # noqa: BLE001 — วัดเวลาไม่ได้ต้องไม่ทำให้งานล้ม
        logging.getLogger(__name__).exception("write_timings")


def latency_summary(engine: str | None = None) -> dict:
    """เวลาเฉลี่ยต่อเอกสารจากงานที่เคยรันจบทุกขั้น (``timings.json``) แยกตามตัวอ่านและโหมดสกัด ``engine`` ให้กรองเฉพาะตัวอ่านนั้น."""
    base = DataPaths(load_config()).root / "etc" / "demo"
    groups: dict[tuple, list[dict]] = {}
    for f in base.glob("*/timings.json"):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if r.get("ok") and (engine is None or r.get("engine") == engine):
            groups.setdefault((r.get("engine"), r.get("llm")), []).append(r)
    out = []
    for (eng, llm), rs in sorted(groups.items(), key=lambda kv: str(kv[0])):
        totals = sorted(sum(r["stages"].values()) for r in rs)
        no_load = sorted(sum(r["stages"].values()) - r.get("load_seconds", 0) for r in rs)
        keys = {k for r in rs for k in r["stages"]}
        out.append({"engine": eng, "llm": llm, "n": len(rs), "mean": round(sum(totals) / len(rs), 1), "median": round(totals[len(rs) // 2], 1),
                    "mean_no_load": round(sum(no_load) / len(rs), 1),
                    "stages": {k: round(sum(r["stages"].get(k, 0) for r in rs) / len(rs), 1) for k in keys}})
    return {"groups": out}


def review_eval(original: dict[str, str], final: dict[str, str], items_edited: bool) -> dict:
    """ความแม่นยำรายช่องของระบบเทียบกับค่าสุดท้ายที่คนยืนยัน/แก้ (ไม่ใช่เฉลยอิสระ: ช่องที่ไม่ได้แก้นับว่าคนยืนยันว่าถูก)
    นับด้วย ``groundtruth.outcome`` ชุดเดียวกับ ``score_groundtruth.py`` รายการสินค้านับเป็น 1 ช่อง (``items``)."""
    keys = [k for k in {**original, **final} if not k.startswith(("items[", "remark["))]
    out = {k: GT.outcome(final.get(k), original.get(k), k) for k in keys}
    if any(k.startswith("items[") for k in {**original, **final}):
        out["items"] = "wrong" if items_edited else "correct"
    summary = GT.summarize([out])
    return {**summary, "bad": sorted(k for k, v in out.items() if v in ("wrong", "missed", "spurious"))}


def new_job(name: str, body: bytes, options: dict) -> dict:
    cfg = load_config()
    jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    d = DataPaths(cfg).root / "etc" / "demo" / jid
    d.mkdir(parents=True)
    (d / f"source{Path(name).suffix.lower()}").write_bytes(body)
    job = {"id": jid, "file": name, "dir": str(d), "options": options, "rev": 0, "finished": False, "created": time.time(),
           "stages": [{"key": k, "title": t, "status": "pending", "data": None} for k, t in STAGES]}
    (d / "options.json").write_text(json.dumps({"file": name, **options}, ensure_ascii=False, indent=1), encoding="utf-8")
    JOBS[jid] = job
    threading.Thread(target=run_job, args=(job,), daemon=True).start()
    return job


def public(job: dict) -> dict:
    return {k: v for k, v in job.items() if k not in ("proc", "dir", "review_ctx", "extract_ctx", "comb_img", "comb_map", "comb_boxes", "comb_reads", "comb_hints")}


def review_request(job: dict, edits: dict, save: bool = False) -> dict:
    """ตรวจใหม่จากค่าที่คนแก้ (``edits`` = {คีย์แบบ flatten: ค่า}) ไม่ OCR ไม่สกัดใหม่ ``save`` = เขียน corrected.json + edits.json ในโฟลเดอร์งาน."""
    ctx = job["review_ctx"]
    cfg = load_config()
    pipe = FinanceOCRPipeline(cfg, engine=ctx["engine"], use_llm=False)
    base_items = [{k: "" if it.get(k) is None else str(it.get(k)) for k in R.ITEM_KEYS} for it in ctx["base"]["data"]["items"]]
    edits = {k: v for k, v in edits.items()  # เก็บเฉพาะที่ต่างจากผลของระบบจริง (แก้แล้วแก้กลับ = ไม่นับ)
             if (v != base_items if k == "items" else str(v if v is not None else "").strip() != ctx["original"].get(k, ""))}
    data, errors = R.apply_edits(ctx["base"]["data"], edits)
    if data is None:
        return {"errors": errors}
    extra = [ValidationCheck(**c) for c in ctx["extra"]]
    out = R.build(pipe, data, ctx["lines"], extra, set(edits), ctx["sections"], ctx["original"], ctx.get("sources"), ctx.get("comb_hints"), ctx.get("comb_signals"))
    if save:
        d = Path(job["dir"])
        res = R.corrected_result(ctx["base"], pipe, data, ctx["lines"], extra, set(edits), ctx.get("sources"), ctx.get("comb_hints"), ctx.get("comb_signals"))
        (d / "corrected.json").write_text(res.model_dump_json(indent=2), encoding="utf-8")
        log = [{"key": k, "before": (base_items if k == "items" else ctx["original"].get(k) or None), "after": v} for k, v in edits.items()]
        # ระดับ/check ของทุกช่องก่อนแก้ ไว้นับว่าช่องแต่ละระดับถูกแก้บ่อยแค่ไหน (scripts/eval/edit_rates.py) ช่องที่ไม่อยู่ใน edits = คนตรวจแล้วไม่แก้
        base = ctx["base"]
        (d / "edits.json").write_text(json.dumps({
            "file": job["file"], "mode": (job_stage(job, "extract").get("data") or {}).get("used"),
            "profile": base["data"].get("document_profile"), "edits": log,
            "review": {k: {"level": v["level"], "source": v.get("source")} for k, v in base["review"].items()},
            "checks": [{"name": c["name"], "passed": c["passed"], "fields": c.get("fields", [])} for c in base["checks"]],
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        out["saved"] = {"corrected": "corrected.json", "edits": "edits.json", "count": len(log)}
        final = {k: "" if v is None else str(v) for k, v in flatten(data).items()}
        out["eval"] = review_eval(ctx["original"], final, "items" in edits)
    return out


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # ไม่พิมพ์ทุกคำขอ (มีชื่อไฟล์เอกสาร)
        pass

    def send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json(self, obj, code: int = 200) -> None:
        self.send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            return self.send(200, PAGE, "text/html; charset=utf-8")
        if path == "/api/info":
            return self.json({"engines": DEMO_ENGINES, "default_engine": DEFAULT_ENGINE, "default_llm": DEFAULT_LLM,
                              "decision_model": {"default": bool((load_config().get("decision_model") or {}).get("enabled")),
                                                "model_present": (ROOT / (load_config().get("decision_model") or {}).get("model", "models/OpenThai-SystemOne")).is_dir()}, "llm_modes": LLM_MODES, "llm_model": load_config()["llm_extractor"]["model"],
                              "busy": run_lock.locked(), "exts": sorted(SUPPORTED_EXTS), "code": CODE_VERSION})
        if path == "/api/latency":
            return self.json(latency_summary(parse_qs(urlparse(self.path).query).get("engine", [None])[0]))
        if m := re.fullmatch(r"/font/(Sarabun-(?:Regular|Bold)\.ttf)", path):
            return self.send(200, (FONTS / m.group(1)).read_bytes(), "font/ttf")
        if m := re.fullmatch(r"/api/job/([\w-]+)", path):
            job = JOBS.get(m.group(1))
            if not job:
                return self.json({"error": "ไม่พบงาน"}, 404)
            with state_lock:
                body = json.dumps(public(job), ensure_ascii=False, default=str)
            return self.send(200, body.encode("utf-8"), "application/json; charset=utf-8")
        if m := re.fullmatch(r"/api/job/([\w-]+)/field-evidence", path):  # อ่าน JSON อย่างเดียว (CPU ไม่ OCR ไม่ใช้ล็อกงาน)
            job = JOBS.get(m.group(1))
            if not job:
                return self.json({"error": "ไม่พบงาน"}, 404)
            with state_lock:
                v = job_stage(job, "validate").get("data")
                v = json.loads(json.dumps(v, default=str)) if v else None
            if not v:
                return self.json({"error": "ยังไม่มีขั้นตรวจ"}, 404)
            ds = parse_qs(urlparse(self.path).query).get("dataset", ["finance_doc_scan"])[0]
            rp = DataPaths(load_config()).root / "etc" / "field_evidence" / slug(ds) / "report.json"
            rep = load_report(rp)
            n_edit_docs, edit_by = edit_counts(DataPaths(load_config()).root / "etc" / "demo")  # edits.json ที่ผู้ตรวจบันทึก (ถ้ามี)
            f = checksum_false_pass()
            return self.json({"rows": explain_fields(v["evidence"], v["checks"], rep, edit_by, f), "report": bool(rep), "dataset": ds,
                              "edit_docs": n_edit_docs, "note": NOTE_TH, "f": {k: f[k] for k in ("single_digit", "random", "n_ids", "n_random", "seed")},
                              "f_by_position": f["by_position"],
                              "n_pages": ((rep or {}).get("summary") or {}).get("n_pages"),
                              "command": f"python -X utf8 scripts/eval/field_evidence_report.py {ds}"})
        if m := re.fullmatch(r"/api/job/([\w-]+)/comb/(json|overlay|crop)", path):  # ตัวเลื่อนของขั้นกรอบเลข: หาใหม่จากภาพ final ของงานนี้ (CPU)
            job = JOBS.get(m.group(1))
            if not job or not (Path(job["dir"]) / "final.png").is_file():
                return self.json({"error": "งานนี้ยังไม่มีภาพ final"}, 404)
            try:
                body, ctype = comb_request(job, parse_qs(urlparse(self.path).query), m.group(2))
            except (KeyError, ValueError) as e:
                return self.json({"error": f"คำขอไม่ถูกต้อง: {e!r}"}, 400)
            return self.send(200, body, ctype)
        if m := re.fullmatch(r"/job/([\w-]+)/(.+)", path):
            job = JOBS.get(m.group(1))
            if job:
                base = Path(job["dir"]).resolve()
                f = (base / unquote(m.group(2))).resolve()
                if f.is_file() and base in f.parents:  # กันพาธออกนอกโฟลเดอร์งาน
                    return self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.json({"error": "not found"}, 404)

    def do_POST(self):
        url = urlparse(self.path)
        if url.path == "/api/run":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            name = Path(unquote(self.headers.get("X-Filename", "upload"))).name
            size = int(self.headers.get("Content-Length", 0))
            if Path(name).suffix.lower() not in SUPPORTED_EXTS:
                return self.json({"error": f"ไม่รองรับไฟล์ชนิดนี้ (ใช้ได้: {', '.join(sorted(SUPPORTED_EXTS))})"}, 400)
            if not 0 < size <= MAX_UPLOAD:
                return self.json({"error": f"ขนาดไฟล์ต้องไม่เกิน {MAX_UPLOAD // 2**20} MB"}, 400)
            body = self.rfile.read(size)
            engine, llm = q.get("engine", DEFAULT_ENGINE), q.get("llm", DEFAULT_LLM)
            dm = q.get("dm") if q.get("dm") in ("on", "off") else None  # decision model (CPU, ทดลอง) ไม่ระบุ = ตาม config
            if engine not in DEMO_ENGINES or llm not in (*LLM_MODES, "all"):
                return self.json({"error": "ตัวเลือกไม่ถูกต้อง"}, 400)
            if not run_lock.acquire(blocking=False):
                return self.json({"error": "มีงานกำลังรันอยู่ รอให้เสร็จก่อน (รันทีละงานเพื่อไม่ให้ GPU รับงานซ้อน)"}, 409)
            try:
                job = new_job(name, body, {"engine": engine, "llm": llm, "decision_model": dm, **FLOW_DEFAULTS})
            except Exception:
                run_lock.release()
                raise
            return self.json({"id": job["id"]})
        if m := re.fullmatch(r"/api/job/([\w-]+)/review(/save)?", url.path):
            job = JOBS.get(m.group(1))
            if not job or "review_ctx" not in job:
                return self.json({"error": "งานนี้ยังไม่มีผลสกัด"}, 404)
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            return self.json(review_request(job, body.get("edits") or {}, save=bool(m.group(2))))
        if m := re.fullmatch(r"/api/job/([\w-]+)/use", url.path):  # สลับแบบสกัดที่ใช้กับขั้นตรวจ/JSON (ผลที่สกัดไว้แล้ว)
            job = JOBS.get(m.group(1))
            mode = parse_qs(url.query).get("mode", [""])[0]
            if not job or "extract_ctx" not in job or mode not in job["extract_ctx"]["results"]:
                return self.json({"error": "ไม่มีผลของแบบนี้"}, 404)
            use_result(job, mode)
            return self.json({"ok": True})
        if m := re.fullmatch(r"/api/job/([\w-]+)/comb/read", url.path):  # ปุ่ม "อ่านเลขจากช่องกรอบเลข (CPU)": กดเอง ทีละงาน
            job = JOBS.get(m.group(1))
            if not job or not (Path(job["dir"]) / "final.png").is_file():
                return self.json({"error": "งานนี้ยังไม่มีภาพ final"}, 404)
            if not run_lock.acquire(blocking=False):
                return self.json({"error": "มีงานกำลังรันอยู่ รอให้เสร็จก่อน"}, 409)
            try:
                return self.json(comb_read_request(job, parse_qs(url.query)))
            except Exception as e:  # noqa: BLE001 — โมเดลหาย/ภาพเสีย: บอกหน้าเว็บ ไม่ให้เซิร์ฟเวอร์ล้ม
                logging.getLogger(__name__).exception("comb_read")
                return self.json({"error": f"{type(e).__name__}: {e}"}, 500)
            finally:
                run_lock.release()
        if m := re.fullmatch(r"/api/job/([\w-]+)/cancel", url.path):
            job = JOBS.get(m.group(1))
            if job and (proc := job.get("proc")):
                job["cancelled"] = True
                proc.kill()
            return self.json({"ok": True})
        self.json({"error": "not found"}, 404)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8766)
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"เปิด http://127.0.0.1:{args.port}  (ผลแต่ละงานที่ data/etc/demo/) Ctrl+C เพื่อปิด", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
