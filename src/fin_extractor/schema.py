"""Data Contract — โครงสร้าง JSON มาตรฐานของผลลัพธ์.

ทุก engine (ตัวอ่านทุกตัว + rules / LLM) ต้องคืนค่าเป็น ``ExtractionResult``
เพื่อให้ระบบปลายทางใช้ได้โดยไม่ต้องรู้ว่ามาจาก engine ไหน
รัน ``python -m fin_extractor schema`` เพื่อ export เป็น schemas/invoice.schema.json

ยอดเงินเป็น ``Decimal`` (JSON เป็นสตริง เช่น "47.56") ปัดเป็น 2 ตำแหน่งตามหน่วยสตางค์ของบาท
``vat_rate``, ``quantity`` และ ``unit_price`` เป็น Decimal เช่นกันแต่ไม่ถูกปัดเศษ
"""

from __future__ import annotations

from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer

SCHEMA_VERSION = "4.5"  # 4.5: model_decisions[*].type score + score (0-1) · decision.fields[*].model_score (optional คะแนนของ decision model รายฟิลด์ แสดงผลอย่างเดียว ไม่เปลี่ยน confidence) · 4.4: decision.fields[*].signals.model_check (optional: decision model ตอบตรง/ต่างจากค่าที่ระบบเลือก ทำให้ confidence เข้มขึ้นได้อย่างเดียว) · model_decisions[*].expected · 4.3: model_decisions (optional: คำตอบของ decision model แบบ shadow ต่อคำถาม ไม่เปลี่ยน data/review/status ดู docs/22) · 4.2: decision (optional: ผลของ decision engine รายฟิลด์ confidence high/medium/low + signals + suggested_value) · 4.1: review[*].independent (เพิ่มแบบ optional: สถานะการอ่านอิสระมาเทียบ) · 4.0: field_evidence → review (ระดับ + เหตุผล) · ตัด missing_fields/handwritten_fields ออกจาก JSON (ดู docs/05-validation-output.md)
_CENT = Decimal("0.01")


def _to_cents(v: Decimal | None) -> Decimal | None:
    return v.quantize(_CENT, rounding=ROUND_HALF_UP) if v is not None else None


class LineItem(BaseModel):
    description: str
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = Field(None, description="ยอดเงินของรายการ (ก่อนส่วนลดท้ายบิล)")

    @field_validator("amount")
    @classmethod
    def _amount_cents(cls, v):
        return _to_cents(v)


class Party(BaseModel):
    name: str | None = None
    tax_id: str | None = Field(None, pattern=r"^\d{13}$", description="เลขประจำตัวผู้เสียภาษี 13 หลัก")
    branch: str | None = Field(None, description="สำนักงานใหญ่ / เลขสาขา 5 หลัก")
    address: str | None = None


# รายชื่อฟิลด์แกนกลางที่ที่อื่นต้องรู้ อยู่ที่นี่ที่เดียว (เพิ่มฟิลด์ใหม่: แก้ที่นี่ + โมเดล แล้วเทสต์ tests/test_field_registry.py บอกว่าที่ไหนต้องตามอีก)
PARTY_KEYS = tuple(Party.model_fields)  # name, tax_id, branch, address
ITEM_KEYS = tuple(LineItem.model_fields)  # description, quantity, unit_price, amount
# ฟิลด์ยอดเงินของ InvoiceData ตามลำดับที่พิมพ์ในเอกสาร (vat_rate เป็นอัตรา ไม่ใช่ยอดเงิน จึงไม่อยู่ใน MONEY_KEYS)
CORE_AMOUNT_KEYS = ("subtotal", "discount", "amount_before_vat", "non_taxable_amount", "vat_rate", "vat_amount", "total_amount")
MONEY_KEYS = tuple(k for k in CORE_AMOUNT_KEYS if k != "vat_rate")


