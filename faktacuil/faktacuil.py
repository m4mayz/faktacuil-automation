"""Konstanta dan aturan murni buat format FaktaCuil."""

import math
import re

from faktacuil.cta import SUBSCRIBE, clean
from faktacuil.models import (
    FAKTACUIL_EMOJI_FORMATS,
    FAKTACUIL_SUBSCRIBE_FORMATS,
    FaktaCuilCtaScene,
    Script,
)
from faktacuil.text import clean_text

VOICE_SAMPLE_TEXT_ID: str = (
    "Kenapa kucing suka banget masuk ke kardus? Padahal kardus itu sempit dan nggak empuk. "
    "Tapi coba tekan like dulu, apakah like-mu berubah jadi madu? Ternyata ruang sempit bikin kucing "
    "merasa lebih aman, jadi dia bisa santai tanpa takut diganggu."
)

# Sampel Eric: 40 kata / 17,60 detik, eleven_v3, stability 0.5, tanpa delivery tag.
FAKTACUIL_RAW_WPS: float = 2.27


ID_LIKE_VERBS = {"tekan", "pencet", "klik", "kasih", "tekanlah"}
ID_COMMENT = {"komen", "komentar", "comment"}
EMOJI_QUESTION_START = re.compile(r"^lalu\s+mengapa\b", re.IGNORECASE)
EMOJI_QUESTION = re.compile(r"lalu\s+mengapa\s+.+\s+saat\s+kamu\s+menekan\s+(?:tombol\s+)?like\?", re.IGNORECASE)

# Animasi like bertema YouTube (redesign Okt 2025) yang bentuknya udah kebukti; emoji lain nggak muncul pas like.
# Kunci tanpa U+FE0F biar "✈️" dan "✈" sama-sama cocok.
YT_LIKE_EMOJI: dict[str, str] = {
    "💡": "learning", "🎵": "music", "✈": "travel", "🛞": "motorvehicle", "🍴": "cooking",
    "🐱": "cat", "🐾": "dog", "😂": "comedy", "😱": "horror", "📺": "tv",
    "🏀": "basketball", "🏈": "football", "⚽": "soccer", "🏏": "cricket", "⚾": "baseball",
    "🎾": "tennis", "⛳": "golf",
}


def _like_verb_index(tokens: list[str], j: int, *, question: bool = False) -> int | None:
    """Index kata kerja ajakan sebelum `like` ("tekan like", "tekan tombol like"), atau None."""
    for k in (j - 1, j - 2):
        if k < 0:
            break
        verb = clean(tokens[k])
        if verb in ID_LIKE_VERBS or (question and verb == "menekan"):
            return k
        if k == j - 1 and clean(tokens[k]) != "tombol":
            break
    return None


def id_like_positions(tokens: list[str], *, question: bool = False) -> list[int]:
    return [j for j, t in enumerate(tokens)
            if clean(t) == "like" and _like_verb_index(tokens, j, question=question) is not None]


def id_like_begin(tokens: list[str], j: int) -> int:
    verb = _like_verb_index(tokens, j)
    if verb is None:
        return j
    return verb - 1 if verb and clean(tokens[verb - 1]) == "coba" else verb


