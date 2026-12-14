import pytest

from faktacuil.manual.links import (
    lines_of,
    link_kind,
    load_links,
    missing_groups,
    normalize_links,
    parse_entry,
    save_links,
)


def test_parse_entry_extracts_url_from_share_text_and_pick():
    assert parse_entry("https://www.xiaohongshu.com/explore/abc #3") == ("https://www.xiaohongshu.com/explore/abc", 3)
    assert parse_entry("  https://v.douyin.com/iRNBho6u/  ") == ("https://v.douyin.com/iRNBho6u/", None)
    share = "8.97 复制打开抖音，看看【鲎】躲过五次大灭绝 https://v.douyin.com/iRNBho6u/ x@W.zt 09/12"
    assert parse_entry(share) == ("https://v.douyin.com/iRNBho6u/", None)
    assert parse_entry("https://www.tiktok.com/@a/video/1#ref") == ("https://www.tiktok.com/@a/video/1#ref", None)
    assert parse_entry("bukan link") == ("bukan link", None)


@pytest.mark.parametrize(("url", "kind"), [
    ("https://www.douyin.com/video/7694448955383418155", "douyin"),
    ("https://v.douyin.com/iRNBho6u/", "douyin"),
    ("https://www.xiaohongshu.com/explore/66a1b2c3d4e5f6a7b8c9d0e1", "rednote"),
    ("http://xhslink.com/a/xyz", "rednote"),
    ("https://www.tiktok.com/@a/video/1", "tiktok"),
    ("https://id.pinterest.com/pin/123/", "pinterest"),
    ("https://pin.it/abc", "pinterest"),
    ("https://cdn.example.com/a/b.JPG?x=1", "direct"),
    ("https://example.com/clip.mp4", "direct"),
    ("https://example.com/page", "other"),
])
def test_link_kind(url, kind):
    assert link_kind(url) == kind


def test_normalize_links_parses_lines_per_group():
    raw = {"groups": {
        "hook": "复制打开抖音 https://v.douyin.com/x/ 看看\n\n  https://a.b/p.jpg #2  \nfile:manual/hook_1.mp4",
        "nautilus": "   ",
        "platypus": [{"url": "https://a.b/q"}],
    }}
    assert normalize_links(raw, ["hook", "nautilus", "platypus"]) == {"groups": {
        "hook": [{"url": "https://v.douyin.com/x/"}, {"url": "https://a.b/p.jpg", "pick": 2}, {"file": "manual/hook_1.mp4"}],
        "platypus": [{"url": "https://a.b/q"}],
    }}


def test_normalize_links_rejects_bad_input():
    with pytest.raises(ValueError, match="kelompok sturgeon"):
        normalize_links({"groups": {"sturgeon": "https://a.b/c"}}, ["hook"])
    with pytest.raises(ValueError, match="http"):
        normalize_links({"groups": {"hook": "ftp://a/b"}}, ["hook"])
    with pytest.raises(ValueError, match="manual/"):
        normalize_links({"groups": {"hook": "file:../../.env"}}, ["hook"])
    with pytest.raises(ValueError, match="#"):
        normalize_links({"groups": {"hook": "https://a.b/c #0"}}, ["hook"])


def test_lines_round_trip():
    entries = [{"url": "https://a.b/p.jpg", "pick": 2}, {"file": "manual/hook_1.mp4"}]
    assert lines_of(entries) == "https://a.b/p.jpg #2\nfile:manual/hook_1.mp4"
    assert normalize_links({"groups": {"hook": lines_of(entries)}}, ["hook"])["groups"]["hook"] == entries


def test_load_save_and_missing(tmp_path):
    path = tmp_path / "links.json"
    assert load_links(path) == {"groups": {}}
    save_links(path, {"groups": {"crab": [{"url": "https://a.b/c"}]}})
    plan = {"groups": [{"id": "hook"}, {"id": "crab"}, {"id": "fossil"}]}
    assert missing_groups(plan, load_links(path)) == ["hook", "fossil"]
    save_links(path, {"shots": {"1": {"url": "https://a.b/c"}}})
    assert load_links(path) == {"shots": {"1": {"url": "https://a.b/c"}}}