class ExtraField(BaseModel):
    """รายการหมายเหตุ (remark): ข้อมูลที่เอกสารพิมพ์ไว้แต่ไม่มีช่องใน schema ของชนิดเอกสารนั้น (เช่น เลขที่ใบสั่งซื้อ, เงื่อนไขชำระเงิน)."""

    label: str = Field(description="ป้ายตามที่เอกสารพิมพ์ ใช้ภาษาเดิมของเอกสาร")
    value: str = Field(description="ค่าตามที่เอกสารพิมพ์ เป็นสตริงตามเดิม ไม่แปลงชนิด")
    kind: Literal["pair", "unmapped"] = Field(
        "pair", description="pair = บรรทัดรูป ป้าย: ค่า ที่ไม่มีช่องรองรับ · unmapped = บรรทัดที่มียอดเงิน/วันที่/เลขภาษี แต่ไม่มีช่องรับค่านั้น (ป้าย = (ไม่มีช่องรองรับ) ค่า = ทั้งบรรทัด)")
    source_chunk: str | None = Field(None, description="รหัส section ที่บรรทัดนี้มาจาก (sNN ใน .md ของขั้น OCR รายส่วน) None = ไม่ทราบ (ข้อความไม่มีคอมเมนต์ <!-- sNN -->)")


class RejectedValue(BaseModel):
    """ค่าที่ LLM เสนอแต่ด่านของ hybrid ปัดตก เก็บไว้ให้คน debug ได้ว่าทำไมช่องนั้นว่าง."""

    key: str = Field(description="คีย์ฟิลด์ เช่น vendor.tax_id")
    reason: str


class InvoiceData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    document_type: str | None = Field(None, description="ชนิดเอกสารตามที่ระบบสกัดได้ (rules ได้ชื่อชนิดจาก document_kinds ใน configs/default.yaml เช่น tax_invoice/receipt/delivery_note, LLM ตอบข้อความอิสระ)")
    document_profile: str | None = Field(
        None, description="โปรไฟล์ที่ใช้กำหนดฟิลด์ (ชื่อใน configs/default.yaml → document_types; generic = ไม่ตรงชนิดใดเลย)")
    vendor: Party = Field(default_factory=Party)
    buyer: Party = Field(default_factory=Party)
    book_no: str | None = Field(None, description="เล่มที่ (บิลเล่ม) ใช้คู่กับ invoice_no กันเอกสารซ้ำ")
    invoice_no: str | None = None
    date: Date | None = Field(None, description="ISO-8601 (ค.ศ.) — แปลงจาก พ.ศ. แล้ว")
    currency: str = "THB"
    items: list[LineItem] = Field(default_factory=list)
    subtotal: Decimal | None = Field(None, description="รวมเงินก่อนส่วนลด")
    discount: Decimal | None = None
    amount_before_vat: Decimal | None = Field(None, description="มูลค่าก่อนภาษีมูลค่าเพิ่ม (เฉพาะส่วนที่เสียภาษี)")
    non_taxable_amount: Decimal | None = Field(None, description="มูลค่าที่ไม่ต้องเสียภาษีมูลค่าเพิ่ม (ยกเว้นภาษี) ที่รวมอยู่ในยอดรวม: ยอดรวม = มูลค่าก่อนภาษี + VAT + ค่านี้")
    vat_rate: Decimal | None = Field(None, description="เช่น 0.07")
    vat_amount: Decimal | None = None
    total_amount: Decimal | None = Field(None, description="ยอดสุทธิรวม VAT")
    document_fields: dict[str, str] = Field(
        default_factory=dict,
        description="ฟิลด์เฉพาะชนิดเอกสาร คีย์ตามโปรไฟล์ (เช่น หัก ณ ที่จ่าย: total_paid, total_tax_withheld) "
        "ค่าเป็นสตริงที่ normalize แล้วตามชนิดที่โปรไฟล์ประกาศ: money=ทศนิยมไม่มีจุลภาค, date=ISO ค.ศ., tax_id=13 หลัก, percent=ทศนิยม",
    )
    remark: list[ExtraField] = Field(
        default_factory=list,
        description="หมายเหตุ: ข้อมูลอื่นที่เอกสารพิมพ์ไว้แต่ไม่มีช่องข้างบนหรือใน document_fields (ป้าย + ค่า) ห้ามใส่ข้อมูลที่มีช่องอยู่แล้ว",
    )

    @field_validator(*MONEY_KEYS)
    @classmethod
    def _money_cents(cls, v):
        return _to_cents(v)


