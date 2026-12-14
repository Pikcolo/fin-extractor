import mongomock
import pytest

from app.repo import MemoryRepo, MongoRepo


@pytest.fixture(params=["memory", "mongo"])
def repo(request):
    return MemoryRepo() if request.param == "memory" else MongoRepo(client=mongomock.MongoClient())


def doc(i, ts):
    return {"id": i, "filename": f"{i}.jpg", "upload_path": "", "status": "queued", "error": None,
            "created_at": ts, "results": [], "approved": False}


def test_documents_crud_and_order(repo):
    repo.create_document(doc("a", "2026-01-01T00:00:00"))
    repo.create_document(doc("b", "2026-01-02T00:00:00"))
    assert [d["id"] for d in repo.list_documents()] == ["b", "a"]
    repo.update_document("a", status="done", results=[{"x": 1}])
    got = repo.get_document("a")
    assert got["status"] == "done" and got["results"] == [{"x": 1}] and "_id" not in got
    assert repo.get_document("zzz") is None


def test_mark_approved_only_once(repo):
    repo.create_document(doc("a", "2026-01-01T00:00:00"))
    assert repo.mark_approved("a") is True
    assert repo.mark_approved("a") is False
    assert repo.mark_approved("missing") is False


def test_ledger_and_edits(repo):
    repo.add_ledger([{"document_id": "a", "page": 2, "values": {"k": "v"}, "approved_by": "u", "approved_at": "2026-01-01"},
                     {"document_id": "a", "page": 1, "values": {}, "approved_by": "u", "approved_at": "2026-01-01"},
                     {"document_id": "b", "page": 1, "values": {}, "approved_by": "u", "approved_at": "2026-01-02"}])
    assert [e["page"] for e in repo.ledger_for_document("a")] == [1, 2]
    assert len(repo.list_ledger()) == 3 and repo.list_ledger()[0]["document_id"] == "b"
    repo.add_edits([{"key": "k", "edited": True}])
    assert repo.list_edits() == [{"key": "k", "edited": True}]
    repo.add_edits([])
    repo.add_ledger([])
