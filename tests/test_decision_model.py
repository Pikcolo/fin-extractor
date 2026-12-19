"""decision model (OpenThai-SystemOne) แบบ shadow: คำถาม · ตัวถาม · การต่อเข้า pipeline · schema (docs/22) backend ปลอมทั้งหมด ไม่โหลดโมเดล"""

import json


from fin_extractor.config import load_config
from fin_extractor.decision_model import Decider, make_decider
from fin_extractor.decision_model import questions as Q
from fin_extractor.doctypes import load_profiles
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import SCHEMA_VERSION, ExtraField, ExtractionResult, InvoiceData, ModelDecision

CFG = load_config()
PROFILES = load_profiles(CFG["document_types"])
RAW = ("<!-- s00 region -->\nใบกำกับภาษี\nบริษัท ตัวอย่าง จำกัด\nเลขประจำตัวผู้เสียภาษี 0105551234563\n"
       "<!-- s01 region -->\nรวมเงิน 107.00\nภาษีมูลค่าเพิ่ม 7.00\nหมายเหตุลับท้ายหน้า\n")


def dm(**over):
    base = dict(task="doc_type", key="document_type", type="choice", answer="tax_invoice", probabilities={"tax_invoice": 0.9, "receipt": 0.1},
                model="fake")
    return ModelDecision(**{**base, **over})


def cfg_with(**over):
    return {**CFG, "decision_model": {**CFG["decision_model"], "enabled": True, "score": False, **over}}  # คะแนนทดสอบใน test_decision_model_scores.py


# ---- slice 1: schema ----
def test_schema_version_bumped_and_model_decisions_dropped_when_empty():
    assert SCHEMA_VERSION == "4.5"
    r = ExtractionResult(source_file="d.png", engine="x", data=InvoiceData(), status="ready")
    assert "model_decisions" not in json.loads(r.model_dump_json())
    r2 = r.model_copy(update={"model_decisions": [dm()]})
    out = json.loads(r2.model_dump_json())["model_decisions"][0]
    assert out["answer"] == "tax_invoice" and out["agreed"] is True and out["orders"] == 1


def test_config_default_is_off_with_cpu_and_known_tasks():
    c = CFG["decision_model"]
    assert c["enabled"] is False and c["device"] == "cpu"
    assert set(c["tasks"]) <= {"doc_type", "name_only", "money_label", "tax_id_owner", "date_kind", "invoice_no", "missing_hint", "unmapped_line"}


# ---- slice 2: questions ----
def test_doc_type_options_come_from_config_and_state_is_only_the_top_chunk():
    qs = Q.build(InvoiceData(), RAW, PROFILES, cfg_with(tasks=["doc_type"]), missing=[])
    assert [q["task"] for q in qs] == ["doc_type"]
    q = qs[0]
    assert list(q["options"]) == list(Q.options(CFG))
    head = next(iter(q["state"].values()))
    assert "บริษัท ตัวอย่าง จำกัด" in head and "รวมเงิน" not in head and "หมายเหตุลับท้ายหน้า" not in str(q["state"])


def test_doc_type_skipped_without_chunk_markers():
    assert Q.build(InvoiceData(), "ใบกำกับภาษี\nบริษัท ก", PROFILES, cfg_with(tasks=["doc_type"]), missing=[]) == []


def test_name_only_asked_only_for_filled_names_as_yes_no():
    data = InvoiceData.model_validate({"vendor": {"name": "บริษัท ก จำกัด"}})
    qs = Q.build(data, RAW, PROFILES, cfg_with(tasks=["name_only"]), missing=[])
    assert [(q["key"], q["type"]) for q in qs] == [("vendor.name", "noul")]
    assert qs[0]["state"] == {"ค่าในช่องชื่อ": "บริษัท ก จำกัด"}


