"""Urutan step, aturan kunci naskah + suara (spec 3.4), dan runner utama pipeline."""

from __future__ import annotations

import math
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from secrets import choice
from typing import Callable

import httpx

from mayzfact.config import (
    CACHE_DIR,
    DEFAULT_CHANNEL,
    FAKTACUIL_VOICES,
    RUNS_DIR,
    TTS_PROVIDERS,
    Settings,
    missing_env,
    settings_for_mode,
)
from mayzfact.errors import AwaitingInput, PipelineError
from mayzfact.net import make_client
from mayzfact.providers.elevenlabs import ElevenLabsTTS
from mayzfact.steps.render import render_speed, run_render
from mayzfact.steps.script import AWAIT_SCRIPT_HINT, check_script_file, load_script
from mayzfact.steps.source import (
    parse_video_id,
    run_source,
    youtube_transcript,
    youtube_transcript_id,
)
from mayzfact.steps.timeline import run_timeline
from mayzfact.steps.tts import TTSProvider, run_tts
from mayzfact.store import RunPaths, read_json, write_json_atomic
from mayzfact.text import script_text, text_hash

STEPS = ["source", "tts", "plan", "fetch", "timeline", "render"]
ALL_STEPS = STEPS
VOICE_LOCKED = ("source", "tts")
AFTER_VOICE = ("plan", "fetch", "timeline", "render")
STEP_ENV = {
    "tts": ["ELEVENLABS_API_KEYS"],
}
NEW_SCRIPT_HINT = "Hapus voice.mp3 + script.json kalau emang mau naskah + suara baru (pakai kredit ElevenLabs)."


def step_outputs(step: str, paths: RunPaths) -> list[Path]:
    return {
        "source": [paths.source_json],
        "tts": [paths.script_json, paths.voice_mp3, paths.tts_json],  # naskah dikunci bareng suaranya
        "plan": [paths.shots_plan_json],
        "fetch": [paths.clips_json],
        "timeline": [paths.timeline_json],
        "render": [paths.final_mp4],
    }[step]


def step_done(step: str, paths: RunPaths) -> bool:
    return all(path.exists() for path in step_outputs(step, paths))


def plan_steps(done: dict[str, bool], voice_exists: bool, from_step: str | None, steps: list[str] = STEPS) -> list[str]:
    if voice_exists:
        broken = [step for step in VOICE_LOCKED if not done[step]]
        if broken:
            raise PipelineError("cli", f"voice.mp3 ada tapi hasil step {', '.join(broken)} hilang. {NEW_SCRIPT_HINT}")
    if from_step:
        if from_step not in steps:
            raise PipelineError("cli", f"Step {from_step} nggak ada. Pilihan: {', '.join(steps)}.")
        if voice_exists and from_step in VOICE_LOCKED:
            raise PipelineError(
                "cli", f"voice.mp3 udah ada, jadi naskah + suara dikunci. Pakai --from {steps[2]}. {NEW_SCRIPT_HINT}"
            )
        index = steps.index(from_step)
        missing = [step for step in steps[:index] if not done[step]]
        if missing:
            raise PipelineError("cli", f"Step {', '.join(missing)} belum pernah selesai. Jalanin tanpa --from dulu.")
        return steps[index:]
    for index, step in enumerate(steps):
        if not done[step]:
            return steps[index:]
    return []


