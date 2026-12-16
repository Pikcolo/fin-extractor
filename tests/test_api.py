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


def _pdf_bytes(pages: int) -> bytes:
    import io

    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument.new()
    for _ in range(pages):
        pdf.new_page(200, 200)
    buf = io.BytesIO()
    pdf.save(buf)
    return buf.getvalue()


def test_pdf_with_more_pages_than_the_limit_is_rejected_with_422():
    client = TestClient(create_app(max_pdf_pages=1))

    resp = client.post("/api/v1/ocr/extract", files={"file": ("two.pdf", _pdf_bytes(2), "application/pdf")})

    assert resp.status_code == 422
    assert "2 หน้า" in resp.json()["detail"]


def test_pdf_within_the_page_limit_is_accepted():
    client = TestClient(create_app(max_pdf_pages=1))

    resp = client.post("/api/v1/ocr/extract", files={"file": ("one.pdf", _pdf_bytes(1), "application/pdf")})

    assert resp.status_code == 202


def test_unreadable_pdf_is_rejected_with_422_when_a_page_limit_is_set():
    client = TestClient(create_app(max_pdf_pages=1))

    resp = client.post("/api/v1/ocr/extract", files={"file": ("bad.pdf", b"not a pdf", "application/pdf")})

    assert resp.status_code == 422


def test_pdf_page_limit_also_applies_to_the_async_tasks_endpoint():
    client = TestClient(create_app(max_pdf_pages=1))

    resp = client.post("/api/v1/ocr/tasks", files={"file": ("two.pdf", _pdf_bytes(2), "application/pdf")})

    assert resp.status_code == 422


def test_cli_app_reads_the_page_limit_from_config():
    from fin_extractor.api.app import create_cli_app
    from fin_extractor.config import load_config

    cfg = load_config()
    assert cfg["api"]["max_pages"] == 1
    client = TestClient(create_cli_app(cfg))

    resp = client.post("/api/v1/ocr/extract", files={"file": ("two.pdf", _pdf_bytes(2), "application/pdf")})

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
    runner = lambda path, engine: [dict(_VALID_RESULT)]  # noqa: E731
    client = TestClient(create_app(runner=runner))
    task_id = _submit(client)

    body = _wait_for(client, task_id, {"done", "failed"})

    assert body["status"] == "done"
    assert body["results"][0]["status"] == "ready"
    assert body["results"][0]["engine"] == "paddle+rules"
    assert body["results"][0]["source_file"] == "doc.png"


def test_task_fails_without_traceback_when_runner_raises():
    def runner(path, engine):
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
        argv_factory=lambda input_path, out_dir, engine: [sys.executable, "-c", code, str(out_dir)],
        timeout_s=0.5,
        collect=lambda out_dir, engine: [],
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
    store = TaskStore(runner=lambda path, engine: [dict(_VALID_RESULT)], root=tmp_path, ttl_seconds=60, clock=clock)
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

    def runner(path, engine):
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


def test_cli_app_post_returns_final_body_with_results_from_fake_cli_output(tmp_path):
    code = (
        "import json, pathlib, sys;"
        "d = pathlib.Path(sys.argv[1]);"
        f"out = pathlib.Path({str(tmp_path / 'data')!r}, '05_extract', d.name, sys.argv[3], 'regions-luma', 'rules');"
        "out.mkdir(parents=True);"
        "(out / 'doc_p1.json').write_text(json.dumps({'source_file': 'doc.png', 'engine': 'openthai+rules', 'data': {}, 'status': 'ready'}))"
    )
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 10, "ttl_seconds": 1800}, "paths": {"data_dir": str(tmp_path / "data")}}
    client = TestClient(create_cli_app(cfg, base_argv=[sys.executable, "-c", code]))

    resp = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    body = resp.json()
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

    def ok_runner(path, engine):
        assert release.wait(timeout=10)
        return [dict(_VALID_RESULT)]

    client = TestClient(create_app(runner=ok_runner))
    task_id = _submit(client)
    queued_or_running = client.get(TASKS + task_id).json()
    assert queued_or_running["status"] in {"queued", "running"}
    assert set(queued_or_running) == {"task_id", "status"}
    release.set()
    done = _wait_for(client, task_id, {"done"})
    assert set(done) == {"task_id", "status", "results", "duration_s"}  # duration_s มีเมื่องานจบเท่านั้น (tests/test_api_duration.py)
    assert done["results"][0]["source_file"] == "doc.png"
    assert done["results"][0]["engine"] == "paddle+rules"
    assert done["results"][0]["status"] == "ready"

    def bad_runner(path, engine):
        raise RuntimeError("boom")

    client2 = TestClient(create_app(runner=bad_runner))
    failed = _wait_for(client2, _submit(client2), {"failed"})
    assert set(failed) == {"task_id", "status", "error", "duration_s"}


