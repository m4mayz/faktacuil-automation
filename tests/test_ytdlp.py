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
