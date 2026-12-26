import pytest

from faktacuil.config import Settings
from faktacuil.cta import clean
from faktacuil.pipeline import run_pipeline
from faktacuil.steps.timeline import (
    CAPTION_KEYWORD,
    FAKTACUIL_SUBSCRIBE_CLICK,
    CUT_TRANSITION_FRAMES,
    CUT_TRANSITIONS,
    SFX_LEAD_FRAMES,
    build_timeline,
    scale_frames,
    to_frame,
)
from faktacuil.store import RunPaths, read_json
from faktacuil.timing import word_timings
from tests.faktacuil_fixtures import (
    emoji_question_script,
    emoji_subscribe_script,
    faktacuil_script,
    faktacuil_timeline_fixture,
)
from tests.test_faktacuil_pipeline import write_faktacuil_run
from tests.test_pipeline import QUIET, VIDEO_ID, build_world

AUDIO_ALL_SFX = {"bgm": None, "bgm_main": "audio/bgm/main.mp3", "riser_s": 2.0, "sfx": {
    "hook": "audio/sfx/hook.mp3", "hook_cut": "audio/sfx/hook_cut.mp3", "hook_extra_gasp": "audio/sfx/gasp.mp3",
    "cut": "audio/sfx/cut.mp3", "click": "audio/sfx/click.mp3", "extra_oof": "audio/sfx/oof.mp3",
    "number": "audio/sfx/number.mp3", "subject": "audio/sfx/subject.mp3", "item_reveal": "audio/sfx/reveal.mp3",
    "riser": "audio/sfx/riser.mp3", "emoji": "audio/sfx/emoji.mp3", "overlay": "audio/sfx/overlay.mp3"}}
KEYWORDS = {"kardus", "kucing"}  # keyword di faktacuil_script


def timeline(audio=AUDIO_ALL_SFX, script=None, **kwargs):
    script, alignment, clips = faktacuil_timeline_fixture(25, script)
    return build_timeline(clips, 25, 0.5, script=script, alignment=alignment, audio=audio, log=lambda m: None, **kwargs)


def v2(fmt):
    return faktacuil_script(cta=fmt).model_dump()


def test_faktacuil_timeline_shape():
    tl = timeline()
    assert tl["captionStyle"] == "faktacuil"
    assert not {"countdown", "emojis", "flashes", "transitions"} & set(tl)
    # FaktaCuil: 1 panah pembuka di shot pertama, nunjuk subjek dari voice
    assert len(tl["overlays"]) == 1
    arrow = tl["overlays"][0]
    assert arrow["type"] == "arrow" and arrow["from"] == 6
    assert 15 <= arrow["durationInFrames"] <= 48  # OVERLAY_MIN_FRAMES..FAKTACUIL_ARROW_FRAMES
    assert tl["intro"] == {"durationInFrames": 7}
    srcs = [s["src"] for s in tl["sfx"]]
    assert "audio/sfx/hook.mp3" in srcs and "audio/sfx/hook_cut.mp3" not in srcs
    assert "audio/sfx/gasp.mp3" not in srcs and "audio/sfx/riser.mp3" not in srcs
    assert srcs.count("audio/sfx/click.mp3") == 1  # 1 klik di kata like
    assert "audio/sfx/cut.mp3" in srcs


def test_faktacuil_click_lands_on_like_word():
    script, alignment, clips = faktacuil_timeline_fixture(25)
    like = next(w for w in word_timings(alignment) if w["text"].strip(",").lower() == "like")
    tl = timeline()
    click = next(s for s in tl["sfx"] if s["src"] == "audio/sfx/click.mp3")
    assert abs(click["from"] - to_frame(like["start_s"])) <= 8  # klik di kata like, bukan di "like-mu"
    scene = tl["ctaScene"]
    assert scene["from"] <= click["from"] < scene["from"] + scene["durationInFrames"]


def test_subscribe_format_adds_second_click():
    script, alignment, _ = faktacuil_timeline_fixture(25, v2("subscribe"))
    sub = next(w for w in word_timings(alignment) if w["text"].strip(",.").lower() == "subscribe")
    tl = timeline(script=v2("subscribe"))
    clicks = [s for s in tl["sfx"] if s["src"] == "audio/sfx/click.mp3"]
    assert len(clicks) == 2
    assert abs(clicks[1]["from"] - (to_frame(sub["start_s"]) + FAKTACUIL_SUBSCRIBE_CLICK)) <= 8


