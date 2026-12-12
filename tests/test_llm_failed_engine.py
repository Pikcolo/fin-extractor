"""ชื่อ engine ในผลต้องบอกว่า LLM ล่มในหน้านั้น (llm-failed) ไม่ใช่ทำท่าว่า LLM ทำงานปกติ."""

from fin_extractor.config import load_config
from fin_extractor.pipeline import FinanceOCRPipeline

TEXT = "บริษัท ตัวอย่าง จำกัด\nเลขประจำตัวผู้เสียภาษี 0105559117128\nรวม 100.00\nภาษีมูลค่าเพิ่ม 7.00\nรวมทั้งสิ้น 107.00"


class _FakeLLM:
    name = "llm:stub"

    def __init__(self, error=None):
        self.error, self.calls = error, 0

    def extract(self, text, profile=None, only=None, known=None, focus=None):
        self.calls += 1
        if self.error:
            raise self.error
        from fin_extractor.schema import InvoiceData

        return InvoiceData()


def _pipe(llm, strategy):
    p = FinanceOCRPipeline(load_config(), engine="paddle", use_llm=False)  # ไม่สร้าง LLM จริง
    p.llm, p.strategy = llm, strategy
    return p


def test_hybrid_llm_failure_is_marked_in_the_engine_and_result_equals_llm_off():
    llm = _FakeLLM(error=ValueError("bad json"))
    res = _pipe(llm, "hybrid").process_raw("a.pdf", 1, TEXT)
    off = _pipe(None, "hybrid").process_raw("a.pdf", 1, TEXT)
    assert llm.calls == 1
    assert res.engine == "paddle+rules+llm-failed:stub"
    assert res.data == off.data and res.status == off.status


def test_hybrid_llm_success_keeps_the_plain_llm_suffix():
    llm = _FakeLLM()
    res = _pipe(llm, "hybrid").process_raw("a.pdf", 1, TEXT)
    assert llm.calls == 1
    assert res.engine == "paddle+rules+llm:stub"


def test_winner_llm_failure_is_marked_in_the_engine():
    llm = _FakeLLM(error=ValueError("bad json"))
    res = _pipe(llm, "winner").process_raw("a.pdf", 1, TEXT)
    off = _pipe(None, "winner").process_raw("a.pdf", 1, TEXT)
    assert llm.calls == 1
    assert res.engine == "paddle+llm-failed:stub"
    assert res.data == off.data and res.status == off.status


class _FailsFirstLLM(_FakeLLM):
    def extract(self, text, profile=None, only=None, known=None, focus=None):
        self.error = ValueError("bad json") if self.calls == 0 else None
        return super().extract(text, profile, only, known, focus)


def test_failure_on_page_1_does_not_leak_into_page_2():
    pipe = _pipe(_FailsFirstLLM(), "hybrid")
    p1 = pipe.process_raw("a.pdf", 1, TEXT)
    p2 = pipe.process_raw("a.pdf", 2, TEXT)
    assert p1.engine == "paddle+rules+llm-failed:stub"
    assert p2.engine == "paddle+rules+llm:stub"
