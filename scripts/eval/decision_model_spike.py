"""P0 spike ของ decision model OpenThai-SystemOne (docs/08): จำแนกชนิดเอกสาร (T1) จากข้อความ OCR ที่เก็บไว้ **บน CPU เท่านั้น ไม่ OCR ใหม่ ไม่ใช้ GPU**

    .venv/Scripts/python -X utf8 scripts/eval/decision_model_spike.py finance_doc_scan [--lines 12] [--only 3]

ถามด้วยตัวเลือก = ชนิดใน ``document_kinds`` + โปรไฟล์ใน ``document_types`` (คำอธิบายตัวเลือกคือ alias/title ที่มีใน config) ทุกลำดับของ ``orders``
(ลำดับตัวเลือกเปลี่ยนคำตอบได้ ตาม model card) แล้วเฉลี่ยความน่าจะเป็น รายงานเป็น **จำนวนใบ** ไม่ใช่เปอร์เซ็นต์ความแม่นยำ:
- เสถียร = ทุกลำดับเลือกเหมือนกัน
- เข้ากันกับชนิดที่ผู้ใช้ระบุ (``doc_types.json``) = alias/title ของตัวเลือกปรากฏในข้อความที่ผู้ใช้ระบุ (ชนิดที่ผู้ใช้ระบุมีหลายชนิดในใบเดียวบ่อย จึงไม่ใช่เฉลยตายตัว)
- เทียบกับ ``document_type`` ที่กฎสกัดไว้ด้วยเกณฑ์เดียวกัน
``--lines`` = จำนวนบรรทัดต้นเอกสารที่ป้อน (ค่าตั้งต้นของ spike นี้ ยังไม่ได้ปรับจากผลวัด) ไม่พิมพ์เนื้อเอกสาร พิมพ์เฉพาะรหัสไฟล์ ชื่อชนิด และจำนวน
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fin_extractor.config import load_config  # noqa: E402
from fin_extractor.paths import DataPaths  # noqa: E402


def options(cfg: dict) -> dict[str, str]:
    """ชื่อตัวเลือก → คำอธิบาย (alias แรกของชนิด / title ของโปรไฟล์) ทั้งหมดมาจาก config."""
    out = {k: (v.get("aliases") or [k])[0] for k, v in cfg["document_kinds"].items()}
    out.update({k: v.get("title") or (v.get("aliases") or [k])[0] for k, v in cfg["document_types"].items()})
    return out


def orders(n: int) -> list[list[int]]:
    """ลำดับตัวเลือกที่ถาม: เดิม · กลับด้าน · หมุนครึ่ง (ตัดลำดับที่ซ้ำ)."""
    base = list(range(n))
    out = [base, base[::-1], base[n // 2:] + base[: n // 2]]
    return [o for i, o in enumerate(out) if o not in out[:i]]


def compatible(option: str | None, reference: str, cfg: dict) -> bool:
    if option is None:
        return False
    spec = cfg["document_kinds"].get(option) or cfg["document_types"].get(option) or {}
    needles = [*(spec.get("aliases") or []), *([spec["title"].split(" (")[0]] if spec.get("title") else [])]
    ref = reference.lower()
    return any(n.lower() in ref for n in needles)


def aggregate(runs: list[tuple[dict[str, float], float]], names: list[str]) -> tuple[str, dict[str, float], bool, float]:
    """(คำตอบ, ความน่าจะเป็นเฉลี่ย, เสถียรไหม, abstain สูงสุด)."""
    avg = {k: sum(p.get(k, 0.0) for p, _a in runs) / len(runs) for k in names}
    picks = {max(p, key=p.get) for p, _a in runs}
    return max(avg, key=avg.get), avg, len(picks) == 1, max(a for _p, a in runs)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dataset")
    ap.add_argument("--engine", default="openthai")
    ap.add_argument("--variant", default="regions-luma")
    ap.add_argument("--lines", type=int, default=12, help="จำนวนบรรทัดต้นเอกสารที่ป้อนเป็น state")
    ap.add_argument("--only", type=int, default=None, help="ทดสอบแค่ N ใบแรก")
    ap.add_argument("--model", default="models/OpenThai-SystemOne")
    args = ap.parse_args()

    from fin_extractor.pipeline import FinanceOCRPipeline  # import ช้า จึงไว้หลัง argparse

    cfg = load_config()
    paths = DataPaths(cfg)
    opts = options(cfg)
    names = list(opts)
    ref_file = paths.root / "etc" / "groundtruth" / args.dataset / "doc_types.json"
    reference = json.loads(ref_file.read_text(encoding="utf-8"))["as_given"] if ref_file.exists() else {}

    raw_dir = paths.raw_data(args.engine, args.dataset, args.variant)
    mds = sorted(raw_dir.rglob("*_p1.md"))
    if args.only:
        mds = mds[: args.only]
    if not mds:
        print(f"ไม่พบข้อความ OCR ที่ {raw_dir}", file=sys.stderr)
        return 1

    import torch  # noqa: E402
    from openthai_systemone import Choice, SystemOneClient  # noqa: E402

    t0 = time.perf_counter()
    client = SystemOneClient(str(ROOT / args.model), device="cpu", dtype=torch.float32)  # CPU เท่านั้น (เครื่องเคยดับตอนรัน GPU เต็ม)
    print(f"โหลดโมเดลบน CPU {time.perf_counter() - t0:.1f}s · ตัวเลือก {len(names)} · state {args.lines} บรรทัดแรกต่อใบ · {len(mds)} ใบ", flush=True)

    rows = []
    for md in mds:
        lines = FinanceOCRPipeline.lines_from_raw(md.read_text(encoding="utf-8"))
        state = {"header_lines": lines[: args.lines]}
        t = time.perf_counter()
        runs = []
        for o in orders(len(names)):
            q = Choice(instructions="เอกสารนี้เป็นเอกสารชนิดใด", criteria={names[i]: opts[names[i]] for i in o})
            a = client.system_one(state, {"q": q}).answers["q"]
            runs.append((dict(a.probabilities), float(a.abstain)))
        pick, avg, stable, abstain = aggregate(runs, names)
        stem = md.stem.removesuffix("_p1")
        ref = reference.get(stem[-6:], "")
        rows.append({"id": stem[-4:], "pick": pick, "p": avg[pick], "stable": stable, "abstain": abstain, "ref": ref, "sec": time.perf_counter() - t, "stem": stem})
        print(f"  {stem[-4:]} {pick:26s} p={avg[pick]:.2f} {'เสถียร' if stable else 'ลำดับเปลี่ยนคำตอบ'} abstain≤{abstain:.2f} {rows[-1]['sec']:.1f}s", flush=True)

    ext = paths.final(args.engine, args.dataset, "hybrid", args.variant)
    rules = {}
    for f in ext.rglob("*_p1.json"):
        rules[f.stem.removesuffix("_p1")] = json.loads(f.read_text(encoding="utf-8")).get("data", {}).get("document_type")
    n = len(rows)
    with_ref = [r for r in rows if r["ref"]]
    print(f"\nสรุป ({n} ใบ · จำนวนใบ ไม่ใช่เปอร์เซ็นต์ความแม่นยำ)")
    print(f"  คำตอบเสถียรทุกลำดับ: {sum(r['stable'] for r in rows)}/{n}")
    print(f"  เวลาเฉลี่ยต่อใบ: {sum(r['sec'] for r in rows) / n:.1f}s (CPU, ถาม {len(orders(len(names)))} ลำดับ)")
    if with_ref:
        print(f"  เข้ากันกับชนิดที่ผู้ใช้ระบุ: โมเดล {sum(compatible(r['pick'], r['ref'], cfg) for r in with_ref)}/{len(with_ref)}"
              f" · กฎ {sum(compatible(rules.get(r['stem']), r['ref'], cfg) for r in with_ref)}/{len(with_ref)} (กฎไม่ระบุชนิด {sum(rules.get(r['stem']) is None for r in with_ref)} ใบ)")
    both = [r for r in rows if rules.get(r["stem"])]
    print(f"  โมเดลตรงกับกฎ (เฉพาะใบที่กฎระบุชนิด): {sum(r['pick'] == rules[r['stem']] for r in both)}/{len(both)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
