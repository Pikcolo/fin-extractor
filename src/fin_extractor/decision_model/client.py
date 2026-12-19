"""ส่งคำถามให้ decision model แล้วแปลงคำตอบเป็น ``ModelDecision`` (schema.py) · shadow: ล้ม = คืนรายการว่าง ไม่ทำให้ผลสกัดหาย

ลำดับตัวเลือกมีผลกับคำตอบ (ผลลอง P0: docs/08 หัวข้อ 6b สลับลำดับแล้วคำตอบพลิก 2–4 ใบจาก 18) คำถาม choice จึงถามทุกลำดับใน ``orders``
(เดิม · กลับด้าน · หมุนครึ่ง) เฉลี่ยความน่าจะเป็น และบันทึกว่าทุกลำดับเลือกเหมือนกันไหม (``agreed``) คำถาม yes/no ไม่มีตัวเลือกให้สลับ
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

from ..config import resolve_path
from ..schema import ModelDecision

log = logging.getLogger(__name__)


class Backend(Protocol):
    name: str

    def choice(self, state: dict, instructions: str, options: dict[str, str | None]) -> tuple[dict[str, float], float]:
        """(ความน่าจะเป็นของแต่ละตัวเลือก รวมเป็น 1, ความน่าจะเป็นของช่อง abstain)."""

    def nouls(self, state: dict, questions: dict[str, str]) -> dict[str, float]:
        """p(yes) ของหลายคำถามบน state เดียวกัน (โมเดลอ่าน state ครั้งเดียวแล้วตอบทุกคำถาม)."""


    def scores(self, state: dict, questions: dict[str, str], levels: list[str]) -> dict[str, tuple[float, dict[str, float]]]:
        """คะแนน 0-1 และความน่าจะเป็นต่อระดับ (ชื่อระดับ) ของหลายคำถามบน state เดียวกัน."""


class SystemOneBackend:
    """แพ็กเกจ ``openthai-systemone`` โหลด weights ในเครื่อง (ไม่ส่งข้อมูลออกนอกเครื่อง) **CPU ตั้งต้น** ด้วย float32."""

    _clients: dict[tuple[str, str], Any] = {}  # โหลดโมเดลครั้งเดียวต่อ (โมเดล, device) ต่อโปรเซส (เดโมสร้าง pipeline หลายตัวต่อหนึ่งงาน; ค้างในหน่วยความจำจนปิดโปรเซส)

    def __init__(self, model: str, device: str = "cpu"):
        self.model, self.device = model, device
        self.name = f"systemone:{resolve_path(model).name}"

    def _load(self):
        key = (str(resolve_path(self.model)), self.device)
        if key not in self._clients:
            import torch
            from openthai_systemone import SystemOneClient

            self._clients[key] = SystemOneClient(key[0], device=self.device, dtype=torch.float32)
        return self._clients[key]

    def choice(self, state, instructions, options):
        from openthai_systemone import Choice

        a = self._load().system_one(state, {"q": Choice(instructions=instructions, criteria=options)}).answers["q"]
        return dict(a.probabilities), float(a.abstain)

    def scores(self, state, questions, levels):
        from openthai_systemone import Score

        r = self._load().system_one(state, {k: Score(instructions=t, criteria=levels) for k, t in questions.items()})
        out = {}
        for k in questions:
            a = r.answers[k]
            out[k] = (float(a.score) / (len(levels) - 1), {levels[int(i)] if str(i).isdigit() else str(i): float(p) for i, p in a.probabilities.items()})
        return out

    def nouls(self, state, questions):
        from openthai_systemone import Noul

        r = self._load().system_one(state, {k: Noul(instructions=t) for k, t in questions.items()})
        return {k: float(r.answers[k].noul) for k in questions}


def orders(n: int) -> list[list[int]]:
    """ลำดับตัวเลือกที่ถาม: เดิม · กลับด้าน · หมุนครึ่ง (ตัดลำดับที่ซ้ำ)."""
    base = list(range(n))
    out = [base, base[::-1], base[n // 2:] + base[: n // 2]]
    return [o for i, o in enumerate(out) if o not in out[:i]]


class Decider:
    """ถามคำถามที่ ``questions.build`` สร้าง คืน ``list[ModelDecision]`` · ``backend`` ใส่เองได้ (เทสต์ใช้ตัวปลอม)."""

    def __init__(self, cfg: dict[str, Any], backend: Backend | None = None):
        dm = cfg.get("decision_model") or {}
        self.backend = backend or SystemOneBackend(dm.get("model", "models/OpenThai-SystemOne"), dm.get("device", "cpu"))

    def ask(self, questions: list[dict]) -> list[ModelDecision]:
        """คำถาม yes/no ที่ใช้ state เดียวกันถามรวมในการเรียกครั้งเดียว ที่เหลือถามทีละข้อ ล้มข้อใดข้อหนึ่ง = ไม่บันทึกอะไรเลย (ไม่ให้ผลครึ่งเดียว)."""
        out: dict[int, ModelDecision] = {}
        try:
            groups: dict[tuple[str, str], list[int]] = {}
            for i, q in enumerate(questions):
                if q["type"] == "choice":
                    out[i] = self._choice(q)
                else:
                    groups.setdefault((q["type"], json.dumps(q["state"], ensure_ascii=False, sort_keys=True)), []).append(i)
            for (kind, _state), idx in groups.items():
                first = questions[idx[0]]
                texts = {str(i): questions[i]["instructions"] for i in idx}
                if kind == "score":
                    res = self.backend.scores(first["state"], texts, first["levels"])
                    for i in idx:
                        out[i] = self._score(questions[i], *res[str(i)])
                else:
                    ps = self.backend.nouls(first["state"], texts)
                    for i in idx:
                        out[i] = self._noul(questions[i], ps[str(i)])
        except Exception as e:  # noqa: BLE001 - shadow: โมเดลใช้ไม่ได้ต้องไม่ทำให้ผลสกัดหาย
            log.warning("decision model failed, no decisions recorded: %s", e)
            return []
        return [out[i] for i in range(len(questions))]

    def _choice(self, q: dict) -> ModelDecision:
        names = list(q["options"])
        runs = [self.backend.choice(q["state"], q["instructions"], {names[i]: q["options"][names[i]] for i in o}) for o in orders(len(names))]
        avg = {k: sum(p.get(k, 0.0) for p, _a in runs) / len(runs) for k in names}
        picks = {max(p, key=p.get) for p, _a in runs}
        return ModelDecision(task=q["task"], key=q["key"], type="choice", answer=max(avg, key=avg.get),
                             probabilities={k: round(v, 4) for k, v in avg.items()}, abstain=round(max(a for _p, a in runs), 4),
                             orders=len(runs), agreed=len(picks) == 1, expected=q.get("expected"), model=self.backend.name, state=q["state"],
                             instructions=q["instructions"])

    def _score(self, q: dict, score: float, probs: dict[str, float]) -> ModelDecision:
        return ModelDecision(task=q["task"], key=q["key"], type="score", answer=max(probs, key=probs.get), score=round(score, 4),
                             probabilities={k: round(v, 4) for k, v in probs.items()}, orders=1, agreed=True, expected=None,
                             model=self.backend.name, state=q["state"], instructions=q["instructions"])

    def _noul(self, q: dict, p: float) -> ModelDecision:
        return ModelDecision(task=q["task"], key=q["key"], type="noul", answer="yes" if p >= 1 - p else "no",
                             probabilities={"yes": round(p, 4), "no": round(1 - p, 4)}, orders=1, agreed=True,
                             expected=q.get("expected"), model=self.backend.name, state=q["state"], instructions=q["instructions"])
