"""Runner: รันคำสั่งใน child process แล้วอ่านไฟล์ JSON ผลที่ child เขียนไว้.

``argv_factory(input_path, out_dir) -> list[str]`` สร้างคำสั่ง, ``collect(out_dir) -> list[dict]`` อ่านผล
``timeout_s`` ไม่มีค่าเริ่มต้น (ยังไม่ตัดสินใจ ผู้ใช้ต้องกำหนดเอง)
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable


class SubprocessRunner:
    def __init__(
        self,
        argv_factory: Callable[[Path, Path], list[str]],
        timeout_s: float,
        collect: Callable[[Path], list[dict]],
    ) -> None:
        self._argv_factory = argv_factory
        self._timeout_s = timeout_s
        self._collect = collect

    def __call__(self, input_path: Path) -> list[dict]:
        out_dir = input_path.parent / "out"
        out_dir.mkdir(exist_ok=True)
        proc = subprocess.run(
            self._argv_factory(input_path, out_dir),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=self._timeout_s,
        )
        if proc.returncode != 0:
            tail = (proc.stderr or "").strip()[-300:]
            raise RuntimeError(f"child exit {proc.returncode}: {tail}")
        return self._collect(out_dir)
