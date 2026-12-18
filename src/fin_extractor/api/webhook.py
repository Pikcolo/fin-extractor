"""Webhook: แจ้งผลงานกลับไปที่ ``callback_url`` เมื่องาน done/failed.

กัน SSRF: โฮสต์ต้องอยู่ใน allowlist (ว่าง = ปิด webhook) รับเฉพาะ http/https ไม่มีชื่อผู้ใช้/รหัสผ่านใน URL
เซ็น body ด้วย HMAC-SHA256 (header ``X-Signature: sha256=<hex>``) ผู้รับตรวจว่ามาจาก service นี้จริง ความลับมาจาก env ``WEBHOOK_SECRET``
ส่งครั้งเดียว ไม่ลองซ้ำ (ไม่มีตัวเลข retry ให้เดา) ผู้เรียก GET /tasks/{id} ซ้ำได้เสมอ
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Collection
from urllib.parse import urlsplit


def validate_callback_url(url: str, allowed_hosts: Collection[str]) -> str:
    """คืน URL ที่ผ่านด่าน ไม่ผ่าน = ValueError (ข้อความไว้ตอบ 422)."""
    if not allowed_hosts:
        raise ValueError("service ไม่ได้เปิดใช้ webhook (api.webhook.allowed_hosts ว่าง)")
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        raise ValueError("callback_url ไม่ใช่ URL ที่ถูกต้อง") from None
    if parts.scheme not in ("http", "https") or not host:
        raise ValueError("callback_url ต้องเป็น http หรือ https ที่ระบุโฮสต์")
    if parts.username is not None or parts.password is not None:
        raise ValueError("callback_url ห้ามมีชื่อผู้ใช้/รหัสผ่านใน URL")
    if host.lower() not in {h.lower() for h in allowed_hosts}:
        raise ValueError(f"โฮสต์ {host} ไม่อยู่ใน allowlist ของ webhook")
    return url


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(secret: str, body: bytes, header: str | None) -> bool:
    """ฝั่งผู้รับ: ``header`` (X-Signature) ตรงกับ HMAC ของ body ไหม (เทียบแบบ constant-time)."""
    if not header:
        return False
    return hmac.compare_digest(sign(secret, body).encode(), header.encode())  # เทียบเป็นไบต์: header ที่ไม่ใช่ ASCII ต้องไม่ทำให้ TypeError


def default_sender(timeout_s: float):
    """ตัวส่ง HTTP จริง (httpx ใน extra api) timeout ต้องระบุ ไม่มีค่าตั้งต้นให้เดา."""
    if timeout_s is None:
        raise ValueError("webhook: ต้องระบุ timeout_s")

    def send(url: str, body: bytes, headers: dict[str, str]) -> None:
        import httpx

        httpx.post(url, content=body, headers=headers, timeout=timeout_s, follow_redirects=False).raise_for_status()

    return send
