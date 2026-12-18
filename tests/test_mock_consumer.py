"""ตัวรับ webhook จำลอง: ตรวจลายเซ็น + body แล้วคืนรายการที่ต้องตรวจ (ไม่เปิดพอร์ต ทดสอบที่ฟังก์ชัน)"""

import importlib.util
import json
from pathlib import Path

from fin_extractor.api.webhook import sign, verify_signature

SECRET = "s3cret"
_spec = importlib.util.spec_from_file_location("mock_consumer", Path(__file__).parents[1] / "scripts" / "demo" / "mock_consumer.py")
mock_consumer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mock_consumer)


def _body(needs=("total_amount",)):
    page = {"source_file": "d.png", "page": 1, "engine": "paddle+rules", "data": {}, "status": "check",
            "decision": {"mode": "shadow", "status": "check", "needs_review": list(needs),
                         "fields": {k: {"confidence": "low", "status": "needs_review", "reason": "r"} for k in needs}}}
    return json.dumps({"task_id": "t1", "status": "done", "results": [page]}).encode()


def test_verify_signature_accepts_sign_output_and_rejects_tampering():
    body = b'{"a":1}'
    good = sign(SECRET, body)
    assert verify_signature(SECRET, body, good)
    assert not verify_signature(SECRET, body + b" ", good)
    assert not verify_signature("other", body, good)
    assert not verify_signature(SECRET, body, None)
    assert not verify_signature(SECRET, body, "sha256=")
    assert not verify_signature(SECRET, body, good.removeprefix("sha256="))
    assert verify_signature(SECRET, body, "sha256=é") is False  # header ไม่ใช่ ASCII ต้องปฏิเสธ ไม่ใช่ TypeError


def test_handle_delivery_rejects_bad_signature():
    body = _body()
    status, result = mock_consumer.handle_delivery(SECRET, body, {"X-Signature": "sha256=00"})
    assert status == 401 and result == {}


def test_handle_delivery_returns_fields_to_review_when_signed():
    body = _body(("total_amount", "vendor.tax_id"))
    status, result = mock_consumer.handle_delivery(SECRET, body, {"X-Signature": sign(SECRET, body)})
    assert status == 200
    assert result == {"task_id": "t1", "review": [{"page": 1, "fields": ["total_amount", "vendor.tax_id"]}]}


def test_handle_delivery_rejects_signed_body_that_is_not_a_task_status():
    body = b'{"nope": true}'
    status, _ = mock_consumer.handle_delivery(SECRET, body, {"X-Signature": sign(SECRET, body)})
    assert status == 422
