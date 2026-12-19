"""``decide``: ผลสกัดหนึ่งหน้า → ``DecisionResult`` (pure function: ไม่อ่านไฟล์ ไม่เรียกนาฬิกา ไม่เรียกโมเดล ไม่แก้อินพุต).

ลำดับ: N1 normalize → V1–3 กฎรายฟิลด์ → M1 รวม rules/LLM → X1–3 กฎข้ามฟิลด์ → R1 ฟิลด์บังคับ → confidence รายฟิลด์ → ทั้งใบ
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from ..doctypes import DOC_PREFIX
from ..schema import Confidence, DecisionResult, DecisionSignals, FieldDecision
from ..validation.evidence import flatten
from .confidence import field_confidence, lowest
from .merge import merge_candidates
from .models import DecisionInput
from .normalize import canonical, normalize
from .rules import Ctx, Finding, rules_of
from .rules.field import kind_of_key
from .signals import ocr_signal

STATUS_ORDER = {"ready": 0, "check": 1, "incomplete": 2}


def _na(key: str, na: set[str]) -> bool:
    return key in na or key.split("[", 1)[0] in na


def tighten_status(old: str, new: str) -> str:
    """สถานะที่เข้มกว่าของสองค่า (ready < check < incomplete) decision ไม่เคยผ่อนสถานะเดิมให้เบาลง."""
    return old if STATUS_ORDER[old] >= STATUS_ORDER[new] else new


def _verdict(results: list[bool | None]) -> bool | None:
    known = [r for r in results if r is not None]
    return None if not known else all(known)


def _signal(passed: list[str], failed: list[str]) -> str:
    return "fail" if failed else ("pass" if passed else "na")


def decide(inp: DecisionInput, cfg: dict[str, Any], mode: str | None = None) -> DecisionResult:
    dcfg = cfg.get("decision") or {}
    mode = mode or dcfg.get("mode") or "shadow"
    if mode not in ("shadow", "enabled"):
        raise ValueError(f"decide: mode ต้องเป็น shadow หรือ enabled ไม่ใช่ {mode!r}")
    disabled = set(dcfg.get("disabled_rules") or [])
    ctx = Ctx(today=inp.today, tol=Decimal(str(cfg["validation"]["amount_tolerance"])),
              default_vat_rate=Decimal(str(cfg["validation"]["default_vat_rate"])),
              kinds={DOC_PREFIX + f.key: f.type for f in inp.profile.fields})
    na = set(inp.profile.not_applicable)
    flat = flatten(inp.data)
    required = [k for k in inp.profile.required if not _na(k, na)]
    keys = [k for k in inp.review if not _na(k, na) and inp.review[k].level != "not_applicable"]
    keys += [k for k in (*flat, *required) if k not in keys and not _na(k, na)]
    keys = list(dict.fromkeys(keys))

    findings: list[Finding] = [f for r in rules_of("cross", disabled) for f in r.fn(inp, ctx)]
    field_rules = rules_of("field", disabled)
    rejected = {r.key: r.reason for r in inp.rejected}

    def check_value(key: str, value: Any) -> bool | None:
        """กฎรายฟิลด์ทุกข้อกับค่าหนึ่ง (ใช้เลือกระหว่างค่าของ rules กับ LLM)."""
        return _verdict([r.fn(key, value, ctx) for r in field_rules])

    out: dict[str, FieldDecision] = {}
    for key in keys:
        raw = flat.get(key)
        kind = kind_of_key(key, ctx)
        review = inp.review.get(key)
        failed: list[str] = []
        passed: list[str] = []
        if raw is not None:
            for r in field_rules:
                res = r.fn(key, raw, ctx)
                if res is not None:
                    (passed if res else failed).append(r.name)
        field_sig = _signal(passed, failed)
        cross_failed = [f.name for f in findings if f.passed is False and key in f.fields]
        cross_passed = [f.name for f in findings if f.passed is True and f.corroborates and key in f.fields]
        suggestions = next((f.suggestions for f in findings if key in f.suggestions), {})

        merge = merge_candidates(kind, inp.candidates.get(key), review, lambda v, key=key: check_value(key, v))
        value = canonical(kind, raw)
        suggested = suggestions.get(key)
        if merge.rule_llm == "conflict":
            if not merge.resolved:
                value = None
            elif merge.value is not None:
                value = merge.value
                if normalize(kind, merge.value) != normalize(kind, raw):
                    suggested = merge.value  # data ถือค่าอื่นอยู่ แต่กฎรายฟิลด์เลือกอีกฝั่ง: เสนอ ไม่เขียนทับ
        if suggested is not None and normalize(kind, suggested) == normalize(kind, raw):
            suggested = None  # เสนอค่าที่มีอยู่แล้ว = ไม่ใช่คำแนะนำ

        signals = DecisionSignals(
            ocr_agree=ocr_signal(review), rule_llm=merge.rule_llm, field_rules=field_sig, model_check=inp.model_checks.get(key, "na"),
            cross_rules=_signal(cross_passed, cross_failed),
            rule_names=[*failed, *cross_failed] if (failed or cross_failed) else [*passed, *cross_passed])
        conf, why = field_confidence(
            has_value=raw is not None, signals=signals, review_level=review.level if review else None,
            suggested=suggested is not None, unresolved=merge.rule_llm == "conflict" and not merge.resolved,
            resolved_conflict=merge.rule_llm == "conflict" and merge.resolved)
        notes = list(why)
        if merge.reason:
            notes.append(merge.reason)
        notes += [f.detail for f in findings if f.passed is False and key in f.fields and f.detail]
        if suggested is not None and key in suggestions:
            notes.append(f"สูตรยอดบอกว่าควรเป็น {suggested}")
        if key in rejected:
            notes.append(f"LLM เสนอค่าแต่ถูกปัดตก: {rejected[key]}")
        out[key] = FieldDecision(value=value, confidence=conf, status="needs_review" if conf == "low" else "ok",
                                 reason="; ".join(dict.fromkeys(notes)), signals=signals, suggested_value=suggested,
                                 model_score=inp.model_scores.get(key))

    req_levels = [out[k].confidence for k in required if k in out]
    missing_required = any(out[k].value is None and k not in flat for k in required if k in out)
    doc_conf: Confidence | None = lowest(req_levels)
    if missing_required:
        status = "incomplete"
    elif doc_conf == "low":
        status = "check"
    else:
        status = "ready"
    return DecisionResult(mode=mode, document_confidence=doc_conf, status=status,
                          needs_review=[k for k, d in out.items() if d.status == "needs_review"], fields=out)

