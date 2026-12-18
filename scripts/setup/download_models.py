"""โหลดโมเดลที่โปรเจกต์ใช้จาก Hugging Face ลง ``models/`` (โมเดลไม่ได้อยู่ใน git)

    python scripts/setup/download_models.py --list            # ดูว่าตอนนี้มีอะไรแล้ว (ไม่โหลด)
    python scripts/setup/download_models.py                   # โหลดที่ service ต้องใช้ (openthai + openthai-text)
    python scripts/setup/download_models.py --all             # รวม systemone (ทดลอง ไม่จำเป็นต่อ service)
    python scripts/setup/download_models.py --only systemone --dry-run

ข้ามโมเดลที่มีไฟล์ครบแล้ว (``--force`` = โหลดใหม่) ต้องมีอินเทอร์เน็ตและ ``huggingface_hub`` (มากับ extra ``openthai``)
ไม่รวม: โมเดล Paddle (paddleocr โหลดลง ``models/paddlex/`` เองครั้งแรกที่ใช้) · LLM สกัด (``ollama pull qwen2.5:3b`` ดู ``--ollama``)
ขนาดในตารางวัดจากโฟลเดอร์บนเครื่องผู้พัฒนา (du) ยังไม่ได้ทดสอบการดาวน์โหลดจริงด้วยสคริปต์นี้
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DEST = ROOT / "models"
OLLAMA_MODEL = "qwen2.5:3b"  # ตรงกับ llm_extractor.model ใน configs/default.yaml


@dataclass(frozen=True)
class Model:
    repo: str
    local_dir: str  # ตรงกับ model_dir ใน configs/default.yaml
    markers: tuple[str, ...]  # ไฟล์ที่ต้องมีครบถึงนับว่าโหลดเสร็จ
    size: str
    used_for: str
    default: bool


MODELS: dict[str, Model] = {
    "openthai": Model("iapp/OpenThai2.0-OCR-Markdown", "OpenThai2.0-OCR-Markdown", ("config.json", "model.safetensors"),
                      "2.6 GB", "ตัวอ่านหลัก (--engine openthai) ต้องใช้ torch + GPU", True),
    "openthai-text": Model("iapp/OpenThai2.1-OCR-Text-20261118", "OpenThai2.1-OCR-Text-20261118", ("det.onnx", "rec.onnx", "rec_dict.txt"),
                           "9 MB", "ตัวอ่านเสริมของชั้นตรวจความครบ (CPU, ต้องมี onnxruntime + pyclipper)", True),
    "systemone": Model("iapp/OpenThai-SystemOne", "OpenThai-SystemOne", ("config.json", "model.safetensors"),
                       "1.5 GB", "decision model ทดลอง (docs/08) ไม่จำเป็นต่อ service", False),
}


def select(names: list[str] | None, all_models: bool) -> list[str]:
    if names:
        unknown = [n for n in names if n not in MODELS]
        if unknown:
            raise ValueError(f"ไม่รู้จักโมเดล {unknown} เลือกจาก {list(MODELS)}")
        return list(dict.fromkeys(names))
    return [k for k, m in MODELS.items() if all_models or m.default]


def status(dest: Path, name: str) -> str:
    """present = ไฟล์ตัวชี้ครบ · incomplete = มีโฟลเดอร์แต่ไฟล์ไม่ครบ · missing = ไม่มีโฟลเดอร์."""
    m = MODELS[name]
    d = dest / m.local_dir
    if not d.is_dir():
        return "missing"
    return "present" if all((d / f).is_file() for f in m.markers) else "incomplete"


def _hf_fetch(repo: str, to: Path) -> None:
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        raise SystemExit("ต้องมี huggingface_hub: pip install huggingface_hub (หรือ pip install -e \".[openthai]\")") from None
    snapshot_download(repo_id=repo, local_dir=str(to))


def download(names: list[str], dest: Path, fetch: Callable[[str, Path], None] = _hf_fetch,
             force: bool = False, dry_run: bool = False) -> dict[str, str]:
    """คืนผลต่อโมเดล · ตัวหนึ่งล้มไม่หยุดตัวอื่น."""
    out: dict[str, str] = {}
    for name in names:
        m = MODELS[name]
        if status(dest, name) == "present" and not force:
            out[name] = "skipped (already present)"
        elif dry_run:
            out[name] = "would download"
        else:
            try:
                fetch(m.repo, dest / m.local_dir)
                out[name] = "downloaded"
            except Exception as exc:  # noqa: BLE001 - เครือข่าย/สิทธิ์/ดิสก์เต็ม: รายงานแล้วไปตัวถัดไป
                out[name] = f"failed: {exc}"
    return out


def _ollama_pull() -> str:
    if shutil.which("ollama") is None:
        return "ไม่พบคำสั่ง ollama (ติดตั้งจาก https://ollama.com แล้วรัน: ollama pull " + OLLAMA_MODEL + ")"
    rc = subprocess.run(["ollama", "pull", OLLAMA_MODEL], check=False).returncode  # noqa: S603,S607 - รายการคงที่ ไม่ผ่าน shell
    return "downloaded" if rc == 0 else f"failed: ollama pull ออกด้วยรหัส {rc}"


def main(argv: list[str] | None = None, fetch: Callable[[str, Path], None] = _hf_fetch) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dest", type=Path, default=DEFAULT_DEST, help="โฟลเดอร์ปลายทาง (ค่าตั้งต้น models/ ของโปรเจกต์)")
    ap.add_argument("--only", nargs="+", metavar="ชื่อ", help=f"เลือกบางตัว: {' '.join(MODELS)}")
    ap.add_argument("--all", action="store_true", help="รวมโมเดลทดลอง (systemone)")
    ap.add_argument("--list", action="store_true", help="แสดงสถานะ ไม่โหลด")
    ap.add_argument("--dry-run", action="store_true", help="บอกว่าจะโหลดอะไร ไม่โหลดจริง")
    ap.add_argument("--force", action="store_true", help="โหลดใหม่แม้มีแล้ว")
    ap.add_argument("--yes", action="store_true", help="ไม่ถามยืนยัน")
    ap.add_argument("--ollama", action="store_true", help=f"ดึง LLM สกัด ({OLLAMA_MODEL}) ผ่าน ollama ด้วย")
    args = ap.parse_args(argv)
    try:
        names = select(args.only, args.all)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2

    print(f"ปลายทาง: {args.dest}")
    for n, m in MODELS.items():
        print(f"  {n:14s} {status(args.dest, n):10s} {m.size:>7s}  {m.repo}  ← {m.used_for}")
    if args.list:
        return 0

    todo = [n for n in names if status(args.dest, n) != "present" or args.force]
    if todo and not args.dry_run and not args.yes and sys.stdin.isatty():
        if input(f"โหลด {', '.join(todo)} (รวมตามขนาดด้านบน) ต่อไหม [y/N] ").strip().lower() != "y":
            print("ยกเลิก")
            return 1

    results = download(names, args.dest, fetch=fetch, force=args.force, dry_run=args.dry_run)
    if args.ollama and not args.dry_run:
        results[f"ollama:{OLLAMA_MODEL}"] = _ollama_pull()
    for k, v in results.items():
        print(f"{k}: {v}")
    return 1 if any(v.startswith("failed") for v in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