def test_done_result_serializes_money_as_string_and_keeps_null_fields_as_null():
    result = {"source_file": "doc.png", "engine": "paddle+rules", "status": "ready", "data": {"total_amount": "47.56"}}
    client = TestClient(create_app(runner=lambda path, engine: [dict(result)]))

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

    assert at_limit.status_code == 200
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
    store = TaskStore(runner=lambda path, engine: [dict(_VALID_RESULT)], root=tmp_path, ttl_seconds=60, clock=clock)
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
        posted = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})
        assert posted.status_code == 200 and posted.json()["status"] == "done"
        task_id = posted.json()["task_id"]
        assert client.get(TASKS + task_id).status_code == 200

        clock.now += 61

        assert _wait_until(lambda: client.get(TASKS + task_id).status_code == 404)


def test_store_startup_removes_leftovers_from_earlier_runs_in_default_root(tmp_path, monkeypatch):
    monkeypatch.setattr("fin_extractor.api.store.DEFAULT_ROOT", tmp_path)
    stale = tmp_path / ("a" * 32)
    stale.mkdir()
    (stale / "doc.png").write_bytes(b"x")
    (tmp_path / "stray.txt").write_bytes(b"x")

    TaskStore()

    assert list(tmp_path.iterdir()) == []


def test_store_never_wipes_an_explicitly_passed_root(tmp_path):
    keep = tmp_path / "precious.txt"
    keep.write_bytes(b"x")

    TaskStore(root=tmp_path)

    assert keep.read_bytes() == b"x"


def test_cli_app_creation_sweeps_orphan_task_datasets_but_keeps_named_datasets(tmp_path):
    orphan = tmp_path / "data" / "04_ocr" / ("b" * 32) / "openthai"
    named = tmp_path / "data" / "04_ocr" / "finance_doc_scan"
    orphan.mkdir(parents=True)
    named.mkdir(parents=True)
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 10, "ttl_seconds": 1800}, "paths": {"data_dir": str(tmp_path / "data")}}

    create_cli_app(cfg, base_argv=[sys.executable, "-c", "pass"])

    assert not orphan.parent.exists()
    assert named.exists()


def test_cli_app_loads_config_from_config_path(tmp_path):
    conf = tmp_path / "my.yaml"
    conf.write_text(f"api:\n  max_upload_mb: 1\npaths:\n  data_dir: {str(tmp_path / 'data')!r}\n", encoding="utf-8")
    client = TestClient(create_cli_app(config_path=str(conf), base_argv=[sys.executable, "-c", "pass"]))

    at_limit = client.post(URL, files={"file": ("doc.png", b"x" * 1024 * 1024, "image/png")})
    over = client.post(URL, files={"file": ("doc.png", b"x" * (1024 * 1024 + 1), "image/png")})

    assert at_limit.status_code == 200
    assert over.status_code == 413


def test_cli_app_passes_config_path_to_the_child_command(tmp_path):
    conf = tmp_path / "my.yaml"
    conf.write_text(f"paths:\n  data_dir: {str(tmp_path / 'data')!r}\n", encoding="utf-8")
    seen = tmp_path / "argv.txt"
    code = f"import sys, pathlib; pathlib.Path({str(seen)!r}).write_text(repr(sys.argv[1:]))"
    client = TestClient(create_cli_app(config_path=str(conf), base_argv=[sys.executable, "-c", code]))

    resp = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    assert repr(["--config", str(conf)]).strip("[]") in seen.read_text()


def test_many_threads_submitting_and_polling_while_sweeper_runs_lose_no_task(tmp_path):
    clock = _FakeClock()

    def runner(path, engine):
        if path.name.startswith("bad"):
            raise RuntimeError("boom " + path.name)
        return [{**_VALID_RESULT, "source_file": path.name, "engine": engine}]

    store = TaskStore(runner=runner, root=tmp_path, ttl_seconds=60, clock=clock)
    app = create_app(store=store)
    stop = threading.Event()
    sweeper = threading.Thread(target=lambda: [store.expire() for _ in iter(lambda: stop.wait(0.001), True)], daemon=True)
    sweeper.start()
    submitters, per_thread = 8, 12
    errors: list[BaseException] = []
    submitted: dict[str, tuple[str, str]] = {}  # task_id -> (filename, engine)

    def worker(n: int) -> None:
        try:
            client = TestClient(app)
            for i in range(per_thread):
                name = f"{'bad' if i % 4 == 0 else 'ok'}_{n}_{i}.png"
                engine = "openthai"
                resp = client.post(URL, files={"file": (name, _png_bytes(), "image/png")})
                assert resp.status_code == 202
                task_id = resp.json()["task_id"]
                submitted[task_id] = (name, engine)
                for _ in range(2):  # โพลระหว่างรอ: ต้องไม่ 404/ไม่ error และ body ต้องสอดคล้องกับ status
                    body = client.get(TASKS + task_id).json()
                    assert body["status"] in {"queued", "running", "done", "failed"}
                    assert ("results" in body) == (body["status"] == "done")
                    assert ("error" in body) == (body["status"] == "failed")
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(submitters)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(submitted) == submitters * per_thread
    client = TestClient(app)
    for task_id, (name, engine) in submitted.items():
        body = _wait_for(client, task_id, {"done", "failed"}, timeout_s=30)
        if name.startswith("bad"):
            assert body["status"] == "failed" and body["error"] == "boom " + name
        else:
            assert body["status"] == "done"
            assert [(r["source_file"], r["engine"]) for r in body["results"]] == [(name, engine)]

    clock.now += 61
    assert _wait_until(lambda: all(client.get(TASKS + t).status_code == 404 for t in submitted), timeout_s=30)
    stop.set()
    sweeper.join()
    assert list(tmp_path.iterdir()) == []


