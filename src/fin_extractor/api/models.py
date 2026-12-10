"""โมเดล response ของ API (ให้ Swagger/OpenAPI แสดงโครงสร้าง)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_serializer

from fin_extractor.schema import ExtractionResult


class ExtractAccepted(BaseModel):
    task_id: str


class TaskStatus(BaseModel):
    task_id: str
    status: Literal["queued", "running", "done", "failed"]
    results: list[ExtractionResult] | None = None
    error: str | None = None

    @model_serializer(mode="wrap")
    def _drop_absent_top_level(self, handler):
        """results/error ที่ไม่มีค่าไม่ถูกส่ง (ตัดเฉพาะระดับบน ไม่ยุ่งกับ null ใน results)."""
        d = handler(self)
        for k in ("results", "error"):
            if d.get(k) is None:
                d.pop(k, None)
        return d
