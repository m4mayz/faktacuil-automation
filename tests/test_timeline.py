import pytest

from faktacuil.errors import PipelineError
from faktacuil.steps.timeline import CLICK_LEAD_FRAMES, _sound, build_timeline, run_timeline, to_frame
from faktacuil.store import RunPaths, read_json
from tests.factories import fake_alignment


def shot(file, kind, start_s, width, height):
    return {"file": file, "kind": kind, "start_s": start_s, "width": width, "height": height}


CLIPS = {
    "shots": [
        shot("clips/shot_01.mp4", "video", 0.0, 1080, 1920),
        shot("clips/shot_02.jpg", "photo", 2.4, 1600, 1000),
        shot("clips/shot_03.mp4", "video", 4.4, 1920, 1080),
    ]
}


def test_to_frame_rounds_half_up():
    assert to_frame(0.0) == 0
    assert to_frame(2.4) == 72
    assert to_frame(0.0167) == 1
    assert to_frame(0.0166) == 0


def test_build_timeline_frames_layouts_and_total():
    timeline = build_timeline(CLIPS, audio_duration_s=6.5, fg_min_ratio=0.5)
    assert (timeline["fps"], timeline["width"], timeline["height"], timeline["durationInFrames"]) == (30, 1080, 1920, 195)
    assert (timeline["audio"], timeline["photoZoom"]) == ("voice.mp3", 1.08)
    assert timeline["shots"] == [
        {"src": "clips/shot_01.mp4", "kind": "video", "layout": "full", "from": 0, "durationInFrames": 72},
        {"src": "clips/shot_02.jpg", "kind": "photo", "layout": "blur", "from": 72, "durationInFrames": 60, "fgHeight": 960},
        {"src": "clips/shot_03.mp4", "kind": "video", "layout": "blur", "from": 132, "durationInFrames": 63, "fgHeight": 960},
    ]
    assert sum(s["durationInFrames"] for s in timeline["shots"]) == timeline["durationInFrames"]


def test_backslash_paths_become_forward_slashes():
    timeline = build_timeline({"shots": [shot("clips\\shot_01.mp4", "video", 0.0, 1080, 1920)]}, 2.0, 0.5)
    assert timeline["shots"][0]["src"] == "clips/shot_01.mp4"


def test_zero_frame_shot_is_an_error():
    clips = {"shots": [shot("clips/a.mp4", "video", 0.0, 1080, 1920), shot("clips/b.mp4", "video", 0.01, 1080, 1920)]}
    with pytest.raises(PipelineError, match="0 frame"):
        build_timeline(clips, 2.0, 0.5)


def test_run_timeline_writes_json(tmp_path):
    paths = RunPaths(tmp_path)
    data = run_timeline(paths, CLIPS, {"duration_s": 6.5}, fg_min_ratio=0.5)
    assert read_json(paths.timeline_json) == data


@pytest.mark.parametrize("selection,expected", [(None, "voice.mp3"), ("voice.mp3", "voice.mp3"), ("voice.wav", "voice.wav")])
def test_run_timeline_uses_selected_audio_for_master_and_voice_onset(tmp_path, sine_mp3, monkeypatch, selection, expected):
    import math
    import struct
    import wave

    import faktacuil.voice_onset as onset

    native = tmp_path / "voice.wav"
    with wave.open(str(native), "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        wav.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * i / 24000)))
                                 for i in range(72000)))
    paths = RunPaths(tmp_path)
    paths.voice_mp3.write_bytes(sine_mp3.read_bytes())
    read_paths = []

    def envelope(path):
        read_paths.append(path)
        return None

    monkeypatch.setattr(onset, "voice_envelope", envelope)
    metadata = {"duration_s": 6.5}
    if selection is not None:
        metadata["audio_file"] = selection
    data = run_timeline(paths, CLIPS, metadata, fg_min_ratio=0.5)
    assert data["audio"] == expected
    assert read_paths == [tmp_path / expected]
    assert read_json(paths.timeline_json)["audio"] == expected