def faktacuil_cta_indices(beats: list, fmt: str | None = None) -> list[int]:
    tokens = [[clean(t) for t in _beat_text(b).split()] for b in beats]
    quiz = quiz_index(beats)
    # beat kuis nggak pernah jadi anchor walau kalimatnya nyebut "like"
    anchors = [i for i, toks in enumerate(tokens)
               if i != quiz and any(t.startswith("like") or t in SUBSCRIBE or t in ID_COMMENT for t in toks)]
    if not anchors:
        return []
    lo, hi = anchors[0], anchors[-1]
    if fmt == "emoji_question":
        if lo > 0 and not EMOJI_QUESTION_START.match(_beat_text(beats[lo]).lstrip()) and (
            EMOJI_QUESTION_START.match(_beat_text(beats[lo - 1]).lstrip())
        ):
            lo -= 1
        return list(range(lo, hi + 1))
    for word in LINK_WORDS:  # beat objek/emoji tanpa "like" tetap kehitung bagian blok CTA
        if any(t.startswith(word) for i in range(lo, hi + 1) for t in tokens[i]):
            continue
        if word == "muncul":  # beat objek ("... bisa muncul madu") selalu setelah ajakan like
            if hi + 1 < len(beats) and hi + 1 != quiz and any(t.startswith(word) for t in tokens[hi + 1]):
                hi += 1
        elif lo > 0 and hi == len(beats) - 1 and any(t.startswith(word) for t in tokens[lo - 1]):
            # emoji cuma lead-in CTA akhir; beat salah kaprah sebelum CTA nggak ikut kesedot
            lo -= 1
    return list(range(lo, hi + 1))


QUIZ_PHRASE: str = "berapa kali aku bilang"
LINK_WORDS: tuple[str, ...] = ("muncul", "emoji")  # kata penghubung beat objek/emoji ke blok CTA


def _beat_text(beat) -> str:
    return beat["text"] if isinstance(beat, dict) else beat.text


def quiz_index(beats: list) -> int | None:
    """Index beat pertama yang nyebut frasa kuis; token di-clean biar "Nah," dan spasi dobel tetap ketemu."""
    phrase = QUIZ_PHRASE.split()
    for i, beat in enumerate(beats):
        tokens = [clean(t) for t in _beat_text(beat).split()]
        if any(tokens[j:j + len(phrase)] == phrase for j in range(len(tokens) - len(phrase) + 1)):
            return i
    return None


def count_word(text: str, word: str) -> int:
    """Kata utuh doang: "Kardus," dan "KARDUS" dihitung, "kardusnya"/"kardus-kardus" nggak."""
    return sum(1 for t in text.split() if clean(t) == word.lower())


def quiz_count(beats: list, word: str) -> int:
    """Jumlah `word` sebelum beat kuis; kalimat kuisnya sendiri nggak dihitung."""
    quiz = quiz_index(beats)
    if quiz is None:
        return 0
    return sum(count_word(_beat_text(b), word) for b in beats[:quiz])


# Beat "Number three, X." gaya countdown nggak dipakai FaktaCuil; titik cuma pemisah kalau diikutin spasi ("Number 1.5 juta").
_COUNTDOWN = re.compile(r"^\s*number\s+(\w+)\s*(?:[,:\-–]|\.(?=\s))\s*(?:the\s+)?(.+?)\s*[.!?]*\s*$", re.IGNORECASE)
_COUNTDOWN_WORDS = frozenset({"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"})


def _is_countdown(text: str) -> bool:
    match = _COUNTDOWN.match(clean_text(text or ""))
    if not match:
        return False
    token = match.group(1).lower()
    return token in _COUNTDOWN_WORDS or (token.isdigit() and 0 < int(token) < 100)


# Format CTA FaktaCuil lama yang udah dihapus di CTA v2 (D-061); naskah lama ditolak, file dibiarin.
LEGACY_CTA_FORMATS: tuple[str, ...] = ("question", "reveal", "escape", "escalate")


def faktacuil_word_range(video_speed: float) -> tuple[int, int, int]:
    """(target, bawah, atas) jumlah kata buat final 25 detik (20-30 detik)."""
    from faktacuil.narration import validate_video_speed

    validate_video_speed(video_speed)
    k = video_speed * FAKTACUIL_RAW_WPS
    # round(…, 6) buang noise float, misal 20 * 2.2 = 44.00000000000001
    return round(25 * k), math.ceil(round(20 * k, 6)), math.floor(round(30 * k, 6))


