"""report: ตารางสรุปลงเล่ม = field accuracy (ใช้ groundtruth.summarize ไม่คำนวณซ้ำ) + CER + latency."""

from fin_extractor.evaluation import report

OUTCOMES = [{"vendor.name": "correct", "total_amount": "wrong"}, {"vendor.name": "correct", "date": "missed"}]
PAIRS = [("abc", "abd"), ("abcd", "abcd")]            # CER 1/3 และ 0 → เฉลี่ย 1/6 ≈ 0.1667
SECONDS = list(range(1, 101))


def test_report_states_every_measure_with_its_sample_size():
    md = report(OUTCOMES, PAIRS, SECONDS)
    assert "field accuracy" in md and "0.5" in md           # ถูก 2 จากช่องที่มีค่า 4
    assert "จำนวนไฟล์ 2" in md and "ถูก 2" in md and "ผิด 1" in md and "ไม่ได้ค่า 1" in md
    assert "CER" in md and "0.1667" in md and "n = 2" in md
    assert "p50" in md and "50" in md and "p95" in md and "95" in md and "n = 100" in md


def test_missing_measures_are_stated_not_faked():
    md = report([], [], [])
    assert "ไม่มีข้อมูล" in md
    assert "nan" not in md.lower() and "0.0" not in md


def test_report_never_prints_field_values():
    secret = "ใบกำกับสุดลับ 0105559117128"
    md = report(OUTCOMES, [(secret, secret)], [1.0])
    assert secret not in md and "0105559117128" not in md   # แสดงแต่จำนวน ไม่แสดงข้อความเฉลย/ผลอ่าน