def test_extract_without_engine_uses_the_apps_default_engine():
    seen = []

    def runner(path, engine):
        seen.append(engine)
        return [dict(_VALID_RESULT)]

    client = TestClient(create_app(runner=runner, default_engine="typhoon"))
    resp = client.post("/api/v1/ocr/extract", files={"file": ("doc.png", _png_bytes(), "image/png")})
    task_id = resp.json()["task_id"]
    deadline = time.monotonic() + 5
    while client.get(f"/api/v1/ocr/tasks/{task_id}").json()["status"] not in ("done", "failed") and time.monotonic() < deadline:
        time.sleep(0.01)

    assert seen == ["typhoon"]


def test_cli_app_default_engine_comes_from_create_cli_app_argument(tmp_path):
    code = (
        "import json, pathlib, sys;"
        "d = pathlib.Path(sys.argv[1]);"
        f"out = pathlib.Path({str(tmp_path / 'data')!r}, '05_extract', d.name, sys.argv[3], 'regions-luma', 'rules');"
        "out.mkdir(parents=True);"
        "(out / 'doc_p1.json').write_text(json.dumps({'source_file': 'doc.png', 'engine': sys.argv[3], 'data': {}, 'status': 'ready'}))"
    )
    cfg = {"api": {"timeout_s": 120, "max_upload_mb": 10, "ttl_seconds": 1800}, "paths": {"data_dir": str(tmp_path / "data")}}
    client = TestClient(create_cli_app(cfg, engine="typhoon", base_argv=[sys.executable, "-c", code]))

    resp = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "done"
    assert body["results"][0]["engine"] == "typhoon"


def test_extract_form_offers_only_the_file_field():
    client = TestClient(create_app())

    schema = client.get("/openapi.json").json()["components"]["schemas"]["Body_extract_api_v1_ocr_extract_post"]

    assert set(schema["properties"]) == {"file"}


def test_default_config_makes_the_cli_app_run_the_hybrid_extractor(tmp_path):
    import copy

    from fin_extractor.config import load_config

    cfg = copy.deepcopy(load_config())
    cfg["paths"]["data_dir"] = str(tmp_path / "data")
    code = (
        "import json, pathlib, sys;"
        "d = pathlib.Path(sys.argv[1]);"
        f"out = pathlib.Path({str(tmp_path / 'data')!r}, '05_extract', d.name, sys.argv[3], 'regions-luma', 'hybrid');"
        "out.mkdir(parents=True);"
        "(out / 'doc_p1.json').write_text(json.dumps({'source_file': 'doc.png', 'engine': ' '.join(sys.argv[2:]).split(' ', 1)[1], 'data': {}, 'status': 'ready'}))"
    )
    client = TestClient(create_cli_app(cfg, base_argv=[sys.executable, "-c", code]))

    resp = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "done"
    assert body["results"][0]["engine"] == "openthai --llm hybrid"


