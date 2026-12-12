"""เทสต์ HTTP ของ service ผ่าน TestClient เท่านั้น."""

import sys
import threading
import time

import cv2
import psutil
import numpy as np
from fastapi.testclient import TestClient

from fin_extractor.api.app import create_app, create_cli_app
from fin_extractor.api.runner import SubprocessRunner
from fin_extractor.api.store import TaskStore


def _png_bytes() -> bytes:
    img = np.full((8, 8, 3), 255, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_health_returns_ok_status():
    client = TestClient(create_app())

    resp = client.get("/health")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_extract_png_upload_returns_202_with_task_id():
    client = TestClient(create_app())

    resp = client.post("/api/v1/ocr/extract", files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 202
    task_id = resp.json()["task_id"]
    assert isinstance(task_id, str) and task_id


def test_extract_rejects_unsupported_extension_with_422():
    client = TestClient(create_app())

    resp = client.post("/api/v1/ocr/extract", files={"file": ("notes.txt", b"hello", "text/plain")})

    assert resp.status_code == 422


def test_extract_rejects_empty_file_with_422():
    client = TestClient(create_app())

    resp = client.post("/api/v1/ocr/extract", files={"file": ("empty.png", b"", "image/png")})

    assert resp.status_code == 422


def test_get_task_returns_queued_status_for_submitted_task():
    client = TestClient(create_app())
    post = client.post("/api/v1/ocr/extract", files={"file": ("doc.png", _png_bytes(), "image/png")})
    task_id = post.json()["task_id"]

    resp = client.get(f"/api/v1/ocr/tasks/{task_id}")

    assert resp.status_code == 200
    assert resp.json()["status"] == "queued"


def test_get_unknown_task_returns_404():
    client = TestClient(create_app())

    resp = client.get("/api/v1/ocr/tasks/does-not-exist")

    assert resp.status_code == 404


URL = "/api/v1/ocr/extract"
TASKS = "/api/v1/ocr/tasks/"


def _submit(client) -> str:
    resp = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})
    assert resp.status_code == 202
    return resp.json()["task_id"]


def _wait_for(client, task_id, statuses, timeout_s=5.0):
    """โพลผ่าน HTTP จน status อยู่ใน statuses หรือหมดเวลา (ไม่ sleep ตายตัว)."""
    deadline = time.monotonic() + timeout_s
    body = None
    while time.monotonic() < deadline:
        body = client.get(TASKS + task_id).json()
        if body["status"] in statuses:
            return body
        time.sleep(0.01)
    raise AssertionError(f"หมดเวลารอ {statuses}; ล่าสุด={body}")


_VALID_RESULT = {"source_file": "doc.png", "engine": "paddle+rules", "data": {}, "status": "ready"}


def test_task_becomes_done_with_runner_results():
    runner = lambda path: [dict(_VALID_RESULT)]  # noqa: E731
    client = TestClient(create_app(runner=runner))
    task_id = _submit(client)

    body = _wait_for(client, task_id, {"done", "failed"})

    assert body["status"] == "done"
    assert body["results"][0]["status"] == "ready"
    assert body["results"][0]["engine"] == "paddle+rules"
    assert body["results"][0]["source_file"] == "doc.png"


def test_task_fails_without_traceback_when_runner_raises():
    def runner(path):
        raise RuntimeError("OCR engine crashed")

    client = TestClient(create_app(runner=runner))
    task_id = _submit(client)

    body = _wait_for(client, task_id, {"done", "failed"})

    assert body["status"] == "failed"
    assert "OCR engine crashed" in body["error"]
    assert "Traceback" not in resp_text(body)


def resp_text(body) -> str:
    return str(body)


def test_task_fails_and_child_is_killed_when_subprocess_exceeds_timeout(tmp_path):
    code = "import os, sys, time, pathlib; pathlib.Path(sys.argv[1], 'pid.txt').write_text(str(os.getpid())); time.sleep(60)"
    runner = SubprocessRunner(
        argv_factory=lambda input_path, out_dir: [sys.executable, "-c", code, str(out_dir)],
        timeout_s=0.5,
        collect=lambda out_dir: [],
    )
    client = TestClient(create_app(store=TaskStore(runner=runner, root=tmp_path)))
    task_id = _submit(client)

    body = _wait_for(client, task_id, {"done", "failed"})

    assert body["status"] == "failed"
    assert "timed out" in body["error"]
    pid = int((tmp_path / task_id / "out" / "pid.txt").read_text())
    assert not psutil.pid_exists(pid)


