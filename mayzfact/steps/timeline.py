"""Step timeline: detik → frame, tentuin layout tiap shot, caption per kata + card countdown, tulis props buat Remotion."""

from __future__ import annotations

import math
import random
import re
from itertools import groupby
from typing import Any, Callable

from mayzfact.audio import FAKTACUIL_BGM_VOLUME
from mayzfact.countdown import parse_countdown
from mayzfact.cta import _EDGE_PUNCT, SUBSCRIBE, is_like_cta
from mayzfact.cta import clean as _clean
from mayzfact.cta_scene import build_scene
from mayzfact.errors import PipelineError
from mayzfact.media import (
    FRAME_H,
    FRAME_W,
    PHOTO_ZOOM,
    cover_box,
    fg_height,
    layout_for,
    screen_box,
)
from mayzfact.models import FAKTACUIL_EMOJI_FORMATS
from mayzfact.store import RunPaths, write_json_atomic
from mayzfact.text import beat_texts
from mayzfact.timing import beat_offsets, beat_timings, word_timings
from mayzfact.voice_onset import snap_word_starts

FPS = 30
CAPTION_HOLD_S = 0.4  # kata terakhir tetap tampil sebentar pas jeda
CAPTION_PAUSE_S = 0.25  # FaktaCuil: jeda sepanjang ini setelah suara kata habis bikin caption ngilang dulu
CAPTION_PAUSE_HOLD_S = 0.15
CAPTION_WHITE = "#ffffff"
CAPTION_COLORS = ("#22d3ee", "#4ade80", "#facc15")
CAPTION_KEYWORD = "#FFC53D"  # kuning brand FaktaCuil buat kata keyword
BOX_MAX_WORDS = 8  # caption "box": batas kasar 2 baris; kalau tetap lebih, Remotion ngecilin font (BoxCaptions.tsx)
BOX_MAX_CHARS = 36
LONG_WORD = 6
SFX_VOLUME = {"hook": 0.8, "number": 0.9, "subject": 0.7, "cut": 0.4, "overlay": 0.35, "emoji": 0.6, "click": 0.8,
              "item_reveal": 0.7, "riser": 1.0, "hook_cut": 0.4}
