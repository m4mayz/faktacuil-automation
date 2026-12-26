import json
from dataclasses import replace

import httpx
import pytest
from youtube_transcript_api import TranscriptsDisabled

from faktacuil import pipeline
from faktacuil.config import Settings, load_settings, settings_for_mode
from faktacuil.errors import AwaitingInput, PipelineError
from faktacuil.ffmpeg import audio_duration
from faktacuil.pipeline import _require_script, check_voice, real_deps, run_pipeline
from faktacuil.providers.elevenlabs import ElevenLabsTTS
from faktacuil.providers.voicestudio import VoiceStudioTTS
from faktacuil.store import RunPaths, read_json, write_json_atomic
from faktacuil.text import script_text, text_hash
from tests.factories import fake_alignment
from tests.faktacuil_fixtures import SOURCE_TEXT_EN, faktacuil_script
from tests.test_pipeline import QUIET, VIDEO_ID, build_world

ERIC = "cjVigY5qzO86Huf0OWal"


def write_faktacuil_run(paths, duration_s=None, script=None):
    script = script or faktacuil_script().model_dump()
    write_json_atomic(paths.script_json, script)
    write_json_atomic(paths.source_json, {"video_id": VIDEO_ID, "transcript": [{"text": SOURCE_TEXT_EN, "start": 0.0, "duration": 10.0}]})
    if duration_s is not None:
        write_json_atomic(paths.tts_json, {"text_sha256": text_hash(script_text(script["beats"])), "duration_s": duration_s})


def test_settings_for_other_mode_is_rejected():
    with pytest.raises(PipelineError, match="cuma faktacuil"):
        settings_for_mode(Settings(), "top3")


def test_faktacuil_defaults():
    s = Settings()
    assert (s.faktacuil_elevenlabs_voice_id, s.faktacuil_elevenlabs_delivery_tag, s.faktacuil_tts_provider,
            s.faktacuil_voicestudio_voice, s.faktacuil_voicestudio_instruct, s.faktacuil_max_shot_seconds) == (
        ERIC, "", "elevenlabs", "random", "", 3.0)


def test_settings_for_faktacuil_swaps_voice_tag_and_shot_length():
    base = Settings(faktacuil_elevenlabs_voice_id="IDVOICE")
    s = settings_for_mode(base, "faktacuil")
    assert (s.elevenlabs_voice_id, s.elevenlabs_delivery_tag, s.elevenlabs_model,
            s.max_shot_seconds) == ("IDVOICE", "", "eleven_v3", 3.0)
    assert (base.elevenlabs_voice_id, base.max_shot_seconds) == ("TX3LPaxmHKxFdv7VOQHJ", 4.0)


@pytest.mark.parametrize("base", [Settings(), Settings(tts_provider="voicestudio")])
def test_faktacuil_defaults_to_eric_at_legacy_speed(base):
    settings = settings_for_mode(base, "faktacuil")
    deps = real_deps(settings)
    try:
        tts = deps.tts()
        assert isinstance(tts, ElevenLabsTTS)
        assert (tts.voice_id, tts.model_id, tts.delivery_tag) == (ERIC, "eleven_v3", "")
        assert settings.video_speed == 1.1
    finally:
        deps.close()


def test_empty_faktacuil_voice_stops_before_request(monkeypatch):
    monkeypatch.setattr(pipeline, "ElevenLabsTTS", lambda *a, **k: pytest.fail("nggak boleh bikin provider"))
    deps = real_deps(settings_for_mode(Settings(elevenlabs_api_keys=("k",), faktacuil_tts_provider="elevenlabs",
                                                faktacuil_elevenlabs_voice_id=""), "faktacuil"))
    with pytest.raises(PipelineError, match="faktacuil_elevenlabs_voice_id"):
        deps.tts()


def test_global_tts_override_does_not_leak_into_faktacuil():
    base = Settings(tts_provider="voicestudio", voicestudio_voice="Gen", voicestudio_instruct="ceria")
    s = settings_for_mode(base, "faktacuil")
    assert (s.tts_provider, s.voicestudio_voice, s.voicestudio_instruct) == ("elevenlabs", "random", "")


