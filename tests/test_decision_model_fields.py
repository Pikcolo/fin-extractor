"""decision model รายฟิลด์: คำถามที่ข้อความตอบได้ + สัญญาณ model_check ที่ทำให้ confidence เข้มขึ้นอย่างเดียว (docs/22) backend ปลอม ไม่โหลดโมเดล"""

import json
from decimal import Decimal

import pytest

from fin_extractor.config import load_config
from fin_extractor.decision import decide
from fin_extractor.decision.adapter import from_result
from fin_extractor.decision.confidence import field_confidence
from fin_extractor.decision.models import DecisionInput
from fin_extractor.decision_model import Decider, checks
from fin_extractor.decision_model import questions as Q
from fin_extractor.doctypes import GENERIC_PROFILE, load_profiles
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import DecisionSignals, ExtractionResult, InvoiceData, ModelDecision

CFG = load_config()
PROFILES = load_profiles(CFG["document_types"])
RAW = ("<!-- s00 region -->\nใบกำกับภาษี\nบริษัท ตัวอย่าง จำกัด\nเลขประจำตัวผู้เสียภาษี 0105551234563\n"
       "เลขที่ INV-001\nวันที่ 18/12/2026\n"
       "<!-- s01 region -->\nรวมเงิน 100.00\nภาษีมูลค่าเพิ่ม 7.00\nรวมทั้งสิ้น 107.00\nส่วนลด 0.00\n")


def cfg_on(**over):
    return {**CFG, "decision_model": {**CFG["decision_model"], "enabled": True, "score": False, **over}}  # คะแนนทดสอบใน test_decision_model_scores.py


def data(**kw):
    return InvoiceData.model_validate({"vendor": {"name": "บริษัท ตัวอย่าง จำกัด", "tax_id": "0105551234563"}, "invoice_no": "INV-001",
                                       "date": "2026-12-18", "amount_before_vat": "100.00", "vat_amount": "7.00", "total_amount": "107.00",
                                       "discount": "0.00", **kw})


def ask(tasks):
    return Q.build(data(), RAW, PROFILES, cfg_on(tasks=tasks), missing=[])


def md(key, answer, expected, agreed=True, task="money_label"):
    return ModelDecision(task=task, key=key, type="choice", answer=answer, expected=expected, agreed=agreed,
                         probabilities={answer: 0.7, "z": 0.3}, model="fake")


# ---- ชุดงานตั้งต้น ----
def test_default_tasks_are_the_per_field_set_and_unmapped_line_is_off_by_default():
    t = CFG["decision_model"]["tasks"]
    assert {"doc_type", "name_only", "money_label", "tax_id_owner", "invoice_no", "missing_hint"} <= set(t)
    assert "unmapped_line" not in t  # ผลบนสแกนจริง: คำตอบพลิกตามลำดับ 9/35 (docs/22)
    assert "date_kind" not in t  # ตอบต่างจากวันที่ที่ระบบเลือก 12/15 ใบ จึงปิดไว้ (docs/22) โค้ดยังอยู่


# ---- คำถามรายฟิลด์: ทุกข้อมี expected = คำตอบที่ค่าของระบบบ่งชี้ ----
def test_money_label_asks_about_each_line_holding_a_nonzero_money_value_and_expects_that_field():
    qs = ask(["money_label"])
    by_key = {}
    for q in qs:
        by_key.setdefault(q["key"], []).append(q)
    assert set(by_key) == {"amount_before_vat", "vat_amount", "total_amount"}  # ส่วนลด 0.00 ข้าม (ศูนย์กำกวม)
    q = by_key["total_amount"][0]
    assert q["type"] == "choice" and q["expected"] == "total_amount"
    assert "107.00" in str(q["state"]) and "รวมเงิน 100.00" not in str(q["state"])
    assert {"total_amount", "vat_amount", Q.OTHER_MONEY} <= set(q["options"])


