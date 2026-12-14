import re
import subprocess
import threading
import wave

import httpx
import pytest

from faktacuil.brief.server import make_server
from faktacuil.store import RunPaths, read_json, write_json_atomic

PLAN = {
    "groups": [
        {"id": "hook", "label": "HOOK", "shots": [0], "keywords": {"en": ["crab beach"], "zh": ["鲎"]}},
        {"id": "fossil", "label": "fossil", "shots": [1, 2], "keywords": {"en": ["fossil"], "zh": []},
         "ref_frames": ["plan/fossil_0.jpg"]},
    ],
    "shots": [
        {"index": 0, "beat": 0, "start_s": 0.0, "end_s": 2.0, "media": "video", "text": "Look <b>at</b> this.", "subject": None,
         "hook_segment": 0, "ref_frames": ["plan/seg_01_0.jpg"], "keywords": {"en": ["crab beach"], "zh": ["鲎"]}, "group": "hook"},
        {"index": 1, "beat": 1, "start_s": 2.0, "end_s": 4.0, "media": "photo", "text": "Fossil.", "subject": "fossil",
         "hook_segment": None, "ref_frames": [], "keywords": {"en": ["fossil"], "zh": []}, "group": "fossil"},
        {"index": 2, "beat": 2, "start_s": 4.0, "end_s": 6.0, "media": "video", "text": "Old rock.", "subject": "fossil",
         "hook_segment": None, "ref_frames": [], "keywords": {"en": ["fossil"], "zh": []}, "group": "fossil"},
    ],
}


@pytest.fixture
def server(tmp_path):
    paths = RunPaths(tmp_path / "abc")
    (paths.root / "plan").mkdir(parents=True)
    (paths.root / "plan" / "seg_01_0.jpg").write_bytes(b"jpg")
    (tmp_path / "secret.txt").write_text("rahasia")
    write_json_atomic(paths.shots_plan_json, PLAN)
    srv = make_server(paths, 0, max_upload=1000)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield paths, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_page_lists_groups_and_escapes_text(server):
    paths, base = server
    html = httpx.get(base + "/").text
    assert "Look &lt;b&gt;at&lt;/b&gt; this." in html and "Old rock." in html
    assert "鲎" in html and "HOOK" in html and "/files/plan/seg_01_0.jpg" in html
    assert "0/2 kelompok" in html
    assert html.count('class="refs"') >= 1  # frame per shot, bukan strip per kelompok
    assert 'data-shot="0"' in html and 'data-shot="1"' in html and 'data-shot="2"' in html
    write_json_atomic(paths.links_json, {"groups": {"fossil": [{"url": "https://a.b/c", "pick": 2}, {"file": "manual/fossil_1.mp4"}]}})
    html = httpx.get(base + "/").text
    assert 'data-shot="1" value="https://a.b/c #2"' in html
    assert 'data-shot="2" value="file:manual/fossil_1.mp4"' in html
    assert 'data-time-start="1"' in html
    assert 'data-time-end="1"' in html
    assert "1/2 kelompok" in html

    write_json_atomic(paths.links_json, {"shots": {"1": {"url": "https://a.b/c", "start_s": 6.5, "end_s": 10.0}}})
    html2 = httpx.get(base + "/").text
    assert 'data-shot="1" value="https://a.b/c"' in html2
    assert 'data-time-start="1" value="6.5"' in html2
    assert 'data-time-end="1" value="10"' in html2


def test_save_links_validates(server):
    paths, base = server
    ok = httpx.post(base + "/api/links", json={"groups": {"hook": "复制 https://v.douyin.com/x/ 打开\nhttps://a.b/c #3"}})
    assert ok.status_code == 200 and ok.json()["missing"] == ["fossil"]
    assert read_json(paths.links_json) == {"groups": {"hook": [{"url": "https://v.douyin.com/x/"}, {"url": "https://a.b/c", "pick": 3}]}}
    bad = httpx.post(base + "/api/links", json={"groups": {"nautilus": "https://a.b/c"}})
    assert bad.status_code == 400 and "nautilus" in bad.json()["error"]


