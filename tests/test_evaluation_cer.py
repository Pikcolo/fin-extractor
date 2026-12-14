"""CER (character error rate) ระดับตัวอักษร: ค่าคาดมาจากการนับมือ ไม่ได้คำนวณซ้ำด้วยสูตรเดียวกับโค้ด."""

import pytest

from fin_extractor.evaluation import cer


def test_identical_text_has_zero_error():
    assert cer("ใบกำกับภาษี", "ใบกำกับภาษี") == 0.0


def test_one_substitution_in_three_characters():
    assert cer("abc", "abd") == pytest.approx(1 / 3)


def test_insertion_and_deletion_each_cost_one():
    assert cer("abc", "abcd") == pytest.approx(1 / 3)   # แทรก 1
    assert cer("abcd", "abc") == pytest.approx(1 / 4)   # ลบ 1


def test_error_can_exceed_one_when_hypothesis_is_much_longer():
    assert cer("a", "xyz") == pytest.approx(3.0)        # แก้ 1 + แทรก 2 = 3 ต่อเฉลย 1 ตัว


def test_both_empty_is_zero_but_empty_reference_alone_is_undefined():
    assert cer("", "") == 0.0
    with pytest.raises(ValueError, match="เฉลยว่าง"):
        cer("", "x")


def test_thai_spelling_variants_of_the_same_text_are_not_errors():
    # OpenThai ให้ "ํา" (นิคหิต + า) แทน "ำ" (สระอำ) ตัวเดียวกันในความหมาย (readers/lines.normalize_thai)
    assert cer("น้ำ", "น้ํา") == 0.0


def test_whitespace_runs_do_not_count_as_errors():
    assert cer("ยอด   รวม", "ยอด รวม") == 0.0
