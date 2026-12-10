"""เทสต์ SubprocessRunner ด้วยคำสั่งปลอม (python -c) แทน CLI จริง."""

import json
import sys

import pytest

from fin_extractor.api.runner import SubprocessRunner


def _collect(out_dir):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out_dir.glob("*.json"))]


def test_runner_returns_json_written_by_child(tmp_path):
    code = "import sys, pathlib; pathlib.Path(sys.argv[1], 'p1.json').write_text('{\"page\": 1}')"
    runner = SubprocessRunner(
        argv_factory=lambda input_path, out_dir: [sys.executable, "-c", code, str(out_dir)],
        timeout_s=10,
        collect=_collect,
    )
    doc = tmp_path / "doc.png"
    doc.write_bytes(b"x")

    results = runner(doc)

    assert results == [{"page": 1}]


def test_runner_raises_runtime_error_with_stderr_tail_on_nonzero_exit(tmp_path):
    code = "import sys; sys.stderr.write('boom reason'); sys.exit(3)"
    runner = SubprocessRunner(
        argv_factory=lambda input_path, out_dir: [sys.executable, "-c", code],
        timeout_s=10,
        collect=_collect,
    )
    doc = tmp_path / "doc.png"
    doc.write_bytes(b"x")

    with pytest.raises(RuntimeError, match="boom reason"):
        runner(doc)