def test_rednote_links_are_rejected_with_upload_hint():
    for url in ("http://xhslink.com/o/44jNwnYztNq", "复制 https://www.xiaohongshu.com/explore/66a1b2c3d4e5f6a7b8c9d0e1 打开"):
        with pytest.raises(ValueError, match="upload"):
            normalize_links({"groups": {"hook": url}}, ["hook"])
    assert normalize_links({"groups": {"hook": "file:manual/hook_1.mp4"}}, ["hook"])["groups"]["hook"] == [{"file": "manual/hook_1.mp4"}]


def test_normalize_links_per_shot():
    from faktacuil.manual.links import missing_shots
    raw = {"shots": {
        "0": "复制 https://v.douyin.com/x/ 打开",
        "1": "https://a.b/p.jpg #2",
        "2": "file:manual/shot_03.mp4",
        "3": "",
    }}
    res = normalize_links(raw, shot_count=4)
    assert res == {"shots": {
        "0": {"url": "https://v.douyin.com/x/"},
        "1": {"url": "https://a.b/p.jpg", "pick": 2},
        "2": {"file": "manual/shot_03.mp4"},
    }}
    plan = {"shots": [{"index": i} for i in range(4)]}
    assert missing_shots(plan, res) == [3]

    with pytest.raises(ValueError, match="shot 10"):
        normalize_links({"shots": {"9": "https://a.b/c"}}, shot_count=4)


def test_parse_time_range():
    from faktacuil.manual.links import parse_time_range
    assert parse_time_range("https://example.com/v.mp4 @10") == ("https://example.com/v.mp4", 10.0, None)
    assert parse_time_range("https://example.com/v.mp4 @6-10") == ("https://example.com/v.mp4", 6.0, 10.0)
    assert parse_time_range("https://example.com/v.mp4 @6.5-10.2") == ("https://example.com/v.mp4", 6.5, 10.2)
    assert parse_time_range("https://example.com/v.mp4 #6-10") == ("https://example.com/v.mp4", 6.0, 10.0)
    assert parse_time_range("https://example.com/v.mp4 #6s") == ("https://example.com/v.mp4", 6.0, None)
    assert parse_time_range("file:manual/video.mp4 @5") == ("file:manual/video.mp4", 5.0, None)
    assert parse_time_range("https://example.com/pic #3") == ("https://example.com/pic #3", None, None)


def test_normalize_links_parses_timestamps():
    raw = {"shots": {
        "0": "https://a.b/clip.mp4 @10",
        "1": "https://a.b/clip.mp4 @6-10",
        "2": "file:manual/test.mp4 @5.5",
        "3": "https://a.b/gallery.jpg #2",
        "4": "https://a.b/clip.mp4 #6-10",
    }}
    res = normalize_links(raw, shot_count=5)
    assert res["shots"]["0"] == {"url": "https://a.b/clip.mp4", "start_s": 10.0}
    assert res["shots"]["1"] == {"url": "https://a.b/clip.mp4", "start_s": 6.0, "end_s": 10.0}
    assert res["shots"]["2"] == {"file": "manual/test.mp4", "start_s": 5.5}
    assert res["shots"]["3"] == {"url": "https://a.b/gallery.jpg", "pick": 2}
    assert res["shots"]["4"] == {"url": "https://a.b/clip.mp4", "start_s": 6.0, "end_s": 10.0}


def test_normalize_links_rejects_invalid_timestamps():
    with pytest.raises(ValueError, match="lebih besar"):
        normalize_links({"shots": {"0": "https://a.b/c.mp4 @10-6"}}, shot_count=1)