@pytest.mark.parametrize("audio_file", ["voice.wav", "voice.mp3"])
@pytest.mark.parametrize("directory_only", [False, True])
def test_missing_selected_audio_fails_before_timeline_ready(tmp_path, sine_mp3, audio_file, directory_only):
    paths = RunPaths(tmp_path)
    if audio_file == "voice.wav":
        paths.voice_mp3.write_bytes(sine_mp3.read_bytes())
    if directory_only:
        (tmp_path / audio_file).mkdir()
    with pytest.raises(PipelineError, match=audio_file):
        run_timeline(paths, CLIPS, {"duration_s": 6.5, "audio_file": audio_file}, fg_min_ratio=0.5)
    assert not paths.timeline_json.exists()


@pytest.mark.parametrize("audio_file", ["../voice.wav", "D:/outside.wav", "voice.flac", "", None, ["voice.wav"]])
def test_timeline_rejects_audio_filename_outside_allowlist(tmp_path, audio_file):
    paths = RunPaths(tmp_path)
    with pytest.raises(PipelineError, match="audio_file"):
        run_timeline(paths, CLIPS, {"duration_s": 6.5, "audio_file": audio_file}, fg_min_ratio=0.5)
    assert not paths.timeline_json.exists()


SCRIPT = {"beats": [{"text": "Look at this creature."}, {"text": "Meet the horseshoe crab."}, {"text": "It is old."}]}
ALIGN = fake_alignment("Look at this creature. Meet the horseshoe crab. It is old.", 6.2)
CD_CLIPS = {"shots": [shot("clips/shot_01.mp4", "video", 0.0, 1080, 1920), shot("clips/shot_02.mp4", "video", 2.3, 1080, 1920),
                      shot("clips/shot_03.jpg", "photo", 5.2, 1080, 1920)]}


def test_text_blurs_follow_layout_on_shots():
    from faktacuil.overlay import screen_box

    blurs = {"clips/shot_01.mp4": [(0.4, 0.9, 0.6, 0.95)], "clips/shot_02.mp4": [(0.1, 0.1, 0.3, 0.2)]}
    timeline = build_timeline(CD_CLIPS, 6.5, 0.5, script=SCRIPT, alignment=ALIGN, blurs=blurs)
    x, y, w, h = screen_box((0.4, 0.9, 0.6, 0.95), 1080, 1920, fg_min_ratio=0.5)
    assert timeline["shots"][0]["blurs"] == [{"x": x, "y": y, "w": w, "h": h}]
    assert "blurs" not in timeline["shots"][2]


def test_captions_one_word_each():
    captions = build_timeline(CD_CLIPS, 6.5, 0.5, script=SCRIPT, alignment=ALIGN)["captions"]
    assert [(c["text"], c["from"], c["durationInFrames"]) for c in captions] == [
        ("LOOK", 0, 16), ("AT", 16, 10), ("THIS", 26, 16), ("CREATURE", 42, 32), ("MEET", 74, 16), ("THE", 90, 13),
        ("HORSESHOE", 103, 32), ("CRAB", 135, 19), ("IT", 154, 10), ("IS", 164, 9), ("OLD", 173, 14),
    ]
    assert {c["color"] for c in captions} == {"#ffffff"}  # tanpa keyword semua putih


def test_without_script_or_with_bad_alignment_timeline_still_builds():
    plain = build_timeline(CLIPS, 6.5, 0.5)
    assert plain["captions"] == []
    logs = []
    bad = build_timeline(CD_CLIPS, 6.5, 0.5, script=SCRIPT, alignment=fake_alignment("beda total", 1.0), log=logs.append)
    assert bad["captions"] == [] and logs


def test_short_end_times_fall_back_without_crash():
    bad = {**ALIGN, "character_end_times_seconds": ALIGN["character_end_times_seconds"][:5]}
    timeline = build_timeline(CD_CLIPS, 6.5, 0.5, script=SCRIPT, alignment=bad, log=lambda m: None)
    assert timeline["captions"] == []


AUDIO = {"bgm": None, "bgm_main": "audio/bgm/main.mp3", "sfx": {"hook": "audio/sfx/h.mp3", "cut": "audio/sfx/c.mp3"}}


def with_beats(clips, beats):
    return {"shots": [{**s, "beat": b} for s, b in zip(clips["shots"], beats)]}


