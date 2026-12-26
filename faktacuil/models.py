"""Schema naskah (ditulis agent ke runs/<id>/script.json) yang dipakai step-step setelahnya."""

import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FaktaCuilTheme = Literal["volcano", "unicorn", "honey", "puppy", "lion", "shark", "toilet", "cat", "zebra", "wheel", "chili", "golfball"]
FAKTACUIL_EMOJI_FORMATS = frozenset({"emoji", "emoji_question", "emoji_subscribe"})
FAKTACUIL_SUBSCRIBE_FORMATS = frozenset({"subscribe", "emoji_subscribe"})


def _is_emoji(value: str) -> bool:
    """1-16 karakter, tanpa ASCII/spasi, karakter pertama kategori So (emoji)."""
    return (1 <= len(value) <= 16 and not any(c.isascii() or c.isspace() for c in value)
            and unicodedata.category(value[0]) == "So")


class FaktaCuilCtaScene(BaseModel):
    """CTA FaktaCuil opsional: stiker di tengah atau emoji di akhir."""

    model_config = ConfigDict(extra="forbid")
    format: Literal["lucky", "subscribe", "emoji", "emoji_question", "emoji_subscribe"]
    theme: FaktaCuilTheme | None = None
    emoji: str = ""

    @model_validator(mode="after")
    def _fields_match_format(self):
        if self.format in FAKTACUIL_EMOJI_FORMATS:
            if self.theme is not None:
                raise ValueError("emoji CTA must not set theme.")
            if not _is_emoji(self.emoji):
                raise ValueError("emoji CTA needs one emoji character (a single pictograph).")
        else:
            if self.theme is None:
                raise ValueError(f"{self.format} CTA needs a sticker theme.")
            if self.emoji:
                raise ValueError(f"{self.format} CTA must not set emoji.")
        return self


class CtaQuiz(BaseModel):
    """CTA-2: kuis hitung kata. `answer` dicek check-script dan dipakai metadata, bukan render."""

    model_config = ConfigDict(extra="forbid")
    word: str = Field(min_length=1, max_length=40, pattern=r"^[\w-]+$")
    answer: int = Field(strict=True, ge=1, le=99)


class Beat(BaseModel):
    text: str
    media: Literal["video", "photo"]
    queries: list[str]
    subject: str = ""  # hewan/objek yang lagi dibahas, dipakai buat nilai relevansi klip
    # Field tanda beat lama: naskah FaktaCuil wajib kosong (dicek faktacuil_problems), tetap dibaca biar run lama valid.
    point: bool = False
    emoji: str = ""
    emoji_word: str = ""
    keyword: str = ""  # kata di beat ini yang dikasih highlight, dipakai format faktacuil


class Script(BaseModel):
    narration_mode: Literal["faktacuil"]  # cuma FaktaCuil (D-080); naskah format lain ditolak load_script
    approved_word_count: int | None = Field(default=None, strict=True, ge=1, le=500)
    cta_scene: FaktaCuilCtaScene | None = None
    cta_quiz: CtaQuiz | None = None
    caption_style: Literal["word", "box"] = "word"  # "box": kotak per kata, 1 tampilan per beat (FaktaCuil, D-069)
    beats: list[Beat]
