"""Orchestrator: ข้อความที่อ่านได้ → extract → validate → ExtractionResult (ตัวอ่านทุก engine ใช้ทางเดียวกัน ดู readers/).

คำสั่ง ``extract`` ใช้ ``process_raw`` (สกัดจากข้อความรายส่วนที่เก็บไว้ ไม่สร้างตัวอ่าน ไม่อ่านภาพ)
"""

from __future__ import annotations

import logging
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Literal

from .doctypes import (
    DOC_PREFIX,
    GENERIC_PROFILE,
    Profile,
    classify,
    core_labels_for,
    load_core_labels,
    load_kinds,
    load_profiles,
    squash,
)
from .decision_model import make_decider, questions as decision_questions
from .extraction import extract_fields, lines_with_chunks, markdown_to_lines
from .extraction.rule_extractor import SUPPLEMENT, chunk_lines
from .extraction.core_labels import extract_party_name
from .extraction.comb_tax_id import CombRead, comb_hint, comb_signal, reconcile_tax_id
from .validation.tax_id import is_valid_thai_tax_id
from .extraction.party_blocks import fill_party_blocks, tax_id_hints
from .extraction.rule_extractor import assign_addresses, derive_total, fill_vendor_address, unmix_parties
from .extraction.hybrid import known_context, merge_llm, top_level, unresolved_keys
from .extraction.llm_extractor import profile_schema
from .extraction.profile_extractor import (
    dedupe_remark,
    extract_document_fields,
    extract_remark,
    extract_unmapped,
)
from .readers import reader_label
from .readers.lines import normalize_thai
from .schema import ExtractionResult, IndependentEvidence, InvoiceData, RejectedValue, ValidationCheck
from .validation import decide_status, run_checks
from .validation.checks import NOT_APPLICABLE_DETAIL, income_rows_sum
from .validation.evidence import agree_value, build_field_evidence, field_grounding, flatten, review_from_evidence
from .validation.script_check import lookalike_hints

log = logging.getLogger(__name__)


def fill_missing(primary: InvoiceData, secondary: InvoiceData) -> InvoiceData:
    """เติม field ที่เป็น None/ว่างใน ``primary`` ด้วยค่าจาก ``secondary`` (ไม่ทับค่าที่มีอยู่)."""
    merged = primary.model_copy(deep=True)
    for name in InvoiceData.model_fields:
        cur, alt = getattr(merged, name), getattr(secondary, name)
        if name in ("vendor", "buyer"):
            for sub in type(cur).model_fields:
                if getattr(cur, sub) in (None, ""):
                    setattr(cur, sub, getattr(alt, sub))
        elif name == "document_fields":
            cur.update({k: v for k, v in alt.items() if k not in cur})
        elif name == "remark":  # สองแหล่งเก็บหมายเหตุคนละชุด รวมกัน (ของผู้ชนะก่อน) ไม่ใช่ใช้ฝั่งเดียว
            have = {(squash(e.label), squash(e.value)) for e in cur}
            cur.extend(e for e in alt if (squash(e.label), squash(e.value)) not in have)
        elif cur in (None, "", []):
            setattr(merged, name, alt)
    return merged


def _get_flat(d: InvoiceData, key: str):
    obj, attr = key.split(".", 1)
    return getattr(getattr(d, obj), attr)


def comb_min_cells(cfg: dict) -> int | None:
    """``combs.min_cells`` (จำนวนช่องขั้นต่ำของกรอบเลข) · ไม่ตั้ง = None → ค่าตั้งต้นของตัวหา (``comb_contour.MIN_CELLS``)."""
    v = (cfg.get("combs") or {}).get("min_cells")
    return int(v) if v else None


def comb_mode(cfg: dict) -> str:
    """โหมดกรอบเลขจาก config (``combs.mode`` / ``combs.enabled`` ชื่อเดิม) ดู ``FinanceOCRPipeline.combs_mode``."""
    c = cfg.get("combs") or {}
    if c.get("enabled", True) is False:
        return "off"
    return str(c.get("mode") or "auto")


