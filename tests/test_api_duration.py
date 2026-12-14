"""duration_s: เวลาที่งานใช้จริงตอนรัน (เริ่มรัน → จบ) ผ่าน HTTP เท่านั้น ไว้วัด latency ต่อเอกสาร (เฟส 5)."""

import threading
import time

from fastapi.testclient import TestClient

from fin_extractor.api.app import create_app
from fin_extractor.api.store import TaskStore

_VALID = {"source_file": "doc.png", "engine": "paddle+rules", "data": {}, "status": "ready"}
_FILES = {"file": ("doc.png", b"\x89PNG-not-decoded-by-fake-runner", "image/png")}


class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _wait(client, task_id, statuses):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        body = client.get(f"/api/v1/ocr/tasks/{task_id}").json()
        if body["status"] in statuses:
            return body
        time.sleep(0.01)
    raise AssertionError("หมดเวลารอ")


def _client(runner, clock):
    return TestClient(create_app(store=TaskStore(runner=runner, clock=clock)))


def test_done_task_reports_how_long_it_ran():
    clock = _Clock()

    def runner(path, engine):
        clock.now += 7.0
        return [dict(_VALID)]

    client = _client(runner, clock)
    task_id = client.post("/api/v1/ocr/extract", files=_FILES).json()["task_id"]
    assert _wait(client, task_id, {"done"})["duration_s"] == 7.0


def test_failed_task_also_reports_duration():
    clock = _Clock()

    def runner(path, engine):
        clock.now += 3.0
        raise RuntimeError("boom")

    client = _client(runner, clock)
    task_id = client.post("/api/v1/ocr/extract", files=_FILES).json()["task_id"]
    body = _wait(client, task_id, {"failed"})
    assert body["duration_s"] == 3.0 and body["error"] == "boom"


def test_running_task_has_no_duration_yet():
    clock, started, release = _Clock(), threading.Event(), threading.Event()

    def runner(path, engine):
        started.set()
        release.wait(5)
        return [dict(_VALID)]

    client = _client(runner, clock)
    task_id = client.post("/api/v1/ocr/extract", files=_FILES).json()["task_id"]
    assert started.wait(5)
    body = client.get(f"/api/v1/ocr/tasks/{task_id}").json()
    assert body["status"] == "running" and "duration_s" not in body
    release.set()
    assert "duration_s" in _wait(client, task_id, {"done"})


def test_time_spent_waiting_in_the_queue_is_not_counted():
    clock, started, release = _Clock(), threading.Event(), threading.Event()
    calls = []

    def runner(path, engine):
        calls.append(1)
        if len(calls) == 1:
            started.set()
            release.wait(5)
        else:
            clock.now += 2.0
        return [dict(_VALID)]

    client = _client(runner, clock)
    first = client.post("/api/v1/ocr/extract", files=_FILES).json()["task_id"]
    second = client.post("/api/v1/ocr/extract", files=_FILES).json()["task_id"]
    assert started.wait(5)
    clock.now += 100.0          # งานที่สองรอคิวอยู่ 100 วินาทีระหว่างที่งานแรกใช้ GPU
    release.set()
    assert _wait(client, second, {"done"})["duration_s"] == 2.0
    assert "duration_s" in _wait(client, first, {"done"})
