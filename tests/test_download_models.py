"""สคริปต์โหลดโมเดล scripts/setup/download_models.py: ตรวจ/วางแผน/เรียกตัวโหลดที่ฉีดเข้ามา (ไม่ต่อเครือข่าย ไม่โหลดจริง)"""

import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("download_models", Path(__file__).parents[1] / "scripts" / "setup" / "download_models.py")
DM = importlib.util.module_from_spec(_spec)
sys.modules["download_models"] = DM  # dataclass ต้องหาโมดูลของตัวเองจาก sys.modules
_spec.loader.exec_module(DM)


def _fake_present(dest, name):
    d = dest / DM.MODELS[name].local_dir
    d.mkdir(parents=True)
    for f in DM.MODELS[name].markers:
        (d / f).write_text("x")


def test_registry_covers_the_models_the_project_uses_with_repo_ids_and_marker_files():
    assert set(DM.MODELS) == {"openthai", "openthai-text", "systemone"}
    assert DM.MODELS["openthai"].repo == "iapp/OpenThai2.0-OCR-Markdown"
    assert DM.MODELS["openthai-text"].repo == "iapp/OpenThai2.1-OCR-Text-20261118"
    assert DM.MODELS["systemone"].repo == "iapp/OpenThai-SystemOne"
    assert all(m.markers and m.local_dir.startswith("OpenThai") for m in DM.MODELS.values())


def test_default_selection_is_what_the_service_needs_and_systemone_is_opt_in():
    assert DM.select(None, all_models=False) == ["openthai", "openthai-text"]
    assert DM.select(None, all_models=True) == ["openthai", "openthai-text", "systemone"]
    assert DM.select(["systemone"], all_models=False) == ["systemone"]
    with pytest.raises(ValueError, match="nope"):
        DM.select(["nope"], all_models=False)


def test_status_is_present_only_when_every_marker_file_exists(tmp_path):
    assert DM.status(tmp_path, "openthai-text") == "missing"
    _fake_present(tmp_path, "openthai-text")
    assert DM.status(tmp_path, "openthai-text") == "present"
    (tmp_path / DM.MODELS["openthai-text"].local_dir / DM.MODELS["openthai-text"].markers[0]).unlink()
    assert DM.status(tmp_path, "openthai-text") == "incomplete"


def test_download_only_fetches_missing_models_into_their_local_dirs(tmp_path):
    _fake_present(tmp_path, "openthai-text")
    calls = []
    done = DM.download(["openthai", "openthai-text"], tmp_path, fetch=lambda repo, to: calls.append((repo, Path(to))))
    assert calls == [("iapp/OpenThai2.0-OCR-Markdown", tmp_path / "OpenThai2.0-OCR-Markdown")]
    assert done == {"openthai": "downloaded", "openthai-text": "skipped (already present)"}


def test_force_refetches_and_dry_run_fetches_nothing(tmp_path):
    _fake_present(tmp_path, "openthai-text")
    calls = []
    DM.download(["openthai-text"], tmp_path, fetch=lambda r, t: calls.append(r), force=True)
    assert calls == ["iapp/OpenThai2.1-OCR-Text-20261118"]
    calls.clear()
    out = DM.download(["openthai", "openthai-text"], tmp_path, fetch=lambda r, t: calls.append(r), dry_run=True, force=True)
    assert calls == [] and set(out.values()) == {"would download"}


def test_failed_download_is_reported_and_does_not_stop_the_others(tmp_path):
    def fetch(repo, to):
        if "Markdown" in repo:
            raise OSError("ไม่มีเครือข่าย")

    out = DM.download(["openthai", "openthai-text"], tmp_path, fetch=fetch)
    assert out["openthai"].startswith("failed: ไม่มีเครือข่าย") and out["openthai-text"] == "downloaded"


def test_main_list_prints_status_and_sizes_without_downloading(tmp_path, capsys):
    rc = DM.main(["--dest", str(tmp_path), "--list"], fetch=lambda r, t: pytest.fail("ต้องไม่โหลด"))
    out = capsys.readouterr().out
    assert rc == 0 and "openthai" in out and "missing" in out and "GB" in out


def test_main_exit_code_is_nonzero_when_something_failed(tmp_path):
    def fetch(repo, to):
        raise OSError("x")

    assert DM.main(["--dest", str(tmp_path), "--only", "openthai-text", "--yes"], fetch=fetch) == 1
    assert DM.main(["--dest", str(tmp_path), "--only", "bogus", "--yes"], fetch=fetch) == 2