def test_sfx_and_bgm_placement():
    clips = with_beats(CD_CLIPS, [0, 1, 2])
    timeline = build_timeline(clips, 6.5, 0.5, script=SCRIPT, alignment=ALIGN, audio=AUDIO)
    assert timeline["bgm"] == [{"src": "audio/bgm/main.mp3", "from": 0, "durationInFrames": 195, "volume": 0.06,
                               "fadeOutFrames": 30}]
    # hook di detik 0; klik cuma di cut habis kalimat pengantar, 3 frame sebelum cut (D-087)
    assert timeline["sfx"] == [
        {"src": "audio/sfx/h.mp3", "from": 0, "volume": 0.8},
        {"src": "audio/sfx/c.mp3", "from": 66, "volume": 0.4},  # klik 0,4 (Akmal: jangan terlalu keras)
    ]
    assert [t["from"] for t in timeline["cutTransitions"]] == [69]


def test_no_cut_sfx_without_script_or_audio():
    """Tanpa naskah posisi pengantar nggak ketahuan: nggak ada transisi, jadi nggak ada klik."""
    timeline = build_timeline(CLIPS, 6.5, 0.5, audio={"bgm": None, "sfx": {"cut": "audio/sfx/c.mp3"}})
    assert timeline["bgm"] == [] and timeline["sfx"] == [] and "cutTransitions" not in timeline
    plain = build_timeline(CLIPS, 6.5, 0.5)
    assert plain["bgm"] == [] and plain["sfx"] == []


def all_cut_sfx(clips, duration, audio):
    """Bunyi kalau semua cut dapet transisi: buat ngetes pilihan SFX tambahan per cut."""
    shots = build_timeline(clips, duration, 0.5)["shots"]
    return _sound(audio, shots, [], [], shots[-1]["from"] + shots[-1]["durationInFrames"],
                  {s["from"] for s in shots[1:]})[1]


def test_no_transition_between_shots_from_the_same_clip():
    def from_link(name, start, link):
        return {**shot(f"clips/{name}.mp4", "video", start, 1080, 1920), "page_url": link}

    clips = {"shots": [from_link("a", 0.0, "https://t/1"), from_link("b", 1.0, "https://t/1"),
                       from_link("c", 2.0, "https://t/2"), from_link("d", 3.0, "https://t/2"),
                       from_link("e", 4.0, "https://t/3")]}
    script = {"beats": [{"text": "Pengantar."}, {"text": "Isi"}, {"text": "lagi."}]}
    audio = {"bgm": None, "sfx": {"cut": "audio/sfx/click.mp3"}}
    t = build_timeline(with_beats(clips, [0, 0, 1, 1, 2]), 5.0, 0.5, script=script, audio=audio)
    # b→c beda klip: transisi + klik
    assert [(x["from"], x["src"]) for x in t["sfx"]] == [(57, "audio/sfx/click.mp3")]
    # a→b klip yang sama: lanjutan, bukan potongan, jadi sepi
    t = build_timeline(with_beats(clips, [0, 1, 1, 2, 2]), 5.0, 0.5, script=script, audio=audio)
    assert t["sfx"] == [] and "cutTransitions" not in t


def test_different_speed_still_counts_as_same_clip():
    """Shot 2 speed 2: shot 3 yang linknya sama dianggap lanjutan, dihitung dari durasi source (0.4×2)."""
    def from_link(name, start, source_s, speed, link):
        return {**shot(f"clips/{name}.mp4", "video", start, 1080, 1920),
                "end_s": start + 0.4, "source_s": source_s, "speed": speed, "page_url": link}

    clips = {"shots": [from_link("a", 0.0, 0.0, 1.0, "https://t/1"),
                       from_link("b", 0.4, 0.0, 2.0, "https://t/2"),
                       from_link("c", 0.8, 0.8, 1.0, "https://t/2"),
                       from_link("d", 1.2, 1.2, 1.0, "https://t/3")]}
    script = {"beats": [{"text": "Pengantar."}, {"text": "Isi"}, {"text": "lagi."}]}
    audio = {"bgm": None, "sfx": {"cut": "audio/sfx/click.mp3"}}
    # b→c lanjutan link yang sama: cut habis pengantar di situ nggak dapet transisi
    t = build_timeline(with_beats(clips, [0, 0, 1, 2]), 1.6, 0.5, script=script, audio=audio)
    assert t["sfx"] == [] and "cutTransitions" not in t




