"""Step timeline: detik → frame, tentuin layout tiap shot, caption per kata, tulis props buat Remotion."""

from __future__ import annotations

import math
import random
import re
from itertools import groupby
from typing import Any, Callable

from faktacuil.audio import FAKTACUIL_BGM_VOLUME
from faktacuil.cta import _EDGE_PUNCT
from faktacuil.cta import clean as _clean
from faktacuil.cta_scene import build_scene
from faktacuil.errors import PipelineError
from faktacuil.media import (
    FRAME_H,
    FRAME_W,
    PHOTO_ZOOM,
    fg_height,
    layout_for,
    screen_box,
)
from faktacuil.models import FAKTACUIL_EMOJI_FORMATS
from faktacuil.store import RunPaths, write_json_atomic
from faktacuil.text import beat_texts
from faktacuil.timing import beat_offsets, beat_timings, word_timings
from faktacuil.voice_onset import snap_word_starts

FPS = 30
CAPTION_HOLD_S = 0.4  # kata terakhir tetap tampil sebentar pas jeda
CAPTION_PAUSE_S = 0.25  # FaktaCuil: jeda sepanjang ini setelah suara kata habis bikin caption ngilang dulu
CAPTION_PAUSE_HOLD_S = 0.15
CAPTION_WHITE = "#ffffff"
CAPTION_KEYWORD = "#FFC53D"  # kuning brand FaktaCuil buat kata keyword
BOX_MAX_WORDS = 8  # caption "box": batas kasar 2 baris; kalau tetap lebih, Remotion ngecilin font (BoxCaptions.tsx)
BOX_MAX_CHARS = 36
SFX_VOLUME = {"hook": 0.8, "cut": 0.4, "overlay": 0.35, "click": 0.8, "like": 0.7}
EXTRA_PREFIX = "extra_"  # SFX tambahan acak di transisi klik (sfx.json: extra_oof, extra_punch, ...)
EXTRA_VOLUME = 0.45  # Akmal: 0,6 kekerasan, 0,3 kepelanan
# Loudness file-nya beda jauh (ebur128, tanpa hening depan): volume per file biar kedengerannya setara.
VOLUME_BY_EVENT = {
    "extra_punch": 0.15,  # -7,6 LUFS, ±8 dB lebih keras dari extra lain (±-16); 0,22 kata Akmal kegedean
}
CUSTOM_SFX_VOLUME = 0.5  # SFX kustom dari brief (dipilih Akmal per shot)
SFX_LEAD_FRAMES = 3  # SFX transisi mulai sedikit sebelum gambar ganti (puncaknya di ±0.1 detik)
# Pembuka = bagian "masuk" transisi antar scene di source i2xag: scene muncul hampir putih + blur vertikal,
# cepat tajam, terangnya pudar ke normal. Barengan SFX hook.
INTRO_FRAMES = 7
OVERLAY_COLORS = ("#ff2a2a", "#ffd400")
# Cuma 1 panah pembuka di shot pertama (nunjuk konteks kalimat hook), nggak ada lingkaran.
FAKTACUIL_ARROW_FRAMES = 48  # ±1.6 detik
FAKTACUIL_ARROW_BOX = (300, 560, 480, 900)  # fallback kalau subjek nggak kedeteksi (px layar 1080x1920)
# Panah/lingkaran muncul (bareng quick-ting) dan selesai fade 0.5 detik sebelum ganti klip.
OVERLAY_DELAY_FRAMES = 6
OVERLAY_END_GAP_FRAMES = 15
OVERLAY_MIN_FRAMES = 15
# CTA ngikutin source i2xag frame per frame: like 16 frame (klik di frame 3), subscribe 27 frame (klik di frame 13).
CTA_FRAMES = {"like": 16, "subscribe": 27}
CTA_CLICK = {"like": 4, "subscribe": 14}
FAKTACUIL_SUBSCRIBE_CLICK = 12  # harus sama kayak SUB_CLICK di FaktaCuilCta.tsx: kursor klik setelah pill SUBSCRIBE muncul
CLICK_LEAD_FRAMES = 3  # puncak bunyi mouse-click di ±0.1 detik
# pushCut dibuang (D-087): cuma zoom 4% + flash 2 frame, di video nggak kelihatan sama sekali.
CUT_TRANSITIONS = ("blurSlide", "crossZoom")
# 0,5 dtk berpusat di cut, makan durasi klip (D-087): nggak butuh footage di luar shot.
CUT_TRANSITION_FRAMES = 15
_SENTENCE_END = re.compile(r"[.?!][\"'”’)]*\s*$")
BGM_FADE_FRAMES = 30


