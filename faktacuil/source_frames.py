"""Kartu frame source buat brief: deteksi potongan shot di source, 2 frame per shot (dipakai step plan)."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Callable

from faktacuil.errors import PipelineError
from faktacuil.ffmpeg import extract_frame, probe
from faktacuil.scenes import detect_cuts, merge_cuts, segments
from faktacuil.store import RunPaths

REF_FRAMES_PER_SHOT = 2
MAX_SOURCE_SHOTS = 60
REF_EDGE = 0.15  # frame nggak diambil di 15% pinggir shot, biar nggak kena transisi


def _spread(n: int, cap: int) -> list[int]:
    """Semua index kalau muat; selain itu `cap` index yang nyebar rata dari shot pertama sampai terakhir."""
    if n <= cap:
        return list(range(n))
    if cap <= 1:
        return [0]
    return [round(i * (n - 1) / (cap - 1)) for i in range(cap)]


def source_shot_frames(
    paths: RunPaths, source: dict, download_source: Callable[[str, Path], Path],
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Frame referensi dari shot source: cut detection seluruh source, 2 frame acak per shot, seed video_id.

    Cuma hiasan: download/deteksi gagal = `[]` + log, 1 shot gagal = shot itu dilewat.
    """
    src = paths.source_mp4
    paths.root.mkdir(parents=True, exist_ok=True)
    try:
        if not src.exists():
            download_source(source["video_id"], src)
        total = probe(src, "source")["duration_s"] or 0.0
        segs = segments(merge_cuts(detect_cuts(src, total)), total)
    except Exception as exc:
        message = exc.message if isinstance(exc, PipelineError) else f"{type(exc).__name__}: {exc}"
        log(f"[plan] frame referensi source dilewat: {message.splitlines()[0][:160]}")
        return []
    rng = random.Random(source["video_id"])
    out = []
    for index in _spread(len(segs), MAX_SOURCE_SHOTS):
        start, end = segs[index]
        length = end - start
        times = sorted(rng.uniform(start + REF_EDGE * length, end - REF_EDGE * length)
                       for _ in range(REF_FRAMES_PER_SHOT))
        frames = []
        try:
            for k, t in enumerate(times):
                t = min(t, max(0.0, total - 0.05))
                dest = paths.plan_dir / f"ref_{index + 1:02d}_{k}.jpg"
                extract_frame(src, t, dest)
                frames.append({"file": dest.relative_to(paths.root).as_posix(), "t": round(t, 2)})
        except Exception as exc:
            log(f"[plan] frame shot source {index + 1} dilewat: {str(exc).splitlines()[0][:160]}")
            continue
        out.append({"index": index, "start_s": start, "end_s": end, "frames": frames})
    return out
