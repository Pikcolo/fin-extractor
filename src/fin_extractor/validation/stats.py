"""สถิติรายฟิลด์สำหรับหน้าเดโม/รายงานหลักฐาน (ฟังก์ชันล้วน ไม่มี scipy)

ที่มา (ใช้ตามนี้ ห้ามอ้างเกินที่วิธีให้):
- ช่วง Wilson 95%: Wilson, E.B. (1927) "Probable inference, the law of succession, and statistical inference", JASA 22(158):209-212
  แนะนำสำหรับ n เล็กโดย Brown, L.D., Cai, T.T., DasGupta, A. (2001) "Interval Estimation for a Binomial Proportion",
  Statistical Science 16(2):101-133, doi:10.1214/ss/1009213286 · z = 1.96 (ควอนไทล์ 0.975 มาตรฐาน)
- ตัวประมาณ Rogan-Gladen: Rogan, W.J. & Gladen, B. (1978) "Estimating prevalence from the results of a screening test",
  Am J Epidemiol 107(1):71-76 · a = (p - f) / (1 - f) เมื่อ sensitivity = 1 (อ่านถูกย่อมผ่าน checksum) และ f = P(ผ่าน | อ่านผิด)
- f ของ checksum เลขภาษี วัดด้วยการนับ (``checksum_false_pass``) ไม่ได้ตั้งเอง
"""

from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .evidence_report import generic_key
from .tax_id import is_valid_thai_tax_id

Z95 = 1.96
TAX_ID_FIELDS = {"vendor.tax_id", "buyer.tax_id"}


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    """ช่วงความเชื่อมั่นของสัดส่วน k/n แบบ Wilson · n = 0 → None."""
    if n <= 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def _with_check_digit(first12: list[int]) -> list[int]:
    s = sum(d * (13 - i) for i, d in enumerate(first12))
    return first12 + [(11 - s % 11) % 10]


@lru_cache(maxsize=4)
def checksum_false_pass(seed: int = 0, n_ids: int = 3000, n_random: int = 200_000) -> dict:
    """P(ผ่าน checksum | อ่านผิด) วัดด้วยการนับ: สุ่มเลขที่ถูกต้อง (seed คงที่) แล้วแทนที่ทีละหลักด้วยทุกตัวเลขอื่น (ทุกหลัก)
    ``by_position`` = สัดส่วนที่ยังผ่านต่อหลัก (index 0-12) · ``single_digit`` = รวมทุกหลัก · ``random`` = สายเลข 13 หลักสุ่มล้วน."""
    rng = random.Random(seed)
    hit, tot = [0] * 13, [0] * 13
    for _ in range(n_ids):
        ident = _with_check_digit([rng.randrange(10) for _ in range(12)])
        for i in range(13):
            for d in range(10):
                if d == ident[i]:
                    continue
                v = ident[:i] + [d] + ident[i + 1:]
                hit[i] += is_valid_thai_tax_id("".join(map(str, v)))
                tot[i] += 1
    rnd = sum(is_valid_thai_tax_id("".join(str(rng.randrange(10)) for _ in range(13))) for _ in range(n_random))
    return {"by_position": [h / t for h, t in zip(hit, tot)], "single_digit": sum(hit) / sum(tot), "random": rnd / n_random,
            "n_ids": n_ids, "n_random": n_random, "seed": seed}


def rogan_gladen(p: float, f: float) -> float | None:
    """a = (p - f)/(1 - f) ตัดเข้า [0,1] · p < f หรือ f >= 1 → None (ประมาณไม่ได้)."""
    if f >= 1 or p < f:
        return None
    return min(1.0, max(0.0, (p - f) / (1 - f)))


def _prop(k: int, n: int) -> dict | None:
    w = wilson(k, n)
    return None if w is None else {"k": k, "n": n, "rate": k / n, "lo": w[0], "hi": w[1]}


def _rg(k: int, n: int, f: float) -> dict:
    p = _prop(k, n)
    if p is None or p["rate"] < f or f >= 1:
        return {"f": f, "est": None, "lo": None, "hi": None}
    clip = lambda x: min(1.0, max(0.0, (x - f) / (1 - f)))  # แผนที่เชิงเส้นเพิ่มค่า ใช้กับปลายช่วง Wilson ได้ตรง ๆ
    return {"f": f, "est": clip(p["rate"]), "lo": clip(p["lo"]), "hi": clip(p["hi"])}


