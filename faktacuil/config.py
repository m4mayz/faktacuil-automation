"""Config: setting biasa di kode, rahasia dari .env + environment variable."""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable, Mapping
from urllib.parse import urlsplit

from dotenv import dotenv_values

from faktacuil.errors import PipelineError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = PROJECT_ROOT / "runs"
CACHE_DIR = PROJECT_ROOT / "cache"
MODELS_DIR = PROJECT_ROOT / "models"  # cache model ML (SigLIP, OWLv2), di-gitignore
DEFAULT_CHANNEL = "faktacuil"
FAKTACUIL_VOICES = ("Finn", "vivian", "tyo", "rocky", "rafiq")
TTS_PROVIDERS = ("elevenlabs", "voicestudio", "manual")


@dataclass(frozen=True)
class Settings:
    # Setting biasa: ubah langsung di sini (bukan lewat .env), biar harness mana pun bisa ngeditnya.
    tts_provider: str = "elevenlabs"  # override per-PC lewat settings.local.json, bukan .env
    voicestudio_url: str = "http://127.0.0.1:3900"
    voicestudio_voice: str = "default"  # isi nama/ID profil secara eksplisit di override lokal
    voicestudio_engine: str = "cosyvoice"
    voicestudio_language: str = "en"
    voicestudio_instruct: str = ""  # arahan delivery, bukan tag di naskah/caption
    voicestudio_audio_format: str = "mp3"  # WAV opt-in lokal; default lama tetap
    voicestudio_timeout: float = 900.0  # model lokal cold-start bisa lama
    manual_asr_model: str = "openai/whisper-small"  # timing kata suara upload manual
    manual_language: str = "en"
    elevenlabs_voice_id: str = "TX3LPaxmHKxFdv7VOQHJ"
    elevenlabs_model: str = "eleven_v3"
    # D-047: sample 2 disetujui, Natural + tag delivery hanya di request provider.
    elevenlabs_stability: float = 0.5
    elevenlabs_delivery_tag: str = "calm"  # kosong = tanpa prefix, bukan isi naskah/caption
    video_speed: float = 1.1  # suara dipercepat di step tts (nada tetap), video 1x (D-077); 1.0 = normal
    max_shot_seconds: float = 4.0
    fg_min_height_ratio: float = 0.5
    text_blur: bool = False  # blur teks klip (D-038) opt-in, default mati (D-086)
    video_fps: int = 30  # 60 cuma dari `run --fps 60`, versi final setelah preview dioke (D-076)
    rife_path: str = ""  # kosong = cari di PATH, terus ../tools/rife
    brief_port: int = 3100
    # Format FaktaCuil: voice, TTS, dan panjang shot sendiri; settings_for_mode nuker ke field biasa.
    faktacuil_elevenlabs_voice_id: str = "cjVigY5qzO86Huf0OWal"  # Eric (premade, bisa lewat API akun free)
    faktacuil_elevenlabs_delivery_tag: str = ""
    faktacuil_tts_provider: str = "elevenlabs"
    faktacuil_voicestudio_voice: str = "random"
    faktacuil_voicestudio_instruct: str = ""
    faktacuil_max_shot_seconds: float = 3.0  # 1 beat = 1 shot; median ±1,9 detik kayak FaktaBor (D-053)
    faktacuil_max_gap_s: float = 0.2  # hening antar kalimat dipotong, maksimal 0,2 detik (Akmal 2026-11-12)
    # Jam tayang WIB, diisi dari yang paling awal, maksimal 1 video/hari (D-095).
    faktacuil_slot_hours: tuple[int, ...] = (9, 12, 19)
    faktacuil_youtube_channel_id: str = "UCsEAAYtfNZis0dB5TkxtKQA"  # bukan rahasia; ID channel FaktaCuil hasil login

    def __post_init__(self) -> None:
        # VoiceStudio default 1.15x (tetap hormati override eksplisit kalau bukan default 1.1).
        if self.tts_provider == "voicestudio" and self.video_speed == 1.1:
            object.__setattr__(self, "video_speed", 1.15)

    # Rahasia: cuma dari .env + environment, jangan pernah di-print.
    elevenlabs_api_keys: tuple[str, ...] = field(default=(), repr=False)
    youtube_client_secret_json: str = field(default="", repr=False)  # JSON OAuth client
    youtube_token_json_faktacuil: str = field(default="", repr=False)  # token akun channel FaktaCuil
    facebook_page_token: str = field(default="", repr=False)  # token Halaman FaktaCuil
    ngrok_basic_auth: str = field(default="", repr=False)  # user:password buat tunnel ngrok


def _key_list(raw: str) -> tuple[str, ...]:
    """Beberapa API key dipisah koma, misal `key1,key2`."""
    return tuple(key.strip() for key in raw.split(",") if key.strip())


# .env cuma buat rahasia. Setting lain ada di default Settings di atas.
ENV_FIELDS: dict[str, tuple[str, Callable[[str], object]]] = {
    "ELEVENLABS_API_KEYS": ("elevenlabs_api_keys", _key_list),
    "YOUTUBE_CLIENT_SECRET_JSON": ("youtube_client_secret_json", str),
    "YOUTUBE_TOKEN_JSON_FAKTACUIL": ("youtube_token_json_faktacuil", str),
    "FACEBOOK_PAGE_TOKEN": ("facebook_page_token", str),
    "NGROK_BASIC_AUTH": ("ngrok_basic_auth", str),
}