def test_emoji_scene_gets_lottie_src_only_when_given():
    assert timeline(script=v2("emoji"), cta_emoji_src="emoji/1f36f.json")["ctaScene"]["emojiSrc"] == "emoji/1f36f.json"
    assert "emojiSrc" not in timeline(script=v2("emoji"))["ctaScene"]


def test_emoji_scene_gets_youtube_like_src_only_for_emoji_formats():
    like = "emoji/animated_like_cat_dark_v2.json"
    assert timeline(script=v2("emoji"), cta_like_src=like)["ctaScene"]["likeSrc"] == like
    assert "likeSrc" not in timeline(script=v2("emoji"))["ctaScene"]
    assert "likeSrc" not in timeline(script=v2("lucky"), cta_like_src=like)["ctaScene"]


def test_emoji_question_scene_keeps_emoji_and_clicks_on_emoji_word():
    raw = emoji_question_script()
    _, alignment, _ = faktacuil_timeline_fixture(25, raw)
    emoji = next(w for w in word_timings(alignment) if clean(w["text"]) == "emoji")
    tl = timeline(script=raw, cta_emoji_src="emoji/1f408_200d_2b1b.json")
    scene = tl["ctaScene"]
    assert scene["format"] == "emoji_question" and scene["emoji"] == "🐱"
    assert scene["emojiSrc"] == "emoji/1f408_200d_2b1b.json"
    assert scene["from"] == tl["shots"][-2]["from"]
    assert scene["from"] + scene["durationInFrames"] == tl["durationInFrames"]
    click = next(s for s in tl["sfx"] if s["src"] == "audio/sfx/click.mp3")
    assert scene["cues"] == [{"kind": "like", "word": "emoji", "from": to_frame(emoji["start_s"])}]
    assert click["from"] + 3 == scene["cues"][0]["from"]


@pytest.mark.parametrize("text,word", [("Lalu mengapa kucing muncul", "kucing"), ("Lalu mengapa muncul roda mobil", "roda")])
def test_emoji_question_clicks_on_object_word(text, word):
    raw = emoji_question_script()
    raw["beats"][-2]["text"] = text
    _, alignment, _ = faktacuil_timeline_fixture(25, raw)
    hit = [w for w in word_timings(alignment) if clean(w["text"]) == word][-1]
    assert timeline(script=raw)["ctaScene"]["cues"] == [{"kind": "like", "word": word, "from": to_frame(hit["start_s"])}]


def test_emoji_question_without_object_word_clicks_on_like():
    raw = emoji_question_script()
    raw["beats"][-2]["text"] = "Lalu mengapa muncul"
    _, alignment, _ = faktacuil_timeline_fixture(25, raw)
    like = next(w for w in word_timings(alignment) if clean(w["text"]) == "like")
    assert timeline(script=raw)["ctaScene"]["cues"] == [{"kind": "like", "word": "like?", "from": to_frame(like["start_s"])}]


def test_emoji_subscribe_scene_runs_to_the_end_with_both_taps():
    raw = emoji_subscribe_script()
    _, alignment, _ = faktacuil_timeline_fixture(25, raw)
    at = {clean(w["text"]): to_frame(w["start_s"]) for w in word_timings(alignment)}
    tl = timeline(script=raw, cta_like_src="emoji/animated_like_travel_dark_v2.json")
    scene = tl["ctaScene"]
    assert scene["emoji"] == "✈️" and scene["likeSrc"] == "emoji/animated_like_travel_dark_v2.json"
    assert "theme" not in scene
    assert scene["from"] + scene["durationInFrames"] == tl["durationInFrames"]
    assert [(c["kind"], c["from"]) for c in scene["cues"]] == [("like", at["like"]), ("subscribe", at["subscribe"])]
    clicks = [s["from"] + 3 for s in tl["sfx"] if s["src"] == "audio/sfx/click.mp3"]
    assert clicks == [at["like"], at["subscribe"] + FAKTACUIL_SUBSCRIBE_CLICK]


def test_emoji_click_lands_on_emoji_word():
    script, alignment, _ = faktacuil_timeline_fixture(25, v2("emoji"))
    emoji = next(w for w in word_timings(alignment) if clean(w["text"]) == "emoji")
    click = next(s for s in timeline(script=v2("emoji"))["sfx"] if s["src"] == "audio/sfx/click.mp3")
    assert abs(click["from"] - to_frame(emoji["start_s"])) <= 8