def test_missing_hint_offers_candidates_from_ocr_lines_plus_not_found_and_skips_text_fields():
    qs = Q.build(InvoiceData(), RAW, PROFILES, cfg_with(tasks=["missing_hint"]), missing=["total_amount", "vendor.name", "vendor.tax_id"])
    assert [q["key"] for q in qs] == ["total_amount", "vendor.tax_id"]  # vendor.name เป็นข้อความ: ไม่มีวิธีหาตัวเลือกโดยไม่ตั้งเกณฑ์เอง
    money = qs[0]["options"]
    assert "107.00" in money and "7.00" in money and Q.NOT_FOUND in money
    assert list(qs[1]["options"]) == ["0105551234563", Q.NOT_FOUND]


def test_unmapped_line_offers_money_fields_or_keeping_it_as_remark():
    data = InvoiceData(remark=[ExtraField(label="ค่าส่ง", value="35.00", kind="unmapped"), ExtraField(label="หมายเหตุ", value="x", kind="pair")])
    qs = Q.build(data, RAW, PROFILES, cfg_with(tasks=["unmapped_line"]), missing=[])
    assert [q["key"] for q in qs] == ["remark[0]"]
    opts = qs[0]["options"]
    assert Q.KEEP_REMARK in opts and "total_amount" in opts and "vat_amount" in opts
    assert "ค่าส่ง" in str(qs[0]["state"]) and "35.00" in str(qs[0]["state"])


def test_tasks_filter_selects_only_enabled_tasks():
    data = InvoiceData.model_validate({"vendor": {"name": "บริษัท ก"}})
    allq = Q.build(data, RAW, PROFILES, cfg_with(tasks=["doc_type", "name_only", "missing_hint"]), missing=["total_amount"])
    assert {q["task"] for q in allq} == {"doc_type", "name_only", "missing_hint"}
    assert Q.build(data, RAW, PROFILES, cfg_with(tasks=[]), missing=["total_amount"]) == []


# ---- slice 3: Decider ----
class FakeBackend:
    name = "fake:test"

    def __init__(self, picks=None, fail=False):
        self.calls, self.picks, self.fail = [], picks or {}, fail

    def choice(self, state, instructions, options):
        if self.fail:
            raise RuntimeError("โมเดลล้ม")
        self.calls.append(list(options))
        first = self.picks.get(len(self.calls), next(iter(options)))
        probs = {k: (0.8 if k == first else 0.2 / (len(options) - 1)) for k in options}
        return probs, 0.01

    def nouls(self, state, questions):
        if self.fail:
            raise RuntimeError("โมเดลล้ม")
        return {k: 0.9 for k in questions}

    def scores(self, state, questions, levels):
        if self.fail:
            raise RuntimeError("โมเดลล้ม")
        return {k: (0.5, {lv: 1 / len(levels) for lv in levels}) for k in questions}


def _choice_q(n=4):
    return {"task": "doc_type", "key": "document_type", "type": "choice", "state": {"s": "x"}, "instructions": "?",
            "options": {f"o{i}": None for i in range(n)}}


def test_decider_asks_three_option_orders_averages_and_marks_disagreement():
    be = FakeBackend(picks={1: "o0", 2: "o3", 3: "o0"})
    [d] = Decider(CFG, backend=be).ask([_choice_q()])
    assert be.calls == [["o0", "o1", "o2", "o3"], ["o3", "o2", "o1", "o0"], ["o2", "o3", "o0", "o1"]]
    assert d.orders == 3 and d.agreed is False and d.answer == "o0" and d.model == "fake:test"
    assert round(sum(d.probabilities.values()), 2) == 1.0


def test_decider_agreed_when_every_order_picks_the_same_option():
    be = FakeBackend()  # เลือก "ตัวแรกของลำดับ" จึงต่างกันทุกลำดับ → ใช้ picks ให้ตรงกัน
    be.picks = {1: "o1", 2: "o1", 3: "o1"}
    [d] = Decider(CFG, backend=be).ask([_choice_q()])
    assert d.agreed is True and d.answer == "o1"