FLASH_FRAMES = 3  # flash putih di pergantian klip hook (barengan camera flash)
EXTRA_PREFIX = "extra_"  # SFX tambahan acak di transisi klik (sfx.json: extra_oof, extra_punch, ...)
EXTRA_VOLUME = 0.45  # Akmal: 0,6 kekerasan, 0,3 kepelanan
HOOK_EXTRA_PREFIX = "hook_extra_"  # 1 SFX acak tambahan tiap ganti klip di hook, barengan camera flash (sfx.json)
HOOK_EXTRA_VOLUME = 0.5  # Akmal: 0,3 kepelanan
# Loudness file-nya beda jauh (ebur128, tanpa hening depan): volume per file biar kedengerannya setara.
VOLUME_BY_EVENT = {
    "extra_punch": 0.15,  # -7,6 LUFS, ±8 dB lebih keras dari extra lain (±-16); 0,22 kata Akmal kegedean
    "hook_extra_gasp": 0.4,  # -11,7 LUFS, lebih keras dari uy (-14,2)
    "hook_extra_fahhh": 1.0,  # -28 LUFS, pelan banget; 1,0 udah mentok
}
CUSTOM_SFX_VOLUME = 0.5  # SFX kustom dari brief (dipilih Akmal per shot)
BGM_SWITCH_FADE_FRAMES = 8  # BGM hook pudar cepat pas ganti ke BGM utama (riser nutupin)
SFX_LEAD_FRAMES = 3  # SFX transisi mulai sedikit sebelum gambar ganti (puncaknya di ±0.1 detik)
# Pembuka = bagian "masuk" transisi antar scene di source i2xag: scene muncul hampir putih + blur vertikal,
# cepat tajam, terangnya pudar ke normal. Barengan SFX hook.
INTRO_FRAMES = 7
OVERLAY_COLORS = ("#ff2a2a", "#ffd400")
CIRCLE_EVERY = 5  # tiap overlay ke-5 jadi lingkaran, sisanya panah (kayak source)
# FaktaCuil: cuma 1 panah pembuka di shot pertama (nunjuk konteks kalimat hook), nggak ada lingkaran.
FAKTACUIL_ARROW_FRAMES = 48  # ±1.6 detik
FAKTACUIL_ARROW_BOX = (300, 560, 480, 900)  # fallback kalau subjek nggak kedeteksi (px layar 1080x1920)
# Panah/lingkaran muncul (bareng quick-ting) dan selesai fade 0.5 detik sebelum ganti klip.
OVERLAY_DELAY_FRAMES = 6
OVERLAY_END_GAP_FRAMES = 15
OVERLAY_MIN_FRAMES = 15
# Emoji animasi (Fase 3C-2): muncul di kata pemicunya, tampil sampai akhir beat (maks 2.5 detik).
EMOJI_MAX_FRAMES = 75
EMOJI_MIN_FRAMES = 20
EMOJI_FIT_FRAMES = 30  # kata pemicu mepet card/CTA: mulainya dimajuin sampai emoji dapat ±1 detik
# CTA ngikutin source i2xag frame per frame: like 16 frame (klik di frame 3), subscribe 27 frame (klik di frame 13).
CTA_FRAMES = {"like": 16, "subscribe": 27}
CTA_CLICK = {"like": 4, "subscribe": 14}
FAKTACUIL_SUBSCRIBE_CLICK = 12  # harus sama kayak SUB_CLICK di FaktaCuilCta.tsx: kursor klik setelah pill SUBSCRIBE muncul
CLICK_LEAD_FRAMES = 3  # puncak bunyi mouse-click di ±0.1 detik
NUMBER_SFX_LEAD_FRAMES = 9  # fire whoosh baru kedengeran ±0.28 detik, puncaknya pas api di kartu lagi gede
BGM_VOLUME = 0.12
BGM_FADE_FRAMES = 30
TAIL_FRAMES = 6  # klip dipotong durasi shot + 0.2 detik (normalize_local)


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
        if shot.get('auto_cta'):
            entry['decorative'] = True
            for key in ('clipOffset', 'loopFrames', 'generated'):
                if key in shot:
                    entry[key] = shot[key]
        entries.append(entry)
    return entries


def _word_at(words: list[dict], char: int) -> int | None:
    return next((i for i, w in enumerate(words) if w["char_start"] <= char <= w["char_end"]), None)


