"""Wrapper tipis ffmpeg/ffprobe."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from faktacuil.errors import PipelineError
from faktacuil.store import tmp_path_for


def _run(cmd: list[str], step: str) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise PipelineError(step, f"{cmd[0]} gagal:\n{result.stderr[-1500:]}")
    return result.stdout


def probe(path: Path, step: str) -> dict:
    """Ukuran stream video pertama (kalau ada) + durasi file."""
    out = _run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", str(path)],
        step,
    )
    data = json.loads(out)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    duration = data.get("format", {}).get("duration")
    return {
        "width": video.get("width"),
        "height": video.get("height"),
        "duration_s": float(duration) if duration not in (None, "N/A") else None,
    }


def audio_duration(path: Path) -> float:
    duration = probe(path, "tts")["duration_s"]
    if not duration:
        raise PipelineError("tts", f"Durasi {path.name} nggak kebaca.")
    return duration


def _has_audio(path: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(out.stdout.strip())


def _source_fps(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=avg_frame_rate,r_frame_rate", "-of", "json", str(path)], capture_output=True, text=True)
    stream = (json.loads(out.stdout or "{}").get("streams") or [{}])[0]
    rates = []
    for key in ("avg_frame_rate", "r_frame_rate"):
        num, _, den = str(stream.get(key, "0/0")).partition("/")
        try:
            value = float(num) / float(den or 1)
        except (ValueError, ZeroDivisionError):
            continue
        if 0 < value <= 240:
            rates.append(value)
    # VFR dengan bagian diam lama punya avg jauh di bawah rate geraknya; ambil yang lebih rapat biar frame asli nggak kebuang.
    return max(rates, default=30.0)


def _audio_args(src: Path, audio: bool, speed: float, index: int) -> list[str]:
    if not (audio and _has_audio(src)):
        return ["-an"]
    args = ["-map", f"{index}:a:0", "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "48000"]
    if speed != 1:
        args += ["-af", f"atempo={speed:.6f}"]  # nada tetap, durasi ikut padat kayak setpts
    return args


def normalize_video(src: Path, dest: Path, *, start_s: float, duration_s: float, scale: float,
                    speed: float = 1.0, audio: bool = False, fps: int = 30,
                    rife: Callable[[Path, Path, int], None] | None = None) -> str | None:
    """Potong, ubah ke `fps` H.264 yuv420p, resize pakai faktor `scale` (dimensi dibikin genap). Audio dibuang
    kecuali `audio` (shot di-unmute di brief).

    `duration_s` = detik source yang dibaca; `speed` ≠ 1 bikin output jadi `duration_s / speed` detik (setpts).
    Kalau source kurang rapat buat `fps`, frame sisipan dibikin `rife`. Balikin alasan kalau jatuh ke frame dobel.
    """
    resize = f"scale=trunc(iw*{scale:.6f}/2)*2:trunc(ih*{scale:.6f}/2)*2:flags=lanczos"
    out_s = duration_s / speed
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = tmp_path_for(dest)
    encode = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-movflags", "+faststart"]
    reason = None
    if fps > 30:
        native = _source_fps(src)
        if native * speed < fps - 0.5:
            reason = "RIFE nggak ketemu" if rife is None else _interpolate(
                src, tmp, rife, start_s=start_s, duration_s=duration_s, out_s=out_s, native=native, resize=resize,
                fps=fps, speed=speed, audio=audio, encode=encode)
            if reason is None:
                os.replace(tmp, dest)
                return None
    vf = f"{resize},fps={fps},format=yuv420p"
    if speed != 1:
        vf = f"setpts=(PTS-STARTPTS)/{speed:.6f}," + vf
    audio_args = _audio_args(src, audio, speed, 0)
    if audio_args != ["-an"]:
        audio_args = ["-map", "0:v:0", *audio_args]
    _run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{start_s:.3f}", "-i", str(src), "-t", f"{out_s:.3f}",
         *audio_args, "-vf", vf, *encode, str(tmp)],
        "clips",
    )
    os.replace(tmp, dest)
    return reason


# Frame PNG itu RGB; tanpa ini ffmpeg encode pakai matrix BT.601 tanpa tag, jadi warnanya geser dari klip biasa.
BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"]


def _interpolate(src: Path, tmp: Path, rife: Callable[[Path, Path, int], None], *, start_s: float, duration_s: float,
                 out_s: float, native: float, resize: str, fps: int, speed: float, audio: bool,
                 encode: list[str]) -> str | None:
    """Frame source diekstrak di fps aslinya (VFR diratain), disisipin RIFE, terus disusun ulang di `fps`."""
    work = Path(tempfile.mkdtemp(prefix=f".{tmp.stem}-rife-", dir=tmp.parent))
    try:
        frames_in, frames_out = work / "in", work / "out"
        frames_in.mkdir()
        _run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{start_s:.3f}", "-i", str(src), "-t", f"{duration_s:.3f}", "-an",
             "-vf", f"fps={native:.6f},{resize}", str(frames_in / "%08d.png")],
            "clips",
        )
        # Video stream bisa lebih pendek dari durasi file; target ngikutin frame yang ada biar klip nggak jadi slow-mo.
        extracted = len(list(frames_in.glob("*.png")))
        if extracted < 2:
            raise RuntimeError(f"cuma {extracted} frame source")
        rife(frames_in, frames_out, min(round(out_s * fps), round(extracted / native / speed * fps)))
        audio_in = ["-ss", f"{start_s:.3f}", "-t", f"{duration_s:.3f}", "-i", str(src)] if audio and _has_audio(src) else []
        audio_args = _audio_args(src, audio, speed, 1)
        _run(
            ["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", str(frames_out / "%08d.png"), *audio_in,
             "-map", "0:v:0", *audio_args, *BT709, *encode, str(tmp)],
            "clips",
        )
        return None
    except Exception as exc:  # noqa: BLE001 - RIFE/ffmpeg gagal cukup jatuh ke frame dobel, run jalan terus
        return "RIFE gagal: " + " ".join(str(exc).split())[:300]
    finally:
        shutil.rmtree(work, ignore_errors=True)


def extract_frame(src: Path, t: float, dest: Path, width: int = 448) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    _run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
         "-vf", f"scale={width}:-2", "-q:v", "3", str(dest)],
        "hook",
    )
    return dest


def sample_frames(src: Path, dest_dir: Path, *, every_s: float, max_s: float, width: int = 448) -> list[tuple[float, Path]]:
    """Frame tiap every_s detik dari max_s detik pertama. Balikin [(detik, path)]."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    for old in dest_dir.glob("f_*.jpg"):
        old.unlink()
    _run(
        ["ffmpeg", "-y", "-v", "error", "-t", f"{max_s:.3f}", "-i", str(src),
         "-vf", f"fps=1/{every_s},scale={width}:-2", "-q:v", "4", str(dest_dir / "f_%04d.jpg")],
        "hook",
    )
    return [(round(i * every_s, 3), path) for i, path in enumerate(sorted(dest_dir.glob("f_*.jpg")))]
