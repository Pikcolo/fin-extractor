"""คิวรอตรวจ: รายการฟิลด์ที่ต้องให้คนดู ดึงจากผลของงานที่จบแล้วใน TaskStore (อยู่ในหน่วยความจำ หายเมื่อรีสตาร์ท/หมดอายุ)

ใช้ ``decision.needs_review`` เมื่อมีบล็อก decision ไม่มี = ใช้ ``review`` ระดับ conflict/missing (ไม่เดาเกณฑ์เพิ่ม).
"""

from __future__ import annotations

from typing import Any

FALLBACK_LEVELS = ("conflict", "missing")
HINT_TASKS = ("missing_hint", "unmapped_line")  # คำตอบของ decision model ที่เป็นข้อเสนอต่อฟิลด์ (doc_type/name_only ไม่ใช่ข้อเสนอค่า)


def _model_hints(page: dict[str, Any]) -> list[dict[str, Any]]:
    """ข้อเสนอของ decision model (shadow) เป็นข้อมูลให้คนดู ไม่ได้ถูกนำไปเติมค่า (docs/22)."""
    return [{"task": d["task"], "key": d["key"], "answer": d["answer"], "probability": d["probabilities"].get(d["answer"]), "agreed": d.get("agreed", True)}
            for d in page.get("model_decisions") or [] if d.get("task") in HINT_TASKS]


def _fields_from_decision(decision: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for key in decision.get("needs_review", []):
        f = (decision.get("fields") or {}).get(key, {})
        row = {"key": key, "confidence": f.get("confidence"), "reason": f.get("reason", "")}
        if f.get("suggested_value") is not None:
            row["suggested_value"] = f["suggested_value"]
        if f.get("model_score") is not None:
            row["model_score"] = f["model_score"]  # แสดงผลอย่างเดียว ไม่ใช่เกณฑ์ตัดสิน
        out.append(row)
    return out


def _fields_from_review(review: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"key": key, "level": r["level"], "reason": "; ".join(r.get("reasons") or [])}
        for key, r in review.items()
        if r.get("level") in FALLBACK_LEVELS
    ]


def build_review_queue(tasks: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for task_id, task in tasks.items():
        if task.get("status") != "done":
            continue
        for page in task.get("results", []):
            decision = page.get("decision")
            fields = _fields_from_decision(decision) if decision else _fields_from_review(page.get("review") or {})
            if not fields:
                continue
            item = {"task_id": task_id, "page": page["page"], "source_file": page["source_file"], "status": page["status"], "fields": fields}
            if decision and decision.get("document_confidence") is not None:
                item["document_confidence"] = decision["document_confidence"]
            if hints := _model_hints(page):
                item["model_hints"] = hints
            items.append(item)
    return items