def _countdown(beats: list[dict], alignment: dict, words: list[dict], audio_duration_s: float, entries: list[dict],
               total: int, log: Callable[[str], None], beat_starts: list[int] = ()) -> tuple[list[dict], list[tuple[float, float]], set[str]]:
    """Card per beat countdown + rentang detik beat countdown (buat ngumpetin caption) + kata-kata nama subjek.

    Angka muncul bareng kartunya (numberAt 0) pas "Number" kedengeran, subject card mulai pas nama subjeknya kedengeran.
    """
    texts = beat_texts(beats)
    timings = beat_timings(texts, alignment, audio_duration_s)
    ends = alignment["character_end_times_seconds"]
    cards, spans, subject_words = [], [], set()
    for text, offset, timing in zip(texts, beat_offsets(texts), timings):
        countdown = parse_countdown(text)
        if not countdown:
            continue
        subject_words |= {w.lower() for w in re.findall(r"[\w']+", countdown.subject)}
        if countdown.number is None:
            continue
        spans.append((timing["start_s"], timing["end_s"]))
        # kartu + angka (+ SFX api) mulai pas "Number" kedengeran, bukan di awal beat versi alignment (Akmal)
        first_word = _word_at(words, offset)
        heard = words[first_word]["start_s"] if first_word is not None else timing["start_s"]
        number_from = to_frame(heard if timing["start_s"] <= heard < timing["end_s"] else timing["start_s"])
        card_end = min(to_frame(timing["end_s"]), total)
        number_word = _word_at(words, offset + countdown.number_end)
        number_at = 0  # angka muncul bareng kartunya (source i2xag)
        after = number_word + 1 if number_word is not None else None
        if after is not None and after < len(words) and words[after]["start_s"] < timing["end_s"]:
            card_from = to_frame(words[after]["start_s"])
        else:
            card_from = to_frame(float(ends[offset + countdown.number_end]))
        # plan bisa motong / manjangin box subjek: card habis pas shot beat berikutnya mulai
        next_start = min((f for f in beat_starts if f > card_from), default=None)
        if next_start is not None:
            card_end = min(next_start, total)
        card_from = min(max(card_from, number_from + number_at + 1), card_end - 1)
        shot = next(e for e in reversed(entries) if e["from"] <= card_from)
        clip_frames = shot["durationInFrames"] + TAIL_FRAMES
        if card_from - shot["from"] + (card_end - card_from) > clip_frames:  # run lama: beat countdown kepotong 2 shot
            log(f"[timeline] klip card #{countdown.number} lebih pendek dari card-nya; "
                "beat countdown ini masih kepotong. Ulang pakai --from plan.")
        cards.append({
            "number": countdown.number, "label": countdown.subject.upper(),
            "numberFrom": number_from, "numberAt": number_at, "numberDuration": max(1, card_from - number_from),
            "cardFrom": card_from, "cardDuration": max(1, card_end - card_from),
            "src": shot["src"], "kind": shot["kind"], "clipOffset": card_from - shot["from"],
        })
    return cards, spans, subject_words


def _box_chunks(words: list[str]) -> list[list[str]]:
    """Bagi rata kata satu beat jadi tampilan caption box yang muat 2 baris; kata kepanjangan tampil sendiri."""
    for parts in range(1, len(words) + 1):
        size, extra = divmod(len(words), parts)
        bounds = [k * size + min(k, extra) for k in range(parts + 1)]
        chunks = [words[a:b] for a, b in zip(bounds, bounds[1:])]
        if all(len(c) == 1 or (len(c) <= BOX_MAX_WORDS and sum(map(len, c)) <= BOX_MAX_CHARS) for c in chunks):
            return chunks
    return []


def _captions(words: list[dict], audio_duration_s: float, spans: list[tuple[float, float]], subject_words: set[str],
              total: int, keywords: dict[int, str] | None = None, beat_of: list[int] | None = None,
              box: bool = False) -> list[dict]:
    captions = []
    cap_beats: list[int] = []
    colored = 0
    for index, word in enumerate(words):
        if any(start <= word["start_s"] < end for start, end in spans):
            continue
        text = _EDGE_PUNCT.sub("", word["text"])
        if not text:
            continue
        next_start = words[index + 1]["start_s"] if index + 1 < len(words) else audio_duration_s
        start = to_frame(word["start_s"])
        end_s = min(next_start, word["end_s"] + CAPTION_HOLD_S)
        shown = text if box else text.upper()
        color = CAPTION_WHITE
        if keywords is not None:  # FaktaCuil: cuma kata keyword beat itu yang berwarna
            if beat_of and _clean(keywords.get(beat_of[index], "")) == text.lower():
                color = CAPTION_KEYWORD
            voice_end = max(word.get("voice_end_s", word["end_s"]), word["start_s"])  # start bisa ke-snap lewat voice_end
            if next_start - voice_end >= CAPTION_PAUSE_S:
                end_s = voice_end + CAPTION_PAUSE_HOLD_S
            if re.search(r"\?[^\w']*$", word["text"]):
                shown += "?"
        elif len(text) >= LONG_WORD or text.lower() in subject_words:
            color = CAPTION_COLORS[colored % len(CAPTION_COLORS)]
            colored += 1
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


