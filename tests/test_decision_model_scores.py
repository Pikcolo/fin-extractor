"""model_score: คะแนน 0-1 รายฟิลด์จากคำถามชนิด score ของ decision model เป็น **ข้อมูลแสดงผลอย่างเดียว** ไม่เปลี่ยน confidence/status (docs/22)"""

import json

from fin_extractor.config import load_config
from fin_extractor.decision import decide
from fin_extractor.decision.adapter import from_result
from fin_extractor.decision_model import Decider, checks
from fin_extractor.decision_model import questions as Q
from fin_extractor.doctypes import load_profiles
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import SCHEMA_VERSION, FieldDecision, InvoiceData, ModelDecision

CFG = load_config()
PROFILES = load_profiles(CFG["document_types"])
RAW = ("<!-- s00 region -->\nใบกำกับภาษี\nบริษัท ตัวอย่าง จำกัด\nเลขประจำตัวผู้เสียภาษี 0105551234563\nเลขที่ INV-001\n"
       "<!-- s01 region -->\nรวมเงิน 100.00\nภาษีมูลค่าเพิ่ม 7.00\nรวมทั้งสิ้น 107.00\n")
DATA = InvoiceData.model_validate({"vendor": {"name": "บริษัท ตัวอย่าง จำกัด", "tax_id": "0105551234563"}, "invoice_no": "INV-001",
                                   "amount_before_vat": "100.00", "vat_amount": "7.00", "total_amount": "107.00", "document_type": "tax_invoice"})


def cfg_on(**over):
    return {**CFG, "decision_model": {**CFG["decision_model"], "enabled": True, **over}}


def build(**over):
    return Q.build(DATA, RAW, PROFILES, cfg_on(**over), missing=[])


class Backend:
    name = "fake"

    def __init__(self, score=0.75):
        self.score_calls, self.score = [], score

    def choice(self, state, instructions, options):
        k = next(iter(options))
        return {o: (0.8 if o == k else 0.2 / (len(options) - 1)) for o in options}, 0.0

    def nouls(self, state, questions):
        return {k: 0.9 for k in questions}

    def scores(self, state, questions, levels):
        self.score_calls.append((state, dict(questions)))
        probs = {lv: round(1 / len(levels), 4) for lv in levels}
        return {k: (self.score, probs) for k in questions}


# ---- schema ----
def test_schema_has_score_type_and_field_model_score_hidden_when_none():
    assert SCHEMA_VERSION == "4.5"
    d = ModelDecision(task="money_label", key="total_amount", type="score", answer="น่าจะใช่", score=0.62, probabilities={"น่าจะใช่": 1.0}, model="fake")
    assert json.loads(d.model_dump_json())["score"] == 0.62
    assert "model_score" not in json.loads(FieldDecision(confidence="medium", status="ok").model_dump_json())
    assert json.loads(FieldDecision(confidence="medium", status="ok", model_score=0.4).model_dump_json())["model_score"] == 0.4


# ---- คำถาม: ทุกคำถามรายฟิลด์ที่มี expected มีคำถาม score คู่กัน ----
def test_each_choice_question_with_expected_gets_one_score_companion_about_the_system_value():
    qs = build(tasks=["money_label", "tax_id_owner", "invoice_no", "doc_type"])
    choice = [q for q in qs if q["type"] == "choice" and q["expected"]]
    score = [q for q in qs if q["type"] == "score"]
    assert len(score) == len(choice) and score
    for q in score:
        assert q["levels"] == Q.SCORE_LEVELS and q["expected"] is None and q["state"]
    by = {(q["task"], q["key"]): q for q in score}
    assert "ภาษีมูลค่าเพิ่ม" in by[("money_label", "vat_amount")]["instructions"]
    assert "ผู้ขาย" in by[("tax_id_owner", "vendor.tax_id")]["instructions"]
    assert "เลขที่เอกสาร" in by[("invoice_no", "invoice_no")]["instructions"]
    assert "ใบกำกับภาษี" in by[("doc_type", "document_type")]["instructions"]


def test_score_questions_can_be_turned_off_and_name_only_has_none():
    assert not [q for q in build(tasks=["money_label", "name_only"], score=False) if q["type"] == "score"]
    assert not [q for q in build(tasks=["name_only"]) if q["type"] == "score"]  # noul ให้ p(yes) อยู่แล้ว


