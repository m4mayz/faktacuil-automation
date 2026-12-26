import json
import math
import struct
import wave

import httpx
import pytest

from faktacuil.audio import (
    SFX_DEFAULTS,
    ensure_sfx,
    faktacuil_bgm_volume,
    list_bgm,
    load_sfx_map,
    prepare_audio,
)
from faktacuil.store import RunPaths, read_json

SCRIPT = {"beats": [{"text": "Five ancient creatures still alive."}, {"text": "Number five, horseshoe crab."}]}


def serving(files):
    hits = []

    def handler(request):
        hits.append(request.url.path)
        name = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(200, content=files[name]) if name in files else httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler)), hits


def test_sfx_map_defaults_written_once(tmp_path):
    assert load_sfx_map(tmp_path) == SFX_DEFAULTS
    (tmp_path / "sfx.json").write_text(json.dumps({"hook": "x.mp3"}), encoding="utf-8")
    assert load_sfx_map(tmp_path) == {"hook": "x.mp3"}


def test_ensure_sfx_downloads_missing_and_skips_failures(tmp_path):
    (tmp_path / "vine-boom.mp3").write_bytes(b"old")
    client, hits = serving({"fast-whoosh.mp3": b"whoosh"})
    logs = []
    got = ensure_sfx(tmp_path, client, {"number": "vine-boom.mp3", "cut": "fast-whoosh.mp3", "hook": "nope.mp3"}, logs.append)
    assert got == {"number": tmp_path / "vine-boom.mp3", "cut": tmp_path / "fast-whoosh.mp3"}
    assert hits == ["/media/sounds/fast-whoosh.mp3", "/media/sounds/nope.mp3"]
    assert any("hook" in line for line in logs)


def test_list_bgm(tmp_path):
    assert list_bgm(tmp_path / "missing") == []
    for name in ("mystery.mp3", "epic.wav", "notes.txt"):
        (tmp_path / name).write_bytes(b"x")
    assert list_bgm(tmp_path) == ["epic.wav", "mystery.mp3"]


def test_ensure_sfx_stops_after_network_failure(tmp_path):
    hits = []

    def handler(request):
        hits.append(request.url.path)
        raise httpx.ConnectError("offline")

    logs = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    got = ensure_sfx(tmp_path, client, {"hook": "a.mp3", "number": "b.mp3", "cut": "c.mp3"}, logs.append, sleep=lambda s: None)
    assert got == {}
    assert set(hits) == {"/media/sounds/a.mp3"}
    assert any("dilewat" in line for line in logs)


def test_ensure_sfx_skips_bad_names(tmp_path):
    client, hits = serving({"ok.mp3": b"x"})
    logs = []
    got = ensure_sfx(tmp_path / "sfx", client, {"cut": None, "hook": "", "number": "../x.mp3", "subject": "ok.mp3"}, logs.append)
    assert list(got) == ["subject"] and hits == ["/media/sounds/ok.mp3"]
    assert len(logs) == 3


def test_broken_json_files_do_not_crash(tmp_path):
    bgm_dir, sfx_dir = tmp_path / "bgm", tmp_path / "sfx"
    bgm_dir.mkdir()
    sfx_dir.mkdir()
    (bgm_dir / "main.mp3").write_bytes(b"m")
    (sfx_dir / "sfx.json").write_text("{rusak", encoding="utf-8")
    paths = RunPaths(tmp_path / "run")
    paths.root.mkdir()
    (paths.root / "audio.json").write_text('{"bgm": "main.mp3",}', encoding="utf-8")  # sisa lama yang rusak: ketimpa
    client, _ = serving({name: b"s" for name in SFX_DEFAULTS.values()})
    logs = []
    audio = prepare_audio(paths, {**SCRIPT, "bgm": "main.mp3"}, bgm_dir=bgm_dir, sfx_dir=sfx_dir, client=client,
                          log=logs.append, faktacuil_bgm_dir=tmp_path / "fc")
    assert audio["bgm_main"] == "audio/bgm/main.mp3" and set(audio["sfx"]) == set(SFX_DEFAULTS)
    assert read_json(paths.root / "audio.json") == {"bgm": None, "bgm_main": "main.mp3"}
    assert any("sfx.json" in line for line in logs)


def test_missing_bgm_files_mean_no_bgm(tmp_path):
    bgm_dir, sfx_dir = tmp_path / "bgm", tmp_path / "sfx"
    bgm_dir.mkdir()
    client, _ = serving({name: b"sfx" for name in SFX_DEFAULTS.values()})
    paths = RunPaths(tmp_path / "run")
    logs = []
    out = prepare_audio(paths, {"beats": []}, bgm_dir=bgm_dir, sfx_dir=sfx_dir, client=client, log=logs.append,
                        faktacuil_bgm_dir=tmp_path / "fc")
    assert out["bgm"] is None and out["bgm_main"] is None
    assert any("main.mp3" in m for m in logs)


