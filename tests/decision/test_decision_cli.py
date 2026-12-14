"""CLI decide + adapter (ไฟล์พี่น้อง rules/ llm/) บนผลที่เขียนลงดิสก์จริง."""

import json
from argparse import Namespace

from fin_extractor.cli import build_parser
from fin_extractor.decision.adapter import candidates_for, sibling_path
from fin_extractor.decision.cli import cmd_decide
from fin_extractor.pipeline import FinanceOCRPipeline

from .conftest import BAD_TOTAL, GOOD


def _write(root, source, text, cfg, name="job1/a_p1.json"):
    res = FinanceOCRPipeline(cfg, engine="paddle", use_llm=False).process_raw("a.pdf", 1, text)
    path = root / "ds" / "paddle" / "regions-luma" / source / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(res.model_dump_json(indent=2), encoding="utf-8")
    return path


def test_candidates_come_from_sibling_folders(tmp_path, cfg):
    hybrid = _write(tmp_path, "hybrid", GOOD, cfg)
    _write(tmp_path, "rules", GOOD, cfg)
    _write(tmp_path, "llm", GOOD.replace("INV-001", "BI-009"), cfg)
    assert sibling_path(hybrid, "llm").parts[-3] == "llm"
    c = candidates_for(hybrid)
    assert c["invoice_no"] == {"rules": "INV-001", "llm": "BI-009"}
    assert c["vendor.name"]["rules"] == c["vendor.name"]["llm"]


def test_no_siblings_means_no_candidates(tmp_path, cfg):
    assert candidates_for(_write(tmp_path, "hybrid", GOOD, cfg)) == {}


def test_cli_writes_results_with_decision_and_prints_summary(tmp_path, cfg, capsys):
    _write(tmp_path, "hybrid", GOOD, cfg)
    _write(tmp_path, "hybrid", BAD_TOTAL, cfg, name="job2/b_p1.json")
    (tmp_path / "ds" / "paddle" / "regions-luma" / "hybrid" / "manifest.json").write_text("{}", encoding="utf-8")  # ต้องถูกข้าม
    out = tmp_path / "out"
    args = build_parser().parse_args(["decide", str(tmp_path / "ds"), "--out", str(out), "--disable-rule", "party_distinct"])
    cmd_decide(args, cfg)
    text = capsys.readouterr().out
    assert "2 ไฟล์" in text and "สถานะเดิม" in text
    files = sorted(out.rglob("*_p1.json"))
    assert len(files) == 2
    for f in files:
        body = json.loads(f.read_text(encoding="utf-8"))
        assert body["decision"]["mode"] == "shadow" and "fields" in body["decision"]
        assert body["status"] in ("ready", "check", "incomplete")


def test_cli_enabled_mode_never_loosens_status(tmp_path, cfg):
    _write(tmp_path, "hybrid", BAD_TOTAL, cfg)
    out = tmp_path / "out"
    cmd_decide(Namespace(path=str(tmp_path / "ds"), out=str(out), mode="enabled", disable_rule=None, no_candidates=True), cfg)
    old = json.loads(next((tmp_path / "ds").rglob("a_p1.json")).read_text(encoding="utf-8"))["status"]
    new = json.loads(next(out.rglob("a_p1.json")).read_text(encoding="utf-8"))["status"]
    order = ["ready", "check", "incomplete"]
    assert order.index(new) >= order.index(old)