def test_tax_id_owner_expects_vendor_or_buyer_from_the_field():
    d = data(buyer={"tax_id": "3100600000011"})
    raw = RAW + "<!-- s02 region -->\nผู้ซื้อ เลขประจำตัวผู้เสียภาษี 3100600000011\n"
    qs = Q.build(d, raw, PROFILES, cfg_on(tasks=["tax_id_owner"]), missing=[])
    assert [(q["key"], q["expected"]) for q in qs] == [("vendor.tax_id", "vendor"), ("buyer.tax_id", "buyer")]
    assert set(qs[0]["options"]) == {"vendor", "buyer", "other"}


def test_date_kind_and_invoice_no_and_name_only_carry_expected():
    q_date = ask(["date_kind"])[0]
    assert (q_date["key"], q_date["expected"], set(q_date["options"])) == ("date", "issue", {"issue", "due", "other"})
    q_no = ask(["invoice_no"])[0]
    assert (q_no["key"], q_no["expected"], set(q_no["options"])) == ("invoice_no", "doc_number", {"doc_number", "other_id"})
    assert {q["expected"] for q in ask(["name_only"])} == {"yes"}


def test_doc_type_expects_the_system_document_type_when_there_is_one():
    d = data(document_type="tax_invoice")
    [q] = Q.build(d, RAW, PROFILES, cfg_on(tasks=["doc_type"]), missing=[])
    assert q["expected"] == "tax_invoice"
    [q2] = Q.build(data(), RAW, PROFILES, cfg_on(tasks=["doc_type"]), missing=[])
    assert q2["expected"] is None


def test_fields_without_a_value_or_a_source_line_are_not_asked():
    d = InvoiceData.model_validate({"total_amount": "999.00"})  # 999.00 ไม่ปรากฏในข้อความ
    assert Q.build(d, RAW, PROFILES, cfg_on(tasks=["money_label", "tax_id_owner", "date_kind", "invoice_no"]), missing=[]) == []


# ---- Decider เก็บ expected ----
class Backend:
    name = "fake"

    def __init__(self, pick):
        self.pick = pick

    def choice(self, state, instructions, options):
        k = self.pick(options)
        return {o: (0.8 if o == k else 0.2 / (len(options) - 1)) for o in options}, 0.0

    def nouls(self, state, questions):
        return {k: 0.9 for k in questions}

    def scores(self, state, questions, levels):
        return {k: (0.5, {lv: 1 / len(levels) for lv in levels}) for k in questions}


def test_decider_copies_expected_into_the_decision():
    qs = ask(["invoice_no"])
    [d] = Decider(CFG, backend=Backend(lambda o: "doc_number")).ask(qs)
    assert d.expected == "doc_number" and d.answer == "doc_number"


# ---- model_checks: agree / disagree / na (ไม่มีเกณฑ์ความน่าจะเป็น) ----
def test_model_checks_agree_if_any_question_for_the_field_matches():
    got = checks.model_checks([md("total_amount", "vat_amount", "total_amount"), md("total_amount", "total_amount", "total_amount", agreed=False)])
    assert got == {"total_amount": "agree"}


def test_model_checks_disagree_only_when_every_answer_differs_and_agreed_across_orders():
    assert checks.model_checks([md("vat_amount", "other_money", "vat_amount")]) == {"vat_amount": "disagree"}
    assert checks.model_checks([md("vat_amount", "other_money", "vat_amount", agreed=False)]) == {}  # พลิกตามลำดับ = ไม่พอจะสรุป


def test_model_checks_ignore_decisions_without_expected():
    assert checks.model_checks([md("document_type", "receipt", None, task="doc_type"), md("total_amount", "x", None, task="missing_hint")]) == {}


# ---- confidence: เข้มขึ้นทีละขั้นอย่างเดียว ----
def conf(model_check, base_signals=None):
    s = DecisionSignals(model_check=model_check, **(base_signals or {}))
    return field_confidence(has_value=True, signals=s, review_level=None, suggested=False, unresolved=False, resolved_conflict=False)


