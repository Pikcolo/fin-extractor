"""คำอธิบายหลักฐานรายฟิลด์สำหรับหน้าเดโม: check ไหนใช้กับฟิลด์นี้ได้ ผลในเอกสารนี้ และนับรวมจากรายงาน ``field_evidence_report`` (อ่าน JSON อย่างเดียว)

ใช้ ``CHECK_KIND``/``generic_key`` จาก ``evidence_report`` และ ``NOT_CORROBORATING`` จาก ``evidence`` ไม่มีตรรกะซ้ำ ตัวเลขรวมเป็นการนับล้วน ไม่ใช่อัตราความแม่นยำ
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .evidence import NOT_CORROBORATING
from .evidence_report import CHECK_KIND, generic_key
from .stats import field_stats

COMB_FIELDS = {"vendor.tax_id", "buyer.tax_id"}  # ฟิลด์ที่ตัวตรวจกรอบเลขเติม/เทียบได้ (pipeline.apply_combs)
AGG_KEYS = ("n", "n_present", "verified", "no_check", "disagree", "chk_pass", "chk_fail")


def load_report(path: Path) -> dict | None:
    """รายงานที่ ``scripts/eval/field_evidence_report.py`` เขียนไว้ ไม่มี/อ่านไม่ได้ → None (ไม่ทำให้ขั้นล้ม)."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _why(kinds: list[str], verifying: list[str], key: str) -> str:
    if verifying:
        return f"ยืนยันแล้วได้เมื่อ check ({', '.join(verifying)}) ผ่าน เพราะเป็นตัวเลขที่ตรวจข้ามกับค่าอื่นได้"
    if "checksum" in kinds:
        return "checksum ตรวจแค่ว่าเลขใช้ได้ ไม่ยืนยันว่าเป็นของฝ่ายไหน จึงไม่เป็น 'ยืนยันแล้ว' (มีกรอบเลข/ตัวอ่านเสริมไว้เทียบเป็นสัญญาณไฮไลต์)"
    if kinds:
        return f"มี check ({', '.join(kinds)}) แต่เป็นแค่ความสมเหตุสมผล ไม่ยืนยันค่า"
    if key in COMB_FIELDS:
        return "ไม่มี check ตรวจข้าม เทียบได้แค่การอ่านอิสระ (กรอบเลข/ตัวอ่านเสริม) ซึ่งไม่ทำให้ยืนยันแล้ว"
    return "ไม่มีตัวตรวจข้ามในระบบ (เช่น ชื่อ ที่อยู่ วันที่ เลขที่) จึงไม่มีวันเป็น 'ยืนยันแล้ว' ต้องดูเทียบภาพ"


def explain_fields(evidence: dict[str, dict], checks: list[dict], report: dict | None, edits: dict[str, list[int]] | None = None,
                   f: dict | None = None) -> list[dict[str, Any]]:
    """หนึ่งแถวต่อฟิลด์ใน ``review``: check ที่อ้างฟิลด์นี้ (``fields`` ของ check) · ผลในเอกสารนี้ · เหตุผล · ยอดรวมจากรายงาน."""
    by_field: dict[str, list[dict]] = {}
    for c in checks:
        for f in c.get("fields", []):
            by_field.setdefault(f, []).append(c)
    agg = ((report or {}).get("summary") or {}).get("by_field") or {}
    out = []
    for key, rv in evidence.items():
        cs = by_field.get(key, [])
        failed = [c for c in cs if c["passed"] is False]
        ran = [c for c in cs if c["passed"] is not None]
        kinds = sorted({CHECK_KIND.get(c["name"], c["name"]) for c in cs})
        verifying = sorted({CHECK_KIND.get(c["name"], c["name"]) for c in cs if c["name"] not in NOT_CORROBORATING and CHECK_KIND.get(c["name"]) != "range_only"})
        indep = (rv.get("independent") or {}).get("sources") or []
        possible = (["comb"] if key in COMB_FIELDS else []) + [s for s in indep if s not in ("comb",)]
        a = agg.get(generic_key(key))
        out.append({
            "key": key, "level": rv["level"], "kinds": kinds, "can_verify": bool(verifying), "independent": possible,
            "result": "fail" if failed else "pass" if ran else "n/a", "why": _why(kinds, verifying, key),
            "aggregate": {k: a.get(k, 0) for k in AGG_KEYS} if a else None,
            "stats": field_stats(key, a, (edits or {}).get(generic_key(key)), f) if a else None,
        })
    return out
