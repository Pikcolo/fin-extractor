"""P0 spike ของ decision model (scripts/eval/decision_model_spike.py): ส่วนที่เป็นฟังก์ชันล้วน ไม่โหลดโมเดล"""

import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("decision_model_spike", Path(__file__).parents[1] / "scripts" / "eval" / "decision_model_spike.py")
SP = importlib.util.module_from_spec(_spec)
sys.modules["decision_model_spike"] = SP
_spec.loader.exec_module(SP)

CFG = {
    "document_kinds": {"receipt": {"aliases": ["ใบเสร็จ", "receipt"]}, "tax_invoice": {"aliases": ["ใบกำกับภาษี", "tax invoice"]}},
    "document_types": {"withholding_certificate": {"title": "หนังสือรับรองการหักภาษี ณ ที่จ่าย (50 ทวิ)", "aliases": ["หนังสือรับรองการหักภาษี"]}},
}


def test_options_come_from_config_kinds_and_profiles_with_a_description_each():
    opts = SP.options(CFG)
    assert list(opts) == ["receipt", "tax_invoice", "withholding_certificate"]
    assert opts["receipt"] == "ใบเสร็จ" and opts["withholding_certificate"].startswith("หนังสือรับรองการหักภาษี ณ ที่จ่าย")


def test_orders_are_original_reversed_and_half_rotated_without_duplicates():
    assert SP.orders(4) == [[0, 1, 2, 3], [3, 2, 1, 0], [2, 3, 0, 1]]
    assert SP.orders(1) == [[0]]
    assert SP.orders(2) == [[0, 1], [1, 0]]


def test_compatible_means_an_alias_or_title_of_the_option_appears_in_the_reference():
    assert SP.compatible("receipt", "ใบเสร็จรับเงิน/ใบกำกับภาษี", CFG)
    assert SP.compatible("tax_invoice", "ใบเสร็จรับเงิน/ใบกำกับภาษี", CFG)
    assert not SP.compatible("receipt", "หนังสือรับรองการหักภาษี ณ ที่จ่าย", CFG)
    assert SP.compatible("withholding_certificate", "หนังสือรับรองการหักภาษี ณ ที่จ่าย", CFG)
    assert not SP.compatible(None, "ใบเสร็จ", CFG)


def test_aggregate_averages_orders_and_flags_when_picks_disagree():
    runs = [({"a": 0.9, "b": 0.1}, 0.0), ({"a": 0.2, "b": 0.8}, 0.1)]
    pick, avg, stable, abstain = SP.aggregate(runs, ["a", "b"])
    assert pick == "a" and round(avg["a"], 2) == 0.55 and stable is False and abstain == 0.1
    pick, _avg, stable, _ab = SP.aggregate([({"a": 0.9, "b": 0.1}, 0.0), ({"a": 0.7, "b": 0.3}, 0.0)], ["a", "b"])
    assert pick == "a" and stable is True