class ValidationCheck(BaseModel):
    name: str
    passed: bool | None = Field(None, description="None = ข้อมูลไม่พอให้ตรวจ")
    detail: str = ""
    fields: list[str] = Field(
        default_factory=list,
        description="field ที่ check นี้ใช้จริง (ชื่อแบบ vendor.tax_id, items[0].amount) — ว่างเมื่อข้อมูลไม่พอให้ตรวจ",
    )


EvidenceLevel = Literal["missing", "not_applicable", "conflict", "verified", "unverified"]


IndependentStatus = Literal["agree", "disagree", "one_sided", "none"]


class IndependentEvidence(BaseModel):
    """การอ่านอิสระที่มาเทียบกับค่าของฟิลด์นี้ **เป็นสัญญาณไฮไลต์ ไม่ใช่เฉลย**: ``agree`` ไม่ทำให้ฟิลด์เป็น verified
    (engine อ่านภาพเดียวกันพลาดพร้อมกันได้) ``disagree`` ทำให้ฟิลด์เข้มขึ้นเป็น conflict ได้อย่างเดียว (docs/draft-14 §4)."""

    status: IndependentStatus = Field(
        description="agree=สองแหล่งอ่านได้ค่าเดียวกัน · disagree=ต่างกัน ควรดูภาพ · one_sided=ค่ามาจากแหล่งเดียวที่ไม่มีข้อความหลักมาเทียบ (กรอบเลข/ตัวอ่านเสริม/LLM) · none=ไม่มีการอ่านอิสระมาเทียบ")
    sources: list[str] = Field(default_factory=list, description="แหล่งที่เกี่ยวข้อง: text | comb | secondary_reader | rules | llm")
    reason: str = ""


class FieldEvidence(BaseModel):
    """หลักฐานละเอียดของ field หนึ่งช่อง **ใช้ภายใน** (validation/evidence.py) แล้วสรุปเป็น ``FieldReview`` ที่บันทึกในผล
    (schema 3.0 บันทึกตัวนี้ตรง ๆ ใน ``field_evidence`` ช่องส่วนใหญ่ว่างเสมอ) ไม่ใช่ความน่าจะเป็น ไม่มีน้ำหนักหรือ threshold."""

    level: EvidenceLevel = Field(
        description="missing=เอกสารชนิดนี้ควรมีแต่หาไม่เจอ · not_applicable=เอกสารชนิดนี้ไม่มีฟิลด์นี้ · conflict=ขัดแย้ง ต้องแก้หรือยืนยัน · "
        "verified=มี check ผ่านและไม่มีอะไรขัด · unverified=ไม่มีตัวยืนยัน ให้ดูเทียบภาพ"
    )
    value: str | None = Field(None, description="ค่าที่ระบบสกัดได้ (เป็นสตริง) ไว้เทียบกับภาพ")
    format_valid: bool | None = Field(None, description="ผ่านรูปแบบ (เลขภาษี 13 หลัก + checksum); None = field นี้ไม่มีกฎรูปแบบ")
    checks_passed: list[str] = Field(default_factory=list, description="check ที่ผ่านและยืนยันค่านี้ได้")
    checks_failed: list[str] = Field(default_factory=list, description="check ที่ใช้ค่านี้และไม่ผ่าน")
    grounded: bool | None = Field(None, description="ค่าปรากฏในข้อความที่อ่านได้หรือไม่; None = ไม่ได้ตรวจ")
    sources_agree: bool | None = Field(None, description="rules กับ LLM ได้ค่าเดียวกันหรือไม่; None = มีแหล่งเดียว")
    handwritten: bool | None = Field(None, description="True = อ่านจากลายมือ; None = ยังไม่มีตัวตรวจลายมือ")
    model_conf: float | None = Field(None, description="ยังไม่ได้เก็บ (ต้นทางระดับคำของ OCR ยังไม่ถูกส่งต่อ) จึงเป็น null เสมอ")
    source: str | None = Field(None, description="ตัวสกัดที่ให้ค่านี้: rules หรือ llm")
    hint: str | None = Field(None, description="คำใบ้ให้คนตรวจ เช่น เลขที่ OCR อ่านได้ไม่ครบ (ไม่ใช่ค่าของฟิลด์ ไม่เปลี่ยนสถานะ)")
    independent: IndependentEvidence | None = Field(None, description="สถานะการอ่านอิสระมาเทียบ (None = ไม่มีค่าให้เทียบ)")