def test_subscribe_before_like_has_no_subscribe_click():
    script = v2("subscribe")
    script["beats"][4]["text"] = "Tapi subscribe dulu, coba tekan like,"
    clicks = [s for s in timeline(script=script)["sfx"] if s["src"] == "audio/sfx/click.mp3"]
    assert len(clicks) == 1


def test_no_cta_scene_means_no_scene_and_no_click():
    s = v2("lucky")
    s["cta_scene"] = None  # beat CTA tetap ada, tapi scene-nya nggak dibikin
    tl = timeline(script=s)
    assert "ctaScene" not in tl and not any(x["src"] == "audio/sfx/click.mp3" for x in tl["sfx"])


def test_faktacuil_caption_colors_only_keywords():
    tl = timeline()
    colored = {c["text"] for c in tl["captions"] if c["color"] != "#ffffff"}
    assert colored == {kw.upper() for kw in KEYWORDS}
    assert all(c["color"] in ("#ffffff", CAPTION_KEYWORD) for c in tl["captions"])
    assert CAPTION_KEYWORD == "#FFC53D"


def test_faktacuil_long_words_are_not_colored():
    script = faktacuil_script().model_dump()
    script["beats"][2]["text"] = "Padahal membersihkannya susah banget,"
    script["beats"][2]["keyword"] = ""
    tl = timeline(script=script)
    assert next(c for c in tl["captions"] if c["text"] == "MEMBERSIHKANNYA")["color"] == "#ffffff"


def test_faktacuil_single_bgm_whole_video():
    tl = timeline({"bgm": None, "bgm_main": "audio/bgm/main.mp3", "sfx": {}})
    assert tl["bgm"] == [{"src": "audio/bgm/main.mp3", "from": 0, "durationInFrames": tl["durationInFrames"],
                          "volume": 0.06, "fadeOutFrames": 30}]  # FAKTACUIL_BGM_VOLUME: BGM ~14 dB di bawah voice
    adjusted = timeline({"bgm_main": "audio/bgm/song.m4a", "sfx": {}, "bgm_volume": 0.192})
    assert adjusted["bgm"][0]["volume"] == 0.192


def test_faktacuil_uses_first_shot_detection_for_arrow():
    script, alignment, clips = faktacuil_timeline_fixture(25)
    detections = {s["file"]: {"points": [dict(t=0, x=320 + i, y=600, w=300, h=300)]}
                  for i, s in enumerate(clips["shots"])}
    tl = build_timeline(clips, 25, 0.5, script=script, alignment=alignment, overlays=detections,
                        audio=AUDIO_ALL_SFX, log=lambda m: None)
    assert len(tl["overlays"]) == 1  # cuma shot pertama
    arrow = tl["overlays"][0]
    assert arrow["type"] == "arrow" and arrow["color"] == "#ff2a2a"
    assert [(k["x"], k["y"]) for k in arrow["keyframes"]] == [(320, 600)]  # koordinat klip shot 1, bukan fallback/shot lain


def test_faktacuil_arrow_falls_back_to_center_without_detection():
    script, alignment, clips = faktacuil_timeline_fixture(25)
    tl = build_timeline(clips, 25, 0.5, script=script, alignment=alignment, overlays={},
                        audio=AUDIO_ALL_SFX, log=lambda m: None)
    assert len(tl["overlays"]) == 1
    assert tl["overlays"][0]["type"] == "arrow"
    assert tl["overlays"][0]["keyframes"][0]["x"] == 300  # FAKTACUIL_ARROW_BOX


@pytest.fixture
def world(tmp_path, long_mp3, make_video, make_photo):
    return build_world(tmp_path, long_mp3, 30.0, make_video, make_photo)


def test_pipeline_detects_overlay_once_for_faktacuil(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID))
    calls = []

    def overlay(paths, log):
        calls.append(paths.root.name)
        return {}

    world.deps.overlay = overlay
    paths = run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",)), deps=world.deps,
                         runs_dir=world.runs, no_render=True, **QUIET)
    tl = read_json(paths.timeline_json)
    assert calls == [VIDEO_ID]
    assert tl["captionStyle"] == "faktacuil" and "emojis" not in tl
    assert len(tl["overlays"]) == 1 and tl["overlays"][0]["type"] == "arrow"


