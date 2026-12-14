import re

from faktacuil.brief.page import render_page

PLAN = {
    "groups": [
        {"id": "hook", "label": "HOOK", "shots": [0], "keywords": {"en": ["crab beach"], "zh": []}},
        {"id": "fossil", "label": "fossil", "shots": [1, 2], "keywords": {"en": ["fossil"], "zh": []}},
    ],
    "shots": [
        {"index": 0, "start_s": 0.0, "end_s": 2.0, "media": "video", "text": "Look.", "group": "hook"},
        {"index": 1, "start_s": 2.0, "end_s": 4.0, "media": "video", "text": "Fossil.", "group": "fossil"},
        {"index": 2, "start_s": 4.0, "end_s": 6.0, "media": "video", "text": "Old rock.", "group": "fossil"},
    ],
}
SFX = "punch-gaming-sound-effect-hd_RzlG1GE.mp3"


def test_source_player_is_one_inline_video_with_mode_controls():
    html = render_page("abc", PLAN, {"shots": {}}, {}, source="source.mp4")
    assert html.count("<video") == 1
    assert re.search(r'<video[^>]*id="source-video"[^>]*\bplaysinline\b', html)  # iOS: jangan auto fullscreen
    assert 'id="player"' in html and 'data-mode="mini"' in html
    assert re.search(r'id="player-pip"[^>]*\bhidden\b', html)  # baru muncul kalau browser dukung PiP
    assert "setPlayerMode" in html and "requestPictureInPicture" in html


def test_no_source_means_no_player():
    html = render_page("abc", PLAN, {"shots": {}}, {})
    assert 'id="player"' not in html and "<video" not in html


def test_issue_count_is_computed_from_shot_status():
    links = {"shots": {"0": {"url": "https://a.b/c"}, "1": {"url": "https://a.b/d"}}}
    status = {"shots": {"0": {"state": "error", "message": "link mati"},
                        "1": {"state": "ok", "message": "pakai bagian lain"}}}
    html = render_page("abc", PLAN, links, status)
    assert re.search(r'id="count-issue">2<', html)
    assert re.search(r'id="count-missing">1<', html) and re.search(r'id="count-filled">2<', html)


def test_header_shows_compact_progress_without_old_dashboard():
    html = render_page("abc", PLAN, {"shots": {"0": {"url": "https://a.b/c"}}}, {})
    assert "1/3 shot" in html and "1/2 kelompok" in html
    for gone in ("zentra", "Kesiapan Klip", "striped", "fonts.googleapis.com"):
        assert gone not in html


def test_video_settings_are_collapsed_with_summary():
    shots = [{"index": 0, "start_s": 0.0, "end_s": 1.0, "frames": [{"file": "plan/ref_01_0.jpg", "t": 0.4}]}]
    plan = {**PLAN, "narration_mode": "faktacuil", "source_shots": shots}
    html = render_page("abc", plan, {"shots": {}, "transition_sfx": "click"}, {},
                       bgm_names=["bully-main-theme.m4a"], bgm_choice=None)
    summary = re.search(r'<details class="settings" id="settings">\s*<summary>(.*?)</summary>', html, re.S)
    assert summary
    assert "BGM: Default" in summary.group(1) and "Transisi: Klik aja" in summary.group(1)
    assert "1 shot source" in summary.group(1)
    assert html.index('id="settings"') < html.index('id="brief-bgm"') < html.index('data-shot-box="0"')


def test_clip_tools_wait_for_a_link():
    html = render_page("abc", PLAN, {"shots": {"1": {"url": "https://a.b/c"}}}, {})
    assert re.search(r'data-clip-tools="0"[^>]*\bhidden\b', html)
    assert not re.search(r'data-clip-tools="1"[^>]*\bhidden\b', html)


def test_sfx_collapses_to_summary():
    links = {"shots": {"0": {"url": "https://a.b/c", "sfx": {"file": SFX, "at_s": 0.8}}}}
    html = render_page("abc", PLAN, links, {}, sfx_names=[SFX])
    assert '<details class="sfx"' in html
    assert 'data-sfx-summary="0">punch gaming · 0.8s<' in html
    assert 'data-sfx-summary="1">Tanpa<' in html


def test_reload_keeps_player_and_scroll_state():
    html = render_page("abc", PLAN, {"shots": {}}, {}, source="source.mp4")
    assert "reloadKeepingState" in html and "sessionStorage" in html
    assert html.count("location.reload()") == 1  # save, upload, dan pipeline selesai lewat helper yang sama


def test_lightbox_is_a_dialog():
    html = render_page("abc", PLAN, {"shots": {}}, {})
    assert '<dialog id="lightbox"' in html
