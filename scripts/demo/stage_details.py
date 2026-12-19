"""ข้อมูลของขั้น "decision" และ "handoff" ในเดโม (ฟังก์ชันล้วน อ่านผลที่สกัดแล้ว ไม่เรียก OCR/GPU/เครือข่าย)

decision = ผลของ decision engine (docs/16) แสดงตามที่อยู่ใน ``result.decision`` ไม่คำนวณระดับเอง
handoff  = สิ่งที่ระบบภายนอกจะเห็นผ่าน API (คิวรอตรวจ, webhook) + ตัวอย่างว่าท่อนไหนจะถูกอ่านซ้ำ/ลำดับ engine สำรอง
"""

from __future__ import annotations

from typing import Any

from fin_extractor.api.models import TaskStatus
from fin_extractor.api.review_queue import build_review_queue
from fin_extractor.readers import ENGINES
from fin_extractor.sections.reread import reread_config, tax_id_findings

LEVELS = ("high", "medium", "low")


def model_decisions_view(out: dict[str, Any], labels: dict[str, str] | None = None) -> dict[str, Any]:
    """คำตอบของ decision model (OpenThai-SystemOne, shadow ดู docs/22) ตามที่อยู่ใน ``result.model_decisions`` ไม่คำนวณเอง."""
    ds = out.get("model_decisions") or []
    if not ds:
        return {"present": False, "why": "ไม่มีคำตอบจาก decision model: ปิดอยู่ (decision_model.enabled เป็น false ใน configs/default.yaml หรือไม่ได้ติ๊กเปิดตอนเริ่มงาน) "
                                         "โมเดลล้ม หรือไม่มีคำถามที่ถามได้ในใบนี้"}
    labels = labels or {}
    rows = [{"task": d["task"], "key": d["key"], "type": d["type"], "answer": d["answer"], "probability": d["probabilities"].get(d["answer"]),
             "top": sorted(d["probabilities"].items(), key=lambda kv: -kv[1])[:3], "agreed": d.get("agreed", True), "orders": d.get("orders", 1),
             "abstain": d.get("abstain"), "score": d.get("score"), "expected": d.get("expected"), "matches": None if d.get("expected") is None else d["answer"] == d["expected"],
             "answer_th": labels.get(d["answer"]) if d["task"] == "doc_type" else None,  # ชื่อไทยของชนิดจาก config เฉพาะที่ส่งมา ไม่แปลเอง
             "expected_th": labels.get(d.get("expected")) if d["task"] == "doc_type" and d.get("expected") else None,
             "model": d.get("model"), "instructions": d.get("instructions", "")} for d in ds]
    return {"present": True, "rows": rows,
            "counts": {"total": len(rows), "disagree": sum(not r["agreed"] for r in rows), "mismatch": sum(r["matches"] is False for r in rows)}}


def decision_view(out: dict[str, Any], labels: dict[str, str] | None = None) -> dict[str, Any]:
    return {**_rule_decision_view(out), "model": model_decisions_view(out, labels)}


def _rule_decision_view(out: dict[str, Any]) -> dict[str, Any]:
    d = out.get("decision")
    if not d:
        return {"present": False, "why": "ผลนี้ไม่มีบล็อก decision (decision.mode เป็น off ใน configs/default.yaml หรือผลเก่าก่อน schema 4.2)"}
    needs = list(d.get("needs_review") or [])
    rows = [{"key": k, "value": f.get("value"), "confidence": f["confidence"], "status": f["status"], "reason": f.get("reason", ""),
             "signals": f.get("signals") or {}, "suggested_value": f.get("suggested_value"), "model_score": f.get("model_score")} for k, f in (d.get("fields") or {}).items()]
    rows.sort(key=lambda r: (r["key"] not in needs, LEVELS.index(r["confidence"]) if r["confidence"] in LEVELS else 9))
    return {"present": True, "mode": d["mode"], "document_confidence": d.get("document_confidence"), "status": d["status"],
            "status_before": out["status"], "needs_review": needs, "fields": rows,
            "counts": {lv: sum(r["confidence"] == lv for r in rows) for lv in LEVELS}}


def handoff_view(out: dict[str, Any], cfg: dict, engine: str, ocr_sections: list[dict[str, Any]]) -> dict[str, Any]:
    body = TaskStatus(task_id="demo", status="done", results=[out]).model_dump_json().encode()
    chain = list(dict.fromkeys([engine, *(cfg.get("api", {}).get("engine_fallback") or ())]))
    rc = reread_config(cfg)
    pieces = []
    for s in ocr_sections:
        ids = tax_id_findings(s.get("text") or "")
        if ids:
            pieces.append({"section": s["id"], "ids": ids, "would_trigger": any(not i["valid"] for i in ids)})
    return {
        "review_queue": build_review_queue({"demo": {"status": "done", "results": [out]}}),
        "webhook": {"body_keys": list(TaskStatus.model_validate_json(body).model_dump(mode="json", exclude_none=True)), "body_bytes": len(body),
                    "signature_note": "header X-Signature = sha256=HMAC ของ body ด้วย env WEBHOOK_SECRET (เดโมไม่เซ็นและไม่ส่งจริง) ส่งได้เมื่อ api.webhook.allowed_hosts ไม่ว่าง"},
        "fallback": {"engine": engine, "chain": chain, "configured": len(chain) > 1},
        "reread": {"enabled": rc is not None, "variants": rc["variants"] if rc else list((cfg.get("reread") or {}).get("variants") or []),
                   "min_long_side": cfg.get("preprocessing", {}).get("min_long_side"), "pieces": pieces},
        "engines": list(ENGINES),
    }