def to_frame(seconds: float, fps: int = FPS) -> int:
    return int(math.floor(seconds * fps + 0.5))


def _shot_entries(shots: list[dict], total: int, fg_min_ratio: float) -> list[dict]:
    starts = [0] + [to_frame(s["start_s"]) for s in shots[1:]]
    entries = []
    for index, shot in enumerate(shots):
        end = starts[index + 1] if index + 1 < len(shots) else total
        if end <= starts[index]:
            raise PipelineError("timeline", f"Shot {index + 1} jadi 0 frame setelah dibulatin.")
        layout = layout_for(shot["width"], shot["height"])
        entry = {
            "src": shot["file"].replace("\\", "/"),
            "kind": shot["kind"],
            "layout": layout,
            "from": starts[index],
            "durationInFrames": end - starts[index],
        }
        if layout == "blur":
            entry["fgHeight"] = fg_height(shot["width"], shot["height"], fg_min_ratio)
        if shot["kind"] == "video" and shot.get("volume") is not None:  # shot di-unmute di brief
            entry["volume"] = shot["volume"]
        entries.append(entry)
    return entries


def _box_chunks(words: list[str]) -> list[list[str]]:
    """Bagi rata kata satu beat jadi tampilan caption box yang muat 2 baris; kata kepanjangan tampil sendiri."""
    for parts in range(1, len(words) + 1):
        size, extra = divmod(len(words), parts)
        bounds = [k * size + min(k, extra) for k in range(parts + 1)]
        chunks = [words[a:b] for a, b in zip(bounds, bounds[1:])]
        if all(len(c) == 1 or (len(c) <= BOX_MAX_WORDS and sum(map(len, c)) <= BOX_MAX_CHARS) for c in chunks):
            return chunks
    return []


def _captions(words: list[dict], audio_duration_s: float, total: int, keywords: dict[int, str],
              beat_of: list[int], box: bool = False) -> list[dict]:
    captions = []
    cap_beats: list[int] = []
    for index, word in enumerate(words):
        text = _EDGE_PUNCT.sub("", word["text"])
        if not text:
            continue
        next_start = words[index + 1]["start_s"] if index + 1 < len(words) else audio_duration_s
        start = to_frame(word["start_s"])
        end_s = min(next_start, word["end_s"] + CAPTION_HOLD_S)
        shown = text if box else text.upper()
        color = CAPTION_WHITE
        # cuma kata keyword beat itu yang berwarna
        if beat_of and _clean(keywords.get(beat_of[index], "")) == text.lower():
            color = CAPTION_KEYWORD
        voice_end = max(word.get("voice_end_s", word["end_s"]), word["start_s"])  # start bisa ke-snap lewat voice_end
        if next_start - voice_end >= CAPTION_PAUSE_S:
            end_s = voice_end + CAPTION_PAUSE_HOLD_S
        if re.search(r"\?[^\w']*$", word["text"]):
            shown += "?"
        end = min(to_frame(end_s), total)
        captions.append({"text": shown, "from": start, "durationInFrames": max(1, end - start), "color": color})
        cap_beats.append(beat_of[index] if beat_of else 0)
    if box:
        group = 0
        for _, run in groupby(range(len(captions)), key=cap_beats.__getitem__):
            idx = list(run)
            for chunk in _box_chunks([captions[i]["text"] for i in idx]):
                for i in idx[:len(chunk)]:
                    captions[i]["group"] = group
                idx = idx[len(chunk):]
                group += 1
    return captions


