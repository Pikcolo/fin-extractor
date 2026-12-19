"""แปลงผลที่บันทึกไว้ (``ExtractionResult`` / JSON ใน data/05_extract) เป็น ``DecisionInput``.

ค่าจาก rules กับ LLM แยกกันไม่ได้ถูกเก็บในผลเดียว แต่ผลของงานเดียวกันถูกเก็บแยกโฟลเดอร์ ``rules/`` ``llm/`` ``hybrid/``
(ดู paths.py) adapter จึงอ่านไฟล์พี่น้องให้ถ้ามี ไม่มี = ไม่มีค่าสองแหล่ง ``decide`` ใช้ ``review[*].independent`` แทน
(ทำงานได้ทั้งสองกรณี: ผลจาก pipeline สด ๆ ไม่มีไฟล์พี่น้องเลย)
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from ..decision_model.checks import model_checks, model_scores
from ..doctypes import GENERIC_PROFILE, Profile, load_profiles
from ..schema import ExtractionResult
from ..validation.evidence import flatten
from .models import DecisionInput

SIBLINGS = ("rules", "llm")


def profile_of(res: ExtractionResult, cfg: dict[str, Any]) -> Profile:
    return next((p for p in load_profiles(cfg.get("document_types") or {}) if p.name == res.data.document_profile), GENERIC_PROFILE)


def from_result(res: ExtractionResult, cfg: dict[str, Any], candidates: dict[str, dict[str, Any]] | None = None,
                today: date | None = None) -> DecisionInput:
    return DecisionInput(profile=profile_of(res, cfg), data=res.data, checks=res.checks, review=res.review, status=res.status,
                         candidates=candidates or {}, rejected=res.rejected, today=today or date.today(),
                         model_checks=model_checks(res.model_decisions), model_scores=model_scores(res.model_decisions))


def sibling_path(path: Path, source: str) -> Path | None:
    """``.../<variant>/<ตัวสกัด>/<งาน>/<ไฟล์>.json`` → ไฟล์เดียวกันของ ``source`` (rules|llm) ที่โฟลเดอร์ข้างกัน ไม่มี = None."""
    for i, part in enumerate(path.parts):
        if part in ("rules", "llm", "hybrid"):
            cand = Path(*path.parts[:i], source, *path.parts[i + 1:])
            return cand if cand.is_file() else None
    return None


def candidates_for(path: Path) -> dict[str, dict[str, Any]]:
    """{คีย์: {"rules": ค่า, "llm": ค่า}} จากไฟล์พี่น้องของผลที่ ``path`` (ฝั่งที่ไม่มีไฟล์/ไม่มีค่า = ไม่ใส่คีย์)."""
    out: dict[str, dict[str, Any]] = {}
    for source in SIBLINGS:
        sib = sibling_path(path, source)
        if sib is None:
            continue
        data = ExtractionResult.model_validate(json.loads(sib.read_text(encoding="utf-8"))).data
        for key, value in flatten(data).items():
            out.setdefault(key, {})[source] = value
    return out
