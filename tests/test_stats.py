"""สถิติรายฟิลด์: Wilson, อัตราผ่าน checksum ของข้อผิดแบบสุ่ม (วัดด้วยการนับ), Rogan-Gladen (ค่ามือคำนวณเอง)"""
import math

from fin_extractor.validation.stats import (checksum_false_pass, edit_counts, field_stats, rogan_gladen, wilson)


def test_wilson_hand_computed():
    lo, hi = wilson(10, 14)  # p=.7143 z=1.96 -> 0.4535..0.8828 (คำนวณมือ)
    assert math.isclose(lo, 0.4535, abs_tol=5e-4) and math.isclose(hi, 0.8828, abs_tol=5e-4)
    lo, hi = wilson(0, 10)  # 0 .. z^2/(n+z^2)
    assert lo == 0.0 and math.isclose(hi, 3.8416 / 13.8416, abs_tol=1e-4)
    lo, hi = wilson(10, 10)
    assert math.isclose(lo, 10 / 13.8416, abs_tol=1e-4) and hi == 1.0
    assert wilson(0, 0) is None


def test_checksum_false_pass_measured():
    f = checksum_false_pass(seed=0, n_ids=3000)
    assert math.isclose(f["single_digit"], 0.0923, abs_tol=0.005)
    assert math.isclose(f["random"], 0.10, abs_tol=0.01)
    assert f["by_position"][12] == 0.0          # หลักที่ 13 ไม่เคยผ่านเมื่อผิด
    assert f["by_position"][2] == 1.0           # หลักที่ 3 (น้ำหนัก 11) ตรวจไม่เจอเลย
    assert all(0.01 < f["by_position"][i] < 0.03 for i in range(13) if i not in (2, 12))


def test_rogan_gladen():
    assert rogan_gladen(1.0, 0.1) == 1.0
    assert math.isclose(rogan_gladen(0.55, 0.1), 0.5)
    assert rogan_gladen(0.05, 0.1) is None      # p < f
    assert rogan_gladen(0.5, 1.0) is None


def test_field_stats_taxid_and_arith(tmp_path):
    cell = {"n": 18, "n_present": 14, "verified": 10, "chk_pass": 13, "chk_fail": 1}
    s = field_stats("vendor.tax_id", cell, None, f={"single_digit": 0.0923, "random": 0.10})
    assert s["verified"]["k"] == 10 and s["verified"]["n"] == 14
    assert s["check"]["method"] == "checksum" and s["check"]["n"] == 14
    assert set(s["rg"]) >= {"single_digit", "random"} and s["rg"]["single_digit"]["est"] is not None
    a = field_stats("subtotal", cell, None)
    assert a["check"]["method"] == "consistency" and "rg" not in a
    assert a["edit"] is None


def test_edit_counts(tmp_path):
    d = tmp_path / "j"
    d.mkdir()
    (d / "edits.json").write_text('{"edits":[{"key":"items[0].amount"}],"review":{"items[0].amount":{"level":"verified"},'
                                  '"items[1].amount":{"level":"verified"},"date":{"level":"not_applicable"}}}', encoding="utf-8")
    docs, by = edit_counts(tmp_path)
    assert docs == 1 and by["items[].amount"] == [1, 2] and "date" not in by
    assert edit_counts(tmp_path / "none") == (0, {})