def _sound(audio: dict | None, entries: list[dict], countdown: list[dict], overlays: list[dict],
           emojis: list[dict], cta: list[dict], hook_end: int, total: int,
           same_clip: set[int] = frozenset(), bgm_volume: float = BGM_VOLUME
           ) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """BGM (hook + utama), SFX, frame transisi magic reveal, dan flash putih di pergantian klip hook."""
    if not audio:
        return [], [], [], []
    files = audio.get("sfx", {})
    sfx: list[dict] = []
    reveals: list[dict] = []
    flashes: list[dict] = []

    onset = audio.get("sfx_onset", {})

    def add(event: str, frame: int, align_to: str | None = None) -> None:
        if event in files:
            volume = (VOLUME_BY_EVENT[event] if event in VOLUME_BY_EVENT
                      else HOOK_EXTRA_VOLUME if event.startswith(HOOK_EXTRA_PREFIX)
                      else EXTRA_VOLUME if event.startswith(EXTRA_PREFIX)
                      else SFX_VOLUME[event])
            if align_to:  # SFX tumpukan mulai kedengeran barengan SFX utamanya (contoh punch: hening 0,36 dtk di depan)
                frame -= round((onset.get(event, 0.0) - onset.get(align_to, 0.0)) * FPS)
            sfx.append({"src": files[event], "from": max(0, frame), "volume": volume})

    # BGM hook sampai "Number" pertama, terus BGM utama sampai akhir. Riser habis pas di titik ganti itu.
    switch = countdown[0]["numberFrom"] if countdown else hook_end
    bgm: list[dict] = []
    if audio.get("bgm") and audio.get("bgm_main") and 0 < switch < total:
        bgm = [{"src": audio["bgm"], "from": 0, "durationInFrames": switch, "volume": bgm_volume,
                "fadeOutFrames": BGM_SWITCH_FADE_FRAMES},
               {"src": audio["bgm_main"], "from": switch, "durationInFrames": total - switch, "volume": bgm_volume,
                "fadeOutFrames": BGM_FADE_FRAMES}]
        if audio.get("riser_s"):  # ujung bunyi riser pas kartu angka pertama muncul (api + whoosh)
            add("riser", switch - round(audio["riser_s"] * FPS))
    elif audio.get("bgm") or audio.get("bgm_main"):
        bgm = [{"src": audio.get("bgm") or audio["bgm_main"], "from": 0, "durationInFrames": total, "volume": bgm_volume,
                "fadeOutFrames": BGM_FADE_FRAMES}]

    add("hook", 0)
    for card in countdown:
        add("number", card["numberFrom"] + card["numberAt"] - NUMBER_SFX_LEAD_FRAMES)
        add("subject", card["cardFrom"] - SFX_LEAD_FRAMES)

    # Pergantian klip setelah hook (D-038): klip pertama habis card = magic reveal + efek pembuka (box subjek di card
    # bunyi "subject" = check mark), sisanya klik + 1 SFX tambahan acak (atau nggak ada). Seed tetap biar render ulang sama.
    # Mode SFX transisi dari brief: klik + random (default), klik aja, atau tanpa bunyi sama sekali.
    mode = (audio or {}).get("transition_sfx", "click_random")
    extras = sorted(event for event in files if event.startswith(EXTRA_PREFIX))
    hook_extras = sorted(event for event in files if event.startswith(HOOK_EXTRA_PREFIX))
    rng = random.Random(len(entries))
    hook_rng = random.Random(len(entries) + 1)  # rng sendiri biar pilihan SFX setelah hook nggak ikut geser
    last = {"hook": None, "main": None}  # SFX tambahan yang sama nggak boleh 2 transisi berturut-turut (Akmal)

    def pick_extra(pool: list, key: str, generator: random.Random):
        options = [o for o in pool if o is None or o != last[key]] or pool
        last[key] = generator.choice(options)
        return last[key]
    since_card = None  # urutan klip sejak card terakhir habis
    for entry in entries[1:]:
        covered = any(c["numberFrom"] <= entry["from"] < c["cardFrom"] + c["cardDuration"] for c in countdown)
        if covered:  # masuk card udah punya bunyi sendiri
            since_card = 0
            continue
        if since_card is not None:
            since_card += 1
        if entry["from"] in same_clip and since_card != 1:  # klip yang sama lanjut: bukan transisi
            continue
        if entry["from"] < hook_end:  # di dalam hook: camera flash + 1 SFX hook acak + flash putih
            if "hook_cut" in files:
                if mode != "none":
                    add("hook_cut", entry["from"] - SFX_LEAD_FRAMES)
                if hook_extras and mode == "click_random":
                    add(pick_extra(hook_extras, "hook", hook_rng), entry["from"] - SFX_LEAD_FRAMES, align_to="hook_cut")
                flashes.append({"from": entry["from"], "durationInFrames": FLASH_FRAMES})
            continue
        frame = entry["from"] - SFX_LEAD_FRAMES
        if since_card == 1 and "item_reveal" in files:
            if mode != "none":
                add("item_reveal", frame)
            reveals.append({"from": entry["from"], "durationInFrames": INTRO_FRAMES})
        else:
            if mode != "none":
                add("cut", frame)
            pick = pick_extra([None, *extras], "main", rng) if extras and mode == "click_random" else None
            if pick:
                add(pick, frame, align_to="cut")
    for overlay in overlays:
        add("overlay", overlay["from"])
    for emoji in emojis:
        add("emoji", emoji["from"])
    for action in cta:
        add("click", action["from"] + action["clickAt"] - CLICK_LEAD_FRAMES)
    for item in audio.get("custom", []):  # kedengeran pas di detiknya: mulai lebih awal sebesar hening di depan file
        sfx.append({"src": item["src"], "from": max(0, to_frame(item["at_s"] - item.get("onset", 0.0))),
                    "volume": CUSTOM_SFX_VOLUME})
    sfx.sort(key=lambda s: s["from"])
    return bgm, sfx, reveals, flashes


