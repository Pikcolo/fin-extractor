"""async + webhook: POST /api/v1/ocr/tasks (202) ส่งผลกลับที่ callback_url เมื่องานจบ ทดสอบผ่าน HTTP เท่านั้น
(ตัวส่ง HTTP ออกจริงถูกฉีดเป็นตัวปลอมที่จดการเรียก: ไม่มีเครือข่าย ไม่มี OCR)."""

import hashlib
import hmac
import json
import time

from fastapi.testclient import TestClient

from fin_extractor.api.app import create_app
from fin_extractor.api.store import TaskStore

TASKS = "/api/v1/ocr/tasks"
SECRET = "test-secret"
HOOK = "https://accounting.local/hooks/ocr"
_VALID = {"source_file": "doc.png", "engine": "paddle+rules", "data": {}, "status": "ready"}
_FILES = {"file": ("doc.png", b"fake-image-bytes", "image/png")}


class Recorder:
    """ตัวส่ง webhook ปลอม: จดการเรียก (url, body, headers) และโยน error ได้ตามสั่ง"""

    def __init__(self, error=None):
        self.calls, self.error, self.status_seen = [], error, []

    def __call__(self, url, body, headers):
        self.calls.append((url, body, headers))
        if self.error:
            raise self.error


def _app(runner=None, allowed=("accounting.local",), secret=SECRET, sender=None, **kw):
    runner = runner or (lambda path, engine: [dict(_VALID)])
    store = TaskStore(runner=runner)
    sender = sender if sender is not None else Recorder()
    app = create_app(store=store, webhook_allowed_hosts=allowed, webhook_secret=secret, webhook_sender=sender, **kw)
    return TestClient(app), store, sender


def _wait(predicate, what="เงื่อนไข"):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        v = predicate()
        if v:
            return v
        time.sleep(0.01)
    raise AssertionError(f"หมดเวลารอ {what}")


def _post(client, **data):
    return client.post(TASKS, files=_FILES, data=data)


def _task(client, task_id):
    return client.get(f"{TASKS}/{task_id}").json()


def test_post_tasks_returns_202_immediately_and_polling_reaches_done():
    client, _store, _sender = _app()
    resp = _post(client)
    assert resp.status_code == 202
    task_id = resp.json()["task_id"]
    body = _wait(lambda: (b := _task(client, task_id))["status"] == "done" and b, "done")
    assert body["results"][0]["engine"] == "paddle+rules"
    assert "webhook" not in body          # ไม่ได้ขอ webhook


def test_extract_endpoint_still_waits_and_returns_200():
    store = TaskStore(runner=lambda path, engine: [dict(_VALID)])
    client = TestClient(create_app(store=store, always_wait=True))
    resp = client.post("/api/v1/ocr/extract", files=_FILES)
    assert resp.status_code == 200 and resp.json()["status"] == "done"


def test_no_webhook_requested_means_no_call():
    client, _store, sender = _app()
    task_id = _post(client).json()["task_id"]
    _wait(lambda: _task(client, task_id)["status"] == "done")
    assert sender.calls == []


def test_callback_host_not_in_allowlist_is_rejected_and_no_task_is_created():
    client, store, sender = _app()
    resp = _post(client, callback_url="https://evil.example/hook")
    assert resp.status_code == 422 and store.tasks == {} and sender.calls == []


def test_empty_allowlist_disables_webhooks():
    client, store, _ = _app(allowed=())
    assert _post(client, callback_url=HOOK).status_code == 422 and store.tasks == {}


def test_only_http_and_https_and_no_embedded_credentials():
    client, store, _ = _app()
    for url in ("ftp://accounting.local/x", "file:///etc/passwd", "//accounting.local/x", "https://user:pw@accounting.local/x", "not a url"):
        assert _post(client, callback_url=url).status_code == 422, url
    assert store.tasks == {}


def test_host_match_ignores_case_and_port():
    client, _store, _ = _app()
    assert _post(client, callback_url="http://Accounting.LOCAL:8080/hook").status_code == 202


def test_webhook_requested_without_a_secret_is_rejected():
    client, store, _ = _app(secret=None)
    assert _post(client, callback_url=HOOK).status_code == 422 and store.tasks == {}
    client, store, _ = _app(secret="")
    assert _post(client, callback_url=HOOK).status_code == 422