def test_faktacuil_bgm_saves_per_run_and_is_used_by_audio(server, tmp_path, monkeypatch):
    from faktacuil.audio import prepare_audio

    paths, base = server
    library = tmp_path / "bgm"
    library.mkdir()
    (library / "bully-main-theme.m4a").write_bytes(b"default music")
    (library / "cornfield-chase.m4a").write_bytes(b"chosen music")
    (library / "not-a-track.txt").write_text("ignored")
    (library / "folder.m4a").mkdir()
    monkeypatch.setattr("faktacuil.brief.server.FAKTACUIL_BGM_DIR", library, raising=False)
    sfx_dir = tmp_path / "sfx"
    write_json_atomic(sfx_dir / "sfx.json", {})
    links = {"shots": {"0": {"url": "https://a.b/c", "start_s": 5}}}
    write_json_atomic(paths.links_json, links)

    assert httpx.post(base + "/api/bgm", json={"track": "cornfield-chase.m4a"}).status_code == 404
    write_json_atomic(paths.shots_plan_json, {**PLAN, "narration_mode": "faktacuil"})
    html = httpx.get(base + "/").text
    assert 'value="cornfield-chase.m4a"' in html
    assert 'value="folder.m4a"' not in html
    assert httpx.post(base + "/api/bgm", json={"track": "cornfield-chase.m4a"}).status_code == 200
    for invalid in ("../cornfield-chase.m4a", "missing.m4a", "folder.m4a", []):
        assert httpx.post(base + "/api/bgm", json={"track": invalid}).status_code == 400
    assert httpx.get(base + "/bgm/cornfield-chase.m4a").status_code == 404
    assert 'value="cornfield-chase.m4a" selected' in httpx.get(base + "/").text
    assert read_json(paths.links_json) == links

    def prepare():
        with httpx.Client() as client:
            return prepare_audio(paths, {"narration_mode": "faktacuil"}, bgm_dir=tmp_path / "legacy",
                                 sfx_dir=sfx_dir, client=client, log=lambda msg: None, faktacuil_bgm_dir=library)

    used = prepare()["bgm_main"]
    assert used == "audio/bgm/cornfield-chase.m4a"
    assert (paths.root / used).read_bytes() == b"chosen music"
    assert httpx.post(base + "/api/bgm", json={"track": None}).status_code == 200
    assert prepare()["bgm_main"] == "audio/bgm/bully-main-theme.m4a"


def test_faktacuil_bgm_preview_plays_excerpt_without_saving(server, tmp_path, monkeypatch):
    paths, base = server
    library = tmp_path / "bgm"
    library.mkdir()
    track = "lagu & teman.wav"
    with wave.open(str(library / track), "wb") as music:
        music.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        music.writeframes(b"\0\0" * 8000 * 16)
    monkeypatch.setattr("faktacuil.brief.server.FAKTACUIL_BGM_DIR", library)
    endpoint = base + "/api/bgm-preview"

    assert httpx.get(endpoint, params={"track": track}).status_code == 404
    write_json_atomic(paths.shots_plan_json, {**PLAN, "narration_mode": "faktacuil"})
    html = httpx.get(base + "/").text
    assert 'data-default="lagu &amp; teman.wav"' in html and "Preview BGM" in html
    for unavailable in ("../lagu & teman.wav", "missing.wav"):
        assert httpx.get(endpoint, params={"track": unavailable}).status_code == 404

    preview = httpx.get(endpoint, params={"track": track})
    assert preview.status_code == 200 and preview.headers["content-type"] == "audio/mpeg"
    assert preview.headers.get("accept-ranges") == "bytes"
    size = len(preview.content)
    partial = httpx.get(endpoint, params={"track": track}, headers={"Range": "bytes=0-1"})
    assert partial.status_code == 206 and partial.headers["content-type"] == "audio/mpeg"
    assert partial.headers["content-range"] == f"bytes 0-1/{size}"
    assert partial.headers["content-length"] == "2" and partial.content == preview.content[:2]
    suffix = httpx.get(endpoint, params={"track": track}, headers={"Range": "bytes=-2"})
    assert suffix.status_code == 206 and suffix.content == preview.content[-2:]
    assert suffix.headers["content-range"] == f"bytes {size - 2}-{size - 1}/{size}"
    outside = httpx.get(endpoint, params={"track": track}, headers={"Range": f"bytes={size}-"})
    assert outside.status_code == 416 and outside.headers["content-range"] == f"bytes */{size}"
    assert outside.content == b""
    output = tmp_path / "preview.mp3"
    output.write_bytes(preview.content)
    actual = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(output),
    ], text=True)
    assert 11.8 <= float(actual) <= 12.2
    assert not paths.bgm_choice_json.exists() and not paths.links_json.exists()


