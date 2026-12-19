"""สร้าง state + คำถามของแต่ละงานของ decision model (docs/22) — ที่เดียวที่กำหนดว่าป้อนอะไรให้โมเดล

หลักการเลือกคำถาม: โมเดลเห็นแต่ **ข้อความ** ไม่เห็นภาพ จึงถามเฉพาะสิ่งที่ป้ายและบริบทในข้อความตอบได้ (ป้ายนี้หมายถึงช่องไหน · เลขนี้เป็นของฝ่ายไหน)
ไม่ถาม "ค่านี้ถูกไหม" และไม่ให้เลือกค่าของช่องที่ระบบได้ค่าแล้ว (ทดลองแล้ว 2026-11-26: โมเดลตอบว่าถูกทุกเคสที่ผิด) การอ่านเลขผิดหลักเป็นหน้าที่ของ checksum และ check ผลรวม
คำถามรายฟิลด์ทุกข้อมี ``expected`` = คำตอบที่ค่าของระบบบ่งชี้ ใช้เทียบว่าโมเดลตอบตรงกับที่ระบบเลือกไหม (``checks.model_checks``) ป้อนเฉพาะบรรทัดที่มีค่าและบรรทัดก่อนหน้า ไม่ป้อนทั้งหน้า

งาน (เปิดด้วย ``decision_model.tasks``)
    doc_type       choice  ชนิดเอกสาร ตัวเลือก = ชนิดใน ``document_kinds`` + โปรไฟล์ใน ``document_types`` (ไม่ถามถ้าไม่มีท่อน s00)
    name_only      yes/no  ค่าในช่องชื่อผู้ขาย/ผู้ซื้อเป็นชื่อบริษัท/บุคคลล้วน ๆ ไหม
    money_label    choice  แต่ละบรรทัดที่มียอดของช่องเงิน (ไม่นับ 0): บรรทัดนี้หมายถึงช่องไหน (จับป้ายผิดช่อง เช่น ก่อน VAT กับ VAT สลับ)
    tax_id_owner   choice  บรรทัดที่มีเลขภาษี: เลขนี้เป็นของผู้ขายหรือผู้ซื้อ (จับสลับฝ่าย)
    date_kind      choice  บรรทัดที่มีวันที่ของช่อง date: เป็นวันออกเอกสาร วันครบกำหนด หรืออื่น
    invoice_no     choice  บรรทัดที่มีเลขที่เอกสาร: เป็นเลขที่เอกสารหรือรหัสอื่น
    missing_hint   choice  ฟิลด์เงิน/วันที่/เลขภาษีที่หาไม่เจอ: ค่าไหนในบรรทัด OCR ใช่ (หรือ "ไม่พบ") ข้อเสนอให้คนดู ไม่เขียนลง data
    unmapped_line  choice  บรรทัดที่มียอดแต่ไม่มีช่อง (remark ชนิด unmapped) ปิดเป็นค่าตั้งต้น: คำตอบพลิกตามลำดับบ่อย (docs/22)

ฟิลด์ข้อความ/รหัสที่หาไม่เจอไม่ถูกถาม: ไม่มีวิธีหาตัวเลือกที่เป็นไปได้โดยไม่ตั้งเกณฑ์เอง
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation

from ..doctypes import DOC_PREFIX, Profile
from ..extraction.patterns import find_amounts, find_dates, find_tax_ids
from ..extraction.rule_extractor import chunk_lines
from ..schema import InvoiceData
from ..validation.evidence import flatten

NOT_FOUND = "ไม่พบในเอกสาร"
KEEP_REMARK = "remark"  # ตัวเลือกของ unmapped_line: คงเป็นหมายเหตุตามเดิม
SCORE_LEVELS = ["ไม่ใช่เลย", "น่าจะไม่ใช่", "ไม่แน่ใจ", "น่าจะใช่", "ใช่แน่นอน"]  # ระดับเรียงต่ำ→สูงของคำถาม score (โมเดลรับ 2-10 ระดับ) 5 ระดับเป็นค่าที่เลือกเอง ยังไม่ได้ปรับจากผลวัด
OTHER_MONEY = "other_money"  # ตัวเลือกของ money_label: ยอดที่ไม่ใช่ช่องใดของสรุปเอกสาร

# ชื่อไทยของฟิลด์แกนกลางที่ถามได้
CORE_FIELDS = {
    "vendor.name": "ชื่อผู้ขาย (ผู้ออกเอกสาร / ผู้รับเงิน)", "buyer.name": "ชื่อผู้ซื้อ (ลูกค้า)", "vendor.tax_id": "เลขประจำตัวผู้เสียภาษีของผู้ขาย",
    "buyer.tax_id": "เลขประจำตัวผู้เสียภาษีของผู้ซื้อ", "invoice_no": "เลขที่เอกสาร", "date": "วันที่ออกเอกสาร",
    "subtotal": "ยอดรวมก่อนส่วนลด", "discount": "ส่วนลด", "amount_before_vat": "มูลค่าก่อนภาษีมูลค่าเพิ่ม", "vat_amount": "ภาษีมูลค่าเพิ่ม",
    "total_amount": "ยอดรวมสุทธิ",
}
MONEY = ("subtotal", "discount", "amount_before_vat", "vat_amount", "total_amount")
PARTY = {"vendor.tax_id": "vendor", "buyer.tax_id": "buyer"}


def options(cfg: dict) -> dict[str, str]:
    """ตัวเลือกชนิดเอกสาร: ชื่อ → คำอธิบายไทย (alias แรกของชนิด / title ของโปรไฟล์) ทั้งหมดมาจาก config."""
    out = {k: (v.get("aliases") or [k])[0] for k, v in cfg["document_kinds"].items()}
    out.update({k: v.get("title") or (v.get("aliases") or [k])[0] for k, v in cfg["document_types"].items()})
    return out


def first_chunk(raw_text: str | None) -> str:
    """บรรทัดของท่อน s00 (ไม่รวมท่อนเสริมของชั้นตรวจความครบ) ว่างถ้าข้อความไม่มีรหัสท่อน."""
    return "\n".join(ln for ln, c, s in chunk_lines(raw_text or "") if c == "s00" and not s)


def _lines(raw_text: str | None) -> list[str]:
    return list(dict.fromkeys(ln for ln, _c, _s in chunk_lines(raw_text or "")))


def _squash(s: str) -> str:
    return re.sub(r"[\s,|:]", "", str(s)).lower()


def _kind(key: str, profile: Profile | None) -> str:
    if key.startswith(DOC_PREFIX) and profile and (f := profile.spec(key[len(DOC_PREFIX):])):
        return f.type
    if key in MONEY:
        return "money"
    return "date" if key == "date" else "tax_id" if key.endswith("tax_id") else "text"


def _label(key: str, profile: Profile | None) -> str:
    if key.startswith(DOC_PREFIX) and profile and (f := profile.spec(key[len(DOC_PREFIX):])):
        return f.label
    return CORE_FIELDS.get(key, key)


def _candidates(kind: str, lines: list[str]) -> dict[str, list[str]]:
    if kind == "money":
        return {str(a): [ln for ln in lines if a in find_amounts(ln)] for ln in lines for a in find_amounts(ln)}
    if kind == "date":
        return {d.isoformat(): [ln for ln in lines if d in find_dates(ln)] for ln in lines for d in find_dates(ln)}
    if kind == "tax_id":
        return {t: [ln for ln in lines if t in find_tax_ids(ln)] for ln in lines for t in find_tax_ids(ln)}
    return {}


def _lines_with(value, kind: str, lines: list[str]) -> list[str]:
    """บรรทัดที่มีค่านี้: เงินเทียบเป็นค่า (1,234.50 = 1234.50) วันที่เทียบเป็นวันที่ เลขภาษีเทียบตัวเลข ที่เหลือเทียบข้อความที่ตัดช่องว่าง."""
    if value in (None, ""):
        return []
    if kind == "money":
        try:
            v = Decimal(str(value))
        except InvalidOperation:
            return []
        return [ln for ln in lines if v in find_amounts(ln)]
    if kind == "date":
        return [ln for ln in lines if any(d.isoformat() == str(value) for d in find_dates(ln))]
    if kind == "tax_id":
        return [ln for ln in lines if str(value) in find_tax_ids(ln)]
    sq = _squash(value)
    return [ln for ln in lines if sq and sq in _squash(ln)]


def _line_state(line: str, lines: list[str]) -> dict[str, str]:
    i = lines.index(line)
    return {"บรรทัดก่อนหน้า": lines[i - 1], "บรรทัดที่มีค่า": line} if i > 0 else {"บรรทัดที่มีค่า": line}


def build(data: InvoiceData, raw_text: str | None, profiles: list[Profile], cfg: dict, missing: Sequence[str] = ()) -> list[dict]:
    """คำถามของเอกสารหนึ่งใบ ``cfg`` = config ทั้งก้อน (อ่าน ``decision_model.tasks``) ``missing`` = ฟิลด์ที่ review ระดับ missing."""
    tasks = set((cfg.get("decision_model") or {}).get("tasks") or [])
    head = first_chunk(raw_text)
    lines = _lines(raw_text)
    flat = flatten(data)
    profile = next((p for p in profiles if p.name == data.document_profile), None)
    out: list[dict] = []

    if "doc_type" in tasks and head:
        expected = data.document_profile if data.document_profile and data.document_profile != "generic" else data.document_type
        out.append({"task": "doc_type", "key": "document_type", "type": "choice", "state": {"ข้อความหัวเอกสาร (OCR)": head},
                    "instructions": "เอกสารนี้เป็นเอกสารชนิดใด ตามชื่อเอกสารที่พิมพ์บนหัวเอกสาร", "options": dict(options(cfg)),
                    "expected": expected or None})

    if "name_only" in tasks:
        for key, value in (("vendor.name", data.vendor.name), ("buyer.name", data.buyer.name)):
            if value:
                out.append({"task": "name_only", "key": key, "type": "noul", "state": {"ค่าในช่องชื่อ": value}, "expected": "yes",
                            "instructions": "ข้อความนี้เป็นชื่อบริษัทหรือชื่อบุคคลเท่านั้น ไม่มีที่อยู่ เลขที่ หรือข้อความอื่นปนอยู่ใช่หรือไม่"})

    if "money_label" in tasks:
        fields = {k: CORE_FIELDS[k] for k in MONEY}
        if profile:
            fields.update({DOC_PREFIX + f.key: f.label for f in profile.fields if f.type == "money"})
        opts = {**fields, OTHER_MONEY: "ยอดอื่นที่ไม่ใช่ช่องข้างต้น เช่น ราคาต่อหน่วย ยอดของรายการสินค้า"}
        for key in fields:
            value = flat.get(key)
            try:
                if value in (None, "") or Decimal(str(value)) == 0:
                    continue  # ศูนย์ปรากฏหลายบรรทัดและกำกวม
            except InvalidOperation:
                continue
            for ln in _lines_with(value, "money", lines):
                out.append({"task": "money_label", "key": key, "type": "choice", "state": _line_state(ln, lines), "expected": key,
                            "instructions": f"ยอด {value} ในบรรทัดนี้หมายถึงช่องใดของเอกสาร", "options": dict(opts)})

    if "tax_id_owner" in tasks:
        for key, party in PARTY.items():
            value = flat.get(key)
            for ln in _lines_with(value, "tax_id", lines):
                out.append({"task": "tax_id_owner", "key": key, "type": "choice", "state": _line_state(ln, lines), "expected": party,
                            "instructions": f"เลขประจำตัวผู้เสียภาษี {value} ในบรรทัดนี้เป็นของใคร",
                            "options": {"vendor": "ผู้ขาย / ผู้ออกเอกสาร / ผู้รับเงิน", "buyer": "ผู้ซื้อ / ลูกค้า / ผู้จ่ายเงิน", "other": "ไม่ระบุ หรือเป็นของฝ่ายอื่น"}})

    if "date_kind" in tasks:
        value = flat.get("date")
        for ln in _lines_with(value, "date", lines):
            out.append({"task": "date_kind", "key": "date", "type": "choice", "state": _line_state(ln, lines), "expected": "issue",
                        "instructions": f"วันที่ {value} ในบรรทัดนี้คือวันที่อะไร",
                        "options": {"issue": "วันที่ออกเอกสาร", "due": "วันครบกำหนดชำระ", "other": "วันที่อื่น เช่น วันที่ส่งของ วันที่อ้างอิง"}})

    if "invoice_no" in tasks:
        value = flat.get("invoice_no")
        for ln in _lines_with(value, "text", lines):
            out.append({"task": "invoice_no", "key": "invoice_no", "type": "choice", "state": _line_state(ln, lines), "expected": "doc_number",
                        "instructions": f"\"{value}\" ในบรรทัดนี้เป็นอะไร",
                        "options": {"doc_number": "เลขที่เอกสารฉบับนี้", "other_id": "รหัสหรือเลขอื่น เช่น เลขอ้างอิง เลขที่ใบสั่งซื้อ เบอร์โทร"}})

    if "missing_hint" in tasks:
        for key in missing:
            kind = _kind(key, profile)
            cands = _candidates(kind, lines)
            if not cands:
                continue  # ข้อความ/รหัสอื่น หรือไม่มีค่าที่เป็นไปได้ในบรรทัด: ไม่ถาม
            ctx = list(dict.fromkeys(ln for ls in cands.values() for ln in ls))
            out.append({"task": "missing_hint", "key": key, "type": "choice", "expected": None,
                        "state": {"ข้อความหัวเอกสาร (OCR)": head, "บรรทัดจาก OCR ที่มีค่าที่เป็นไปได้": "\n".join(ctx)},
                        "instructions": f"ค่าใดคือ \"{_label(key, profile)}\" ของเอกสารนี้",
                        "options": {**{c: None for c in cands}, NOT_FOUND: None}})

    if "unmapped_line" in tasks:
        fields = {k: CORE_FIELDS[k] for k in MONEY}
        if profile:
            fields.update({DOC_PREFIX + f.key: f.label for f in profile.fields if f.type == "money"})
        for i, r in enumerate(data.remark):
            if r.kind == "unmapped":
                out.append({"task": "unmapped_line", "key": f"remark[{i}]", "type": "choice", "expected": None,
                            "state": {"ข้อความหัวเอกสาร (OCR)": head, "บรรทัดที่ไม่มีช่อง": f"{r.label}: {r.value}"},
                            "instructions": "ยอดเงินในบรรทัดนี้ควรอยู่ช่องไหนของเอกสาร หรือคงเป็นหมายเหตุ",
                            "options": {**fields, KEEP_REMARK: "ไม่ตรงช่องใด คงไว้เป็นหมายเหตุ"}})
    if (cfg.get("decision_model") or {}).get("score"):
        out += _score_companions(out, cfg, flat)
    return out


def _score_companions(questions: list[dict], cfg: dict, flat: dict) -> list[dict]:
    """คำถาม score คู่กับคำถาม choice รายฟิลด์ที่มี ``expected``: ถามว่าค่าของระบบเข้ากับป้ายนั้นแค่ไหน (0-1) **แสดงผลอย่างเดียว** ไม่ใช่ตัวตัดสิน."""
    labels = options(cfg)
    out = []
    for q in questions:
        exp = q.get("expected")
        if q["type"] != "choice" or not exp:
            continue
        if q["task"] == "money_label":
            text = f"ยอดเงินในบรรทัดนี้คือ \"{q['options'][exp]}\" ของเอกสารใช่แค่ไหน"
        elif q["task"] == "tax_id_owner":
            text = f"เลขประจำตัวผู้เสียภาษีในบรรทัดนี้เป็นของ{q['options'][exp]} ใช่แค่ไหน"
        elif q["task"] == "invoice_no":
            text = f"\"{flat.get('invoice_no')}\" ในบรรทัดนี้เป็น{q['options'][exp]} ใช่แค่ไหน"
        elif q["task"] == "doc_type" and exp in labels:
            text = f"เอกสารนี้เป็น \"{labels[exp]}\" ใช่แค่ไหน"
        else:
            continue
        out.append({"task": q["task"], "key": q["key"], "type": "score", "state": q["state"], "instructions": text,
                    "levels": list(SCORE_LEVELS), "expected": None})
    return out