def check_voice(paths: RunPaths, *, video_speed: float = 1.1, log: Callable[[str], None] = print) -> dict:
    """Dicek tiap run sebelum plan: naskah masih sama dengan suara, dan suaranya cukup panjang."""
    tts = read_json(paths.tts_json)
    script = load_script(paths).model_dump()
    if text_hash(script_text(script["beats"])) != tts["text_sha256"]:
        raise PipelineError(
            "tts", f"script.json beda sama naskah yang dipakai buat voice.mp3. Balikin script.json. {NEW_SCRIPT_HINT}"
        )
    from mayzfact.narration import validate_video_speed

    validate_video_speed(video_speed)
    if not math.isfinite(tts["duration_s"]) or tts["duration_s"] <= 0:
        raise PipelineError("tts", "Durasi audio harus positif dan finite; pulihkan metadata audio asli.")
    label, low, high = ("FaktaCuil", 20, 30) if script["narration_mode"] == "faktacuil" else ("Top 3", 30, 40)
    if "voice_speed" in tts:
        estimated = tts["duration_s"]
        log(f"[tts] {label} estimasi final {estimated:.1f} detik (suara udah {tts['voice_speed']:g}x).")
    else:
        estimated = tts["duration_s"] / video_speed
        log(f"[tts] {label} estimasi final {estimated:.1f} detik dari audio nyata {tts['duration_s']:.1f} detik / {video_speed:g}x.")
    if not low <= estimated <= high:
        log(f"[tts] PERINGATAN: estimasi final di luar target {low}-{high} detik. Audio tetap disimpan; "
            "jangan regenerate atau ubah speed otomatis tanpa persetujuan.")
    return tts


@dataclass
class Deps:
    fetch_transcript: Callable[[str], list[dict]]
    tts: Callable[[], TTSProvider]
    http: Callable[[], httpx.Client]
    render: Callable[[RunPaths], Path]
    plan: Callable[[RunPaths, Callable[[str], None]], dict]
    fetch: Callable[[RunPaths, Callable[[str], None]], dict]
    close: Callable[[], None] = lambda: None
    audio: Callable[[RunPaths, Callable[[str], None]], dict] | None = None  # None = video tanpa BGM/SFX
    overlay: Callable[..., dict] | None = None  # (paths, log, point_beats) → deteksi subjek; None = tanpa panah/lingkaran
    marks: Callable[[RunPaths, Callable[[str], None]], dict] | None = None  # tanda beat: point + emoji (Fase 3C-2)
    cta_emoji: Callable[[RunPaths, Callable[[str], None]], str | None] | None = None  # Lottie emoji CTA FaktaCuil
    textblur: Callable[[RunPaths, Callable[[str], None]], dict] | None = None  # kotak blur teks di klip (D-038)
    fetch_transcript_id: Callable[[str], list[dict]] | None = None  # transcript asli Indonesia (D-052); None = lewat
    download_source: Callable[[str, Path], Path] | None = None  # download source.mp4 di step source; None = lewat