class FieldReview(BaseModel):
    """ฟิลด์หนึ่งช่องในมุมของคนตรวจ: ต้องดูไหม และทำไม (ค่าอยู่ใน ``data`` ที่เดียว)."""

    level: EvidenceLevel = Field(
        description="conflict=ขัดแย้ง ต้องแก้หรือยืนยัน · missing=เอกสารชนิดนี้ต้องมีแต่หาไม่เจอ · unverified=ไม่มีตัวยืนยัน ให้ดูเทียบภาพ · "
        "verified=มี check ผ่านและไม่มีอะไรขัด · not_applicable=เอกสารชนิดนี้ไม่มีฟิลด์นี้"
    )
    reasons: list[str] = Field(default_factory=list, description="เหตุผลเป็นคำพูด เช่น check ที่ไม่ผ่าน, ค่าไม่ปรากฏในข้อความ, check ที่ยืนยันค่านี้")
    source: str | None = Field(None, description="ผู้ให้ค่าเมื่อไม่ใช่ rules: llm | human | ชื่อตัวอ่านเสริม เช่น openthai-text "
                               "(ค่าที่พบเฉพาะในข้อความเสริมของชั้นตรวจความครบ) (ไม่มีคีย์ = rules)")
    independent: IndependentEvidence | None = Field(
        None, description="การอ่านอิสระที่มาเทียบ (agree/disagree/one_sided/none + แหล่ง + เหตุผล) ไว้ไฮไลต์ ไม่ใช่เฉลย · ไม่มีคีย์ = ไฟล์เก่าก่อน 4.1 หรือฟิลด์ไม่มีค่า")

    @model_serializer(mode="wrap")
    def _drop_empty_source(self, handler):
        d = handler(self)
        for k in ("source", "independent"):
            if d.get(k) is None:
                d.pop(k, None)
        return d


Confidence = Literal["high", "medium", "low"]


class DecisionSignals(BaseModel):
    """สัญญาณที่ใช้ตัดสินระดับ confidence ของฟิลด์หนึ่ง เก็บไว้ทุกตัวเพื่ออธิบายย้อนหลังและ calibrate ทีหลัง."""

    ocr_agree: Literal["agree", "conflict", "missing"] = Field(
        "missing", description="การอ่านอิสระจากภาพ (กรอบเลข/ตัวอ่านเสริม) ตรงกับค่านี้ไหม · missing = ไม่มีการอ่านอิสระมาเทียบ (กรณีส่วนใหญ่)")
    rule_llm: Literal["agree", "conflict", "single"] = Field(
        "single", description="rules กับ LLM ได้ค่าเดียวกันไหม (หลัง normalize) · single = มีแหล่งเดียว (หรือปิด LLM)")
    field_rules: Literal["pass", "fail", "na"] = Field("na", description="กฎรายฟิลด์ (checksum เลขภาษี, วันที่จริง/ไม่อนาคต, ยอด ≥ 0)")
    cross_rules: Literal["pass", "fail", "na"] = Field("na", description="กฎข้ามฟิลด์ (check ผลรวม/VAT/ตัวอักษร) ที่ใช้ฟิลด์นี้ · pass = มี check ที่ยืนยันค่านี้ได้")
    rule_names: list[str] = Field(default_factory=list, description="ชื่อกฎที่ไม่ผ่าน (หรือที่ยืนยันค่านี้ เมื่อไม่มีกฎที่ไม่ผ่าน)")
    min_logprob: float | None = Field(None, description="logprob ต่ำสุดของ token ของค่านี้ใน OCR · ยังไม่เก็บ (ต้อง OCR ใหม่บน GPU) จึงเป็น null เสมอ")
    model_check: Literal["agree", "disagree", "na"] = Field(
        "na", description="decision model (shadow) ตอบคำถามรายฟิลด์ตรงกับค่าที่ระบบเลือกไหม · disagree = ทุกคำถามตอบต่างและตอบเหมือนกันทุกลำดับตัวเลือก (ทำให้ระดับเข้มขึ้นหนึ่งขั้น) · agree ไม่ทำให้ระดับสูงขึ้น · na = ไม่ได้ถาม/ไม่พอจะสรุป (ไม่มีคีย์ใน JSON)")

    @model_serializer(mode="wrap")
    def _drop_na_model_check(self, handler):
        d = handler(self)
        if d.get("model_check") == "na":
            d.pop("model_check", None)
        return d


