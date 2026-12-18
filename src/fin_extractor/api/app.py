"""FastAPI app: รับไฟล์ → คิวงาน OCR → ถามสถานะ/ผล.

``create_app(store=None)`` รับ store จากภายนอกได้ เทสต์ใช้ของปลอมแทนได้
"""

from __future__ import annotations

import asyncio
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from collections.abc import Collection
from typing import Any, Callable

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile

from fin_extractor.io.loader import SUPPORTED_EXTS, pdf_page_count_from_bytes

from fin_extractor.config import get_secret, load_config

from .models import ExtractAccepted, ReviewQueue, TaskStatus
from .review_queue import build_review_queue
from .runner import make_cli_runner, sweep_orphan_datasets
from .store import TaskStore
from .webhook import default_sender, sign, validate_callback_url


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
    if "webhook" in task:
        body["webhook"] = task["webhook"]
    return body


def create_app(
    store=None,
    runner=None,
    max_upload_bytes: int | None = None,
    sweep_interval_s: float | None = None,
    default_engine: str = "openthai",
    always_wait: bool = False,
    webhook_allowed_hosts: Collection[str] = (),
    webhook_secret: str | None = None,
    webhook_sender: Callable[[str, bytes, dict[str, str]], None] | None = None,
    webhook_timeout_s: float | None = None,
    max_pdf_pages: int | None = None,
) -> FastAPI:
    """``max_pdf_pages`` = จำนวนหน้า PDF สูงสุดที่รับ (เกิน/เปิดไม่ได้ → 422) ไม่ระบุ = ไม่จำกัด ภาพ 1 ไฟล์ = 1 หน้าเสมอ
    ``default_engine`` = engine ที่ใช้กับทุกงาน (ผู้ใช้เลือกไม่ให้ผู้เรียกเลือก engine ทาง HTTP: ใช้ openthai เสมอ)
    webhook (POST /api/v1/ocr/tasks + callback_url): ``webhook_allowed_hosts`` ว่าง = ปิด · ``webhook_secret`` เซ็น HMAC (ไม่มี = ปฏิเสธคำขอ webhook)
    ``webhook_sender(url, body, headers)`` ฉีดตัวส่งปลอมได้ ไม่ส่ง = httpx จริงด้วย ``webhook_timeout_s``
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
    sender = webhook_sender if webhook_sender is not None else (default_sender(webhook_timeout_s) if webhook_allowed_hosts else None)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    async def _read_upload(file: UploadFile) -> bytes:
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
        if ext == ".pdf" and max_pdf_pages is not None:
            try:
                pages = pdf_page_count_from_bytes(content)
            except ValueError:
                raise HTTPException(status_code=422, detail="เปิดไฟล์ PDF ไม่ได้") from None
            if pages > max_pdf_pages:
                raise HTTPException(status_code=422, detail=f"PDF มี {pages} หน้า รับได้ไม่เกิน {max_pdf_pages} หน้า")
        return content

    def _webhook_hook(url: str) -> Callable[[str, dict[str, Any]], None]:
        def deliver(task_id: str, task: dict[str, Any]) -> None:
            body = TaskStatus(**_task_body(task_id, task)).model_dump_json().encode()
            sender(url, body, {"Content-Type": "application/json", "X-Signature": sign(webhook_secret, body)})

        return deliver

    async def _extract(response: Response, file: UploadFile, wait: bool) -> dict[str, Any]:
        content = await _read_upload(file)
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

    @app.post("/api/v1/ocr/tasks", status_code=202, response_model=ExtractAccepted)
    async def create_task(file: UploadFile = File(...), callback_url: str | None = Form(None)) -> dict[str, Any]:
        """async: ตอบ 202 + task_id ทันที ถามผลด้วย GET /tasks/{id} หรือขอ webhook ด้วย ``callback_url`` (ต้องผ่าน allowlist + ต้องมี WEBHOOK_SECRET)."""
        hook = None
        if callback_url:
            try:
                validate_callback_url(callback_url, webhook_allowed_hosts)
            except ValueError as e:
                raise HTTPException(status_code=422, detail=str(e)) from None
            if not webhook_secret:
                raise HTTPException(status_code=422, detail="ไม่มี WEBHOOK_SECRET: ไม่ส่ง webhook แบบไม่เซ็น")
            hook = _webhook_hook(callback_url)
        content = await _read_upload(file)
        task_id = store.submit(file.filename or "", content, default_engine, **({"on_finish": hook} if hook else {}))
        return {"task_id": task_id}

    @app.get("/api/v1/ocr/tasks/{task_id}", response_model=TaskStatus)
    def get_task(task_id: str) -> dict[str, Any]:
        task = store.get(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="ไม่พบงาน")
        return _task_body(task_id, task)

    @app.get("/api/v1/ocr/review-queue", response_model=ReviewQueue, response_model_exclude_none=True)
    def review_queue() -> dict[str, Any]:
        """ฟิลด์ที่ต้องให้คนตรวจของงานที่จบแล้ว (ระบบบัญชีดึงไปแสดง) อยู่ในหน่วยความจำ: หายเมื่อรีสตาร์ท/หมดอายุตาม ttl."""
        return {"items": build_review_queue(store.tasks)}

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
        webhook_allowed_hosts=(cfg["api"].get("webhook") or {}).get("allowed_hosts") or (),  # ว่าง = ปิด webhook (ค่าตั้งต้น)
        webhook_secret=get_secret("WEBHOOK_SECRET"),
        webhook_timeout_s=cfg["api"]["timeout_s"],  # ใช้ตัวเลขเดิมที่ผู้ใช้เลือกไว้ ไม่เพิ่มตัวเลขใหม่
        max_pdf_pages=cfg["api"].get("max_pages"),
        always_wait=True,  # ผู้ใช้เลือกเมื่อ 2026-12-12: service จริงรอจนงานจบเสมอ; โหมด 202 แบบ async ยังอยู่ใน create_app สำหรับเทสต์/ผู้เรียกอื่น
    )