def _sound(audio: dict | None, entries: list[dict], overlays: list[dict], cta: list[dict], total: int,
           cuts: set[int] | None = None, bgm_volume: float = FAKTACUIL_BGM_VOLUME
           ) -> tuple[list[dict], list[dict]]:
    """BGM dan SFX."""
    if not audio:
        return [], []
    files = audio.get("sfx", {})
    sfx: list[dict] = []

    onset = audio.get("sfx_onset", {})

    def add(event: str, frame: int, align_to: str | None = None) -> None:
        if event in files:
            volume = (VOLUME_BY_EVENT[event] if event in VOLUME_BY_EVENT
                      else EXTRA_VOLUME if event.startswith(EXTRA_PREFIX)
                      else SFX_VOLUME[event])
            if align_to:  # SFX tumpukan mulai kedengeran barengan SFX utamanya (contoh punch: hening 0,36 dtk di depan)
                frame -= round((onset.get(event, 0.0) - onset.get(align_to, 0.0)) * FPS)
            sfx.append({"src": files[event], "from": max(0, frame), "volume": volume})

    bgm: list[dict] = []
    if audio.get("bgm_main"):
        bgm = [{"src": audio["bgm_main"], "from": 0, "durationInFrames": total, "volume": bgm_volume,
                "fadeOutFrames": BGM_FADE_FRAMES}]

    add("hook", 0)

    # Cut yang bunyi = cut yang ada animasi transisinya (D-087): klik + 1 SFX tambahan acak (atau nggak ada).
    # Seed tetap biar render ulang sama. Mode dari brief: klik + random (default), klik aja, atau tanpa bunyi.
    mode = audio.get("transition_sfx", "click_random")
    extras = sorted(event for event in files if event.startswith(EXTRA_PREFIX))
    rng = random.Random(len(entries))
    last = None  # SFX tambahan yang sama nggak boleh 2 transisi berturut-turut (Akmal)
    for entry in entries[1:]:
        if cuts is not None and entry["from"] not in cuts:
            continue
        frame = entry["from"] - SFX_LEAD_FRAMES
        if mode != "none":
            add("cut", frame)
        pick = None
        if extras and mode == "click_random":
            options = [o for o in [None, *extras] if o is None or o != last] or [None, *extras]
            pick = last = rng.choice(options)
        if pick:
            add(pick, frame, align_to="cut")
    for overlay in overlays:
        add("overlay", overlay["from"])
    for action in cta:
        tap = action["from"] + action["clickAt"]
        # Tap like bunyi pop + chime (like-pop.mp3, bunyi dari sampel pertama), bukan klik mouse (D-088).
        if action["kind"] == "like" and "like" in files:
            add("like", tap)
        else:
            add("click", tap - CLICK_LEAD_FRAMES)
    for item in audio.get("custom", []):  # kedengeran pas di detiknya: mulai lebih awal sebesar hening di depan file
        sfx.append({"src": item["src"], "from": max(0, to_frame(item["at_s"] - item.get("onset", 0.0))),
                    "volume": CUSTOM_SFX_VOLUME})
    sfx.sort(key=lambda s: s["from"])
    return bgm, sfx


def _add_blurs(blurs: dict, shots: list[dict], entries: list[dict], fg_min_ratio: float) -> None:
    """Kotak blur teks (0..1 per klip) → piksel layar di tiap shot."""
    size = {s["file"].replace("\\", "/"): (s["width"], s["height"]) for s in shots}
    found = {k.replace("\\", "/"): v for k, v in blurs.items()}
    for entry in entries:
        if entry["src"] in found:
            w, h = size[entry["src"]]
            entry["blurs"] = [dict(zip(("x", "y", "w", "h"), screen_box(tuple(b), w, h, fg_min_ratio=fg_min_ratio)))
                              for b in found[entry["src"]]]


