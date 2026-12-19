"""view-model ล้วน ๆ (ไม่แตะ Flask/DB): สร้างฟอร์มรีวิว, สีความมั่นใจ, ตรวจและเทียบค่าตอน approve

หลักการสี: "เข้มงวดขึ้นเท่านั้น" — เอาตัวที่แย่กว่าระหว่าง decision กับ review
ไม่ว่าฝั่งไหนก็ไม่ลดระดับที่อีกฝั่งเตือนไว้ และ decision ที่ไม่มี (ผลเก่า) ก็ใช้ review อย่างเดียวได้
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

RED, AMBER, GREEN, GREY = "red", "amber", "green", "grey"
_SEVERITY = {GREY: 0, GREEN: 1, AMBER: 2, RED: 3}
_REVIEW_COLOR = {"conflict": RED, "missing": RED, "unverified": AMBER,
                 "verified": GREEN, "not_applicable": GREY}
_DECISION_COLOR = {"low": RED, "medium": AMBER, "high": GREEN}
COLOR_LABEL = {RED: "ต้องตรวจ", AMBER: "ควรดู", GREEN: "ยืนยันแล้ว", GREY: "ไม่ระบุความมั่นใจ"}

LABELS = {
    "document_type": "ชนิดเอกสาร", "document_profile": "รูปแบบเอกสาร",
    "book_no": "เล่มที่", "invoice_no": "เลขที่เอกสาร", "date": "วันที่", "currency": "สกุลเงิน",
    "vendor.name": "ชื่อผู้ขาย", "vendor.tax_id": "เลขประจำตัวผู้เสียภาษี (ผู้ขาย)",
    "vendor.branch": "สาขา (ผู้ขาย)", "vendor.address": "ที่อยู่ (ผู้ขาย)",
    "buyer.name": "ชื่อผู้ซื้อ", "buyer.tax_id": "เลขประจำตัวผู้เสียภาษี (ผู้ซื้อ)",
    "buyer.branch": "สาขา (ผู้ซื้อ)", "buyer.address": "ที่อยู่ (ผู้ซื้อ)",
    "subtotal": "ยอดรวมก่อนส่วนลด", "discount": "ส่วนลด", "amount_before_vat": "ยอดก่อน VAT",
    "non_taxable_amount": "ยอดไม่ต้องเสียภาษี", "vat_rate": "อัตรา VAT", "vat_amount": "ภาษีมูลค่าเพิ่ม",
    "total_amount": "ยอดรวมสุทธิ",
}
ITEM_COLS = [("description", "รายการ"), ("quantity", "จำนวน"), ("unit_price", "ราคาต่อหน่วย"), ("amount", "จำนวนเงิน")]
SECTIONS = [
    ("เอกสาร", ["document_type", "document_profile", "book_no", "invoice_no", "date", "currency"]),
    ("ผู้ขาย", ["vendor.name", "vendor.tax_id", "vendor.branch", "vendor.address"]),
    ("ผู้ซื้อ", ["buyer.name", "buyer.tax_id", "buyer.branch", "buyer.address"]),
    ("ยอดเงิน", ["subtotal", "discount", "amount_before_vat", "non_taxable_amount",
                "vat_rate", "vat_amount", "total_amount"]),
]
MONEY_KEYS = {"subtotal", "discount", "amount_before_vat", "non_taxable_amount", "vat_amount", "total_amount"}
NUMERIC_KEYS = MONEY_KEYS | {"vat_rate"}
READONLY_KEYS = {"document_profile"}  # profile กำหนดโครงฟอร์ม ไม่ให้แก้
_ITEM_RE = re.compile(r"^items\[(\d+)\]\.(\w+)$")
_NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")


def _s(v) -> str:
    return "" if v is None else str(v)


def _get(data: dict, key: str):
    cur = data
    for part in key.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


# สัญญาณของ decision engine → ข้อความไทย (ชื่อสัญญาณ, {ค่า: (คำอธิบาย, โทน)}) โทน good/bad/neutral ใช้เลือกไอคอน (ไม่พึ่งสีอย่างเดียว)
SIGNAL_TEXT = {
    "field_rules": ("ตรวจค่านี้เดี่ยว ๆ (เลขภาษี/วันที่/ยอดเงิน)",
                    {"pass": ("ผ่าน", "good"), "fail": ("ไม่ผ่าน", "bad"), "na": ("ไม่มีกฎที่ใช้กับช่องนี้", "neutral")}),
    "cross_rules": ("ตรวจข้ามฟิลด์ (ผลรวม/VAT/จำนวนเงินตัวอักษร)",
                    {"pass": ("มี check ที่ยืนยันค่านี้ได้", "good"), "fail": ("check ที่ใช้ค่านี้ไม่ผ่าน", "bad"),
                     "na": ("ไม่มี check ที่ยืนยันค่านี้ได้", "neutral")}),
    "rule_llm": ("เทียบ rules กับ LLM",
                 {"agree": ("ได้ค่าตรงกัน (อ่านข้อความชุดเดียวกัน ไม่นับเป็นหลักฐาน)", "neutral"),
                  "conflict": ("ได้ค่าไม่ตรงกัน", "bad"), "single": ("มีแหล่งเดียว", "neutral")}),
    "model_check": ("decision model (ทดลอง ยังไม่ได้ calibrate)",
                     {"agree": ("ตอบตรงกับค่านี้ (ไม่นับเป็นหลักฐานว่าถูก)", "neutral"),
                      "disagree": ("ตอบต่างจากค่านี้ทุกลำดับตัวเลือก ลดระดับหนึ่งขั้น", "bad")}),
    "ocr_agree": ("อ่านซ้ำจากภาพอีกทาง",
                  {"agree": ("ตรงกับค่านี้", "good"), "conflict": ("ขัดกับค่านี้", "bad"), "missing": ("ไม่ได้อ่านซ้ำ", "neutral")}),
}


def model_score_row(score) -> list[dict]:
    """คะแนน decision model (0-1) แสดงเป็นแถวประกอบ **ไม่มีผลต่อระดับ** ยังไม่ได้ calibrate กับงานนี้ (docs/22)."""
    if score is None:
        return []
    return [{"name": "model_score", "label": "คะแนน decision model (ทดลอง ข้อมูลประกอบ)", "text": f"{float(score):.2f} จาก 1.00 · ไม่มีผลต่อระดับความมั่นใจ", "tone": "neutral"}]


def explain_signals(signals: dict | None) -> list[dict]:
    """สัญญาณที่ใช้ตัดสินระดับความมั่นใจของฟิลด์ → แถวให้แสดง [{label, text, tone}] (ไม่มี signals = [])."""
    out = []
    for name, (label, values) in SIGNAL_TEXT.items():
        v = (signals or {}).get(name)
        if v is None:
            continue
        text, tone = values.get(v, (str(v), "neutral"))
        out.append({"name": name, "label": label, "text": text, "tone": tone})
    return out


def field_state(key: str, review: dict | None, decision: dict | None) -> dict:
    """คืน color/attention/reasons/suggested ของ field เดียว (ทนทั้งไม่มี review และไม่มี decision)"""
    rv = (review or {}).get(key) or {}
    dc = ((decision or {}).get("fields") or {}).get(key) or {}
    level = rv.get("level")
    conf = dc.get("confidence")
    cands = [c for c in (_REVIEW_COLOR.get(level), _DECISION_COLOR.get(conf)) if c]
    color = max(cands, key=_SEVERITY.__getitem__) if cands else GREY
    attention = dc.get("status") == "needs_review" or level in ("conflict", "missing")
    reasons = list(rv.get("reasons") or [])
    if dc.get("reason"):
        reasons.append(dc["reason"])
    return {"color": color, "color_label": COLOR_LABEL[color], "attention": attention,
            "level": level, "confidence": conf, "reasons": reasons,
            "suggested": dc.get("suggested_value"), "required": level == "missing",
            "signals": explain_signals(dc.get("signals")) + model_score_row(dc.get("model_score")), "rule_names": (dc.get("signals") or {}).get("rule_names") or []}


def _field(page_i: int, key: str, label: str, value, review, decision, kind="text") -> dict:
    st = field_state(key, review, decision)
    return {"key": key, "label": label, "value": _s(value), "name": f"f:{page_i}:{key}",
            "absent_name": f"absent:{page_i}:{key}", "kind": kind,
            "readonly": key in READONLY_KEYS, **st}


def _kind(key: str) -> str:
    if key == "date":
        return "date"
    return "number" if key in NUMERIC_KEYS else "text"


def _attention_first(fields: list[dict]) -> list[dict]:
    return sorted(fields, key=lambda f: not f["attention"])  # sorted เสถียร: คงลำดับเดิมในกลุ่ม


def build_page(result: dict, page_i: int) -> dict:
    data = result.get("data") or {}
    review = result.get("review") or {}
    decision = result.get("decision")

    sections = []
    for title, keys in SECTIONS:
        fields = []
        for k in keys:
            f = _field(page_i, k, LABELS[k], _get(data, k), review, decision, _kind(k))
            # not_applicable ที่ว่างอยู่ = ไม่เกี่ยวกับเอกสารนี้ ซ่อนเพื่อลดความรก
            if f["level"] == "not_applicable" and not f["value"]:
                continue
            fields.append(f)
        sections.append({"title": title, "fields": _attention_first(fields)})

    doc_fields = [_field(page_i, f"document_fields.{k}", k, v, review, decision)
                  for k, v in (data.get("document_fields") or {}).items()]
    if doc_fields:
        sections.append({"title": "ฟิลด์เฉพาะชนิดเอกสาร", "fields": _attention_first(doc_fields)})

    rows = []
    for i, it in enumerate(data.get("items") or []):
        rows.append({"idx": i, "cells": [
            _field(page_i, f"items[{i}].{c}", lbl, (it or {}).get(c), review, decision,
                   "number" if c != "description" else "text") for c, lbl in ITEM_COLS]})

    all_fields = [f for s in sections for f in s["fields"]] + [c for r in rows for c in r["cells"]]
    attention = [f for f in all_fields if f["attention"]]
    attention.sort(key=lambda f: -_SEVERITY[f["color"]])

    dec_status = (decision or {}).get("status")
    return {
        "index": page_i, "page": result.get("page") or page_i + 1,
        "source_file": result.get("source_file"), "engine": result.get("engine"),
        "old_status": result.get("status"), "decision_status": dec_status,
        "document_confidence": (decision or {}).get("document_confidence"),
        "mode": (decision or {}).get("mode"), "has_decision": decision is not None,
        "sections": sections, "item_rows": rows, "item_cols": ITEM_COLS,
        "item_next_idx": len(rows),
        "remark": data.get("remark") or [], "checks": result.get("checks") or [],
        "attention": attention, "attention_count": len(attention),
        "profile": data.get("document_profile"),
    }


def build_pages(results: list[dict]) -> list[dict]:
    return [build_page(r, i) for i, r in enumerate(results or [])]


def attention_count(results: list[dict]) -> int:
    return sum(p["attention_count"] for p in build_pages(results))


# ---------- approve: flatten / validate / diff ----------

def flatten(result: dict) -> dict[str, str]:
    """ค่าเดิมจากผลสกัด เป็น dict แบน key เดียวกับฟอร์ม (ค่าว่าง -> "")"""
    data = result.get("data") or {}
    out = {k: _s(_get(data, k)) for _, keys in SECTIONS for k in keys}
    for k, v in (data.get("document_fields") or {}).items():
        out[f"document_fields.{k}"] = _s(v)
    for i, it in enumerate(data.get("items") or []):
        for c, _ in ITEM_COLS:
            out[f"items[{i}].{c}"] = _s((it or {}).get(c))
    return out


def parse_form(form, page_i: int) -> tuple[dict[str, str], set[str]]:
    """คืน (ค่าที่ส่งมา, ชุด key ที่ติ๊ก 'ไม่มีในเอกสาร')"""
    pre, apre = f"f:{page_i}:", f"absent:{page_i}:"
    vals = {k[len(pre):]: (form.get(k) or "").strip() for k in form.keys() if k.startswith(pre)}
    absent = {k[len(apre):] for k in form.keys() if k.startswith(apre)}
    return vals, absent


def _label(key: str) -> str:
    m = _ITEM_RE.match(key)
    if m:
        return f"รายการที่ {int(m.group(1)) + 1} ({dict(ITEM_COLS).get(m.group(2), m.group(2))})"
    return LABELS.get(key, key)


def validate_value(key: str, val: str) -> str | None:
    if val == "":
        return None
    if key.endswith("tax_id"):
        if not (val.isdigit() and len(val) == 13):
            return "เลขประจำตัวผู้เสียภาษีต้องเป็นตัวเลข 13 หลัก"
    elif key == "date":
        try:
            date.fromisoformat(val)
        except ValueError:
            return "วันที่ต้องเป็นรูปแบบ YYYY-MM-DD"
    else:
        m = _ITEM_RE.match(key)
        numeric = key in NUMERIC_KEYS or (m and m.group(2) in ("quantity", "unit_price", "amount"))
        if numeric:
            try:
                Decimal(val.replace(",", ""))
            except InvalidOperation:
                return "ต้องเป็นตัวเลข"
            if not _NUM_RE.match(val.replace(",", "")):
                return "ต้องเป็นตัวเลข"
    return None


def normalize(key: str, val: str) -> str:
    m = _ITEM_RE.match(key)
    if key in NUMERIC_KEYS or (m and m.group(2) in ("quantity", "unit_price", "amount")):
        return val.replace(",", "")
    return val


def validate_page(result: dict, page_i: int, vals: dict, absent: set) -> list[str]:
    errors = []
    review = result.get("review") or {}
    for key, val in vals.items():
        msg = validate_value(key, val)
        if msg:
            errors.append(f"หน้า {page_i + 1}: {_label(key)} — {msg}")
        # ฟิลด์ที่ระบบรายงานว่า "missing" ถือเป็นฟิลด์จำเป็น ว่างได้ต่อเมื่อผู้รีวิวติ๊กยืนยันว่าไม่มีจริง
        if val == "" and (review.get(key) or {}).get("level") == "missing" and key not in absent:
            errors.append(f"หน้า {page_i + 1}: {_label(key)} — จำเป็นต้องกรอก หรือติ๊ก \"ยืนยันว่าไม่มีในเอกสาร\"")
    return errors


def build_diff(result: dict, page_i: int, vals: dict) -> list[dict]:
    """แถว edit log: ทุก field ที่อยู่ในฟอร์ม + แถวสินค้าเดิมที่ถูกลบ"""
    orig = flatten(result)
    review, decision = result.get("review") or {}, result.get("decision")
    sent = {m.group(1) for m in map(_ITEM_RE.match, vals) if m}
    # แถวสินค้าเดิมที่หายจากฟอร์ม = ผู้รีวิวลบแถว
    removed = [k for k in orig if _ITEM_RE.match(k) and _ITEM_RE.match(k).group(1) not in sent]
    keys = list(vals.keys()) + removed
    rows = []
    for key in keys:
        original = orig.get(key, "")
        final = normalize(key, vals.get(key, ""))
        st = field_state(key, review, decision)
        rows.append({"page": page_i + 1, "key": key,
                     "original_value": original or None, "final_value": final or None,
                     "edited": normalize(key, original) != final,
                     "confidence": st["confidence"], "review_level": st["level"],
                     "needs_attention": st["attention"]})
    return rows


def final_values(rows: list[dict]) -> dict:
    return {r["key"]: r["final_value"] for r in rows if r["final_value"] is not None}


# ---------- สถิติ ----------

def edit_stats(edits: list[dict], min_n: int | None = None) -> dict:
    def group(field, none_label):
        acc: dict[str, list[int]] = {}
        for e in edits:
            g = acc.setdefault(e.get(field) or none_label, [0, 0])
            g[0] += 1
            g[1] += 1 if e["edited"] else 0
        return [{"name": k, "n": n, "edited": ed, "rate": ed / n,
                 "low_data": n == 0 or (min_n is not None and n < min_n)}
                for k, (n, ed) in sorted(acc.items())]
    per_field: dict[str, list[int]] = {}
    for e in edits:
        key = re.sub(r"^items\[\d+\]", "items[*]", e["key"])
        g = per_field.setdefault(key, [0, 0])
        g[0] += 1
        g[1] += 1 if e["edited"] else 0
    top = sorted(({"key": k, "n": n, "edited": ed, "rate": ed / n} for k, (n, ed) in per_field.items() if ed),
                 key=lambda r: (-r["edited"], -r["rate"], r["key"]))
    return {"total": len(edits), "by_confidence": group("confidence", "ไม่มี decision"),
            "by_review": group("review_level", "ไม่มี review"), "top_fields": top[:20]}


def apply_form(pages: list[dict], form) -> None:
    """แสดงค่าที่ผู้ใช้กรอกกลับในฟอร์มเมื่อ validate ไม่ผ่าน (กันงานที่แก้ไว้หาย)"""
    for p in pages:
        vals, absent = parse_form(form, p["index"])
        if not vals:
            continue
        for s in p["sections"]:
            for f in s["fields"]:
                if f["key"] in vals:
                    f["value"] = vals[f["key"]]
                f["absent_checked"] = f["key"] in absent
        by_idx = {r["idx"]: r for r in p["item_rows"]}
        idxs = sorted({int(m.group(1)) for m in map(_ITEM_RE.match, vals) if m})
        rows = []
        for i in idxs:
            row = by_idx.get(i) or {"idx": i, "cells": [
                _field(p["index"], f"items[{i}].{c}", lbl, "", {}, None,
                       "number" if c != "description" else "text") for c, lbl in ITEM_COLS]}
            for c in row["cells"]:
                c["value"] = vals.get(c["key"], c["value"])
            rows.append(row)
        p["item_rows"] = rows
        p["item_next_idx"] = max(idxs + [p["item_next_idx"] - 1]) + 1
