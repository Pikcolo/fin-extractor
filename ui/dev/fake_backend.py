"""backend ปลอมสำหรับลอง UI (ไม่มี OCR): ตอบ fixture ที่เลือกด้วยชื่อไฟล์ เช่น conflict.jpg -> fixtures/conflict.json
ใช้: python dev/fake_backend.py [port]   (ดีฟอลต์ 8000)"""
import json
import sys
import time
from pathlib import Path

from flask import Flask, jsonify, request

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
REAL = Path(__file__).resolve().parents[2] / "data" / "06_decide" / "finance_doc_scan"
app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.post("/api/v1/ocr/extract")
def extract():
    f = request.files["file"]
    name = Path(f.filename).stem
    # ชื่อไฟล์ตรงกับใบที่สกัดไว้แล้ว (เช่น BRWAC50DE3689DA_001306.jpg) -> ตอบผลจริงที่ decision engine ใส่แล้ว ไม่ใช่ตัวอย่างเขียนมือ
    real = sorted(REAL.glob(f"{name}/*_p*.json")) if REAL.is_dir() else []
    if real:
        time.sleep(1)
        return jsonify(task_id="fake", status="done", results=[json.loads(p.read_text(encoding="utf-8")) for p in real])
    path = FIX / f"{name}.json"
    if not path.exists():
        path = FIX / "conflict.json"  # ไม่รู้จักชื่อ -> ใช้ตัวอย่างที่มี conflict
    time.sleep(3)  # จำลองว่า backend ใช้เวลา เพื่อดูหน้า progress
    data = json.loads(path.read_text(encoding="utf-8"))
    return jsonify(task_id="fake", status="done", results=data if isinstance(data, list) else [data])


if __name__ == "__main__":
    app.run(port=int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
