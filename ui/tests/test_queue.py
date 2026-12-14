import os

import fakeredis
import httpx

from app import api_client, create_app, queueing
from app.repo import MemoryRepo, now_iso
from conftest import load_fixture


def _doc(repo, path):
    repo.create_document({"id": "d1", "filename": "a.jpg", "upload_path": path, "status": "queued", "error": None,
                          "created_at": now_iso(), "results": [], "approved": False})


def test_rq_sync_done_and_upload_deleted(tmp_path, monkeypatch):
    up = tmp_path / "a.jpg"
    up.write_bytes(b"x")
    body = {"task_id": "t", "status": "done", "results": load_fixture("green_receipt")}
    monkeypatch.setattr(api_client, "extract", lambda *a, **k: body)
    app = create_app({"UPLOAD_DIR": str(tmp_path), "QUEUE_SYNC": True}, repo=MemoryRepo(),
                     redis_conn=fakeredis.FakeRedis())
    _doc(app.repo, str(up))
    app.dispatcher.enqueue("d1")  # RQ is_async=False -> รันทันที
    d = app.repo.get_document("d1")
    assert d["status"] == "done" and len(d["results"]) == 1
    assert not up.exists()  # ลบไฟล์ต้นฉบับหลังเสร็จ


def test_backend_failed_keeps_file_and_error(tmp_path, monkeypatch):
    up = tmp_path / "a.jpg"
    up.write_bytes(b"x")
    monkeypatch.setattr(api_client, "extract", lambda *a, **k: {"status": "failed", "error": "ocr พัง"})
    repo = MemoryRepo()
    _doc(repo, str(up))
    queueing.run_job(repo, {"API_URL": "http://x", "API_TIMEOUT_S": 1}, "d1")
    d = repo.get_document("d1")
    assert d["status"] == "failed" and d["error"] == "ocr พัง" and up.exists()


def test_api_error_and_unexpected_exception_never_raise(tmp_path, monkeypatch):
    repo = MemoryRepo()
    _doc(repo, str(tmp_path / "missing.jpg"))  # ไฟล์ไม่มี -> FileNotFoundError ภายใน
    queueing.run_job(repo, {"API_URL": "http://x", "API_TIMEOUT_S": 1}, "d1")
    d = repo.get_document("d1")
    assert d["status"] == "failed" and d["error"]

    def boom(*a, **k):
        raise api_client.ApiError("ใช้เวลานานเกิน")
    monkeypatch.setattr(api_client, "extract", boom)
    queueing.run_job(repo, {"API_URL": "http://x", "API_TIMEOUT_S": 1}, "d1")
    assert repo.get_document("d1")["error"] == "ใช้เวลานานเกิน"


def test_run_job_real_client_with_mock_transport(tmp_path):
    up = tmp_path / "a.jpg"
    up.write_bytes(b"x")
    repo = MemoryRepo()
    _doc(repo, str(up))
    t = httpx.MockTransport(lambda r: httpx.Response(200, json={"status": "done", "results": [{"page": 1}]}))
    queueing.run_job(repo, {"API_URL": "http://x", "API_TIMEOUT_S": 1}, "d1", transport=t)
    assert repo.get_document("d1")["status"] == "done"
    assert os.path.exists(up) is False
