"""ขั้นอ่านกรอบเลข (ช่องกรอกเลขทีละหลัก เช่น เลขภาษี 13 ช่อง) ในขั้น ocr ของ ``sections``: หากรอบจากภาพ final ด้วย contour แล้วอ่านทั้งแถวด้วยตัวอ่านบรรทัดบน CPU
(ไม่ใช้ GPU) เก็บผลไว้ข้างข้อความดิบเป็น ``<ไฟล์>_p1.combs.json`` ให้ขั้น extract อ่านไปเติมฟิลด์ตามกติกาของ ``pipeline.apply_combs``
และให้ decision engine ได้สัญญาณอ่านอิสระ (ocr_agree)

- ``combs.mode: off`` หรือ ``combs.enabled: false`` = ไม่ทำอะไร · ภาพที่ไม่มีกรอบเลข = ไม่โหลดโมเดล เก็บผลว่าง
- ผลเดิมใช้ต่อได้ถ้าภาพ final ไม่ใหม่กว่า และค่าตั้ง (combs + ตัวอ่าน) ตรงกัน
- ล้มเหลวไม่ทำให้ flow หลักล้ม: ข้ามไฟล์นั้นแล้วพิมพ์เหตุผล (ขั้น extract ทำงานต่อโดยไม่มีผลกรอบเลข)."""

from __future__ import annotations

import dataclasses
import json
import time
from pathlib import Path

from ..extraction.comb_tax_id import CombRead, read_page_combs
from ..io import read_image
from ..paths import DataPaths, doc_dir
from ..pipeline import comb_min_cells, comb_mode
from ..stages import read_meta
from .build import page_images

COMBS_SUFFIX = ".combs.json"


def combs_file(raw_md: Path) -> Path:
    """ไฟล์ผลกรอบเลขของข้อความดิบ ``<ไฟล์>_p1.md`` → ``<ไฟล์>_p1.combs.json`` (โฟลเดอร์เดียวกัน)."""
    return raw_md.with_name(raw_md.stem + COMBS_SUFFIX)


def _signature(cfg: dict) -> str:
    return json.dumps({"combs": cfg.get("combs") or {}, "reader": cfg.get("openthai-text") or {}}, sort_keys=True, ensure_ascii=False)


def _to_json(r: CombRead | None) -> dict | None:
    if r is None:
        return None
    d = dataclasses.asdict(r)
    d.pop("decision", None)  # ตัดสินตอนสกัดตามโปรไฟล์ ไม่เก็บ
    return d


def load_combs(raw_md: Path) -> list[CombRead | None] | None:
    """ผลกรอบเลขของข้อความดิบนี้ · ไม่มีไฟล์ = None (ไม่เคยรันขั้นนี้) · มีไฟล์แต่ไม่พบกรอบ = []."""
    f = combs_file(raw_md)
    if not f.exists():
        return None
    reads = json.loads(f.read_text(encoding="utf-8")).get("reads") or []
    return [None if r is None else CombRead(**{k: v for k, v in r.items() if k in CombRead.__dataclass_fields__}) for r in reads]


def read_dataset_combs(paths: DataPaths, cfg: dict, dataset: str, stems: list[str], engine: str, variant: str,
                       profile: str, redo: bool = False) -> list[dict]:
    """อ่านกรอบเลขของ ``stems`` (ข้ามที่ยังไม่มีข้อความดิบ) → สรุปต่อไฟล์ ``[{"file", "combs", "read"}]``."""
    mode = comb_mode(cfg)
    if mode == "off":
        return []
    from ..sections.regions import comb_measure as cm
    from ..sections.regions.run import RegionConfig

    finals = page_images(paths.preprocess_final(dataset, profile))
    raw_dir = paths.raw_data(engine, dataset, variant)
    sig, reader, summary = _signature(cfg), None, []

    def lazy_reader(img):  # โหลดโมเดลตอนมีกรอบให้อ่านจริงเท่านั้น
        nonlocal reader
        if reader is None:
            from ..readers.cell import cpu_cell_reader

            reader = cpu_cell_reader(cfg)
        return reader(img)

    for stem in stems:
        page = finals.get(stem)
        md = doc_dir(raw_dir, stem, nest=True) / f"{stem}_p1.md"
        if page is None or not md.exists():
            continue
        out = combs_file(md)
        if not redo and out.exists() and out.stat().st_mtime >= page.stat().st_mtime \
                and json.loads(out.read_text(encoding="utf-8")).get("signature") == sig:
            continue
        t0 = time.perf_counter()
        try:
            src_dpi = cfg["loader"]["pdf_dpi"] * float(read_meta(page).get("scale", 1.0))
            img = cm.normalize_map(read_image(page), src_dpi, RegionConfig().cfg)[0]  # ภาพ normalize เหมือนขั้น regions
            reads = read_page_combs(img, lazy_reader, read_labels=mode == "auto", min_cells=comb_min_cells(cfg))
        except Exception as e:  # noqa: BLE001 — ขั้นเสริม: โมเดล/ภาพเสียต้องไม่ล้ม flow หลัก
            print(f"    {stem[-4:]} ข้ามขั้นกรอบเลข ({type(e).__name__}: {str(e)[:120]})", flush=True)
            continue
        out.write_text(json.dumps({"source": stem, "mode": mode, "signature": sig, "reads": [_to_json(r) for r in reads]},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        n_read = sum(r is not None and not r.empty for r in reads)
        summary.append({"file": stem[-4:], "combs": len(reads), "read": n_read})
        print(f"    {stem[-4:]} กรอบเลข พบ {len(reads)} อ่านได้ {n_read} {time.perf_counter() - t0:.1f}s (CPU)", flush=True)
    return summary
