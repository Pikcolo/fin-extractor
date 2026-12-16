"""รายงานหลักฐานรายฟิลด์จากผลสกัดที่บันทึกไว้ (``data/05_extract/.../<ไฟล์>_p1.json``) อ่าน JSON อย่างเดียว ไม่รัน OCR/LLM
(แผน docs/draft-14-field-accuracy-no-labels-plan.md ขั้น 2)

นับล้วน ๆ ว่าแต่ละฟิลด์มีค่าไหม ระดับหลักฐานอะไร ตรวจด้วย check ชนิดไหน ผลผ่าน/ไม่ผ่าน/ไม่มี check และมีการอ่านที่เป็นอิสระมาเทียบไหม
ไม่มี threshold และไม่ใช่ตัวชี้วัดความถูกต้อง: ``verified`` แปลว่ามี check ที่ผ่านเท่านั้น ไม่ได้พิสูจน์ว่าค่าถูก

ที่มาของข้อมูลในไฟล์ผล (schema 4.0): ``review[key]`` = ระดับ + เหตุผล + ``source``; ``checks[]`` = ชื่อ + ผ่าน/ไม่ + ``fields``
ไฟล์ schema 4.1 ขึ้นไปมี ``review[key].independent`` (agree / disagree / one_sided / none + แหล่ง + เหตุผล) รายงานใช้ค่านั้นตรง ๆ
ไฟล์เก่าก่อน 4.1 ไม่มีบล็อกนี้ ("agree" ไม่ถูกบันทึก) จึงเดาจากข้อความเหตุผลได้แค่ disagree / one_sided ที่เหลือเป็น not_recorded
(``agree`` ไม่ใช่เฉลย: engine อ่านภาพเดียวกันพลาดพร้อมกันได้)
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from ..schema import InvoiceData
from .evidence import NOT_CORROBORATING, flatten

# check → ชนิดหลักฐานอิสระ (ชื่อ check มาจาก validation/checks.py ที่ไม่รู้จักใช้ชื่อ check เอง)
CHECK_KIND = {
    "vendor_tax_id_checksum": "checksum", "buyer_tax_id_checksum": "checksum",
    "items_sum": "row_sum", "income_rows_sum": "row_sum",
    "discount": "totals_arithmetic", "before_vat_plus_vat": "totals_arithmetic", "vat_rate": "totals_arithmetic",
    "amount_in_words": "amount_in_words", "date_range": "range_only",
}
# ข้อความเหตุผลมาตรฐานของ review_from_evidence — ที่เหลือคือคำใบ้ (hint) ที่ pipeline ใส่เพิ่ม
_STANDARD = ("ไม่มี check ที่ยืนยัน", "ยืนยันแล้วด้วย", "check ", "เอกสารชนิดนี้", "เป็นยอดหลัก", "แก้โดยคน", "rules กับ LLM",
             "ค่านี้ไม่ปรากฏ", "เลขผู้เสียภาษีไม่ผ่าน checksum", "ค่านี้มาจากตัวอ่านเสริม")
SECONDARY_READERS = {"openthai-text"}
FLAG_COMB = "comb source, one independent reading"
FLAG_SECONDARY = "secondary reader only, one independent reading"


def generic_key(field: str) -> str:
    """items[2].amount → items[].amount · remark[1] → remark[] (รวมนับข้ามแถว)."""
    return re.sub(r"\[\d+\]", "[]", field)


def _agreement(reasons: list[str], source: str | None, independent: dict | None = None) -> str:
    if independent and independent.get("status"):
        return independent["status"]
    if any("rules กับ LLM ได้ค่าไม่ตรงกัน" in r or ("กรอบเลข" in r and "ไม่ตรงกับ" in r) for r in reasons):
        return "disagree"
    if source == "comb" or source in SECONDARY_READERS or any("เติมจากกรอบเลขในภาพ" in r for r in reasons):
        return "one_sided"
    return "not_recorded"


def page_rows(result: dict[str, Any], page: str) -> list[dict[str, Any]]:
    """หนึ่งแถวต่อฟิลด์ใน ``review`` ของหน้านั้น."""
    data = InvoiceData.model_validate(result["data"])
    present = flatten(data)
    profile = result["data"].get("document_profile") or "generic"
    by_field: dict[str, list[dict]] = defaultdict(list)
    for c in result.get("checks", []):
        if c.get("passed") is not None:
            for f in c.get("fields", []):
                by_field[f].append(c)
    rows = []
    for key, rv in (result.get("review") or {}).items():
        reasons, source = rv.get("reasons", []), rv.get("source")
        applicable = by_field.get(key, [])
        failed = [c["name"] for c in applicable if c["passed"] is False]
        corroborating = [c["name"] for c in applicable if c["passed"] is True and c["name"] not in NOT_CORROBORATING]
        weak = [c["name"] for c in applicable if c["passed"] is True and c["name"] in NOT_CORROBORATING]
        flags = [FLAG_COMB] if source == "comb" else [FLAG_SECONDARY] if source in SECONDARY_READERS else []
        rows.append({
            "page": page, "doctype": profile, "field": key, "value_present": key in present, "level": rv["level"],
            "checks": corroborating, "non_corroborating": weak,
            "check_kinds": sorted({CHECK_KIND.get(n, n) for n in corroborating + weak}),
            "checks_failed": failed, "result": "fail" if failed else "pass" if corroborating or weak else "n/a",
            "agreement": _agreement(reasons, source, rv.get("independent")), "source": source or "rules", "flags": flags,
            "hints": [r for r in reasons if not r.startswith(_STANDARD)],
        })
    return rows


def load_pages(folder: Path) -> list[tuple[str, dict[str, Any]]]:
    """[(รหัสหน้า, ผลสกัด)] จากทุก ``*_p<n>.json`` ในโฟลเดอร์ (manifest.json ไม่ถูกอ่าน)."""
    return [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(folder.rglob("*_p[0-9]*.json"))]


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """นับต่อ (ชนิดเอกสาร, ฟิลด์) และรวมทุกชนิด · ``n_present`` = ฟิลด์ที่มีค่า ใช้เป็นตัวหารของ verified/unverified."""
    cells: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    overall: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        for c in (cells[r["doctype"]][generic_key(r["field"])], overall[generic_key(r["field"])]):
            c["n"] += 1
            c["empty"] += not r["value_present"]
            if r["value_present"]:
                c["n_present"] += 1
                c[r["level"]] += 1
                c["no_check"] += r["result"] == "n/a"
                c["check_failed"] += r["result"] == "fail"
                c["chk_pass"] += r["result"] == "pass"  # ตัวหารของอัตราผ่าน = pass + fail (ไม่นับ n/a)
                c["chk_fail"] += r["result"] == "fail"
            c["agree"] += r["agreement"] == "agree"
            c["disagree"] += r["agreement"] == "disagree"
            c["one_sided"] += r["agreement"] == "one_sided"
    return {
        "n_pages": len({r["page"] for r in rows}),
        "by_doctype": {d: {k: dict(v) for k, v in f.items()} for d, f in cells.items()},
        "by_field": {k: dict(v) for k, v in overall.items()},
        "disagreements": [{"page": r["page"], "field": r["field"]} for r in rows if r["agreement"] == "disagree"],
        "verified_without_check": [{"page": r["page"], "field": r["field"]} for r in rows
                                   if r["level"] == "verified" and not r["checks"]],
    }


def _frac(cell: dict, key: str) -> str:
    return f"{cell.get(key, 0)}/{cell.get('n_present', 0)}"


def _table(cells: dict[str, dict]) -> list[str]:
    out = ["| field | n หน้า | มีค่า | ว่าง | verified | unverified | conflict | ไม่มี check | check ไม่ผ่าน | agree | disagree | one_sided |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(cells):
        c = cells[k]
        out.append(f"| {k} | {c.get('n', 0)} | {c.get('n_present', 0)} | {c.get('empty', 0)} | {_frac(c, 'verified')} | {_frac(c, 'unverified')} "
                   f"| {_frac(c, 'conflict')} | {_frac(c, 'no_check')} | {c.get('check_failed', 0)} | {c.get('agree', 0)} | {c.get('disagree', 0)} | {c.get('one_sided', 0)} |")
    return out


def _stats_section(by_field: dict[str, dict], edits: dict[str, list[int]] | None, n_edit_docs: int) -> list[str]:
    from .stats import METHOD_LABEL, NOTE_TH, checksum_false_pass, field_stats, fmt_prop, fmt_rg  # นำเข้าตอนใช้ (stats อ้าง generic_key จากไฟล์นี้)
    f = checksum_false_pass()
    L = ["", "## สถิติรายฟิลด์ (ช่วง Wilson 95% แสดง n ทุกช่อง)", "",
         "| field | ยืนยันแล้ว/มีค่า | อัตราผ่าน check (วิธี) | ประมาณอ่านถูก (Rogan–Gladen) | อัตราที่ถูกนักบัญชีแก้ |", "|---|---|---|---|---|"]
    for k in sorted(by_field):
        s = field_stats(k, by_field[k], (edits or {}).get(k), f)
        chk = s["check"]
        rg = " · ".join(f"{name}: {fmt_rg(r)}" for name, r in (s.get("rg") or {}).items()) or "—"
        L.append(f"| {k} | {fmt_prop(s['verified'])} | {METHOD_LABEL[chk['method']] + ' ' + fmt_prop(chk) if chk['n'] else '—'} | {rg} | {fmt_prop(s['edit']) if s['edit'] else 'ยังไม่มีข้อมูลการแก้'} |")
    pos = ", ".join(f"{i + 1}:{v:.1%}" for i, v in enumerate(f["by_position"]))
    L += ["", f"f ของ checksum เลขภาษี (วัดด้วยการนับ seed={f['seed']}, {f['n_ids']} เลขสุ่ม): ผิดหลักเดียว {f['single_digit']:.2%} · สายสุ่ม {f['random']:.2%} · "
          f"ต่อหลัก {pos} (หลัก 3 ตรวจไม่เจอเลย)", "", f"ข้อมูลการแก้: {n_edit_docs} ใบ", "", NOTE_TH]
    return L


def render_markdown(summary: dict[str, Any], rows: list[dict[str, Any]], edits: dict[str, list[int]] | None = None,
                    n_edit_docs: int = 0) -> str:
    """รายงาน Markdown: สรุปรวม → ต่อชนิดเอกสาร → ต่อหน้า/ฟิลด์ (นับล้วน ๆ n แสดงทุกช่อง ไม่ใช่ตัวชี้วัดความถูกต้อง)."""
    L = [f"# หลักฐานรายฟิลด์ (นับจากไฟล์ผลสกัด n = {summary['n_pages']} หน้า)", "",
         "ตัวเลข `k/n` = จำนวนฟิลด์ที่มีค่าและอยู่ในระดับนั้น / จำนวนฟิลด์ที่มีค่า `verified` = มี check ผ่านที่ยืนยันค่าได้ ไม่ได้บอกว่าค่าถูก "
         "`agree` = สองแหล่งอ่านตรงกัน (ไม่ใช่ว่าถูก) นับได้เฉพาะไฟล์ schema 4.1 ขึ้นไป ไฟล์เก่านับได้แค่ disagree และ one_sided", "", "## รวมทุกชนิดเอกสาร", ""]
    L += _table(summary["by_field"])
    for d, cells in sorted(summary["by_doctype"].items()):
        L += ["", f"## ชนิดเอกสาร {d}", ""] + _table(cells)
    L += _stats_section(summary["by_field"], edits, n_edit_docs)
    L += ["", "## ขัดแย้งระหว่างการอ่านอิสระ (disagree)", ""]
    L += [f"- {x['page']} · {x['field']}" for x in summary["disagreements"]] or ["- ไม่มี"]
    L += ["", "## verified แต่ไม่มี check อิสระ (ควรว่าง)", ""]
    L += [f"- {x['page']} · {x['field']}" for x in summary["verified_without_check"]] or ["- ไม่มี"]
    L += ["", "## รายหน้า รายฟิลด์", "",
          "| หน้า | ชนิด | field | มีค่า | ระดับ | ชนิด check | ผล | agreement | source | flags / hints |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        extra = "; ".join(r["flags"] + r["hints"])
        L.append(f"| {r['page']} | {r['doctype']} | {r['field']} | {'ใช่' if r['value_present'] else 'ว่าง'} | {r['level']} "
                 f"| {', '.join(r['check_kinds']) or 'none'} | {r['result']} | {r['agreement']} | {r['source']} | {extra} |")
    return "\n".join(L) + "\n"
