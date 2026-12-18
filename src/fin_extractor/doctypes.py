"""โปรไฟล์ชนิดเอกสาร — กำหนดว่าเอกสารแต่ละชนิดมีฟิลด์อะไร ต้องมีอะไร และใช้ยอดไหนตัดสินว่า "ไม่มียอด".

อ่านจากตาราง ``document_types`` ใน configs/default.yaml (ไม่มีรายชื่อชนิดหรือฟิลด์ฝังในโค้ด) ต่อโปรไฟล์

    aliases        ข้อความที่พิมพ์บนเอกสารที่ใช้จำแนกชนิด (เทียบแบบตัดช่องว่าง/ตัวพิมพ์ ลำดับในไฟล์ = ลำดับความสำคัญ)
    required       field ที่ชนิดนี้ต้องมี (ค่าตั้งต้น = ชุดเดิมของใบกำกับภาษี KEY_FIELDS)
    primary_amount field ที่ถ้าหาไม่เจอแล้วเอกสารเป็น ``incomplete`` (ค่าตั้งต้น total_amount; null = ไม่มีกฎนี้)
    not_applicable field ที่ชนิดนี้ไม่มี (ไม่นับเป็นหาไม่เจอ)
    fields         ฟิลด์เฉพาะชนิด: key, label, type, aliases (ป้ายที่พิมพ์), source (ที่มาของฟิลด์นี้)

โปรไฟล์ที่ไม่มี ``aliases`` เป็นรูปแบบเก่า (มีแค่ ``not_applicable`` เทียบด้วยชื่อชนิด) ยังใช้ได้เหมือนเดิม
ชนิดที่จำแนกไม่ได้ใช้โปรไฟล์ ``generic`` = พฤติกรรมเดิมของใบกำกับภาษีทุกประการ
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

GENERIC = "generic"
PARTY_ATTR_LABELS = {"name": "ชื่อ", "tax_id": "เลขผู้เสียภาษี", "branch": "สาขา", "address": "ที่อยู่"}
FIELD_TYPES = ("text", "code", "money", "date", "tax_id", "percent")
KEY_FIELDS = ("vendor.name", "vendor.tax_id", "invoice_no", "date", "total_amount")
# ชื่อ check ทั้งหมดของ validation/checks.py (โปรไฟล์ประกาศ ``checks`` จากรายการนี้เท่านั้น)
KNOWN_CHECKS = ("vendor_tax_id_checksum", "buyer_tax_id_checksum", "items_sum", "discount",
                "before_vat_plus_vat", "vat_rate", "date_range",
                "amount_in_words", "income_rows_sum")
DOC_PREFIX = "document_fields."


def get_field(d: Any, key: str, *, strict: bool = True) -> Any:
    """ค่าของ field แบบ ``vendor.name`` หรือ ``document_fields.total_paid`` (ฟิลด์ประจำชนิดอยู่ใน dict ไม่มีคีย์ = None).
    strict=True: key ที่ไม่มีในโมเดลโยน AttributeError (สถานะ/ความครบ: key ผิดต้องไม่เงียบ) · strict=False: ได้ None (check ที่ถือว่า "ข้อมูลไม่ครบ")."""
    if key.startswith(DOC_PREFIX):
        return d.document_fields.get(key[len(DOC_PREFIX):])
    obj = d
    for part in key.split("."):
        obj = getattr(obj, part) if strict else getattr(obj, part, None)
    return obj


def squash(text: str) -> str:
    """ตัดช่องว่างทุกชนิดและ ``|`` แล้วทำเป็นตัวพิมพ์เล็ก — OCR ไทยแทรกช่องว่างกลางคำได้."""
    return "".join(str(text).replace("|", " ").split()).casefold()


def alias_regex(alias: str) -> re.Pattern:
    """regex ของป้ายที่ยอมให้มีช่องว่างแทรกระหว่างตัวอักษร (ใช้หาตำแหน่งป้ายในบรรทัดต้นฉบับ)."""
    chars = [re.escape(c) for c in alias if not c.isspace()]
    return re.compile(r"\s*".join(chars), re.I)


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    type: str = "text"
    aliases: tuple[str, ...] = ()
    source: str = ""
    nth: int = 0  # money: ยอดลำดับที่เท่าไรหลังป้าย (0 = ตัวแรก) ใช้เมื่อเอกสารพิมพ์หลายยอดในบรรทัดเดียว
    of: int | None = None  # money: บรรทัดนั้นต้องมีกี่ยอดพอดี ไม่ครบ = ไม่ให้ค่า (กันหยิบยอดผิดตัวเมื่อ OCR ทำยอดหายไป)
    next_line: bool = False  # text: ถ้าหลังป้ายไม่มีค่าที่ใช้ได้ ลองบรรทัดถัดไป (เช่น 50 ทวิ ชื่ออยู่บรรทัดใต้ป้ายผู้ถูกหักภาษี)
    next_line_caption: bool = False  # text: เหมือน next_line แต่รับเฉพาะบรรทัดถัดไปที่ขึ้นต้นด้วยป้ายกำกับชื่อ ("Name |", "Customer Name:")
    words_of: str | None = None  # text: ช่องนี้คือจำนวนเงินตัวอักษรของช่องเงินไหน (คีย์แบบ flatten เช่น total_amount, document_fields.total_paid) ใช้กับ check amount_in_words

    def __post_init__(self) -> None:
        if self.type not in FIELD_TYPES:
            raise ValueError(f"field '{self.key}': type '{self.type}' ไม่รู้จัก (ใช้ได้: {', '.join(FIELD_TYPES)})")
        if self.nth < 0 or (self.of is not None and self.nth >= self.of):
            raise ValueError(f"field '{self.key}': nth={self.nth} ต้องน้อยกว่า of={self.of}")


@dataclass(frozen=True)
class PartyBlocks:
    """แบบฟอร์มที่แต่ละฝ่ายมีบล็อกป้ายของตัวเอง (50 ทวิ): ``parties`` = {vendor|buyer: ป้ายต้นบล็อก}, ``end`` = คำที่บอกว่าบล็อกสุดท้ายจบแล้ว
    ``roles`` = ความหมายของแต่ละฝ่ายในชนิดนี้ (ส่งให้ LLM ใน schema แทนความหมายทั่วไป "ผู้ขาย/ผู้ซื้อ")."""
    parties: dict[str, tuple[str, ...]]
    end: tuple[str, ...] = ()
    roles: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for p, aliases in self.parties.items():
            if p not in ("vendor", "buyer") or not aliases:
                raise ValueError(f"party_blocks: '{p}' ต้องเป็น vendor/buyer และมี aliases อย่างน้อยหนึ่งคำ")


@dataclass(frozen=True)
class Profile:
    name: str
    title: str = ""
    aliases: tuple[str, ...] = ()
    required: tuple[str, ...] = KEY_FIELDS
    primary_amount: str | None = "total_amount"
    not_applicable: frozenset[str] = frozenset()
    fields: tuple[FieldSpec, ...] = ()
    checks: tuple[str, ...] | None = None  # check ที่ใช้กับชนิดนี้ (None = ทุกข้อ) ข้อที่ไม่ได้ระบุรายงานเป็น passed=null "ไม่ใช้กับเอกสารชนิดนี้"
    core_labels: tuple[FieldSpec, ...] = ()  # ป้ายของฟิลด์แกนกลางที่ชนิดนี้ใช้แทนค่าตั้งต้น (key เดียวกัน = ทับ)
    comb_parties: tuple[str, ...] = ()  # ฝ่ายของกรอบเลขภาษีตามลำดับบนลงล่างของแบบฟอร์ม (50 ทวิ: buyer = ผู้หักก่อน แล้ว vendor = ผู้ถูกหัก) ว่าง = ไม่รู้ ไม่เดา
    party_blocks: PartyBlocks | None = None  # ฟอร์มที่บอกฝ่ายด้วยป้ายบล็อก ไม่ใช่ตำแหน่ง (None = ใช้กฎตามตำแหน่งของ rules)
    _squashed: tuple[str, ...] = field(default=(), repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_squashed", tuple(squash(a) for a in self.aliases))
        for c in self.checks or ():
            if c not in KNOWN_CHECKS:
                raise ValueError(f"profile '{self.name}': check '{c}' ไม่รู้จัก (ใช้ได้: {', '.join(KNOWN_CHECKS)})")
        known = {DOC_PREFIX + f.key for f in self.fields}
        for r in self.required:
            if r.startswith(DOC_PREFIX) and r not in known:
                raise ValueError(f"profile '{self.name}': required '{r}' ไม่มีใน fields")
        if self.primary_amount and self.primary_amount.startswith(DOC_PREFIX) and self.primary_amount not in known:
            raise ValueError(f"profile '{self.name}': primary_amount '{self.primary_amount}' ไม่มีใน fields")

    def matches(self, squashed_text: str) -> bool:
        return any(a and a in squashed_text for a in self._squashed)

    @property
    def words(self) -> tuple[tuple[str, str], ...]:
        """(ช่องจำนวนเงินตัวอักษร, ช่องเงินที่ต้องตรงกัน) ของ check amount_in_words."""
        return tuple((DOC_PREFIX + f.key, f.words_of) for f in self.fields if f.words_of)

    def spec(self, key: str) -> FieldSpec | None:
        return next((f for f in self.fields if f.key == key), None)

    def party_labels(self) -> dict[str, str]:
        """ป้ายแสดงผลของ ``vendor.*`` / ``buyer.*`` ตามชื่อที่ฟอร์มของชนิดนี้เรียกฝ่าย (``party_blocks.<ฝ่าย>.role``) ไม่มี = ใช้ป้ายทั่วไป ผู้ขาย/ผู้ซื้อ."""
        roles = self.party_blocks.roles if self.party_blocks else {}
        return {f"{p}.{a}": f"{role}: {label}" for p, role in roles.items() for a, label in PARTY_ATTR_LABELS.items()}



GENERIC_PROFILE = Profile(name=GENERIC, title="ทั่วไป (ใบกำกับภาษี/ใบเสร็จ/invoice)")

# ฟิลด์แกนกลางที่อ่านจากป้ายได้ตอนนี้ (ป้ายอยู่ที่ config: core_labels ค่าตั้งต้น และ document_types.<ชนิด>.core_labels)
CORE_LABEL_KEYS = ("buyer.name", "vendor.name")


def _specs(items, *, core: bool = False) -> tuple[FieldSpec, ...]:
    specs = tuple(
        FieldSpec(key=f["key"], label=f.get("label", f["key"]), type="text" if core else f.get("type", "text"),
                  aliases=tuple(f.get("aliases", ())), source=f.get("source", ""),
                  nth=f.get("nth", 0), of=f.get("of"), next_line=bool(f.get("next_line", False)),
                  next_line_caption=bool(f.get("next_line_caption", False)), words_of=f.get("words_of"))
        for f in items or ()
    )
    if core:
        for f in specs:
            if f.key not in CORE_LABEL_KEYS:
                raise ValueError(f"core_labels: key '{f.key}' ยังไม่รองรับ (รองรับ: {', '.join(CORE_LABEL_KEYS)})")
    return specs


def load_core_labels(items) -> tuple[FieldSpec, ...]:
    """ป้ายค่าตั้งต้นของฟิลด์แกนกลาง (config ระดับบน ``core_labels``)."""
    return _specs(items, core=True)


def core_labels_for(profile: Profile, defaults: tuple[FieldSpec, ...]) -> tuple[FieldSpec, ...]:
    """ป้ายของชนิดนี้: ของโปรไฟล์ทับค่าตั้งต้นที่ key เดียวกัน ที่เหลือใช้ค่าตั้งต้น."""
    own = {f.key for f in profile.core_labels}
    return (*profile.core_labels, *(f for f in defaults if f.key not in own))


def _party_blocks(spec: dict[str, Any] | None) -> PartyBlocks | None:
    if not spec:
        return None
    parties = {p: tuple(spec[p]["aliases"]) for p in ("vendor", "buyer") if p in spec}
    return PartyBlocks(parties=parties, end=tuple(spec.get("end", ())),
                       roles={p: spec[p]["role"] for p in parties if spec[p].get("role")})


def _profile(name: str, spec: dict[str, Any] | None) -> Profile:
    spec = spec or {}
    fields = _specs(spec.get("fields"))
    return Profile(
        name=name,
        title=spec.get("title", ""),
        aliases=tuple(spec.get("aliases", ())),
        required=tuple(spec["required"]) if "required" in spec else KEY_FIELDS,
        primary_amount=spec["primary_amount"] if "primary_amount" in spec else "total_amount",
        not_applicable=frozenset(spec.get("not_applicable", ())),
        fields=fields,
        checks=tuple(spec["checks"]) if "checks" in spec else None,
        core_labels=_specs(spec.get("core_labels"), core=True),
        party_blocks=_party_blocks(spec.get("party_blocks")),
        comb_parties=tuple(spec.get("comb_parties", ())),
    )


def load_profiles(table: dict[str, Any] | None) -> list[Profile]:
    """แปลงตาราง ``document_types`` เป็นโปรไฟล์ (คงลำดับตามไฟล์)."""
    return [_profile(name, spec) for name, spec in (table or {}).items()]


def load_kinds(table: dict[str, Any] | None) -> list[tuple[str, re.Pattern]]:
    """แปลงตาราง ``document_kinds`` เป็น [(ชื่อชนิด, regex)] คงลำดับตามไฟล์ (ป้ายยอมให้มีช่องว่างแทรกระหว่างตัวอักษร: OCR แทรกได้)

    ``not_if`` (ไม่บังคับ) = ข้อความที่ถ้าปรากฏในเอกสาร ชนิดนี้ไม่ตรง เช่น ใบกำกับภาษี ``not_if: ["ไม่ใช่ใบกำกับภาษี"]``
    (ข้อความที่ ม.86/4 บังคับให้พิมพ์บนเอกสารฉบับอื่นในชุดที่ไม่ใช่ใบกำกับ ซึ่งมีคำว่า "ใบกำกับภาษี" อยู่ในตัว) ฝังเป็น lookahead
    ในตัว regex จึงยังคืน (ชื่อ, regex) เหมือนเดิม."""
    out = []
    for name, spec in (table or {}).items():
        aliases = (spec or {}).get("aliases") or ()
        if not aliases:
            raise ValueError(f"document_kinds.{name}: ต้องมี aliases อย่างน้อยหนึ่งคำ")
        pattern = "|".join(alias_regex(a).pattern for a in aliases)
        if not_if := (spec or {}).get("not_if"):
            pattern = r"\A(?!.*?(?:" + "|".join(alias_regex(a).pattern for a in not_if) + r")).*?(?:" + pattern + ")"
        out.append((name, re.compile(pattern, re.I | re.S)))
    return out


def kind_of(kinds: list[tuple[str, re.Pattern]], text: str) -> str | None:
    """ชนิดเอกสารแรกในลิสต์ที่มีป้ายอยู่ในข้อความ ไม่ตรงเลย = None."""
    return next((name for name, rx in kinds if rx.search(text)), None)


def classify(profiles: list[Profile], text: str, document_type: str | None = None) -> Profile:
    """จำแนกโปรไฟล์จากข้อความทั้งหน้า (ป้ายที่ตรงก่อนชนะ) ถ้าไม่ตรงเลย ดูชื่อ ``document_type`` ที่สกัดได้ ไม่งั้นเป็น generic."""
    sq = squash(text)
    for p in profiles:
        if p.matches(sq):
            return p
    if document_type:
        sd = squash(document_type)
        for p in profiles:
            if squash(p.name) == sd or (p.title and squash(p.title) == sd):
                return p
    return GENERIC_PROFILE
