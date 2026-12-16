"""ขั้นอ่านกรอบเลขใน flow หลัก (sections/combs.py): เก็บผลข้างข้อความดิบ ใช้ซ้ำเมื่อไม่เปลี่ยน ข้ามเมื่อปิด และ extract อ่านไปใช้."""

import numpy as np

from fin_extractor import cli
from fin_extractor.config import load_config
from fin_extractor.extraction.comb_tax_id import CombRead
from fin_extractor.io import save_image
from fin_extractor.paths import DataPaths
from fin_extractor.sections import combs as sc

ENGINE, VARIANT, PROFILE = "openthai", "regions-luma", "default"


def setup(tmp_path, mode="auto"):
    cfg = load_config()
    cfg["paths"] = {"data_dir": str(tmp_path)}
    cfg["combs"] = {**cfg["combs"], "mode": mode}
    paths = DataPaths(cfg)
    save_image(paths.preprocess_final("ds", PROFILE) / "doc1" / "doc1_p1.png", np.full((300, 200, 3), 255, np.uint8))
    md = sc.doc_dir(paths.raw_data(ENGINE, "ds", VARIANT), "doc1", nest=True) / "doc1_p1.md"
    md.parent.mkdir(parents=True, exist_ok=True)
    md.write_text("ใบกำกับภาษี\n", encoding="utf-8")
    return cfg, paths, md


def fake_reads(calls):
    def fake(img, reader, patterns=None, read_labels=False, min_cells=None):
        calls.append(read_labels)
        return [CombRead("1234567890123", [], False, "1234567890123", label_text="เลขประจำตัวผู้เสียภาษี", n_cells=13), None]

    return fake


def run(cfg, paths, redo=False):
    return sc.read_dataset_combs(paths, cfg, "ds", ["doc1"], ENGINE, VARIANT, PROFILE, redo=redo)


def test_reads_are_stored_next_to_the_raw_text_and_load_back(tmp_path, monkeypatch):
    cfg, paths, md = setup(tmp_path)
    calls = []
    monkeypatch.setattr(sc, "read_page_combs", fake_reads(calls))

    summary = run(cfg, paths)

    assert summary == [{"file": "doc1", "combs": 2, "read": 1}]
    assert calls == [True]  # mode auto อ่านป้ายข้างกรอบด้วย
    reads = sc.load_combs(md)
    assert reads[0].digits == "1234567890123" and reads[0].n_cells == 13 and reads[0].label_text == "เลขประจำตัวผู้เสียภาษี"
    assert reads[1] is None


def test_unchanged_inputs_reuse_the_stored_reads_and_redo_reads_again(tmp_path, monkeypatch):
    cfg, paths, _md = setup(tmp_path)
    calls = []
    monkeypatch.setattr(sc, "read_page_combs", fake_reads(calls))

    run(cfg, paths)
    assert run(cfg, paths) == []  # ใช้ผลเดิม
    assert len(calls) == 1
    run(cfg, paths, redo=True)
    assert len(calls) == 2


def test_changed_combs_config_invalidates_the_stored_reads(tmp_path, monkeypatch):
    cfg, paths, _md = setup(tmp_path)
    calls = []
    monkeypatch.setattr(sc, "read_page_combs", fake_reads(calls))

    run(cfg, paths)
    run({**cfg, "combs": {**cfg["combs"], "min_cells": 9}}, paths)

    assert len(calls) == 2


def test_mode_off_does_nothing_and_leaves_no_file(tmp_path, monkeypatch):
    cfg, paths, md = setup(tmp_path, mode="off")
    monkeypatch.setattr(sc, "read_page_combs", lambda *a, **k: (_ for _ in ()).throw(AssertionError("ต้องไม่เรียก")))

    assert run(cfg, paths) == []
    assert sc.load_combs(md) is None


def test_a_failure_is_swallowed_so_the_main_flow_continues(tmp_path, monkeypatch, capsys):
    cfg, paths, md = setup(tmp_path)

    def boom(*a, **k):
        raise RuntimeError("model missing")

    monkeypatch.setattr(sc, "read_page_combs", boom)

    assert run(cfg, paths) == []
    assert sc.load_combs(md) is None
    assert "ข้ามขั้นกรอบเลข" in capsys.readouterr().out


def test_extract_passes_the_stored_reads_to_the_pipeline(tmp_path, monkeypatch):
    cfg, paths, md = setup(tmp_path)
    monkeypatch.setattr(sc, "read_page_combs", fake_reads([]))
    run(cfg, paths)
    inp = tmp_path / "in" / "ds"
    inp.mkdir(parents=True)
    (inp / "doc1.png").write_bytes(b"x")
    seen = {}
    from fin_extractor.pipeline import FinanceOCRPipeline

    real = FinanceOCRPipeline.process_raw

    def spy(self, source_file, page_no, raw_text, meta=None, comb_reads=None):
        seen["reads"] = comb_reads
        return real(self, source_file, page_no, raw_text, meta, comb_reads)

    monkeypatch.setattr(FinanceOCRPipeline, "process_raw", spy)
    args = cli.build_parser().parse_args(["extract", str(inp), "--engine", ENGINE, "--llm", "off", "--variant", VARIANT])

    args.func(args, cfg)

    assert seen["reads"] is not None and seen["reads"][0].digits == "1234567890123"