SUBJECT_BOX = 820  # ukuran box klip di SubjectCard.tsx


def _add_blurs(blurs: dict, shots: list[dict], entries: list[dict], countdown: list[dict], fg_min_ratio: float) -> None:
    """Kotak blur teks (0..1 per klip) → piksel layar di tiap shot, dan piksel box di card yang nampilin klip itu."""
    size = {s["file"].replace("\\", "/"): (s["width"], s["height"]) for s in shots}
    found = {k.replace("\\", "/"): v for k, v in blurs.items()}
    for entry in entries:
        if entry["src"] in found:
            w, h = size[entry["src"]]
            entry["blurs"] = [dict(zip(("x", "y", "w", "h"), screen_box(tuple(b), w, h, fg_min_ratio=fg_min_ratio)))
                              for b in found[entry["src"]]]
    for card in countdown:
        if card["src"] in found:
            w, h = size[card["src"]]
            card["blurs"] = [cover_box(tuple(b), w, h, SUBJECT_BOX, SUBJECT_BOX) for b in found[card["src"]]]


def _point_ranges(timings: list[dict], marks: dict | None) -> list[tuple[int, int]] | None:
    """Rentang frame beat point (beat point yang nyambung digabung). None = nggak ada info tanda → semua shot."""
    if marks is None or not timings:
        return None
    ranges: list[tuple[int, int]] = []
    for timing, mark in zip(timings, marks["beats"]):
        if not mark.get("point"):
            continue
        start, end = to_frame(timing["start_s"]), to_frame(timing["end_s"])
        if ranges and ranges[-1][1] >= start:
            ranges[-1] = (ranges[-1][0], end)
        else:
            ranges.append((start, end))
    return ranges


