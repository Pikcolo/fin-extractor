"""อ่านกรอบเลขตัวเลข (กี่ช่องก็ได้; เลขภาษี = กรอบเลขที่อ่านได้ 13 หลักผ่าน checksum) (sections/regions/comb_contour.py) แล้วเติม tax_id จริงในผลสกัด + คำใบ้หน้าตรวจ (ใช้ได้กับทุกเอกสารที่พบกรอบเลข ไม่ผูกชนิด/แบบฟอร์ม).

ตัวอ่านเป็นฟังก์ชันที่ส่งเข้ามา (ภาพ → ข้อความ) ไม่สร้างตัวอ่านที่นี่ ไม่แตะ GPU · ตัวอ่านหลัก = ``read_comb_row``: อ่านทั้งแถวเป็นภาพบรรทัดเดียว
(``comb_contour.row_image``) ทีเดียว ส่วนการดูว่าช่องไหนมีเลข (``cell_has_digit``) ใช้ตัดสินกรอบเลขว่าง/ชี้ช่องที่ว่างเท่านั้น (อ่านทีละช่องได้ราว 9/13 บน 001307 อ่านทั้งแถวได้ 13/13).
กติกา (เลขภาษี): เติมฟิลด์เมื่อค่าเดิมว่าง/ไม่ผ่าน checksum และกรอบเลขอ่านได้เลขที่ผ่าน checksum เท่านั้น (ความยาวมาจาก ``is_valid_thai_tax_id``) ·
ค่าเดิมที่ผ่าน checksum ไม่ถูกแทนที่ (ถ้าไม่ตรงกับกรอบเลขใส่คำใบ้) · กรอบเลขว่างทั้งแถว = ไม่มีผู้สมัคร."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from ..schema import IndependentEvidence
from ..validation.tax_id import is_valid_thai_tax_id
from .patterns import normalize_tax_id


@dataclass
class CombRead:
    digits: str | None  # เลขทุกช่องเมื่ออ่านได้ครบจำนวนช่องของกรอบเลข (กี่หลักก็ได้) ไม่งั้น None
    bad_cells: list[int] = field(default_factory=list)  # ดัชนีช่อง (นับจาก 0) ที่ว่าง/อ่านไม่เป็นเลขหลักเดียวเมื่อบางช่องมีเลข
    empty: bool = False  # ทุกช่องว่าง
    text: str = ""  # ข้อความดิบที่ตัวอ่านตอบ (ไว้แสดง/ใส่ในข้อความเอกสาร)
    label_text: str = ""  # ข้อความป้ายข้างกรอบเลข (comb_field.read_label_text) ว่าง = ไม่ได้อ่าน/ไม่พบ
    n_cells: int = 0  # จำนวนช่องที่กรอบเลขนี้มี (จากภาพ; 0 = ไม่ทราบ) ไว้ใส่คำใบ้ ไม่ใช่เงื่อนไขอ่าน
    decision: object | None = None  # comb_field.CombDecision ที่ pipeline.apply_combs ใส่ (ฟิลด์ที่กรอบเลขนี้เป็น + เหตุผล)


def read_comb(cell_images: list, reader: Callable[[object], str]) -> CombRead:
    """อ่านทีละช่องด้วย ``reader`` (ช่องเดียวต่อครั้ง)."""
    texts = [(reader(img) or "").strip() for img in cell_images]
    if all(not t for t in texts):
        return CombRead(None, [], True)
    bad = [i for i, t in enumerate(texts) if not (len(t) == 1 and t.isdigit())]
    digits = normalize_tax_id("".join(texts)) if not bad else None
    return CombRead(digits, bad)


def read_comb_row(has_digit: list[bool], row_img, reader: Callable[[object], str]) -> CombRead:
    """อ่านทั้งกรอบเลขด้วยภาพบรรทัดเดียว (``row_image``) ``has_digit`` = ช่องไหนมีชิ้นเลข (``cell_has_digit``): ไม่มีสักช่อง = กรอบเลขว่าง (ไม่เรียกตัวอ่าน)
    ข้อความที่ได้ตัดทุกอย่างที่ไม่ใช่เลขทิ้ง (ตัวอ่านใส่ขีดคั่นระหว่างเลขเอง) ได้ครบจำนวนช่องจึงนับเป็นค่า ไม่ครบ → ไม่มีค่า และชี้ช่องที่ไม่มีเลขใน ``bad_cells``."""
    if not any(has_digit):
        return CombRead(None, [], True, n_cells=len(has_digit))
    text = (reader(row_img) or "").strip()
    digits = re.sub(r"\D", "", normalize_digits_th(text))
    if len(digits) == len(has_digit):
        return CombRead(digits, [], False, text, n_cells=len(has_digit))
    return CombRead(None, [i for i, h in enumerate(has_digit) if not h], False, text, n_cells=len(has_digit))


def normalize_digits_th(text: str) -> str:
    """เลขไทย ๐-๙ → 0-9 (ตัวอ่านอาจตอบเลขไทย)."""
    return text.translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))


def read_page_combs(img, reader: Callable[[object], str], patterns=None, read_labels: bool = False, min_cells: int | None = None) -> list[CombRead | None]:
    """กรอบเลขทุกกรอบเลขในหน้า (``find_combs`` เรียงบนลงล่าง) → ผลอ่านรายกรอบเลข ตามลำดับเดียวกัน · ไม่พบกรอบเลข = []. ไม่แตะ GPU: ``reader`` เป็นตัวอ่านที่ผู้เรียกส่งมา (CPU)
    ``read_labels`` = อ่านป้ายข้างกรอบเลขที่ไม่ว่างด้วย (``comb_field.read_label_text``) เก็บใน ``label_text`` ไว้ให้ ``decide_field`` ตัดสิน
    (กรอบเลขกี่ช่องก็อ่าน ``min_cells`` = combs.min_cells: จะเป็นฟิลด์ไหนให้ป้ายบอก ไม่ใช่เลขภาษีโดยอัตโนมัติ)."""
    from ..sections.regions import comb_contour as cc
    from .comb_field import read_label_text

    out: list[CombRead | None] = []
    for comb in cc.find_combs(img, **({"patterns": patterns} if patterns else {}), **({"min_cells": min_cells} if min_cells else {})):
        r = read_comb_row(cc.cell_has_digit(img, comb), cc.row_image(img, comb), reader)
        if read_labels and not r.empty:
            r.label_text = read_label_text(img, comb["bbox"], reader)
        out.append(r)
    return out


def reconcile_tax_id(current: str | None, read: CombRead | None) -> tuple[str | None, str | None]:
    """(ค่าที่ใช้, คำใบ้ให้คนตรวจ | None) ไม่มีกรอบเลข/กรอบเลขว่าง → (current, None)."""
    if read is None or read.empty:
        return current, None
    cur_ok = is_valid_thai_tax_id(current)
    if read.digits and is_valid_thai_tax_id(read.digits):
        if not cur_ok:
            return read.digits, f"เลขภาษีเติมจากกรอบเลขภาษีในภาพ ({read.digits}) ตรวจกับภาพอีกครั้ง"
        if read.digits != current:
            diff = [i + 1 for i, (a, b) in enumerate(zip(current, read.digits)) if a != b]
            return current, f"เลขจากกรอบเลข {read.digits} ไม่ตรงกับค่าที่สกัดได้ (ต่างช่องที่ {', '.join(map(str, diff))}): คงค่าเดิมไว้ ตรวจกับภาพ"
        return current, None
    if cur_ok:
        return current, None  # กรอบเลขอ่านพลาด แต่ค่าเดิมผ่าน checksum: ไม่รบกวน
    why = f"ช่องที่ {', '.join(str(i + 1) for i in read.bad_cells)} ว่าง/อ่านไม่ได้" if read.bad_cells else "ไม่ผ่าน checksum"
    return current, f"กรอบเลขภาษีในภาพอ่านได้ไม่ครบหรือ{why}: ไม่เติมค่า ตรวจกับภาพ"


def comb_hint(current: str | None, read: CombRead | None) -> str | None:
    """โหมดคำใบ้อย่างเดียว: ข้อความให้คนตรวจ | None ไม่คืนและไม่เปลี่ยนค่าใดเลย (ไม่ผูกกรอบเลขกับฝ่ายใด จึงไม่เติมฟิลด์)
    ต่างจาก ``reconcile_tax_id`` ที่เติมค่าได้: ที่นี่ค่าว่าง/ผิด checksum ได้แค่คำใบ้."""
    if read is None or read.empty:
        return None
    cur_ok = is_valid_thai_tax_id(current)
    if read.digits and is_valid_thai_tax_id(read.digits):
        if read.digits == current:
            return None
        if cur_ok:
            return f"กรอบเลขภาษีในภาพอ่านได้ {read.digits} (ผ่าน checksum) ไม่ตรงกับค่าที่สกัดได้ อาจเป็นเลขอีกฝ่าย ตรวจกับภาพ"
        return f"กรอบเลขภาษีในภาพอ่านได้ {read.digits} (ผ่าน checksum) ไม่ได้เติมค่าให้ ตรวจกับภาพ ว่าเป็นของฝ่ายใด"
    if cur_ok:
        return None
    why = f"ช่องที่ {', '.join(str(i + 1) for i in read.bad_cells)} ว่าง/อ่านไม่ได้" if read.bad_cells else "ไม่ผ่าน checksum"
    return f"กรอบเลขภาษีในภาพอ่านได้ไม่ครบหรือ{why}: ไม่ได้เติมค่า ตรวจกับภาพ"


def comb_signal(current: str | None, digits: str | None) -> IndependentEvidence | None:
    """สัญญาณการอ่านอิสระของกรอบเลขเทียบกับค่าจากข้อความ (ก่อนเติม) ``digits`` = เลขที่กรอบเลขอ่านได้ครบ ไม่ครบ/ว่าง = None (ไม่มีอะไรให้เทียบ)
    ไม่มีค่าเดิม (หรือค่าเดิมถูกแทนที่เพราะไม่ผ่าน checksum) = ค่ามาจากกรอบเลขอย่างเดียว one_sided · ตรงกัน = agree (ไม่ยืนยันว่าถูก) · ต่างกัน = disagree."""
    if not digits:
        return None
    if not current or not is_valid_thai_tax_id(current):
        return IndependentEvidence(status="one_sided", sources=["comb"], reason=f"ค่านี้มาจากกรอบเลขในภาพ ({digits}) ไม่มีข้อความ OCR มาเทียบ")
    if current == digits:
        return IndependentEvidence(status="agree", sources=["text", "comb"], reason="กรอบเลขในภาพกับข้อความ OCR ได้ค่าตรงกัน (ตรงกันไม่ได้แปลว่าถูก)")
    return IndependentEvidence(status="disagree", sources=["text", "comb"], reason=f"กรอบเลขในภาพอ่านได้ {digits} ไม่ตรงกับค่าจากข้อความ OCR ({current})")
