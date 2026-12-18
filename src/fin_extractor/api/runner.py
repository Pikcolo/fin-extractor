"""Runner: รันคำสั่งใน child process แล้วอ่านไฟล์ JSON ผลที่ child เขียนไว้.

``argv_factory(input_path, out_dir, engine) -> list[str]`` สร้างคำสั่ง, ``collect(out_dir, engine) -> list[dict]`` อ่านผล
``timeout_s`` ไม่มีค่าเริ่มต้น (ยังไม่ตัดสินใจ ผู้ใช้ต้องกำหนดเอง)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence

import psutil

from fin_extractor.readers import ENGINES
from fin_extractor.paths import DataPaths, dataset_of, iter_results
from fin_extractor.sections.read import REGIONS_VARIANT

INPUT_FOLDER = "01_input"  # paths.py ไม่มี accessor ของโฟลเดอร์อินพุต (ดูโครงใน docstring ของ paths.py)

TASK_ID_RE = re.compile(r"[0-9a-f]{32}")  # รูปแบบ task id (uuid4().hex) = ชื่อ dataset ของงาน API


def sweep_orphan_datasets(cfg: dict) -> None:
    """ลบโฟลเดอร์ dataset ที่ชื่อเป็น task id (hex 32 ตัวพิมพ์เล็กเป๊ะ) ใต้ 5 โฟลเดอร์ข้อมูล ที่ค้างจากโปรเซสที่ถูกฆ่า; อย่างอื่นไม่แตะ."""
    paths = DataPaths(cfg)
    probe, engine = "x", "e"
    tops = (
        paths.root / INPUT_FOLDER,
        paths.preprocess(probe).parents[1],
        paths.sections(probe).parents[1],
        paths.ocr_engine(engine, probe).parents[1],
        paths.final(engine, probe, "rules", REGIONS_VARIANT).parents[3],
    )
    for top in tops:
        if not top.is_dir():
            continue
        for d in top.iterdir():
            if d.is_dir() and TASK_ID_RE.fullmatch(d.name):
                shutil.rmtree(d, ignore_errors=True)


def _kill_tree(pid: int) -> None:
    """ฆ่า process ลูกหลานทั้งหมดแล้วฆ่าตัวมันเอง (Windows: subprocess ฆ่าได้แค่ลูกตรง)."""
    try:
        parent = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return
    for child in parent.children(recursive=True):
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    try:
        parent.kill()
    except psutil.NoSuchProcess:
        pass


class SubprocessRunner:
    def __init__(
        self,
        argv_factory: Callable[[Path, Path, str], list[str]],
        timeout_s: float,
        collect: Callable[[Path, str], list[dict]],
        cleanup: Callable[[Path, str], None] | None = None,
        default_engine: str | None = None,
        fallback: Sequence[str] = (),
    ) -> None:
        """``fallback`` = engine ที่ลองต่อตามลำดับเมื่อตัวแรก **ล้มทั้งงาน** (ว่าง = ปิด) · ``timeout_s`` นับต่อครั้งที่ลอง"""
        self._default_engine = default_engine
        self._fallback = tuple(fallback)
        self._cleanup = cleanup
        self._argv_factory = argv_factory
        self._timeout_s = timeout_s
        self._collect = collect

    @property
    def argv_factory(self) -> Callable[[Path, Path, str], list[str]]:
        return self._argv_factory

    @property
    def timeout_s(self) -> float:
        return self._timeout_s

    @property
    def fallback(self) -> tuple[str, ...]:
        return self._fallback

    def __call__(self, input_path: Path, engine: str | None = None) -> list[dict]:
        engine = engine if engine is not None else self._default_engine
        order = list(dict.fromkeys([engine, *self._fallback]))  # ไม่ลอง engine เดิมซ้ำ (รวมซ้ำกันเองใน fallback)
        errors: list[str] = []
        for eng in order:
            try:
                return self._run_once(input_path, eng)
            except RuntimeError as exc:
                if len(order) == 1:
                    raise
                errors.append(f"{eng}: {exc}")
        raise RuntimeError("ทุก engine ล้ม: " + " | ".join(errors))

    def _run_once(self, input_path: Path, engine: str | None) -> list[dict]:
        out_dir = input_path.parent / "out"
        out_dir.mkdir(exist_ok=True)
        try:
            proc = subprocess.Popen(
                self._argv_factory(input_path, out_dir, engine),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
            )
            try:
                stdout, stderr = proc.communicate(timeout=self._timeout_s)
            except subprocess.TimeoutExpired:
                _kill_tree(proc.pid)
                proc.communicate()
                raise RuntimeError(f"child timed out after {self._timeout_s} seconds") from None
            if proc.returncode != 0:
                tail = (stderr or "").strip()[-300:]
                raise RuntimeError(f"child exit {proc.returncode}: {tail}")
            return self._collect(out_dir, engine)
        finally:
            if self._cleanup is not None:
                self._cleanup(input_path, engine)


def _page_key(p: Path) -> tuple[str, int]:
    """``<ไฟล์>_p<หน้า>.json`` เรียงตามเลขหน้า (p2 ก่อน p10)."""
    stem, _, page = p.stem.rpartition("_p")
    return (stem, int(page)) if page.isdigit() else (p.stem, 0)


DEFAULT_BASE_ARGV = [sys.executable, "-X", "utf8", "-m", "fin_extractor", "sections"]


def make_cli_runner(
    cfg: dict,
    engine: str = "openthai",  # engine ตั้งต้น (งานที่ไม่ระบุ engine ใช้ตัวนี้)
    timeout_s: float | None = None,
    base_argv: list[str] | None = None,
    config_path: str | None = None,
    extractor: str | None = None,
) -> SubprocessRunner:
    """Runner ที่เรียก ``fin_extractor sections`` จริง (``base_argv`` ไว้ให้เทสต์ใส่คำสั่งปลอมแทน).

    งานแต่ละงานเป็น dataset ของตัวเอง: ``01_input/<task_id>/`` (ชื่อ = ชื่อโฟลเดอร์งาน)
    """
    if timeout_s is None:
        timeout_s = cfg["api"]["timeout_s"]
    if base_argv is None:
        base_argv = DEFAULT_BASE_ARGV
    if config_path is not None:
        # --config เป็น flag global ของ CLI ต้องมาก่อนชื่อคำสั่งย่อย (เหมือน `common` ใน cli.py); base_argv ลงท้ายด้วยคำสั่งย่อย
        if base_argv and base_argv[-1] == "sections":
            base_argv = [*base_argv[:-1], "--config", str(config_path), "sections"]
        else:
            base_argv = [*base_argv, "--config", str(config_path)]
    if extractor is None:
        extractor = cfg.get("api", {}).get("extractor", "rules")
    if extractor not in ("rules", "hybrid"):
        raise ValueError(f"extractor ต้องเป็น rules หรือ hybrid ไม่ใช่ {extractor!r}")
    fallback = tuple(cfg.get("api", {}).get("engine_fallback") or ())
    unknown = [e for e in fallback if e not in ENGINES]
    if unknown:
        raise ValueError(f"api.engine_fallback มี engine ที่ไม่รู้จัก {unknown} เลือกจาก {ENGINES}")
    paths = DataPaths(cfg)

    def argv_factory(input_path: Path, out_dir: Path, engine: str) -> list[str]:
        input_dir = paths.root / INPUT_FOLDER / dataset_of(input_path)
        input_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(input_path, input_dir / input_path.name)
        return [*base_argv, str(input_dir), "--engine", engine, *(["--llm", "hybrid"] if extractor == "hybrid" else [])]

    def collect(out_dir: Path, engine: str) -> list[dict]:
        base = paths.final(engine, dataset_of(out_dir.parent), "hybrid" if extractor == "hybrid" else "rules", REGIONS_VARIANT)
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(iter_results(base, "*.json"), key=_page_key)]

    def cleanup(input_path: Path, engine: str) -> None:
        ds = dataset_of(input_path)
        for d in (
            paths.root / INPUT_FOLDER / ds,
            paths.preprocess(ds).parent,
            paths.sections(ds).parent,
            paths.ocr_engine(engine, ds).parent,
            paths.final(engine, ds, "rules", REGIONS_VARIANT).parents[2],
        ):
            shutil.rmtree(d, ignore_errors=True)

    return SubprocessRunner(argv_factory=argv_factory, timeout_s=timeout_s, collect=collect, cleanup=cleanup, default_engine=engine, fallback=fallback)