def test_default_config_enables_scores_and_levels_are_ordered_low_to_high():
    assert CFG["decision_model"]["score"] is True
    assert 2 <= len(Q.SCORE_LEVELS) <= 10 and Q.SCORE_LEVELS[0].startswith("ไม่ใช่")  # โมเดลรับ 2-10 ระดับเรียงต่ำ→สูง


# ---- Decider ----
def test_decider_turns_score_answers_into_normalized_decisions_and_batches_by_state():
    be = Backend(score=0.8)
    qs = [q for q in build(tasks=["money_label"]) if q["type"] == "score"]
    out = Decider(cfg_on(), backend=be).ask(qs)
    assert len(out) == len(qs) and all(d.type == "score" and d.score == 0.8 and d.expected is None for d in out)
    assert out[0].answer in Q.SCORE_LEVELS and abs(sum(out[0].probabilities.values()) - 1) < 0.01
    assert len(be.score_calls) <= len(qs)  # คำถามที่ state เดียวกันถามรวมครั้งเดียว


def test_decider_returns_nothing_when_scoring_fails():
    class Bad(Backend):
        def scores(self, *a, **k):
            raise RuntimeError("ล้ม")

    qs = [q for q in build(tasks=["invoice_no"]) if q["type"] == "score"]
    assert Decider(cfg_on(), backend=Bad()).ask(qs) == []


# ---- สัญญาณ vs คะแนน ----
def test_model_checks_ignore_score_decisions_and_model_scores_take_the_best_per_field():
    s = lambda key, v: ModelDecision(task="money_label", key=key, type="score", answer="x", score=v, probabilities={"x": 1.0}, model="fake")  # noqa: E731
    c = ModelDecision(task="money_label", key="vat_amount", type="choice", answer="other_money", expected="vat_amount", probabilities={"a": 1.0}, model="fake")
    assert checks.model_checks([s("vat_amount", 0.1), c]) == {"vat_amount": "disagree"}
    assert checks.model_checks([s("vat_amount", 0.9)]) == {}
    assert checks.model_scores([s("total_amount", 0.2), s("total_amount", 0.7), s("vat_amount", 0.4), c]) == {"total_amount": 0.7, "vat_amount": 0.4}


# ---- engine: แสดงผลอย่างเดียว ----
def _inp():
    pipe = FinanceOCRPipeline(CFG, engine="openthai", use_llm=False)
    r = pipe.process_raw("d.png", 1, RAW)
    return r, from_result(r, CFG)


def test_model_score_is_attached_to_the_field_without_changing_confidence_reason_or_status():
    _r, inp = _inp()
    base = decide(inp, CFG, "shadow")
    inp.model_scores = {"total_amount": 0.05, "vat_amount": 0.95}
    out = decide(inp, CFG, "shadow")
    assert out.fields["total_amount"].model_score == 0.05 and out.fields["vat_amount"].model_score == 0.95
    for k, f in out.fields.items():
        assert (f.confidence, f.status, f.reason) == (base.fields[k].confidence, base.fields[k].status, base.fields[k].reason)
    assert (out.status, out.needs_review, out.document_confidence) == (base.status, base.needs_review, base.document_confidence)


def test_adapter_reads_scores_from_the_result():
    r, _ = _inp()
    sd = ModelDecision(task="money_label", key="total_amount", type="score", answer="x", score=0.33, probabilities={"x": 1.0}, model="fake")
    assert from_result(r.model_copy(update={"model_decisions": [sd]}), CFG).model_scores == {"total_amount": 0.33}


def test_pipeline_end_to_end_adds_scores_but_data_review_checks_status_are_unchanged():
    off = FinanceOCRPipeline(CFG, engine="openthai", use_llm=False).process_raw("d.png", 1, RAW)
    cfg = cfg_on()
    pipe = FinanceOCRPipeline(cfg, engine="openthai", use_llm=False)
    pipe.model_decider = Decider(cfg, backend=Backend(score=0.9))
    on = pipe.process_raw("d.png", 1, RAW)
    a, b = json.loads(off.model_dump_json()), json.loads(on.model_dump_json())
    assert all(a[k] == b[k] for k in ("data", "review", "checks", "status"))
    assert any(f.model_score == 0.9 for f in on.decision.fields.values())
    assert all(f.model_score is None for f in off.decision.fields.values())
