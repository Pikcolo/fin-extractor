"""เรียก FastAPI backend (blocking ได้ถึง ~120 วินาที จึงเรียกจาก worker เท่านั้น)"""
import mimetypes

import httpx

EXTRACT_PATH = "/api/v1/ocr/extract"


class ApiError(Exception):
    """ข้อความเป็นภาษาไทยอ่านรู้เรื่อง เก็บลง documents.error ได้เลย"""


def extract(file_path: str, filename: str, api_url: str, timeout: float = 150,
            transport: httpx.BaseTransport | None = None) -> dict:
    ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    try:
        with open(file_path, "rb") as fh, httpx.Client(timeout=timeout, transport=transport) as client:
            resp = client.post(api_url.rstrip("/") + EXTRACT_PATH,
                               files={"file": (filename, fh, ctype)})
    except httpx.TimeoutException:
        raise ApiError(f"ระบบสกัดข้อมูลใช้เวลานานเกิน {timeout:g} วินาที") from None
    except httpx.HTTPError as e:
        raise ApiError(f"เชื่อมต่อระบบสกัดข้อมูลไม่ได้ ({type(e).__name__})") from None
    if resp.status_code >= 400:
        raise ApiError(f"ระบบสกัดข้อมูลตอบ HTTP {resp.status_code}")
    try:
        body = resp.json()
    except ValueError:
        raise ApiError("ระบบสกัดข้อมูลตอบกลับในรูปแบบที่อ่านไม่ได้") from None
    if not isinstance(body, dict) or "status" not in body:
        raise ApiError("ระบบสกัดข้อมูลตอบกลับไม่ครบถ้วน")
    return body
