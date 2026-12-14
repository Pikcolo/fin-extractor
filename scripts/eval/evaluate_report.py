"""ตารางผลวัดลงเล่ม (เฟส 5): field accuracy + CER + latency ของชุดผลสกัดหนึ่งชุด (ฟังก์ชันอยู่ที่ fin_extractor.evaluation มีเทสต์)

    .venv/Scripts/python scripts/eval/evaluate_report.py <โฟลเดอร์อินพุต> --run openthai/regions-luma/hybrid
        [--cer-ref <โฟลเดอร์ .txt เฉลย> --cer-hyp <โฟลเดอร์ .txt ผลอ่าน>]   ไฟล์ชื่อเดียวกันจับคู่กัน
        [--latency <ไฟล์ตัวเลขวินาที บรรทัดละค่า | JSON ของ GET /tasks/{id} บรรทัดละงาน (อ่าน duration_s)>]

ไม่มีเฉลย CER หรือ latency = รายงานว่าไม่มีข้อมูล ไม่เดา ไม่พิมพ์ค่าฟิลด์ของเอกสาร
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fin_extractor import groundtruth as G  # noqa: E402
from fin_extractor.config import load_config  # noqa: E402
from fin_extractor.doctypes import load_profiles  # noqa: E402
from fin_extractor.evaluation import report  # noqa: E402
from fin_extractor.paths import DataPaths, dataset_of  # noqa: E402


def read_seconds(path: Path) -> list[float]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        out.append(float(json.loads(line)["duration_s"]) if line.startswith("{") else float(line))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("--run", required=True, help="<engine>/<วิธี>/<extractor>")
    ap.add_argument("--include-drafts", action="store_true")
    ap.add_argument("--cer-ref")
    ap.add_argument("--cer-hyp")
    ap.add_argument("--latency")
    args = ap.parse_args()

    cfg = load_config()
    paths, dataset = DataPaths(cfg), dataset_of(args.input)
    profiles = load_profiles(cfg.get("document_types") or {})
    outcomes = []
    for p in sorted(G.gt_dir(paths, dataset).glob("*.json")):
        gt = json.loads(p.read_text(encoding="utf-8"))
        if gt.get("status") != "done" and not args.include_drafts:
            continue
        res = G.load_result(paths, dataset, args.run, p.stem)
        outcomes.append(G.score(gt, res, G.profile_types(profiles, ((res or {}).get("data") or {}).get("document_profile"))))
    pairs = []
    if args.cer_ref and args.cer_hyp:
        for ref in sorted(Path(args.cer_ref).glob("*.txt")):
            hyp = Path(args.cer_hyp) / ref.name
            if hyp.is_file():
                pairs.append((ref.read_text(encoding="utf-8"), hyp.read_text(encoding="utf-8")))
    seconds = read_seconds(Path(args.latency)) if args.latency else []
    print(report(outcomes, pairs, seconds))


if __name__ == "__main__":
    main()
