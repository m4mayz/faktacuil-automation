from faktacuil.models import Beat, Script
from faktacuil.steps.script import check_script, normalize_script
from tests.faktacuil_fixtures import SOURCE_TEXT_EN, faktacuil_script


def test_old_script_fields_still_load_and_pass():
    # field naskah lama (fallback_query, bgm, hook_queries, queries_zh) diabaikan biar run lama tetap kebaca
    raw = faktacuil_script().model_dump()
    raw.update(fallback_query="animals", bgm="main.mp3", hook_queries={"0": {"en": ["x"], "zh": []}})
    raw["beats"][0]["queries_zh"] = ["猫"]
    script = Script.model_validate(raw)
    assert not hasattr(script, "fallback_query") and not hasattr(script, "bgm")
    assert check_script(script, SOURCE_TEXT_EN)[0] == check_script(faktacuil_script(), SOURCE_TEXT_EN)[0]


def test_empty_queries_are_reported():
    script = faktacuil_script()
    script.beats[0].queries = []
    problems, _ = check_script(script, SOURCE_TEXT_EN)
    assert "Beat 1 has no search queries." in problems


def test_normalize_script_cleans_text_and_forces_first_video():
    raw = faktacuil_script().model_copy(update={
        "beats": [
            Beat(text="It’s  here —now", media="photo", queries=[" crab ", " "]),
            Beat(text="Second", media="photo", queries=["fossil"]),
        ],
    })
    script = normalize_script(raw)
    assert script.beats[0].text == "It's here, now"
    assert script.beats[0].media == "video"
    assert script.beats[0].queries == ["crab"]
    assert script.beats[1].media == "photo"


def test_normalize_script_keeps_subject_trimmed():
    raw = faktacuil_script().model_copy(update={
        "beats": [Beat(text="Kucing.", media="video", queries=["cat"], subject="  kucing ")],
    })
    assert normalize_script(raw).beats[0].subject == "kucing"
    assert Beat(text="x", media="video", queries=["q"]).subject == ""
