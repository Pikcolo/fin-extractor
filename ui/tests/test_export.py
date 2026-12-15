import io

import pytest

openpyxl = pytest.importorskip("openpyxl")

from app.export import XLSX_MIME, build_workbook  # noqa: E402
from test_routes import form_from  # noqa: E402


def entry(**values):
    return {"document_id": "d1", "page": 1, "filename": "a.jpg", "approved_by": "สมชาย",
            "approved_at": "2026-12-15T10:00:00+00:00", "values": values}


def load(entries):
    return openpyxl.load_workbook(io.BytesIO(build_workbook(entries)))


def test_header_sheet_one_row_per_entry_with_thai_headers():
    wb = load([entry(invoice_no="INV-1", **{"vendor.name": "ร้านก"}), entry(invoice_no="INV-2")])
    ws = wb["เอกสาร"]
    head = [c.value for c in ws[1]]
    assert head[:2] == ["ไฟล์", "หน้า"] and "เลขที่เอกสาร" in head and "ชื่อผู้ขาย" in head
    assert head[-2:] == ["อนุมัติโดย", "อนุมัติเมื่อ"]
    assert ws.max_row == 3
    assert ws.cell(2, head.index("เลขที่เอกสาร") + 1).value == "INV-1"


def test_columns_without_any_value_are_omitted():
    head = [c.value for c in load([entry(invoice_no="X")])["เอกสาร"][1]]
    assert "ส่วนลด" not in head


def test_money_numeric_but_tax_id_keeps_leading_zero_as_text():
    ws = load([entry(total_amount="1234.50", **{"vendor.tax_id": "0105536000001"})])["เอกสาร"]
    head = [c.value for c in ws[1]]
    total, tax = ws.cell(2, head.index("ยอดรวมสุทธิ") + 1), ws.cell(2, head.index("เลขประจำตัวผู้เสียภาษี (ผู้ขาย)") + 1)
    assert total.value == 1234.5 and total.number_format == "#,##0.00"
    assert tax.value == "0105536000001" and tax.data_type == "s"


def test_text_starting_with_formula_char_stays_text():
    ws = load([entry(**{"vendor.name": "=HYPERLINK(\"http://x\")"})])["เอกสาร"]
    c = ws.cell(2, [x.value for x in ws[1]].index("ชื่อผู้ขาย") + 1)
    assert c.data_type == "s" and c.value.startswith("=")


def test_items_sheet_one_row_per_item_in_order():
    e = entry(**{"items[0].description": "ก", "items[0].amount": "10.00", "items[1].description": "ข",
                 "items[1].quantity": "2", "items[1].amount": "5.50"})
    ws = load([e])["สินค้า"]
    assert [c.value for c in ws[1]][:4] == ["ไฟล์", "หน้า", "ลำดับ", "รายการ"]
    assert [ws.cell(r, 3).value for r in (2, 3)] == [1, 2]
    assert ws.cell(3, 4).value == "ข" and ws.cell(3, 5).value == 2 and ws.cell(3, 7).value == 5.5
    assert ws.cell(2, 5).value is None  # ไม่มีค่า = เซลล์ว่าง


def test_empty_ledger_still_valid_workbook():
    wb = load([])
    assert wb["เอกสาร"].max_row == 1 and wb["สินค้า"].max_row == 1


def test_route_exports_all_and_single_document(client, app, seed):
    did = seed("conflict")
    data = form_from(app, did, **{"f:0:vendor.tax_id": "3900300247092", "absent:0:invoice_no": "on"})
    assert client.post(f"/documents/{did}/approve", data=data).status_code == 302
    r = client.get("/ledger.xlsx")
    assert r.status_code == 200 and r.mimetype == XLSX_MIME and "attachment" in r.headers["Content-Disposition"]
    ws = openpyxl.load_workbook(io.BytesIO(r.data))["เอกสาร"]
    assert ws.max_row == 2
    one = client.get(f"/ledger/{did}/export.xlsx")
    assert one.status_code == 200 and one.mimetype == XLSX_MIME
    assert client.get("/ledger/nope/export.xlsx").status_code == 404


def test_export_links_on_ledger_pages(client, app, seed):
    did = seed("conflict")
    assert "/ledger.xlsx" in client.get("/ledger").get_data(as_text=True)
    client.post(f"/documents/{did}/approve", data=form_from(app, did, **{"absent:0:invoice_no": "on"}))
    assert f"/ledger/{did}/export.xlsx" in client.get(f"/ledger/{did}").get_data(as_text=True)