def test_faktacuil_voicestudio_uses_faktacuil_fields():
    base = Settings(faktacuil_tts_provider="voicestudio", faktacuil_voicestudio_voice="Indo",
                    faktacuil_voicestudio_instruct="santai")
    s = settings_for_mode(base, "faktacuil")
    assert (s.tts_provider, s.voicestudio_voice, s.voicestudio_instruct) == ("voicestudio", "Indo", "santai")
    deps = real_deps(s)
    try:
        tts = deps.tts()
        assert isinstance(tts, VoiceStudioTTS) and tts.voice_id == "Indo"
        assert (tts.model_id, tts.audio_format, tts.cache_identity["language"]) == ("voxcpm2", "wav", "id")
    finally:
        deps.close()


def test_video_speed_follows_faktacuil_provider():
    assert settings_for_mode(Settings(faktacuil_tts_provider="voicestudio"), "faktacuil").video_speed == 1.15
    assert settings_for_mode(Settings(tts_provider="voicestudio", faktacuil_tts_provider="elevenlabs"), "faktacuil").video_speed == 1.1
    assert settings_for_mode(Settings(tts_provider="voicestudio", video_speed=1.2), "faktacuil").video_speed == 1.2
    assert settings_for_mode(Settings(video_speed=1.05), "faktacuil").video_speed == 1.05


def test_require_script_rejects_faktacuil_voicestudio_without_voice(tmp_path):
    paths = RunPaths(tmp_path)
    write_faktacuil_run(paths)
    settings = settings_for_mode(Settings(faktacuil_tts_provider="voicestudio", faktacuil_voicestudio_voice=""), "faktacuil")
    with pytest.raises(PipelineError, match="faktacuil_voicestudio_voice"):
        _require_script(paths, settings)


def test_require_script_accepts_faktacuil_voicestudio_with_voice(tmp_path):
    paths = RunPaths(tmp_path)
    write_faktacuil_run(paths)
    settings = settings_for_mode(Settings(faktacuil_tts_provider="voicestudio", faktacuil_voicestudio_voice="Indo"), "faktacuil")
    _require_script(paths, settings)


def test_unknown_faktacuil_provider_is_rejected(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    with pytest.raises(PipelineError, match="tts_provider"):
        run_pipeline(VIDEO_ID, settings=Settings(faktacuil_tts_provider="typo"), deps=world.deps,
                     runs_dir=world.runs, **QUIET)
    assert world.tts.calls == 0


def test_check_voice_warns_outside_20_30_for_faktacuil(tmp_path):
    paths = RunPaths(tmp_path)
    write_faktacuil_run(paths, duration_s=40.0)  # 40 / 1.1 = 36,4 detik
    logs = []
    check_voice(paths, video_speed=1.1, log=logs.append)
    assert any("FaktaCuil" in line and "36.4" in line for line in logs)
    assert any("20-30 detik" in line for line in logs)


def test_check_voice_no_warning_inside_window_for_faktacuil(tmp_path):
    paths = RunPaths(tmp_path)
    write_faktacuil_run(paths, duration_s=27.5)  # 25 detik
    logs = []
    check_voice(paths, video_speed=1.1, log=logs.append)
    assert not any("PERINGATAN" in line for line in logs)


@pytest.fixture
def world(tmp_path, long_mp3, make_video, make_photo):
    return build_world(tmp_path, long_mp3, 30.0, make_video, make_photo)


def test_run_pipeline_switches_settings_before_checks(world, monkeypatch):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    calls = []
    real_switch, real_require, real_check = pipeline.settings_for_mode, pipeline._require_script, pipeline.check_voice

    def switch(settings, mode):
        calls.append(("switch", mode))
        return real_switch(settings, mode)

    def require(paths, settings):
        calls.append(("require", settings.elevenlabs_voice_id, settings.video_speed))
        return real_require(paths, settings)

    def check(paths, **kwargs):
        calls.append(("check_voice",))
        return real_check(paths, **kwargs)

    monkeypatch.setattr(pipeline, "settings_for_mode", switch)
    monkeypatch.setattr(pipeline, "_require_script", require)
    monkeypatch.setattr(pipeline, "check_voice", check)
    run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",), faktacuil_tts_provider="elevenlabs",
                                             faktacuil_elevenlabs_voice_id="IDVOICE"),
                 deps=world.deps, runs_dir=world.runs, no_render=True, **QUIET)
    assert calls[0] == ("switch", "faktacuil")
    assert ("require", "IDVOICE", 1.1) in calls
    assert [c[0] for c in calls].index("require") < [c[0] for c in calls].index("check_voice")