def test_click_transitions_add_random_extra_or_nothing_the_same_way_each_time():
    clips = {"shots": [shot(f"clips/s{i}.mp4", "video", float(i), 1080, 1920) for i in range(16)]}
    audio = {"bgm": None, "sfx": {"cut": "audio/sfx/click.mp3", "extra_oof": "audio/sfx/oof.mp3",
                                  "extra_punch": "audio/sfx/punch.mp3"}}
    sfx = all_cut_sfx(clips, 16.0, audio)
    clicks = {x["from"] for x in sfx if x["src"] == "audio/sfx/click.mp3"}
    extras = [x for x in sfx if x["src"] != "audio/sfx/click.mp3"]
    assert len(clicks) == 15 and {x["from"] for x in extras} <= clicks
    assert 0 < len(extras) < 15  # kadang nggak ada SFX tambahan
    assert len({x["from"] for x in extras}) == len(extras)  # maksimal 1 SFX tambahan per transisi
    assert all_cut_sfx(clips, 16.0, audio) == sfx  # render ulang nggak ganti bunyi


def test_like_tap_uses_like_sfx_not_mouse_click():
    audio = {"bgm": None, "sfx": {"click": "audio/sfx/click.mp3", "like": "audio/sfx/like-pop.mp3"}}
    cta = [{"kind": "like", "from": 100, "durationInFrames": 30, "clickAt": 5},
           {"kind": "subscribe", "from": 140, "durationInFrames": 30, "clickAt": 12}]
    _, sfx = _sound(audio, [], [], cta, 300, set())
    # like-pop bunyi dari sampel pertama, jadi tanpa lead; subscribe tetap klik mouse
    assert [(x["src"], x["from"], x["volume"]) for x in sfx] == [
        ("audio/sfx/like-pop.mp3", 105, 0.7), ("audio/sfx/click.mp3", 140 + 12 - CLICK_LEAD_FRAMES, 0.8)]
    _, old = _sound({"bgm": None, "sfx": {"click": "audio/sfx/click.mp3"}}, [], [], cta[:1], 300, set())
    assert [x["src"] for x in old] == ["audio/sfx/click.mp3"]  # sfx.json lama tanpa "like"


def test_extra_sfx_lines_up_with_click_and_stays_quiet():
    clips = {"shots": [shot(f"clips/s{i}.mp4", "video", float(i), 1080, 1920) for i in range(16)]}
    audio = {"bgm": None, "sfx": {"cut": "audio/sfx/click.mp3", "extra_oof": "audio/sfx/oof.mp3",
                                  "extra_punch": "audio/sfx/punch.mp3"},
             # detik sampai bunyinya mulai kedengeran (hening di depan file)
             "sfx_onset": {"cut": 0.02, "extra_oof": 0.2, "extra_punch": 0.38}}
    sfx = all_cut_sfx(clips, 16.0, audio)
    clicks = sorted(x["from"] for x in sfx if x["src"] == "audio/sfx/click.mp3")
    assert {x["volume"] for x in sfx if x["src"] == "audio/sfx/click.mp3"} == {0.4}
    oof = [x for x in sfx if x["src"] == "audio/sfx/oof.mp3"]
    punch = [x for x in sfx if x["src"] == "audio/sfx/punch.mp3"]
    assert oof and punch
    # bunyi tambahan mulai kedengeran barengan klik: digeser lebih awal sebesar selisih heningnya
    assert all(x["from"] + 5 in clicks and x["volume"] == 0.45 for x in oof)  # (0,2 - 0,02) * 30 = 5,4 -> 5 frame
    assert all(x["from"] + 11 in clicks and x["volume"] == 0.15 for x in punch)  # file punch ±8 LUFS lebih keras


