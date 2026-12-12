"""เทสต์ make_cli_runner ผ่านทาง public API ด้วยคำสั่งปลอมแทน CLI จริง (ห้ามรัน OCR จริง)."""

import sys

import pytest

from fin_extractor.api.runner import make_cli_runner
from fin_extractor.config import load_config


def test_timeout_defaults_to_value_from_config(tmp_path):
    runner = make_cli_runner(load_config())

    assert runner.timeout_s == 120


def _cfg(tmp_path):
    return {"api": {"timeout_s": 120}, "paths": {"data_dir": str(tmp_path / "data")}}


def _upload(tmp_path, task="abc123", name="doc.png"):
    doc = tmp_path / "tasks" / task / name
    doc.parent.mkdir(parents=True)
    doc.write_bytes(b"x")
    return doc


def test_default_argv_runs_sections_on_dataset_named_after_task_dir(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path))
    doc = _upload(tmp_path)

    argv = runner.argv_factory(doc, doc.parent / "out", "openthai")

    assert argv == [
        sys.executable, "-X", "utf8", "-m", "fin_extractor", "sections",
        str(tmp_path / "data" / "01_input" / "abc123"), "--engine", "openthai",
    ]


def _fake_cli(data_root, pages=("doc_p1",), folder="rules"):
    """แทน `python -m fin_extractor sections <dir> --engine <e>`: เขียนผลปลอมที่ 05_extract ตามโครงจริง."""
    code = (
        "import json, os, sys, pathlib;"
        "d = pathlib.Path(sys.argv[1]); engine = sys.argv[3];"
        f"out = pathlib.Path({str(data_root)!r}, '05_extract', d.name, engine, 'regions-luma', {folder!r});"
        "out.mkdir(parents=True);"
        f"[(out / (p + '.json')).write_text(json.dumps({{'page': p, 'inputs': sorted(os.listdir(d)), 'engine': engine}})) for p in {list(pages)!r}]"
    )
    return [sys.executable, "-c", code]


def test_runner_copies_upload_to_dataset_and_collects_rules_output(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_fake_cli(tmp_path / "data"))
    doc = _upload(tmp_path)

    results = runner(doc)

    assert results == [{"page": "doc_p1", "inputs": ["doc.png"], "engine": "openthai"}]


def _litter_cli(data_root, exit_code, folder="rules"):
    """คำสั่งปลอมที่สร้างโฟลเดอร์ของ dataset ครบทุกขั้น (และเขียนผลสกัดเมื่อสำเร็จ) แล้วจบด้วย exit_code."""
    code = (
        "import pathlib, sys;"
        "ds = pathlib.Path(sys.argv[1]).name;"
        f"root = pathlib.Path({str(data_root)!r});"
        "[(root / top / ds / 'x').mkdir(parents=True) for top in ('02_preprocess', '03_sections', '04_ocr')];"
        f"out = root / '05_extract' / ds / sys.argv[3] / 'regions-luma' / {folder!r}; out.mkdir(parents=True);"
        "(out / 'doc_p1.json').write_text('{}');"
        f"sys.exit({exit_code})"
    )
    return [sys.executable, "-c", code]


def _leftovers(data_root):
    return [p for top in data_root.iterdir() for p in top.iterdir()]


def test_task_data_is_deleted_from_every_stage_folder_after_success(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_litter_cli(tmp_path / "data", 0))
    doc = _upload(tmp_path)

    assert runner(doc) == [{}]

    assert _leftovers(tmp_path / "data") == []


def test_task_data_is_deleted_even_when_cli_fails(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_litter_cli(tmp_path / "data", 3))
    doc = _upload(tmp_path)

    with pytest.raises(RuntimeError, match="child exit 3"):
        runner(doc)

    assert _leftovers(tmp_path / "data") == []


def test_results_come_back_in_numeric_page_order(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_fake_cli(tmp_path / "data", pages=("doc_p10", "doc_p2", "doc_p1")))
    doc = _upload(tmp_path)

    results = runner(doc)

    assert [r["page"] for r in results] == ["doc_p1", "doc_p2", "doc_p10"]


def test_sweep_orphan_datasets_removes_only_task_id_named_dirs_in_all_five_folders(tmp_path):
    from fin_extractor.api.runner import sweep_orphan_datasets

    data = tmp_path / "data"
    task_id = "0123456789abcdef0123456789abcdef"
    keep = ["finance_doc_scan", task_id[:31], task_id[:31] + "g"]
    for top in ("01_input", "02_preprocess", "03_sections", "04_ocr", "05_extract"):
        for name in [task_id, *keep]:
            (data / top / name / "x").mkdir(parents=True)

    sweep_orphan_datasets(_cfg(tmp_path))

    for top in ("01_input", "02_preprocess", "03_sections", "04_ocr", "05_extract"):
        assert sorted(p.name for p in (data / top).iterdir()) == sorted(keep)


def test_requested_engine_goes_into_argv_and_results_come_from_that_engines_folder(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_fake_cli(tmp_path / "data"))
    doc = _upload(tmp_path)

    argv = runner.argv_factory(doc, doc.parent / "out", "typhoon")
    results = runner(doc, "typhoon")

    assert argv[-2:] == ["--engine", "typhoon"]
    assert results == [{"page": "doc_p1", "inputs": ["doc.png"], "engine": "typhoon"}]


def test_config_path_goes_before_the_subcommand_as_global_flag(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), config_path="my.yaml")
    doc = _upload(tmp_path)

    argv = runner.argv_factory(doc, doc.parent / "out", "openthai")

    assert argv == [
        sys.executable, "-X", "utf8", "-m", "fin_extractor", "--config", "my.yaml", "sections",
        str(tmp_path / "data" / "01_input" / "abc123"), "--engine", "openthai",
    ]


def test_hybrid_extractor_appends_llm_hybrid_after_engine(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), extractor="hybrid")
    doc = _upload(tmp_path)

    argv = runner.argv_factory(doc, doc.parent / "out", "openthai")

    assert argv == [
        sys.executable, "-X", "utf8", "-m", "fin_extractor", "sections",
        str(tmp_path / "data" / "01_input" / "abc123"), "--engine", "openthai", "--llm", "hybrid",
    ]


def test_hybrid_extractor_collects_results_from_the_hybrid_folder(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_fake_cli(tmp_path / "data", folder="hybrid"), extractor="hybrid")
    doc = _upload(tmp_path)

    assert runner(doc) == [{"page": "doc_p1", "inputs": ["doc.png"], "engine": "openthai"}]


def test_hybrid_task_data_is_deleted_from_every_stage_folder(tmp_path):
    runner = make_cli_runner(_cfg(tmp_path), base_argv=_litter_cli(tmp_path / "data", 0, folder="hybrid"), extractor="hybrid")
    doc = _upload(tmp_path)

    assert runner(doc) == [{}]

    assert _leftovers(tmp_path / "data") == []


def test_extractor_defaults_to_cfg_api_extractor_then_rules(tmp_path):
    doc = _upload(tmp_path)
    cfg = _cfg(tmp_path)
    assert make_cli_runner(cfg).argv_factory(doc, doc.parent / "out", "openthai")[-1] == "openthai"
    cfg["api"]["extractor"] = "hybrid"
    assert make_cli_runner(cfg).argv_factory(doc, doc.parent / "out", "openthai")[-2:] == ["--llm", "hybrid"]
    assert make_cli_runner(cfg, extractor="rules").argv_factory(doc, doc.parent / "out", "openthai")[-1] == "openthai"


def test_unknown_extractor_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="llm"):
        make_cli_runner(_cfg(tmp_path), extractor="llm")