def test_real_plan_reads_max_shot_seconds_from_settings(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr("faktacuil.steps.plan.run_plan", lambda *a, **k: seen.update(k) or {})
    paths = RunPaths(tmp_path)
    for p in (paths.script_json, paths.tts_json, paths.source_json):
        write_json_atomic(p, {})
    deps = real_deps(settings_for_mode(Settings(), "faktacuil"))
    deps.plan(paths, lambda m: None)
    assert seen["max_shot_s"] == 3.0


def test_text_blur_off_by_default():
    assert real_deps(settings_for_mode(Settings(), "faktacuil")).textblur is None
    assert real_deps(Settings(text_blur=True)).textblur is not None


def test_new_run_defaults_to_indonesian_source(world):
    def no_english(video_id):
        raise TranscriptsDisabled(video_id)

    world.deps.fetch_transcript = no_english
    world.deps.fetch_transcript_id = lambda _: [{"text": "Adonan roti", "start": 0.0, "duration": 4.0}]
    with pytest.raises(AwaitingInput):
        run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("test-key",)),
                     deps=world.deps, runs_dir=world.runs, log=lambda _: None)
    data = json.loads((world.runs / VIDEO_ID / "source.json").read_text(encoding="utf-8"))
    assert data["transcript"][0]["text"] == "Adonan roti"