class FieldDecision(BaseModel):
    """ผลตัดสินของฟิลด์หนึ่งช่อง **เป็นคำแนะนำ**: ไม่เขียนทับ ``data`` และไม่ผ่อนระดับหลักฐานของ ``review``."""

    value: str | None = Field(None, description="ค่าที่ engine ยืนยัน (สตริงมาตรฐาน) · null = ไม่เดา ต้องให้คนตัดสิน (ไม่มีค่า / สองแหล่งขัดกันแล้วเลือกเองไม่ได้)")
    confidence: Confidence
    status: Literal["ok", "needs_review"]
    reason: str = ""
    signals: DecisionSignals = Field(default_factory=DecisionSignals)
    suggested_value: str | None = Field(None, description="ค่าที่น่าจะเป็นจาก check ข้ามฟิลด์หรือแหล่งอื่น (ไม่เขียนทับเอง คนเป็นผู้เลือกใช้)")
    model_score: float | None = Field(None, description="คะแนน 0-1 จาก decision model (ดีที่สุดของคำถาม score ของฟิลด์นี้) **แสดงผลอย่างเดียว** ไม่มีผลต่อ confidence/status · ไม่มีคีย์ = ไม่ได้ถาม")

    @model_serializer(mode="wrap")
    def _drop_none_model_score(self, handler):
        d = handler(self)
        if d.get("model_score") is None:
            d.pop("model_score", None)
        return d


class DecisionResult(BaseModel):
    version: str = "1"
    mode: Literal["shadow", "enabled"] = Field(description="shadow = เป็นข้อมูลเพิ่ม ``status``/``data`` ระดับบนไม่เปลี่ยน · enabled = ``status`` เข้มขึ้นได้อย่างเดียว (ไม่ผ่อนลง)")
    document_confidence: Confidence | None = Field(None, description="ระดับต่ำสุดของฟิลด์บังคับ · null = ชนิดนี้ไม่มีฟิลด์บังคับ")
    status: Literal["ready", "check", "incomplete"] = Field(description="ขาดฟิลด์บังคับ → incomplete · มีฟิลด์บังคับ low → check · อื่น ๆ → ready")
    needs_review: list[str] = Field(default_factory=list, description="ฟิลด์ที่ต้องให้คนดู (confidence low) เรียงตามฟิลด์")
    fields: dict[str, FieldDecision] = Field(default_factory=dict)


class ModelDecision(BaseModel):
    """คำตอบของ decision model (OpenThai-SystemOne) ต่อหนึ่งคำถาม **shadow: บันทึกอย่างเดียว** ไม่เปลี่ยน data / review / decision / status (docs/08, docs/22)."""

    task: str = Field(description="doc_type | name_only | missing_hint | unmapped_line")
    key: str = Field(description="ฟิลด์ที่คำถามนี้เกี่ยวข้อง เช่น document_type, vendor.name, total_amount, remark[0]")
    type: Literal["choice", "noul", "score"]
    answer: str = Field(description="ตัวเลือกที่ความน่าจะเป็นสูงสุด (noul: yes/no · score: ระดับที่ความน่าจะเป็นสูงสุด)")
    score: float | None = Field(None, description="score เท่านั้น: คะแนน 0-1 (ค่าเฉลี่ยถ่วงน้ำหนักตามความน่าจะเป็นของระดับ แล้วหารด้วยจำนวนระดับ-1) ยังไม่ได้ calibrate กับงานนี้")
    probabilities: dict[str, float] = Field(description="ความน่าจะเป็นของทุกตัวเลือก (choice: เฉลี่ยจากทุกลำดับตัวเลือก)")
    abstain: float | None = Field(None, description="ความน่าจะเป็นของช่อง abstain ที่โมเดลรายงาน (สูงสุดจากทุกลำดับ) choice เท่านั้น")
    orders: int = Field(1, description="จำนวนลำดับตัวเลือกที่ถาม (ลำดับเปลี่ยนคำตอบได้ จึงถามหลายลำดับ)")
    agreed: bool = Field(True, description="ทุกลำดับเลือกตัวเลือกเดียวกันไหม False = คำตอบพลิกตามลำดับ ควรเชื่อน้อยลง")
    expected: str | None = Field(None, description="คำตอบที่ค่าของระบบบ่งชี้ (เช่น ช่อง total_amount → total_amount) ใช้เทียบว่าโมเดลตอบตรงกับที่ระบบเลือกไหม ไม่มี = ไม่ใช่คำถามเทียบค่า")
    model: str
    instructions: str = Field("", description="คำถามที่ถามโมเดล")
    state: dict = Field(default_factory=dict, description="ข้อมูลที่ป้อนเข้าโมเดลจริง (ไว้ตรวจย้อนหลัง)")


