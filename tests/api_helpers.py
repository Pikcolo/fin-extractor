"""ตัวช่วยร่วมของเทสต์ API (นาฬิกาปลอม + โพลรอผล) ไม่ sleep ตายตัว."""

import time

TASKS = "/api/v1/ocr/tasks/"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def poll_until(predicate, timeout_s=5.0):
    """เรียก predicate ซ้ำจนได้ค่าจริง (คืนค่านั้น) หรือหมดเวลา (คืน False)."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        v = predicate()
        if v:
            return v
        time.sleep(0.01)
    return False


def wait_for_task(client, task_id, statuses, timeout_s=5.0):
    """โพล GET tasks/{id} จน status อยู่ใน statuses หรือหมดเวลา."""
    last = {}

    def check():
        last.clear()
        last.update(client.get(TASKS + task_id).json())
        return last if last["status"] in statuses else None

    body = poll_until(check, timeout_s)
    if not body:
        raise AssertionError(f"หมดเวลารอ {statuses}; ล่าสุด={last}")
    return body