def test_audible_start_skips_leading_silence(tmp_path):
    import subprocess

    from faktacuil.audio import audible_start

    path = tmp_path / "punch.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-af", "adelay=400", "-c:a", "libmp3lame", str(path)], check=True)
    assert abs(audible_start(path) - 0.4) < 0.06  # 0,4 detik hening dulu baru bunyi
    loud = tmp_path / "click.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-c:a", "libmp3lame", str(loud)], check=True)
    assert audible_start(loud) < 0.06


def test_custom_sfx_copied_with_onset(tmp_path, sine_mp3):
    """SFX kustom dari brief ikut di-copy ke run; nama aneh / file yang nggak ada dilewat (cuma hiasan)."""
    bgm_dir, sfx_dir = tmp_path / "bgm", tmp_path / "sfx"
    bgm_dir.mkdir()
    sfx_dir.mkdir()
    (sfx_dir / "sfx.json").write_text("{}", encoding="utf-8")
    (sfx_dir / "uy.mp3").write_bytes(sine_mp3.read_bytes())
    (tmp_path / "x.mp3").write_bytes(sine_mp3.read_bytes())
    client, _ = serving({})
    paths = RunPaths(tmp_path / "run")
    logs = []
    custom = [{"file": "uy.mp3", "at_s": 1.0}, {"file": "hilang.mp3", "at_s": 2.0}, {"file": "../x.mp3", "at_s": 0.5}]
    out = prepare_audio(paths, {"beats": []}, bgm_dir=bgm_dir, sfx_dir=sfx_dir, client=client, log=logs.append,
                        custom=custom)
    assert [(c["src"], c["at_s"]) for c in out["custom"]] == [("audio/sfx/uy.mp3", 1.0)]
    assert out["custom"][0]["onset"] < 0.06
    assert (paths.root / "audio/sfx/uy.mp3").exists() and not (paths.root / "audio/x.mp3").exists()
    assert any("hilang.mp3" in line for line in logs) and any("../x.mp3" in line for line in logs)


def test_custom_sfx_copy_failure_skips_only_that_sfx(tmp_path, sine_mp3, monkeypatch):
    import faktacuil.audio as audio_mod

    bgm_dir, sfx_dir = tmp_path / "bgm", tmp_path / "sfx"
    bgm_dir.mkdir()
    sfx_dir.mkdir()
    (bgm_dir / "main.mp3").write_bytes(b"m")
    (sfx_dir / "sfx.json").write_text("{}", encoding="utf-8")
    for name in ("uy.mp3", "gasp.mp3"):
        (sfx_dir / name).write_bytes(sine_mp3.read_bytes())
    real_copy = audio_mod._copy

    def flaky(src, dest_dir, paths):
        if src.name == "uy.mp3":
            raise OSError("disk penuh")
        return real_copy(src, dest_dir, paths)

    monkeypatch.setattr(audio_mod, "_copy", flaky)
    client, _ = serving({})
    logs = []
    out = prepare_audio(RunPaths(tmp_path / "run"), {"beats": []}, bgm_dir=bgm_dir, sfx_dir=sfx_dir, client=client,
                        log=logs.append, custom=[{"file": "uy.mp3", "at_s": 1.0}, {"file": "gasp.mp3", "at_s": 2.0}],
                        faktacuil_bgm_dir=tmp_path / "fc")
    assert out["bgm_main"] == "audio/bgm/main.mp3"  # BGM nggak ikut ilang
    assert [c["src"] for c in out["custom"]] == ["audio/sfx/gasp.mp3"] and any("uy.mp3" in m for m in logs)


def fk_audio(tmp_path, local_files=None, bgm_files=None, script=None, *, duration_s=None):
    """prepare_audio buat naskah FaktaCuil; local_files None = folder BGM lokal nggak ada."""
    bgm_dir, sfx_dir, local = tmp_path / "bgm", tmp_path / "sfx", tmp_path / "fc"
    bgm_dir.mkdir()
    sfx_dir.mkdir()
    for name, data in (bgm_files if bgm_files is not None else {"main.mp3": b"main"}).items():
        (bgm_dir / name).write_bytes(data)
    if local_files is not None:
        local.mkdir()
        for name, data in local_files.items():
            (local / name).write_bytes(data)
    client, _ = serving({})
    paths, logs = RunPaths(tmp_path / "run"), []
    script = script or {"narration_mode": "faktacuil", "beats": []}
    out = prepare_audio(paths, script, bgm_dir=bgm_dir, sfx_dir=sfx_dir, client=client, log=logs.append,
                        faktacuil_bgm_dir=local, duration_s=duration_s)
    return out, paths, logs


