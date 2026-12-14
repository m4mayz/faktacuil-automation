import shutil
import subprocess
from pathlib import Path

import pytest


def test_youtube_like_cta_markup_runs_in_node():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node dibutuhkan untuk tes komponen Remotion")
    root = Path(__file__).resolve().parents[1] / "remotion"
    result = subprocess.run([node, "tests/faktacuil-cta-ytlike.cjs"], cwd=root, capture_output=True, text=True,
                            encoding="utf-8")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "faktacuil cta ytlike: OK" in result.stdout