def settings_from_env(env: Mapping[str, str | None]) -> Settings:
    values: dict[str, object] = {}
    for env_name, (field_name, cast) in ENV_FIELDS.items():
        raw = (env.get(env_name) or "").strip()
        if not raw:
            continue
        try:
            values[field_name] = cast(raw)
        except ValueError as exc:
            raise PipelineError("config", f"{env_name} nilainya nggak valid: {raw!r}") from exc
    return Settings(**values)


def load_settings(env_file: Path = PROJECT_ROOT / ".env") -> Settings:
    """Isi .env jadi default. Environment variable beneran (termasuk yang kosong) menang."""
    merged: dict[str, str | None] = dict(dotenv_values(env_file)) if env_file.exists() else {}
    merged.update({name: os.environ[name] for name in ENV_FIELDS if name in os.environ})
    settings = settings_from_env(merged)
    local_file = env_file.with_name("settings.local.json")
    if not local_file.exists():
        return settings
    try:
        values = json.loads(local_file.read_text(encoding="utf-8"))
        if not isinstance(values, dict):
            raise ValueError("harus object JSON")
        allowed = {"tts_provider", "voicestudio_url", "voicestudio_voice", "voicestudio_engine",
                   "voicestudio_timeout", "voicestudio_instruct", "voicestudio_audio_format",
                   "elevenlabs_delivery_tag", "elevenlabs_stability", "video_speed",
                   "faktacuil_tts_provider", "faktacuil_voicestudio_voice", "faktacuil_voicestudio_instruct",
                   "manual_asr_model", "rife_path"}
        if values.keys() - allowed:
            raise ValueError("ada field di luar setting TTS yang didukung")
        for name, value in values.items():
            if name == "elevenlabs_delivery_tag":
                if (not isinstance(value, str) or len(value) > 64 or value != value.strip()
                        or any(char in "[]" or not char.isprintable() for char in value)):
                    raise ValueError("elevenlabs_delivery_tag harus kosong atau nama tag maksimal 64 karakter, "
                                     "tanpa bracket, control character atau spasi tepi")
            elif name == "elevenlabs_stability":
                if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError("elevenlabs_stability harus angka finite antara 0 dan 1")
            elif name == "video_speed":
                if type(value) not in (int, float) or not math.isfinite(value) or not 0.5 <= value <= 1.5:
                    raise ValueError("video_speed harus angka finite antara 0.5 dan 1.5")
            elif name == "voicestudio_timeout":
                if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                    raise ValueError("voicestudio_timeout harus angka positif")
            elif name in ("voicestudio_instruct", "faktacuil_voicestudio_instruct"):
                if not isinstance(value, str) or len(value) > 4096:
                    raise ValueError(f"{name} harus teks maksimal 4096 karakter")
            elif not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} harus teks yang nggak kosong")
        settings = replace(settings, **values)
        if settings.tts_provider not in TTS_PROVIDERS:
            raise ValueError(f"tts_provider harus salah satu dari {', '.join(TTS_PROVIDERS)}")
        if settings.faktacuil_tts_provider not in TTS_PROVIDERS:
            raise ValueError(f"faktacuil_tts_provider harus salah satu dari {', '.join(TTS_PROVIDERS)}")
        if settings.voicestudio_audio_format not in {"mp3", "wav"}:
            raise ValueError("voicestudio_audio_format harus mp3 atau wav")
        url = urlsplit(settings.voicestudio_url)
        if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}
                or url.username or url.password or url.query or url.fragment or url.path not in {"", "/"}):
            raise ValueError("voicestudio_url harus HTTP loopback lokal tanpa path/kredensial")
        return settings
    except (OSError, ValueError, TypeError) as exc:
        raise PipelineError("config", f"settings.local.json nggak valid: {exc}") from exc


def missing_env(settings: Settings, names: list[str]) -> list[str]:
    missing: list[str] = []
    for name in names:
        field_name, _ = ENV_FIELDS[name]
        if not getattr(settings, field_name) and name not in missing:
            missing.append(name)
    return missing


def settings_for_mode(settings: Settings, mode: str) -> Settings:
    """Setting efektif FaktaCuil: field faktacuil_* nimpa field biasa."""
    if mode != DEFAULT_CHANNEL:
        raise PipelineError("config", f"mode {mode!r} nggak didukung, cuma {DEFAULT_CHANNEL} (D-080)")
    changed = replace(
        settings,
        tts_provider=settings.faktacuil_tts_provider,
        voicestudio_voice=settings.faktacuil_voicestudio_voice,
        voicestudio_engine="voxcpm2",
        voicestudio_audio_format="wav",
        voicestudio_language="id",
        voicestudio_instruct=settings.faktacuil_voicestudio_instruct,
        manual_language="id",
        elevenlabs_voice_id=settings.faktacuil_elevenlabs_voice_id,
        elevenlabs_delivery_tag=settings.faktacuil_elevenlabs_delivery_tag,
        max_shot_seconds=settings.faktacuil_max_shot_seconds,
    )
    # 1.15 dari auto-bump voicestudio di __post_init__ jangan kebawa kalau FaktaCuil pakai ElevenLabs.
    if settings.tts_provider == "voicestudio" and changed.tts_provider != "voicestudio" and settings.video_speed == 1.15:
        changed = replace(changed, video_speed=1.1)
    return changed
