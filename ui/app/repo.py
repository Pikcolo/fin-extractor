"""ที่เก็บข้อมูล: interface เดียว สองตัวเลือก (Mongo จริง / memory สำหรับ dev-เทสต์)

เวลาเก็บเป็น ISO string (UTC) เพื่อให้สองตัวทำงานเหมือนกันและเรียงตามเวลาได้
"""
import copy
import threading
from abc import ABC, abstractmethod
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Repo(ABC):
    @abstractmethod
    def create_document(self, doc: dict) -> None: ...
    @abstractmethod
    def get_document(self, doc_id: str) -> dict | None: ...
    @abstractmethod
    def list_documents(self, limit: int = 50) -> list[dict]: ...
    @abstractmethod
    def update_document(self, doc_id: str, **fields) -> None: ...
    @abstractmethod
    def mark_approved(self, doc_id: str) -> bool:
        """atomic: คืน True เฉพาะผู้เรียกคนแรก (กัน approve ซ้ำ/พร้อมกัน)"""
    @abstractmethod
    def add_ledger(self, entries: list[dict]) -> None: ...
    @abstractmethod
    def list_ledger(self) -> list[dict]: ...
    @abstractmethod
    def ledger_for_document(self, doc_id: str) -> list[dict]: ...
    @abstractmethod
    def add_edits(self, rows: list[dict]) -> None: ...
    @abstractmethod
    def list_edits(self) -> list[dict]: ...


class MemoryRepo(Repo):
    def __init__(self):
        self._lock = threading.Lock()
        self.documents: dict[str, dict] = {}
        self.ledger: list[dict] = []
        self.edits: list[dict] = []

    def create_document(self, doc):
        with self._lock:
            self.documents[doc["id"]] = copy.deepcopy(doc)

    def get_document(self, doc_id):
        with self._lock:
            d = self.documents.get(doc_id)
            return copy.deepcopy(d) if d else None

    def list_documents(self, limit=50):
        with self._lock:
            docs = sorted(self.documents.values(), key=lambda d: d["created_at"], reverse=True)
            return copy.deepcopy(docs[:limit])

    def update_document(self, doc_id, **fields):
        with self._lock:
            if doc_id in self.documents:
                self.documents[doc_id].update(copy.deepcopy(fields))

    def mark_approved(self, doc_id):
        with self._lock:
            d = self.documents.get(doc_id)
            if not d or d.get("approved"):
                return False
            d["approved"] = True
            return True

    def add_ledger(self, entries):
        with self._lock:
            self.ledger.extend(copy.deepcopy(entries))

    def list_ledger(self):
        with self._lock:
            return copy.deepcopy(sorted(self.ledger, key=lambda e: e["approved_at"], reverse=True))

    def ledger_for_document(self, doc_id):
        with self._lock:
            return copy.deepcopy(sorted((e for e in self.ledger if e["document_id"] == doc_id),
                                        key=lambda e: e["page"]))

    def add_edits(self, rows):
        with self._lock:
            self.edits.extend(copy.deepcopy(rows))

    def list_edits(self):
        with self._lock:
            return copy.deepcopy(self.edits)


class MongoRepo(Repo):
    def __init__(self, uri: str = "", db: str = "fin_extractor_ui", client=None):
        if client is None:
            from pymongo import MongoClient
            client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.db = client[db]

    @staticmethod
    def _clean(d):
        if d is not None:
            d.pop("_id", None)
        return d

    def create_document(self, doc):
        self.db.documents.insert_one({**copy.deepcopy(doc), "_id": doc["id"]})

    def get_document(self, doc_id):
        return self._clean(self.db.documents.find_one({"_id": doc_id}))

    def list_documents(self, limit=50):
        cur = self.db.documents.find().sort("created_at", -1).limit(limit)
        return [self._clean(d) for d in cur]

    def update_document(self, doc_id, **fields):
        self.db.documents.update_one({"_id": doc_id}, {"$set": fields})

    def mark_approved(self, doc_id):
        # filter + $set ใน op เดียว = atomic
        r = self.db.documents.update_one(
            {"_id": doc_id, "approved": {"$ne": True}}, {"$set": {"approved": True}})
        return r.modified_count == 1

    def add_ledger(self, entries):
        if entries:
            self.db.ledger.insert_many(copy.deepcopy(entries))

    def list_ledger(self):
        return [self._clean(e) for e in self.db.ledger.find().sort("approved_at", -1)]

    def ledger_for_document(self, doc_id):
        return [self._clean(e) for e in self.db.ledger.find({"document_id": doc_id}).sort("page", 1)]

    def add_edits(self, rows):
        if rows:
            self.db.edits.insert_many(copy.deepcopy(rows))

    def list_edits(self):
        return [self._clean(e) for e in self.db.edits.find()]


def make_repo(config: dict) -> Repo:
    if config.get("MONGO_URI"):
        return MongoRepo(config["MONGO_URI"], config.get("MONGO_DB", "fin_extractor_ui"))
    return MemoryRepo()
