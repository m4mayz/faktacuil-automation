# Transisi Habis Hook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** SFX transisi cuma bunyi habis hook dan pas kelompok shot ganti, plus 1 transisi `@remotion/transitions` (acak per video) di cut habis hook.

**Architecture:** Python (`build_timeline`) nentuin cut mana yang bunyi dan nulis `hookTransition` ke `timeline.json`. Remotion render 2 shot di batas hook di dalam `<TransitionSeries>` lokal yang berpusat di cut, jadi timing shot lain dan suara nggak geser.

**Tech Stack:** Python 3 + pytest, Remotion 4.0.538 + `@remotion/transitions` 4.0.538, test `.cjs` via esbuild + node (dipanggil dari pytest).

**Spec:** `docs/superpowers/specs/2026-12-14-hook-transition-design.md`

## Global Constraints

- Kandidat transisi persis: `blurSlide`, `crossZoom`, `pushCut`. Diundi `random.Random(<video id>)`.
- Durasi transisi 12 frame (satuan 30fps), shot lama +6, shot baru mulai 6 frame sebelum cut.
- Hook = beat 0. Kelompok = id dari `faktacuil.steps.plan.group_of` (subject dibawa ke beat berikutnya, CTA = `cta`).
- SFX di momen yang tersisa tetap ngikutin `transition_sfx` (`click_random` / `click` / `none`).
- Hiasan nggak boleh bikin run gagal: data kurang = dilewat + log.
- HTML-in-canvas nggak support → `pushCut`.
- Komentar kode bahasa Indonesia santai, 1 baris.

## Review Focus

- Shot hook atau shot habis hook lebih pendek dari 12 frame → transisi dilewat (TransitionSeries nolak durasi transisi > durasi sequence).
- Shot habis hook masih lanjutan klip yang sama → nggak ada transisi dan nggak ada SFX.
- `clips.json` lama tanpa `beat` → nggak ada `hookTransition`, timeline tetap jadi.
- Render 60fps → `hookTransition.from`/`durationInFrames` ikut dikali 2.
- Browser render tanpa HTML-in-canvas → `blurSlide`/`crossZoom` jatuh ke `pushCut`.

---

### Task 1: Kelompok per beat

**Files:**
- Modify: `faktacuil/steps/plan.py`
- Test: `tests/test_faktacuil_plan.py`

**Interfaces:**
- Produces: `beat_groups(script: dict) -> list[str]` (id kelompok per index beat, sama kayak `shot["group"]` hasil `run_plan`).

- [ ] **Step 1: Test merah** `test_beat_groups_match_plan_groups`: script fixture dengan subject `["kucing", "", "kardus", "kardus", ...]` + 1 beat CTA → `beat_groups(script)` sama dengan `[shot["group"] for shot in plan["shots"]]` per beat; beat kosong ikut subject sebelumnya; beat CTA = `"cta"`.
- [ ] **Step 2:** `uv run pytest tests/test_faktacuil_plan.py -k beat_groups` → FAIL (ImportError).
- [ ] **Step 3:** Implement `beat_groups` pakai `beat_subjects`, `cta_indices`, `group_of`; `run_plan` tetap pakai jalur lamanya.
- [ ] **Step 4:** Test lolos.

### Task 2: Timeline — cut yang bunyi + `hookTransition`

**Files:**
- Modify: `faktacuil/steps/timeline.py`
- Test: `tests/test_faktacuil_timeline.py`

**Interfaces:**
- Consumes: `beat_groups` (Task 1).
- Produces: `HOOK_TRANSITIONS = ("blurSlide", "crossZoom", "pushCut")`, `HOOK_TRANSITION_FRAMES = 12`; `build_timeline(..., seed: str = "")` nulis `data["hookTransition"] = {"type", "from", "durationInFrames"}` atau nggak ada key-nya; `run_timeline` ngasih `seed=paths.root.name`.

- [ ] **Step 1: Test merah** (script fixture dengan subject berkelompok, mis. beat 0–1 `kucing`, 2–3 `kardus`, 4+ `kucing`):
  - `test_transition_sfx_only_after_hook_and_on_group_change`: frame `cut.mp3` = `{from shot1, from shot2, from shot4} - SFX_LEAD_FRAMES` (shot1 = habis hook walau kelompok sama; shot3 senyap).
  - `test_hook_transition_is_seeded_and_centered_on_hook_cut`: `type in HOOK_TRANSITIONS`, `from == shots[1]["from"]`, `durationInFrames == 12`; seed sama → type sama; ada seed yang hasilnya beda.
  - `test_no_hook_transition_when_hook_cut_continues_same_clip` (shot 0 & 1 `page_url` sama + `source_s` nyambung): nggak ada key `hookTransition` dan cut shot1 nggak bunyi.
  - `test_no_hook_transition_for_short_shots_or_clips_without_beat`: shot 0 < 12 frame → nggak ada; clip tanpa `beat` → nggak ada, timeline tetap jadi.
  - `test_hook_transition_scales_to_60fps`: `scale_frames(tl, 60)["hookTransition"]` = `from*2`, `24`.
  - Test lama `test_transition_sfx_modes` tetap lolos (fixture tanpa subject = tiap beat kelompok sendiri).
