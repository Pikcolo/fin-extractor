"""รายงานหลักฐานรายฟิลด์จากผลสกัดที่มีอยู่ (อ่าน JSON อย่างเดียว ไม่รัน OCR/LLM/GPU) · ตรรกะอยู่ที่ validation/evidence_report.py

    .venv/Scripts/python -X utf8 scripts/eval/field_evidence_report.py <dataset> [--engine openthai] [--variant regions-luma] [--extractor hybrid]

เขียน data/etc/field_evidence/<dataset>/report.md และ report.json และพิมพ์ตารางสรุปทาง stdout
"""

from __future__ import annotations

import argparse
import json

from fin_extractor.config import load_config
from fin_extractor.paths import DataPaths, slug
from fin_extractor.validation.evidence_report import load_pages, page_rows, render_markdown, summarize
from fin_extractor.validation.stats import edit_counts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--engine", default="openthai")
    ap.add_argument("--variant", default="regions-luma")
    ap.add_argument("--extractor", default="hybrid")
    args = ap.parse_args()
    paths = DataPaths(load_config())
    folder = paths.final(args.engine, args.dataset, args.extractor, args.variant)
    pages = load_pages(folder)
    if not pages:
        raise SystemExit(f"ไม่พบผลสกัดใน {folder}")
    rows = [r for name, res in pages for r in page_rows(res, name)]
    summary = summarize(rows)
    out = paths.root / "etc" / "field_evidence" / slug(args.dataset)
    out.mkdir(parents=True, exist_ok=True)
    n_edit_docs, edits = edit_counts(paths.root / "etc" / "demo")
    md = render_markdown(summary, rows, edits, n_edit_docs)
    (out / "report.md").write_text(md, encoding="utf-8")
    (out / "report.json").write_text(json.dumps({"source": str(folder), "summary": summary, "rows": rows, "edit_docs": n_edit_docs}, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
    print(md.split("## รายหน้า")[0])
    print(f"เขียน {out / 'report.md'} · {out / 'report.json'}")


if __name__ == "__main__":
    main()
