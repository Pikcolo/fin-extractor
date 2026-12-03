"""เลขภาษีที่เห็นเฉพาะในตัวอ่านเสริม + ที่อยู่ผู้ซื้อในฟอร์มสองภาษา (ข้อความตัวอย่างแต่งขึ้น เลขสร้างจากสูตร checksum)."""

from fin_extractor.extraction import extract_fields, lines_with_chunks
from fin_extractor.extraction.rule_extractor import assign_addresses
from fin_extractor.sections.coverage import new_tax_ids, review_flags
from fin_extractor.validation.tax_id import is_valid_thai_tax_id


def make_id(first12: str) -> str:
    check = (11 - sum(int(d) * (13 - i) for i, d in enumerate(first12)) % 11) % 10
    return first12 + str(check)


VENDOR_ID = make_id("010000000001")
BUYER_ID = make_id("020000000002")
OTHER_ID = make_id("030000000003")


# ---------- ตัวอ่านเสริมเห็นเลขภาษีที่ตัวอ่านหลักไม่มี
def test_a_valid_id_only_the_second_reader_saw_is_reported():
    assert is_valid_thai_tax_id(BUYER_ID)
    assert new_tax_ids("นามลูกค้า บริษัท ก จำกัด", f"เลขประจำตัวผู้เสียภาษี :{BUYER_ID} Payment") == [BUYER_ID]
    spaced = " ".join(BUYER_ID)
    assert new_tax_ids("", f"TAX ID {spaced}") == [BUYER_ID]  # เลขที่ OCR คั่นทีละหลัก


def test_ids_the_main_reader_has_or_misread_by_one_digit_are_not_reported():
    assert new_tax_ids(f"เลข {BUYER_ID}", f"เลข {BUYER_ID}") == []
    wrong = BUYER_ID[:5] + ("9" if BUYER_ID[5] != "9" else "8") + BUYER_ID[6:]  # หนึ่งหลักเพี้ยน ไม่ผ่าน checksum
    assert new_tax_ids(f"เลข {BUYER_ID}", f"เลข {wrong}") == []
    # หลักที่ 3 มีน้ำหนัก 11 (หารด้วย 11 ลงตัว) อ่านเพี้ยนหลักนี้แล้วยังผ่าน checksum เสมอ: ต้องไม่นับเป็นเลขใหม่
    third = BUYER_ID[:2] + ("5" if BUYER_ID[2] != "5" else "6") + BUYER_ID[3:]
    assert is_valid_thai_tax_id(third) and new_tax_ids(f"เลข {BUYER_ID}", f"เลข {third}") == []


def test_a_valid_id_two_digits_away_is_a_different_id_not_a_misread():
    variants = [BUYER_ID[:i] + d + BUYER_ID[i + 1:j] + e + BUYER_ID[j + 1:] for i in range(12) for j in range(i + 1, 12)
                for d in "0123456789" for e in "0123456789" if d != BUYER_ID[i] and e != BUYER_ID[j]]
    two = next(v for v in variants if is_valid_thai_tax_id(v))  # ต่างสองหลักแต่ผ่าน checksum (ผ่านโดยบังเอิญได้ราว 10%)
    assert sum(x != y for x, y in zip(two, BUYER_ID)) == 2
    assert new_tax_ids(f"เลข {BUYER_ID}", f"เลข {two}") == [two]  # ตรวจได้เท่าที่ checksum รับรอง: ต่างสองหลักไม่กรอง


def test_an_id_that_fails_the_checksum_is_never_reported():
    bad = BUYER_ID[:12] + str((int(BUYER_ID[12]) + 1) % 10)
    assert not is_valid_thai_tax_id(bad) and new_tax_ids("", f"เลข {bad}") == []


def test_review_flags_carry_the_tax_ids_with_the_amounts_and_dates():
    f = review_flags("ยอดสุทธิ 100.00", f"ยอดสุทธิ 100.00 เลข {BUYER_ID}")
    assert f == {"money": [], "dates": [], "tax_ids": [BUYER_ID]}


# ---------- ท่อนข้อความเสริมนับฝั่งซื้อ/ขายใหม่จากคำในท่อนนั้น
def lines_of(raw: str) -> list[str]:
    return [ln for ln, _c in lines_with_chunks(raw)]


MAIN = f"""<!-- s00 strip_00 -->
บริษัท ผู้ขายตัวอย่าง จำกัด
เลขประจำตัวผู้เสียภาษี {VENDOR_ID}
<!-- s01 strip_01 -->
นามลูกค้า : บริษัท ผู้ซื้อตัวอย่าง จำกัด
"""


def test_a_supplement_that_names_the_customer_gives_its_id_to_the_buyer():
    raw = MAIN + f"""<!-- s01 strip_01 supplement openthai-text -->
รหัสลูกคา : 1
Customer Code
เลขประจำตัวผู้เสียภาษี :{BUYER_ID} Payment
"""
    d = extract_fields(lines_of(raw), raw)
    assert d.vendor.tax_id == VENDOR_ID and d.buyer.tax_id == BUYER_ID


def test_a_supplement_without_a_customer_word_does_not_hand_its_id_to_the_buyer():
    raw = MAIN + f"""<!-- s00 strip_00 supplement openthai-text -->
Suanluang Bangkok TAX ID {OTHER_ID}
"""
    d = extract_fields(lines_of(raw), raw)
    assert d.vendor.tax_id == VENDOR_ID and d.buyer.tax_id is None  # เดิมฝั่งซื้อค้างจากท้ายเอกสาร จึงได้เลขนี้ผิดฝั่ง


# ---------- ที่อยู่ผู้ซื้อ: ป้ายอังกฤษคั่นระหว่างชื่อกับที่อยู่
def test_address_is_attached_across_an_english_label_line():
    lines = ["นามลูกค้า : | บริษัท ผู้ซื้อตัวอย่าง จำกัด", "Customer name", "ที่อยู่ : | เลขที่ 12 ซอย 3 ถนนตัวอย่าง จังหวัด", "Address | ตัวอย่างเมือง 11111"]
    d = extract_fields(lines)
    d.buyer.name = "บริษัท ผู้ซื้อตัวอย่าง จำกัด"
    assign_addresses(lines, d)
    assert d.buyer.address == "เลขที่ 12 ซอย 3 ถนนตัวอย่าง จังหวัด\nตัวอย่างเมือง 11111"


def test_address_is_still_not_guessed_when_the_name_above_matches_no_party():
    lines = ["บริษัท อื่นตัวอย่าง จำกัด", "Customer name", "ที่อยู่ : | เลขที่ 12 ซอย 3"]
    d = extract_fields(lines)
    d.buyer.name = "บริษัท ผู้ซื้อตัวอย่าง จำกัด"
    assign_addresses(lines, d)
    assert d.buyer.address is None
