"""Posisi subjek per shot (OWLv2) dalam koordinat layar 1080x1920, buat panah/lingkaran (spec Fase 3C-1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from faktacuil.ffmpeg import extract_frame
from faktacuil.media import screen_box  # noqa: F401  (dipakai test + modul lain lewat overlay)
from faktacuil.shots import beat_subjects
from faktacuil.steps.timeline import (
    FPS,
    OVERLAY_DELAY_FRAMES,
    OVERLAY_END_GAP_FRAMES,
    OVERLAY_MIN_FRAMES,
)
from faktacuil.store import RunPaths, read_json, write_json_atomic

MIN_SCORE = 0.12
MIN_VALID = 0.5
SAMPLE_EVERY_S = 1.0
DETECT_WIDTH = 960
# Shot lebih pendek dari ini pasti nggak dapat overlay di timeline, jadi nggak usah dideteksi (±3.8 detik/frame).
MIN_SHOT_S = (OVERLAY_DELAY_FRAMES + OVERLAY_END_GAP_FRAMES + OVERLAY_MIN_FRAMES) / FPS


def fill_points(points: list[dict | None]) -> list[dict] | None:
    """Titik hilang diisi titik valid terdekat. None kalau titik valid kurang dari setengah."""
    valid = [i for i, p in enumerate(points) if p]
    if not points or len(valid) < MIN_VALID * len(points):
        return None
    return [dict(points[min(valid, key=lambda v: abs(v - i))]) for i in range(len(points))]


def sample_times(kind: str, duration_s: float) -> list[float]:
    if kind != "video":
        return [0.0]
    times = []
    t = SAMPLE_EVERY_S / 2
    while t < duration_s:
        times.append(round(t, 3))
        t += SAMPLE_EVERY_S
    return times or [round(duration_s / 2, 3)]


KEYWORD_WORDS = 2  # keyword panjang ("giant bird radio tower cgi") bikin OWLv2 nangkep benda lain; "giant bird" pas


def shot_query(clip: dict, beats: list[dict], subjects: list[str | None], plan: dict | None,
               prefer_plan: bool = False) -> str | None:
    """Query OWLv2 buat 1 klip. prefer_plan: keyword Inggris dari plan didahulukan (dipakai FaktaCuil)."""
    if not prefer_plan and subjects[clip["beat"]]:
        return subjects[clip["beat"]]
    keyword = None
    if plan:
        for shot in plan.get("shots", []):
            if shot["index"] == clip["index"] and shot.get("keywords", {}).get("en"):
                keyword = shot["keywords"]["en"][0]
                break
    if keyword is None:
        queries = beats[clip["beat"]].get("queries") or []
        keyword = queries[0] if queries else None
    if keyword is None and subjects[clip["beat"]]:
        return subjects[clip["beat"]]  # plan nggak punya keyword: pakai subjek beat
    return " ".join(keyword.split()[:KEYWORD_WORDS]) if keyword else None


def _detect(paths: RunPaths, clip: dict, source: Path, query: str, detector: Any, fg_min_ratio: float) -> list[dict] | None:
    times = sample_times(clip["kind"], clip["end_s"] - clip["start_s"])
    found: list[dict | None] = []
    for i, t in enumerate(times):
        image = source if clip["kind"] != "video" else extract_frame(
            source, t, paths.root / "overlay" / f"{Path(clip['file']).stem}_{i:02d}.jpg", width=DETECT_WIDTH)
        hit = detector.best_box(image, query)
        if hit and hit[0] >= MIN_SCORE:
            x, y, w, h = screen_box(hit[1], clip["width"], clip["height"], fg_min_ratio=fg_min_ratio)
            found.append({"x": x, "y": y, "w": w, "h": h})
        else:
            found.append(None)
    filled = fill_points(found)
    return [{"t": t, "x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"]} for p, t in zip(filled, times)] if filled else None


def prepare_overlays(
    paths: RunPaths, clips: dict, script: dict, plan: dict | None, detector: Any, *, fg_min_ratio: float,
    log: Callable[[str], None], first_only: bool = False,
) -> dict[str, dict]:
    """{file: {"key", "points": [{"t", "x", "y", "w", "h"}] | None}}. Hasil di-cache di overlays.json.

    first_only: cuma shot pertama (dipakai FaktaCuil buat panah pembuka), biar deteksi nggak makan waktu 11x.
    """
    beats = script["beats"]
    subjects = beat_subjects(beats)
    cache_path = paths.root / "overlays.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    store = dict(cache)  # klip yang dilewat run ini hasil deteksinya tetap disimpan
    out: dict[str, dict] = {}
    shots = clips["shots"]
    for position, clip in enumerate(shots):
        if first_only and position != 0:
            continue
        query = shot_query(clip, beats, subjects, plan, prefer_plan=first_only)
        source = paths.root / clip["file"]
        if not query or not source.exists():
            continue
        if clip["end_s"] - clip["start_s"] < MIN_SHOT_S:
            continue
        stat = source.stat()
        key = f"{stat.st_size}-{stat.st_mtime_ns}-{fg_min_ratio}-{query}"  # posisi layar ikut fg_min_ratio
        if cache.get(clip["file"], {}).get("key") == key:
            out[clip["file"]] = cache[clip["file"]]
            continue
        try:
            points = _detect(paths, clip, source, query, detector, fg_min_ratio)
        except Exception as exc:  # 1 klip gagal jangan bikin hasil klip lain ikut hilang
            log(f"[timeline] overlay {clip['file']} dilewat: {type(exc).__name__}: {exc}")
            continue
        out[clip["file"]] = store[clip["file"]] = {"key": key, "points": points}
        write_json_atomic(cache_path, store)  # simpan tiap klip: deteksi mahal, jangan sampai keulang
        log(f"[timeline] overlay {clip['file']} ({query}): " + (f"{len(points)} titik" if points else "subjek nggak kedeteksi, tanpa panah"))
    write_json_atomic(cache_path, store)
    return out
