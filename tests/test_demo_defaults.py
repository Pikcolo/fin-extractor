"""ค่าตั้งต้นของหน้าเว็บเดโมตามเล่มรายงาน (docs/report/วัตถุดิบบทที่3.md): ตัวอ่านหลัก OpenThai OCR Markdown 2.0 · ตัวสกัด = กฎนำ + LLM เติมช่องที่ขาด (hybrid)
ตัวอ่านที่เล่มไม่ใช้ (typhoon, openthai21) ไม่แสดงในเดโม (ยังอยู่ใน readers/ ของ CLI)"""

import importlib


def _demo(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts" / "demo"))
    return importlib.import_module("ocr_demo_app")


def test_demo_engines_are_the_three_in_the_report_with_openthai_markdown_first(monkeypatch):
    app = _demo(monkeypatch)
    assert app.DEMO_ENGINES == ("openthai", "openthai-text", "paddle")
    assert set(app.DEMO_ENGINES) <= set(app.ENGINES)


def test_demo_defaults_to_openthai_and_hybrid_extraction(monkeypatch):
    app = _demo(monkeypatch)
    assert app.DEFAULT_ENGINE == "openthai" and app.DEFAULT_LLM == "hybrid"
    assert app.DEFAULT_LLM in app.LLM_MODES
