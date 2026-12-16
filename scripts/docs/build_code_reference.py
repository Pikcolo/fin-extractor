"""รวม docs/code/01-…09-*.md เป็นไฟล์เดียว docs/code/ALL.md (สารบัญ + ทุกไฟล์ในที่เดียว)

    .venv/Scripts/python scripts/docs/build_code_reference.py

ไฟล์รายกลุ่มเป็นต้นฉบับ แก้ที่นั่นแล้วรันสคริปต์นี้ใหม่ ห้ามแก้ ALL.md ตรง ๆ (ถูกเขียนทับ)
หัวข้อ: # กลุ่ม → ## ส่วนที่ N, ## ภาพรวม/ไฟล์ → ###, ระดับลึกกว่านั้นลงตามกัน (หัวข้อในโค้ดบล็อกไม่แตะ)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs" / "code"
OUT = DOCS / "ALL.md"
FILE_HEADING = re.compile(r"^## (?P<path>[\w./\-]+\.(?:py|html|js|yaml|yml|json)|Dockerfile|docker-compose\.yml)\b")


def demote(lines: list[str], part: int, ids: list[tuple[str, str, str]]) -> list[str]:
    out, fence = [], False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            fence = not fence
        m = re.match(r"^(#{1,6}) (.*)", ln)
        if fence or not m:
            out.append(ln)
            continue
        level, text = len(m.group(1)), m.group(2)
        if level == 1:
            out.append(f'<a id="part{part}"></a>\n\n## ส่วนที่ {part}: {text}')
            continue
        fm = FILE_HEADING.match(ln)
        anchor = ""
        if fm:
            fid = f"p{part}-{len(ids)}"
            ids.append((fm["path"], fid, f"part{part}"))
            anchor = f'<a id="{fid}"></a>\n'
        out.append(f"{anchor}{'#' * min(level + 1, 6)} {text}")
    return out


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # คอนโซล Windows cp1252
    parts = sorted(p for p in DOCS.glob("[0-9][0-9]-*.md"))
    if not parts:
        sys.exit(f"ไม่พบไฟล์ {DOCS}/NN-*.md")
    body, ids, titles = [], [], []
    for n, p in enumerate(parts, start=1):
        lines = p.read_text(encoding="utf-8").splitlines()
        titles.append((n, next((l[2:] for l in lines if l.startswith("# ")), p.stem), p.name))
        body += demote(lines, n, ids) + [""]
    head = ["# เอกสารโค้ดรวม: อธิบายทุกไฟล์ในที่เดียว", "",
            "สร้างอัตโนมัติจาก `01-…09-*.md` ด้วย `scripts/docs/build_code_reference.py` **อย่าแก้ไฟล์นี้ตรง ๆ** แก้ไฟล์รายกลุ่มแล้วรันสคริปต์ใหม่",
            "แต่ละไฟล์มี หน้าที่ · หลักการทำงาน (ฟังก์ชัน/คลาสสำคัญ) · อ้างอิง · ความสัมพันธ์ ข้อจำกัดของเอกสารชุดนี้ดู [README.md](README.md)", "",
            "## สารบัญ", ""]
    head += [f"{n}. [{t}](#part{n}) · ต้นฉบับ `{f}`" for n, t, f in titles]
    head += ["", "## ดัชนีไฟล์ (เรียงตามพาธ)", "", "| ไฟล์ | อยู่ในส่วน |", "|---|---|"]
    part_of = {f"part{n}": f"{n}. {t}" for n, t, _ in titles}
    head += [f"| [`{path}`](#{fid}) | {part_of[pid]} |" for path, fid, pid in sorted(ids)]
    head += [""]
    OUT.write_text("\n".join(head + body) + "\n", encoding="utf-8")
    print(f"{OUT}: {len(parts)} ส่วน {len(ids)} ไฟล์")


if __name__ == "__main__":
    main()
