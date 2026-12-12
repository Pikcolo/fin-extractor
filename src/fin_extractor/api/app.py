"""FastAPI app: รับไฟล์ → คิวงาน OCR → ถามสถานะ/ผล.

``create_app(store=None)`` รับ store จากภายนอกได้ เทสต์ใช้ของปลอมแทนได้
"""

from __future__ import annotations

import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from fin_extractor.io.loader import SUPPORTED_EXTS
from fin_extractor.readers import ENGINES

from fin_extractor.config import load_config

from .models import ExtractAccepted, TaskStatus
from .runner import make_cli_runner, sweep_orphan_datasets
from .store import TaskStore


CHUNK_BYTES = 64 * 1024  # ขนาดที่อ่านต่อครั้งตอนเช็กขนาดไฟล์ (ไม่กระทบผลลัพธ์ แค่จำกัดหน่วยความจำต่อครั้ง)


def create_app(
    store=None,
    runner=None,
    max_upload_bytes: int | None = None,
    sweep_interval_s: float | None = None,
    default_engine: str = "openthai",
) -> FastAPI:
    """``default_engine`` = engine ที่ใช้เมื่อคำขอไม่ระบุ ``engine``
    ``sweep_interval_s=None`` = ไม่มี sweeper (ไม่มีการลบงานหมดอายุเอง); มีค่า = thread เรียก store.expire() ทุกกี่วินาที."""
    store = store if store is not None else TaskStore(runner=runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = threading.Event()
        sweeper = None
        if sweep_interval_s is not None:
            def sweep() -> None:
                while not stop.wait(sweep_interval_s):
                    store.expire()

            sweeper = threading.Thread(target=sweep, daemon=True)
            sweeper.start()
        try:
            yield
        finally:
            stop.set()
            if sweeper is not None:
                sweeper.join()

    app = FastAPI(lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/ocr/extract", status_code=202, response_model=ExtractAccepted)
    async def extract(file: UploadFile = File(...), engine: str | None = Form(None)) -> dict[str, str]:
        engine = engine or default_engine
        if engine not in ENGINES:
            raise HTTPException(status_code=422, detail=f"ไม่รู้จัก engine {engine}: เลือกจาก {list(ENGINES)}")
        ext = Path(file.filename or "").suffix.lower()
        if ext not in SUPPORTED_EXTS:
            raise HTTPException(status_code=422, detail=f"ไม่รองรับไฟล์ {ext}")
        chunks: list[bytes] = []
        size = 0
        while chunk := await file.read(CHUNK_BYTES):
            size += len(chunk)
            if max_upload_bytes is not None and size > max_upload_bytes:
                raise HTTPException(status_code=413, detail="ไฟล์ใหญ่เกินกำหนด")
            chunks.append(chunk)
        content = b"".join(chunks)
        if not content:
            raise HTTPException(status_code=422, detail="ไฟล์ว่าง")
        task_id = store.submit(file.filename or "", content, engine)
        return {"task_id": task_id}

    @app.get("/api/v1/ocr/tasks/{task_id}", response_model=TaskStatus)
    def get_task(task_id: str) -> dict[str, Any]:
        task = store.get(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="ไม่พบงาน")
        body: dict[str, Any] = {"task_id": task_id, "status": task["status"]}
        if "results" in task:
            body["results"] = task["results"]
        if "error" in task:
            body["error"] = task["error"]
        return body

    return app


def create_cli_app(
    cfg: dict | None = None,
    engine: str = "openthai",
    sweep_interval_s: float | None = None,
    clock: Callable[[], float] = time.monotonic,
    config_path: str | None = None,
    **runner_kwargs,
) -> FastAPI:
    """app ที่รัน ``fin_extractor sections`` จริงต่อหนึ่งงาน (``runner_kwargs`` ส่งต่อให้ make_cli_runner).

    ``sweep_interval_s`` ไม่ระบุ = เท่ากับ ``ttl_seconds`` (ไม่เพิ่มตัวเลขใหม่: งานที่จบแล้วอยู่ได้นานสุดราว 2 เท่าของ TTL)
    """
    cfg = cfg if cfg is not None else load_config(config_path)
    sweep_orphan_datasets(cfg)  # ของค้างจากโปรเซสที่ถูกฆ่ารอบก่อน
    ttl = cfg["api"]["ttl_seconds"]
    max_upload_bytes = int(cfg["api"]["max_upload_mb"] * 1024 * 1024)  # MB = 1024*1024 ไบต์
    store = TaskStore(runner=make_cli_runner(cfg, engine, config_path=config_path, **runner_kwargs), ttl_seconds=ttl, clock=clock)
    return create_app(
        store=store,
        max_upload_bytes=max_upload_bytes,
        sweep_interval_s=sweep_interval_s if sweep_interval_s is not None else ttl,
        default_engine=engine,
    )