def test_decider_noul_answer_is_the_likelier_side_with_probabilities():
    q = {"task": "name_only", "key": "vendor.name", "type": "noul", "state": {"a": "b"}, "instructions": "?"}
    [d] = Decider(CFG, backend=FakeBackend()).ask([q])
    assert d.type == "noul" and d.answer == "yes" and d.probabilities == {"yes": 0.9, "no": 0.1}


def test_decider_returns_nothing_when_backend_fails_instead_of_raising():
    assert Decider(CFG, backend=FakeBackend(fail=True)).ask([_choice_q()]) == []


# ---- slice 4: pipeline ----
def _pipe(enabled, backend=None):
    cfg = {**CFG, "decision_model": {**CFG["decision_model"], "enabled": enabled, "tasks": ["doc_type", "name_only", "missing_hint", "unmapped_line"]}}
    pipe = FinanceOCRPipeline(cfg, engine="openthai", use_llm=False)
    if backend is not None:
        pipe.model_decider = Decider(cfg, backend=backend)
    return pipe


def test_make_decider_is_none_when_disabled_and_a_decider_when_enabled():
    assert make_decider(CFG) is None
    assert isinstance(make_decider(cfg_with(), backend=FakeBackend()), Decider)


def test_disabled_leaves_the_result_exactly_as_before():
    r = _pipe(False).process_raw("d.png", 1, RAW)
    assert r.model_decisions == [] and "model_decisions" not in json.loads(r.model_dump_json())
    assert _pipe(False).model_decider is None


def test_enabled_attaches_decisions_without_touching_data_review_checks_or_status():
    off = _pipe(False).process_raw("d.png", 1, RAW)
    on = _pipe(True, FakeBackend()).process_raw("d.png", 1, RAW)
    assert on.model_decisions and {d.task for d in on.model_decisions} >= {"doc_type"}
    a, b = json.loads(off.model_dump_json()), json.loads(on.model_dump_json())
    b.pop("model_decisions")
    # decision (confidence รายฟิลด์) อาจเข้มขึ้นจากสัญญาณ model_check ได้อย่างเดียว: ตรวจใน tests/test_decision_model_fields.py
    a.pop("decision", None)
    b.pop("decision", None)
    assert a == b


def test_enabled_with_a_failing_model_keeps_the_result_and_adds_nothing():
    on = _pipe(True, FakeBackend(fail=True)).process_raw("d.png", 1, RAW)
    assert on.model_decisions == [] and on.status == _pipe(False).process_raw("d.png", 1, RAW).status


# ---- slice 5: config override จาก CLI ----
def test_override_flag_turns_the_model_on_or_off_without_mutating_the_original_config():
    from fin_extractor.decision_model import override

    on = override(CFG, "on")
    assert on["decision_model"]["enabled"] is True and CFG["decision_model"]["enabled"] is False
    assert override(on, "off")["decision_model"]["enabled"] is False
    assert override(CFG, None) is CFG  # ไม่ระบุ = ตาม config


# ---- backend เก็บตัวโมเดลไว้ใช้ซ้ำ (เดโมสร้าง pipeline หลายตัวต่อหนึ่งงาน) ----
def test_systemone_backend_loads_the_model_once_per_model_and_device(monkeypatch):
    import sys
    import types

    from fin_extractor.decision_model import client as C

    built = []

    class FakeClient:
        def __init__(self, path, device=None, dtype=None):
            built.append((path, device))

    monkeypatch.setitem(sys.modules, "openthai_systemone", types.SimpleNamespace(SystemOneClient=FakeClient))
    monkeypatch.setattr(C.SystemOneBackend, "_clients", {})
    a, b = C.SystemOneBackend("models/x", "cpu"), C.SystemOneBackend("models/x", "cpu")
    assert a._load() is b._load() and len(built) == 1
    C.SystemOneBackend("models/y", "cpu")._load()
    assert len(built) == 2
