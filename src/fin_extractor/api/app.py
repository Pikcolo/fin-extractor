"""FastAPI app: รับไฟล์ → คิวงาน OCR → ถามสถานะ/ผล.

``create_app(store=None)`` รับ store จากภายนอกได้ เทสต์ใช้ของปลอมแทนได้
"""

from __future__ import annotations

import asyncio
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, File, HTTPException, Response, UploadFile

from fin_extractor.io.loader import SUPPORTED_EXTS

from fin_extractor.config import load_config

from .models import ExtractAccepted, TaskStatus
from .runner import make_cli_runner, sweep_orphan_datasets
from .store import TaskStore


WAIT_POLL_S = 0.05  # ความถี่เช็กสถานะตอน wait=true: กระทบแค่ latency ไม่กระทบความถูกต้อง
CHUNK_BYTES = 64 * 1024  # ขนาดที่อ่านต่อครั้งตอนเช็กขนาดไฟล์ (ไม่กระทบผลลัพธ์ แค่จำกัดหน่วยความจำต่อครั้ง)


def _task_body(task_id: str, task: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"task_id": task_id, "status": task["status"]}
    if "results" in task:
        body["results"] = task["results"]
    if "error" in task:
        body["error"] = task["error"]
    if "duration_s" in task:
        body["duration_s"] = task["duration_s"]
    return body


def create_app(
    store=None,
    runner=None,
    max_upload_bytes: int | None = None,
    sweep_interval_s: float | None = None,
    default_engine: str = "openthai",
    always_wait: bool = False,
) -> FastAPI:
    """``default_engine`` = engine ที่ใช้กับทุกงาน (ผู้ใช้เลือกไม่ให้ผู้เรียกเลือก engine ทาง HTTP: ใช้ openthai เสมอ)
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

    async def _extract(response: Response, file: UploadFile, wait: bool) -> dict[str, Any]:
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
        task_id = store.submit(file.filename or "", content, default_engine)
        if wait:
            while store.get(task_id)["status"] not in ("done", "failed"):
                await asyncio.sleep(WAIT_POLL_S)
            response.status_code = 200
            return _task_body(task_id, store.get(task_id))
        return {"task_id": task_id}

    if always_wait:
        # ไม่มีพารามิเตอร์ wait: รอจนงานจบเสมอ คืน 200 + TaskStatus (done/failed)
        @app.post("/api/v1/ocr/extract", status_code=200, response_model=TaskStatus)
        async def extract_waiting(response: Response, file: UploadFile = File(...)) -> dict[str, Any]:
            return await _extract(response, file, True)
    else:
        @app.post("/api/v1/ocr/extract", status_code=202, response_model=ExtractAccepted | TaskStatus, responses={200: {"model": TaskStatus, "description": "wait=true: งานจบแล้ว (done หรือ failed ดูที่ status)"}})
        async def extract(response: Response, file: UploadFile = File(...), wait: bool = False) -> dict[str, Any]:
            return await _extract(response, file, wait)

    @app.get("/api/v1/ocr/tasks/{task_id}", response_model=TaskStatus)
    def get_task(task_id: str) -> dict[str, Any]:
        task = store.get(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="ไม่พบงาน")
        return _task_body(task_id, task)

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
        always_wait=True,  # ผู้ใช้เลือกเมื่อ 2026-12-12: service จริงรอจนงานจบเสมอ; โหมด 202 แบบ async ยังอยู่ใน create_app สำหรับเทสต์/ผู้เรียกอื่น
    )
