"""Helper naskah murni, tanpa API atau perubahan file run."""
from __future__ import annotations

import math


def validate_video_speed(video_speed: float) -> None:
    if not math.isfinite(video_speed) or video_speed <= 0:
        raise ValueError('video_speed must be positive and finite.')


def cta_indices(script) -> list[int]:
    """Index beat blok CTA sesuai format cta_scene; script boleh dict atau Script."""
    from faktacuil.faktacuil import faktacuil_cta_indices

    beats = script["beats"] if isinstance(script, dict) else script.beats
    scene = script.get("cta_scene") if isinstance(script, dict) else script.cta_scene
    fmt = scene.get("format") if isinstance(scene, dict) else getattr(scene, "format", None)
    return faktacuil_cta_indices(beats, fmt)