def test_lines_of_formats_timestamps():
    entries = [
        {"url": "https://a.b/c.mp4", "start_s": 10.0},
        {"url": "https://a.b/c.mp4", "start_s": 6.0, "end_s": 10.0},
        {"file": "manual/v.mp4", "start_s": 5.5},
        {"url": "https://a.b/p.jpg", "pick": 2},
    ]
    expected = (
        "https://a.b/c.mp4 @10\n"
        "https://a.b/c.mp4 @6-10\n"
        "file:manual/v.mp4 @5.5\n"
        "https://a.b/p.jpg #2"
    )
    assert lines_of(entries) == expected



SFX_PLAN = {"shots": [{"index": 0, "start_s": 0.0, "end_s": 2.0}, {"index": 1, "start_s": 2.0, "end_s": 3.5},
                      {"index": 2, "start_s": 3.5, "end_s": 5.0}, {"index": 3, "start_s": 5.0, "end_s": 6.0},
                      {"index": 4, "start_s": 6.0, "end_s": 8.0}]}


def test_attach_sfx_validates_name_and_time():
    from faktacuil.manual.links import attach_sfx
    data = normalize_links({"shots": {"0": "https://a.b/v", "1": "https://a.b/w"}}, shot_count=5)
    attach_sfx(data, {"0": {"file": "uy.mp3", "at_s": 1.234}, "1": None, "3": {"file": "uy.mp3", "at_s": 0}},
               {"uy.mp3", "gasp.mp3"}, SFX_PLAN)
    assert data["shots"]["0"]["sfx"] == {"file": "uy.mp3", "at_s": 1.23}
    assert "sfx" not in data["shots"]["1"] and "3" not in data["shots"]  # shot tanpa link: SFX-nya dibuang
    with pytest.raises(ValueError, match="shot 1: SFX ../x.mp3"):
        attach_sfx(data, {"0": {"file": "../x.mp3", "at_s": 0}}, {"uy.mp3"}, SFX_PLAN)
    with pytest.raises(ValueError, match="shot 2: detik SFX"):
        attach_sfx(data, {"1": {"file": "uy.mp3", "at_s": 1.6}}, {"uy.mp3"}, SFX_PLAN)  # shot 2 cuma 1,5 detik
    with pytest.raises(ValueError, match="shot 1: detik SFX"):
        attach_sfx(data, {"0": {"file": "uy.mp3", "at_s": -0.1}}, {"uy.mp3"}, SFX_PLAN)


def test_normalize_links_drops_unchecked_sfx_from_raw_entries():
    res = normalize_links({"shots": {"0": {"url": "https://a.b/v", "sfx": {"file": "../../.env", "at_s": 0}}}}, shot_count=5)
    assert res == {"shots": {"0": {"url": "https://a.b/v"}}}


def test_custom_sfx_events_use_absolute_time():
    from faktacuil.manual.links import custom_sfx_events
    links = {"shots": {"2": {"url": "https://a.b/v", "sfx": {"file": "gasp.mp3", "at_s": 0.5}},
                       "0": {"url": "https://a.b/w", "sfx": {"file": "uy.mp3", "at_s": 1.0}},
                       "1": {"url": "https://a.b/x"}}}
    assert custom_sfx_events(SFX_PLAN, links) == [{"file": "uy.mp3", "at_s": 1.0}, {"file": "gasp.mp3", "at_s": 4.0}]
    assert custom_sfx_events(SFX_PLAN, {"groups": {}}) == []


def test_attach_speed_validates_and_skips_default():
    from faktacuil.manual.links import attach_speed
    data = normalize_links({"shots": {"0": "https://a.b/v", "1": "https://a.b/w"}}, shot_count=5)
    attach_speed(data, {"0": 1.5, "1": 1, "3": 2})
    assert data["shots"]["0"]["speed"] == 1.5
    assert "speed" not in data["shots"]["1"] and "3" not in data["shots"]
    with pytest.raises(ValueError, match="shot 1: speed 3"):
        attach_speed(data, {"0": 3})