THEME_NOUNS_ID: dict[str, tuple[str, ...]] = {
    "volcano": ("gunung berapi", "gunung meletus", "gunung api"),
    "unicorn": ("unicorn",),
    "honey": ("madu",),
    "puppy": ("anak anjing", "anjing"),
    "lion": ("singa",),
    "shark": ("hiu", "ikan hiu"),
    "toilet": ("kloset jongkok", "toilet"),
    "cat": ("kucing", "anak kucing"),
    "zebra": ("zebra", "zebra cross"),
    "wheel": ("roda mobil", "ban mobil"),
    "chili": ("cabai", "cabe"),
    "golfball": ("bola golf",),
}


def faktacuil_problems(script: Script) -> list[str]:
    """Aturan naskah FaktaCuil v2; F11 (panjang) dicek di check_script."""
    beats = script.beats
    problems: list[str] = []
    if any(_is_countdown(b.text) for b in beats):
        problems.append('FaktaCuil beats must not use "Number N," countdown announcements.')
    for n, b in enumerate(beats, start=1):
        if b.point or b.emoji or b.emoji_word:
            problems.append(f"FaktaCuil: panah cuma otomatis di shot pertama; beat {n} must have point=false and empty emoji fields.")
        if b.queries and len(b.queries) < 2:
            problems.append(f"Beat {n} needs at least 2 search queries.")
        if any(not q.isascii() for q in b.queries):
            problems.append(f"Beat {n} search query must be English (ASCII only).")
    quiz = quiz_index(beats)
    scene = script.cta_scene
    fmt = scene.format if isinstance(scene, FaktaCuilCtaScene) else None
    cta = faktacuil_cta_indices(beats, fmt)
    if scene is None and cta:
        problems.append("FaktaCuil has CTA beats but no cta_scene. Set cta_scene or rewrite the beats.")
    elif scene is not None and not cta:
        problems.append("FaktaCuil cta_scene is set but no CTA beat was found. Write the CTA sentences from the skill.")
    if (quiz is None) != (script.cta_quiz is None):
        problems.append('FaktaCuil needs cta_quiz and the quiz beat ("berapa kali aku bilang") together, or neither.')
    if fmt in FAKTACUIL_EMOJI_FORMATS and (quiz is not None or script.cta_quiz is not None):
        problems.append("FaktaCuil emoji CTA cannot be combined with the quiz.")
    if (isinstance(scene, FaktaCuilCtaScene) and scene.format in FAKTACUIL_EMOJI_FORMATS
            and scene.emoji.replace("\ufe0f", "") not in YT_LIKE_EMOJI):
        problems.append(f"FaktaCuil emoji CTA {scene.emoji!r} is not a YouTube like animation; "
                        f"pick the one matching the topic: {' '.join(YT_LIKE_EMOJI)}.")
    if scene is not None and cta:
        problems.extend(_cta_problems(script, cta, fmt))
    if quiz is not None:
        problems.extend(_quiz_problems(script, quiz))
    for n, b in enumerate(beats, start=1):
        if b.keyword and (n - 1 in cta or n - 1 == quiz or clean(b.keyword) not in {clean(t) for t in b.text.split()}
                          or len(b.keyword.split()) != 1):
            problems.append(f"Beat {n} keyword {b.keyword!r} must be one word that appears in the beat text (and not in CTA beats).")
    return problems