def test_extract_wait_true_returns_the_finished_task_in_the_same_response():
    runner = lambda path, engine: [dict(_VALID_RESULT)]  # noqa: E731
    client = TestClient(create_app(runner=runner))

    resp = client.post(URL + "?wait=true", files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "done"
    assert isinstance(body["task_id"], str) and body["task_id"]
    assert body["results"][0]["status"] == "ready"
    assert body["results"][0]["engine"] == "paddle+rules"
    assert body["results"][0]["source_file"] == "doc.png"


def test_extract_wait_true_returns_failed_task_with_200_and_no_traceback_when_runner_raises():
    def runner(path, engine):
        raise RuntimeError("OCR engine crashed")

    client = TestClient(create_app(runner=runner))

    resp = client.post(URL + "?wait=true", files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "failed"
    assert "OCR engine crashed" in body["error"]
    assert "Traceback" not in resp.text


def test_waiting_extract_does_not_block_other_requests_and_returns_done_after_release():
    started, release = threading.Event(), threading.Event()

    def runner(path, engine):
        started.set()
        release.wait(5.0)
        return [dict(_VALID_RESULT)]

    store = TaskStore(runner=runner)
    posted: dict = {}
    seen: dict = {}

    with TestClient(create_app(store=store)) as client:  # with = ทุก request ใช้ event loop เดียวกัน
        first_id = _submit(client)  # งานแรกค้างอยู่ใน runner
        assert started.wait(5.0)

        def post_waiting():
            posted["resp"] = client.post(URL + "?wait=true", files={"file": ("doc.png", _png_bytes(), "image/png")})

        def probe():
            seen["health"] = client.get("/health").status_code
            seen["task"] = client.get(TASKS + first_id).json()["status"]

        poster = threading.Thread(target=post_waiting)
        prober = threading.Thread(target=probe)
        try:
            poster.start()
            deadline = time.monotonic() + 5.0
            while len(store.tasks) < 2 and time.monotonic() < deadline:  # รอจน POST ที่รออยู่ส่งงานที่สองเข้า store
                time.sleep(0.01)
            prober.start()
            prober.join(2.0)
            assert not prober.is_alive(), "request อื่นค้าง: handler ที่รออยู่บล็อก event loop"
        finally:
            release.set()
            poster.join(5.0)
            prober.join(5.0)

    assert seen == {"health": 200, "task": "running"}
    assert posted["resp"].status_code == 200
    assert posted["resp"].json()["status"] == "done"


def test_extract_without_wait_or_with_wait_false_still_returns_202_and_only_task_id():
    client = TestClient(create_app())
    files = {"file": ("doc.png", _png_bytes(), "image/png")}

    plain = client.post(URL, files=files)
    explicit = client.post(URL + "?wait=false", files=files)

    assert plain.status_code == 202 and list(plain.json()) == ["task_id"]
    assert explicit.status_code == 202 and list(explicit.json()) == ["task_id"]


def test_extract_wait_true_still_rejects_bad_type_with_422_and_oversize_with_413():
    client = TestClient(create_app(max_upload_bytes=10))

    bad_type = client.post(URL + "?wait=true", files={"file": ("notes.txt", b"hello", "text/plain")})
    too_big = client.post(URL + "?wait=true", files={"file": ("doc.png", b"x" * 11, "image/png")})

    assert bad_type.status_code == 422
    assert too_big.status_code == 413


def test_openapi_extract_route_declares_wait_as_boolean_query_param_default_false():
    spec = TestClient(create_app()).get("/openapi.json").json()

    params = spec["paths"]["/api/v1/ocr/extract"]["post"]["parameters"]

    wait = next(p for p in params if p["name"] == "wait")
    assert wait["in"] == "query"
    assert wait["schema"]["type"] == "boolean"
    assert wait["schema"]["default"] is False


def test_openapi_extract_route_documents_200_task_status_for_wait_true():
    spec = TestClient(create_app()).get("/openapi.json").json()

    responses = spec["paths"]["/api/v1/ocr/extract"]["post"]["responses"]

    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/TaskStatus"


def test_always_wait_app_returns_finished_task_at_post_without_any_query_param():
    runner = lambda path, engine: [dict(_VALID_RESULT)]  # noqa: E731
    client = TestClient(create_app(runner=runner, always_wait=True))

    resp = client.post(URL, files={"file": ("doc.png", _png_bytes(), "image/png")})

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "done"
    assert body["results"][0]["status"] == "ready"
    assert body["results"][0]["engine"] == "paddle+rules"
    assert body["results"][0]["source_file"] == "doc.png"


def test_always_wait_openapi_extract_route_has_no_wait_param_and_documents_only_200():
    spec = TestClient(create_app(always_wait=True)).get("/openapi.json").json()

    op = spec["paths"]["/api/v1/ocr/extract"]["post"]

    assert [p["name"] for p in op.get("parameters", [])] == []
    assert set(op["responses"]) == {"200", "422"}
    assert op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/TaskStatus"


def test_always_wait_app_returns_200_failed_when_runner_raises_and_keeps_validation():
    def runner(path, engine):
        raise RuntimeError("OCR engine crashed")

    client = TestClient(create_app(runner=runner, always_wait=True, max_upload_bytes=10))

    failed = client.post(URL, files={"file": ("doc.png", b"x" * 10, "image/png")})
    bad_type = client.post(URL, files={"file": ("notes.txt", b"hello", "text/plain")})
    too_big = client.post(URL, files={"file": ("doc.png", b"x" * 11, "image/png")})

    assert failed.status_code == 200
    assert failed.json()["status"] == "failed"
    assert "OCR engine crashed" in failed.json()["error"]
    assert bad_type.status_code == 422
    assert too_big.status_code == 413
