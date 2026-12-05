from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from faktacuil.ffmpeg import normalize_video, probe
from faktacuil.media import downscale_factor
from faktacuil.photo import normalize_photo
from tests.factories import stream_types


def test_normalize_video_downscales_trims_and_drops_audio(tmp_path, make_video):
    src = make_video(1440, 2560, 3.0)
    dest = tmp_path / "clips" / "shot_01.mp4"
    normalize_video(src, dest, start_s=0.5, duration_s=2.0, scale=downscale_factor(1440, 2560, 0.5))
    info = probe(dest, "clips")
    assert (info["width"], info["height"]) == (1080, 1920)
    assert abs(info["duration_s"] - 2.0) < 0.1
    assert stream_types(dest) == ["video"]
    assert sorted(p.name for p in dest.parent.iterdir()) == ["shot_01.mp4"]


def test_normalize_video_speed_compresses_output(tmp_path, make_video):
    dest = tmp_path / "shot_01.mp4"
    normalize_video(make_video(1080, 1920, 3.0), dest, start_s=0.5, duration_s=2.0, scale=1.0, speed=2.0)
    assert abs(probe(dest, "clips")["duration_s"] - 1.0) < 0.1


def test_normalize_photo_applies_exif_rotation(tmp_path):
    src = tmp_path / "rotated.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: putar 90 derajat searah jarum jam
    Image.new("RGB", (1200, 800), "red").save(src, exif=exif)
    dest = tmp_path / "shot_02.jpg"
    assert normalize_photo(src, dest, fg_min_ratio=0.5) == (800, 1200)
    with Image.open(dest) as img:
        assert img.size == (800, 1200)


def test_normalize_photo_only_downscales(tmp_path):
    big = tmp_path / "big.jpg"
    Image.new("RGB", (3000, 4500), "blue").save(big)
    assert normalize_photo(big, tmp_path / "a.jpg", fg_min_ratio=0.5) == (1382, 2074)
    small = tmp_path / "small.jpg"
    Image.new("RGB", (640, 480), "green").save(small)
    assert normalize_photo(small, tmp_path / "b.jpg", fg_min_ratio=0.5) == (640, 480)


def _audio_duration(path):
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def test_normalize_video_keeps_audio_with_atempo(tmp_path, make_video):
    dest = tmp_path / "shot_01.mp4"
    normalize_video(make_video(1080, 1920, 3.0), dest, start_s=0.5, duration_s=2.0, scale=1.0, speed=2.0, audio=True)
    assert sorted(stream_types(dest)) == ["audio", "video"]
    assert abs(_audio_duration(dest) - 1.0) < 0.1  # atempo: audio ikut dipadatkan kayak videonya


def test_normalize_video_audio_on_silent_source(tmp_path, cut_video):
    dest = tmp_path / "shot_01.mp4"
    normalize_video(cut_video, dest, start_s=0.0, duration_s=1.5, scale=1.0, audio=True)
    assert stream_types(dest) == ["video"]


def test_normalize_video_audio_on_silent_source_with_speed(tmp_path, cut_video):
    dest = tmp_path / "shot_01.mp4"
    normalize_video(cut_video, dest, start_s=0.0, duration_s=1.5, scale=1.0, speed=1.5, audio=True)
    assert stream_types(dest) == ["video"]


def test_normalize_video_passes_atempo_for_speed(tmp_path, make_video, monkeypatch):
    import faktacuil.ffmpeg as ff
    seen = []
    monkeypatch.setattr(ff, "_run", lambda args, step: seen.append(args))
    monkeypatch.setattr(ff.os, "replace", lambda a, b: None)
    ff.normalize_video(make_video(1080, 1920, 3.0), tmp_path / "s.mp4", start_s=0.0, duration_s=2.0, scale=1.0,
                       speed=2.0, audio=True)
    assert "atempo=2.000000" in seen[0] and "-an" not in seen[0]


def _video_stream(path):
    import json
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                          "-show_entries", "stream=r_frame_rate,nb_read_frames:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    stream = data["streams"][0]
    return stream["r_frame_rate"], int(stream["nb_read_frames"]), float(data["format"]["duration"])


