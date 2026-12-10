"""เทสต์ HTTP ของ service ผ่าน TestClient เท่านั้น."""

import cv2
import numpy as np
from fastapi.testclient import TestClient

from fin_extractor.api.app import create_app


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