class FinanceOCRPipeline:
    model_decider = None  # decision model แบบ shadow (docs/22) ตั้งใน __init__ ตาม config ค่าระดับคลาสไว้ให้ pipeline ที่สร้างแบบข้าม __init__ (เทสต์) ใช้ได้
    strategy: str = "winner"  # ค่าตั้งต้นระดับ class (พฤติกรรมเดิม) ``__init__`` ตั้งทับตาม config / --llm hybrid
    last_rejected: list = []
    llm_failed: bool = False  # LLM ล่มในหน้าล่าสุด (ผลใช้ rules ล้วน) ตั้งใหม่ทุกหน้าใน _extract

    def __init__(
        self,
        cfg: dict[str, Any],
        engine: str = "openthai",
        use_llm: bool = False,
        strategy: Literal["winner", "hybrid"] | None = None,
    ):
        """สกัดจากข้อความที่อ่านไว้แล้วเท่านั้น (ไม่สร้างตัวอ่าน ไม่แตะ GPU) ``engine`` ใช้แค่ตั้งชื่อในผล."""
        self.cfg = cfg
        self.use_llm = use_llm
        # winner = rules กับ LLM สกัดแยกกัน แล้วเลือกชุดที่ check ดีกว่า | hybrid = rules นำ LLM เติมเฉพาะช่องที่ยังไม่เสร็จ (extraction/hybrid.py)
        self.strategy = strategy or cfg.get("extraction", {}).get("strategy", "winner")
        if self.strategy not in ("winner", "hybrid"):
            raise ValueError(f"unknown extraction strategy: {self.strategy}")
        self.last_comb_signals: dict[str, IndependentEvidence] = {}  # สัญญาณอ่านอิสระของกรอบเลขในหน้าล่าสุด (apply_combs)
        self.last_rejected: list[tuple[str, str]] = []  # ค่าที่ LLM เสนอแต่ด่านของ hybrid ปัดตก (คีย์, เหตุผล) ของหน้าล่าสุด

        self.reader = SimpleNamespace(name=reader_label(engine, cfg))  # ชื่อเดียวกับตัวอ่านจริง ให้ engine_name ตรงกับตอนอ่าน
        self.profiles = load_profiles(cfg.get("document_types") or {})
        self.model_decider = make_decider(cfg)  # decision model แบบ shadow (docs/22) None = ปิด (ค่าตั้งต้น) ไม่โหลดโมเดลจนกว่าจะถาม
        self.kinds = load_kinds(cfg.get("document_kinds"))
        self.core_labels = load_core_labels(cfg.get("core_labels"))

        self.llm = None
        if self.use_llm:
            from .extraction.llm_extractor import LLMExtractor

            self.llm = LLMExtractor(cfg["llm_extractor"])

    @property
    def engine_name(self) -> str:
        llm_name = self.llm.name.replace("llm:", "llm-failed:", 1) if self.llm and self.llm_failed else getattr(self.llm, "name", "")
        if self.llm and self.strategy == "hybrid":
            return f"{self.reader.name}+rules+{llm_name}"
        return self.reader.name + ("+" + llm_name if self.llm else "+rules")

    @staticmethod
    def _incomplete_check() -> ValidationCheck:
        return ValidationCheck(name="reader_complete", passed=False, detail="ตัวอ่านตอบไม่จบ (ชนเพดาน token) — ข้อมูลอาจขาด")

    @staticmethod
    def _chunks_of(lines: list[str], raw_text: str) -> list[str | None] | None:
        """รหัส section ของแต่ละบรรทัด (ขนานกับ ``lines``) จากคอมเมนต์ ``<!-- sNN -->`` ใน Markdown ของขั้น OCR รายส่วน
        None ถ้าไม่มีคอมเมนต์ หรือบรรทัดไม่ตรงกับ ``lines`` (ไม่เดา)."""
        if "<!-- s" not in raw_text:
            return None
        pairs = lines_with_chunks(raw_text)
        return [c for _ln, c in pairs] if [ln for ln, _c in pairs] == lines else None

    @staticmethod
    def lines_from_raw(raw_text: str) -> list[str]:
        """ข้อความดิบที่เก็บไว้ → บรรทัดสำหรับขั้นสกัด (แบบเดียวกับตอนอ่านสด ทุก engine) ข้อความรายส่วนตัดหัวตารางที่อ่านซ้ำออก (lines_with_chunks)."""
        if "<!-- s" in raw_text:
            return [ln for ln, _c in lines_with_chunks(raw_text)]
        return markdown_to_lines(raw_text)

    def _consistency(self, d: InvoiceData) -> float:
        checks = run_checks(d, self.cfg["validation"]["amount_tolerance"],
                            self.cfg["validation"]["default_vat_rate"])
        return sum(c.passed is True for c in checks) - sum(c.passed is False for c in checks)

    def profile_for(self, data: InvoiceData) -> Profile:
        """โปรไฟล์ชนิดเอกสารที่ใช้สกัดผลนี้ (ชื่ออยู่ใน ``data.document_profile``)."""
        return next((p for p in self.profiles if p.name == data.document_profile), GENERIC_PROFILE)

    def extract_traced(
        self, lines: list[str], raw_text: str
    ) -> tuple[InvoiceData, dict[str, str], dict[str, bool | None]]:
        """``_extract`` + ที่มาของค่าที่พบเฉพาะในท่อนเสริมของชั้นตรวจความครบ (ตัวอ่านหลักอ่านส่วนนั้นไม่ครบ) = ชื่อตัวอ่านเสริม."""
        data, sources, agree = self._extract(lines, raw_text)
        if SUPPLEMENT not in raw_text:
            return data, sources, agree
        rows = chunk_lines(raw_text)
        engines = sorted({s for _ln, _c, s in rows if s})
        if not engines:
            return data, sources, agree
        profile = self.profile_for(data)
        main = field_grounding(data, "\n".join(ln for ln, _c, s in rows if not s), profile)
        extra = field_grounding(data, "\n".join(ln for ln, _c, s in rows if s), profile)
        for key, src in sources.items():
            if src == "rules" and main.get(key) is False and extra.get(key):
                sources[key] = engines[0]
        return data, sources, agree

    def _extract(
        self, lines: list[str], raw_text: str
    ) -> tuple[InvoiceData, dict[str, str], dict[str, bool | None]]:
        """rules ทำงานเสมอ; ถ้ามี LLM ด้วยจะเลือกผลที่ตัวเลขสอดคล้องกันมากกว่า แล้วเติม field ที่ขาดจากอีกฝั่ง.

        LLM เล็ก ๆ (เช่น 3B) มักสลับ field ยอดเงิน ส่วน rules เปราะกับ layout — ใช้ cross-check เป็นกรรมการ

        คืน (ข้อมูล, ต้นทางของแต่ละ field, ผลเทียบสองแหล่ง) คีย์แบบ ``flatten`` — ต้นทางคือ "rules" หรือ "llm"
        ผลเทียบเป็น True/False เมื่อทั้งสองแหล่งมีค่า ไม่มีคีย์ = มีแหล่งเดียว (รายการสินค้าไม่เทียบรายตัว
        เพราะสองแหล่งแบ่งรายการไม่ตรงกัน ใช้ check items_sum ยืนยันแทน)
        """
        rules = extract_fields(lines, raw_text, self.kinds)
        profile = classify(self.profiles, "\n".join(lines), rules.document_type)
        rules.document_profile = profile.name
        rules.document_fields = extract_document_fields(lines, profile)
        if profile.party_blocks:  # ฟอร์มที่บอกฝ่ายด้วยป้ายบล็อก: ตั้งผู้ขาย/ผู้ซื้อใหม่ก่อนเติมชื่อ/ที่อยู่/หมายเหตุ (ที่ต้องเทียบกับค่าที่ตั้งแล้ว)
            fill_party_blocks(lines, rules, profile.party_blocks)
        labels = core_labels_for(profile, self.core_labels)
        for party, key in ((rules.buyer, "buyer.name"), (rules.vendor, "vendor.name")):
            name, branch = extract_party_name(lines, labels, key)
            if name and not party.name:
                party.name = name
                party.branch = party.branch or branch
        unmix_parties(rules)  # ชื่อจากป้ายฝั่งซื้อซ้ำกับผู้ขายตามตำแหน่ง = ฝั่งซื้อ (ก่อนผูกที่อยู่ ซึ่งผูกตามชื่อ)
        assign_addresses(lines, rules)
        if not profile.party_blocks:
            fill_vendor_address(lines, rules)
        derive_total(rules, Decimal(str(self.cfg["validation"]["amount_tolerance"])))
        chunks = self._chunks_of(lines, raw_text)
        rules.remark = [*extract_remark(lines, profile, rules, chunks), *extract_unmapped(lines, rules, chunks)]
        self.llm_failed = False
        if not self.llm:
            return rules, dict.fromkeys(flatten(rules), "rules"), {}
        if self.strategy == "hybrid":
            return self._extract_hybrid(rules, profile, lines, raw_text)
        try:
            llm = self.llm.extract(normalize_thai(raw_text), profile)  # เหมือน hybrid: LLM ลอก "ํา" (นิคหิต+า) ของ OpenThai มา ค่าจึงไม่ตรงกับบรรทัดที่ normalize แล้ว (ถูกนับว่าไม่พบในข้อความ)
        except Exception as e:  # noqa: BLE001 — LLM ล่ม/ตอบผิด schema → ใช้ rules
            log.warning("LLM extraction failed, falling back to rules: %s", e)
            self.llm_failed = True
            return rules, dict.fromkeys(flatten(rules), "rules"), {}
        if self._consistency(llm) >= self._consistency(rules):
            (best, best_name), (other, other_name) = (llm, "llm"), (rules, "rules")
        else:
            (best, best_name), (other, other_name) = (rules, "rules"), (llm, "llm")
        log.info("extraction winner: %s", best_name)
        merged = fill_missing(best, other)
        merged.document_profile = profile.name
        if rules.document_type:  # ชนิดเอกสารมาจากป้ายที่พิมพ์ตาม config (ตรวจย้อนได้) LLM ตอบข้อความอิสระ ("ทั่วไป", "tax_certificate") ไม่ใช้ทับ
            merged.document_type = rules.document_type
        merged.remark = dedupe_remark(merged.remark, merged, profile)

        flat_best, flat_other = flatten(best), flatten(other)
        best_remark = {(squash(e.label), squash(e.value)) for e in best.remark}
        sources: dict[str, str] = {}
        agree: dict[str, bool | None] = {}
        for key in flatten(merged):
            is_list = key.startswith(("items[", "remark["))  # สองแหล่งแบ่งรายการไม่ตรงกัน เทียบรายตัวไม่ได้
            list_name = key.split("[", 1)[0]
            if list_name == "remark":  # รายการหมายเหตุที่รวมแล้ว: ดูว่าแต่ละรายการมาจากฝั่งไหน
                e = merged.remark[int(key[len("remark["):-1])]
                sources[key] = best_name if (squash(e.label), squash(e.value)) in best_remark else other_name
                continue
            sources[key] = best_name if (getattr(best, list_name) if is_list else key in flat_best) else other_name
            if not is_list and key in flat_best and key in flat_other:
                agree[key] = agree_value(key, flat_best[key]) == agree_value(key, flat_other[key])
        if rules.document_type:
            sources["document_type"] = "rules"
            agree.pop("document_type", None)
        return merged, sources, agree

    def _score(self, d: InvoiceData, profile: Profile) -> float:
        checks = run_checks(d, self.cfg["validation"]["amount_tolerance"],
                            self.cfg["validation"]["default_vat_rate"], applicable=profile.checks, words=profile.words)
        return sum(c.passed is True for c in checks) - sum(c.passed is False for c in checks)

    def _extract_hybrid(self, rules: InvoiceData, profile: Profile, lines: list[str], raw_text: str):
        """rules นำ → หาช่องที่ยังไม่เสร็จ → ถาม LLM เฉพาะช่องนั้น → รับค่าที่ผ่านด่าน (ดู extraction/hybrid.py)."""
        self.last_rejected = []
        sources = dict.fromkeys(flatten(rules), "rules")
        na = set(profile.not_applicable)
        checks = run_checks(rules, self.cfg["validation"]["amount_tolerance"],
                            self.cfg["validation"]["default_vat_rate"], applicable=profile.checks, words=profile.words)
        unresolved = unresolved_keys(rules, checks, profile.required, na, profile.primary_amount)
        # ที่อยู่ที่ rules หาไม่เจอ: ถาม LLM ด้วย (ไม่บังคับมี จึงไม่อยู่ใน required) ค่าที่ได้ต้องผ่านด่านเดิม (พบในข้อความ)
        unresolved += [k for k in ("vendor.address", "buyer.address") if k not in na and not _get_flat(rules, k)]
        asked = {top_level(k) for k in unresolved}
        if not profile_schema(profile, asked)["properties"]:  # ไม่มีช่องไหนที่ LLM ตอบได้ (เช่น ชนิดนี้ไม่มีช่องนั้น)
            return rules, sources, {}
        try:
            llm = self.llm.extract(normalize_thai(raw_text), profile, only=asked, known=known_context(rules, unresolved),
                                    focus=unresolved)
        except Exception as e:  # noqa: BLE001 — LLM ล่ม/ตอบผิด schema → ใช้ rules
            log.warning("LLM extraction failed, falling back to rules: %s", e)
            self.llm_failed = True
            return rules, sources, {}
        merged, accepted, self.last_rejected, agree = merge_llm(
            rules, llm, asked, unresolved, "\n".join(lines), profile, lambda d: self._score(d, profile))
        merged.document_profile = profile.name
        merged.remark = dedupe_remark(merged.remark, merged, profile)
        for key in flatten(merged):
            sources[key] = "llm" if key in accepted else sources.get(key, "rules")
        return merged, sources, agree

    @staticmethod
    def apply_comb_tax_id(data: InvoiceData, party: str, comb_read, signals: dict[str, IndependentEvidence] | None = None) -> dict[str, str]:
        """ใช้ผลอ่านกรอบเลข (extraction/comb_tax_id.read_comb) กับ ``party`` ("vendor"/"buyer") ที่ผู้เรียกระบุ: เติมตามกติกา reconcile_tax_id
        คืน {``party.tax_id``: คำใบ้} ส่งต่อเข้า ``assess(extra_hints=...)``."""
        p = getattr(data, party)
        sig = comb_signal(p.tax_id, comb_read.digits if comb_read is not None and not comb_read.empty and is_valid_thai_tax_id(comb_read.digits) else None)
        if sig is not None and signals is not None:
            signals[f"{party}.tax_id"] = sig  # ``signals`` = {คีย์: สัญญาณอ่านอิสระ} ส่งต่อเข้า ``assess(extra_independent=...)``
        value, hint = reconcile_tax_id(p.tax_id, comb_read)
        p.tax_id = value
        if hint and getattr(comb_read, "decision", None):
            hint += f" · เหตุผลที่ถือว่าเป็นเลขภาษี: {comb_read.decision}"
        return {f"{party}.tax_id": hint} if hint else {}

    @staticmethod
    def hint_comb_tax_id(data: InvoiceData, comb_read, signals: dict[str, IndependentEvidence] | None = None) -> dict[str, str]:
        """คำใบ้จากกรอบเลขอย่างเดียว (ไม่ผูกกรอบเลขกับฝ่าย ไม่เปลี่ยนค่าใน ``data``) ``comb_read`` = ผลอ่านกรอบเลขเดียวหรือรายการของกรอบเลข
        ใส่ให้ทุกฟิลด์ tax_id ที่มีคำใบ้ ส่งเข้า ``assess(extra_hints=...)`` · กรอบเลขที่เลขตรงกับ tax_id ที่ผ่าน checksum ของฝ่ายใดอยู่แล้ว = ของฝ่ายนั้น ไม่ใส่คำใบ้ให้อีกฝ่าย."""
        reads = [r for r in (comb_read if isinstance(comb_read, list) else [comb_read]) if r is not None]
        have = {p.tax_id for p in (data.vendor, data.buyer) if is_valid_thai_tax_id(p.tax_id)}
        out: dict[str, str] = {}
        for party in ("vendor", "buyer"):
            hs = []
            for r in reads:
                if signals is not None and r.digits and r.digits == getattr(data, party).tax_id and r.digits in have:
                    signals[f"{party}.tax_id"] = comb_signal(r.digits, r.digits)  # กรอบเลขตรงกับค่าของฝ่ายนี้ = agree (ที่ไม่ตรงเป็นคำใบ้อย่างเดียว อาจเป็นเลขอีกฝ่าย)
                if r.digits and r.digits in have:
                    continue
                h = comb_hint(getattr(data, party).tax_id, r)
                if h and h not in hs:
                    hs.append(h)
            if hs:
                out[f"{party}.tax_id"] = " · ".join(hs)
        return out

    @property
    def combs_mode(self) -> str:
        """``combs.mode``: ``auto`` (ค่าตั้งต้น: ป้ายข้างกรอบเลข + รูปเลข ตัดสินเอง) | ``off`` | ฟิลด์ที่ระบุเอง (``tax_id`` / ``document_fields.<key>``)
        ``combs.enabled: false`` (ชื่อเดิม) = ``off`` เสมอ ไม่ว่า mode ตั้งอะไร."""
        return comb_mode(self.cfg)

    @property
    def combs_enabled(self) -> bool:
        return self.combs_mode != "off"

    def read_combs(self, img, reader) -> list[CombRead | None]:
        """กรอบเลขทุกกรอบเลขในภาพหน้า (normalize แล้ว) → ผลอ่านรายกรอบเลขบนลงล่าง · ``off`` = [] (ไม่เรียกตัวอ่านเลย) · ``auto`` อ่านป้ายข้างกรอบเลขด้วย
        (ตัวอ่านเดียวกัน ทีละภาพ) · โหมดระบุฟิลด์ไม่ต้องอ่านป้าย. ``reader`` = ตัวอ่านภาพบรรทัด (CPU)."""
        if not self.combs_enabled:
            return []
        from .extraction.comb_tax_id import read_page_combs

        return read_page_combs(img, reader, read_labels=self.combs_mode == "auto", min_cells=comb_min_cells(self.cfg))

    @staticmethod
    def _unknown_hint(read: CombRead) -> str:
        n = read.n_cells or (len(read.digits) if read.digits else 0)
        shown = f"{n} ช่อง " if n else ""
        shown += f"อ่านได้ {read.digits}" if read.digits else "อ่านไม่ครบทุกช่อง"
        return f"พบกล่องตัวเลข {shown} · ไม่รู้ว่าเป็นฟิลด์ไหน ไม่ได้เติมค่า ตรวจกับภาพ · เหตุผล: {read.decision}"

    def apply_comb_field(self, data: InvoiceData, key: str, read: CombRead, profile: Profile) -> dict[str, str]:
        """เติมฟิลด์ ``document_fields.<key>`` จากกรอบเลข: เติมเมื่อว่างเท่านั้น (ไม่แทนที่ค่าเดิม ไม่ตรง = คำใบ้) type tax_id ต้องผ่าน checksum."""
        name, why = key.removeprefix("document_fields."), f"เหตุผล: {read.decision}"
        spec = profile.spec(name)
        if not read.digits:
            return {key: f"กรอบเลขข้างป้าย {spec.label if spec else name} อ่านได้ไม่ครบ ไม่ได้เติมค่า ตรวจกับภาพ · {why}"}
        if spec and spec.type == "tax_id" and not is_valid_thai_tax_id(read.digits):
            return {key: f"กรอบเลขข้างป้าย {spec.label} อ่านได้ {read.digits} แต่ไม่ผ่าน checksum ไม่ได้เติมค่า ตรวจกับภาพ · {why}"}
        cur = data.document_fields.get(name)
        src = ["comb"] if not cur else ["text", "comb"]
        self.last_comb_signals[key] = (
            IndependentEvidence(status="one_sided", sources=src, reason=f"ค่านี้มาจากกรอบเลขในภาพ ({read.digits}) ไม่มีข้อความ OCR มาเทียบ") if not cur else
            IndependentEvidence(status="agree", sources=src, reason="กรอบเลขในภาพกับข้อความ OCR ได้ค่าตรงกัน (ตรงกันไม่ได้แปลว่าถูก)") if cur == read.digits else
            IndependentEvidence(status="disagree", sources=src, reason=f"กรอบเลขในภาพอ่านได้ {read.digits} ไม่ตรงกับค่าจากข้อความ OCR ({cur})"))
        if not cur:
            data.document_fields[name] = read.digits
            return {key: f"เติมจากกรอบเลขในภาพ ({read.digits}) ตรวจกับภาพอีกครั้ง · {why}"}
        if cur != read.digits:
            return {key: f"เลขจากกรอบเลข {read.digits} ไม่ตรงกับค่าที่สกัดได้ ({cur}): คงค่าเดิมไว้ ตรวจกับภาพ · {why}"}
        return {}

    def apply_combs(self, data: InvoiceData, reads: list[CombRead | None] | None) -> dict[str, str]:
        """ใช้ผลอ่านกรอบเลขของหน้า (``read_combs``): กรอบเลขแต่ละกรอบเลขผ่าน ``decide_field`` (ป้ายข้างกรอบเลข + รูปเลข + combs.mode) ว่าเป็นฟิลด์ไหน แล้ว
        - ``tax_id`` → เติม tax_id ตามกติกา ``reconcile_tax_id`` (ค่าว่าง/ไม่ผ่าน checksum + กรอบเลขผ่าน checksum เท่านั้น ไม่แทนที่ค่าที่ผ่าน)
        - ``document_fields.<key>`` → เติมเมื่อว่าง ไม่แทนที่ (``apply_comb_field``)
        - ไม่รู้ → ไม่เติม คำใบ้ "พบกล่องตัวเลข อ่านได้ …" (คีย์ ``comb.<ลำดับกรอบเลข>``)
        เหตุผลของแต่ละกรอบเลข (``CombRead.decision``) ต่อท้ายคำใบ้ที่ขึ้นหน้าตรวจ · คืน {คีย์ฟิลด์: คำใบ้} ส่งเข้า ``assess(extra_hints=...)``
        ไม่มีกรอบเลข/``off`` = {} และ ``data`` ไม่เปลี่ยน.
        ผูกเลขภาษีกับฝ่าย: เอกสารที่รู้ฝ่ายตามลำดับกรอบเลข (``comb_parties`` ของโปรไฟล์ เช่น 50 ทวิ) แบ่งกรอบเลขเป็นช่วงเท่า ๆ กันต่อฝ่าย (กรอบเลขบนแบบฟอร์มมีต่อบล็อกเท่ากัน:
        จำนวนกรอบเลขหารฝ่ายไม่ลงตัว = ไม่รู้ว่าพลาดกรอบเลขไหน → คำใบ้อย่างเดียว; กรอบเลขที่ไม่ใช่เลขภาษีนับตำแหน่งแต่ไม่ถูกใช้) ใช้กรอบเลขแรกในช่วงที่อ่านได้ค่าผ่าน checksum
        เอกสารอื่น: ไม่เดาฝ่าย เติมเฉพาะเมื่อมีฝ่ายที่ขาด/ไม่ผ่านเพียงฝ่ายเดียวและมีเลขกรอบเลขที่ผ่านและยังไม่ใช่ของอีกฝ่ายเพียงเลขเดียว นอกนั้นคำใบ้อย่างเดียว."""
        from .extraction.comb_field import CombDecision, decide_field

        self.last_comb_signals = {}  # {คีย์: IndependentEvidence} ของรอบนี้ ส่งต่อเข้า assess(extra_independent=...)
        if not reads or not self.combs_enabled or all(r is None or r.empty for r in reads):
            return {}
        profile, mode = self.profile_for(data), self.combs_mode
        hints: dict[str, str] = {}
        tax_reads: list[CombRead | None] = []
        for i, r in enumerate(reads):
            if r is None or r.empty:
                if r is not None:
                    r.decision = CombDecision(None, "empty", None, "กรอบเลขว่างทุกช่อง ไม่มีค่าให้เติม")
                if r is None or r.n_cells in (0, 13):  # กรอบเลขว่างขนาดเลขภาษี (13 ช่อง; 0 = ไม่ทราบ) นับตำแหน่ง (แบ่งฝ่ายตามลำดับ) แต่ไม่มีค่า
                    tax_reads.append(r)  # แถวว่างที่ช่องไม่ใช่ 13 ไม่ใช่ช่องเลขภาษีของฝ่ายใด: ไม่นับตำแหน่ง
                continue
            r.decision = decide_field(r, r.label_text, profile, mode)
            field = r.decision.field
            if field == "tax_id":
                tax_reads.append(r)
                continue
            tax_reads.append(None)
            if field:
                hints.update(self.apply_comb_field(data, field, r, profile))
            else:
                hints[f"comb.{i + 1}"] = self._unknown_hint(r)
        reads = tax_reads
        if all(r is None or r.empty for r in reads):
            return hints
        order = profile.comb_parties
        if order and len(reads) % len(order) == 0:
            per = len(reads) // len(order)
            for i, party in enumerate(order):
                block = [r for r in reads[i * per:(i + 1) * per] if r is not None and not r.empty]
                pick = next((r for r in block if is_valid_thai_tax_id(r.digits)), block[0] if block else None)
                hints.update(self.apply_comb_tax_id(data, party, pick, self.last_comb_signals))
            return hints
        targets = [p for p in ("buyer", "vendor") if not is_valid_thai_tax_id(getattr(data, p).tax_id)]
        have = {getattr(data, p).tax_id for p in ("vendor", "buyer") if is_valid_thai_tax_id(getattr(data, p).tax_id)}
        cands = {r.digits: r for r in reads if r is not None and r.digits and is_valid_thai_tax_id(r.digits) and r.digits not in have}
        if len(targets) == 1 and len(cands) == 1:
            hints.update(self.apply_comb_tax_id(data, targets[0], next(iter(cands.values())), self.last_comb_signals))
            return hints
        hints.update(self.hint_comb_tax_id(data, [r for r in reads if r is not None], self.last_comb_signals))
        return hints

    def assess(self, data: InvoiceData, lines: list[str], sources: dict[str, str] | None = None,
               agree: dict[str, bool | None] | None = None, extra: list[ValidationCheck] | tuple = (),
               extra_hints: dict[str, str] | None = None, extra_independent: dict[str, IndependentEvidence] | None = None):
        """ตรวจข้อมูลที่สกัดแล้ว (หรือที่คนแก้แล้ว) → (checks, ฟิลด์ที่ขาด, สถานะ, หลักฐานรายฟิลด์) ไม่สกัดใหม่ ใช้โปรไฟล์ตาม ``data.document_profile``
        ``lines`` = บรรทัดของข้อความที่อ่านได้ (ใช้ตรวจว่าค่าปรากฏในข้อความไหม)."""
        profile = self.profile_for(data)
        checks = run_checks(data, self.cfg["validation"]["amount_tolerance"],
                            self.cfg["validation"]["default_vat_rate"], applicable=profile.checks, words=profile.words)
        # 50 ทวิ: ยอดรวม = ผลรวมแถวรายการ ต้องใช้บรรทัดข้อความ (แถวรายการไม่ได้เก็บใน data) ชนิดอื่นรายงานว่าไม่ใช้ ให้ทุกผลมีชื่อ check ชุดเดียวกัน
        if profile.checks is not None and "income_rows_sum" in profile.checks:
            checks.append(income_rows_sum(lines, data, tol=self.cfg["validation"]["amount_tolerance"]))
        else:
            checks.append(ValidationCheck(name="income_rows_sum", passed=None, detail=NOT_APPLICABLE_DETAIL))
        checks += list(extra)
        na = set(profile.not_applicable)
        missing, status = decide_status(data, checks, not_applicable=na, required=profile.required,
                                        primary_amount=profile.primary_amount)
        hints = tax_id_hints(lines, data, profile.party_blocks) if profile.party_blocks else {}  # ทำใหม่ทุกครั้ง: แก้เลขแล้วคำใบ้หาย
        hints = {**hints, **(extra_hints or {})}  # คำใบ้จากกรอบเลขภาษี (apply_comb_tax_id) ผู้เรียกส่งมาเอง
        text = "\n".join(lines)
        flat = flatten(data)
        kinds = {DOC_PREFIX + f.key: f.type for f in profile.fields}
        for key, hint in lookalike_hints(text, flat, field_grounding(data, text, profile), {*profile.required, *flat}, kinds).items():
            hints[key] = f"{hints[key]}; {hint}" if key in hints else hint  # เลขที่อ่านเพี้ยนเป็นตัวอักษร: ต่อท้ายคำใบ้เดิม ไม่เปลี่ยนระดับ
        evidence = build_field_evidence(data, checks, text, sources, agree, not_applicable=na,
                                        required=profile.required, profile=profile, hints=hints, independent=extra_independent)
        return checks, missing, status, evidence

    def build_result(self, source_file: str, page: int, lines: list[str], raw_text: str,
                     ocr_conf: float | None, extra: list[ValidationCheck],
                     comb_reads: list[CombRead | None] | None = None) -> ExtractionResult:
        """ข้อความที่อ่านได้ของหน้าหนึ่ง → ผลสกัด/ตรวจ/สถานะ (ไม่แตะ OCR จึงรันซ้ำจาก ``raw_text`` ที่เก็บไว้ได้)."""
        data, sources, agree = self.extract_traced(lines, raw_text)
        before = flatten(data)
        comb_hints = self.apply_combs(data, comb_reads)  # กรอบเลข: เติมฟิลด์ที่ตัดสินได้ (เลขภาษีที่ว่าง/ไม่ผ่าน checksum, ฟิลด์ของโปรไฟล์ที่ว่าง) ไม่มีกรอบเลข = ไม่ทำอะไร
        for k, v in flatten(data).items():
            if before.get(k) != v:
                sources[k] = "comb"
        checks, _missing, status, evidence = self.assess(data, lines, sources, agree, extra, extra_hints=comb_hints,
                                                           extra_independent=self.last_comb_signals)
        if status == "ready" and any(src not in ("rules", "llm", "human") and key in evidence and evidence[key].level != "verified"
                                             for key, src in sources.items()):
            # ค่าจากตัวอ่านเสริมที่ไม่มี check ยืนยัน ต้องให้คนดู: ตัวอ่านเสริมอ่านวันที่/เลขที่เพี้ยนได้ (เช่น 16/10 แทน 15/10, AB-0001)
            status = "check"
        review = review_from_evidence(evidence, checks, self.profile_for(data).primary_amount)
        result = ExtractionResult(
            source_file=source_file, page=page, engine=self.engine_name, data=data,
            checks=checks, review=review, ocr_confidence=round(ocr_conf, 4) if ocr_conf is not None else None,
            status=status, raw_text=raw_text,
            rejected=[RejectedValue(key=k, reason=why) for k, why in (self.last_rejected if self.strategy == "hybrid" else [])],
        )
        return self.apply_decision(self.apply_model_decisions(result, raw_text))  # ถามโมเดลก่อน: decision engine อ่าน model_decisions เป็นสัญญาณ (เข้มขึ้นอย่างเดียว)

    def apply_model_decisions(self, result: ExtractionResult, raw_text: str | None) -> ExtractionResult:
        """แนบคำตอบของ decision model เป็น ``model_decisions`` (ไม่แตะ data/review/checks/status) ปิดอยู่หรือโมเดลล้ม = ผลเดิม
        ส่วนสัญญาณ ``model_check`` ที่ decision engine ทำให้ confidence เข้มขึ้นหนึ่งขั้นเมื่อโมเดลตอบต่าง คำนวณในขั้น ``apply_decision``."""
        if self.model_decider is None:
            return result
        qs = decision_questions.build(result.data, raw_text, self.profiles, self.cfg, missing=result.missing_fields)
        decisions = self.model_decider.ask(qs) if qs else []
        return result.model_copy(update={"model_decisions": decisions}) if decisions else result

    def apply_decision(self, result: ExtractionResult) -> ExtractionResult:
        """ต่อ decision engine ท้ายผล (``decision.mode``: off | shadow | enabled) shadow ไม่แตะอย่างอื่น enabled ทำให้ status เข้มขึ้นได้อย่างเดียว."""
        mode = (self.cfg.get("decision") or {}).get("mode", "off")
        if mode == "off":
            return result
        from .decision import decide
        from .decision.adapter import from_result
        from .decision.engine import tighten_status

        result.decision = decide(from_result(result, self.cfg), self.cfg, mode)
        if mode == "enabled":
            result.status = tighten_status(result.status, result.decision.status)
        return result

    def process_raw(self, source_file: str, page_no: int, raw_text: str, meta: dict | None = None,
                    comb_reads: list[CombRead | None] | None = None) -> ExtractionResult:
        """สกัดซ้ำจากข้อความดิบที่เก็บไว้ (ไม่เรียก OCR) ``meta`` = ไฟล์ .meta.json ของข้อความนั้น."""
        meta = meta or {}
        extra = [self._incomplete_check()] if meta.get("truncated") else []
        return self.build_result(source_file, page_no, self.lines_from_raw(raw_text), raw_text,
                                 meta.get("ocr_confidence"), extra, comb_reads)