def test_save_links_per_shot(server):
    paths, base = server
    ok = httpx.post(base + "/api/links", json={"shots": {"0": "https://v.douyin.com/x/", "1": "https://a.b/c #2"}})
    assert ok.status_code == 200 and ok.json()["missing"] == [2]
    assert read_json(paths.links_json) == {
        "shots": {
            "0": {"url": "https://v.douyin.com/x/"},
            "1": {"url": "https://a.b/c", "pick": 2},
        }
    }
    bad = httpx.post(base + "/api/links", json={"shots": {"99": "https://a.b/c"}})
    assert bad.status_code == 400 and "shot 100" in bad.json()["error"]


def test_save_links_rejects_raw_entry_outside_manual(server):
    paths, base = server
    httpx.post(base + "/api/links", json={"shots": {"0": "https://a.b/c"}})
    bad = httpx.post(base + "/api/links", json={"shots": {"0": {"file": "voice.wav"}}})
    assert bad.status_code == 400 and "folder manual/" in bad.json()["error"]
    assert read_json(paths.links_json) == {"shots": {"0": {"url": "https://a.b/c"}}}


def test_upload_file_to_shot(server):
    paths, base = server
    httpx.post(base + "/api/links", json={"shots": {"0": "https://a.b/c"}})
    ok = httpx.post(base + "/api/upload?shot=1", content=b"shot-bytes", headers={"X-Filename": "klip.MP4"})
    assert ok.status_code == 200 and ok.json()["file"] == "manual/shot_2.mp4"
    assert (paths.root / "manual" / "shot_2.mp4").read_bytes() == b"shot-bytes"
    links = read_json(paths.links_json)
    assert links["shots"]["1"] == {"file": "manual/shot_2.mp4"}
    assert httpx.post(base + "/api/upload?shot=99", content=b"x", headers={"X-Filename": "a.jpg"}).status_code == 400


def test_upload_appends_file_to_group(server):
    paths, base = server
    httpx.post(base + "/api/links", json={"groups": {"fossil": "https://a.b/c"}})
    ok = httpx.post(base + "/api/upload?group=fossil", content=b"video-bytes", headers={"X-Filename": "klip.MP4"})
    assert ok.status_code == 200 and ok.json()["file"] == "manual/fossil_1.mp4"
    again = httpx.post(base + "/api/upload?group=fossil", content=b"jpg", headers={"X-Filename": "a.jpg"})
    assert again.json()["file"] == "manual/fossil_2.jpg"
    assert (paths.root / "manual" / "fossil_1.mp4").read_bytes() == b"video-bytes"
    assert read_json(paths.links_json)["groups"]["fossil"] == [
        {"url": "https://a.b/c"}, {"file": "manual/fossil_1.mp4"}, {"file": "manual/fossil_2.jpg"}]
    assert httpx.post(base + "/api/upload?group=fossil", content=b"x", headers={"X-Filename": "a.exe"}).status_code == 400
    assert httpx.post(base + "/api/upload?group=..%2F..", content=b"x", headers={"X-Filename": "a.jpg"}).status_code == 400
    assert httpx.post(base + "/api/upload?group=hook", content=b"x" * 2000, headers={"X-Filename": "a.jpg"}).status_code == 413


