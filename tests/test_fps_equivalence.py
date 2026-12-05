"""Still 30fps di frame f harus sama dengan still 60fps di frame 2f: timing animasi nggak berubah (D-076)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from faktacuil.steps.timeline import scale_frames
from faktacuil.store import write_json_atomic

ROOT = Path(__file__).resolve().parent.parent
CUT = 64  # cut palsu di awal shot 2: FaktaCuil nggak punya flashes, tapi jalurnya tetap dicek


def _fixture(run_id: str, public: Path, make_video, make_photo, *, box: bool) -> dict:
    data = json.loads((ROOT / "runs" / run_id / "timeline.json").read_text(encoding="utf-8"))
    data.update(audio="", bgm=None, sfx=[])
    for shot in data["shots"]:
        if not shot["src"]:
            continue
        src = make_video(540, 960, 6.0) if shot["kind"] == "video" else make_photo(1200, 800)
        dest = public / run_id / shot["src"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dest)
        shot["src"] = f"{run_id}/{shot['src']}"
    scene = data.get("ctaScene")
    if scene and scene.get("emojiSrc"):
        name = Path(scene["emojiSrc"]).name
        (public / run_id / "emoji").mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "assets" / "emoji" / name, public / run_id / "emoji" / name)
        scene["emojiSrc"] = f"{run_id}/emoji/{name}"
    if box:
        data["captionStyle"] = "faktacuil-box"
        for i, caption in enumerate(data["captions"]):
            caption["group"] = i // 3
    return data


def _frames(data: dict) -> list[int]:
    out = set(range(0, 8)) | set(range(CUT - 2, CUT + 3))
    for caption in data["captions"][:7]:
        out |= set(range(caption["from"], caption["from"] + 6))
    for overlay in data["overlays"]:
        out |= {overlay["from"] + d for d in (0, 1, 2, 3, 5, 8, 20)} | {overlay["from"] + overlay["durationInFrames"] - 3}
    scene = data.get("ctaScene")
    if scene:
        for cue in scene["cues"]:
            out |= set(range(cue["from"] - 2, cue["from"] + 15)) | {cue["from"] + 22, cue["from"] + 30}
        end = scene["from"] + scene["durationInFrames"]
        out |= {end - 8, end - 3, end - 1}
    return sorted(f for f in out if 0 <= f < data["durationInFrames"])


def _diff(a: Path, b: Path) -> tuple[float, float]:
    with Image.open(a) as x, Image.open(b) as y:
        d = np.abs(np.asarray(x.convert("RGB"), dtype=np.int16) - np.asarray(y.convert("RGB"), dtype=np.int16))
    return float(d.mean()), float((d.max(axis=2) > 48).mean())


@pytest.mark.render
def test_fps_equivalence(tmp_path, make_video, make_photo):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node nggak ada")
    public, out = tmp_path / "public", tmp_path / "out"
    jobs, checks = [], []
    for run_id, box in (("RrLB1MFgCbk", False), ("IeeRKhqFYzI", True)):
        base = _fixture(run_id, public, make_video, make_photo, box=box)
        base["flashes"] = [{"from": CUT, "durationInFrames": 2}]
        frames = _frames(base)
        jobs += [{"name": f"{run_id}30", "props": base, "frames": frames},
                 {"name": f"{run_id}60", "props": scale_frames(base, 60), "frames": [f * 2 for f in frames]}]
        checks += [(f"{run_id}30_{f}", f"{run_id}60_{f * 2}") for f in frames]
    # Efek diskrit (intro, cut) ditahan 1/30 detik: frame ganjil 60 = frame genap sebelumnya.
    bare = {**_fixture("RrLB1MFgCbk", public, make_video, make_photo, box=False), "captions": [], "overlays": []}
    bare.pop("ctaScene")
    bare["flashes"] = [{"from": CUT, "durationInFrames": 2}]
    odd = [f for f in list(range(0, 8)) + [CUT - 1, CUT, CUT + 1]]
    jobs.append({"name": "bare60", "props": scale_frames(bare, 60), "frames": sorted({g for f in odd for g in (2 * f, 2 * f + 1)})})
    checks += [(f"bare60_{2 * f}", f"bare60_{2 * f + 1}") for f in odd]
    spec = tmp_path / "jobs.json"
    write_json_atomic(spec, {"publicDir": str(public), "outDir": str(out), "jobs": jobs})
    result = subprocess.run([node, "tests/fps-stills.mjs", str(spec)], cwd=ROOT / "remotion", capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    assert result.returncode == 0, result.stderr[-3000:]
    bad = []
    for a, b in checks:
        mean, changed = _diff(out / f"{a}.png", out / f"{b}.png")
        if mean > 0.1 or changed > 0.0005:
            bad.append(f"{a} vs {b}: mean {mean:.2f}, changed {changed:.4f}")
    assert not bad, "\n".join(bad)
