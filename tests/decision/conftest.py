"""ตัวช่วยของเทสต์ decision: ผลสกัดจริงจาก pipeline (ข้อความสังเคราะห์ ไม่ OCR) แล้วเรียก decide ทีหลัง."""

from datetime import date
from decimal import Decimal

import pytest

from fin_extractor.config import load_config
from fin_extractor.decision import DecisionInput, decide
from fin_extractor.decision.adapter import from_result
from fin_extractor.pipeline import FinanceOCRPipeline

TODAY = date(2026, 12, 14)
GOOD = "บริษัท ตัวอย่าง จำกัด\nเลขประจำตัวผู้เสียภาษี 0105559117128\nเลขที่ INV-001\nวันที่ 15/10/2569\nรวม 100.00\nภาษีมูลค่าเพิ่ม 7.00\nรวมทั้งสิ้น 107.00"
BAD_TOTAL = GOOD.replace("รวมทั้งสิ้น 107.00", "รวมทั้งสิ้น 170.00")


@pytest.fixture
def cfg():
    c = load_config()
    c["decision"] = {"mode": "off", "disabled_rules": []}  # ผลของ pipeline ไม่ติด decision: เทสต์เรียก decide เอง
    return c


@pytest.fixture
def make(cfg):
    def _make(text=GOOD):
        return FinanceOCRPipeline(cfg, engine="paddle", use_llm=False).process_raw("a.pdf", 1, text)

    return _make


@pytest.fixture
def run(cfg):
    def _run(res, candidates=None, mode="shadow", **cfg_decision) -> "DecisionInput":
        c = {**cfg, "decision": {**cfg["decision"], **cfg_decision}}
        return decide(from_result(res, c, candidates, today=TODAY), c, mode)

    return _run


def money(s):
    return Decimal(s)
