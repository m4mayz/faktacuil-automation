"""Step tts: bikin voice.mp3 + tts.json. Cuma jalan kalau suara belum ada (aturan kunci, spec 3.4)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Callable, Protocol

from faktacuil.audio import audio_levels
from faktacuil.errors import PipelineError
from faktacuil.ffmpeg import _run, audio_duration
from faktacuil.store import (
    RunPaths,
    read_json,
    tmp_path_for,
    write_bytes_atomic,
    write_json_atomic,
)
from faktacuil.text import script_text, text_hash


VOICE_TARGET_LUFS = -19.5  # rata-rata narasi 8 video FaktaCuil sebelum 2026-12-26
VOICE_MAX_BOOST_DB = 15  # di atas ini noise rekaman ikut kencang


class TTSProvider(Protocol):
    voice_id: str
    model_id: str

    def synthesize(self, text: str) -> tuple[bytes, dict]: ...


def run_tts(
    paths: RunPaths,
    script: dict,
    tts: TTSProvider,
    *,
    log: Callable[[str], None] = print,
    measure: Callable[[Path], float] = audio_duration,
    max_gap_s: float = 0.0,
    voice_speed: float = 1.0,
    target_lufs: float | None = None,
) -> dict:
    text = script_text(script["beats"])
    bind_run = getattr(tts, "bind_run", None)  # provider manual baca file upload dari folder run
    if bind_run is not None:
        bind_run(paths)
    stability = getattr(tts, "stability", None)  # provider lama/fake di test boleh nggak punya
    delivery_tag = getattr(tts, "delivery_tag", "")
    provider = getattr(tts, "provider_name", "elevenlabs")
    identity = getattr(tts, "cache_identity", {"provider": provider, "voice_id": tts.voice_id,
                                              "model_id": tts.model_id, "stability": stability})
    audio_format = getattr(tts, "audio_format", "mp3")
    if audio_format not in ("mp3", "wav"):
        raise PipelineError("tts", "audio_format harus mp3 atau wav.")
    audio_file = f"voice.{audio_format}"
    incoming = paths.root / f"voice.incoming.{audio_format}"
    incoming_meta = paths.root / "tts.incoming.json"
    other_incoming = paths.root / ("voice.incoming.mp3" if audio_format == "wav" else "voice.incoming.wav")
    if other_incoming.exists():
        raise PipelineError("tts", f"Audio {other_incoming.name} sudah tersimpan untuk format lain. Jangan ditimpa.")
    native = paths.root / audio_file
    saved_wav = paths.root / "voice.wav"
    if paths.voice_mp3.exists():
        raise PipelineError("tts", "Audio voice.mp3 sudah tersimpan. Jangan ditimpa.")
    if saved_wav.exists() and (audio_format != "wav" or not incoming_meta.exists() or incoming.exists()):
        raise PipelineError("tts", "Audio voice.wav sudah tersimpan. Jangan ditimpa.")
    if audio_format == "wav" and native.exists() and incoming_meta.exists() and not incoming.exists():
        incoming = native
    # Audio yang udah dibayar disimpan dulu. Kalau langkah setelahnya gagal (mis. ffprobe), run berikutnya
    # pakai ulang file ini selama naskahnya sama, jadi ElevenLabs nggak ditagih dua kali.
    pending = read_json(incoming_meta) if incoming.exists() and incoming_meta.exists() else None
    legacy = pending is not None and "identity" not in pending and provider == "elevenlabs" and not delivery_tag
    if (pending is not None and pending["text_sha256"] == text_hash(text)
            and pending.get("audio_format", "mp3") == audio_format
            and (pending.get("identity") == identity or legacy)):
        log(f"[tts] Pakai audio {provider} yang udah tersimpan ({incoming.name})")
        alignment = pending["alignment"]
    else:
        if incoming.exists() or incoming_meta.exists():
            raise PipelineError("tts", f"Audio/metadata {incoming.name} sudah tersimpan untuk naskah/provider/format lain. "
                                "Jangan ditimpa; pulihkan setting lama atau pindahkan backup sebelum bikin suara baru.")
        if provider == "manual":
            log(f"[tts] Cek suara upload manual + timing kata pakai Whisper lokal ({len(text)} karakter)")
        else:
            log(f"[tts] Kirim {len(text)} karakter ke {provider} (voice {tts.voice_id}, model {tts.model_id}, stability {stability})")
        audio, alignment = tts.synthesize(text)
        write_bytes_atomic(incoming, audio)
        pending = {"text_sha256": text_hash(text), "alignment": alignment, "identity": identity,
                   "voice_id": tts.voice_id, "model_id": tts.model_id, "audio_format": audio_format}
        write_json_atomic(incoming_meta, pending)
    raw_alignment = alignment
    voice_out = incoming
    if incoming == native:
        # WAV udah diproses sebelum konversi MP3 gagal; alignment pending masih mentah.
        saved = read_json(paths.tts_json)
        if any(saved.get(k) != pending.get(k) for k in ("text_sha256", "voice_id", "model_id")):
            raise PipelineError("tts", "Timing voice.wav nggak cocok sama audio tersimpan.")
        alignment = saved["alignment"]
        voice_speed = saved.get("voice_speed", 1.0)
    else:
        normalize = getattr(tts, "normalize_alignment", None)
        if normalize is not None:
            alignment = normalize(text, raw_alignment)
        if max_gap_s > 0 and script.get("narration_mode") == "faktacuil":
            alignment = _apply_pause_rule(incoming, alignment, max_gap_s, log)
        if voice_speed != 1:
            # Ditulis ke file lain: audio incoming tetap mentah, jadi retry nggak mempercepat dua kali.
            voice_out = paths.root / f"voice.sped.{audio_format}"
            alignment = _apply_voice_speed(incoming, voice_out, alignment, voice_speed, log)
        if target_lufs is not None:
            leveled = tmp_path_for(voice_out)
            if _apply_voice_loudness(voice_out, leveled, target_lufs, measure(voice_out), log):
                voice_out = paths.root / f"voice.sped.{audio_format}"
                os.replace(leveled, voice_out)
    data = {
        "provider": provider,
        "text_sha256": text_hash(text),
        "voice_id": pending.get("voice_id", tts.voice_id),
        "model_id": pending.get("model_id", tts.model_id),
        "stability": stability,
        "characters": len(text),
        "duration_s": round(measure(voice_out), 3),
        "alignment": alignment,
        "audio_file": audio_file,
        "voice_speed": voice_speed,
    }
    if delivery_tag:
        data["delivery_tag"] = delivery_tag
        data["raw_alignment"] = raw_alignment
    # tts.json duluan, voice.mp3 terakhir. Keberadaan voice.mp3 = step selesai + naskah dikunci.
    write_json_atomic(paths.tts_json, data)
    if audio_format == "wav":
        if voice_out != native:
            os.replace(voice_out, native)
        if incoming not in (native, voice_out):
            incoming.unlink(missing_ok=True)
        compatible = tmp_path_for(paths.voice_mp3)
        _run(["ffmpeg", "-y", "-v", "error", "-i", str(native), "-vn", "-c:a", "libmp3lame",
              "-b:a", "128k", str(compatible)], "tts")
        os.replace(compatible, paths.voice_mp3)
    else:
        os.replace(voice_out, paths.voice_mp3)
        if voice_out != incoming:
            incoming.unlink(missing_ok=True)
    incoming_meta.unlink(missing_ok=True)
    return data


def _apply_voice_speed(src: Path, dest: Path, alignment: dict, speed: float,
                       log: Callable[[str], None]) -> dict:
    """Suara dipercepat di sini, bukan di render, supaya gambar tetap 1x dan frame nggak ada yang kebuang."""
    codec = ["-c:a", "libmp3lame", "-b:a", "192k"] if dest.suffix.lower() == ".mp3" else []
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter:a", f"atempo={speed:.6f}", *codec, str(dest)], "tts")
    log(f"[tts] suara dipercepat {speed:g}x (nada tetap); video dirender 1x")
    scaled = dict(alignment)
    for key in ("character_start_times_seconds", "character_end_times_seconds"):
        times = alignment.get(key)
        if isinstance(times, list):
            scaled[key] = [round(float(t) / speed, 6) for t in times]
    return scaled


def _apply_voice_loudness(src: Path, dest: Path, target_lufs: float, duration_s: float,
                          log: Callable[[str], None]) -> bool:
    """Samain volume narasi antar video. False = audio dibiarkan (udah pas atau nggak kebaca)."""
    try:
        loudness, _ = audio_levels(src, duration_s)
    except (OSError, ValueError, subprocess.SubprocessError):
        log("[tts] volume narasi nggak kebaca, dibiarkan apa adanya")
        return False
    gain = min(target_lufs - loudness, VOICE_MAX_BOOST_DB)
    if abs(gain) < 0.5:
        return False
    codec = ["-c:a", "libmp3lame", "-b:a", "192k"] if dest.suffix.lower() == ".mp3" else []
    # Limiter nahan puncak di -1 dBFS supaya suara yang dinaikin nggak pecah.
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af",
          f"volume={gain:.2f}dB,alimiter=limit=0.89:level=disabled", *codec, str(dest)], "tts")
    log(f"[tts] volume narasi disamain: {loudness:.1f} -> {loudness + gain:.1f} LUFS ({gain:+.1f} dB)")
    return True


def _apply_pause_rule(incoming: Path, alignment: dict, max_gap_s: float,
                      log: Callable[[str], None]) -> dict:
    """FaktaCuil: hening antar kalimat dipotong sampai maksimal `max_gap_s` detik.

    Dipotong di file audio yang belum dipindah ke voice.mp3, lalu timestamp karakter
    digeser sesuai total potongan supaya plan/timeline tetap nyambung sama suaranya.
    """
    from faktacuil.pauses import (
        detect_silences,
        keep_segments,
        plan_cuts,
        shift_alignment,
        trim_audio,
    )

    cuts = plan_cuts(detect_silences(incoming), max_gap_s)
    if not cuts:
        log(f"[tts] jeda udah <= {max_gap_s:g} detik, audio nggak dipotong")
        return alignment
    duration = audio_duration(incoming)
    total = sum(end - start for start, end in cuts)
    # Jaga-jaga: klip yang hampir semua hening (fixture/dummy) jangan sampai dipotong habis.
    if duration - total < 1.0 or total > 0.6 * duration:
        log("[tts] potongan jeda dilewati: audionya kependekan atau hampir semua hening")
        return alignment
    trimmed = tmp_path_for(incoming)
    trim_audio(incoming, trimmed, keep_segments(duration, cuts), _run)
    os.replace(trimmed, incoming)
    log(f"[tts] potong {len(cuts)} jeda panjang (maks {max_gap_s:g} detik): {duration:.2f} -> {duration - total:.2f} detik")
    return shift_alignment(alignment, cuts)
