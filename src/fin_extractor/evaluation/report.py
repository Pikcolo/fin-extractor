"""รายงานผลวัดเป็น Markdown สำหรับลงเล่ม: field accuracy + CER + latency พร้อมจำนวนตัวอย่างทุกตัวเลข.

field accuracy ใช้ ``groundtruth.summarize`` (นิยามเดียวกับ scripts/eval/score_groundtruth.py) ไม่คำนวณซ้ำ
ไม่พิมพ์ค่าฟิลด์หรือข้อความเฉลย/ผลอ่านของเอกสาร (ข้อมูลการเงินจริง) พิมพ์แต่จำนวนและอัตรา
ไม่มีข้อมูล = เขียนว่าไม่มีข้อมูล ไม่ใส่ 0 หรือ nan
"""

from __future__ import annotations

from collections.abc import Iterable

from ..groundtruth import summarize
from .cer import cer
from .latency import latency_summary

NO_DATA = "ไม่มีข้อมูล"


def _num(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".")


def report(outcomes: list[dict[str, str]], cer_pairs: Iterable[tuple[str, str]], seconds: Iterable[float]) -> str:
    out = ["## ผลวัด", "", "### field accuracy (เทียบเฉลยที่คนกรอก)"]
    f = summarize(outcomes)
    if f["accuracy"] is None:
        out.append(NO_DATA)
    else:
        out.append(f"accuracy {_num(f['accuracy'])} = ถูก / ช่องที่เอกสารมีค่า · จำนวนไฟล์ {f['files']} · ช่องที่มีค่า {f['present']} · "
                   f"ถูก {f['correct']} ผิด {f['wrong']} ไม่ได้ค่า {f['missed']} · ระบบใส่ค่าในช่องที่เอกสารไม่มี {f['spurious']}")
    out += ["", "### CER ระดับตัวอักษร (เฉลี่ยต่อเอกสาร)"]
    rates = [cer(ref, hyp) for ref, hyp in cer_pairs]
    out.append(NO_DATA if not rates else f"CER {_num(sum(rates) / len(rates))} · n = {len(rates)}")
    out += ["", "### latency ต่อเอกสาร (วินาที ไม่รวมรอคิว)"]
    lat = latency_summary(seconds)
    out.append(NO_DATA if lat["n"] == 0 else
               f"mean {_num(lat['mean'])} · p50 {_num(lat['p50'])} · p95 {_num(lat['p95'])} (nearest-rank) · n = {lat['n']}")
    return "\n".join(out) + "\n"