def _overlays(detections: dict | None, entries: list[dict], countdown: list[dict],
              point_ranges: list[tuple[int, int]] | None) -> list[dict]:
    if not detections:
        return []
    out = []
    for entry in entries:
        points = (detections.get(entry["src"]) or {}).get("points")
        covered = any(c["numberFrom"] <= entry["from"] < c["cardFrom"] + c["cardDuration"] for c in countdown)
        if not points or covered:
            continue
        entry_end = entry["from"] + entry["durationInFrames"]
        windows = [(entry["from"], entry_end)] if point_ranges is None else [
            (max(entry["from"], a), min(entry_end, b)) for a, b in point_ranges if a < entry_end and b > entry["from"]]
        for start, end in windows:  # klip panjang (hook nyambung) bisa nutup beberapa beat point
            begin = start + OVERLAY_DELAY_FRAMES
            duration = end - OVERLAY_END_GAP_FRAMES - begin
            if duration < OVERLAY_MIN_FRAMES:
                continue
            number = len(out) + 1
            out.append({
                "type": "circle" if number % CIRCLE_EVERY == 0 else "arrow",
                "color": OVERLAY_COLORS[len(out) % len(OVERLAY_COLORS)],
                "from": begin, "durationInFrames": duration,
                "keyframes": [{"frame": entry["from"] + to_frame(p["t"]) - begin, "x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"]}
                              for p in points],
            })
    return out


def _faktacuil_arrow(detections: dict | None, entries: list[dict], shots: list[dict]) -> list[dict]:
    """Satu panah di shot pertama, nunjuk subjek yang dibahas voice (kalimat hook)."""
    if not entries or not shots or shots[0].get("auto_cta"):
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


def _top3_cta(words: list[dict], beat_of: list[int], beats: list[dict], countdown: list[dict], total: int) -> list[dict]:
    """CTA Top 3 mengikuti urutan ucapan, dan selesai sebelum kartu nomor satu."""
    from mayzfact.narration import cta_beat_indices

    allowed = set(cta_beat_indices(beats))
    stop = next((c["numberFrom"] for c in countdown if c["number"] == 1), total)
    actions = []
    for beat in sorted(allowed):
        local = [w for w, b in zip(words, beat_of) if b == beat]
        tokens = [w["text"] for w in local]
        for i, w in enumerate(local):
            kind = "subscribe" if _clean(w["text"]) in SUBSCRIBE else "like" if is_like_cta(tokens, i) else None
            if kind and (start := to_frame(w["start_s"])) < stop:
                actions.append((kind, max(0, start)))
    out = []
    for i, (kind, start) in enumerate(actions):
        end = min(stop, actions[i + 1][1] if i + 1 < len(actions) else stop, start + CTA_FRAMES[kind])
        if end > start:
            out.append({"kind": kind, "from": start, "durationInFrames": end - start,
                        "clickAt": min(CTA_CLICK[kind], end - start - 1)})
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
            if kind == "like" and scene.get("format") == "emoji_question":
                click = 0
            out.append({"kind": kind, "from": start, "durationInFrames": end - start,
                        "clickAt": min(click, end - start - 1)})
    return out


