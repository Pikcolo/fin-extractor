import io

import pytest

FIXTURES = ["green_receipt", "conflict", "old_no_decision", "withholding_50twi", "multipage"]


def form_from(app, doc_id, **over):
    """สร้างฟอร์มจากค่าเดิมของผลสกัด (เหมือนผู้ใช้ไม่แก้อะไร) แล้ว override"""
    from app import review as rv
    d = app.repo.get_document(doc_id)
    data = {"approved_by": "สมชาย"}
    for i, r in enumerate(d["results"]):
        for k, v in rv.flatten(r).items():
            data[f"f:{i}:{k}"] = v
    data.update(over)
    return data


def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_index_empty_and_pages(client):
    r = client.get("/")
    assert r.status_code == 200 and "ยังไม่มีเอกสาร" in r.get_data(as_text=True)
    for p in ("/ledger", "/stats"):
        assert client.get(p).status_code == 200


def test_upload_ok(client, app, monkeypatch):
    seen = []
    monkeypatch.setattr(app.dispatcher, "enqueue", seen.append)
    r = client.post("/upload", data={"file": (io.BytesIO(b"abc"), "a.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 302 and len(seen) == 1
    d = app.repo.get_document(seen[0])
    assert d["status"] == "queued" and d["filename"] == "a.jpg"
    assert client.get(f"/documents/{seen[0]}").status_code == 200  # progress page
    assert client.get(f"/documents/{seen[0]}/status").get_json()["status"] == "queued"


@pytest.mark.parametrize("name,data,msg", [
    ("none", None, "กรุณาเลือกไฟล์"),
    ("bad.exe", b"x", "ไม่รองรับ"),
    ("empty.jpg", b"", "ว่างเปล่า"),
])
def test_upload_invalid(client, app, name, data, msg):
    payload = {} if data is None else {"file": (io.BytesIO(data), name)}
    r = client.post("/upload", data=payload, content_type="multipart/form-data", follow_redirects=True)
    assert msg in r.get_data(as_text=True) and app.repo.list_documents() == []


def test_upload_too_large(tmp_path):
    from app import create_app
    from app.repo import MemoryRepo
    app = create_app({"UPLOAD_DIR": str(tmp_path), "MAX_UPLOAD_MB": 1}, repo=MemoryRepo())
    big = io.BytesIO(b"x" * (1024 * 1024 + 10))
    r = app.test_client().post("/upload", data={"file": (big, "a.jpg")}, content_type="multipart/form-data",
                               follow_redirects=True)
    assert "ใหญ่เกิน" in r.get_data(as_text=True)


def test_failed_doc_shows_error_and_retry(client, app, seed):
    did = seed("green_receipt", status="failed")
    app.repo.update_document(did, status="failed", error="ล้มเหลวเพราะทดสอบ")
    html = client.get(f"/documents/{did}").get_data(as_text=True)
    assert "ล้มเหลวเพราะทดสอบ" in html and "ลองใหม่" in html
    r = client.post(f"/documents/{did}/retry", follow_redirects=True)  # ไม่มีไฟล์ต้นฉบับ
    assert "อัปโหลดใหม่" in r.get_data(as_text=True)


def test_404(client):
    assert client.get("/documents/nope").status_code == 404
    assert client.get("/documents/nope/status").status_code == 404
    assert client.get("/ledger/nope").status_code == 404


@pytest.mark.parametrize("name", FIXTURES)
def test_review_renders(client, seed, name):
    did = seed(name)
    r = client.get(f"/documents/{did}")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "อนุมัติและบันทึกลงบัญชี" in html
    if name == "conflict":
        assert "ใช้ค่าที่แนะนำ" in html and "3900300247092" in html and "ต้องตรวจ" in html
    if name == "old_no_decision":
        assert "ไม่มีผล decision" in html
    if name == "withholding_50twi":
        assert "document_fields.total_paid" in html
    if name == "multipage":
        assert "หน้า 2" in html


def test_dashboard_attention_count(client, seed):
    seed("conflict")
    html = client.get("/").get_data(as_text=True)
    assert "text-red-600" in html and "conflict.jpg" in html


def test_approve_requires_user(client, app, seed):
    did = seed("green_receipt")
    data = form_from(app, did, approved_by="")
    r = client.post(f"/documents/{did}/approve", data=data)
    assert r.status_code == 400 and "ผู้อนุมัติ" in r.get_data(as_text=True)
    assert app.repo.list_ledger() == []


def test_approve_validation_errors(client, app, seed):
    did = seed("conflict")
    data = form_from(app, did, **{"f:0:vendor.tax_id": "123", "f:0:date": "5/10/2026", "f:0:total_amount": "abc",
                                  "f:0:invoice_no": ""})
    r = client.post(f"/documents/{did}/approve", data=data)
    html = r.get_data(as_text=True)
    assert r.status_code == 400
    assert "13 หลัก" in html and "YYYY-MM-DD" in html and "ต้องเป็นตัวเลข" in html
    assert "ยืนยันว่าไม่มีในเอกสาร" in html  # invoice_no missing ว่างไม่ได้ถ้าไม่ติ๊ก
    assert 'value="123"' in html  # ค่าที่กรอกไว้ไม่หาย
    assert app.repo.list_ledger() == [] and not app.repo.get_document(did)["approved"]


def test_approve_missing_field_with_absent_checkbox(client, app, seed):
    did = seed("conflict")
    r = client.post(f"/documents/{did}/approve", data=form_from(app, did, **{"absent:0:invoice_no": "on"}))
    assert r.status_code == 302


def test_approve_success_writes_ledger_and_edits(client, app, seed):
    did = seed("conflict")
    data = form_from(app, did, **{"f:0:vendor.tax_id": "3900300247092", "absent:0:invoice_no": "on",
                                  "f:0:items[2].description": "ใหม่", "f:0:items[2].amount": "5.00"})
    for c in ("description", "quantity", "unit_price", "amount"):
        data.pop(f"f:0:items[1].{c}")  # ลบแถว 1 ทั้งแถว
    r = client.post(f"/documents/{did}/approve", data=data)
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/ledger/{did}")
    assert app.repo.get_document(did)["approved"] is True

    (entry,) = app.repo.list_ledger()
    assert entry["values"]["vendor.tax_id"] == "3900300247092" and entry["approved_by"] == "สมชาย"
    assert "invoice_no" not in entry["values"] and entry["values"]["items[2].description"] == "ใหม่"

    edits = {e["key"]: e for e in app.repo.list_edits()}
    t = edits["vendor.tax_id"]
    assert t["edited"] is True and t["original_value"] == "3900300247091" and t["final_value"] == "3900300247092"
    assert t["confidence"] == "low" and t["review_level"] == "conflict" and t["needs_attention"] is True
    assert edits["vendor.name"]["edited"] is False and edits["vendor.name"]["needs_attention"] is False
    assert edits["items[1].amount"]["edited"] is True and edits["items[1].amount"]["final_value"] is None  # แถวที่ลบ
    assert edits["items[2].description"]["original_value"] is None and edits["items[2].description"]["edited"] is True
    assert all(e["user"] == "สมชาย" and e["document_id"] == did for e in edits.values())

    assert "3900300247092" in client.get(f"/ledger/{did}").get_data(as_text=True)
    assert "conflict.jpg" in client.get("/ledger").get_data(as_text=True)
    assert "ตามระดับความมั่นใจ" in client.get("/stats").get_data(as_text=True)


def test_double_approve_blocked(client, app, seed):
    did = seed("green_receipt")
    assert client.post(f"/documents/{did}/approve", data=form_from(app, did)).status_code == 302
    n_edits = len(app.repo.list_edits())
    r = client.post(f"/documents/{did}/approve", data=form_from(app, did, **{"f:0:invoice_no": "HACK"}),
                    follow_redirects=True)
    assert "อนุมัติไปแล้ว" in r.get_data(as_text=True)
    assert len(app.repo.list_ledger()) == 1 and len(app.repo.list_edits()) == n_edits
    assert "HACK" not in client.get(f"/ledger/{did}").get_data(as_text=True)


def test_approve_multipage_and_x_user_header(client, app, seed):
    did = seed("multipage")
    data = form_from(app, did, approved_by="")
    r = client.post(f"/documents/{did}/approve", data=data, headers={"X-User": "นักบัญชี"})
    assert r.status_code == 400  # หน้า 2 vendor.tax_id missing ว่าง ไม่ติ๊ก
    data["absent:1:vendor.tax_id"] = "on"
    assert client.post(f"/documents/{did}/approve", data=data, headers={"X-User": "นักบัญชี"}).status_code == 302
    assert [e["page"] for e in app.repo.ledger_for_document(did)] == [1, 2]
    assert app.repo.list_ledger()[0]["approved_by"] == "นักบัญชี"