def test_intro_transition_goes_with_hook_sfx():
    # Kayak transisi antar scene di source: scene masuk putih + blur vertikal, cepat tajam, terangnya pudar ±7 frame.
    with_hook = build_timeline(CLIPS, 6.5, 0.5, audio={"bgm": None, "sfx": {"hook": "audio/sfx/h.mp3"}})
    assert with_hook["intro"] == {"durationInFrames": 7}
    assert build_timeline(CLIPS, 6.5, 0.5, audio={"bgm": None, "sfx": {}})["intro"] is None
    assert build_timeline(CLIPS, 6.5, 0.5)["intro"] is None

def point(t, x=100):
    return {"t": t, "x": x, "y": 200, "w": 300, "h": 400}


def test_one_arrow_on_first_shot_from_detections():
    overlays = {"clips/shot_01.mp4": {"points": [point(0.5), point(1.5, x=150)]},
                "clips/shot_02.jpg": {"points": None},
                "clips/shot_03.mp4": {"points": [point(0.5)]}}
    timeline = build_timeline(CLIPS, 6.5, 0.5, overlays=overlays)
    assert timeline["overlays"] == [
        {"type": "arrow", "color": "#ff2a2a", "from": 6, "durationInFrames": 48,
         "keyframes": [{"frame": 9, "x": 100, "y": 200, "w": 300, "h": 400}, {"frame": 39, "x": 150, "y": 200, "w": 300, "h": 400}]},
    ]
    # tanpa deteksi panah tetap ada, nunjuk ke tengah frame
    assert build_timeline(CLIPS, 6.5, 0.5)["overlays"][0]["keyframes"] == [{"frame": 0, "x": 300, "y": 560, "w": 480, "h": 900}]


def test_voice_onset_moves_captions():
    import numpy as np

    from faktacuil.voice_onset import STEP_S

    env = np.zeros(int(6.5 / STEP_S))
    for start, end in [(0.0, 2.2), (2.8, 3.0), (3.1, 3.4), (3.7, 5.1), (5.4, 6.2)]:  # "Meet" baru kedengeran di 2.8s
        env[int(start / STEP_S):int(end / STEP_S)] = 1000.0
    timeline = build_timeline(CD_CLIPS, 6.5, 0.5, script=SCRIPT, alignment=ALIGN, voice_envelope=env)
    # "MEET" muncul pas kedengeran (2.8s = frame 84), bukan dari alignment (frame 74)
    assert [c["from"] for c in timeline["captions"] if c["text"] in ("MEET", "IT")] == [84, 154]


def test_overlay_sfx_plays_when_overlay_appears():
    overlays = {"clips/shot_01.mp4": {"points": [point(0.5)]}}
    timeline = build_timeline(CLIPS, 6.5, 0.5, overlays=overlays, audio={"bgm": None, "sfx": {"overlay": "audio/sfx/t.mp3"}})
    assert timeline["sfx"] == [{"src": "audio/sfx/t.mp3", "from": 6, "volume": 0.35}]


def test_overlay_skipped_when_shot_too_short():
    short = {"shots": [shot("clips/a.mp4", "video", 0.0, 1080, 1920), shot("clips/b.mp4", "video", 0.3, 1080, 1920)]}
    overlays = {"clips/a.mp4": {"points": [point(0.2)]}}
    assert build_timeline(short, 3.0, 0.5, overlays=overlays)["overlays"] == []






def test_custom_sfx_from_brief_play_at_their_second():
    clips = {"shots": [shot("clips/a.mp4", "video", 0.0, 1080, 1920), shot("clips/b.mp4", "video", 2.0, 1080, 1920)]}
    audio = {"bgm": None, "sfx": {}, "custom": [{"src": "audio/sfx/uy.mp3", "at_s": 1.0, "onset": 0.1},
                                                {"src": "audio/sfx/gasp.mp3", "at_s": 0.0, "onset": 0.2}]}
    sfx = build_timeline(clips, 4.0, 0.5, audio=audio)["sfx"]
    # bunyinya kedengeran pas di detik yang dipilih: mulai lebih awal sebesar hening di depan file
    assert sfx == [{"src": "audio/sfx/gasp.mp3", "from": 0, "volume": 0.5}, {"src": "audio/sfx/uy.mp3", "from": 27, "volume": 0.5}]