def _faktacuil_arrow(detections: dict | None, entries: list[dict], shots: list[dict]) -> list[dict]:
    """Satu panah di shot pertama, nunjuk subjek yang dibahas voice (kalimat hook)."""
    if not entries or not shots:
        return []
    entry = entries[0]
    points = ((detections or {}).get(shots[0]["file"]) or {}).get("points") or []
    min_area = 0.02 * FRAME_W * FRAME_H  # kotak kecil (mis. salah deteksi) nggak dipakai: panah nunjuk ke udara
    if points and all(p["w"] * p["h"] < min_area for p in points):
        points = []
    if points:
        keyframes = [{"frame": entry["from"] + to_frame(p["t"]) - (entry["from"] + OVERLAY_DELAY_FRAMES),
                      "x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"]} for p in points]
        begin = entry["from"] + OVERLAY_DELAY_FRAMES
    else:  # subjek nggak kedeteksi: panah tetap muncul, arah ke tengah frame
        x, y, w, h = FAKTACUIL_ARROW_BOX
        begin = entry["from"] + OVERLAY_DELAY_FRAMES
        keyframes = [{"frame": 0, "x": x, "y": y, "w": w, "h": h}]
    end = entry["from"] + entry["durationInFrames"] - OVERLAY_END_GAP_FRAMES
    duration = min(FAKTACUIL_ARROW_FRAMES, end - begin)
    if duration < OVERLAY_MIN_FRAMES:  # shot pertama kepotong pendek: tampil dari frame pertama shot
        begin = entry["from"]
        duration = min(FAKTACUIL_ARROW_FRAMES, entry["from"] + entry["durationInFrames"] - 4)
    if duration < OVERLAY_MIN_FRAMES:
        return []
    return [{"type": "arrow", "color": OVERLAY_COLORS[0], "from": begin, "durationInFrames": duration,
             "keyframes": keyframes}]


def _intro_end(beats: list[dict]) -> int | None:
    """Beat terakhir kalimat pengantar: beat pertama yang ditutup titik/tanda tanya/seru."""
    return next((i for i, beat in enumerate(beats) if _SENTENCE_END.search(beat.get("text", ""))), None)


def _transition_cuts(shots: list[dict], script: dict | None, same_clip: set[int],
                     log: Callable[[str], None]) -> list[int]:
    """Index shot yang dapet transisi + SFX: habis kalimat pengantar dan masuk CTA akhir (D-087)."""
    raw = [shot.get("beat") for shot in shots]
    if not script or any(b is None for b in raw):
        return []
    beats = [b for b in raw if b is not None]
    try:
        from faktacuil.narration import cta_indices

        intro = _intro_end(script["beats"])
        fmt = (script.get("cta_scene") or {}).get("format")
        cta = cta_indices(script) if fmt in FAKTACUIL_EMOJI_FORMATS else []
    except Exception as exc:  # hiasan: naskah aneh nggak boleh bikin timeline gagal
        log(f"[timeline] posisi transisi nggak kebaca, transisi dilewat: {exc!r}")
        return []
    wanted = []
    if intro is not None:
        wanted.append(next((i for i, b in enumerate(beats) if b > intro and not (cta and b >= cta[0])), None))
    if cta:
        wanted.append(next((i for i, b in enumerate(beats) if b >= cta[0]), None))
    cuts: list[int] = []
    for i in wanted:
        # 1 shot nggak bisa dipakai 2 transisi: TransitionSeries-nya ngambil shot sebelum + sesudah cut
        if i is None or i < 1 or i in same_clip or (cuts and i - cuts[-1] < 2):
            continue
        cuts.append(i)
    return cuts


def _cut_transitions(entries: list[dict], cuts: list[int], seed: str,
                     log: Callable[[str], None]) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in cuts:
        if min(entries[i - 1]["durationInFrames"], entries[i]["durationInFrames"]) < CUT_TRANSITION_FRAMES:
            log(f"[timeline] transisi ke shot {i + 1} dilewat: shot di sekitar cut kependekan")
            continue
        out.append({"type": rng.choice(CUT_TRANSITIONS), "from": entries[i]["from"],
                    "durationInFrames": CUT_TRANSITION_FRAMES})
    return out


def _continues(prev: dict, shot: dict) -> bool:
    """Link sama dan detik source-nya lanjut dari shot sebelumnya. Mulai yang lompat = potongan beneran."""
    if not shot.get("page_url") or shot.get("page_url") != prev.get("page_url"):
        return False
    if shot.get("source_s") is None or prev.get("source_s") is None:  # clips.json lama tanpa detik source
        return True
    prev_src = (prev["end_s"] - prev["start_s"]) * float(prev.get("speed") or 1)  # durasi source, bukan durasi shot
    return abs(shot["source_s"] - (prev["source_s"] + prev_src)) < 0.05


