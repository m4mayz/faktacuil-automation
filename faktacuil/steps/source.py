"""Step source: transcript English dari YouTube Shorts source, plus video + frame hook buat bahan naskah."""

from __future__ import annotations

import re
from typing import Callable

from youtube_transcript_api import CouldNotRetrieveTranscript, YouTubeTranscriptApi

from faktacuil.errors import PipelineError
from faktacuil.store import RunPaths, write_json_atomic

_ID = r"([A-Za-z0-9_-]{11})"
_RAW_ID = re.compile(rf"^{_ID}$")
_URL_PATTERNS = (
    re.compile(rf"youtube\.com/shorts/{_ID}"),
    re.compile(rf"youtu\.be/{_ID}"),
    re.compile(rf"[?&]v={_ID}"),
)


def parse_video_id(value: str) -> str:
    value = value.strip()
    if match := _RAW_ID.match(value):
        return match.group(1)
    for pattern in _URL_PATTERNS:
        if match := pattern.search(value):
            return match.group(1)
    raise PipelineError("source", f"Nggak bisa baca video ID dari {value!r}")


def youtube_transcript(video_id: str) -> list[dict]:
    try:
        return YouTubeTranscriptApi().fetch(video_id, languages=["en"]).to_raw_data()
    except CouldNotRetrieveTranscript as exc:
        raise PipelineError(
            "source", f"Transcript English buat {video_id} nggak bisa diambil ({type(exc).__name__})."
        ) from exc


def youtube_transcript_id(video_id: str) -> list[dict]:
    # Transkrip asli bahasa Indonesia (bukan terjemahan); kosong kalau nggak ada.
    try:
        return YouTubeTranscriptApi().fetch(video_id, languages=["id"]).to_raw_data()
    except CouldNotRetrieveTranscript:
        return []


def _clean_snippets(snippets: list[dict]) -> list[dict]:
    return [
        {"text": " ".join(str(s["text"]).split()), "start": float(s["start"]), "duration": float(s["duration"])}
        for s in snippets
    ]


def build_source(video_id: str, snippets: list[dict]) -> dict:
    if not snippets:
        raise PipelineError("source", f"Transcript {video_id} kosong.")
    transcript = _clean_snippets(snippets)
    last = transcript[-1]
    return {
        "video_id": video_id,
        "duration_s": round(last["start"] + last["duration"], 3),
        "transcript": transcript,
    }


def run_source(
    video_id: str, paths: RunPaths, fetch: Callable[[str], list[dict]] = youtube_transcript, *,
    log: Callable[[str], None] = print, fetch_id: Callable[[str], list[dict]] | None = None,
    prefer_id: bool = False,
) -> dict:
    data = None
    if prefer_id and fetch_id is not None:
        # Transkrip asli lebih dipercaya daripada terjemahan mesin, dan source berbahasa
        # Indonesia sering nggak punya track EN sama sekali (NoTranscriptFound).
        try:
            id_snippets = _clean_snippets(fetch_id(video_id))
        except Exception as exc:  # opsional: gagal ambil Indonesia jatuh ke jalur EN
            log(f"[source] transcript Indonesia gagal: {exc}")
            id_snippets = []
        if id_snippets:
            data = build_source(video_id, id_snippets)
            data["transcript_id"] = id_snippets
            try:
                english = _clean_snippets(fetch(video_id))
            except Exception as exc:  # EN cuma referensi; plan tetap jalan pakai teks Indonesia
                english = []
                log(f"[source] transcript English nggak ada ({type(exc).__name__}), plan pakai transkrip Indonesia.")
            data["transcript"] = english or id_snippets
    if data is None:
        data = build_source(video_id, fetch(video_id))
        data["transcript_id"] = []
        if fetch_id is not None:
            try:
                data["transcript_id"] = _clean_snippets(fetch_id(video_id))
            except Exception as exc:  # opsional: gagal ambil transkrip Indonesia nggak boleh bikin step gagal
                log(f"[source] transcript Indonesia dilewat: {exc}")
    data["hook_segments"] = []  # field lama source.json, tetap ditulis biar bentuk file sama
    write_json_atomic(paths.source_json, data)
    return data
