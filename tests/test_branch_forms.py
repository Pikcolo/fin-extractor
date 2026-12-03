"""รูปแบบ "สำนักงานใหญ่/สาขา" ตามประกาศอธิบดีกรมสรรพากร ฉบับที่ 39 ข้อ 8 (rd.go.th/3400): สำนักงานใหญ่ = คำเต็ม/คำย่อ สนญ HO HQ,
สาขา = "สาขาที่ .." / "Branch No. .." / เลข 5 หลัก ค่าที่เก็บ = "สำนักงานใหญ่" หรือเลขสาขา 5 หลัก (เหมือน schema ``Party.branch``)."""

import pytest

from fin_extractor.extraction.rule_extractor import extract_fields


def vendor_branch(*lines: str) -> str | None:
    return extract_fields(["บริษัท เอ จำกัด", *lines]).vendor.branch


@pytest.mark.parametrize("line", [
    "เลขประจำตัวผู้เสียภาษี 0105549019026 (สำนักงานใหญ่)",
    "Tax ID 0105549019026 (Head Office)",
    "เลขประจำตัวผู้เสียภาษี 0105549019026 สนญ.",
    "Tax ID 0105549019026 (HO)",
    "Tax ID 0105549019026 (H.O.)",
    "Tax ID 0105549019026 HQ",
])
def test_head_office_forms(line):
    assert vendor_branch(line) == "สำนักงานใหญ่"


@pytest.mark.parametrize("line", [
    "เลขประจำตัวผู้เสียภาษี 0105549019026 สาขาที่ 00012",
    "Tax ID 0105549019026 Branch No. 00012",
    "Tax ID 0105549019026 Branch 00012",
    "เลขประจำตัวผู้เสียภาษี 0105549019026 สาขา 00012",
])
def test_branch_number_forms(line):
    assert vendor_branch(line) == "00012"


@pytest.mark.parametrize("line", [
    "ส่งที่ HOUSE No. 5",  # HO ต้องเป็นคำเดี่ยว
    "Mr. Ho Chi",  # คำย่อจับเฉพาะตัวพิมพ์ใหญ่
    "โอนเงิน ธ.กสิกรไทย (สาขา) [0313277739]",  # สาขาของธนาคาร ไม่มีเลข 5 หลักตามหลัง
    "( ) เช็คธนาคาร สาขา เลขที่ ลงวันที่",
    "สาขา 1234",  # ต้อง 5 หลักพอดี
])
def test_not_a_branch(line):
    assert vendor_branch(line) is None


def test_issuing_branch_label_keeps_its_own_rule_and_does_not_leak_to_buyer():
    lines = ["บริษัท เอ จำกัด", "สาขาที่ออกใบกำกับภาษี : สาขาที่ 00054", "ชื่อลูกค้า : บริษัท บี จำกัด"]
    data = extract_fields(lines)
    assert data.vendor.branch == "00054"
    assert data.buyer.branch is None
    after_customer = ["บริษัท เอ จำกัด", "ชื่อลูกค้า : บริษัท บี จำกัด", "สาขาที่ออกใบกำกับภาษี : สาขาที่ 00054"]
    data = extract_fields(after_customer)
    assert data.buyer.branch is None  # ป้ายนี้พูดถึงผู้ขายเสมอ แม้อยู่หลังชื่อลูกค้า
    assert data.vendor.branch == "00054"


def test_buyer_branch_number_goes_to_buyer():
    data = extract_fields(["บริษัท เอ จำกัด", "ชื่อลูกค้า : บริษัท บี จำกัด สาขาที่ 00007"])
    assert data.buyer.branch == "00007"
    assert data.vendor.branch is None
