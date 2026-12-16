"""กรอบเลข (ช่องกรอกเลขทีละหลัก) ที่พบในภาพ: ตัดสินว่าเป็นฟิลด์ไหน จากป้ายที่อยู่ข้างกรอบเลข + รูปของเลขที่อ่านได้ (combs.mode = auto).

ไม่ผูกแบบฟอร์ม ไม่มีเกณฑ์ตัวเลข: ลำดับตัดสิน (ตัวแรกที่ตรงชนะ)
1. mode ระบุฟิลด์เอง (``tax_id`` หรือ ``document_fields.<key>``) → ฟิลด์นั้นเสมอ (reason ``mode``)
2. ป้ายข้างกรอบเลข ตรงกับป้ายของฟิลด์ที่ระบบรู้อยู่แล้ว (reason ``label matched``): ป้ายเลขภาษี (``patterns.TAX_ID_LABEL_RE`` ชุดเดียวกับที่ตัวสกัดใช้)
   และป้ายของ ``fields`` ในโปรไฟล์ชนิดเอกสาร (type code/tax_id) · ป้ายที่ตรงหลายอัน = อันที่จบใกล้กรอบเลขที่สุด (ท้ายข้อความ) เสมอกัน = เลขภาษี
3. ไม่มีป้ายที่รู้จัก แต่ได้เลขที่ผ่าน checksum เลขภาษี (``is_valid_thai_tax_id`` กำหนดความยาว) → ``tax_id`` (reason ``checksum shape``) กรอบเลขความยาวอื่นไม่เดาฟิลด์
4. นอกนั้น ``unknown``: ไม่เติม ให้คำใบ้พร้อมเลขที่อ่านได้

ป้ายข้างกรอบเลขอ่านจากแถบภาพสองแถบ สูงเท่ากรอบเลข: ซ้ายของกรอบเลขแถวเดียวกัน แล้วเหนือกรอบเลข (ถ้าซ้ายไม่ตรงป้ายใด) หน่วยความสูงของกรอบเลขเลือกเพราะบรรทัดข้อความหนึ่งบรรทัด
สูงใกล้เคียงช่อง (เหตุผลเชิงโครงสร้าง ยังไม่ได้วัด) ."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..doctypes import Profile, alias_regex
from ..validation.tax_id import is_valid_thai_tax_id
from .patterns import TAX_ID_LABEL_RE

DOC = "document_fields."
FILLABLE_TYPES = ("code", "tax_id")  # ฟิลด์ในโปรไฟล์ที่รับเลขจากกรอบเลขได้ (ยอดเงิน/วันที่/ข้อความ = ไม่เติม ให้คำใบ้)


@dataclass
class CombDecision:
    field: str | None  # "tax_id" | "document_fields.<key>" | None (ไม่รู้)
    reason: str  # "mode" | "label matched" | "checksum shape" | "unknown"
    label: str | None = None  # ข้อความป้ายที่ตรง
    detail: str = ""  # คำอธิบายภาษาไทยสำหรับหน้าตรวจ

    def __str__(self) -> str:
        return f"{self.reason}: {self.detail}" if self.detail else self.reason


def label_boxes(bbox: tuple[int, int, int, int], size: tuple[int, int]) -> tuple[tuple | None, tuple | None]:
    """(แถบซ้าย, แถบเหนือ) ของกรอบเลขที่ ``bbox`` = (x0, y0, x1, y1) บนภาพ ``size`` = (กว้าง, สูง) · แต่ละแถบสูงเท่ากรอบเลข ตัดให้อยู่ในภาพ ไม่มีที่ว่าง = None."""
    x0, y0, x1, y1 = bbox
    w, _h = size
    hh = y1 - y0
    left = (0, y0, x0, y1) if x0 > 0 else None
    above = (0, max(0, y0 - hh), min(x1, w), y0) if y0 > 0 else None
    return left, above


def _label_candidates(profile: Profile | None):
    """(ฟิลด์, ป้ายแสดงผล, [regex]) ที่กรอบเลขรับได้ จากป้ายที่ระบบรู้อยู่แล้ว."""
    out = [("tax_id", "เลขประจำตัวผู้เสียภาษี", [TAX_ID_LABEL_RE])]
    for f in (profile.fields if profile else ()):
        out.append((DOC + f.key, f.label, [alias_regex(a) for a in f.aliases]))
    return out


def _known_labels(profile: Profile | None) -> list[tuple[str, str, re.Pattern, str | None]]:
    """ทุกป้ายของโปรไฟล์ (รวมชนิดที่กรอบเลขเติมไม่ได้) ใช้ตัดสินว่าป้ายข้างกรอบเลขเป็นของฟิลด์ที่รู้จักแต่เติมไม่ได้."""
    out = []
    for f in (profile.fields if profile else ()):
        for a in f.aliases:
            out.append((DOC + f.key, f.label, alias_regex(a), f.type))
    return out


def _target_known(target: str, profile: Profile | None) -> bool:
    if target == "tax_id":
        return True
    return any(k == target and t in FILLABLE_TYPES for k, _l, _rx, t in _known_labels(profile))


def decide_field(read, label_text: str, profile: Profile | None, mode: str = "auto") -> CombDecision:
    """ตัดสินฟิลด์ของกรอบเลขหนึ่งกรอบเลข (กติกาในหัวไฟล์) ``read`` = ``CombRead`` ``label_text`` = ข้อความป้ายที่อ่านได้ข้างกรอบเลข (ว่างได้)."""
    if mode not in ("auto", "off"):
        if _target_known(mode, profile):
            return CombDecision(mode, "mode", None, f"ตั้งโหมด combs.mode={mode}")
        return CombDecision(None, "unknown", None, f"โหมด {mode} ไม่ตรงฟิลด์ที่ระบบรู้ในเอกสารชนิดนี้")
    best: tuple[int, int, str, str, str] | None = None  # (ตำแหน่งท้าย, ลำดับเสมอ, ฟิลด์, ป้ายแสดงผล, ข้อความที่ตรง)
    fillable = {k for k, _l, _rx, t in _known_labels(profile) if t in FILLABLE_TYPES}
    for strip in (label_text or "").split("\n"):  # แถบซ้ายก่อน: แถบแรกที่มีป้ายตรงชนะ
        for key, shown, rxs in _label_candidates(profile):
            if key != "tax_id" and key not in fillable:
                continue
            for rx in rxs:
                for m in rx.finditer(strip):
                    cand = (m.end(), 1 if key == "tax_id" else 0, key, shown, m.group(0))
                    if best is None or cand[:2] > best[:2]:
                        best = cand
        if best:
            break
    if best:
        return CombDecision(best[2], "label matched", best[4], f"ป้ายข้างกรอบเลข \"{best[4]}\" ตรงกับ {best[3]}")
    if read is not None and read.digits and is_valid_thai_tax_id(read.digits):
        return CombDecision("tax_id", "checksum shape", None, "ไม่พบป้ายที่รู้จัก แต่เป็นเลขที่มีรูปเลขภาษี (ผ่าน checksum)")
    seen = f" (ป้ายข้างกรอบเลข: {label_text.strip()})" if (label_text or "").strip() else " (ไม่พบป้ายข้างกรอบเลข)"
    return CombDecision(None, "unknown", None, "ไม่รู้ว่าเป็นฟิลด์ไหน" + seen)


def read_label_text(img, bbox, reader) -> str:
    """ข้อความป้ายข้างกรอบเลข: แถบซ้ายก่อน ถ้าไม่ตรงป้ายที่รู้จักค่อยอ่านแถบเหนือ (ไม่อ่านแถบที่สองเมื่อแถบแรกตรงแล้ว) ·
    ``reader`` = ตัวอ่านภาพบรรทัด (CPU) ทีละภาพ · คืนข้อความของแถบที่ใช้ (ต่อกันด้วยขึ้นบรรทัดใหม่ เมื่อใช้ทั้งสองแถบ: แถบซ้ายก่อน)."""
    h, w = img.shape[:2]
    texts: list[str] = []
    for box in label_boxes(tuple(bbox), (w, h)):
        if box is None:
            continue
        x0, y0, x1, y1 = box
        if x1 - x0 < 1 or y1 - y0 < 1:
            continue
        text = (reader(img[y0:y1, x0:x1]) or "").strip()
        if not text:
            continue
        texts.append(text)
        if TAX_ID_LABEL_RE.search(text):  # ป้ายของโปรไฟล์ไม่รู้ตอนอ่านภาพ (ชนิดเอกสารรู้ทีหลังขั้นสกัด) จึงหยุดเมื่อพบป้ายเลขภาษีเท่านั้น
            break
    return "\n".join(texts)
