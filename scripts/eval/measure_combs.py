"""วัดผู้สมัครช่องกรอบเลขบนภาพ final ของทุกหน้า (CPU อ่านแค่ PNG) พิมพ์ตาราง + บันทึก thumbnail ให้ผู้ใช้ติ๊กกรอบเลขจริง (เฟส 0 ของแผนกรอบเลข ดู docs/03-regions.md)

    python scripts/eval/measure_combs.py data/02_preprocess/finance_doc_scan/default/final [--only 1306 ...] [--out DIR] [--min-pieces 4]"""
from __future__ import annotations

import argparse
from pathlib import Path

from fin_extractor.config import load_config
from fin_extractor.io import read_image, save_image
from fin_extractor.sections.build import page_images
from fin_extractor.sections.regions import comb_measure as cm
from fin_extractor.sections.regions.run import RegionConfig
from fin_extractor.stages import read_meta

SCRATCH = Path("data/etc/combs")  # thumbnail ของผู้สมัครกรอบเลข (ตั้งใหม่ได้ด้วย --out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("final")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", default=str(SCRATCH))
    ap.add_argument("--min-pieces", type=int, default=4, help="จำนวนเส้นคั่นขั้นต่ำที่พิมพ์ (measure ใช้ 2 แต่ตารางจะรกด้วยเส้นตัวอักษร)")
    ap.add_argument("--min-len", type=int, default=15, help="ความยาวชิ้นเส้นตั้งขั้นต่ำ px (ตัวกรองสำรวจของ measure)")
    ap.add_argument("--min-pitch", type=float, default=0, help="พิมพ์เฉพาะผู้สมัครที่ pitch กลางไม่ต่ำกว่านี้ (px)")
    a = ap.parse_args()
    rc, cfg, out = RegionConfig(), load_config(), Path(a.out)
    for stem, path in page_images(Path(a.final)).items():
        if a.only and not any(stem.endswith(o) for o in a.only):
            continue
        src_dpi = cfg["loader"]["pdf_dpi"] * float(read_meta(path).get("scale", 1.0))
        img = cm.normalize(read_image(path), src_dpi, rc.cfg)
        cands = [c for c in cm.measure(img, min_len=a.min_len)
                 if c["n_dividers"] >= a.min_pieces and sorted(c["pitch"])[len(c["pitch"]) // 2] >= a.min_pitch]
        ex = cm.existing_structure(img, rc.cfg) if cands else None
        print(f"{stem[-4:]}: {len(cands)} ผู้สมัคร (ภาพ {img.shape[1]}x{img.shape[0]})")
        for k, c in enumerate(cands):
            cmp = cm.compare_existing(c, ex)
            print(f"  [{k}] bbox={c['bbox']} n_div={c['n_dividers']} pitch_med={sorted(c['pitch'])[len(c['pitch']) // 2]} "
                  f"cell={c['cell_w']}x{c['cell_h']} thick={c['div_thickness']} top/bot_rule={c['top_rule_frac']}/{c['bottom_rule_frac']} "
                  f"comps={c['cell_components']} on_vline={cmp['n_on_vline']} in_tables={cmp['in_tables']} regions={cmp['regions']}")
            save_image(out / f"{stem}_{k}.png", cm.thumbnail(img, c["bbox"]))


if __name__ == "__main__":
    main()
