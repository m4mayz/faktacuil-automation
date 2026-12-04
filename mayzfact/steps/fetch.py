"""Step fetch (mode manual): link/file per kelompok konteks → potongan terbaik per shot → clips.json (spec metode manual 5 + 10)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from mayzfact.cta_background import reuse_backgrounds
from mayzfact.embed import Encoder, mean_unit
from mayzfact.errors import AwaitingInput, PipelineError
from mayzfact.ffmpeg import normalize_video, probe, sample_frames
from mayzfact.manual.links import (
    link_kind,
    load_links,
    missing_groups,
    missing_shots,
    same_clip,
)
from mayzfact.manual.obtain import cache_key, media_kind
from mayzfact.media import downscale_factor
from mayzfact.photo import normalize_photo
from mayzfact.rife import Runner
from mayzfact.store import RunPaths, write_json_atomic

LOW_TEXT_SCORE = 0.10
LOW_IMAGE_SCORE = 0.60
SAMPLE_EVERY_S = 0.5
SAMPLE_MAX_S = 60.0
TAIL_S = 0.2  # normalize_local motong durasi shot + 0.2 detik


@dataclass
class Source:
    """1 video atau 1 foto dari link/file kelompok, plus embedding-nya."""

    entry: dict
    kind: str
    path: Path
    vectors: np.ndarray  # video: 1 per frame sample; foto: 1 baris
    times: list[float] = field(default_factory=list)
    total_s: float = 0.0
    used: list[tuple[float, float]] = field(default_factory=list)  # video: window terpakai; foto: isi = sudah dipakai


def _message(exc: Exception) -> str:
    return exc.message if isinstance(exc, PipelineError) else f"{type(exc).__name__}: {exc}"


def normalize_local(
    index: int, start_s: float, end_s: float, raw: Path, kind: str, offset_s: float, paths: RunPaths, fg_min_ratio: float,
    speed: float = 1.0, audio: bool = False, fps: int = 30, rife: Runner | None = None
) -> dict:
    """File lokal → clips/shot_XX. Video dipotong di sekitar offset_s (tengah window source), dibatasi biar nggak lewat ujung file."""
    duration_s = end_s - start_s
    src_s = duration_s * speed if kind == "video" else duration_s  # foto: speed diabaikan
    try:
        if kind == "video":
            info = probe(raw, "clips")
            total = info["duration_s"] or 0.0
            if total < src_s + 0.2:
                raise PipelineError("clips", f"video cuma {total:.1f} detik, shot butuh {src_s:.1f}")
            start = min(max(0.0, offset_s - src_s / 2), total - src_s - 0.2)
            dest = paths.clips_dir / f"shot_{index + 1:02d}.mp4"
            reason = normalize_video(raw, dest, start_s=start, duration_s=src_s + 0.2,
                                     scale=downscale_factor(info["width"], info["height"], fg_min_ratio), speed=speed,
                                     audio=audio, fps=fps, rife=rife)
            out = probe(dest, "clips")
            width, height = out["width"], out["height"]
        else:
            dest = paths.clips_dir / f"shot_{index + 1:02d}.jpg"
            width, height = normalize_photo(raw, dest, fg_min_ratio=fg_min_ratio)
    except (OSError, ValueError, KeyError) as exc:
        raise PipelineError("clips", f"{raw.name} gagal diproses: {exc}") from exc
    out = {"kind": kind, "file": f"clips/{dest.name}", "width": width, "height": height}
    if kind == "video" and fps > 30:
        out["interpolated"] = reason is None
        if reason:
            out["interpolate_note"] = reason
    return out


def _target(shot: dict, paths: RunPaths, encoder: Encoder) -> tuple[np.ndarray, float]:
    # Semua shot punya ref_frames (buat Akmal milih link), tapi cuma hook yang niru footage source,
    # jadi cuma hook yang dicocokin pakai gambar. Shot lain pakai keywords.
    if shot.get("hook_segment") is not None and shot.get("ref_frames"):
        return mean_unit(encoder.images([paths.root / f for f in shot["ref_frames"]])), LOW_IMAGE_SCORE
    kws = (shot.get("keywords") or {}).get("en") or []
    if kws:
        return mean_unit(encoder.texts(kws)), LOW_TEXT_SCORE
    text = shot.get("subject") or shot.get("text") or "nature"
    return encoder.texts([text])[0], LOW_TEXT_SCORE


def _window_start(center: float, duration: float, total: float) -> float:
    """Sama persis dengan aturan clamp di normalize_local."""
    return min(max(0.0, center - duration / 2), total - duration - TAIL_S)


def _sources(entry: dict, files: list[Path], paths: RunPaths, encoder: Encoder) -> list[Source]:
    kinds = [(f, media_kind(f)) for f in files]
    videos = [f for f, k in kinds if k == "video"]
    photos = [f for f, k in kinds if k == "photo"]
    pick = entry.get("pick")
    if pick and photos:
        if pick > len(photos):
            raise PipelineError("fetch", f"post ini cuma punya {len(photos)} foto, tapi diminta #{pick}")
        photos = [photos[pick - 1]]
    if videos:
        video = videos[0]
        frames = sample_frames(video, paths.plan_dir / "fetch" / video.stem, every_s=SAMPLE_EVERY_S, max_s=SAMPLE_MAX_S)
        if not frames:
            raise PipelineError("fetch", "video-nya nggak punya frame yang bisa dibaca")
        total = probe(video, "fetch")["duration_s"] or 0.0
        return [Source(entry, "video", video, encoder.images([p for _, p in frames]), [t for t, _ in frames], total)]
    if photos:
        vectors = encoder.images(photos)
        return [Source(entry, "photo", photo, vectors[i:i + 1]) for i, photo in enumerate(photos)]
    raise PipelineError("fetch", "file-nya bukan video/gambar yang bisa dibaca")


def _score_at(source: Source, target: np.ndarray, t: float) -> float:
    """Kemiripan frame sample terdekat dari detik t (video) sama target. Cuma buat info + peringatan skor rendah."""
    return float((source.vectors @ target)[int(np.argmin(np.abs(np.array(source.times) - t)))])


def _first_free(source: Source, duration: float) -> float | None:
    """Detik mulai pertama dari 0 yang belum pernah tampil (D-042). None kalau nggak ada sisa atau video kependekan."""
    start = 0.0
    for used_start, used_end in sorted(source.used):
        if start + duration + TAIL_S <= used_start:
            break
        start = max(start, used_end)
    return start if start + duration + TAIL_S <= source.total_s + 1e-6 else None


def _best(sources: list[Source], target: np.ndarray, duration: float, used_sources: bool) -> tuple[Source, float, float] | None:
    """(source, skor, detik mulai) terbaik dari yang belum pernah tampil.

    Potongan yang udah tampil nggak pernah dipakai lagi: foto yang udah kepakai dilewat, window video nggak boleh overlap.
    used_sources=False: cuma video/foto yang belum kepakai sama sekali. True: boleh bagian lain dari video yang udah kepakai.
    """
    best: tuple[Source, float, float] | None = None
    for source in sources:
        if source.used and (not used_sources or source.kind == "photo"):
            continue
        sims = source.vectors @ target
        if source.kind == "photo":
            options = [(float(sims[0]), 0.0)]
        else:
            if source.total_s < duration + TAIL_S:
                continue
            options = []
            for t, sim in zip(source.times, sims):
                start = _window_start(t, duration, source.total_s)
                end = start + duration + TAIL_S
                if any(start < u_end and u_start < end for u_start, u_end in source.used):
                    continue
                options.append((float(sim), start))
        for score, start in options:
            if best is None or score > best[1]:
                best = (source, score, start)
    return best


class Progress:
    """fetch_progress.json: dibaca halaman brief tiap 2 detik buat nampilin progres fetch."""

    MAX_LOG = 40

    def __init__(self, path: Path, links_total: int, shots_total: int, log: Callable[[str], None]) -> None:
        self.path = path
        self._log = log
        self.data = {"state": "running", "current": "", "links_done": 0, "links_total": links_total,
                     "shots_done": 0, "shots_total": shots_total, "log": []}
        self.save()

    def save(self) -> None:
        try:
            write_json_atomic(self.path, self.data)
        except OSError:  # cuma buat tampilan, jangan sampai bikin fetch gagal
            pass

    def update(self, **fields: Any) -> None:
        self.data.update(fields)
        self.save()

    def log(self, line: str) -> None:
        self._log(line)
        self.data["log"] = (self.data["log"] + [line])[-self.MAX_LOG:]
        self.save()


def _finish(clips: list[dict], fps: int, progress: Progress) -> dict:
    """Isi clips.json; fallback RIFE dicatat satu baris biar agent bisa lapor ke Akmal."""
    cut = [c for c in clips if "interpolated" in c and not c.get("reused")]
    failed = [c for c in cut if not c["interpolated"]]
    if failed:
        notes = "; ".join(sorted({c.get("interpolate_note", "") for c in failed}))
        progress.log(f"[fetch] RIFE nggak dipakai di {len(failed)} dari {len(cut)} shot: {notes}")
    return {"fps": fps, "shots": sorted(clips, key=lambda clip: clip["index"])}


def _continuous(group: dict, shots: list[dict], source: Source, paths: RunPaths, encoder: Encoder,
                fg_min_ratio: float, progress: Progress, fps: int = 30, rife: Runner | None = None) -> dict | None:
    """Hook dengan 1 video: diputer nyambung sepanjang semua shot hook, nggak dipotong-potong.

    Titik mulai = kolom Mulai, kalau kosong detik 0 (D-042). Skor = rata-rata kemiripan tengah tiap shot vs ref-nya,
    cuma buat info. None kalau video-nya kependekan, nanti balik ke cara potong per shot.
    """
    first, last = shots[0]["start_s"], shots[-1]["end_s"]
    span = last - first
    if source.total_s < span + TAIL_S:
        return None
    if source.entry.get("start_s") is not None:
        start = min(max(0.0, float(source.entry["start_s"])), max(0.0, source.total_s - span - TAIL_S))
        score = 1.0
    else:
        start = 0.0
        score = float(np.mean([_score_at(source, _target(shot, paths, encoder)[0], (shot["start_s"] + shot["end_s"]) / 2 - first)
                               for shot in shots]))
    source.used.append((start, start + span + TAIL_S))
    head = shots[0]
    volume = source.entry.get("volume")  # semua shot hook entry-nya sama, jadi volumenya juga sama
    out = normalize_local(head["index"], first, last, source.path, "video", start + span / 2, paths, fg_min_ratio,
                          audio=volume is not None, fps=fps, rife=rife)
    url = source.entry.get("url")
    progress.data["shots_done"] += len(shots)
    progress.log(f"[fetch] shot {head['index'] + 1}-{shots[-1]['index'] + 1} ({group['label']}): 1 video nyambung, skor {score:.3f} dari detik {start:.1f}")
    return {
        "index": head["index"], "beat": head["beat"], "start_s": first, "end_s": last, **out,
        "provider": link_kind(url) if url else "upload",
        "provider_id": cache_key(url) if url else Path(source.entry["file"]).name,
        "page_url": url or source.entry["file"], "author": "", "query": "manual",
        "match": round(score, 4), "hook_segment": head["hook_segment"], "source_s": round(start, 2),
        **({"volume": volume} if volume is not None else {}),
    }


def _run_group(group: dict, shots: list[dict], entries: list[dict], obtain: Callable[[dict, Path], list[Path]],
               paths: RunPaths, encoder: Encoder, fg_min_ratio: float, progress: Progress,
               shown: dict[Path, list[tuple[float, float]]], fps: int = 30,
               rife: Runner | None = None) -> tuple[list[dict], list[str]]:
    sources: list[Source] = []
    errors = []
    for line, entry in enumerate(entries, 1):
        progress.update(current=f"{group['label']}: download baris {line}/{len(entries)}")
        try:
            sources += _sources(entry, obtain(entry, paths.root), paths, encoder)
            progress.log(f"[fetch] {group['label']} baris {line}: siap")
        except Exception as exc:  # 1 link gagal = kelompok gagal, tapi baris lain tetap dicek biar semua error kelihatan
            errors.append(f"baris {line} ({entry.get('url') or entry.get('file')}): {_message(exc)[:200]}")
            progress.log(f"[fetch] {group['label']} baris {line}: GAGAL {_message(exc).splitlines()[0][:120]}")
        progress.update(links_done=progress.data["links_done"] + 1)
    if errors:
        raise PipelineError("fetch", "; ".join(errors))
    for source in sources:  # catatan "udah tampil" dibagi per file, jadi link yang sama di kelompok lain ikut kehitung
        source.used = shown.setdefault(source.path, [])
    clips, warnings = [], []
    progress.update(current=f"{group['label']}: milih potongan")
    if group["id"] == "hook" and len(sources) == 1 and sources[0].kind == "video":
        clip = _continuous(group, shots, sources[0], paths, encoder, fg_min_ratio, progress, fps, rife)
        if clip is not None:
            return [clip], warnings
    for shot in shots:
        number = shot["index"] + 1
        duration = shot["end_s"] - shot["start_s"]
        target, low = _target(shot, paths, encoder)
        chosen = None
        if len(sources) == 1 and sources[0].entry.get("start_s") is not None and sources[0].kind == "video":
            c_start = float(sources[0].entry["start_s"])
            clamped = min(max(0.0, c_start), max(0.0, sources[0].total_s - duration - TAIL_S))
            chosen = (sources[0], 1.0, clamped)
        if chosen is None:
            chosen = _best(sources, target, duration, used_sources=False)
            if chosen is None:
                chosen = _best(sources, target, duration, used_sources=True)
                if chosen is None:
                    raise PipelineError("fetch", f"shot {number}: klip di kelompok ini udah kepakai semua (atau kependekan), tambah link lagi")
                warnings.append(f"shot {number} pakai bagian lain dari video yang udah kepakai")
        source, score, start = chosen
        source.used.append((start, start + duration + TAIL_S))
        if source.entry.get("start_s") is None and score < low:
            warnings.append(f"shot {number} skor rendah ({score:.2f})")
        out = normalize_local(shot["index"], shot["start_s"], shot["end_s"], source.path, source.kind,
                              start + duration / 2, paths, fg_min_ratio, fps=fps, rife=rife)
        url = source.entry.get("url")
        clips.append({
            "index": shot["index"], "beat": shot["beat"], "start_s": shot["start_s"], "end_s": shot["end_s"], **out,
            "provider": link_kind(url) if url else "upload",
            "provider_id": cache_key(url) if url else Path(source.entry["file"]).name,
            "page_url": url or source.entry["file"], "author": "", "query": "manual",
            "match": round(score, 4), "hook_segment": shot["hook_segment"], "source_s": round(start, 2),
        })
        progress.data["shots_done"] += 1
        progress.log(f"[fetch] shot {number} ({group['label']}): {source.kind} skor {score:.3f} dari detik {start:.1f}")
    return clips, warnings


def run_fetch(
    paths: RunPaths,
    plan: dict,
    *,
    obtain: Callable[[dict, Path], list[Path]],
    encoder: Encoder | Any,
    fg_min_ratio: float,
    log: Callable[[str], None] = print,
    fps: int = 30,
    rife: Runner | None = None,
) -> dict:
    links = load_links(paths.links_json)
    paths.clips_dir.mkdir(parents=True, exist_ok=True)
    for old in paths.clips_dir.glob("shot_*"):
        old.unlink()
    shots = {shot["index"]: shot for shot in plan["shots"]}
    shown: dict[Path, list[tuple[float, float]]] = {}
    clips: list[dict] = []
    problems: list[str] = []

    if "shots" in links:
        missing = set(missing_shots(plan, links))
        shots_data = links.get("shots", {})
        links_total = len(shots_data)
        progress = Progress(paths.fetch_progress_json, links_total, len(plan["shots"]), log)
        group_status: dict[str, dict] = {}
        shot_status: dict[str, dict] = {}
        obtain_cache: dict[str, list[Path]] = {}

        def get_files(entry: dict) -> list[Path]:
            key = entry.get("url") or entry.get("file") or str(entry)
            if key not in obtain_cache:
                obtain_cache[key] = obtain(entry, paths.root)
            return obtain_cache[key]

        try:
            # Lanjutan klip nyambung lintas kelompok: shot terakhir hook dan shot pertama kelompok berikutnya bisa link yang sama.
            prev_entry = None
            prev_source = None
            prev_end_time = 0.0
            for group in plan["groups"]:
                gid = group["id"]
                g_shots = [shots[i] for i in group["shots"]]
                if group.get('auto_cta'):
                    continue  # background diisi dari hasil non-CTA, bukan input manual
                g_missing = [s for s in g_shots if s["index"] in missing]
                if g_missing:
                    for s in g_missing:
                        shot_status[str(s["index"])] = {"state": "missing", "message": "belum diisi"}
                        problems.append(f"shot {s['index'] + 1}")
                    group_status[gid] = {"state": "missing", "message": f"{len(g_missing)} shot belum diisi"}
                    prev_entry = prev_source = None  # ada shot yang bolong, jangan nyambung lewat celah
                    continue

                if gid == "hook" and len(g_shots) > 1:
                    def clip_of(entry: dict | None) -> dict:  # SFX kustom bukan bagian dari klipnya
                        return {k: v for k, v in (entry or {}).items() if k != "sfx"}

                    first_entry = shots_data[str(g_shots[0]["index"])]
                    if all(clip_of(shots_data.get(str(s["index"]))) == clip_of(first_entry) for s in g_shots):
                        try:
                            srcs = _sources(first_entry, get_files(first_entry), paths, encoder)
                            if len(srcs) == 1 and srcs[0].kind == "video":
                                for src in srcs:
                                    src.used = shown.setdefault(src.path, [])
                                clip = _continuous(group, g_shots, srcs[0], paths, encoder, fg_min_ratio, progress,
                                                   fps, rife)
                                if clip is not None:
                                    clips.append(clip)
                                    group_status[gid] = {"state": "ok", "message": ""}
                                    for s in g_shots:
                                        shot_status[str(s["index"])] = {"state": "ok", "message": ""}
                                    prev_entry, prev_source = first_entry, srcs[0]
                                    prev_end_time = clip["source_s"] + clip["end_s"] - clip["start_s"]
                                    continue
                        except Exception:
                            pass

                group_failed = False
                group_warnings = []

                for s in g_shots:
                    s_idx = s["index"]
                    s_key = str(s_idx)
                    entry = shots_data[s_key]
                    progress.update(current=f"{group['label']}: shot {s_idx + 1}")
                    try:
                        files = get_files(entry)
                        sources = _sources(entry, files, paths, encoder)
                        for src in sources:
                            src.used = shown.setdefault(src.path, [])

                        target, low = _target(s, paths, encoder)
                        speed = float(entry.get("speed") or 1) if sources and sources[0].kind == "video" else 1.0
                        duration = (s["end_s"] - s["start_s"]) * speed
                        warn = []
                        chosen = None

                        # Jika Akmal menentukan custom timestamp manual di link (@start atau @start-end)
                        if entry.get("start_s") is not None and sources and sources[0].kind == "video":
                            v_source = sources[0]
                            c_start = float(entry["start_s"])
                            clamped = min(max(0.0, c_start), max(0.0, v_source.total_s - duration - TAIL_S))
                            chosen = (v_source, 1.0, clamped)
                        # Jika shot ini pakai entry video yang persis sama dengan shot sebelumnya di grup ini
                        # Link sama kayak shot sebelumnya (detik mulai cuma di shot pertama): lanjut nyambung
                        elif (prev_entry and entry.get("url") and same_clip(prev_entry, entry) and prev_source
                              and prev_source.kind == "video"):
                            cont_start = prev_end_time
                            cont_end = cont_start + duration + TAIL_S
                            if cont_end <= prev_source.total_s + 1e-4:
                                chosen = (prev_source, 1.0, cont_start)

                        # Mulai kosong: video dari detik 0, atau bagian pertama yang belum tampil (D-042, bukan SigLIP)
                        if chosen is None and sources and sources[0].kind == "video":
                            video = sources[0]
                            start = _first_free(video, duration)
                            if start is None and video.total_s >= duration + TAIL_S:
                                start = 0.0
                                warn.append("video-nya udah kepakai semua, diulang dari detik 0")
                            if start is not None:
                                chosen = (video, _score_at(video, target, start + duration / 2), start)

                        if chosen is None:
                            chosen = _best(sources, target, duration, used_sources=False)
                            if chosen is None:
                                chosen = _best(sources, target, duration, used_sources=True)
                                if chosen is None:
                                    raise PipelineError("fetch", f"klip shot {s_idx + 1} udah kepakai semua atau kependekan")
                                warn.append("pakai bagian lain dari video yang udah kepakai")
                        source, score, start = chosen
                        source.used.append((start, start + duration + TAIL_S))
                        prev_entry = entry
                        prev_source = source
                        prev_end_time = start + duration
                        if entry.get("start_s") is None and score < low:
                            warn.append(f"skor rendah ({score:.2f})")

                        # Shot di-unmute di brief: audio klip ikut dipotong, volumenya dipakai Remotion.
                        volume = entry.get("volume") if source.kind == "video" else None
                        out = normalize_local(s["index"], s["start_s"], s["end_s"], source.path, source.kind,
                                              start + duration / 2, paths, fg_min_ratio, speed=speed,
                                              audio=volume is not None, fps=fps, rife=rife)
                        url = source.entry.get("url")
                        clips.append({
                            "index": s["index"], "beat": s["beat"], "start_s": s["start_s"], "end_s": s["end_s"],
                            "speed": speed, **out, **({"volume": volume} if volume is not None else {}),
                            "provider": link_kind(url) if url else "upload",
                            "provider_id": cache_key(url) if url else Path(source.entry["file"]).name,
                            "page_url": url or source.entry["file"], "author": "", "query": "manual",
                            "match": round(score, 4), "hook_segment": s["hook_segment"], "source_s": round(start, 2),
                        })
                        progress.data["shots_done"] += 1
                        progress.log(f"[fetch] shot {s_idx + 1} ({group['label']}): {source.kind} skor {score:.3f} dari detik {start:.1f}")
                        msg = "; ".join(warn)
                        shot_status[s_key] = {"state": "ok", "message": msg}
                        if msg:
                            group_warnings.append(f"shot {s_idx + 1}: {msg}")
                    except Exception as exc:
                        group_failed = True
                        problems.append(f"shot {s_idx + 1}")
                        shot_status[s_key] = {"state": "error", "message": _message(exc)[:600]}
                        progress.log(f"[fetch] shot {s_idx + 1} ({group['label']}): GAGAL {_message(exc).splitlines()[0][:160]}")

                if group_failed:
                    group_status[gid] = {"state": "error", "message": "ada shot yang gagal"}
                else:
                    group_status[gid] = {"state": "ok", "message": "; ".join(group_warnings)}

            automatic = reuse_backgrounds([s for s in plan['shots'] if s.get('auto_cta')], clips, paths)
            clips += automatic
            progress.data['shots_done'] += len(automatic)
            for s in automatic:
                shot_status[str(s['index'])] = {'state': 'auto', 'message': 'background video sebelumnya / fallback warna'}
            for g in plan['groups']:
                if g.get('auto_cta'):
                    group_status[g['id']] = {'state': 'auto', 'message': 'tanpa link baru'}
            write_json_atomic(paths.links_status_json, {"groups": group_status, "shots": shot_status})
            if problems:
                progress.update(state="awaiting", current="")
                raise AwaitingInput(
                    "fetch", f"{len(problems)} shot perlu diisi/diganti: {', '.join(problems)}. Buka: mayzfact brief {paths.root.name}"
                )
            data = _finish(clips, fps, progress)
            write_json_atomic(paths.clips_json, data)
            progress.update(state="done", current="")
        finally:
            if progress.data["state"] == "running":
                progress.update(state="failed", current="")
        return data

    missing = set(missing_groups(plan, links))
    status = {}
    shot_status = {}
    links_total = sum(len(links["groups"].get(g["id"], [])) for g in plan["groups"])
    progress = Progress(paths.fetch_progress_json, links_total, len(plan["shots"]), log)
    try:
        for group in plan["groups"]:
            gid = group["id"]
            if gid in missing:
                status[gid] = {"state": "missing", "message": "belum diisi"}
                problems.append(group["label"])
                continue
            if group.get('auto_cta'):
                status[gid] = {'state': 'auto', 'message': 'tanpa link baru'}
                continue
            try:
                group_clips, warnings = _run_group(group, [shots[i] for i in group["shots"]], links["groups"][gid],
                                                   obtain, paths, encoder, fg_min_ratio, progress, shown, fps, rife)
            except Exception as exc:
                status[gid] = {"state": "error", "message": _message(exc)[:600]}
                problems.append(group["label"])
                progress.log(f"[fetch] {group['label']}: {_message(exc).splitlines()[0][:160]}")
                continue
            clips += group_clips
            status[gid] = {"state": "ok", "message": "; ".join(warnings)}
        automatic = reuse_backgrounds([s for s in plan['shots'] if s.get('auto_cta')], clips, paths)
        clips += automatic
        progress.data['shots_done'] += len(automatic)
        for shot in plan["shots"]:
            s_gid = shot.get("group")
            shot_status[str(shot["index"])] = status.get(s_gid, {"state": "ok", "message": ""})
        write_json_atomic(paths.links_status_json, {"groups": status, "shots": shot_status})
        if problems:
            progress.update(state="awaiting", current="")
            raise AwaitingInput(
                "fetch", f"{len(problems)} kelompok perlu diisi/diganti: {', '.join(problems)}. Buka: mayzfact brief {paths.root.name}"
            )
        data = _finish(clips, fps, progress)
        write_json_atomic(paths.clips_json, data)
        progress.update(state="done", current="")
    finally:
        if progress.data["state"] == "running":
            progress.update(state="failed", current="")
    return data
