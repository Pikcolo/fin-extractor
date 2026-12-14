"""คิวงาน OCR: มี REDIS_URL -> RQ, ไม่มี -> thread pool ในโปรเซส (dev ไม่ต้องมี infra)"""
import logging
import os
from concurrent.futures import ThreadPoolExecutor

from . import api_client
from .repo import Repo, make_repo

log = logging.getLogger(__name__)

_runtime: dict = {}  # {"repo":..., "config":...} ตั้งโดย create_app; worker แยกโปรเซสสร้างจาก env


def set_runtime(repo: Repo, config: dict) -> None:
    _runtime["repo"], _runtime["config"] = repo, config


def _get_runtime():
    if "repo" not in _runtime:
        from .config import load_config
        cfg = load_config()
        set_runtime(make_repo(cfg), cfg)
    return _runtime["repo"], _runtime["config"]


def run_job(repo: Repo, config: dict, doc_id: str, transport=None) -> None:
    """ห้ามโยน exception ออกไป: ทุกความผิดพลาดกลายเป็น status=failed + ข้อความ"""
    try:
        doc = repo.get_document(doc_id)
        if not doc:
            return
        repo.update_document(doc_id, status="running", error=None)
        body = api_client.extract(doc["upload_path"], doc["filename"], config["API_URL"],
                                  config["API_TIMEOUT_S"], transport=transport)
        if body.get("status") == "done":
            repo.update_document(doc_id, status="done", results=body.get("results") or [], error=None)
            _delete_upload(doc["upload_path"])  # ข้อมูลการเงิน: เก็บเฉพาะผลลัพธ์
        else:
            # คงไฟล์ไว้เมื่อล้มเหลว เพื่อให้ปุ่ม "ลองใหม่" ทำงานได้
            repo.update_document(doc_id, status="failed",
                                 error=body.get("error") or "ระบบสกัดข้อมูลรายงานว่าล้มเหลว")
    except api_client.ApiError as e:
        repo.update_document(doc_id, status="failed", error=str(e))
    except Exception as e:  # noqa: BLE001 — worker ต้องไม่ตาย
        log.exception("process_document failed")
        try:
            repo.update_document(doc_id, status="failed", error=f"เกิดข้อผิดพลาดภายใน: {type(e).__name__}: {e}")
        except Exception:  # noqa: BLE001
            pass


def _delete_upload(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def process_document(doc_id: str) -> None:
    """entry point ที่ RQ worker เรียก (ชื่อต้อง import ได้: app.queueing.process_document)"""
    repo, config = _get_runtime()
    run_job(repo, config, doc_id)


class Dispatcher:
    def __init__(self, repo: Repo, config: dict, redis_conn=None, is_async: bool = True):
        self.repo, self.config = repo, config
        self.queue = None
        self.pool = None
        if config.get("REDIS_URL") or redis_conn is not None:
            from redis import Redis
            from rq import Queue
            conn = redis_conn or Redis.from_url(config["REDIS_URL"])
            self.queue = Queue("ocr", connection=conn, is_async=is_async,
                               default_timeout=int(config["API_TIMEOUT_S"]) + 60)
        else:
            self.pool = ThreadPoolExecutor(max_workers=2)

    def enqueue(self, doc_id: str) -> None:
        if self.queue is not None:
            self.queue.enqueue(process_document, doc_id)
        else:
            self.pool.submit(run_job, self.repo, self.config, doc_id)
