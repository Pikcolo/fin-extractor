"""นับความผิดปกติเชิงโครงสร้างของข้อความที่ตัวอ่านตอบ ในทุกท่อนของ .chunks.json (CPU อ่านไฟล์ข้อความที่เก็บไว้ ไม่ใช้ GPU ไม่อ่านภาพ)
ไม่มีเฉลย: นับว่า "เจอรูปที่ผิดปกติกี่จุด" ไม่ได้บอกว่าอ่านผิดกี่จุด · ใช้ดูก่อนว่าคุ้มต่อกับการอ่านซ้ำไหม

    python -X utf8 scripts/eval/script_check_report.py data/04_ocr/finance_doc_scan/openthai/regions-luma [--examples 5]"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from fin_extractor.validation.script_check import scan

KINDS = ("alien", "thai_orphan", "latin_in_thai", "thai_latin_mix")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="โฟลเดอร์ที่มี <ไฟล์>/*.chunks.json (เช่น data/04_ocr/<ชุด>/<engine>/<variant>)")
    ap.add_argument("--examples", type=int, default=5, help="จำนวนตัวอย่างโทเคนต่อชนิด")
    a = ap.parse_args()
    per_doc: dict[str, Counter] = {}
    examples: dict[str, list[str]] = defaultdict(list)
    n_chunks = n_tokens = 0
    for path in sorted(Path(a.root).glob("*/*.chunks.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        c = per_doc.setdefault(doc.get("source", path.stem), Counter())
        for ch in doc["chunks"]:
            n_chunks += 1
            hits = scan(ch["text"])
            for h in hits:
                c[h.kind] += 1
                if len(examples[h.kind]) < a.examples and h.token not in examples[h.kind]:
                    examples[h.kind].append(f"{h.token}  ({ch['section']} {ch['kind']}, {path.parent.name[-4:]})")
    print(f"{len(per_doc)} เอกสาร {n_chunks} ท่อน")
    print(f"{'เอกสาร':<12}" + "".join(f"{k:>16}" for k in KINDS))
    for src, c in per_doc.items():
        print(f"{src[-8:]:<12}" + "".join(f"{c[k]:>16}" for k in KINDS))
    tot = Counter()
    for c in per_doc.values():
        tot.update(c)
    print(f"{'รวม':<12}" + "".join(f"{tot[k]:>16}" for k in KINDS))
    for k in KINDS:
        if examples[k]:
            print(f"\n[{k}] ตัวอย่าง:")
            for e in examples[k]:
                print("  ", e)


if __name__ == "__main__":
    main()