def test_pipeline_passes_cta_emoji_to_timeline(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID), script=faktacuil_script(cta="emoji").model_dump())
    seen = {}

    def cta_emoji(paths, log):
        seen["paths"] = paths.root.name
        return "emoji/1f36f.json"

    world.deps.cta_emoji = cta_emoji
    paths = run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",)), deps=world.deps,
                         runs_dir=world.runs, no_render=True, **QUIET)
    assert seen == {"paths": VIDEO_ID}
    assert read_json(paths.timeline_json)["ctaScene"]["emojiSrc"] == "emoji/1f36f.json"


def test_pipeline_passes_youtube_like_to_timeline(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID), script=faktacuil_script(cta="emoji").model_dump())
    world.deps.cta_like = lambda paths, log: "emoji/animated_like_cat_dark_v2.json"
    paths = run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",)), deps=world.deps,
                         runs_dir=world.runs, no_render=True, **QUIET)
    assert read_json(paths.timeline_json)["ctaScene"]["likeSrc"] == "emoji/animated_like_cat_dark_v2.json"


def test_pipeline_youtube_like_failure_keeps_old_cta(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID), script=faktacuil_script(cta="emoji").model_dump())
    logs = []

    def boom(paths, log):
        raise RuntimeError("gstatic mati")

    world.deps.cta_like = boom
    paths = run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",)), deps=world.deps,
                         runs_dir=world.runs, no_render=True, log=logs.append)
    assert "likeSrc" not in read_json(paths.timeline_json)["ctaScene"]
    assert any("like YouTube dilewat" in line and "gstatic mati" in line for line in logs)


def test_pipeline_emoji_cta_failure_falls_back_to_static(world):
    write_faktacuil_run(RunPaths(world.runs / VIDEO_ID), script=faktacuil_script(cta="emoji").model_dump())
    logs = []

    def boom(paths, log):
        raise RuntimeError("noto mati")

    world.deps.cta_emoji = boom
    paths = run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",)), deps=world.deps,
                         runs_dir=world.runs, no_render=True, log=logs.append)
    scene = read_json(paths.timeline_json)["ctaScene"]
    assert scene["format"] == "emoji" and "emojiSrc" not in scene
    assert any("emoji CTA dilewat" in line and "noto mati" in line for line in logs)


def test_faktacuil_ignores_hook_segments_in_clips():
    script, alignment, clips = faktacuil_timeline_fixture(25)
    for shot in clips["shots"][:2]:
        shot["hook_segment"] = 0  # run lama/kotor: nggak boleh bikin flash atau SFX hook_cut
    tl = build_timeline(clips, 25, 0.5, script=script, alignment=alignment, audio=AUDIO_ALL_SFX, log=lambda m: None)
    srcs = [s["src"] for s in tl["sfx"]]
    assert "flashes" not in tl and "audio/sfx/hook_cut.mp3" not in srcs and "audio/sfx/gasp.mp3" not in srcs


def test_shot_entry_carries_clip_volume():
    script, alignment, clips = faktacuil_timeline_fixture(25)
    clips["shots"][0]["volume"] = 1.5
    clips["shots"][1]["kind"] = "photo"
    clips["shots"][1]["volume"] = 2.0  # foto: volume diabaikan
    tl = build_timeline(clips, 25, 0.5, script=script, alignment=alignment, audio=AUDIO_ALL_SFX, log=lambda m: None)
    assert tl["shots"][0]["volume"] == 1.5
    assert "volume" not in tl["shots"][1] and "volume" not in tl["shots"][2]


@pytest.mark.parametrize("mode, cut, extra", [("click_random", True, True), ("click", True, False), ("none", False, False)])
def test_transition_sfx_modes(mode, cut, extra):
    audio = {**AUDIO_ALL_SFX, "transition_sfx": mode, "custom": [{"src": "audio/sfx/custom.mp3", "at_s": 1.0}]}
    srcs = [s["src"] for s in timeline(audio=audio)["sfx"]]
    assert ("audio/sfx/cut.mp3" in srcs) is cut
    assert ("audio/sfx/oof.mp3" in srcs) is extra
    assert "audio/sfx/click.mp3" in srcs and "audio/sfx/custom.mp3" in srcs  # klik CTA + SFX kustom nggak ikut diatur