def _beat_of(words: list[dict], beats: list[dict]) -> list[int]:
    """Index beat buat tiap kata (dari posisi karakter di teks gabungan)."""
    texts = beat_texts(beats)
    starts = beat_offsets(texts)
    out = []
    for word in words:
        index = 0
        for i, offset in enumerate(starts):
            if word["char_start"] >= offset:
                index = i
        out.append(index)
    return out


def _faktacuil_clicks(scene: dict) -> list[dict]:
    """Klik FaktaCuil diturunin dari cue scene: like di kata like, subscribe di kata subscribe."""
    scene_end = scene["from"] + scene["durationInFrames"]
    out = []
    for cue in scene.get("cues", []):
        kind = cue["kind"]
        if kind not in CTA_FRAMES:
            continue
        start = max(0, cue["from"])
        end = min(scene_end, start + CTA_FRAMES[kind])
        if start < scene_end and end > start:
            click = CTA_CLICK["like"] if kind == "like" else FAKTACUIL_SUBSCRIBE_CLICK
            if kind == "like" and scene.get("format") in ("emoji_question", "emoji_subscribe"):
                click = 0
            out.append({"kind": kind, "from": start, "durationInFrames": end - start,
                        "clickAt": min(click, end - start - 1)})
    return out


def build_timeline(
    clips: dict,
    audio_duration_s: float,
    fg_min_ratio: float,
    *,
    script: dict | None = None,
    alignment: dict | None = None,
    audio: dict | None = None,
    overlays: dict | None = None,
    voice_envelope: Any = None,
    blurs: dict | None = None,
    audio_file: str = "voice.mp3",
    cta_emoji_src: str | None = None,
    cta_like_src: str | None = None,
    seed: str = "",
    log: Callable[[str], None] = print,
) -> dict:
    shots = clips["shots"]
    if not shots:
        raise PipelineError("timeline", "clips.json kosong.")
    box_captions = bool(script) and script.get("caption_style") == "box"
    total = math.ceil(audio_duration_s * FPS - 1e-6)
    entries = _shot_entries(shots, total, fg_min_ratio)
    captions: list[dict] = []
    cta: list[dict] = []
    words: list[dict] = []
    beat_of: list[int] = []
    if script and alignment:
        try:
            words = word_timings(alignment)
            if voice_envelope is not None:
                words = snap_word_starts(words, voice_envelope)
            beat_timings(beat_texts(script["beats"]), alignment, audio_duration_s)  # alignment beda naskah = error, caption dilewat
            beat_of = _beat_of(words, script["beats"])
            keywords = {i: b.get("keyword", "") for i, b in enumerate(script["beats"])}
            captions = _captions(words, audio_duration_s, total, keywords, beat_of, box_captions)
        except (PipelineError, IndexError, KeyError) as exc:  # caption cuma hiasan: timeline tetap jadi tanpa itu
            reason = exc.message.splitlines()[0] if isinstance(exc, PipelineError) else f"alignment nggak lengkap ({exc!r})"
            log(f"[timeline] caption dilewat: {reason}")
            captions = []
            words, beat_of = [], []
    scene = build_scene(script, shots, entries, words, beat_of, total) if script else None
    if script and script.get('cta_scene') and not scene:
        log("[timeline] scene CTA dilewat: blok CTA nggak kebentuk")
    if scene:
        begin, end = scene['from'], scene['from'] + scene['durationInFrames']
        # gaya FaktaBor: pill like di atas klip CTA dari brief, klipnya tampil normal
        cta = _faktacuil_clicks(scene)
        if scene.get('format') in FAKTACUIL_EMOJI_FORMATS and cta_emoji_src:
            scene['emojiSrc'] = cta_emoji_src
        if scene.get('format') in FAKTACUIL_EMOJI_FORMATS and cta_like_src:
            scene['likeSrc'] = cta_like_src
    _add_blurs(blurs or {}, shots, entries, fg_min_ratio)
    shown = _faktacuil_arrow(overlays, entries, shots)
    if scene:
        shown = [e for e in shown if e['from'] + e['durationInFrames'] <= begin or e['from'] >= end]
    # shot yang ngelanjutin link/klip yang sama kayak shot sebelumnya nggak dapat bunyi/efek transisi
    same_clip = {i for i in range(1, len(shots)) if _continues(shots[i - 1], shots[i])}
    transitions = _cut_transitions(entries, _transition_cuts(shots, script, same_clip, log), seed, log)
    bgm_volume = (audio or {}).get("bgm_volume", FAKTACUIL_BGM_VOLUME)
    bgm, sfx = _sound(audio, entries, shown, cta, total, {t["from"] for t in transitions}, bgm_volume=bgm_volume)
    data = {
        "fps": FPS,
        "width": FRAME_W,
        "height": FRAME_H,
        "durationInFrames": total,
        "audio": audio_file,
        "photoZoom": PHOTO_ZOOM,
        "shots": entries,
        "captions": captions,
        "overlays": shown,
        "bgm": bgm,
        "sfx": sfx,
        "intro": {"durationInFrames": INTRO_FRAMES} if audio and "hook" in audio.get("sfx", {}) else None,
    }
    if scene:
        data['ctaScene'] = scene
    if transitions:
        data["cutTransitions"] = transitions
    data["captionStyle"] = "faktacuil-box" if box_captions else "faktacuil"
    return data


