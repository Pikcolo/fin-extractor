"""ส่งออกบัญชีแยกประเภท (ledger) เป็น .xlsx — ล้วน ๆ ไม่แตะ Flask/DB

สองชีต: "เอกสาร" (หนึ่งแถวต่อหนึ่งหน้าที่อนุมัติ) และ "สินค้า" (หนึ่งแถวต่อรายการสินค้า)
ตัวเลขเงิน/จำนวนเป็นเลขจริงให้ Excel รวมได้ ส่วนเลขประจำตัวผู้เสียภาษี รหัส เลขที่เอกสาร เก็บเป็นข้อความ
(กันเลข 0 นำหน้าหาย) และข้อความที่ขึ้นต้นด้วย = + - @ ไม่ถูกตีเป็นสูตร
"""
import io
import re
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook

from . import review as rv

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_ITEM_NUMERIC = {"quantity", "unit_price", "amount"}
_MONEY_FMT = "#,##0.00"
_BASE_COLS = [k for _, keys in rv.SECTIONS for k in keys]


def _cell_value(ws, row: int, col: int, value, numeric: bool, fmt: str | None = None) -> None:
    if value in (None, ""):
        return
    c = ws.cell(row, col)
    if numeric:
        try:
            c.value = float(Decimal(str(value)))
            if fmt:
                c.number_format = fmt
            return
        except InvalidOperation:
            pass  # ไม่ใช่ตัวเลข (เช่น "-") เก็บเป็นข้อความตามที่อนุมัติ
    c.value = str(value)
    c.data_type = "s"


def _columns(entries: list[dict]) -> list[str]:
    seen = {k for e in entries for k in e["values"] if not rv._ITEM_RE.match(k)}
    return [k for k in _BASE_COLS if k in seen] + sorted(seen - set(_BASE_COLS))


def build_workbook(entries: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "เอกสาร"
    cols = _columns(entries)
    ws.append(["ไฟล์", "หน้า", *[rv._label(k) for k in cols], "อนุมัติโดย", "อนุมัติเมื่อ"])
    items = wb.create_sheet("สินค้า")
    items.append(["ไฟล์", "หน้า", "ลำดับ", *[label for _, label in rv.ITEM_COLS]])

    for e in entries:
        r = ws.max_row + 1
        ws.cell(r, 1, e["filename"])
        ws.cell(r, 2, e["page"])
        for j, k in enumerate(cols, start=3):
            _cell_value(ws, r, j, e["values"].get(k), k in rv.NUMERIC_KEYS,
                        _MONEY_FMT if k in rv.MONEY_KEYS else None)
        ws.cell(r, 3 + len(cols), e["approved_by"])
        ws.cell(r, 4 + len(cols), e["approved_at"][:19].replace("T", " "))

        rows: dict[int, dict] = {}
        for k, v in e["values"].items():
            m = rv._ITEM_RE.match(k)
            if m:
                rows.setdefault(int(m.group(1)), {})[m.group(2)] = v
        for idx in sorted(rows):
            ir = items.max_row + 1
            items.cell(ir, 1, e["filename"])
            items.cell(ir, 2, e["page"])
            items.cell(ir, 3, idx + 1)
            for j, (c, _) in enumerate(rv.ITEM_COLS, start=4):
                _cell_value(items, ir, j, rows[idx].get(c), c in _ITEM_NUMERIC,
                            _MONEY_FMT if c in {"unit_price", "amount"} else None)

    for sheet in (ws, items):
        sheet.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
