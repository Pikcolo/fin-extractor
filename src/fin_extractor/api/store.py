"""ที่เก็บงาน OCR ในหน่วยความจำ + worker thread เดียว (ทีละงาน เพราะ GPU เดียว).

runner: ``runner(input_path: Path, engine: str) -> list[dict]`` คืน dict รูป ExtractionResult ต่อหน้า
"""

from __future__ import annotations

import queue
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from fin_extractor.schema import ExtractionResult


DEFAULT_ROOT = Path(tempfile.gettempdir()) / "fin_extractor_api"  # ที่เก็บไฟล์งานตั้งต้น (คงที่ ล้างตอนเริ่ม store)


class TaskStore:
    def __init__(
        self,
        runner: Callable[[Path, str], list[dict]] | None = None,
        root: Path | None = None,
        ttl_seconds: float | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        # ttl_seconds=None = ไม่หมดอายุเลย (ตัวเลข TTL ยังไม่ตัดสินใจ ผู้ใช้ต้องกำหนดเอง)
        self._ttl = ttl_seconds
        self._clock = clock
        self.tasks: dict[str, dict[str, Any]] = {}
        self._runner = runner
        self._root = Path(root) if root is not None else DEFAULT_ROOT
        # งานอยู่ในหน่วยความจำ ของเหลือจากรอบก่อน/โปรเซสที่ถูกฆ่าจึงไม่มีใครเข้าถึงได้อีก: ล้างทิ้งตอนเริ่ม
        # เฉพาะ root ตั้งต้นที่ store เป็นเจ้าของ; root ที่ผู้เรียกส่งมาเองไม่เคยถูกล้าง (อาจมีของคนอื่นอยู่)
        if root is None and self._root.exists():
            for leftover in self._root.iterdir():
                if leftover.is_dir() and not leftover.is_symlink():
                    shutil.rmtree(leftover, ignore_errors=True)
                else:
                    leftover.unlink(missing_ok=True)
        self._queue: queue.Queue[str] = queue.Queue()
        if runner is not None:
            threading.Thread(target=self._work, daemon=True).start()

    def submit(self, filename: str, content: bytes, engine: str = "openthai",
               on_finish: Callable[[str, dict[str, Any]], None] | None = None) -> str:
        """``on_finish(task_id, task)`` เรียกหนึ่งครั้งหลังงานเป็น done/failed แล้ว (webhook) ผลการเรียกบันทึกใน ``task["webhook"]``."""
        task_id = uuid.uuid4().hex
        task_dir = self._root / task_id
        task_dir.mkdir(parents=True)
        path = task_dir / (Path(filename).name or "upload")
        path.write_bytes(content)
        self.tasks[task_id] = {"status": "queued", "path": path, "engine": engine}
        if on_finish is not None:
            self.tasks[task_id]["on_finish"] = on_finish
        self._queue.put(task_id)
        return task_id

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.get(task_id)

    def expire(self) -> None:
        """ลบงานที่จบแล้ว (done/failed) นานเกิน TTL พร้อมโฟลเดอร์ชั่วคราว."""
        if self._ttl is None:
            return
        now = self._clock()
        for task_id, task in list(self.tasks.items()):
            finished = task.get("finished_at")
            if finished is not None and now - finished > self._ttl:
                del self.tasks[task_id]
                shutil.rmtree(self._root / task_id, ignore_errors=True)

    def _work(self) -> None:
        while True:
            task_id = self._queue.get()
            task = self.tasks[task_id]
            task["status"] = "running"
            started = self._clock()  # เริ่มนับตอนเริ่มรัน ไม่รวมเวลารอคิว (latency ของ OCR ไม่ใช่ของคิว)
            try:
                raw = self._runner(task["path"], task["engine"])
                task["results"] = [ExtractionResult.model_validate(r).model_dump(mode="json") for r in raw]
                task["finished_at"] = self._clock()
                task["duration_s"] = task["finished_at"] - started
                task["status"] = "done"
            except Exception as exc:  # noqa: BLE001 - งานล้มต้องไม่ฆ่า worker
                task["error"] = str(exc) or type(exc).__name__
                task["finished_at"] = self._clock()
                task["duration_s"] = task["finished_at"] - started
                task["status"] = "failed"
            self._notify(task_id, task)

    @staticmethod
    def _notify(task_id: str, task: dict[str, Any]) -> None:
        hook = task.get("on_finish")
        if hook is None:
            return
        try:
            hook(task_id, task)
            task["webhook"] = {"status": "sent"}
        except Exception as exc:  # noqa: BLE001 - webhook ล้มต้องไม่เปลี่ยนสถานะงานและไม่ฆ่า worker
            task["webhook"] = {"status": "failed", "error": str(exc) or type(exc).__name__}