# Field frame yang dikali pas render 60fps; animasinya tetap dihitung di satuan 30 (D-076).
FRAME_KEYS = frozenset({"from", "durationInFrames", "fadeOutFrames", "triggerAt", "frame", "loopFrames", "clipOffset"})
_FRAME_LIKE = re.compile(r"(?i)(from|frames?|duration|at|offset)$")


def scale_frames(data: dict, fps: int) -> dict:
    """Timeline satuan 30fps jadi `fps`. Angka yang namanya mirip frame tapi belum dikenal bikin error, biar nggak lolos."""
    if fps == FPS:
        return data
    if fps % FPS:
        raise ValueError(f"fps {fps} harus kelipatan {FPS}")

    def walk(value: Any, key: str | None = None) -> Any:
        if isinstance(value, dict):
            return {name: walk(item, name) for name, item in value.items()}
        if isinstance(value, list):
            return [walk(item, key) for item in value]
        if isinstance(value, (int, float)) and not isinstance(value, bool) and key and key != "fps":
            if key in FRAME_KEYS:
                return value * fps // FPS if isinstance(value, int) else value * fps / FPS
            if _FRAME_LIKE.search(key):
                raise ValueError(f"field frame {key} belum masuk FRAME_KEYS di timeline.py")
        return value

    return {**walk(data), "fps": fps}


def run_timeline(paths: RunPaths, clips: dict, tts: dict, *, fg_min_ratio: float, script: dict | None = None,
                 audio: dict | None = None, overlays: dict | None = None,
                 blurs: dict | None = None, cta_emoji_src: str | None = None, cta_like_src: str | None = None,
                 log: Callable[[str], None] = print) -> dict:
    audio_file = tts.get("audio_file", "voice.mp3")
    if audio_file not in ("voice.mp3", "voice.wav"):
        raise PipelineError("timeline", "audio_file di tts.json harus voice.mp3 atau voice.wav.")
    voice = paths.root / audio_file
    if "audio_file" in tts and not voice.is_file():
        raise PipelineError("timeline", f"Audio {audio_file} dari tts.json nggak ditemukan. Pulihkan file aslinya.")
    envelope = None
    if voice.exists():
        from faktacuil.voice_onset import voice_envelope

        try:
            envelope = voice_envelope(voice)
        except Exception as exc:  # cuma buat ngepasin timing caption; tanpa ini tetap jalan pakai alignment
            log(f"[timeline] energi suara gagal dibaca, timing pakai alignment: {exc}")
    data = build_timeline(clips, tts["duration_s"], fg_min_ratio, script=script, alignment=tts.get("alignment"),
                          audio=audio, overlays=overlays, voice_envelope=envelope, blurs=blurs,
                          audio_file=audio_file, cta_emoji_src=cta_emoji_src, cta_like_src=cta_like_src,
                          seed=paths.root.name, log=log)
    try:
        data = scale_frames(data, clips.get("fps", FPS))
    except ValueError as exc:
        raise PipelineError("timeline", str(exc)) from exc
    write_json_atomic(paths.timeline_json, data)
    return data
