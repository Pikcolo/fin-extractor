"""คิวรอตรวจ GET /api/v1/ocr/review-queue: ระบบภายนอกดึงรายการฟิลด์ที่ต้องให้คนดู ทดสอบผ่าน HTTP ด้วย runner ปลอม"""

from fastapi.testclient import TestClient

from fin_extractor.api.app import create_app
from fin_extractor.api.store import TaskStore

from api_helpers import FakeClock, wait_for_task

QUEUE = "/api/v1/ocr/review-queue"
_FILES = {"file": ("doc.png", b"fake-image-bytes", "image/png")}


def _page(decision=None, review=None, status="ready", source="doc.png", page=1):
    r = {"source_file": source, "page": page, "engine": "paddle+rules", "data": {}, "status": status}
    if decision is not None:
        r["decision"] = decision
    if review is not None:
        r["review"] = review
    return r


def _decision(needs, status="check"):
    fields = {k: {"confidence": "low", "status": "needs_review", "reason": f"เหตุผล {k}", **({"suggested_value": "107.00"} if k == "total_amount" else {})} for k in needs}
    return {"mode": "shadow", "document_confidence": "low", "status": status, "needs_review": list(needs), "fields": fields}


def _client(pages_per_task, **store_kw):
    """pages_per_task: list ของ list-of-pages ต่องาน (งานที่ n ใช้ชุดที่ n)"""
    it = iter(pages_per_task)
    store = TaskStore(runner=lambda path, engine: next(it), **store_kw)
    return TestClient(create_app(store=store)), store


def _run(client, n=1):
    ids = []
    for _ in range(n):
        tid = client.post("/api/v1/ocr/tasks", files=_FILES).json()["task_id"]
        wait_for_task(client, tid, ("done", "failed"))
        ids.append(tid)
    return ids


def test_queue_empty_when_nothing_needs_review_and_unfinished_or_failed_tasks_absent():
    def boom(path, engine):
        raise RuntimeError("ล้ม")

    client, _ = _client([[_page(decision=_decision([], status="ready"))]])
    _run(client)
    assert client.get(QUEUE).json() == {"items": []}

    store = TaskStore(runner=boom)
    c2 = TestClient(create_app(store=store))
    _run(c2)
    assert c2.get(QUEUE).json() == {"items": []}


def test_page_with_decision_needs_review_listed_with_reason_and_suggestion():
    client, _ = _client([[_page(decision=_decision(["total_amount", "vendor.tax_id"]), status="check")]])
    [tid] = _run(client)

    items = client.get(QUEUE).json()["items"]

    assert len(items) == 1
    it = items[0]
    assert (it["task_id"], it["page"], it["source_file"], it["status"], it["document_confidence"]) == (tid, 1, "doc.png", "check", "low")
    assert [f["key"] for f in it["fields"]] == ["total_amount", "vendor.tax_id"]
    assert it["fields"][0] == {"key": "total_amount", "confidence": "low", "reason": "เหตุผล total_amount", "suggested_value": "107.00"}
    assert "suggested_value" not in it["fields"][1]


def test_without_decision_falls_back_to_review_conflict_and_missing_only():
    review = {
        "vendor.tax_id": {"level": "conflict", "reasons": ["checksum ไม่ผ่าน"]},
        "buyer.name": {"level": "missing", "reasons": ["ไม่พบ"]},
        "subtotal": {"level": "unverified", "reasons": []},
        "total_amount": {"level": "verified", "reasons": []},
    }
    client, _ = _client([[_page(review=review, status="check")]])
    _run(client)

    [it] = client.get(QUEUE).json()["items"]

    assert [(f["key"], f["level"]) for f in it["fields"]] == [("vendor.tax_id", "conflict"), ("buyer.name", "missing")]
    assert "document_confidence" not in it


def test_order_follows_task_arrival_and_expired_tasks_leave_the_queue():
    clock = FakeClock()
    pages = [[_page(decision=_decision(["a"]), source="first.png")], [_page(decision=_decision(["b"]), source="second.png", page=2)]]
    client, store = _client(pages, ttl_seconds=10, clock=clock)
    _run(client, 2)

    assert [i["source_file"] for i in client.get(QUEUE).json()["items"]] == ["first.png", "second.png"]

    clock.now += 11
    store.expire()
    assert client.get(QUEUE).json() == {"items": []}
