import httpx
import pytest

from app import api_client


@pytest.fixture
def f(tmp_path):
    p = tmp_path / "a.jpg"
    p.write_bytes(b"x")
    return str(p)


def call(f, handler):
    return api_client.extract(f, "a.jpg", "http://api:8000/", 5, transport=httpx.MockTransport(handler))


def test_done(f):
    def h(req):
        assert req.url.path == "/api/v1/ocr/extract" and "multipart" in req.headers["content-type"]
        return httpx.Response(200, json={"task_id": "t", "status": "done", "results": [{"page": 1}]})
    assert call(f, h)["results"] == [{"page": 1}]


def test_failed_body_returned(f):
    body = call(f, lambda r: httpx.Response(200, json={"task_id": "t", "status": "failed", "error": "boom"}))
    assert body["status"] == "failed" and body["error"] == "boom"


def test_timeout(f):
    def h(req):
        raise httpx.ReadTimeout("slow")
    with pytest.raises(api_client.ApiError, match="นานเกิน"):
        call(f, h)


def test_connect_error(f):
    def h(req):
        raise httpx.ConnectError("down")
    with pytest.raises(api_client.ApiError, match="เชื่อมต่อ"):
        call(f, h)


def test_http_5xx(f):
    with pytest.raises(api_client.ApiError, match="503"):
        call(f, lambda r: httpx.Response(503, text="x"))


def test_bad_body(f):
    with pytest.raises(api_client.ApiError):
        call(f, lambda r: httpx.Response(200, text="not json"))
    with pytest.raises(api_client.ApiError):
        call(f, lambda r: httpx.Response(200, json={"foo": 1}))