class _FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_expire_removes_finished_task_and_its_temp_dir_after_ttl(tmp_path):
    clock = _FakeClock()
    store = TaskStore(runner=lambda path: [dict(_VALID_RESULT)], root=tmp_path, ttl_seconds=60, clock=clock)
    client = TestClient(create_app(store=store))
    task_id = _submit(client)
    _wait_for(client, task_id, {"done"})
    assert (tmp_path / task_id).exists()

    clock.now += 61
    store.expire()

    assert client.get(TASKS + task_id).status_code == 404
    assert not (tmp_path / task_id).exists()


def test_second_task_stays_queued_until_first_finishes():
    release = threading.Event()
    started = threading.Event()

    def runner(path):
        started.set()
        assert release.wait(timeout=10)
        return [dict(_VALID_RESULT)]

    client = TestClient(create_app(runner=runner))
    first = _submit(client)
    second = _submit(client)
    _wait_for(client, first, {"running"})
    assert started.is_set()

    assert client.get(TASKS + second).json()["status"] == "queued"

    release.set()
    _wait_for(client, first, {"done"})
    assert _wait_for(client, second, {"done"})["status"] == "done"


def test_cli_app_post_then_poll_returns_results_from_fake_cli_output(tmp_path):
    code = (
        "import json, pathlib, sys;"
        "d = pathlib.Path(sys.argv[1]);"
        f"out = pathlib.Path({str(tmp_path / 'data')!r}, '05_extract', d.name, sys.argv[3], 'regions-luma', 'rules');"
        "out.mkdir(parents=True);"
        "(out / 'doc_p1.json').write_text(json.dumps({'source_file': 'doc.png', 'engine': 'openthai+rules', 'data': {}, 'status': 'ready'}))"
    )
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 10, "ttl_seconds": 1800}, "paths": {"data_dir": str(tmp_path / "data")}}
    client = TestClient(create_cli_app(cfg, base_argv=[sys.executable, "-c", code]))
    task_id = _submit(client)

    body = _wait_for(client, task_id, {"done", "failed"})

    assert body["status"] == "done"
    assert body["results"][0]["engine"] == "openthai+rules"
    assert body["results"][0]["source_file"] == "doc.png"


def test_openapi_declares_extraction_result_and_task_status_response_schema():
    client = TestClient(create_app())

    spec = client.get("/openapi.json").json()

    schemas = spec["components"]["schemas"]
    assert "ExtractionResult" in schemas
    ref = spec["paths"]["/api/v1/ocr/tasks/{task_id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    assert "results" in schemas[ref.split("/")[-1]]["properties"]


def test_task_body_keys_are_exactly_those_present_per_status():
    release = threading.Event()

    def ok_runner(path):
        assert release.wait(timeout=10)
        return [dict(_VALID_RESULT)]

    client = TestClient(create_app(runner=ok_runner))
    task_id = _submit(client)
    queued_or_running = client.get(TASKS + task_id).json()
    assert queued_or_running["status"] in {"queued", "running"}
    assert set(queued_or_running) == {"task_id", "status"}
    release.set()
    done = _wait_for(client, task_id, {"done"})
    assert set(done) == {"task_id", "status", "results"}
    assert done["results"][0]["source_file"] == "doc.png"
    assert done["results"][0]["engine"] == "paddle+rules"
    assert done["results"][0]["status"] == "ready"

    def bad_runner(path):
        raise RuntimeError("boom")

    client2 = TestClient(create_app(runner=bad_runner))
    failed = _wait_for(client2, _submit(client2), {"failed"})
    assert set(failed) == {"task_id", "status", "error"}


def test_done_result_serializes_money_as_string_and_keeps_null_fields_as_null():
    result = {"source_file": "doc.png", "engine": "paddle+rules", "status": "ready", "data": {"total_amount": "47.56"}}
    client = TestClient(create_app(runner=lambda path: [dict(result)]))

    body = _wait_for(client, _submit(client), {"done"})

    data = body["results"][0]["data"]
    assert data["total_amount"] == "47.56"
    assert "vat_amount" in data and data["vat_amount"] is None
    assert data["vendor"]["tax_id"] is None


def test_upload_over_limit_gets_413_and_creates_no_task(tmp_path):
    store = TaskStore(root=tmp_path)
    client = TestClient(create_app(store=store, max_upload_bytes=10))

    resp = client.post(URL, files={"file": ("doc.png", b"x" * 11, "image/png")})

    assert resp.status_code == 413
    assert client.get(TASKS + "0" * 32).status_code == 404
    assert list(tmp_path.iterdir()) == []


def test_upload_exactly_at_limit_is_accepted():
    client = TestClient(create_app(max_upload_bytes=10))

    resp = client.post(URL, files={"file": ("doc.png", b"x" * 10, "image/png")})

    assert resp.status_code == 202


def test_cli_app_takes_upload_limit_from_config_in_megabytes(tmp_path):
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 1, "ttl_seconds": 1800}, "paths": {"data_dir": str(tmp_path / "data")}}
    client = TestClient(create_cli_app(cfg, base_argv=[sys.executable, "-c", "pass"]))

    at_limit = client.post(URL, files={"file": ("doc.png", b"x" * 1024 * 1024, "image/png")})
    over = client.post(URL, files={"file": ("doc.png", b"x" * (1024 * 1024 + 1), "image/png")})

    assert at_limit.status_code == 202
    assert over.status_code == 413


