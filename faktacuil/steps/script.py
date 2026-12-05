"""Aturan naskah: dicek pas `faktacuil check-script` dan sebelum TTS. Naskahnya ditulis agent, bukan di sini."""

from __future__ import annotations

from faktacuil.errors import PipelineError
from faktacuil.faktacuil import (
    LEGACY_CTA_FORMATS,
    faktacuil_problems,
    faktacuil_word_range,
)
from faktacuil.models import Script
from faktacuil.store import RunPaths, read_json
from faktacuil.text import clean_text, ngram_overlap, words

PHOTO_SHARE_RANGE = (0.15, 0.45)
MAX_NGRAM_OVERLAP = 0.15
MAX_BEAT_WORDS = 10  # ±4.5 detik dengan 2.2 kata/detik


def normalize_script(script: Script) -> Script:
    """Bersihin teks & keyword, lalu paksa beat pertama jadi video."""
    beats = [
        b.model_copy(update={
            "text": clean_text(b.text), "queries": [q.strip() for q in b.queries if q.strip()],
            "subject": " ".join(b.subject.split()),
        })
        for b in script.beats
    ]
    if beats:
        beats[0] = beats[0].model_copy(update={"media": "video"})
    return script.model_copy(update={"beats": beats})


def narration_word_range(script: Script, video_speed: float = 1.1) -> tuple[int, int, int]:
    # Persetujuan panjang per-run mengunci jumlah kata, bukan melewati cek lain.
    if script.approved_word_count is not None:
        count = script.approved_word_count
        return count, count, count
    return faktacuil_word_range(video_speed)


def _beat_problems(script: Script) -> list[str]:
    problems: list[str] = []
    share = sum(b.media == "photo" for b in script.beats) / len(script.beats)
    share_low, share_high = PHOTO_SHARE_RANGE
    if not share_low <= share <= share_high:
        problems.append(
            f"{share:.0%} of the beats use a photo; it must be between {share_low:.0%} and {share_high:.0%}."
        )
    for number, beat in enumerate(script.beats, start=1):
        if not beat.text:
            problems.append(f"Beat {number} has empty text.")
        beat_words = len(words(beat.text))
        if beat_words > MAX_BEAT_WORDS:
            problems.append(
                f"Beat {number} has {beat_words} words; split it so every beat has at most {MAX_BEAT_WORDS} words."
            )
        if not beat.queries:
            problems.append(f"Beat {number} has no search queries.")
    return problems


def check_script(script: Script, source_text: str, *, video_speed: float = 1.1) -> tuple[list[str], float]:
    """Balikin (daftar masalah, overlap). Pesan pakai English biar bisa ditempel balik ke agent mana pun."""
    if not script.beats:
        return ["The script has no beats."], 0.0
    problems = faktacuil_problems(script)
    count = len(words(" ".join(b.text for b in script.beats)))
    _, low, high = narration_word_range(script, video_speed)
    if not low <= count <= high:
        problems.append(f"The narration has {count} words; it must have between {low} and {high}.")
    problems.extend(_beat_problems(script))
    overlap = ngram_overlap(" ".join(b.text for b in script.beats), source_text)
    if overlap > MAX_NGRAM_OVERLAP:
        problems.append(
            f"{overlap:.0%} of the 4-word phrases are copied from the source; "
            f"keep it at or below {MAX_NGRAM_OVERLAP:.0%}. Rephrase more."
        )
    return problems, overlap


AWAIT_SCRIPT_HINT = ("Naskah belum ada. Agent nulis runs/<id>/script.json (lihat .agents/skills/bikin-faktacuil/SKILL.md), "
                     "terus cek: uv run faktacuil check-script <id>")


def load_script(paths: RunPaths) -> Script:
    if not paths.script_json.exists():
        raise PipelineError("script", f"{paths.script_json} belum ada. {AWAIT_SCRIPT_HINT}")
    try:
        raw = read_json(paths.script_json)
        if not isinstance(raw, dict):
            raise PipelineError("script", "script.json nggak valid (cek JSON/field-nya): root JSON harus object.")
        mode = raw.get("narration_mode")
        if mode != "faktacuil":
            shown = "nggak ada" if mode is None else repr(mode)
            raise PipelineError("script", f"script.json pakai format lama (narration_mode: {shown}). Pipeline sekarang cuma "
                                          f'support narration_mode "faktacuil" (D-080). File run ini dibiarin apa adanya; '
                                          f"bikin run baru pakai format itu.")
        scene = raw.get("cta_scene")
        if isinstance(scene, dict):
            fmt = scene.get("format", "question" if "transform_word" in scene else None)
            if "transform_word" in scene or fmt in LEGACY_CTA_FORMATS:
                raise PipelineError("script", f"script.json pakai format CTA FaktaCuil lama ({fmt!r}) yang udah dihapus "
                                              f'di CTA v2 (D-061). Format sekarang: "lucky", "subscribe", atau "emoji" '
                                              f"(lihat skill bikin-faktacuil langkah 2), atau hapus cta_scene kalau "
                                              f"videonya tanpa CTA. File run ini dibiarin apa adanya; tulis ulang "
                                              f"script.json pakai format baru.")
        return normalize_script(Script(**raw))
    except (ValueError, TypeError) as exc:  # JSON rusak atau field kurang (ValidationError juga ValueError)
        raise PipelineError("script", f"script.json nggak valid (cek JSON/field-nya): {str(exc)[:300]}") from exc


def check_script_file(paths: RunPaths, source: dict, *, video_speed: float = 1.1) -> list[str]:
    """Cek runs/<id>/script.json yang ditulis agent pakai aturan yang sama kayak check_script."""
    script = load_script(paths)
    # Bandingin sama teks asli Indonesia kalau ada, biar jiplakan dari source Indonesia kedeteksi.
    use_id = bool(source.get("transcript_id"))
    source_text = " ".join(s["text"] for s in source["transcript_id" if use_id else "transcript"])
    try:
        problems, _ = check_script(script, source_text, video_speed=video_speed)
    except ValueError as exc:
        raise PipelineError("script", str(exc)) from exc
    return problems
