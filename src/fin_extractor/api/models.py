"""โมเดล response ของ API (ให้ Swagger/OpenAPI แสดงโครงสร้าง)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_serializer

from fin_extractor.schema import ExtractionResult


class ExtractAccepted(BaseModel):
    task_id: str


class TaskStatus(BaseModel):
    task_id: str
    status: Literal["queued", "running", "done", "failed"]
    results: list[ExtractionResult] | None = None
    error: str | None = None
    webhook: dict[str, str] | None = Field(None, description="ผลการส่ง webhook (ถ้าขอ): status sent | failed (+ error) งานยังเป็น done/failed ตามผล OCR ไม่เกี่ยวกับ webhook")
    duration_s: float | None = Field(None, description="วินาทีที่งานใช้ตอนรันจริง (ไม่รวมรอคิว) มีเมื่องานจบ (done/failed)")

    @model_serializer(mode="wrap")
    def _drop_absent_top_level(self, handler):
        """results/error/duration_s ที่ไม่มีค่าไม่ถูกส่ง (ตัดเฉพาะระดับบน ไม่ยุ่งกับ null ใน results)."""
        d = handler(self)
        for k in ("results", "error", "duration_s", "webhook"):
            if d.get(k) is None:
                d.pop(k, None)
        return d


class ReviewField(BaseModel):
    key: str
    confidence: str | None = Field(None, description="ระดับจาก decision engine (มีเมื่อมีบล็อก decision)")
    level: str | None = Field(None, description="ระดับจาก review (conflict/missing) ใช้เมื่อไม่มีบล็อก decision")
    reason: str = ""
    suggested_value: str | None = None
    model_score: float | None = Field(None, description="คะแนน 0-1 จาก decision model ของฟิลด์นี้ (แสดงผลอย่างเดียว ยังไม่ calibrate ไม่ได้ใช้ตัดสินระดับ)")


class ModelHint(BaseModel):
    task: str
    key: str
    answer: str
    probability: float | None = Field(None, description="ความน่าจะเป็นของคำตอบ (เฉลี่ยจากทุกลำดับตัวเลือก) ยังไม่ได้ calibrate กับงานนี้")
    agreed: bool = Field(True, description="False = คำตอบพลิกตามลำดับตัวเลือก ควรเชื่อน้อยลง")


class ReviewItem(BaseModel):
    task_id: str
    page: int
    source_file: str
    status: Literal["ready", "check", "incomplete"]
    document_confidence: str | None = None
    fields: list[ReviewField]
    model_hints: list[ModelHint] | None = Field(None, description="ข้อเสนอของ decision model แบบ shadow (decision_model.enabled) ไม่มี = ไม่มีคีย์ ไม่เปลี่ยนค่าในผล")


class ReviewQueue(BaseModel):
    items: list[ReviewItem]