def _wait_until(predicate, timeout_s=5.0):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_background_sweeper_removes_expired_task_and_dir_without_manual_expire(tmp_path):
    clock = _FakeClock()
    store = TaskStore(runner=lambda path: [dict(_VALID_RESULT)], root=tmp_path, ttl_seconds=60, clock=clock)
    with TestClient(create_app(store=store, sweep_interval_s=0.01)) as client:
        task_id = _submit(client)
        _wait_for(client, task_id, {"done"})
        assert (tmp_path / task_id).exists()

        clock.now += 61

        assert _wait_until(lambda: client.get(TASKS + task_id).status_code == 404)
        assert _wait_until(lambda: not (tmp_path / task_id).exists())


def test_cli_app_expires_finished_task_after_ttl_from_config(tmp_path):
    code = (
        "import json, pathlib, sys;"
        "d = pathlib.Path(sys.argv[1]);"
        f"out = pathlib.Path({str(tmp_path / 'data')!r}, '05_extract', d.name, sys.argv[3], 'regions-luma', 'rules');"
        "out.mkdir(parents=True);"
        "(out / 'doc_p1.json').write_text(json.dumps({'source_file': 'doc.png', 'engine': 'openthai+rules', 'data': {}, 'status': 'ready'}))"
    )
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 10, "ttl_seconds": 60}, "paths": {"data_dir": str(tmp_path / "data")}}
    clock = _FakeClock()
    app = create_cli_app(cfg, base_argv=[sys.executable, "-c", code], clock=clock, sweep_interval_s=0.01)
    with TestClient(app) as client:
        task_id = _submit(client)
        _wait_for(client, task_id, {"done"})

        clock.now += 61

        assert _wait_until(lambda: client.get(TASKS + task_id).status_code == 404)


def test_store_startup_removes_leftovers_from_earlier_runs(tmp_path):
    stale = tmp_path / ("a" * 32)
    stale.mkdir()
    (stale / "doc.png").write_bytes(b"x")
    (tmp_path / "stray.txt").write_bytes(b"x")

    TaskStore(root=tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_cli_app_creation_sweeps_orphan_task_datasets_but_keeps_named_datasets(tmp_path):
    orphan = tmp_path / "data" / "04_ocr" / ("b" * 32) / "openthai"
    named = tmp_path / "data" / "04_ocr" / "finance_doc_scan"
    orphan.mkdir(parents=True)
    named.mkdir(parents=True)
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 10, "ttl_seconds": 1800}, "paths": {"data_dir": str(tmp_path / "data")}}

    create_cli_app(cfg, base_argv=[sys.executable, "-c", "pass"])

    assert not orphan.parent.exists()
    assert named.exists()
