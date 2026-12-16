"""สัญญาณอิสระรายฟิลด์ (``independent`` ใน review) + ทดสอบสัญญาณด้วยข้อผิดพลาดที่ฉีดเอง
(docs/draft-14-field-accuracy-no-labels-plan.md ขั้น 3-4)

**ทดสอบสัญญาณบนข้อผิดพลาดที่สร้างขึ้น ไม่ใช่ความถูกต้องจริงของระบบ**: ข้อมูลฐานเป็นข้อความตัวอย่างที่แต่งไว้ (BITKUB_LINES)
ข้อผิดพลาดที่ฉีดเป็นชนิดที่รู้ล่วงหน้าว่าสัญญาณควรจับ ตัวเลข recall/precision ที่พิมพ์ออกมาบอกว่าสัญญาณทำงานตามที่ออกแบบ
ไม่บอกว่าเอกสารจริงจะถูกจับได้เท่าไร และไม่มี threshold ที่ถือเป็น "ผ่าน" นอกจาก recall = 1 บนชนิดที่ออกแบบให้จับ."""

import sys
from decimal import Decimal

from test_comb_extraction import GOOD, OTHER, WT, _pipe, _rd
from test_extraction_validation import BITKUB_LINES

from fin_extractor.extraction import extract_fields
from fin_extractor.extraction.comb_tax_id import CombRead
from fin_extractor.pipeline import FinanceOCRPipeline
from fin_extractor.schema import FieldReview, InvoiceData
from fin_extractor.validation.evidence import flatten, needs_attention, review_from_evidence
from fin_extractor.validation.evidence_report import page_rows, summarize

LINES = list(BITKUB_LINES)


def assess(pipe: FinanceOCRPipeline, data: InvoiceData, lines=None, sources=None, agree=None, independent=None):
    checks, _m, _s, ev = pipe.assess(data, lines or LINES, sources, agree, [], extra_independent=independent)
    return review_from_evidence(ev, checks, pipe.profile_for(data).primary_amount, sources)


def ind(rv: dict[str, FieldReview], key: str):
    return rv[key].independent


# ---------- ขั้น 3: บล็อก independent
def test_old_review_without_the_block_still_loads_and_dumps_without_it():
    rv = FieldReview.model_validate({"level": "unverified", "reasons": ["x"]})
    assert rv.independent is None and "independent" not in rv.model_dump(mode="json")


def test_rules_llm_agreement_is_recorded_but_never_verifies_a_field_without_a_check():
    rv = assess(_pipe(), extract_fields(LINES), agree={"vendor.name": True})
    assert ind(rv, "vendor.name").status == "agree" and set(ind(rv, "vendor.name").sources) == {"rules", "llm"}
    assert rv["vendor.name"].level == "unverified"  # ตรงกัน ≠ ถูก
    assert not needs_attention(rv["vendor.name"])


def test_rules_llm_disagreement_is_recorded_with_reason_and_is_conflict():
    rv = assess(_pipe(), extract_fields(LINES), agree={"vendor.name": False})
    i = ind(rv, "vendor.name")
    assert i.status == "disagree" and "rules" in i.sources and "llm" in i.sources and i.reason
    assert rv["vendor.name"].level == "conflict" and needs_attention(rv["vendor.name"])


def test_field_read_once_has_status_none_with_a_reason():
    rv = assess(_pipe(), extract_fields(LINES))
    assert ind(rv, "vendor.name").status == "none" and ind(rv, "vendor.name").reason
    assert not needs_attention(rv["vendor.name"])
    assert rv["invoice_no"].independent is None  # ไม่มีค่า: ไม่มีอะไรให้เทียบ


def test_value_only_the_secondary_reader_saw_is_one_sided_and_highlighted():
    d = extract_fields(LINES)
    d.invoice_no = "AB12345"
    rv = assess(_pipe(), d, [*LINES, "เลขที่ AB12345"], sources={"invoice_no": "openthai-text"})
    i = ind(rv, "invoice_no")
    assert i.status == "one_sided" and i.sources == ["secondary_reader"]
    assert rv["invoice_no"].level != "verified" and needs_attention(rv["invoice_no"])


def test_comb_signals_agree_disagree_one_sided_via_apply_combs():
    p = _pipe()
    d = InvoiceData(document_profile=WT)
    d.buyer.tax_id = GOOD  # ตรงกับกรอบเลข
    d.vendor.tax_id = GOOD  # กรอบเลขที่สองอ่านได้ OTHER ผ่าน checksum: ไม่ตรง
    p.apply_combs(d, [_rd(GOOD), _rd(OTHER)])
    sig = p.last_comb_signals
    assert sig["buyer.tax_id"].status == "agree" and sig["buyer.tax_id"].sources == ["text", "comb"]
    assert sig["vendor.tax_id"].status == "disagree" and OTHER in sig["vendor.tax_id"].reason
    d2 = InvoiceData(document_profile=WT)  # ค่าว่าง → เติมจากกรอบเลข = มีการอ่านเดียว
    p.apply_combs(d2, [_rd(GOOD), _rd(OTHER)])
    assert p.last_comb_signals["buyer.tax_id"].status == "one_sided" and p.last_comb_signals["buyer.tax_id"].sources == ["comb"]