def test_done_task_is_posted_once_with_the_same_body_as_get_and_a_valid_signature():
    client, _store, sender = _app()
    task_id = _post(client, callback_url=HOOK).json()["task_id"]
    _wait(lambda: len(sender.calls) == 1, "webhook")
    url, body, headers = sender.calls[0]
    assert url == HOOK
    sent = json.loads(body)
    assert sent["task_id"] == task_id and sent["status"] == "done" and sent["results"][0]["source_file"] == "doc.png"
    polled = _task(client, task_id)
    assert {k: v for k, v in sent.items() if k != "webhook"} == {k: v for k, v in polled.items() if k != "webhook"}  # body เดียวกับ GET (ยกเว้นผลการส่งที่เพิ่งเกิดหลังส่ง)
    expected = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    assert headers["X-Signature"] == expected and headers["Content-Type"] == "application/json"
    time.sleep(0.1)
    assert len(sender.calls) == 1          # ส่งครั้งเดียว ไม่ลองซ้ำ


def test_tampered_body_does_not_match_the_signature():
    client, _store, sender = _app()
    _post(client, callback_url=HOOK)
    _wait(lambda: sender.calls, "webhook")
    _url, body, headers = sender.calls[0]
    forged = hmac.new(b"wrong-secret", body, hashlib.sha256).hexdigest()
    assert headers["X-Signature"] != "sha256=" + forged


def test_failed_task_is_also_sent_with_its_error():
    def runner(path, engine):
        raise RuntimeError("boom")

    client, _store, sender = _app(runner=runner)
    _post(client, callback_url=HOOK)
    _wait(lambda: sender.calls, "webhook")
    sent = json.loads(sender.calls[0][1])
    assert sent["status"] == "failed" and sent["error"] == "boom"


def test_task_is_already_done_when_the_webhook_fires():
    seen = []

    class Probe(Recorder):
        def __call__(self, url, body, headers):
            seen.append(store.tasks[json.loads(body)["task_id"]]["status"])
            super().__call__(url, body, headers)

    client, store, _ = _app(sender=Probe())
    _post(client, callback_url=HOOK)
    _wait(lambda: seen, "webhook")
    assert seen == ["done"]                # ผู้รับ GET ซ้ำตอนถูกเรียกแล้วเห็นผลครบ


def test_successful_delivery_is_recorded_on_the_task():
    client, _store, sender = _app()
    task_id = _post(client, callback_url=HOOK).json()["task_id"]
    assert _wait(lambda: _task(client, task_id).get("webhook"), "บันทึกผลส่ง")["status"] == "sent"


def test_sender_error_does_not_change_task_status_and_is_recorded():
    client, _store, sender = _app(sender=Recorder(error=ConnectionError("refused")))
    task_id = _post(client, callback_url=HOOK).json()["task_id"]
    hook = _wait(lambda: _task(client, task_id).get("webhook"), "บันทึกผลส่ง")
    assert hook["status"] == "failed" and "refused" in hook["error"]
    body = _task(client, task_id)
    assert body["status"] == "done" and body["results"]      # งานยังสำเร็จ ผู้เรียกโพลต่อได้
    assert len(sender.calls) == 1                            # ไม่ลองซ้ำ


def test_upload_validation_matches_extract():
    client, store, _ = _app()
    assert client.post(TASKS, files={"file": ("notes.txt", b"x", "text/plain")}).status_code == 422
    assert client.post(TASKS, files={"file": ("e.png", b"", "image/png")}).status_code == 422
    assert store.tasks == {}


# --- service จริง (create_cli_app) อ่านค่าจาก config / env ------------------------------------------

def _cli_client(monkeypatch, tmp_path, allowed=None, secret=None):
    import sys

    from fin_extractor.api.app import create_cli_app
    from fin_extractor.config import load_config

    cfg = load_config()
    cfg["paths"] = {**cfg.get("paths", {}), "data_dir": str(tmp_path / "data")}
    if allowed is not None:
        cfg["api"]["webhook"] = {"allowed_hosts": allowed}
    if secret is None:
        monkeypatch.delenv("WEBHOOK_SECRET", raising=False)
    else:
        monkeypatch.setenv("WEBHOOK_SECRET", secret)
    return TestClient(create_cli_app(cfg, base_argv=[sys.executable, "-c", "pass"]))


def test_default_config_has_webhooks_disabled(monkeypatch, tmp_path):
    client = _cli_client(monkeypatch, tmp_path, secret="s")
    resp = client.post(TASKS, files=_FILES, data={"callback_url": HOOK})
    assert resp.status_code == 422 and "allowed_hosts" in resp.json()["detail"]


def test_allowed_host_in_config_but_no_secret_env_is_rejected(monkeypatch, tmp_path):
    client = _cli_client(monkeypatch, tmp_path, allowed=["accounting.local"], secret=None)
    resp = client.post(TASKS, files=_FILES, data={"callback_url": HOOK})
    assert resp.status_code == 422 and "WEBHOOK_SECRET" in resp.json()["detail"]