class ExtractionResult(BaseModel):
    schema_version: str = SCHEMA_VERSION
    source_file: str
    page: int = 1
    engine: str = Field(..., description="<engine>[:<โมเดล>]+<ผู้สกัด> เช่น paddle+rules, openthai:OpenThai2.0-OCR-Markdown+rules, typhoon:scb10x/typhoon-ocr1.5-3b+llm")
    data: InvoiceData
    checks: list[ValidationCheck] = Field(default_factory=list)
    review: dict[str, FieldReview] = Field(
        default_factory=dict,
        description="ระดับ + เหตุผลรายฟิลด์ เรียงตามที่ควรตรวจก่อน (conflict → missing → unverified → verified → not_applicable) "
        "คีย์แบบ vendor.tax_id, total_amount, items[0].amount, document_fields.<key> · ฟิลด์ที่ไม่มีค่าและไม่บังคับไม่อยู่ที่นี่",
    )
    status: Literal["ready", "check", "incomplete"]
    ocr_confidence: float | None = Field(None, ge=0, le=1, description="ค่าเฉลี่ยที่ OCR engine รายงานเอง (มีเฉพาะ Paddle / OpenThai Text) ไม่มี = ไม่มีคีย์")
    raw_text: str | None = Field(None, description="ข้อความดิบจากตัวอ่าน (เฉพาะเมื่อสั่ง --keep-raw) ไว้ debug")
    rejected: list[RejectedValue] = Field(default_factory=list, description="ค่าที่ LLM เสนอแต่ไม่ถูกรับ (โหมด hybrid) พร้อมเหตุผล ไม่มี = ไม่มีคีย์")
    model_decisions: list[ModelDecision] = Field(default_factory=list, description="คำตอบของ decision model แบบ shadow (decision_model.enabled) ว่าง = ไม่มีคีย์")
    decision: DecisionResult | None = Field(None, description="ผลของ decision engine (ไม่มีคีย์ = ปิดอยู่ หรือไฟล์เก่าก่อน 4.2)")

    @property
    def missing_fields(self) -> list[str]:
        """ฟิลด์ที่เอกสารชนิดนี้ต้องมีแต่หาไม่เจอ (= ``review`` ระดับ missing) ไม่บันทึกแยกใน JSON แล้ว (ซ้ำกับ review)."""
        return [k for k, r in self.review.items() if r.level == "missing"]

    @model_serializer(mode="wrap")
    def _drop_empty_extras(self, handler):
        """ช่องเสริมที่ว่างไม่ถูกเขียนลง JSON (ค่าใน ``data`` ยังเขียน null ตามเดิม: ไม่มีค่า ≠ ไม่มีช่อง)."""
        d = handler(self)
        for k in ("ocr_confidence", "raw_text"):
            if d.get(k) is None:
                d.pop(k, None)
        if not d.get("rejected"):
            d.pop("rejected", None)
        if d.get("decision") is None:
            d.pop("decision", None)
        if not d.get("model_decisions"):
            d.pop("model_decisions", None)
        return d
