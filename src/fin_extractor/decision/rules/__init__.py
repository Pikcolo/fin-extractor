"""กฎของ decision engine (importing แพ็กเกจนี้ลงทะเบียนกฎทั้งหมด)."""

from . import cross, field  # noqa: F401 — ลงทะเบียนด้วย @rule
from .registry import REGISTRY, Ctx, Finding, Rule, rules_of

__all__ = ["REGISTRY", "Ctx", "Finding", "Rule", "rules_of"]