def _emojis(words: list[dict], beat_of: list[int], marks: dict | None, cta: list[dict], countdown: list[dict],
            total: int) -> list[dict]:
    """Emoji muncul di kata pemicunya dan boleh nyebrang ke beat berikutnya (kayak 🍀 di source), maksimal 2.5 detik.

    Berhenti sebelum emoji berikutnya, card countdown berikutnya, CTA, atau akhir video. Kalau nabrak CTA, mulai setelah
    CTA. Kalau kata pemicunya mepet card/CTA, mulainya dimajuin ke kata sebelumnya di beat itu (kayak 🤯 di source).
    """
    if not marks:
        return []

    def stop(frame: int) -> int:
        return min([total] + [c["numberFrom"] for c in countdown if c["numberFrom"] > frame]
                   + [c["from"] for c in cta if c["from"] > frame])

    def hits_cta(begin: int, end: int) -> bool:
        return any(c["from"] < end and begin < c["from"] + c["durationInFrames"] for c in cta)

    starts = []
    for index, mark in enumerate(marks["beats"]):
        src = marks.get("emoji", {}).get(mark.get("emoji") or "")
        in_beat = [w for w, b in zip(words, beat_of) if b == index]
        if not src or not in_beat:
            continue
        at = next((i for i, w in enumerate(in_beat)
                   if mark.get("emoji_word") and mark["emoji_word"] in re.findall(r"[\w']+", w["text"].lower())), 0)
        start = to_frame(in_beat[at]["start_s"])
        for action in sorted(cta, key=lambda c: c["from"]):
            if action["from"] <= start < action["from"] + action["durationInFrames"]:
                start = action["from"] + action["durationInFrames"]
        while at > 0 and stop(start) - start < EMOJI_FIT_FRAMES:
            earlier = to_frame(in_beat[at - 1]["start_s"])
            if hits_cta(earlier, start):
                break
            at, start = at - 1, earlier
        starts.append((start, src))
    starts.sort()
    out = []
    for i, (start, src) in enumerate(starts):
        if any(c["numberFrom"] <= start < c["cardFrom"] + c["cardDuration"] for c in countdown):
            continue  # jatuh di atas card countdown
        end = min([start + EMOJI_MAX_FRAMES, stop(start)] + [s for s, _ in starts[i + 1:i + 2]])
        if end - start >= EMOJI_MIN_FRAMES:
            out.append({"src": src, "from": start, "durationInFrames": end - start})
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
    marks: dict | None = None,
    voice_envelope: Any = None,
    blurs: dict | None = None,
    audio_file: str = "voice.mp3",
    cta_emoji_src: str | None = None,
    log: Callable[[str], None] = print,
) -> dict:
    shots = clips["shots"]
    if not shots:
        raise PipelineError("timeline", "clips.json kosong.")
    faktacuil = bool(script) and script.get("narration_mode") == "faktacuil"
    box_captions = faktacuil and script.get("caption_style") == "box"
    if faktacuil:  # tanpa emoji/tanda beat; panah cuma 1 di shot pertama (nunjuk konteks hook)
        marks = None
    total = math.ceil(audio_duration_s * FPS - 1e-6)
    entries = _shot_entries(shots, total, fg_min_ratio)
    countdown: list[dict] = []
    captions: list[dict] = []
    emojis: list[dict] = []
    cta: list[dict] = []
    timings: list[dict] = []
    words: list[dict] = []
    beat_of: list[int] = []
    if script and alignment:
        try:
            words = word_timings(alignment)
            if voice_envelope is not None:
                words = snap_word_starts(words, voice_envelope)
            # frame shot yang mulai beat baru (clips.json nyimpen beat-nya); dipakai buat ujung box subjek
            beat_starts = [e["from"] for i, (e, s) in enumerate(zip(entries, shots))
                           if i and s.get("beat") is not None and s.get("beat") != shots[i - 1].get("beat")]
            countdown, spans, subject_words = _countdown(script["beats"], alignment, words, audio_duration_s, entries, total, log,
                                                         beat_starts)
            beat_of = _beat_of(words, script["beats"])
            keywords = {i: b.get("keyword", "") for i, b in enumerate(script["beats"])} if faktacuil else None
            captions = _captions(words, audio_duration_s, spans, subject_words, total, keywords, beat_of, box_captions)
            timings = beat_timings(beat_texts(script["beats"]), alignment, audio_duration_s)
            cta = [] if faktacuil else _top3_cta(words, beat_of, script["beats"], countdown, total)
            emojis = _emojis(words, beat_of, marks, cta, countdown, total)
        except (PipelineError, IndexError, KeyError) as exc:  # caption/card cuma hiasan: timeline tetap jadi tanpa itu
            reason = exc.message.splitlines()[0] if isinstance(exc, PipelineError) else f"alignment nggak lengkap ({exc!r})"
            log(f"[timeline] caption & countdown dilewat: {reason}")
            countdown, captions, emojis, cta, timings = [], [], [], [], []
            words, beat_of = [], []
    scene = build_scene(script, shots, entries, words, beat_of, countdown, total) if script else None
    if script and script.get('cta_scene') and not scene:
        log("[timeline] scene CTA dilewat: blok CTA nggak kebentuk")
        cta = []
    if scene:
        begin, end = scene['from'], scene['from'] + scene['durationInFrames']
        emojis = [e for e in emojis if e['from'] + e['durationInFrames'] <= begin or e['from'] >= end]
        if faktacuil:  # gaya FaktaBor: pill like di atas klip CTA dari brief, klipnya tampil normal
            cta = _faktacuil_clicks(scene)
            if scene.get('format') in FAKTACUIL_EMOJI_FORMATS and cta_emoji_src:
                scene['emojiSrc'] = cta_emoji_src
        else:
            for e in entries:
                if begin <= e['from'] < end:
                    e['decorative'] = True
    _add_blurs(blurs or {}, shots, entries, countdown, fg_min_ratio)
    shown = (_faktacuil_arrow(overlays, entries, shots) if faktacuil
             else _overlays(overlays, entries, countdown, _point_ranges(timings, marks)))
    if scene:
        shown = [e for e in shown if e['from'] + e['durationInFrames'] <= begin or e['from'] >= end]
    hook_end = 0 if faktacuil else max(
        (e["from"] + e["durationInFrames"] for e, s in zip(entries, shots) if s.get("hook_segment") is not None), default=0)
    # shot yang ngelanjutin link/klip yang sama kayak shot sebelumnya nggak dapat bunyi/efek transisi
    same_clip = {e["from"] for i, (e, s) in enumerate(zip(entries, shots)) if i and _continues(shots[i - 1], s)}
    bgm_volume = (audio or {}).get("bgm_volume", FAKTACUIL_BGM_VOLUME) if faktacuil else BGM_VOLUME
    bgm, sfx, reveals, flashes = _sound(audio, entries, countdown, shown, emojis, cta, hook_end, total, same_clip,
                                        bgm_volume=bgm_volume)
    data = {
        "fps": FPS,
        "width": FRAME_W,
        "height": FRAME_H,
        "durationInFrames": total,
        "audio": audio_file,
        "photoZoom": PHOTO_ZOOM,
        "shots": entries,
        "countdown": countdown,
        "captions": captions,
        "overlays": shown,
        "emojis": emojis,
        "bgm": bgm,
        "sfx": sfx,
        "intro": {"durationInFrames": INTRO_FRAMES} if audio and "hook" in audio.get("sfx", {}) else None,
        "transitions": reveals,
        "flashes": flashes,
    }
    if scene:
        data['ctaScene'] = scene
    if faktacuil:
        data["captionStyle"] = "faktacuil-box" if box_captions else "faktacuil"
    return data


