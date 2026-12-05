"""Interpolasi frame pakai rife-ncnn-vulkan. Binary-nya di luar repo (setup di AGENTS.md)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Callable

from faktacuil.config import PROJECT_ROOT

MODEL = "rife-v4.6"
NAMES = ("rife-ncnn-vulkan.exe", "rife-ncnn-vulkan")
Runner = Callable[[Path, Path, int], None]


def find_rife(configured: str = "") -> Path | None:
    """Binary RIFE yang folder model-nya ada di sampingnya; `configured` boleh file atau folder."""
    if configured:
        path = Path(configured)
        candidates = [path / name for name in NAMES] if path.is_dir() else [path]
    else:
        found = shutil.which("rife-ncnn-vulkan")
        candidates = [Path(found)] if found else []
        candidates += [PROJECT_ROOT.parent / "tools" / "rife" / name for name in NAMES]
    return next((p for p in candidates if p.is_file() and (p.parent / MODEL).is_dir()), None)


def rife_runner(binary: Path) -> Runner:
    def run(in_dir: Path, out_dir: Path, target: int) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            [str(binary), "-i", str(in_dir), "-o", str(out_dir), "-m", str(binary.parent / MODEL), "-n", str(target)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if result.returncode != 0:
            raise RuntimeError(f"rife-ncnn-vulkan exit {result.returncode}: {result.stderr.strip()[-300:]}")
        got = len(list(out_dir.glob("*.png")))
        if got != target:
            raise RuntimeError(f"rife-ncnn-vulkan bikin {got} frame, harusnya {target}")
    return run