def test_faktacuil_picks_from_active_pool_and_reuses_wav_after_asr_failure(tmp_path, monkeypatch, sine_mp3):
    from faktacuil.ffmpeg import _run

    paths = RunPaths(tmp_path / "runs" / VIDEO_ID)
    write_faktacuil_run(paths)
    wav = tmp_path / "sample.wav"
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(sine_mp3), str(wav)], "test")
    audio = wav.read_bytes()
    text = script_text(read_json(paths.script_json)["beats"])
    words = [{"word": word, "start": i * .03, "end": (i + 1) * .03} for i, word in enumerate(text.split())]
    speech, asr = [], []

    def endpoint(request):
        if request.url.path == "/profiles":
            return httpx.Response(200, json=[{"id": "raph", "name": "rafiq"}])
        if request.url.path == "/v1/audio/speech":
            speech.append(json.loads(request.content))
            return httpx.Response(200, content=audio)
        assert request.url.path == "/v1/audio/transcriptions"
        assert audio in request.read()
        asr.append(request.url.path)
        if len(asr) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"words": words})

    def pick(pool):
        assert set(pool) == {"Finn", "vivian", "tyo", "rocky", "rafiq"}
        return next(picks)

    picks = iter(["rafiq"])
    monkeypatch.setattr(pipeline, "choice", pick)
    monkeypatch.setattr(pipeline, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(endpoint)))
    monkeypatch.setattr(pipeline, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(pipeline, "real_deps", lambda settings: replace(real_deps(settings), plan=stop_after_tts))
    def run():
        run_pipeline(VIDEO_ID, settings=Settings(faktacuil_tts_provider="voicestudio"),
                     runs_dir=paths.root.parent, log=lambda _: None)

    with pytest.raises(PipelineError, match="503"):
        run()
    with pytest.raises(AwaitingInput, match="stop after TTS"):
        run()
    assert len(speech) == 1 and len(asr) == 2
    assert (speech[0]["voice"], speech[0]["model"], speech[0]["language"]) == ("raph", "voxcpm2", "id")
    tts = read_json(paths.tts_json)
    assert tts["voice_id"] == "raph"
    assert audio_duration(paths.root / "voice.wav") == pytest.approx(3.0 / tts["voice_speed"], abs=.1)


def stop_after_tts(*args):
    raise AwaitingInput("plan", "stop after TTS")


@pytest.mark.parametrize("provider", ["elevenlabs", "voicestudio"])
def test_new_default_resumes_existing_faktacuil_audio(tmp_path, monkeypatch, sine_mp3, provider):
    paths = RunPaths(tmp_path / VIDEO_ID)
    write_faktacuil_run(paths)
    audio = sine_mp3.read_bytes()
    (paths.root / "voice.incoming.mp3").write_bytes(audio)
    text = script_text(read_json(paths.script_json)["beats"])
    if provider == "elevenlabs":
        identity = {"provider": provider, "voice_id": "old-voice", "model_id": "eleven_v3", "stability": .5}
    else:
        identity = {"provider": provider, "url": "http://127.0.0.1:3900", "voice": "Old",
                    "model": "cosyvoice", "language": "en", "speed": 1.0, "seed": 0,
                    "instruct": "calm", "audio_format": "mp3"}
    write_json_atomic(paths.root / "tts.incoming.json", {
        "text_sha256": text_hash(text), "alignment": fake_alignment(text, 2.4), "identity": identity,
        "voice_id": "old-voice", "model_id": "eleven_v3" if provider == "elevenlabs" else "cosyvoice",
        "audio_format": "mp3",
    })
    transport = httpx.MockTransport(lambda request: pytest.fail("retry nggak boleh kirim request TTS"))
    monkeypatch.setattr(pipeline, "make_client", lambda: httpx.Client(transport=transport))
    monkeypatch.setattr(pipeline, "real_deps", lambda settings: replace(real_deps(settings), plan=stop_after_tts))
    with pytest.raises(AwaitingInput, match="stop after TTS"):
        run_pipeline(VIDEO_ID, settings=Settings(), runs_dir=tmp_path, log=lambda _: None)
    tts = read_json(paths.tts_json)
    assert tts["provider"] == provider
    assert audio_duration(paths.voice_mp3) == pytest.approx(3.0 / tts["voice_speed"], abs=.1)
    assert not (paths.root / "tts-profile.json").exists()


def test_faktacuil_rerender_keeps_legacy_elevenlabs_speed(tmp_path, monkeypatch, sine_mp3):
    paths = RunPaths(tmp_path / VIDEO_ID)
    write_faktacuil_run(paths, duration_s=27.5)
    write_json_atomic(paths.tts_json, {**read_json(paths.tts_json), "provider": "elevenlabs"})
    paths.voice_mp3.write_bytes(sine_mp3.read_bytes())
    for path in (paths.shots_plan_json, paths.clips_json, paths.timeline_json):
        write_json_atomic(path, {})
    speeds = []
    monkeypatch.setattr(pipeline, "run_render", lambda paths, *, speed: speeds.append(speed))
    run_pipeline(VIDEO_ID, settings=Settings(tts_provider="voicestudio"), from_step="render", runs_dir=tmp_path)
    assert speeds == [1.1]


def test_local_json_accepts_faktacuil_voice_fields(tmp_path):
    (tmp_path / "settings.local.json").write_text(json.dumps({
        "faktacuil_tts_provider": "voicestudio", "faktacuil_voicestudio_voice": "Indo",
        "faktacuil_voicestudio_instruct": "santai",
    }), encoding="utf-8")
    s = load_settings(tmp_path / ".env")
    assert (s.faktacuil_tts_provider, s.faktacuil_voicestudio_voice, s.faktacuil_voicestudio_instruct) == (
        "voicestudio", "Indo", "santai")
    assert s.tts_provider == "elevenlabs"


@pytest.mark.parametrize("value", [{"faktacuil_tts_provider": "typo"}, {"faktacuil_voicestudio_voice": ""}])
def test_local_json_rejects_bad_faktacuil_fields(tmp_path, value):
    (tmp_path / "settings.local.json").write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(PipelineError, match="settings.local.json"):
        load_settings(tmp_path / ".env")


def test_faktacuil_settings_are_not_env_secrets():
    from faktacuil.config import ENV_FIELDS

    assert not any(name.startswith("faktacuil") for name, _ in ENV_FIELDS.values())


def test_fps_60_needs_fetch_step(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    settings = Settings(elevenlabs_api_keys=("k",), faktacuil_tts_provider="elevenlabs", faktacuil_elevenlabs_voice_id="V")
    run_pipeline(VIDEO_ID, settings=settings, deps=world.deps, runs_dir=world.runs, no_render=True, **QUIET)
    with pytest.raises(PipelineError, match="--from fetch"):
        run_pipeline(VIDEO_ID, settings=settings, deps=world.deps, runs_dir=world.runs, from_step="timeline", fps=60,
                     **QUIET)
    run_pipeline(VIDEO_ID, settings=settings, deps=world.deps, runs_dir=world.runs, from_step="fetch", fps=60,
                 no_render=True, **QUIET)


def test_real_fetch_passes_fps_and_rife(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr("faktacuil.steps.fetch.run_fetch", lambda *a, **k: seen.update(k) or {})
    monkeypatch.setattr("faktacuil.embed.SiglipEncoder", lambda: object())
    tools = tmp_path / "rife"
    (tools / "rife-v4.6").mkdir(parents=True)
    (tools / "rife-ncnn-vulkan.exe").write_bytes(b"")
    paths = RunPaths(tmp_path / "run")
    write_json_atomic(paths.shots_plan_json, {})
    for settings, fps, has_rife in ((Settings(), 30, False), (Settings(video_fps=60, rife_path=str(tools)), 60, True)):
        deps = real_deps(settings)
        deps.fetch(paths, lambda m: None)
        deps.close()
        assert (seen["fps"], seen["rife"] is not None) == (fps, has_rife)


def test_faktacuil_render_is_1x_when_voice_already_sped_up(tmp_path, monkeypatch, sine_mp3):
    paths = RunPaths(tmp_path / VIDEO_ID)
    write_faktacuil_run(paths, duration_s=27.5)
    write_json_atomic(paths.tts_json, {**read_json(paths.tts_json), "voice_speed": 1.1})
    paths.voice_mp3.write_bytes(sine_mp3.read_bytes())
    for path in (paths.shots_plan_json, paths.clips_json, paths.timeline_json):
        write_json_atomic(path, {})
    speeds = []
    monkeypatch.setattr(pipeline, "run_render", lambda paths, *, speed: speeds.append(speed))
    run_pipeline(VIDEO_ID, settings=Settings(), from_step="render", runs_dir=tmp_path)
    assert speeds == [1.0]


def test_check_voice_does_not_divide_already_sped_voice(tmp_path):
    paths = RunPaths(tmp_path)
    write_faktacuil_run(paths, duration_s=28.2)
    write_json_atomic(paths.tts_json, {**read_json(paths.tts_json), "voice_speed": 1.1})
    logs = []
    check_voice(paths, video_speed=1.1, log=logs.append)
    assert any("estimasi final 28.2 detik" in line for line in logs)


def test_pipeline_speeds_up_voice_in_tts_step(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    settings = Settings(elevenlabs_api_keys=("k",), faktacuil_tts_provider="elevenlabs", faktacuil_elevenlabs_voice_id="V")
    run_pipeline(VIDEO_ID, settings=settings, deps=world.deps, runs_dir=world.runs, no_render=True, **QUIET)
    tts = read_json(RunPaths(world.runs / VIDEO_ID).tts_json)
    assert tts["voice_speed"] == pytest.approx(1.1)


def test_pipeline_levels_voice(world, monkeypatch):
    from faktacuil.steps.tts import VOICE_TARGET_LUFS

    seen = {}
    real = pipeline.run_tts
    monkeypatch.setattr(pipeline, "run_tts", lambda *a, **kw: seen.update(kw) or real(*a, **kw))
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    settings = Settings(elevenlabs_api_keys=("k",), faktacuil_tts_provider="elevenlabs", faktacuil_elevenlabs_voice_id="V")
    run_pipeline(VIDEO_ID, settings=settings, deps=world.deps, runs_dir=world.runs, no_render=True, **QUIET)
    assert seen["target_lufs"] == VOICE_TARGET_LUFS


def _capture_fps(world, monkeypatch, **kwargs):
    seen = []

    def fake_real_deps(settings):
        seen.append(settings.video_fps)
        return world.deps

    monkeypatch.setattr(pipeline, "real_deps", fake_real_deps)
    settings = Settings(elevenlabs_api_keys=("k",), faktacuil_tts_provider="elevenlabs", faktacuil_elevenlabs_voice_id="V")
    run_pipeline(VIDEO_ID, settings=settings, runs_dir=world.runs, no_render=True, **QUIET, **kwargs)
    return seen[-1]


def test_faktacuil_fetch_defaults_to_60fps(world, monkeypatch):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    assert _capture_fps(world, monkeypatch) == 60
    assert _capture_fps(world, monkeypatch, from_step="fetch") == 60


def test_faktacuil_without_fetch_and_explicit_30_stay_30fps(world, monkeypatch):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    _capture_fps(world, monkeypatch)
    assert _capture_fps(world, monkeypatch, from_step="timeline") == 30
    assert _capture_fps(world, monkeypatch, from_step="fetch", fps=30) == 30