def real_deps(settings: Settings) -> Deps:
    shared: dict[str, httpx.Client] = {}

    def http() -> httpx.Client:
        if "client" not in shared:
            shared["client"] = make_client()
        return shared["client"]

    def tts() -> TTSProvider:
        if settings.tts_provider == "voicestudio":
            from mayzfact.providers.voicestudio import VoiceStudioTTS

            return VoiceStudioTTS(settings.voicestudio_url, settings.voicestudio_voice,
                                  settings.voicestudio_engine, http(), cache_dir=CACHE_DIR / "voicestudio",
                                  timeout=settings.voicestudio_timeout, instruct=settings.voicestudio_instruct,
                                  audio_format=settings.voicestudio_audio_format,
                                  language=settings.voicestudio_language)
        if settings.tts_provider == "manual":
            from mayzfact.asr import transcribe_words
            from mayzfact.providers.manual import ManualTTS

            return ManualTTS(transcribe=lambda path: transcribe_words(
                path, model=settings.manual_asr_model, language=settings.manual_language))
        if settings.tts_provider != "elevenlabs":
            raise PipelineError("config", f"tts_provider harus salah satu dari {', '.join(TTS_PROVIDERS)}")
        if not settings.elevenlabs_voice_id.strip():
            raise PipelineError("config", "Voice ElevenLabs kosong. Isi elevenlabs_voice_id "
                                          "(FaktaCuil: faktacuil_elevenlabs_voice_id) di Settings.")
        return ElevenLabsTTS(settings.elevenlabs_api_keys, settings.elevenlabs_voice_id,
                             settings.elevenlabs_model, http(), stability=settings.elevenlabs_stability,
                             delivery_tag=settings.elevenlabs_delivery_tag)

    encoders: dict[str, object] = {}

    def encoder():
        if "siglip" not in encoders:
            from mayzfact.embed import SiglipEncoder

            encoders["siglip"] = SiglipEncoder()
        return encoders["siglip"]

    closers: list[Callable[[], None]] = []

    def plan(paths: RunPaths, log: Callable[[str], None]) -> dict:
        from mayzfact.steps.plan import run_plan
        from mayzfact.ytdlp import run_ytdlp, youtube_url

        return run_plan(
            paths, read_json(paths.script_json), read_json(paths.tts_json), read_json(paths.source_json),
            max_shot_s=settings.max_shot_seconds, hook_seconds=settings.hook_seconds,
            download_source=lambda video_id, dest: run_ytdlp(youtube_url(video_id), dest),
            log=log,
        )

    def fetch(paths: RunPaths, log: Callable[[str], None]) -> dict:
        from mayzfact.manual.obtain import Obtainer
        from mayzfact.manual.og import DESKTOP_UA
        from mayzfact.steps.fetch import run_fetch

        client = httpx.Client(headers={"User-Agent": DESKTOP_UA}, timeout=httpx.Timeout(120.0, connect=15.0), follow_redirects=True)
        closers.append(client.close)
        obtainer = Obtainer(CACHE_DIR / "manual", client, log=log)
        rife = None
        if settings.video_fps > 30:
            from mayzfact.rife import find_rife, rife_runner

            binary = find_rife(settings.rife_path)
            rife = rife_runner(binary) if binary else None
        return run_fetch(
            paths, read_json(paths.shots_plan_json), obtain=obtainer.obtain, encoder=encoder(),
            fg_min_ratio=settings.fg_min_height_ratio, log=log, fps=settings.video_fps, rife=rife,
        )

    def audio(paths: RunPaths, log: Callable[[str], None]) -> dict:
        from mayzfact.audio import BGM_DIR, SFX_DIR, prepare_audio
        from mayzfact.manual.links import custom_sfx_events, load_links

        # Client sendiri yang cepat nyerah: myinstants lambat jangan sampai nahan step timeline.
        client = httpx.Client(timeout=httpx.Timeout(10.0, connect=5.0), headers={"User-Agent": "mayzfact-automation/0.1"})
        closers.append(client.close)
        custom: list[dict] = []
        try:  # SFX kustom per shot dari brief (links.json); cuma hiasan
            custom = custom_sfx_events(read_json(paths.shots_plan_json), load_links(paths.links_json))
        except Exception as exc:
            log(f"[timeline] SFX kustom dilewat: {type(exc).__name__}: {exc}")
        script = read_json(paths.script_json)
        duration = read_json(paths.tts_json).get("duration_s") if script.get("narration_mode") == "faktacuil" else None
        return prepare_audio(paths, script, bgm_dir=BGM_DIR, sfx_dir=SFX_DIR, client=client, log=log,
                             custom=custom, duration_s=duration)

    detectors: dict[str, object] = {}

    text_detectors: dict[str, object] = {}

    def textblur(paths: RunPaths, log: Callable[[str], None]) -> dict:
        from mayzfact.textblur import RapidTextDetector, prepare_text_blurs

        detector = text_detectors.setdefault("rapid", RapidTextDetector())
        return prepare_text_blurs(paths, read_json(paths.clips_json), detector, log=log)

    def overlay(paths: RunPaths, log: Callable[[str], None], point_beats: set[int] | None = None,
                first_only: bool = False) -> dict:
        from mayzfact.detect import Owlv2Detector
        from mayzfact.overlay import prepare_overlays

        detector = detectors.setdefault("owl", Owlv2Detector())
        plan = read_json(paths.shots_plan_json) if paths.shots_plan_json.exists() else None
        return prepare_overlays(paths, read_json(paths.clips_json), read_json(paths.script_json), plan, detector,
                                fg_min_ratio=settings.fg_min_height_ratio, log=log, point_beats=point_beats,
                                first_only=first_only)

    def marks(paths: RunPaths, log: Callable[[str], None]) -> dict:
        from mayzfact.emoji import EMOJI_DIR
        from mayzfact.marks import prepare_marks

        return prepare_marks(paths, read_json(paths.script_json), client=http(), emoji_dir=EMOJI_DIR, log=log)

    def cta_emoji(paths: RunPaths, log: Callable[[str], None]) -> str | None:
        from mayzfact.emoji import EMOJI_DIR, prepare_cta_emoji

        return prepare_cta_emoji(paths.root, read_json(paths.script_json).get("cta_scene"), client=http(),
                                 emoji_dir=EMOJI_DIR, log=log)

    def close() -> None:
        while closers:
            closers.pop()()

    from mayzfact.ytdlp import run_ytdlp, youtube_url

    return Deps(
        fetch_transcript=youtube_transcript,
        fetch_transcript_id=youtube_transcript_id,
        download_source=lambda video_id, dest: run_ytdlp(youtube_url(video_id), dest),
        tts=tts,
        http=http,
        render=lambda paths: run_render(paths, speed=render_speed(read_json(paths.tts_json), settings.video_speed)),
        plan=plan,
        fetch=fetch,
        audio=audio,
        overlay=overlay,
        textblur=textblur,
        marks=marks,
        cta_emoji=cta_emoji,
        close=close,
    )