def test_faktacuil_bgm_uses_local_song(tmp_path):
    out, paths, _ = fk_audio(tmp_path, {"lagu.mp3": b"x"}, {"main.mp3": b"main", "mystery.mp3": b"m"})
    assert out["bgm"] is None and out["bgm_main"] == "audio/bgm/lagu.mp3"
    assert read_json(paths.root / "audio.json") == {"bgm": None, "bgm_main": "lagu.mp3"}
    assert (paths.root / "audio/bgm/lagu.mp3").read_bytes() == b"x"
    assert not (paths.root / "audio/bgm/mystery.mp3").exists()


def test_faktacuil_bgm_falls_back_to_main(tmp_path):
    out, paths, logs = fk_audio(tmp_path)  # folder lokal nggak ada
    assert out["bgm"] is None and out["bgm_main"] == "audio/bgm/main.mp3"
    assert read_json(paths.root / "audio.json") == {"bgm": None, "bgm_main": "main.mp3"}
    assert any("sementara pakai main.mp3" in line for line in logs)


def test_faktacuil_bgm_gain_matches_bully_in_used_segment(tmp_path):
    import io

    def track(first, rest):
        wav = io.BytesIO()
        with wave.open(wav, "wb") as output:
            output.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            output.writeframes(b"".join(struct.pack("<h", round((first if i < 16000 else rest)
                                                               * math.sin(i * math.tau / 8))) for i in range(32000)))
        return wav.getvalue()

    out, _, _ = fk_audio(tmp_path, {"a-quiet.wav": track(3000, 12000),
                                  "bully-main-theme.m4a": track(12000, 12000)}, duration_s=2)
    assert out["bgm_volume"] == pytest.approx(0.24, abs=0.005)


def test_faktacuil_late_night_gets_extra_gain_without_affecting_other_tracks(tmp_path, monkeypatch):
    reference = tmp_path / "bully-main-theme.m4a"
    reference.touch()
    late_night = tmp_path / "rude-boy-white-cherry-late-night-melancholy.m4a"
    other = tmp_path / "other.m4a"
    log = lambda _: None
    monkeypatch.setattr("faktacuil.audio.audio_levels", lambda *_: (-10.0, 0.0))
    assert faktacuil_bgm_volume(late_night, reference, 25, log) == pytest.approx(0.15071)
    assert faktacuil_bgm_volume(other, reference, 25, log) == 0.06
    assert faktacuil_bgm_volume(reference, reference, 25, log) == 0.06
    assert faktacuil_bgm_volume(late_night, tmp_path / "missing.m4a", 25, log) == pytest.approx(0.15071)


@pytest.mark.parametrize("name", ["bully-main-theme.m4a", "rude-boy-white-cherry-late-night-melancholy.m4a", "other.m4a"])
@pytest.mark.parametrize("voice_lufs", [-19.5, -30.0, -45.0])
def test_faktacuil_bgm_always_stays_below_voice(tmp_path, monkeypatch, name, voice_lufs):
    reference = tmp_path / "bully-main-theme.m4a"
    reference.touch()
    voice = tmp_path / "voice.mp3"
    log = lambda _: None
    monkeypatch.setattr("faktacuil.audio.audio_levels", lambda path, _: (voice_lufs if path == voice else -7.6, -1.0))
    normal = faktacuil_bgm_volume(tmp_path / name, reference, 25, log)
    volume = faktacuil_bgm_volume(tmp_path / name, reference, 25, log, voice=voice)
    assert -7.6 + 20 * math.log10(volume) <= voice_lufs - 4 + .01
    if voice_lufs == -19.5:
        assert volume == normal


def test_prepare_audio_lowers_bgm_for_quiet_voice(tmp_path, monkeypatch):
    voice = tmp_path / "run" / "voice.mp3"
    voice.parent.mkdir()
    voice.touch()
    monkeypatch.setattr("faktacuil.audio.audio_levels", lambda path, _: (-40.0 if path == voice else -7.6, -1.0))
    out, _, logs = fk_audio(tmp_path, {"bully-main-theme.m4a": b"bully"}, duration_s=20)
    assert -7.6 + 20 * math.log10(out["bgm_volume"]) == pytest.approx(-44, abs=.05)
    assert any("BGM diturunin" in line for line in logs)


def test_faktacuil_bgm_ignores_non_audio_files(tmp_path):
    out, _, logs = fk_audio(tmp_path, {"README.txt": b"catatan"})
    assert out["bgm_main"] == "audio/bgm/main.mp3"
    assert any("sementara pakai main.mp3" in line for line in logs)


def test_faktacuil_bgm_without_any_song_has_no_bgm(tmp_path):
    out, paths, _ = fk_audio(tmp_path, bgm_files={})
    assert out["bgm"] is None and out["bgm_main"] is None
    assert read_json(paths.root / "audio.json") == {"bgm": None, "bgm_main": None}


def test_faktacuil_bgm_takes_first_song_and_logs_it(tmp_path):
    out, _, logs = fk_audio(tmp_path, {"b.mp3": b"b", "a.mp3": b"a"})
    assert out["bgm_main"] == "audio/bgm/a.mp3"
    assert any("a.mp3" in line and "b.mp3" in line for line in logs)