- [ ] **Step 2:** Jalanin test di atas → FAIL.
- [ ] **Step 3:** Implement. `_sound` nerima set frame cut yang boleh bunyi (ganti `same_clip`); tanpa naskah semua cut asli bunyi kayak dulu. `hookTransition` cuma kalau cut habis hook bukan lanjutan klip dan dua shot-nya ≥ 12 frame; kalau dilewat, log alasannya.
- [ ] **Step 4:** `uv run pytest tests/test_faktacuil_timeline.py tests/test_timeline.py` → PASS.
- [ ] **Step 5:** Commit `feat(timeline): sound transitions only after hook and on group change`.

### Task 3: Remotion — render transisi habis hook

**Files:**
- Modify: `remotion/src/types.ts`, `remotion/src/ShortVideo.tsx`
- Create: `remotion/src/hookTransition.ts` (logic murni), `remotion/src/HookTransitionShots.tsx`
- Test: `remotion/tests/hook-transition.cjs`, `tests/test_hook_transition_remotion.py` (jalanin `.cjs`, pola `test_faktacuil_scene.py`)

**Interfaces:**
- Consumes: `timeline.json` `hookTransition` (Task 2).
- Produces: `type HookTransition = {type: 'blurSlide' | 'crossZoom' | 'pushCut'; from: number; durationInFrames: number}`; `TimelineProps.hookTransition?: HookTransition | null`; `hookPair(shots: Shot[], t: HookTransition | null | undefined): {prev: number; next: number} | null`; `presentationName(type, htmlInCanvas: boolean): HookTransition['type']`.

- [ ] **Step 1: Test merah** `hook-transition.cjs`: `hookPair` balikin index shot yang `from === t.from` dan sebelumnya; `null` kalau nggak ketemu / index 0 / `t` null; `presentationName('crossZoom', false) === 'pushCut'`, `presentationName('blurSlide', true) === 'blurSlide'`, `presentationName('pushCut', false) === 'pushCut'`.
- [ ] **Step 2:** `uv run pytest tests/test_hook_transition_remotion.py` → FAIL.
- [ ] **Step 3:** Implement helper, lalu `HookTransitionShots` (`<Sequence from={prev.from}>` → `<TransitionSeries>`: prev `durasi + half`, `<TransitionSeries.Transition timing={linearTiming({durationInFrames})}>`, next `durasi + half`, `half = durationInFrames / 2`) dan `ShortVideo` yang skip 2 shot itu dari map biasa. `HtmlInCanvas.isSupported()` dari `remotion` buat fallback.
- [ ] **Step 4:** Test lolos + `cd remotion && npx tsc --noEmit -p .` bersih.
- [ ] **Step 5:** Commit `feat(remotion): render hook transition with @remotion/transitions`.

### Task 4: Brief, docs, verifikasi render

**Files:**
- Modify: `faktacuil/brief/page.py` (teks picker SFX transisi), `.agents/skills/bikin-faktacuil/SKILL.md` (baris visual + radio SFX transisi), `docs/DECISIONS.md` (D-084), `docs/HANDOFF.md`
- Test: `tests/test_brief_server.py` (kalau ada assert teks picker)

- [ ] **Step 1:** Teks picker: "Bunyi cuma pas habis hook dan pas pindah kelompok shot. Klik CTA dan SFX kustom per shot nggak ikut."
- [ ] **Step 2:** Verifikasi render: salin run `dUGWsSRQ3SQ` dari winrunner (tanpa `final.mp4`/`preview.mp4`) ke `out/verify-hook/`, bikin ulang timeline 3x dengan `type` dipaksa ke tiap kandidat, render frame `cut-8..cut+8` (`npx remotion render ... --frames`) dan lihat: transisi kelihatan, nggak ada frame hitam/kosong, shot lain nggak geser. Kalau `crossZoom`/`blurSlide` error di headless, catat dan pastiin fallback `pushCut` jalan.
- [ ] **Step 3:** `uv run pytest` penuh (catat yang gagal dari sebelumnya), `uvx ruff check --select F,I` file yang diubah, `graphify update .`.
- [ ] **Step 4:** Commit `docs: record hook transition and fewer transition sfx (D-084)`.
