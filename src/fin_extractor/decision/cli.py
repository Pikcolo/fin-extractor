"""``fin-extractor decide <ไฟล์|โฟลเดอร์ผล> [--out ...]``: รัน decision engine ซ้ำบนผลที่เก็บไว้ (ไม่ OCR ใหม่ ไม่แตะ GPU)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ..schema import ExtractionResult
from .adapter import candidates_for, from_result
from .engine import decide, tighten_status

MANIFEST = "manifest.json"


def result_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    return sorted(p for p in root.rglob("*.json") if p.name != MANIFEST)


def cmd_decide(args, cfg) -> None:
    cfg = {**cfg, "decision": {**(cfg.get("decision") or {}), "disabled_rules": [*(cfg.get("decision") or {}).get("disabled_rules", []), *(args.disable_rule or [])]}}
    mode = args.mode or (cfg["decision"].get("mode") if cfg["decision"].get("mode") in ("shadow", "enabled") else "shadow")
    src = Path(args.path)
    files = result_files(src)
    if not files:
        raise SystemExit(f"ไม่พบไฟล์ผล .json ใน {src}")
    out_root = Path(args.out) if args.out else None
    count: Counter[str] = Counter()
    changed: Counter[str] = Counter()
    for path in files:
        res = ExtractionResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
        cands = {} if args.no_candidates else candidates_for(path)
        res.decision = decide(from_result(res, cfg, cands), cfg, mode)
        old = res.status
        if mode == "enabled":
            res.status = tighten_status(old, res.decision.status)
        count["files"] += 1
        count.update(f"field_{f.confidence}" for f in res.decision.fields.values())
        count.update(f"doc_{res.decision.status}" for _ in (0,))
        if res.decision.status != old:
            changed[f"{old}->{res.decision.status}"] += 1
        if out_root is not None:
            dest = out_root / (path.relative_to(src) if src.is_dir() else path.name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(res.model_dump_json(indent=2), encoding="utf-8")
    print(f"decision {mode}: {count['files']} ไฟล์ · ฟิลด์ high={count['field_high']} medium={count['field_medium']} low={count['field_low']}")
    print("สถานะทั้งใบ (decision): " + " ".join(f"{s}={count['doc_' + s]}" for s in ("ready", "check", "incomplete")))
    print("สถานะเดิม → decision ที่ต่างกัน: " + (", ".join(f"{k}:{v}" for k, v in sorted(changed.items())) or "ไม่มี"))
    if out_root is not None:
        print(out_root)
