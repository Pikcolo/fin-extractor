"""ทะเบียนกฎ: ฟังก์ชัน Python ที่ลงทะเบียนด้วย ``@rule`` (params อยู่ใน configs ไม่ใช้ eval/DSL).

kind: ``field`` = ตรวจค่าของฟิลด์เดียว (key, value, ctx) → True/False/None (None = กฎนี้ไม่เกี่ยวกับฟิลด์นี้)
      ``cross`` = ตรวจข้ามฟิลด์ (inp, ctx) → list[Finding]
ปิดกฎทีละข้อได้ด้วย ``decision.disabled_rules`` ใน config หรือ ``--disable-rule`` ใน CLI (ใช้ทำ ablation)
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

KINDS = ("field", "cross")


@dataclass(frozen=True)
class Rule:
    name: str
    kind: str
    fn: Callable[..., Any]


@dataclass(frozen=True)
class Ctx:
    """ค่าที่กฎใช้ร่วมกัน: วันนี้ (ส่งเข้ามา ไม่เรียกนาฬิกาในกฎ) tolerance ของยอดเงิน และ VAT ตั้งต้น (มาจาก configs validation)."""

    today: date
    tol: Decimal
    default_vat_rate: Decimal
    kinds: dict[str, str] = field(default_factory=dict)  # {คีย์ document_fields.x: ชนิดค่า} จากโปรไฟล์


@dataclass(frozen=True)
class Finding:
    """ผลของกฎข้ามฟิลด์หนึ่งข้อ: ``passed`` None = ข้อมูลไม่พอ ``suggestions`` = {คีย์: ค่าที่ควรเป็น} (เสนอเท่านั้น)."""

    name: str
    passed: bool | None
    fields: tuple[str, ...] = ()
    detail: str = ""
    suggestions: dict[str, str] = field(default_factory=dict)
    corroborates: bool = True  # False = ผ่านแล้วไม่ยืนยันว่าอ่านค่าถูก (เช่น วันที่อยู่ในช่วง) แต่ถ้าไม่ผ่านยังนับว่าขัดแย้ง


REGISTRY: dict[str, Rule] = {}


def rule(name: str, kind: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    if kind not in KINDS:
        raise ValueError(f"rule kind ต้องเป็น {KINDS} ไม่ใช่ {kind!r}")

    def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
        if name in REGISTRY:
            raise ValueError(f"rule '{name}' ซ้ำ")
        REGISTRY[name] = Rule(name, kind, fn)
        return fn

    return deco


def rules_of(kind: str, disabled: Collection[str] = ()) -> list[Rule]:
    unknown = set(disabled) - set(REGISTRY)
    if unknown:
        raise ValueError(f"ไม่รู้จักกฎ {sorted(unknown)} (มี: {sorted(REGISTRY)})")
    return [r for r in REGISTRY.values() if r.kind == kind and r.name not in disabled]
