"""สร้าง state + คำถามของแต่ละงานของ decision model (docs/22) — ที่เดียวที่กำหนดว่าป้อนอะไรให้โมเดล

ป้อนเฉพาะ **ท่อนหัวของหน้า (``s00``)** และบรรทัด OCR ที่เกี่ยวข้อง ไม่ป้อนข้อความทั้งหน้า (ข้อความในเอกสารไว้ใจไม่ได้ และลดสิ่งที่โมเดลต้องอ่าน)

งาน (เปิดด้วย ``decision_model.tasks``)
    doc_type       choice  ชนิดเอกสาร ตัวเลือก = ชนิดใน ``document_kinds`` + โปรไฟล์ใน ``document_types`` (ไม่ถามถ้าไม่มีท่อน s00)
    name_only      yes/no  ค่าในช่องชื่อผู้ขาย/ผู้ซื้อเป็นชื่อบริษัท/บุคคลล้วน ๆ ไหม (ไม่ถามกว้าง "ค่าถูกไหม": เคยทดลองแล้วโมเดลตอบว่าถูกเกือบทุกเคสที่ผิด)
    missing_hint   choice  ฟิลด์เงิน/วันที่/เลขภาษีที่หาไม่เจอ: ค่าไหนในบรรทัด OCR ใช่ (หรือ "ไม่พบ") เป็นข้อเสนอให้คนดู ไม่เขียนลง data
    unmapped_line  choice  บรรทัดที่มียอดแต่ไม่มีช่อง (remark ชนิด unmapped): ควรเป็นช่องเงินไหน หรือคงเป็นหมายเหตุ

ฟิลด์ข้อความ/รหัสที่หาไม่เจอไม่ถูกถาม: ไม่มีวิธีหาตัวเลือกที่เป็นไปได้โดยไม่ตั้งเกณฑ์เอง
"""

from __future__ import annotations

from collections.abc import Sequence

from ..doctypes import DOC_PREFIX, Profile
from ..extraction.patterns import find_amounts, find_dates, find_tax_ids
from ..extraction.rule_extractor import chunk_lines
from ..schema import InvoiceData

NOT_FOUND = "ไม่พบในเอกสาร"
KEEP_REMARK = "remark"  # ตัวเลือกของ unmapped_line: คงเป็นหมายเหตุตามเดิม

# ชื่อไทยของฟิลด์แกนกลางที่ถามได้
CORE_FIELDS = {
    "vendor.name": "ชื่อผู้ขาย (ผู้ออกเอกสาร / ผู้รับเงิน)", "buyer.name": "ชื่อผู้ซื้อ (ลูกค้า)", "vendor.tax_id": "เลขประจำตัวผู้เสียภาษีของผู้ขาย",
    "buyer.tax_id": "เลขประจำตัวผู้เสียภาษีของผู้ซื้อ", "invoice_no": "เลขที่เอกสาร", "date": "วันที่ออกเอกสาร",
    "subtotal": "ยอดรวมก่อนส่วนลด", "discount": "ส่วนลด", "amount_before_vat": "มูลค่าก่อนภาษีมูลค่าเพิ่ม", "vat_amount": "ภาษีมูลค่าเพิ่ม",
    "total_amount": "ยอดรวมสุทธิ",
}
MONEY = ("subtotal", "discount", "amount_before_vat", "vat_amount", "total_amount")


def options(cfg: dict) -> dict[str, str]:
    """ตัวเลือกชนิดเอกสาร: ชื่อ → คำอธิบาย (alias แรกของชนิด / title ของโปรไฟล์) ทั้งหมดมาจาก config."""
    out = {k: (v.get("aliases") or [k])[0] for k, v in cfg["document_kinds"].items()}
    out.update({k: v.get("title") or (v.get("aliases") or [k])[0] for k, v in cfg["document_types"].items()})
    return out


def first_chunk(raw_text: str | None) -> str:
    """บรรทัดของท่อน s00 (ไม่รวมท่อนเสริมของชั้นตรวจความครบ) ว่างถ้าข้อความไม่มีรหัสท่อน."""
    return "\n".join(ln for ln, c, s in chunk_lines(raw_text or "") if c == "s00" and not s)


def _lines(raw_text: str | None) -> list[str]:
    return list(dict.fromkeys(ln for ln, _c, _s in chunk_lines(raw_text or "")))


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


def build(data: InvoiceData, raw_text: str | None, profiles: list[Profile], cfg: dict, missing: Sequence[str] = ()) -> list[dict]:
    """คำถามของเอกสารหนึ่งใบ ``cfg`` = config ทั้งก้อน (อ่าน ``decision_model.tasks``) ``missing`` = ฟิลด์ที่ review ระดับ missing."""
    tasks = set((cfg.get("decision_model") or {}).get("tasks") or [])
    head = first_chunk(raw_text)
    lines = _lines(raw_text)
    profile = next((p for p in profiles if p.name == data.document_profile), None)
    out: list[dict] = []

    if "doc_type" in tasks and head:
        out.append({"task": "doc_type", "key": "document_type", "type": "choice", "state": {"ข้อความหัวเอกสาร (OCR)": head},
                    "instructions": "เอกสารนี้เป็นเอกสารชนิดใด ตามชื่อเอกสารที่พิมพ์บนหัวเอกสาร", "options": dict(options(cfg))})

    if "name_only" in tasks:
        for key, value in (("vendor.name", data.vendor.name), ("buyer.name", data.buyer.name)):
            if value:
                out.append({"task": "name_only", "key": key, "type": "noul", "state": {"ค่าในช่องชื่อ": value},
                            "instructions": "ข้อความนี้เป็นชื่อบริษัทหรือชื่อบุคคลเท่านั้น ไม่มีที่อยู่ เลขที่ หรือข้อความอื่นปนอยู่ใช่หรือไม่"})

    if "missing_hint" in tasks:
        for key in missing:
            kind = _kind(key, profile)
            cands = _candidates(kind, lines)
            if not cands:
                continue  # ข้อความ/รหัสอื่น หรือไม่มีค่าที่เป็นไปได้ในบรรทัด: ไม่ถาม
            ctx = list(dict.fromkeys(ln for ls in cands.values() for ln in ls))
            out.append({"task": "missing_hint", "key": key, "type": "choice",
                        "state": {"ข้อความหัวเอกสาร (OCR)": head, "บรรทัดจาก OCR ที่มีค่าที่เป็นไปได้": "\n".join(ctx)},
                        "instructions": f"ค่าใดคือ \"{_label(key, profile)}\" ของเอกสารนี้",
                        "options": {**{c: None for c in cands}, NOT_FOUND: None}})

    if "unmapped_line" in tasks:
        fields = {k: CORE_FIELDS[k] for k in MONEY}
        if profile:
            fields.update({DOC_PREFIX + f.key: f.label for f in profile.fields if f.type == "money"})
        for i, r in enumerate(data.remark):
            if r.kind == "unmapped":
                out.append({"task": "unmapped_line", "key": f"remark[{i}]", "type": "choice",
                            "state": {"ข้อความหัวเอกสาร (OCR)": head, "บรรทัดที่ไม่มีช่อง": f"{r.label}: {r.value}"},
                            "instructions": "ยอดเงินในบรรทัดนี้ควรอยู่ช่องไหนของเอกสาร หรือคงเป็นหมายเหตุ",
                            "options": {**fields, KEEP_REMARK: "ไม่ตรงช่องใด คงไว้เป็นหมายเหตุ"}})
    return out
