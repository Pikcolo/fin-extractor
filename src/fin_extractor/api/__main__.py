"""``python -m fin_extractor.api [--port N] [--config PATH]``: เปิด service ที่ 127.0.0.1 เท่านั้น."""

from __future__ import annotations

import argparse
import functools
from typing import Callable

from .app import create_cli_app

HOST = "127.0.0.1"  # ไม่ให้ตั้งค่าได้โดยตั้งใจ: service ยังไม่มี auth ห้ามเปิดออกเครือข่าย
DEFAULT_PORT = 8000


def main(argv: list[str] | None = None, run: Callable | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m fin_extractor.api")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--config", default=None, help="ไฟล์ config ที่ merge ทับ default.yaml")
    args = parser.parse_args(argv)
    if run is None:
        import uvicorn

        run = uvicorn.run
    run(functools.partial(create_cli_app, config_path=args.config), factory=True, host=HOST, port=args.port)


if __name__ == "__main__":
    main()
