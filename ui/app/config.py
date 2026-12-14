"""โหลดค่า config จาก env (ค่าที่ส่งเข้ามาตรง ๆ ใช้ override ได้ — สะดวกตอนเทสต์)"""
import os

DEFAULTS = {
    "API_URL": "http://localhost:8000",
    "MONGO_URI": "",
    "MONGO_DB": "fin_extractor_ui",
    "REDIS_URL": "",
    "UPLOAD_DIR": "uploads",
    "MAX_UPLOAD_MB": 10,
    "SECRET_KEY": "dev-only-change-me",
    "API_TIMEOUT_S": 150,
    # ไม่ตั้งค่าเริ่มต้น: เกณฑ์ "ข้อมูลน้อย" ต้องมาจากข้อมูลที่วัดจริง ไม่เดาตัวเลข
    "STATS_MIN_N": "",
}
_INT_KEYS = {"MAX_UPLOAD_MB", "API_TIMEOUT_S"}


def load_config(overrides: dict | None = None) -> dict:
    cfg = {}
    for key, default in DEFAULTS.items():
        raw = os.environ.get(key, default)
        cfg[key] = int(raw) if key in _INT_KEYS else raw
    if overrides:
        cfg.update(overrides)
    cfg["STATS_MIN_N"] = int(cfg["STATS_MIN_N"]) if str(cfg["STATS_MIN_N"]).strip() else None
    cfg["API_URL"] = str(cfg["API_URL"]).rstrip("/")
    return cfg
