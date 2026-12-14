import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # ให้ import app ได้โดยไม่ต้องติดตั้งแพ็กเกจ

from app import create_app  # noqa: E402
from app.repo import MemoryRepo, now_iso  # noqa: E402

FIX = Path(__file__).parent / "fixtures"


def load_fixture(name):
    data = json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))
    return data if isinstance(data, list) else [data]


@pytest.fixture
def app(tmp_path):
    return create_app({"UPLOAD_DIR": str(tmp_path / "up"), "SECRET_KEY": "t", "MONGO_URI": "", "REDIS_URL": ""},
                      repo=MemoryRepo())


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seed(app):
    """สร้างเอกสารสถานะ done จาก fixture แล้วคืน id"""
    def _seed(name, doc_id=None, status="done"):
        doc_id = doc_id or f"doc-{name}"
        app.repo.create_document({"id": doc_id, "filename": f"{name}.jpg", "upload_path": "", "status": status,
                                  "error": None, "created_at": now_iso(),
                                  "results": load_fixture(name) if status == "done" else [], "approved": False})
        return doc_id
    return _seed