def test_disagree_lowers_one_level_and_agree_or_na_never_raise_anything():
    assert conf("disagree", {"cross_rules": "pass"})[0] == "medium"  # high → medium
    lvl, why = conf("disagree")
    assert lvl == "low" and any("decision model" in w for w in why)  # medium → low
    assert conf("agree", {"cross_rules": "pass"})[0] == "high" and conf("agree")[0] == "medium" and conf("na")[0] == "medium"
    assert conf("disagree", {"field_rules": "fail", "rule_names": ["x"]})[0] == "low"  # ต่ำอยู่แล้วคงต่ำ


def test_signal_is_hidden_in_json_when_na():
    assert "model_check" not in json.loads(DecisionSignals().model_dump_json())
    assert json.loads(DecisionSignals(model_check="disagree").model_dump_json())["model_check"] == "disagree"


# ---- engine + adapter ----
def _inp(model_checks):
    from fin_extractor.pipeline import FinanceOCRPipeline as P

    pipe = P(CFG, engine="openthai", use_llm=False)
    r = pipe.process_raw("d.png", 1, RAW)
    return r, from_result(r, CFG), pipe


def test_adapter_derives_model_checks_from_the_results_model_decisions():
    r, _inp_, _ = _inp({})
    r2 = r.model_copy(update={"model_decisions": [md("total_amount", "other_money", "total_amount")]})
    assert from_result(r2, CFG).model_checks == {"total_amount": "disagree"}
    assert from_result(r, CFG).model_checks == {}


def test_decide_lowers_only_the_disagreeing_fields_and_never_raises():
    r, inp, _ = _inp({})
    base = decide(inp, CFG, "shadow")
    inp.model_checks = {"total_amount": "disagree", "vat_amount": "agree"}
    out = decide(inp, CFG, "shadow")
    order = {"low": 0, "medium": 1, "high": 2}
    for k, f in out.fields.items():
        assert order[f.confidence] <= order[base.fields[k].confidence]  # ไม่มีฟิลด์ไหนสูงขึ้น
    assert out.fields["total_amount"].signals.model_check == "disagree"
    assert out.fields["vat_amount"].confidence == base.fields["vat_amount"].confidence
    if base.fields["total_amount"].confidence != "low":
        assert order[out.fields["total_amount"].confidence] == order[base.fields["total_amount"].confidence] - 1


# ---- pipeline: ถามก่อน decision engine; ค่า/หลักฐานเดิมไม่เปลี่ยน ----
def _pipe(enabled, pick=None):
    cfg = {**CFG, "decision_model": {**CFG["decision_model"], "enabled": enabled}}
    pipe = FinanceOCRPipeline(cfg, engine="openthai", use_llm=False)
    if pick is not None:
        pipe.model_decider = Decider(cfg, backend=Backend(pick))
    return pipe


def test_pipeline_with_disagreeing_model_is_stricter_only_and_leaves_data_review_checks_alone():
    off = _pipe(False).process_raw("d.png", 1, RAW)
    on = _pipe(True, pick=lambda o: next((k for k in o if k.startswith("other")), next(iter(o)))).process_raw("d.png", 1, RAW)
    a, b = json.loads(off.model_dump_json()), json.loads(on.model_dump_json())
    for k in ("data", "review", "checks", "status", "engine"):
        assert a[k] == b[k]
    assert on.model_decisions
    order = {"low": 0, "medium": 1, "high": 2}
    assert off.decision and on.decision
    assert all(order[on.decision.fields[k].confidence] <= order[f.confidence] for k, f in off.decision.fields.items())
    assert any(f.signals.model_check == "disagree" for f in on.decision.fields.values())


def test_pipeline_without_the_model_has_no_model_check_anywhere():
    off = _pipe(False).process_raw("d.png", 1, RAW)
    assert all(f.signals.model_check == "na" for f in off.decision.fields.values())
    assert "model_check" not in off.model_dump_json()