def test_normalize_links_drops_unchecked_speed_from_raw_entries():
    res = normalize_links({"shots": {"0": {"url": "https://a.b/v", "speed": 9}}}, shot_count=5)
    assert res == {"shots": {"0": {"url": "https://a.b/v"}}}


def test_normalize_links_drops_unchecked_volume_from_raw_entries():
    res = normalize_links({"shots": {"0": {"url": "https://a.b/v", "volume": 50}}}, shot_count=5)
    assert res == {"shots": {"0": {"url": "https://a.b/v"}}}


def test_normalize_links_keeps_valid_raw_entries():
    raw = {"shots": {
        "0": {"url": "https://a.b/p.jpg", "pick": 2},
        "1": {"file": "manual/shot_2.mp4", "start_s": 1.5, "end_s": 4.0},
    }}
    assert normalize_links(raw, shot_count=5) == raw


@pytest.mark.parametrize(("entry", "message"), [
    ({"file": "../../.env"}, "folder manual/"),
    ({"file": "manual/../../.env"}, "folder manual/"),
    ({"file": "C:/Windows/win.ini"}, "folder manual/"),
    ({"url": "ftp://a.b/c"}, r"http\(s\)://"),
    ({"url": "file:///etc/passwd"}, "folder manual/"),
    ({"url": "http://xhslink.com/a/xyz"}, "RedNote"),
    ({"url": "https://a.b/c", "start_s": 8, "end_s": 3}, "lebih besar"),
    ({"start_s": 1}, "url atau file"),
    ({"url": 123}, "url atau file"),
])
def test_normalize_links_validates_raw_entries_like_text(entry, message):
    with pytest.raises(ValueError, match=message):
        normalize_links({"shots": {"0": entry}}, shot_count=5)


def test_same_clip_ignores_speed():
    from faktacuil.manual.links import same_clip
    assert same_clip({"url": "u", "speed": 2.0}, {"url": "u"})


def test_preview_starts_use_source_duration():
    from faktacuil.manual.links import preview_starts
    links = {"shots": {"1": {"url": "https://a.b/v", "start_s": 4.0, "speed": 2.0},  # shot 1,5 detik → 3 detik source
                       "2": {"url": "https://a.b/v"}}}
    assert preview_starts(SFX_PLAN, links) == {1: 4.0, 2: 7.0}


def test_same_clip_ignores_time_and_sfx():
    from faktacuil.manual.links import same_clip
    assert same_clip({"url": "u", "start_s": 3}, {"url": "u", "sfx": {"file": "uy.mp3", "at_s": 0}})
    assert not same_clip({"url": "u", "pick": 1}, {"url": "u", "pick": 2})


def test_preview_starts_follow_fetch_rules():
    from faktacuil.manual.links import preview_starts
    links = {"shots": {
        "0": {"url": "https://a.b/hook"},                        # Mulai kosong: dari detik 0 (D-042)
        "1": {"url": "https://a.b/v", "start_s": 4.0},           # Mulai diisi
        "2": {"url": "https://a.b/v", "sfx": {"file": "uy.mp3", "at_s": 0}},  # link sama: lanjut dari shot 1
        "3": {"url": "https://a.b/baru"},                        # link baru: detik 0
        "4": {"url": "https://a.b/hook"},                        # link shot 0 lagi (nggak berurutan): lanjut dari yang belum tampil
    }}
    assert preview_starts(SFX_PLAN, links) == {0: 0.0, 1: 4.0, 2: 5.5, 3: 0.0, 4: 2.2}
    hook = {"shots": {"0": {"url": "https://a.b/hook"}, "1": {"url": "https://a.b/hook"}}}
    assert preview_starts(SFX_PLAN, hook) == {0: 0.0, 1: 2.0}
    assert preview_starts(SFX_PLAN, {"shots": {"1": {"file": "manual/shot_2.mp4"}}}) == {1: 0.0}


def test_same_clip_ignores_volume():
    from faktacuil.manual.links import same_clip
    assert same_clip({"url": "https://a.b/v", "volume": 1.5}, {"url": "https://a.b/v"})
