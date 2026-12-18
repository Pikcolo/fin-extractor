"""ตัวรับ webhook จำลองของระบบบัญชีเดิม: ตรวจลายเซ็น + รูปแบบ body แล้วพิมพ์ฟิลด์ที่ต้องตรวจ

    WEBHOOK_SECRET=... python scripts/demo/mock_consumer.py --port 9000
แล้วใส่ ``localhost`` ใน ``api.webhook.allowed_hosts`` และส่ง ``callback_url=http://localhost:9000/`` ตอน POST /api/v1/ocr/tasks
ไม่เก็บอะไรลงดิสก์ ไม่ส่งการแก้กลับ (ที่เก็บการแก้ของนักบัญชีคือ ``edits`` ของ ui/)
"""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from pydantic import ValidationError

from fin_extractor.api.models import TaskStatus
from fin_extractor.api.review_queue import build_review_queue
from fin_extractor.api.webhook import verify_signature


def handle_delivery(secret: str, body: bytes, headers) -> tuple[int, dict]:
    """(HTTP status, ผล) · 401 ลายเซ็นไม่ตรง · 422 ลายเซ็นถูกแต่ body ไม่ใช่ TaskStatus."""
    if not verify_signature(secret, body, headers.get("X-Signature")):
        return 401, {}
    try:
        task = TaskStatus.model_validate_json(body)
    except ValidationError:
        return 422, {}
    pages = build_review_queue({task.task_id: {"status": task.status, "results": [r.model_dump(mode="json") for r in task.results or []]}})
    return 200, {"task_id": task.task_id, "review": [{"page": p["page"], "fields": [f["key"] for f in p["fields"]]} for p in pages]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, required=True)
    secret = os.environ.get("WEBHOOK_SECRET")
    if not secret:
        raise SystemExit("ต้องตั้ง env WEBHOOK_SECRET (ตัวเดียวกับของ service)")
    port = ap.parse_args().port

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # ชื่อตามที่ http.server กำหนด
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            status, result = handle_delivery(secret, body, self.headers)
            print(status, json.dumps(result, ensure_ascii=False), flush=True)
            self.send_response(status)
            self.end_headers()

    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
