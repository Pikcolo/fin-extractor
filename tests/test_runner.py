"""เทสต์ SubprocessRunner ด้วยคำสั่งปลอม (python -c) แทน CLI จริง."""

import json
import sys

import psutil
import pytest

from fin_extractor.api.runner import SubprocessRunner


def _collect(out_dir, engine):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out_dir.glob("*.json"))]


def test_runner_returns_json_written_by_child(tmp_path):
    code = "import sys, pathlib; pathlib.Path(sys.argv[1], 'p1.json').write_text('{\"page\": 1}')"
    runner = SubprocessRunner(
        argv_factory=lambda input_path, out_dir, engine: [sys.executable, "-c", code, str(out_dir)],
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
        argv_factory=lambda input_path, out_dir, engine: [sys.executable, "-c", code],
        timeout_s=10,
        collect=_collect,
    )
    doc = tmp_path / "doc.png"
    doc.write_bytes(b"x")

    with pytest.raises(RuntimeError, match="boom reason"):
        runner(doc)


def test_timeout_kills_grandchild_process_too(tmp_path):
    grandchild = "import time; time.sleep(60)"
    parent = (
        "import subprocess, sys, time, pathlib;"
        f"p = subprocess.Popen([sys.executable, '-c', {grandchild!r}], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL);"
        "pathlib.Path(sys.argv[1], 'gc.pid').write_text(str(p.pid));"
        "time.sleep(60)"
    )
    runner = SubprocessRunner(
        argv_factory=lambda input_path, out_dir, engine: [sys.executable, "-c", parent, str(out_dir)],
        timeout_s=1.5,
        collect=_collect,
    )
    doc = tmp_path / "doc.png"
    doc.write_bytes(b"x")

    with pytest.raises(Exception, match="timed out"):
        runner(doc)

    gc_pid = int((tmp_path / "out" / "gc.pid").read_text())
    try:
        assert not psutil.pid_exists(gc_pid)
    finally:
        if psutil.pid_exists(gc_pid):
            psutil.Process(gc_pid).kill()


# ---- fallback ของ engine (docs/20 งาน 3) ----

def _engine_runner(tmp_path, behaviour, fallback=(), default="a", cleaned=None):
    """child ปลอม: behaviour[engine] = 'ok' | 'fail' ; เขียน {engine} ลงผล เพื่อดูว่าผลมาจากตัวไหน"""
    code = (
        "import sys, pathlib;"
        "eng, mode, out = sys.argv[1:4];"
        "sys.exit(3) if mode == 'fail' else pathlib.Path(out, 'p1.json').write_text('{\"engine\": \"%s\"}' % eng)"
    )
    calls = []

    def argv(input_path, out_dir, engine):
        calls.append(engine)
        return [sys.executable, "-c", code, engine, behaviour[engine], str(out_dir)]

    runner = SubprocessRunner(
        argv_factory=argv, timeout_s=10, collect=_collect, default_engine=default, fallback=fallback,
        cleanup=(lambda p, e: cleaned.append(e)) if cleaned is not None else None,
    )
    doc = tmp_path / "doc.png"
    doc.write_bytes(b"x")
    return runner, doc, calls


def test_fallback_runs_next_engine_when_first_fails_and_result_comes_from_it(tmp_path):
    runner, doc, calls = _engine_runner(tmp_path, {"a": "fail", "b": "ok"}, fallback=("b",))
    assert runner(doc) == [{"engine": "b"}]
    assert calls == ["a", "b"]


def test_fallback_not_used_when_first_engine_succeeds(tmp_path):
    runner, doc, calls = _engine_runner(tmp_path, {"a": "ok", "b": "ok"}, fallback=("b",))
    assert runner(doc) == [{"engine": "a"}]
    assert calls == ["a"]


def test_all_engines_failing_raises_with_every_attempt_in_message(tmp_path):
    runner, doc, calls = _engine_runner(tmp_path, {"a": "fail", "b": "fail"}, fallback=("b",))
    with pytest.raises(RuntimeError) as e:
        runner(doc)
    assert calls == ["a", "b"]
    assert "a:" in str(e.value) and "b:" in str(e.value)


def test_empty_fallback_keeps_original_error_message(tmp_path):
    runner, doc, _ = _engine_runner(tmp_path, {"a": "fail"})
    with pytest.raises(RuntimeError, match=r"^child exit 3"):
        runner(doc)


def test_cleanup_runs_for_each_engine_tried_and_engine_is_not_retried(tmp_path):
    cleaned = []
    runner, doc, calls = _engine_runner(tmp_path, {"a": "fail", "b": "ok"}, fallback=("a", "b"), cleaned=cleaned)
    assert runner(doc) == [{"engine": "b"}]
    assert calls == ["a", "b"] and cleaned == ["a", "b"]


def test_explicit_engine_argument_is_the_first_attempt_then_configured_fallback(tmp_path):
    runner, doc, calls = _engine_runner(tmp_path, {"a": "ok", "b": "fail", "c": "ok"}, fallback=("c",))
    assert runner(doc, "b") == [{"engine": "c"}]
    assert calls == ["b", "c"]


def test_make_cli_runner_reads_engine_fallback_from_config_and_rejects_unknown_engine():
    from fin_extractor.api.runner import make_cli_runner

    cfg = {"api": {"timeout_s": 5, "engine_fallback": ["typhoon", "paddle"]}}
    assert make_cli_runner(cfg).fallback == ("typhoon", "paddle")
    assert make_cli_runner({"api": {"timeout_s": 5}}).fallback == ()
    with pytest.raises(ValueError, match="engine"):
        make_cli_runner({"api": {"timeout_s": 5, "engine_fallback": ["nope"]}})


def test_duplicate_engines_in_fallback_list_are_tried_once(tmp_path):
    runner, doc, calls = _engine_runner(tmp_path, {"a": "fail", "b": "fail"}, fallback=("b", "b"))
    with pytest.raises(RuntimeError):
        runner(doc)
    assert calls == ["a", "b"]


def test_timeout_on_first_engine_triggers_fallback(tmp_path):
    code = (
        "import sys, time, pathlib;"
        "eng, out = sys.argv[1:3];"
        "time.sleep(60) if eng == 'a' else pathlib.Path(out, 'p1.json').write_text('{\"engine\": \"b\"}')"
    )
    runner = SubprocessRunner(
        argv_factory=lambda i, out_dir, engine: [sys.executable, "-c", code, engine, str(out_dir)],
        timeout_s=1, collect=_collect, default_engine="a", fallback=("b",),
    )
    doc = tmp_path / "doc.png"
    doc.write_bytes(b"x")
    assert runner(doc) == [{"engine": "b"}]
