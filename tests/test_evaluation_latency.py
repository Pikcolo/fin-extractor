"""latency_summary: percentile แบบ nearest-rank (ค่าอันดับที่ ceil(p/100 * n) ของข้อมูลเรียงน้อย→มาก) ค่าคาดคำนวณมือ."""

import pytest

from fin_extractor.evaluation import latency_summary


def test_one_to_hundred_seconds():
    s = latency_summary(range(1, 101))
    assert s == {"n": 100, "mean": 50.5, "p50": 50, "p95": 95}


def test_order_of_input_does_not_matter():
    assert latency_summary([30, 10, 20]) == {"n": 3, "mean": 20, "p50": 20, "p95": 30}


def test_single_measurement():
    assert latency_summary([12.5]) == {"n": 1, "mean": 12.5, "p50": 12.5, "p95": 12.5}


def test_no_measurements_reports_none_not_zero():
    assert latency_summary([]) == {"n": 0, "mean": None, "p50": None, "p95": None}


def test_negative_duration_is_rejected():
    with pytest.raises(ValueError, match="ติดลบ"):
        latency_summary([1, -0.5])
