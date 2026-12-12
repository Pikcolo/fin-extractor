"""เทสต์รันจริงปลายทาง (OCR/GPU จริง): เปิดเมื่อ FIN_API_INTEGRATION=1 และมี data/01_input/BITKUB-001.jpg เท่านั้น."""

import os
import time

import pytest
from fastapi.testclient import TestClient

from fin_extractor.api.app import create_cli_app
from fin_extractor.config import PROJECT_ROOT, load_config
from fin_extractor.paths import DataPaths

SAMPLE = PROJECT_ROOT / "data" / "01_input" / "BITKUB-001.jpg"
# เผื่อเวลาให้ worker เริ่มคิว + ลบโฟลเดอร์ + โพล: ตัวเลขนี้ไม่กระทบผลถ้า child ล้ม/เกิน timeout เพราะ child ถูกตัดที่ timeout_s อยู่แล้ว
MARGIN_S = 30

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(os.environ.get("FIN_API_INTEGRATION") != "1", reason="ตั้ง FIN_API_INTEGRATION=1 เพื่อรันของจริง"),
    pytest.mark.skipif(not SAMPLE.exists(), reason="ไม่มี data/01_input/BITKUB-001.jpg"),
]


def test_real_extraction_of_bitkub_sample_ends_ready_and_leaves_no_task_data():
    cfg = load_config()
    client = TestClient(create_cli_app(cfg))

    resp = client.post("/api/v1/ocr/extract", files={"file": (SAMPLE.name, SAMPLE.read_bytes(), "image/jpeg")})
    assert resp.status_code == 202
    task_id = resp.json()["task_id"]

    deadline = time.monotonic() + cfg["api"]["timeout_s"] + MARGIN_S
    body = client.get(f"/api/v1/ocr/tasks/{task_id}").json()
    while body["status"] not in {"done", "failed"} and time.monotonic() < deadline:
        time.sleep(1)
        body = client.get(f"/api/v1/ocr/tasks/{task_id}").json()

    assert body["status"] == "done", body
    assert body["results"][0]["status"] in {"ready", "check", "incomplete"}
    root = DataPaths(cfg).root
    for top in ("01_input", "02_preprocess", "03_sections", "04_ocr", "05_extract"):
        assert [p for p in (root / top).glob(f"{task_id}*")] == [], top
