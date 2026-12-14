"""``python -m fin_extractor.api [--port N] [--config PATH]``: เปิด service ที่ 127.0.0.1 (ตั้ง FIN_API_HOST ได้ ดู resolve_host)."""

from __future__ import annotations

import argparse
import functools
import ipaddress
import os
from typing import Callable

from .app import create_cli_app

HOST = "127.0.0.1"  # ค่าตั้งต้นล็อกไว้โดยตั้งใจ: service ยังไม่มี auth ห้ามเปิดออกเครือข่ายโดยไม่ได้ตั้งใจ
HOST_ENV = "FIN_API_HOST"  # ให้ container ตั้งเป็น 0.0.0.0 (พอร์ตถึงจะ map ออกได้) docker-compose map เฉพาะ 127.0.0.1 ของเครื่อง host
DEFAULT_PORT = 8000


def resolve_host() -> str:
    """ไม่ตั้ง env = 127.0.0.1 · ตั้งแล้วต้องเป็น IP ที่ถูกต้อง ไม่งั้นหยุด (ไม่ตกไปผูกทุกอินเทอร์เฟซแบบเงียบ ๆ)."""
    raw = os.environ.get(HOST_ENV)
    if raw is None:
        return HOST
    try:
        return str(ipaddress.ip_address(raw.strip()))
    except ValueError:
        raise SystemExit(f"{HOST_ENV}={raw!r} ไม่ใช่ IP ที่ถูกต้อง (เช่น 0.0.0.0 ใน container, 127.0.0.1 บนเครื่องตัวเอง)") from None


def main(argv: list[str] | None = None, run: Callable | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m fin_extractor.api")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--config", default=None, help="ไฟล์ config ที่ merge ทับ default.yaml")
    args = parser.parse_args(argv)
    host = resolve_host()
    if run is None:
        import uvicorn

        run = uvicorn.run
    run(functools.partial(create_cli_app, config_path=args.config), factory=True, host=host, port=args.port)


if __name__ == "__main__":
    main()
