"""FastAPI app: รับไฟล์ → คิวงาน OCR → ถามสถานะ/ผล.

``create_app(store=None)`` รับ store จากภายนอกได้ เทสต์ใช้ของปลอมแทนได้
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile

from fin_extractor.io.loader import SUPPORTED_EXTS

from fin_extractor.config import load_config

from .models import ExtractAccepted, TaskStatus
from .runner import make_cli_runner
from .store import TaskStore


def create_app(store=None, runner=None) -> FastAPI:
    app = FastAPI()
    store = store if store is not None else TaskStore(runner=runner)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/ocr/extract", status_code=202, response_model=ExtractAccepted)
    async def extract(file: UploadFile = File(...)) -> dict[str, str]:
        ext = Path(file.filename or "").suffix.lower()
        if ext not in SUPPORTED_EXTS:
            raise HTTPException(status_code=422, detail=f"ไม่รองรับไฟล์ {ext}")
        content = await file.read()
        if not content:
            raise HTTPException(status_code=422, detail="ไฟล์ว่าง")
        task_id = store.submit(file.filename or "", content)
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


def create_cli_app(cfg: dict | None = None, engine: str = "openthai", **runner_kwargs) -> FastAPI:
    """app ที่รัน ``fin_extractor sections`` จริงต่อหนึ่งงาน (``runner_kwargs`` ส่งต่อให้ make_cli_runner)."""
    cfg = cfg if cfg is not None else load_config()
    return create_app(runner=make_cli_runner(cfg, engine, **runner_kwargs))
