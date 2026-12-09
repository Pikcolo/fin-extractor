"""ตัวตรวจ script_check: กฎเชิงโครงสร้างของข้อความที่ตัวอ่านตอบ (ข้อความตัวอย่างมาจากผลจริงที่บันทึกใน docs / configs)."""

from fin_extractor.validation.script_check import lookalike_digits, scan, token_anomalies


def kinds(text):
    return sorted({a.kind for a in scan(text)})


def test_normal_thai_latin_and_numbers_are_clean():
    assert scan("เพอร์เฟคการบัญชี 32/1 ถ.ราษฎร์อุทิศ Tax ID 0-9055-64002-79-4 วันที่ 05/10/2569 2,000.00") == []


def test_html_tags_are_not_tokens():
    assert scan('<table><tr><td colspan="1">Receipt</td></tr></table>') == []


def test_alien_scripts_and_replacement_char():
    assert kinds("บริษัท 中文 จำกัด") == ["alien"]
    assert kinds("Привет") == ["alien"]
    assert kinds("ยอด�รวม") == ["alien"]


def test_thai_mark_without_a_base_consonant():
    assert "thai_orphan" in token_anomalies("ิบริษัท")  # สระอิขึ้นต้นคำ
    assert "thai_orphan" in token_anomalies("ก่้า")  # วรรณยุกต์ซ้อนกัน
    assert "thai_orphan" in token_anomalies("1ั")  # สระต่อจากตัวเลข
    assert "thai_orphan" not in token_anomalies("หาดใหญ่")
    assert "thai_orphan" not in token_anomalies("ตําบล")


def test_thai_and_latin_letters_glued_in_one_token():
    assert token_anomalies("ปTS") == ["thai_latin_mix"]
    assert token_anomalies("ต้นฉบับ/Original") == ["thai_latin_mix"]  # รายงานไว้ ผู้เรียกตัดสินเองว่านับหรือไม่
    assert token_anomalies("สงขลา90110") == []  # ตัวเลขติดไทยไม่นับ
    assert token_anomalies("วันที่Issue") == ["thai_latin_mix"]  # ป้ายสองภาษาที่ Paddle ไม่ใส่ช่องว่าง: ละตินอยู่ปลายคำ


def test_latin_letter_sandwiched_between_thai_letters_is_a_misread():
    assert token_anomalies("การชำsะเงิน") == ["latin_in_thai"]  # ผล Paddle จริง: ร อ่านเป็น s
    assert token_anomalies("Totalยอดชำระ") == ["thai_latin_mix"]


def test_upside_down_date_is_a_lookalike_number():
    assert lookalike_digits("81-SO-EZOZ")
    assert lookalike_digits("O5/lO/2569")


def test_lookalike_needs_digits_and_a_fully_numeric_result():
    assert not lookalike_digits("2023-05-18")  # ไม่มีตัวอักษรให้สงสัย
    assert not lookalike_digits("SOS")  # ไม่มีตัวเลขเลย
    assert not lookalike_digits("ST6910-O036 Order")  # แก้แล้วยังมีตัวอักษรอื่นเหลือ = ข้อความ/รหัส ไม่ใช่เลขที่อ่านผิด


# ---------- lookalike_hints: ต่อเข้ากับช่องวันที่/เลขภาษี/ยอดเงิน

from decimal import Decimal  # noqa: E402

from fin_extractor.validation.script_check import lookalike_hints  # noqa: E402

KEYS = ("date", "vendor.tax_id", "total_amount")


def test_missing_fields_get_a_hint_for_each_matching_lookalike_token():
    text = "วันที่ 0S/10/2569 เลขภาษี 0905564OO2794 ยอดรวม 2,O00.O0"
    h = lookalike_hints(text, {}, {}, KEYS)
    assert "0S/10/2569" in h["date"] and "0905564OO2794" in h["vendor.tax_id"] and "2,O00.O0" in h["total_amount"]
    assert "0905564OO2794" not in h["date"] and "2,O00.O0" not in h["vendor.tax_id"]  # ชนิดต่างกันไม่ปนกัน


def test_present_and_grounded_fields_get_no_hint():
    flat = {"date": "x", "vendor.tax_id": "0905564002794"}
    assert lookalike_hints("0S/10/2569 0905564OO2794", flat, {"date": True, "vendor.tax_id": True}, KEYS) == {}


def test_ungrounded_value_is_hinted_only_when_the_repaired_token_equals_it():
    from datetime import date
    text = "วันที่ 0S/10/2569"
    assert "0S/10/2569" in lookalike_hints(text, {"date": date(2026, 10, 5)}, {"date": False}, ["date"])["date"]
    assert lookalike_hints(text, {"date": date(2026, 10, 6)}, {"date": False}, ["date"]) == {}  # คนละวัน = ไม่เกี่ยว
    assert "2,O00.O0" in lookalike_hints("รวม 2,O00.O0", {"total_amount": Decimal("2000.00")}, {"total_amount": False}, ["total_amount"])["total_amount"]


def test_document_numbers_and_non_numeric_keys_are_not_hinted():
    text = "เลขที่ SO26040857 BI-691005001 ชื่อ บริษัท"
    assert lookalike_hints(text, {}, {}, KEYS + ("vendor.name", "invoice_no")) == {}


def test_pipeline_adds_the_hint_to_a_missing_date_without_changing_its_level():
    from fin_extractor.config import load_config
    from fin_extractor.pipeline import FinanceOCRPipeline

    md = "บริษัท อี พาวเวอร์ เซอร์วิส จำกัด\nใบกำกับภาษี\nวันที่ 0S/lO/2569\nรวมทั้งสิ้น 100.00"
    pipe = FinanceOCRPipeline(load_config(), engine="openthai", use_llm=False)
    res = pipe.build_result("x", 1, pipe.lines_from_raw(md), md, None, [])
    assert res.data.date is None and res.review["date"].level == "missing"
    assert any("0S/lO/2569" in r for r in res.review["date"].reasons)


def test_script_report_lists_anomalies_and_lookalikes_per_section():
    from fin_extractor.validation.script_check import script_report

    r = script_report([{"id": "s00", "text": "วันที่ 0S/10/2569 ภาษี 0905564OO2794 เลขที่ SO26040857 ปTS"}, {"id": "s01", "text": None}])
    assert [(a["section"], a["kind"], a["token"]) for a in r["anomalies"]] == [("s00", "thai_latin_mix", "ปTS")]
    by_tok = {c["token"]: c for c in r["lookalikes"]}
    assert by_tok["0S/10/2569"]["kinds"] == ["date"] and by_tok["0905564OO2794"]["kinds"] == ["tax_id"]
    assert by_tok["SO26040857"]["kinds"] == []  # เลขที่เอกสาร: ไม่ตรงชนิดตัวเลขใดเลย