def _faktacuil_pending_mp3(paths: RunPaths, settings: Settings) -> Settings | None:
    meta = paths.root / "tts.incoming.json"
    if not meta.exists() or not (paths.root / "voice.incoming.mp3").exists():
        return None
    pending = read_json(meta)
    identity = pending.get("identity")
    if not isinstance(identity, dict) or pending.get("audio_format", "mp3") != "mp3":
        return None
    if identity.get("provider") == "elevenlabs":
        return replace(settings, tts_provider="elevenlabs", elevenlabs_voice_id=identity["voice_id"],
                       elevenlabs_model=identity["model_id"], elevenlabs_stability=identity.get("stability"),
                       elevenlabs_delivery_tag=identity.get("delivery_tag", ""))
    if identity.get("provider") == "voicestudio":
        return replace(settings, tts_provider="voicestudio", voicestudio_audio_format="mp3",
                       voicestudio_voice=identity["voice"], voicestudio_engine=identity["model"],
                       voicestudio_language=identity.get("language", "en"), voicestudio_instruct=identity["instruct"])
    if identity.get("provider") == "manual":
        return replace(settings, tts_provider="manual")
    return None


def run_pipeline(
    video: str,
    *,
    settings: Settings,
    from_step: str | None = None,
    no_render: bool = False,
    mode: str | None = None,
    fps: int | None = None,
    deps: Deps | None = None,
    runs_dir: Path = RUNS_DIR,
    log: Callable[[str], None] = print,
) -> RunPaths:
    from mayzfact.narration import validate_video_speed

    try:
        validate_video_speed(settings.video_speed)
    except ValueError as exc:
        raise PipelineError("config", str(exc)) from exc
    video_id = parse_video_id(video)
    paths = RunPaths(runs_dir / video_id)
    done = {step: step_done(step, paths) for step in STEPS}
    steps = plan_steps(done, paths.voice_mp3.exists(), from_step)
    mode = mode or DEFAULT_CHANNEL
    if paths.script_json.exists():
        mode = load_script(paths).narration_mode
    if fps is None:
        # FaktaCuil langsung 60fps biar preview = final (D-078); tanpa step fetch klipnya udah jadi, jadi ikut yang ada.
        fps = 60 if mode == "faktacuil" and "fetch" in steps else 30
    if fps not in (30, 60):
        raise PipelineError("config", "fps harus 30 atau 60")
    if fps != 30:
        if mode != "faktacuil":
            raise PipelineError("config", "--fps 60 cuma buat FaktaCuil")
        if "fetch" not in steps:
            raise PipelineError("config", "--fps 60 harus bareng step fetch: pakai --from fetch")
        settings = replace(settings, video_fps=fps)
    prefer_id = mode == "faktacuil"
    if prefer_id and done["tts"] and read_json(paths.tts_json).get("provider") == "elevenlabs":
        settings = replace(settings, faktacuil_tts_provider="elevenlabs")
    settings = settings_for_mode(settings, mode)
    resume_mp3 = _faktacuil_pending_mp3(paths, settings) if prefer_id and "tts" in steps else None
    if resume_mp3 is not None:
        settings = resume_mp3
    if no_render:
        # Review lewat Remotion Studio dulu. final.mp4 lama jadi basi kalau step sebelumnya diulang.
        if any(step in steps for step in ("plan", "fetch", "timeline")):
            paths.final_mp4.unlink(missing_ok=True)
        steps = [step for step in steps if step != "render"]
    if not steps:
        log(f"Semua step {video_id} udah selesai: {paths.final_mp4}. Pakai --from plan/fetch/timeline/render buat bikin ulang.")
        return paths
    if settings.tts_provider not in TTS_PROVIDERS:
        raise PipelineError("config", f"tts_provider harus salah satu dari {', '.join(TTS_PROVIDERS)}")
    required = [name for step in steps for name in STEP_ENV.get(step, [])]
    if settings.tts_provider in ("voicestudio", "manual") or resume_mp3 is not None:
        required = [name for name in required if name != "ELEVENLABS_API_KEYS"]
    missing = missing_env(settings, required)
    if missing:
        raise PipelineError("config", "Isi dulu di .env: " + ", ".join(missing))
    missing_tools = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if missing_tools:
        raise PipelineError("config", f"{', '.join(missing_tools)} nggak ketemu di PATH. Install ffmpeg dulu.")
    if ("tts" in steps and paths.script_json.exists() and prefer_id and settings.tts_provider == "voicestudio"
            and settings.voicestudio_voice == "random"):
        pick_file = paths.root / "tts-profile.json"
        if pick_file.exists():
            picked = read_json(pick_file)
            if not isinstance(picked, dict) or picked.get("profile") not in FAKTACUIL_VOICES:
                raise PipelineError("tts", "Profil tersimpan di tts-profile.json bukan profil FaktaCuil.")
            profile = picked["profile"]
        else:
            profile = choice(FAKTACUIL_VOICES)
            write_json_atomic(pick_file, {"profile": profile})
        settings = replace(settings, voicestudio_voice=profile)
    # Output step yang mau diulang dihapus duluan, biar kalau gagal di tengah, run berikutnya nggak
    # nganggep step itu udah selesai pakai file lama. File yang dikunci (naskah + suara) nggak disentuh.
    for step in steps:
        if step in AFTER_VOICE:
            for path in step_outputs(step, paths):
                path.unlink(missing_ok=True)
    deps = deps or real_deps(settings)
    voice_checked = False
    try:
        for step in steps:
            if step == "tts":
                _require_script(paths, settings)  # naskah dari agent: harus ada + lolos cek sebelum bayar TTS
            if step in AFTER_VOICE and not voice_checked:
                check_voice(paths, video_speed=settings.video_speed, log=log)
                voice_checked = True
            log(f"[{step}] mulai")
            _run_step(step, paths, settings, deps, log, prefer_id=prefer_id)
    finally:
        deps.close()
    return paths