def test_comb_disagreement_tightens_to_conflict_but_comb_agreement_never_verifies():
    p = _pipe()
    d = extract_fields(LINES)
    sig = {}
    p.apply_comb_tax_id(d, "vendor", CombRead(OTHER, [], False), signals=sig)
    assert sig["vendor.tax_id"].status == "disagree"
    rv = assess(p, d, independent=sig)
    assert rv["vendor.tax_id"].level == "conflict" and needs_attention(rv["vendor.tax_id"])
    sig2 = {}
    p.apply_comb_tax_id(d, "vendor", CombRead(d.vendor.tax_id, [], False), signals=sig2)
    assert sig2["vendor.tax_id"].status == "agree"
    assert assess(p, d, independent=sig2)["vendor.tax_id"].level == "unverified"


def test_human_edit_drops_the_comb_signal():
    p = _pipe()
    d = extract_fields(LINES)
    sig = {}
    p.apply_comb_tax_id(d, "vendor", CombRead(OTHER, [], False), signals=sig)
    rv = assess(p, d, sources={"vendor.tax_id": "human"}, independent=sig)
    assert ind(rv, "vendor.tax_id").status == "none" and rv["vendor.tax_id"].level != "conflict"


def test_report_uses_the_stored_block_and_keeps_not_recorded_for_old_files():
    rev = {"vendor.name": {"level": "unverified", "reasons": [], "independent": {"status": "agree", "sources": ["rules", "llm"], "reason": "x"}},
           "buyer.name": {"level": "unverified", "reasons": []}}
    r = {"data": {"document_profile": "generic", "vendor": {"name": "A"}, "buyer": {"name": "B"}}, "checks": [], "review": rev, "status": "ready"}
    rows = {x["field"]: x["agreement"] for x in page_rows(r, "p1")}
    assert rows == {"vendor.name": "agree", "buyer.name": "not_recorded"}
    assert summarize(page_rows(r, "p1"))["by_field"]["vendor.name"]["agree"] == 1


# ---------- ขั้น 4: ฉีดข้อผิดพลาด
def flip_digit(s: str, i: int) -> str:
    return s[:i] + str((int(s[i]) + 1) % 10) + s[i + 1:]


def inj_tax_id(p, d):
    d.vendor.tax_id = flip_digit(d.vendor.tax_id, 5)
    return {"vendor.tax_id"}, {}


def inj_row(p, d):
    d.items[0].amount += Decimal("1.00")
    return {"items[0].amount"}, {}


def inj_total(p, d):
    d.total_amount += Decimal("0.10")
    return {"total_amount"}, {}


def inj_name(p, d):
    return {"vendor.name"}, {"agree": {"vendor.name": False}}


def inj_comb(p, d):
    sig = {}
    p.apply_comb_tax_id(d, "vendor", CombRead(OTHER, [], False), signals=sig)
    return {"vendor.tax_id"}, {"independent": sig}


def inj_secondary(p, d):
    d.invoice_no = "AB12345"  # ตัวอ่านหลักไม่เห็น ตัวอ่านเสริมเห็น
    return {"invoice_no"}, {"lines": [*LINES, "เลขที่ AB12345"], "sources": {"invoice_no": "openthai-text"}}


INJECTIONS = {"tax_id_digit": inj_tax_id, "row_amount": inj_row, "total_amount": inj_total,
              "name_rules_vs_llm": inj_name, "comb_vs_text": inj_comb, "secondary_only": inj_secondary}


def run_injection(name):
    p, d = _pipe(), extract_fields(LINES)
    injected, kw = INJECTIONS[name](p, d)
    rv = assess(p, d, **kw)
    flagged = {k for k, r in rv.items() if needs_attention(r)}
    return injected, flagged, rv


def test_every_injected_error_is_highlighted():
    for name in INJECTIONS:
        injected, flagged, _ = run_injection(name)
        assert injected <= flagged, f"{name}: injected {injected} not flagged (flagged={flagged})"


def test_clean_document_has_no_highlighted_field():
    p, d = _pipe(), extract_fields(LINES)
    rv = assess(p, d, agree={k: True for k in flatten(d) if k in ("vendor.name", "date")})
    assert {k for k, r in rv.items() if needs_attention(r) and r.level != "missing"} == set()


def test_no_injected_field_is_verified_and_precision_recall_are_reported(capsys):
    tp = fn = fp = wrong_verified = n_injected = 0
    lines = []
    for name in INJECTIONS:
        injected, flagged, rv = run_injection(name)
        flagged = {k for k in flagged if rv[k].level != "missing"}  # ฟิลด์ที่ไม่มีค่าในใบตัวอย่าง (เลขที่ ฯลฯ) ไม่ใช่ผลของการฉีด
        hit = injected & flagged
        tp, fn, fp = tp + len(hit), fn + len(injected - flagged), fp + len(flagged - injected)
        n_injected += len(injected)
        wrong_verified += sum(rv[k].level == "verified" for k in injected)
        lines.append(f"  {name}: injected={sorted(injected)} flagged={sorted(flagged)}")
    recall = tp / (tp + fn)
    precision = tp / (tp + fp)  # fp รวมฟิลด์ที่ถูกต้องแต่อยู่ใน check เดียวกับฟิลด์ที่ผิด (check ชี้กลุ่ม ไม่ชี้ตัวที่ผิด)
    with capsys.disabled():
        sys.stdout.reconfigure(errors="replace")  # คอนโซล Windows (cp1252) พิมพ์ไทยไม่ได้ ให้แทนด้วย ? แทนที่จะล้ม
        print("\nสัญญาณบนข้อผิดพลาดที่ฉีดเอง (ไม่ใช่ความถูกต้องจริง):")
        print("\n".join(lines))
        print(f"  n_injected={n_injected} recall={recall:.2f} precision={precision:.2f} verified_but_wrong={wrong_verified}")
    assert wrong_verified == 0
    assert recall == 1.0