def _fake_rife(calls):
    """Runner RIFE palsu: frame input diulang sampai jumlahnya pas target."""
    import shutil

    def run(in_dir, out_dir, target):
        frames = sorted(in_dir.glob("*.png"))
        calls.append((len(frames), target))
        out_dir.mkdir(parents=True, exist_ok=True)
        for i in range(target):
            shutil.copy(frames[min(len(frames) - 1, i * len(frames) // target)], out_dir / f"{i + 1:08d}.png")
    return run


def test_normalize_60_without_rife_falls_back(tmp_path, make_video):
    dest = tmp_path / "clips" / "shot_01.mp4"
    reason = normalize_video(make_video(320, 568, 3.0), dest, start_s=0.5, duration_s=2.0, scale=1.0, fps=60)
    rate, frames, duration = _video_stream(dest)
    assert rate == "60/1" and abs(frames - 120) <= 1 and abs(duration - 2.0) < 1 / 60 + 0.01
    assert "RIFE" in reason



@pytest.mark.parametrize(("rate", "speed", "duration_s"), [("30", 1.0, 2.0), ("30", 0.5, 1.0), ("30000/1001", 1.0, 2.0)],
                         ids=["30fps", "slowmo", "ntsc"])
def test_normalize_60_uses_rife_target_frames(tmp_path, make_video, rate, speed, duration_s):
    calls = []
    dest = tmp_path / "clips" / "shot_01.mp4"
    reason = normalize_video(make_video(320, 568, 3.0, rate=rate), dest, start_s=0.5, duration_s=duration_s, scale=1.0,
                             speed=speed, audio=True, fps=60, rife=_fake_rife(calls))
    assert reason is None
    target = round(duration_s / speed * 60)
    assert calls and calls[0][1] == target
    assert abs(calls[0][0] - duration_s * 30) <= 1
    got_rate, frames, _ = _video_stream(dest)
    assert got_rate == "60/1" and frames == target
    assert sorted(stream_types(dest)) == ["audio", "video"]
    assert abs(_audio_duration(dest) - duration_s / speed) < 0.1
    assert sorted(p.name for p in dest.parent.iterdir()) == ["shot_01.mp4"]


def test_normalize_60_rife_error_falls_back(tmp_path, make_video):
    def broken(in_dir, out_dir, target):
        raise RuntimeError("vulkan device lost")

    dest = tmp_path / "clips" / "shot_01.mp4"
    reason = normalize_video(make_video(320, 568, 3.0), dest, start_s=0.0, duration_s=2.0, scale=1.0, fps=60, rife=broken)
    assert "vulkan device lost" in reason
    assert _video_stream(dest)[0] == "60/1"
    assert sorted(p.name for p in dest.parent.iterdir()) == ["shot_01.mp4"]


def test_normalize_60_skips_rife_for_60fps_source(tmp_path, make_video):
    calls = []
    dest = tmp_path / "shot_01.mp4"
    reason = normalize_video(make_video(320, 568, 3.0, rate="60"), dest, start_s=0.0, duration_s=2.0, scale=1.0,
                             fps=60, rife=_fake_rife(calls))
    assert reason is None and calls == []
    assert _video_stream(dest)[:2] == ("60/1", 120)


def test_find_rife(tmp_path, monkeypatch):
    from faktacuil import rife
    monkeypatch.setattr(rife.shutil, "which", lambda name: None)
    binary = tmp_path / "rife-ncnn-vulkan.exe"
    binary.write_bytes(b"")
    assert rife.find_rife(str(binary)) is None  # folder model belum ada
    (tmp_path / "rife-v4.6").mkdir()
    assert rife.find_rife(str(binary)) == binary
    assert rife.find_rife(str(tmp_path)) == binary


@pytest.mark.render
def test_normalize_60_real_rife_smoke(tmp_path, make_video):
    from faktacuil.rife import find_rife, rife_runner
    binary = find_rife("")
    if binary is None:
        pytest.skip("rife-ncnn-vulkan belum dipasang")
    dest = tmp_path / "shot_01.mp4"
    reason = normalize_video(make_video(320, 568, 3.0), dest, start_s=0.0, duration_s=2.0, scale=1.0, speed=0.5,
                             fps=60, rife=rife_runner(binary))
    assert reason is None
    rate, frames, duration = _video_stream(dest)
    assert rate == "60/1" and frames == 240 and abs(duration - 4.0) < 1 / 60 + 0.01


def test_normalize_60_target_follows_extracted_frames(tmp_path, make_video):
    calls = []
    dest = tmp_path / "shot_01.mp4"
    # Window minta 3 detik, tapi video-nya cuma 2 detik: target ngikutin 60 frame yang ada, bukan 3 detik.
    reason = normalize_video(make_video(320, 568, 2.0), dest, start_s=0.0, duration_s=3.0, scale=1.0, fps=60,
                             rife=_fake_rife(calls))
    assert reason is None and calls[0][1] == 120
    assert _video_stream(dest)[1] == 120


def test_normalize_60_ffmpeg_error_in_rife_path_falls_back(tmp_path, make_video):
    def no_frames(in_dir, out_dir, target):
        out_dir.mkdir(parents=True, exist_ok=True)  # RIFE "sukses" tapi nggak nulis frame: susun ulang gagal

    dest = tmp_path / "clips" / "shot_01.mp4"
    reason = normalize_video(make_video(320, 568, 3.0), dest, start_s=0.0, duration_s=2.0, scale=1.0, fps=60,
                             rife=no_frames)
    assert reason and reason.startswith("RIFE gagal")
    assert _video_stream(dest)[0] == "60/1"
    assert sorted(p.name for p in dest.parent.iterdir()) == ["shot_01.mp4"]


def test_normalize_60_rife_keeps_colors(tmp_path, make_video):
    import subprocess

    def first_frame(path):
        out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(out, dtype=np.uint8).astype(int)

    src = make_video(320, 568, 3.0)
    plain, rife = tmp_path / "plain.mp4", tmp_path / "rife.mp4"
    normalize_video(src, plain, start_s=0.0, duration_s=2.0, scale=1.0)
    normalize_video(src, rife, start_s=0.0, duration_s=2.0, scale=1.0, fps=60, rife=_fake_rife([]))
    tags = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=color_space,color_transfer,color_primaries", "-of", "csv=p=0", str(rife)],
                          capture_output=True, text=True, check=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"
    assert np.abs(first_frame(plain) - first_frame(rife)).mean() < 2


def test_source_fps_takes_denser_rate_for_vfr(monkeypatch):
    import subprocess

    from faktacuil import ffmpeg

    out = '{"streams": [{"avg_frame_rate": "18/1", "r_frame_rate": "30/1"}]}'
    monkeypatch.setattr(ffmpeg.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, out, ""))
    assert ffmpeg._source_fps(Path("x.mp4")) == 30.0
