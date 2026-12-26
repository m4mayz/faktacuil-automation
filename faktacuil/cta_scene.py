"""Stage scene CTA dari kata alignment asli, atau batas struktur yang dilabeli jujur."""
from __future__ import annotations

import math

from faktacuil.cta import SUBSCRIBE, clean
from faktacuil.faktacuil import faktacuil_cta_indices, id_like_begin, id_like_positions
from faktacuil.models import FAKTACUIL_EMOJI_FORMATS, FAKTACUIL_SUBSCRIBE_FORMATS


def build_scene(script: dict, shots: list[dict], entries: list[dict], words: list[dict], beat_of: list[int],
                total: int) -> dict | None:
    return build_faktacuil_scene(script, shots, entries, words, beat_of, total)


def build_faktacuil_scene(script: dict, shots: list[dict], entries: list[dict], words: list[dict],
                          beat_of: list[int], total: int) -> dict | None:
    """Scene CTA FaktaCuil: like selalu ada; subscribe nambah stage; emoji tahan sampai video selesai."""
    config = script.get('cta_scene')
    if not config:
        return None
    beats = script['beats']
    fmt = config.get('format')
    fmt = fmt if fmt in FAKTACUIL_EMOJI_FORMATS or fmt in ('lucky', 'subscribe') else 'lucky'
    question = fmt == 'emoji_question'
    subscribes = fmt in FAKTACUIL_SUBSCRIBE_FORMATS
    allowed = faktacuil_cta_indices(beats, fmt)
    spans = [(s, e) for s, e in zip(shots, entries) if s.get('beat') in set(allowed)]
    if not spans:
        return None
    start = min(e['from'] for _, e in spans)
    stop = total if fmt in FAKTACUIL_EMOJI_FORMATS else faktacuil_cta_stop(shots, entries, allowed, total)
    if stop <= start:
        return None
    cues: dict[str, dict] = {}
    emoji_at = question_emoji_word(words, beat_of, allowed) if question else None
    like_begin = None
    sub_beat = None
    for beat in allowed:
        local = [w for w, b in zip(words, beat_of) if b == beat]
        texts = [x['text'] for x in local]
        likes = set(id_like_positions(texts, question=question))
        if sub_beat is None and subscribes and any(clean(t) in SUBSCRIBE for t in beats[beat]['text'].split()):
            sub_beat = beat
        for i, w in enumerate(local):
            frame = int(math.floor(w['start_s'] * 30 + .5))
            if not start <= frame < stop:
                continue
            if 'like' not in cues and (w is emoji_at or fmt == 'emoji' and clean(w['text']) == 'emoji'):
                # klik like + emoji muncul di kata emoji-nya; kata like di akhir kalimat kelamaan
                cues['like'] = dict(kind='like', word=w['text'], **{'from': frame})
                like_begin = start  # pill udah tampil dari awal blok CTA
            elif fmt != 'emoji' and 'like' not in cues and i in likes:
                cues['like'] = dict(kind='like', word=w['text'], **{'from': frame})
                begin = id_like_begin(texts, i)
                like_begin = start if question else max(start, int(math.floor(local[begin]['start_s'] * 30 + .5)))
            if subscribes and 'subscribe' not in cues and clean(w['text']) in SUBSCRIBE:
                cues['subscribe'] = dict(kind='subscribe', word=w['text'], **{'from': frame})
    if like_begin is None:  # alignment kosong: mulai dari shot pertama beat yang nyebut ajakan like
        like_beat = next((b for b in allowed if id_like_positions(beats[b]['text'].split(), question=question)), None)
        if like_beat is not None:
            like_begin = min((e['from'] for s, e in spans if s.get('beat') == like_beat), default=None)
    if like_begin is None:
        return None
    sub_from = None
    if subscribes:
        if 'subscribe' in cues:
            sub_from = max(start, cues['subscribe']['from'])
        elif sub_beat is not None:
            sub_from = min((e['from'] for s, e in spans if s.get('beat') == sub_beat), default=None)
        if sub_from is not None and sub_from <= like_begin:
            sub_from = None
            cues.pop('subscribe', None)  # subscribe diucapin sebelum like: cue dibuang biar nggak ada SFX klik tanpa pill
    stages = []
    like_end = sub_from if sub_from is not None else stop
    if like_end > like_begin:
        stage = dict(kind='like', durationInFrames=like_end-like_begin,
                     timing='word' if 'like' in cues and fmt != 'emoji' else 'structure', **{'from': like_begin})
        if 'like' in cues:
            stage['triggerAt'] = cues['like']['from'] - like_begin
        stages.append(stage)
    if sub_from is not None and stop > sub_from:
        stage = dict(kind='subscribe', durationInFrames=stop-sub_from,
                     timing='word' if 'subscribe' in cues else 'structure', **{'from': sub_from})
        if 'subscribe' in cues:
            stage['triggerAt'] = cues['subscribe']['from'] - sub_from
        stages.append(stage)
    scene = dict(style='faktacuil', format=fmt, durationInFrames=stop-start, stages=stages,
                 cues=sorted(cues.values(), key=lambda c: c['from']), **{'from': start})
    if config.get('theme'):
        scene['theme'] = config['theme']
    if fmt in FAKTACUIL_EMOJI_FORMATS and config.get('emoji'):
        scene['emoji'] = config['emoji']
    return scene


QUESTION_SKIP = {'muncul', 'ada', 'bisa', 'yang', 'keluar'}


def question_emoji_word(words: list[dict], beat_of: list[int], allowed) -> dict | None:
    """Kata pertama yang nyebut emoji di "Lalu mengapa <X> saat ...", mis. "roda" di "muncul roda mobil"."""
    after = False
    for w, b in zip(words, beat_of):
        if b not in allowed:
            continue
        t = clean(w['text'])
        if t == 'saat':
            return None
        if after and t not in QUESTION_SKIP:
            return w
        after = after or t == 'mengapa'
    return None


def faktacuil_cta_stop(shots: list[dict], entries: list[dict], allowed, total: int) -> int:
    """Scene FaktaCuil berhenti pas shot jawaban pertama (beat setelah blok CTA) mulai."""
    last = max(allowed)
    return min((e['from'] for s, e in zip(shots, entries) if s.get('beat', -1) > last), default=total)