def test_pipeline_reads_transition_sfx_from_links(world):
    run = RunPaths(world.runs / VIDEO_ID)
    write_faktacuil_run(run, script=faktacuil_script(cta="lucky").model_dump())
    from faktacuil.store import write_json_atomic
    links = read_json(run.links_json) if run.links_json.exists() else {"shots": {}}
    write_json_atomic(run.links_json, {**links, "transition_sfx": "none"})
    world.deps.audio = lambda paths, log: dict(AUDIO_ALL_SFX)
    paths = run_pipeline(VIDEO_ID, settings=Settings(elevenlabs_api_keys=("k",)), deps=world.deps,
                         runs_dir=world.runs, no_render=True, **QUIET)
    srcs = [s["src"] for s in read_json(paths.timeline_json)["sfx"]]
    assert "audio/sfx/cut.mp3" not in srcs and "audio/sfx/click.mp3" in srcs


def cut_timeline(seed="abc", clips_edit=None, script=None):
    script, alignment, clips = faktacuil_timeline_fixture(25, script or faktacuil_script().model_dump())
    if clips_edit:
        clips_edit(clips["shots"])
    return build_timeline(clips, 25, 0.5, script=script, alignment=alignment, audio=AUDIO_ALL_SFX,
                          log=lambda m: None, seed=seed)


def _cut_sfx(tl):
    return {s["from"] for s in tl["sfx"] if s["src"] == "audio/sfx/cut.mp3"}


def test_transition_after_intro_sentence_only_for_mid_cta():
    # beat 0-1 = kalimat pengantar (ditutup "?"), CTA lucky di tengah nggak dapet transisi
    tl = cut_timeline()
    assert [t["from"] for t in tl["cutTransitions"]] == [tl["shots"][2]["from"]]
    assert _cut_sfx(tl) == {tl["shots"][2]["from"] - SFX_LEAD_FRAMES}


def test_end_cta_gets_second_transition_and_sfx():
    tl = cut_timeline(script=emoji_question_script())
    cuts = [tl["shots"][i]["from"] for i in (2, 7)]  # habis pengantar + masuk CTA akhir (beat 7-8)
    assert [t["from"] for t in tl["cutTransitions"]] == cuts
    assert _cut_sfx(tl) == {c - SFX_LEAD_FRAMES for c in cuts}


def test_cut_transitions_are_seeded_visible_and_centered():
    tl = cut_timeline(script=emoji_question_script())
    for t in tl["cutTransitions"]:
        assert t["type"] in CUT_TRANSITIONS and t["durationInFrames"] == CUT_TRANSITION_FRAMES == 15
    assert "pushCut" not in CUT_TRANSITIONS
    assert cut_timeline(script=emoji_question_script())["cutTransitions"] == tl["cutTransitions"]
    assert len({cut_timeline(seed=s)["cutTransitions"][0]["type"] for s in "abcdefghijklmnop"}) > 1
    assert "hookTransition" not in tl


def test_intro_running_into_end_cta_gets_one_transition():
    script = emoji_question_script()
    for beat in script["beats"][:7]:
        beat["text"] = beat["text"].rstrip(".?!") + ","
    tl = cut_timeline(script=script)
    assert [t["from"] for t in tl["cutTransitions"]] == [tl["shots"][7]["from"]]


def test_no_transition_when_cut_continues_same_clip():
    def same_clip(shots):
        for shot in shots[1:3]:
            shot["page_url"] = "https://www.tiktok.com/@a/video/1"
        shots[1]["source_s"] = 0.0
        shots[2]["source_s"] = shots[1]["end_s"] - shots[1]["start_s"]

    tl = cut_timeline(clips_edit=same_clip)
    assert "cutTransitions" not in tl and not _cut_sfx(tl)


def test_no_transition_for_short_shots_or_clips_without_beat():
    def short_shot(shots):
        shots[2]["start_s"] = shots[1]["start_s"] + 0.3  # shot sebelum cut cuma 9 frame

    tl = cut_timeline(clips_edit=short_shot)
    assert "cutTransitions" not in tl and not _cut_sfx(tl)

    def no_beat(shots):
        for shot in shots:
            shot.pop("beat")

    tl = cut_timeline(clips_edit=no_beat)
    assert "cutTransitions" not in tl and tl["shots"] and not _cut_sfx(tl)


def test_cut_transitions_scale_to_60fps():
    tl = cut_timeline(script=emoji_question_script())
    scaled = scale_frames(tl, 60)["cutTransitions"]
    assert scaled == [{**t, "from": t["from"] * 2, "durationInFrames": 30} for t in tl["cutTransitions"]]