def _cta_problems(script: Script, cta: list[int], fmt: str | None) -> list[str]:
    beats = script.beats
    problems: list[str] = []
    quiz = quiz_index(beats)
    question = fmt == "emoji_question"
    subscribes = fmt in FAKTACUIL_SUBSCRIBE_FORMATS
    if fmt in FAKTACUIL_EMOJI_FORMATS:
        if len(cta) > 2 or cta[-1] != len(beats) - 1:
            problems.append("FaktaCuil emoji CTA must be the last 1-2 beats.")
    else:
        if not 1 <= len(cta) <= 3:
            problems.append("FaktaCuil CTA must be one contiguous block of 1-3 beats.")
        if not [i for i in range(1, cta[0]) if i not in cta]:
            problems.append("FaktaCuil needs at least one misconception beat between the hook and the CTA.")
        answers = [i for i in range(cta[-1] + 1, len(beats)) if i != quiz]
        if len(answers) < 2:
            problems.append("FaktaCuil needs at least two answer beats after the CTA.")
    tokens = [beats[i].text.split() for i in cta]
    cleaned = {clean(t) for ts in tokens for t in ts}
    invites = sum(len(id_like_positions(ts, question=question)) for ts in tokens)
    if invites != 1 or cleaned & ID_COMMENT or (not subscribes and cleaned & SUBSCRIBE):
        tail = "must not ask to comment." if subscribes else "must not ask to subscribe or comment."
        problems.append(f'FaktaCuil CTA must invite exactly one like ("tekan like") and {tail}')
    if subscribes and not cleaned & SUBSCRIBE:
        problems.append('FaktaCuil subscribe CTA must ask to subscribe ("subscribe if it worked").')
    if subscribes and cleaned & SUBSCRIBE:
        flat = [t for i in cta for t in beats[i].text.split()]
        first_sub = next(j for j, t in enumerate(flat) if clean(t) in SUBSCRIBE)
        likes_at = id_like_positions(flat)
        if likes_at and first_sub < likes_at[0]:
            problems.append("FaktaCuil subscribe CTA must ask to subscribe after the like invite.")
    if fmt in ("lucky", "subscribe"):
        theme = script.cta_scene.theme
        nouns = "|".join(re.escape(n) for n in THEME_NOUNS_ID[theme])
        if not any(clean(t).startswith("muncul") for ts in tokens for t in ts):
            problems.append("FaktaCuil CTA must say 'muncul' so the object beat stays inside the block.")
        if not any(re.search(rf"\b(?:{nouns})\b", beats[i].text, re.I) for i in cta):
            problems.append(f"FaktaCuil CTA must name the sticker object {theme!r}; "
                            "if that object has no sticker yet, make one first.")
    if fmt == "emoji":
        if "emoji" not in cleaned or not beats[cta[-1]].text.rstrip().endswith("?"):
            problems.append("FaktaCuil emoji CTA must say 'emoji' and its last beat must end with '?'.")
    if question and not EMOJI_QUESTION.fullmatch(" ".join(beats[i].text.strip() for i in cta)):
        problems.append('FaktaCuil emoji_question CTA must follow "Lalu mengapa ... saat kamu menekan like?".')
    for i in cta:
        tokens_i = [clean(t) for t in beats[i].text.split()]
        linked = any(t.startswith("muncul") or t.startswith("emoji") or t in SUBSCRIBE for t in tokens_i)
        if any(t.startswith("like") for t in tokens_i) and not (id_like_positions(tokens_i, question=question) or linked):
            problems.append(f"Beat {i + 1} uses 'like' outside the CTA; rephrase it so it is not part of the CTA block.")
            continue
        if beats[i].subject:
            problems.append(f"CTA beat {i + 1} must have an empty subject.")
    return problems


def _quiz_problems(script: Script, quiz: int) -> list[str]:
    beats = script.beats
    problems: list[str] = []
    if quiz != len(beats) - 1:
        problems.append("FaktaCuil quiz beat must be the last beat.")
    if beats[quiz].subject:
        problems.append(f"CTA beat {quiz + 1} must have an empty subject.")
    config = script.cta_quiz
    if config is None:
        return problems
    if clean(config.word) not in {clean(t) for t in beats[quiz].text.split()}:
        problems.append(f"FaktaCuil quiz beat must name cta_quiz.word {config.word!r}.")
    count = quiz_count(beats, config.word)
    if count < 2:
        problems.append(f"FaktaCuil {config.word!r} must be said at least twice before the quiz.")
    elif config.answer != count:
        problems.append(f"cta_quiz.answer is {config.answer} but {config.word!r} is said {count} times before the quiz beat. "
                        f"Set answer to {count}.")
    return problems