def _require_script(paths: RunPaths, settings: Settings) -> None:
    if not paths.script_json.exists():
        raise AwaitingInput("script", AWAIT_SCRIPT_HINT)
    from mayzfact.audio import BGM_DIR, list_bgm

    script = load_script(paths)
    if (script.narration_mode == "faktacuil" and settings.tts_provider == "voicestudio"
            and not settings.voicestudio_voice.strip()):
        raise PipelineError("config", "FaktaCuil pakai VoiceStudio tapi profil suaranya kosong. "
                                      "Isi faktacuil_voicestudio_voice di settings.local.json.")
    problems = check_script_file(paths, read_json(paths.source_json), bgm_choices=list_bgm(BGM_DIR),
                                 video_speed=settings.video_speed)
    if problems:
        raise PipelineError("script", "Naskah belum lolos cek: " + " ".join(problems))


def _run_step(step: str, paths: RunPaths, settings: Settings, deps: Deps, log: Callable[[str], None], *,
              prefer_id: bool = False) -> None:
    if step == "source":
        run_source(paths.root.name, paths, fetch=deps.fetch_transcript, download_source=deps.download_source,
                   hook_seconds=settings.hook_seconds, log=log, fetch_id=deps.fetch_transcript_id,
                   prefer_id=prefer_id)
    elif step == "tts":
        run_tts(paths, read_json(paths.script_json), deps.tts(), log=log,
                max_gap_s=settings.faktacuil_max_gap_s, voice_speed=settings.video_speed)
    elif step == "plan":
        deps.plan(paths, log)
    elif step == "fetch":
        deps.fetch(paths, log)
    elif step == "timeline":
        faktacuil = read_json(paths.script_json).get("narration_mode") == "faktacuil"
        audio = None
        if deps.audio:
            try:
                audio = deps.audio(paths, log)
            except Exception as exc:  # BGM/SFX cuma hiasan: timeline tetap jadi tanpa audio
                log(f"[timeline] BGM/SFX dilewat: {type(exc).__name__}: {exc}")
        if audio is not None:
            try:  # mode SFX transisi dari brief (links.json); default klik + random
                from mayzfact.manual.links import load_links
                audio["transition_sfx"] = load_links(paths.links_json).get("transition_sfx", "click_random")
            except Exception as exc:
                log(f"[timeline] mode SFX transisi dilewat: {type(exc).__name__}: {exc}")
        marks = None
        if deps.marks and not faktacuil:  # FaktaCuil nggak pakai panah/emoji
            try:
                marks = deps.marks(paths, log)
            except Exception as exc:  # emoji/panah cuma hiasan
                log(f"[timeline] tanda beat (emoji/panah) dilewat: {type(exc).__name__}: {exc}")
        point_beats = {i for i, mark in enumerate(marks["beats"]) if mark.get("point")} if marks else None
        overlays = None
        if deps.overlay:  # FaktaCuil: panah pembuka di shot pertama saja (deteksi 1 klip, bukan semua)
            try:
                overlays = deps.overlay(paths, log, point_beats, first_only=faktacuil)
            except Exception as exc:  # panah/lingkaran cuma hiasan
                log(f"[timeline] panah/lingkaran dilewat: {type(exc).__name__}: {exc}")
        blurs = None
        if deps.textblur:
            try:
                blurs = deps.textblur(paths, log)
            except Exception as exc:  # blur teks cuma hiasan
                log(f"[timeline] blur teks dilewat: {type(exc).__name__}: {exc}")
        cta_emoji_src = None
        if faktacuil and deps.cta_emoji:
            try:
                cta_emoji_src = deps.cta_emoji(paths, log)
            except Exception as exc:  # emoji CTA cuma hiasan: timeline tetap jadi pakai emoji statis
                log(f"[timeline] emoji CTA dilewat, pakai emoji statis: {type(exc).__name__}: {exc}")
        run_timeline(paths, read_json(paths.clips_json), read_json(paths.tts_json), fg_min_ratio=settings.fg_min_height_ratio,
                     script=read_json(paths.script_json), audio=audio, overlays=overlays, marks=marks, blurs=blurs,
                     cta_emoji_src=cta_emoji_src, log=log)
    elif step == "render":
        deps.render(paths)