# Field frame yang dikali pas render 60fps; animasinya tetap dihitung di satuan 30 (D-072).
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
                 audio: dict | None = None, overlays: dict | None = None, marks: dict | None = None,
                 blurs: dict | None = None, cta_emoji_src: str | None = None,
                 log: Callable[[str], None] = print) -> dict:
    audio_file = tts.get("audio_file", "voice.mp3")
    if audio_file not in ("voice.mp3", "voice.wav"):
        raise PipelineError("timeline", "audio_file di tts.json harus voice.mp3 atau voice.wav.")
    voice = paths.root / audio_file
    if "audio_file" in tts and not voice.is_file():
        raise PipelineError("timeline", f"Audio {audio_file} dari tts.json nggak ditemukan. Pulihkan file aslinya.")
    envelope = None
    if voice.exists():
        from mayzfact.voice_onset import voice_envelope

        try:
            envelope = voice_envelope(voice)
        except Exception as exc:  # cuma buat ngepasin timing caption/card; tanpa ini tetap jalan pakai alignment
            log(f"[timeline] energi suara gagal dibaca, timing pakai alignment: {exc}")
    data = build_timeline(clips, tts["duration_s"], fg_min_ratio, script=script, alignment=tts.get("alignment"),
                          audio=audio, overlays=overlays, marks=marks, voice_envelope=envelope, blurs=blurs,
                          audio_file=audio_file, cta_emoji_src=cta_emoji_src, log=log)
    try:
        data = scale_frames(data, clips.get("fps", FPS))
    except ValueError as exc:
        raise PipelineError("timeline", str(exc)) from exc
    write_json_atomic(paths.timeline_json, data)
    return data
