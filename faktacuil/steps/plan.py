"""Step plan (mode manual): daftar shot + kartu frame source + keyword buat brief (spec metode manual bagian 3)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from faktacuil.shots import beat_subjects, split_shots
from faktacuil.source_frames import source_shot_frames
from faktacuil.store import RunPaths, write_json_atomic
from faktacuil.text import beat_texts
from faktacuil.timing import beat_timings


def group_of(shot: dict) -> tuple[str, str]:
    """(id, label) kelompok konteks shot: CTA 1 grup, sisanya per subjek, atau per beat kalau subjeknya kosong."""
    if shot.get("cta"):
        return "cta", "CTA"
    subject = (shot["subject"] or "").strip()
    slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")
    if slug:
        return (f"subject-{slug}" if slug in ("hook", "cta") else slug), subject  # id "hook"/"cta" khusus grup itu
    return f"beat-{shot['beat'] + 1}", f"beat {shot['beat'] + 1}"


def beat_groups(script: dict) -> list[str]:
    """Id kelompok tiap beat, sama kayak `shot["group"]` hasil run_plan (dipakai timeline buat SFX transisi)."""
    from faktacuil.narration import cta_indices

    subjects = beat_subjects(script["beats"])
    ctas = set(cta_indices(script))
    return [group_of({"cta": i in ctas, "subject": "" if i in ctas else subjects[i], "beat": i})[0]
            for i in range(len(subjects))]


def _groups(shots: list[dict]) -> list[dict]:
    groups: dict[str, dict] = {}
    for shot in shots:
        gid, label = group_of(shot)
        shot["group"] = gid
        group = groups.setdefault(gid, {"id": gid, "label": label, "shots": [], "keywords": {"en": [], "zh": []}})
        group["shots"].append(shot["index"])
        for lang in ("en", "zh"):
            group["keywords"][lang] += [k for k in shot["keywords"][lang] if k not in group["keywords"][lang]]
    return list(groups.values())


def run_plan(
    paths: RunPaths,
    script: dict,
    tts: dict,
    source: dict,
    *,
    max_shot_s: float,
    download_source: Callable[[str, Path], Path],
    log: Callable[[str], None] = print,
) -> dict:
    beats = script["beats"]
    slots = split_shots(beat_timings(beat_texts(beats), tts["alignment"], tts["duration_s"]), beats, max_shot_s)
    subjects = beat_subjects(beats)
    from faktacuil.narration import cta_indices

    ctas = set(cta_indices(script))
    for i in ctas:
        subjects[i] = ""
    shots = []
    for slot in slots:
        beat = beats[slot.beat]
        shots.append({
            "index": slot.index, "beat": slot.beat, "start_s": slot.start_s, "end_s": slot.end_s, "media": slot.media,
            # hook_segment/countdown/source_rank/zh field lama, tetap ditulis biar bentuk shots_plan.json sama
            "text": beat["text"], "subject": subjects[slot.beat], "hook_segment": None,
            "ref_frames": [], "keywords": {"en": list(beat["queries"]), "zh": []},
            "countdown": None, "source_rank": None,
        })
        if slot.beat in ctas:
            shots[-1]['cta'] = True  # pill like FaktaBor di atas klip beneran: link diisi Akmal di brief
    # 1 kartu frame referensi dari shot source, bukan frame per shot
    source_shots = source_shot_frames(paths, source, download_source, log=log)
    groups = _groups(shots)
    data = {
        "narration_mode": "faktacuil",
        "hook_seconds": 0.0,
        "segments": [],
        "groups": groups,
        "shots": shots,
        "source_shots": source_shots,
        "cta_scene": script["cta_scene"],
    }
    write_json_atomic(paths.shots_plan_json, data)
    log(f"[plan] {len(shots)} shot, {len(data['groups'])} kelompok. Isi link: faktacuil brief {paths.root.name}")
    return data