def field_stats(key: str, cell: dict, edit: list[int] | None, f: dict | None = None) -> dict:
    """สถิติของฟิลด์หนึ่ง จากยอดรวมในรายงาน (``cell``) · ``edit`` = [ถูกแก้, ทั้งหมด] หรือ None · ``f`` = ผล checksum_false_pass."""
    n_pres = cell.get("n_present", 0)
    k_chk, n_chk = cell.get("chk_pass", 0), cell.get("chk_pass", 0) + cell.get("chk_fail", 0)
    out = {"verified": _prop(cell.get("verified", 0), n_pres), "edit": _prop(*edit) if edit else None}
    if key in TAX_ID_FIELDS:
        out["check"] = {**(_prop(k_chk, n_chk) or {"k": 0, "n": 0}), "method": "checksum"}
        if f and n_chk:
            out["rg"] = {"single_digit": _rg(k_chk, n_chk, f["single_digit"]), "random": _rg(k_chk, n_chk, f["random"])}
    else:  # date_range เป็นแค่ช่วงที่สมเหตุสมผล ไม่ใช่ความสอดคล้องของตัวเลข
        out["check"] = {**(_prop(k_chk, n_chk) or {"k": 0, "n": 0}), "method": "range" if key == "date" else "consistency"}
    return out


def edit_counts(root: Path) -> tuple[int, dict[str, list[int]]]:
    """(จำนวนเอกสารที่ตรวจ, {ฟิลด์ทั่วไป: [ถูกแก้, ทั้งหมด]}) จาก ``edits.json`` ที่หน้าตรวจ/แก้บันทึก (ต้องมี ``review``)."""
    by: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    docs = 0
    for p in sorted(Path(root).rglob("edits.json")):
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if "review" not in e:
            continue
        docs += 1
        edited = {x["key"] for x in e.get("edits", [])}
        for key, rv in e["review"].items():
            if rv.get("level") == "not_applicable":
                continue
            b = by[generic_key(key)]
            b[0] += key in edited
            b[1] += 1
    return docs, dict(by)


NOTE_TH = ("ที่มา/ข้อสมมติ: ช่วง = Wilson 95% (Wilson 1927, JASA 22(158):209-212; Brown, Cai & DasGupta 2001, Stat Sci 16(2):101-133, doi:10.1214/ss/1009213286) · "
           "ประมาณ = Rogan & Gladen 1978, Am J Epidemiol 107(1):71-76 โดยสมมติ sensitivity = 1 (อ่านถูกย่อมผ่าน checksum), f วัดจากการนับ, "
           "อ่านผิดเป็นแบบที่ระบุ, แต่ละใบอิสระกัน, ค่าที่ระบบเลือก/เติมโดยดู checksum ทำให้ p สูงเกินจริงได้, n เล็กช่วงจึงกว้าง · อัตราที่ตัวเลขสอดคล้องกัน ถูกต้องถ้าไม่มีข้อผิดพลาดที่ชดเชยกันพอดี (ข้อสมมติ ไม่ได้พิสูจน์) · "
           "ไม่ใช่ความแม่นยำจริง ยกเว้นคอลัมน์ที่ระบุว่าประมาณจาก Rogan–Gladen")


METHOD_LABEL = {"checksum": "checksum ผ่าน", "consistency": "อัตราที่ตัวเลขสอดคล้องกัน", "range": "วันที่อยู่ในช่วงสมเหตุสมผล"}


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def fmt_prop(p: dict | None) -> str:
    """'71% [45–88%] n=14' หรือ '—' เมื่อ n = 0."""
    return "—" if not p or not p.get("n") else f"{pct(p['rate'])} [{pct(p['lo'])}–{pct(p['hi'])}] n={p['n']}"


def fmt_rg(r: dict) -> str:
    return "ประมาณไม่ได้" if r["est"] is None else f"ประมาณ {pct(r['est'])} [{pct(r['lo'])}–{pct(r['hi'])}] (f={r['f']:.1%})"
