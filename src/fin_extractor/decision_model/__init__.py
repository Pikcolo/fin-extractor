"""decision model (OpenThai-SystemOne) แบบ shadow — docs/22 · ไม่ใช่ตัวเดียวกับ ``decision/`` (decision engine แบบกฎ ดู docs/16)."""

from __future__ import annotations

from typing import Any

from .client import Backend, Decider, SystemOneBackend


def make_decider(cfg: dict[str, Any], backend: Backend | None = None) -> Decider | None:
    """None เมื่อ ``decision_model.enabled`` เป็นเท็จ (ค่าตั้งต้น) · ไม่โหลดโมเดลจนกว่าจะถามครั้งแรก."""
    if not (cfg.get("decision_model") or {}).get("enabled"):
        return None
    return Decider(cfg, backend)


def override(cfg: dict[str, Any], flag: str | None) -> dict[str, Any]:
    """``--decision-model on|off`` ทับ ``decision_model.enabled`` (สำเนา ไม่แก้ config เดิม) ``None`` = ตาม config."""
    if flag is None:
        return cfg
    return {**cfg, "decision_model": {**(cfg.get("decision_model") or {}), "enabled": flag == "on"}}


__all__ = ["Backend", "Decider", "SystemOneBackend", "make_decider", "override"]
