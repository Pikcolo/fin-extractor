"""ที่เก็บงาน OCR ในหน่วยความจำ (ยังไม่มีการประมวลผลจริง)."""

from __future__ import annotations

import uuid
from typing import Any


class TaskStore:
    def __init__(self) -> None:
        self.tasks: dict[str, dict[str, Any]] = {}

    def submit(self, filename: str, content: bytes) -> str:
        task_id = uuid.uuid4().hex
        self.tasks[task_id] = {"status": "queued", "filename": filename, "content": content}
        return task_id

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.get(task_id)