def picks_per_cut(sfx, main, extras):
    """Urutan SFX tambahan per transisi (None = nggak ada), dibaca dari frame SFX utamanya."""
    frames = sorted(x["from"] for x in sfx if x["src"] == main)
    return [next((x["src"] for x in sfx if x["src"] in extras and x["from"] == f), None) for f in frames]


def test_extra_sfx_never_repeats_back_to_back():
    clips = {"shots": [shot(f"clips/s{i}.mp4", "video", float(i), 1080, 1920) for i in range(40)]}
    extras = {"extra_oof": "audio/sfx/oof.mp3", "extra_punch": "audio/sfx/punch.mp3", "extra_alert": "audio/sfx/alert.mp3"}
    audio = {"bgm": None, "sfx": {"cut": "audio/sfx/click.mp3", **extras}}
    picks = picks_per_cut(all_cut_sfx(clips, 40.0, audio), "audio/sfx/click.mp3", set(extras.values()))
    assert len(picks) == 39 and len({p for p in picks if p}) == 3
    # acak, tapi SFX yang sama nggak dipakai 2 transisi berturut-turut (2x tanpa SFX boleh)
    assert all(a != b for a, b in zip(picks, picks[1:]) if a)


def test_transition_sfx_none_mutes_cuts():
    clips = {"shots": [shot(f"clips/s{i}.mp4", "video", float(i), 1080, 1920) for i in range(4)]}
    audio = {"bgm": None, "sfx": {"cut": "audio/sfx/click.mp3", "extra_oof": "audio/sfx/oof.mp3"}}
    loud = all_cut_sfx(clips, 4.0, audio)
    quiet = all_cut_sfx(clips, 4.0, {**audio, "transition_sfx": "none"})
    assert loud != [] and quiet == []


def test_scale_frames_doubles_committed_faktacuil_timeline():
    import json
    from pathlib import Path

    from faktacuil.steps.timeline import FRAME_KEYS, scale_frames

    base = json.loads((Path(__file__).parent.parent / "runs" / "RrLB1MFgCbk" / "timeline.json").read_text(encoding="utf-8"))
    scaled = scale_frames(base, 60)
    assert scaled["fps"] == 60 and base["fps"] == 30

    def walk(a, b, key=None):
        if isinstance(a, dict):
            assert a.keys() == b.keys()
            for k in a:
                walk(a[k], b[k], k)
        elif isinstance(a, list):
            assert len(a) == len(b)
            for x, y in zip(a, b):
                walk(x, y, key)
        elif key in FRAME_KEYS and not isinstance(a, bool):
            assert b == a * 2, key
        elif key != "fps":
            assert b == a, key

    walk(base, scaled)
    assert scaled["ctaScene"]["stages"][0]["triggerAt"] == base["ctaScene"]["stages"][0]["triggerAt"] * 2


def test_scale_frames_rejects_unknown_frame_key():
    from faktacuil.steps.timeline import scale_frames

    with pytest.raises(ValueError, match="fooFrames"):
        scale_frames({"fps": 30, "durationInFrames": 10, "shots": [{"fooFrames": 3}]}, 60)
    with pytest.raises(ValueError, match="clickAt"):
        scale_frames({"fps": 30, "cta": [{"clickAt": 4}]}, 60)
    assert scale_frames({"fps": 30, "format": "emoji", "volume": 0.5}, 60) == {"fps": 60, "format": "emoji", "volume": 0.5}


def test_scale_frames_30_is_identity():
    from faktacuil.steps.timeline import scale_frames

    data = {"fps": 30, "durationInFrames": 10, "cta": [{"clickAt": 4}]}
    assert scale_frames(data, 30) == data


def test_run_timeline_follows_clips_fps(tmp_path):
    base = run_timeline(RunPaths(tmp_path / "a"), CLIPS, {"duration_s": 6.5}, fg_min_ratio=0.5)
    data = run_timeline(RunPaths(tmp_path / "b"), {**CLIPS, "fps": 60}, {"duration_s": 6.5}, fg_min_ratio=0.5)
    assert (data["fps"], data["durationInFrames"]) == (60, base["durationInFrames"] * 2)
    assert [s["from"] for s in data["shots"]] == [s["from"] * 2 for s in base["shots"]]