def test_files_are_confined_to_run_dir(server):
    _, base = server
    assert httpx.get(base + "/files/plan/seg_01_0.jpg").content == b"jpg"
    assert httpx.get(base + "/files/../secret.txt").status_code == 404
    assert httpx.get(base + "/files/%2E%2E/secret.txt").status_code == 404
    assert httpx.get(base + "/api/state").json()["plan"]["shots"][0]["index"] == 0


def test_source_video_is_shown_and_seekable(server):
    paths, base = server
    assert "<video" not in httpx.get(base + "/").text  # source.mp4 belum ada
    paths.source_mp4.write_bytes(b"0123456789")
    assert '<video src="/files/source.mp4"' in httpx.get(base + "/").text
    full = httpx.get(base + "/files/source.mp4")
    assert full.content == b"0123456789" and full.headers["accept-ranges"] == "bytes"
    # Chrome cuma bisa seek video kalau server ngerti header Range
    part = httpx.get(base + "/files/source.mp4", headers={"Range": "bytes=2-5"})
    assert part.status_code == 206 and part.content == b"2345" and part.headers["content-range"] == "bytes 2-5/10"
    assert httpx.get(base + "/files/source.mp4", headers={"Range": "bytes=7-"}).content == b"789"
    assert httpx.get(base + "/files/source.mp4", headers={"Range": "bytes=-3"}).content == b"789"
    assert httpx.get(base + "/files/source.mp4", headers={"Range": "bytes=20-"}).status_code == 416


def test_cross_site_posts_are_rejected(server):
    paths, base = server
    evil = {"Origin": "https://evil.example"}
    assert httpx.post(base + "/api/links", json={"groups": {}}, headers=evil).status_code == 403
    assert httpx.post(base + "/api/upload?group=hook", content=b"x", headers={**evil, "X-Filename": "a.jpg"}).status_code == 403
    assert not paths.links_json.exists()
    same = {"Origin": base}
    assert httpx.post(base + "/api/links", json={"groups": {}}, headers=same).status_code == 200


def test_foreign_host_header_is_rejected(server):
    paths, base = server
    port = base.rsplit(":", 1)[1]
    rebound = {"Host": f"evil.example:{port}", "Origin": f"http://evil.example:{port}"}
    assert httpx.get(base + "/api/state", headers=rebound).status_code == 403
    assert httpx.post(base + "/api/links", json={"groups": {}}, headers=rebound).status_code == 403
    assert not paths.links_json.exists()
    assert httpx.get(base + "/", headers={"Host": f"localhost:{port}"}).status_code == 200


def test_progress_endpoint_and_panel(server):
    paths, base = server
    assert httpx.get(base + "/api/progress").json() == {}
    write_json_atomic(paths.fetch_progress_json, {"state": "running", "links_done": 1, "links_total": 3})
    assert httpx.get(base + "/api/progress").json()["links_total"] == 3
    assert 'id="progress"' in httpx.get(base + "/").text


def test_lan_server_allows_private_ip_and_blocks_evil_domain(tmp_path):
    paths = RunPaths(tmp_path / "abc")
    (paths.root / "plan").mkdir(parents=True)
    write_json_atomic(paths.shots_plan_json, PLAN)
    srv = make_server(paths, 0, host="0.0.0.0")
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    try:
        assert httpx.get(base + "/api/state", headers={"Host": f"10.161.229.129:{port}"}).status_code == 200
        assert httpx.get(base + "/api/state", headers={"Host": f"192.168.1.50:{port}"}).status_code == 200
        assert httpx.get(base + "/api/state", headers={"Host": f"evil.example:{port}"}).status_code == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_ngrok_tunnel_host_and_https_origin_are_allowed(server):
    """ngrok nerusin Host *.ngrok-free.app dan Origin https; domain lain yang mirip tetap ditolak."""
    paths, base = server
    ngrok = {"Host": "abc-123.ngrok-free.app", "Origin": "https://abc-123.ngrok-free.app"}
    assert httpx.get(base + "/api/state", headers={"Host": "abc-123.ngrok-free.app"}).status_code == 200
    assert httpx.post(base + "/api/links", json={"groups": {}}, headers=ngrok).status_code == 200
    other_origin = {"Host": "abc-123.ngrok-free.app", "Origin": "https://evil.ngrok-free.app"}
    assert httpx.post(base + "/api/links", json={"groups": {}}, headers=other_origin).status_code == 403
    fake = {"Host": "ngrok-free.app.evil.example"}
    assert httpx.get(base + "/api/state", headers=fake).status_code == 403


