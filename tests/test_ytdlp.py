from types import SimpleNamespace

import pytest

from faktacuil.errors import PipelineError
from faktacuil.ytdlp import run_ytdlp, youtube_url, ytdlp_command


def test_ytdlp_command_without_cookies_or_sections(tmp_path):
    import inspect

    cmd = ytdlp_command("https://www.tiktok.com/@a/video/1", tmp_path / "x.mp4")
    assert cmd[1:3] == ["-m", "yt_dlp"]
    assert cmd[-1] == "https://www.tiktok.com/@a/video/1"
    assert cmd[cmd.index("-o") + 1] == str(tmp_path / "x.mp4")
    assert "--cookies" not in cmd and "--download-sections" not in cmd
    assert list(inspect.signature(ytdlp_command).parameters) == ["url", "dest"]  # cookie/section cuma buat Playwright, udah dicabut
    assert youtube_url("i2xag_1OJfM") == "https://www.youtube.com/watch?v=i2xag_1OJfM"


@pytest.mark.parametrize("sizes", [
    [(540, 960, "mp4"), (720, 1280, "mp4"), (1080, 1920, "mp4")],
    [(1920, 1080, "mp4"), (3840, 2160, "webm")],
])
def test_ytdlp_picks_highest_resolution(tmp_path, sizes):
    import yt_dlp

    opts = yt_dlp.parse_options(ytdlp_command("https://a.test/v", tmp_path / "x.mp4")[3:]).ydl_opts
    formats = [{"format_id": "audio", "url": "https://a.test/a", "ext": "m4a", "vcodec": "none", "acodec": "aac"}]
    formats += [{"format_id": f"{w}x{h}", "url": "https://a.test/v", "ext": ext, "width": w, "height": h,
                 "vcodec": "vp9", "acodec": "none"} for w, h, ext in sizes]
    with yt_dlp.YoutubeDL({**opts, "quiet": True}) as ydl:
        info = ydl.process_ie_result({"id": "v", "title": "v", "extractor": "t", "extractor_key": "T",
                                      "webpage_url": "https://a.test/v", "formats": formats}, download=False)
    assert (info["width"], info["height"]) == sizes[-1][:2]
    assert [f["format_id"] for f in info["requested_formats"]][1] == "audio"


def test_ytdlp_picks_highest_bitrate_at_same_resolution(tmp_path):
    import yt_dlp

    opts = yt_dlp.parse_options(ytdlp_command("https://a.test/v", tmp_path / "x.mp4")[3:]).ydl_opts
    formats = [{"format_id": codec, "url": "https://a.test/v", "ext": "mp4", "width": 576, "height": 1024,
                "vcodec": codec, "acodec": "aac", "tbr": tbr} for codec, tbr in (("h264", 2276), ("h265", 1037))]
    with yt_dlp.YoutubeDL({**opts, "quiet": True}) as ydl:
        info = ydl.process_ie_result({"id": "v", "title": "v", "extractor": "t", "extractor_key": "T",
                                      "webpage_url": "https://a.test/v", "formats": formats}, download=False)
    assert info["format_id"] == "h264"


def test_run_ytdlp_skips_existing_file(tmp_path, monkeypatch):
    dest = tmp_path / "s.mp4"
    dest.write_bytes(b"ada")
    monkeypatch.setattr("faktacuil.ytdlp.subprocess.run", lambda *a, **k: pytest.fail("nggak boleh download ulang"))
    assert run_ytdlp("u", dest) == dest


def test_run_ytdlp_failure_cleans_tmp(tmp_path, monkeypatch):
    def fake_run(cmd, **kwargs):
        (tmp_path / "z.tmp.mp4").write_bytes(b"setengah")
        return SimpleNamespace(returncode=1, stderr="ERROR: Unsupported URL", stdout="")

    monkeypatch.setattr("faktacuil.ytdlp.subprocess.run", fake_run)
    with pytest.raises(PipelineError, match="Unsupported URL"):
        run_ytdlp("u", tmp_path / "z.mp4")
    assert list(tmp_path.iterdir()) == []


def test_run_ytdlp_timeout_cleans_partial_files(tmp_path, monkeypatch):
    import subprocess

    def fake_run(cmd, **kwargs):
        assert kwargs["timeout"] == 5
        (tmp_path / "z.tmp.mp4.part").write_bytes(b"x")
        (tmp_path / "z.tmp.f137.mp4").write_bytes(b"x")
        raise subprocess.TimeoutExpired(cmd, 5)

    monkeypatch.setattr("faktacuil.ytdlp.subprocess.run", fake_run)
    with pytest.raises(PipelineError, match="timeout"):
        run_ytdlp("u", tmp_path / "z.mp4", timeout_s=5)
    assert list(tmp_path.iterdir()) == []
