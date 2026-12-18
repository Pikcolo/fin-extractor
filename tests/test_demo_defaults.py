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


def test_job_can_turn_the_decision_model_on_or_off_over_config(monkeypatch):
    app = _demo(monkeypatch)
    base = {"decision_model": {"enabled": False, "tasks": []}, "combs": {}}
    assert app.comb_cfg(base, {})["decision_model"]["enabled"] is False
    assert app.comb_cfg(base, {"options": {"decision_model": "on"}})["decision_model"]["enabled"] is True
    assert base["decision_model"]["enabled"] is False  # ไม่แก้ config เดิม
    both = app.comb_cfg(base, {"comb_mode": "off", "options": {"decision_model": "on"}})
    assert both["combs"]["mode"] == "off" and both["decision_model"]["enabled"] is True