def test_shot_time_buttons_play_the_narration_not_the_source(server):
    paths, base = server
    html = httpx.get(base + "/").text
    assert "seekSourceVideo" not in html
    assert 'class="time-seek-pill" disabled' in html  # voice.mp3 belum ada
    paths.voice_mp3.write_bytes(b"mp3")
    html = httpx.get(base + "/").text
    assert '<audio id="voice" src="/files/voice.mp3" preload="metadata">' in html
    assert 'onclick="playBeat(this, 2.0, 4.0)"' in html and "disabled" not in html.split("time-seek-pill")[2][:40]


def test_shots_render_in_index_order_with_group_label():
    from faktacuil.brief.page import render_page
    plan = {**PLAN, "groups": [{"id": "kucing", "label": "kucing", "shots": [0, 2], "keywords": {"en": [], "zh": []}},
                               {"id": "kardus", "label": "kardus", "shots": [1], "keywords": {"en": [], "zh": []}}]}
    html = render_page("abc", plan, {"shots": {}}, {})
    assert html.index('data-shot-box="0"') < html.index('data-shot-box="1"') < html.index('data-shot-box="2"')
    assert html.count('class="z-badge group"') == 3 and ">kardus</span>" in html
    assert "0/2 kelompok" in html  # metric per grup di header tetap ada


def test_faktacuil_brief_shows_source_frame_card():
    from faktacuil.brief.page import render_page
    shots = [{"index": 0, "start_s": 0.0, "end_s": 1.0, "frames": [{"file": "plan/ref_01_0.jpg", "t": 0.42},
                                                                {"file": "plan/ref_01_1.jpg", "t": 0.77}]}]
    html = render_page("abc", {**PLAN, "narration_mode": "faktacuil", "source_shots": shots}, {"shots": {}}, {})
    assert 'id="source-frames"' not in html and "Frame referensi source" not in html  # pindah ke kartu tiap shot
    assert '/files/plan/ref_01_0.jpg' in html and "openLightbox(this.dataset.src)" in html and ">0.4s<" in html
    assert "<figure" in html and "<figcaption" in html  # caption detik di bawah gambar, bukan nyamping
    empty = render_page("abc", {**PLAN, "narration_mode": "faktacuil", "source_shots": []}, {"shots": {}}, {})
    assert "--from plan" in empty
    assert 'id="source-frames"' not in render_page("abc", PLAN, {"shots": {}}, {})  # plan lama


def test_speed_select_enabled_for_video_and_disabled_for_photo(server):
    paths, base = server
    write_json_atomic(paths.links_json, {"shots": {"0": {"file": "manual/shot_1.mp4"},
                                                   "1": {"file": "manual/shot_2.jpg"}}})
    html = httpx.get(base + "/").text
    assert re.search(r'<select data-speed="0"(?![^>]*\bdisabled\b)', html)
    assert re.search(r'<select data-speed="1"[^>]*\bdisabled\b', html)
    assert "syncSpeedSelect" in html  # link diganti jadi video: select speed aktif lagi


def test_cloudflared_quick_tunnel_host_allowed(server):
    """cloudflared quick tunnel (*.trycloudflare.com) boleh, domain mirip tetap ditolak."""
    paths, base = server
    host = {"Host": "calm-lake-1234.trycloudflare.com"}
    assert httpx.get(base + "/api/state", headers=host).status_code == 200
    post = {"Host": "calm-lake-1234.trycloudflare.com", "Origin": "https://calm-lake-1234.trycloudflare.com"}
    assert httpx.post(base + "/api/links", json={"groups": {}}, headers=post).status_code == 200
    assert httpx.get(base + "/api/state", headers={"Host": "trycloudflare.com.evil.example"}).status_code == 403
