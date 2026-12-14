# CTA emoji pakai animasi like YouTube: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CTA format `emoji`/`emoji_question` pakai Lottie like YouTube (gstatic) buat tombol like dan stiker, dengan fallback ke tampilan lama.

**Architecture:** Step timeline download Lottie YouTube ke `cache/yt-like/`, copy ke `runs/<id>/emoji/`, tulis `ctaScene.likeSrc`. Remotion baca file itu dan ngatur frame Lottie manual pakai `<Freeze>`.

**Tech Stack:** Python 3 + httpx + pytest; Remotion 4.0.538 + `@remotion/lottie`; test SSR `.cjs` + esbuild.

**Spec:** `docs/superpowers/specs/2026-12-14-youtube-like-cta-design.md`

## Global Constraints

- URL: `https://www.gstatic.com/youtube/img/lottie/custom_animated_like_icon/<file>`; nama file persis tabel di spec, 17 emoji, 🏒 nggak ada.
- Cache `cache/yt-like/` (sudah di-gitignore lewat `cache/`). File YouTube nggak pernah di-commit.
- Hiasan: gagal download/Lottie rusak/emoji di luar tabel → tanpa `likeSrc`, log 1 baris, run jalan terus.
- Frame Lottie: `fr / 30` frame Lottie per frame basis 30fps; tombol main f0 → f119, stiker f4 → ditahan di f24.
- Tampilan lama (hati + Noto) tetap persis sama kalau `likeSrc` nggak ada.
- Komentar kode bahasa Indonesia santai, 1 baris.

## Review Focus

- `likeSrc` ada tapi file gagal dimuat di render → CTA harus tetap tampil pakai hati + Noto/emoji statis (test: `useLottieJson` balikin null → markup lama).
- Render 60fps: frame Lottie harus sama kayak 30fps di detik yang sama (test helper frame pakai `t` basis 30fps pecahan).
- Emoji dengan `️` (✈️) harus tetap ketemu di tabel (test di Task 1).
- Cache lama yang isinya HTML/rusak dibuang dan di-download ulang (pakai ulang pola `_valid_lottie`).
- Klik like di akhir scene (`clickAt` dekat `durationInFrames`) → stiker nggak muncul dengan panjang negatif (sudah dijaga `stickerLen > 0`, test tetap).

---

### Task 1: Download Lottie YouTube + `likeSrc` di timeline

**Files:**
- Modify: `faktacuil/emoji.py` (tabel + `prepare_cta_like`)
- Modify: `faktacuil/pipeline.py` (`Deps.cta_like`, panggil di step timeline)
- Modify: `faktacuil/steps/timeline.py` (`cta_like_src` → `scene["likeSrc"]`)
- Test: `tests/test_cta_emoji.py`, `tests/test_faktacuil_timeline.py`

**Interfaces:**
- Produces: `YT_LIKE_LOTTIE: dict[str, str]` (emoji tanpa `️` → nama file), `YT_LIKE_DIR = PROJECT_ROOT / "cache" / "yt-like"`, `prepare_cta_like(run_root: Path, cta_scene: dict | None, *, client: httpx.Client, like_dir: Path, log, sleep=time.sleep) -> str | None` (balikin `"emoji/<file>"`), `build_timeline(..., cta_like_src: str | None = None)`, `run_timeline(..., cta_like_src=None)`, `Deps.cta_like`.

- [ ] **Step 1: Test merah**
  - `test_yt_like_table_covers_like_emoji_except_hockey`: `set(YT_LIKE_LOTTIE) == {e.replace("️", "") for e in YT_LIKE_EMOJI} - {"🏒"}`.
  - `test_prepare_cta_like_copies_youtube_lottie` (param `emoji`/`emoji_question`): 🏀 → request path `/youtube/img/lottie/custom_animated_like_icon/animated_like_basketball_dark_v2.json`, return `"emoji/animated_like_basketball_dark_v2.json"`, file ada di run.
  - `test_prepare_cta_like_handles_variation_selector`: `"✈️"` → file travel.
  - `test_prepare_cta_like_skips_without_request`: 🏒, format `lucky`, scene None → None dan nggak ada request.
  - `test_prepare_cta_like_invalid_or_offline_returns_none`: HTML → None + log; `httpx.ConnectError` → None + log, nggak raise.
  - Timeline: `timeline(script=v2("emoji"), cta_like_src="emoji/x.json")["ctaScene"]["likeSrc"] == "emoji/x.json"`; tanpa → key nggak ada; format `lucky` + `cta_like_src` → nggak ada `likeSrc`.
- [ ] **Step 2:** `uv run pytest tests/test_cta_emoji.py tests/test_faktacuil_timeline.py -q` → gagal import/assert.
- [ ] **Step 3: Implement.** Refactor `_fetch_lottie` jadi nerima `url` + `dest` (Noto tetap lewat wrapper yang sama), `prepare_cta_like` pakai itu. Pipeline: `cta_like` dibungkus try/except kayak `cta_emoji`. Timeline: `likeSrc` cuma buat `FAKTACUIL_EMOJI_FORMATS`.
- [ ] **Step 4:** test di Step 2 hijau, plus `uv run pytest tests/test_pipeline*.py -q`.
- [ ] **Step 5:** commit `feat(cta): fetch youtube like lottie for emoji cta`.

### Task 2: Remotion tombol like + stiker YouTube

**Files:**
- Create: `remotion/src/ytLike.ts` (helper frame murni)
- Modify: `remotion/src/types.ts` (`likeSrc?: string` di `FaktaCuilSceneData`)
- Modify: `remotion/src/FaktaCuilLike.tsx` (`MobileLike` prop `lottie?: LottieAnimationData`)
- Modify: `remotion/src/FaktaCuilCta.tsx` (stiker YouTube + lingkaran gelap + drop shadow)
- Test: `remotion/tests/faktacuil-cta-ytlike.cjs`, `tests/test_cta_ytlike_remotion.py`

**Interfaces:**
- Consumes: `ctaScene.likeSrc` dari Task 1.
- Produces: `likeButtonFrame(t: number, fr: number, totalFrames: number): number` (t < 0 → 0; else `min(t * fr / 30, totalFrames - 1)`), `likeStickerFrame(t: number, fr: number): number` (`min(24, 4 + max(0, t) * fr / 30)`), konstanta `STICKER_HOLD_FRAME = 24`, `STICKER_START_FRAME = 4`.

- [ ] **Step 1: Test merah** di `faktacuil-cta-ytlike.cjs` (mock `@remotion/lottie` → div `data-lottie`, `./Emojis` → `useLottieJson(src)` balikin `{fr: 60, op: 120, layers: []}` kalau src ada, `remotion.Freeze` → div `data-freeze={frame}` + children):
  - helper: `likeButtonFrame(-3, 60, 120) === 0`, `likeButtonFrame(10, 60, 120) === 20`, `likeButtonFrame(100, 60, 120) === 119`, `likeStickerFrame(0, 60) === 4`, `likeStickerFrame(5, 60) === 14`, `likeStickerFrame(50, 60) === 24`, `likeButtonFrame(2.5, 60, 120) === 5` (pecahan 60fps).
  - `emoji` + `likeSrc`, frame 5 (sebelum tap): `data-cta-like-icon="youtube"` dengan `data-freeze="0"`, nggak ada `data-cta-heart`.
  - frame 15 (tap di 10): `data-freeze="10"` di tombol, nggak ada `data-cta-burst`, ada `data-cta-plus-one`, stiker `data-cta-emoji="youtube"` dengan `data-freeze="14"` dan `data-cta-emoji-backdrop`.
  - frame 100: stiker `data-freeze="24"`.
  - `emoji` tanpa `likeSrc` → markup sama kayak sebelumnya (`data-cta-heart`, nggak ada `youtube`).
- [ ] **Step 2:** `uv run pytest tests/test_cta_ytlike_remotion.py -q` → gagal.
- [ ] **Step 3: Implement.** Lottie di dalam `<Freeze frame={n}>` dengan `playbackRate` 1. Ukuran kotak Lottie: tombol ±2,4× ikon hati, stiker kira-kira biar ikon setara emoji 440px; lingkaran stiker pakai warna dan border yang sama kayak tombol like.
- [ ] **Step 4:** test hijau + `uv run pytest tests/test_faktacuil_scene.py -q` + `cd remotion && npx tsc --noEmit -p .`.
- [ ] **Step 5:** commit `feat(remotion): play youtube like lottie on emoji cta`.

### Task 3: Verifikasi render + dokumen

**Files:**
- Modify: `docs/DECISIONS.md` (D-085), `docs/HANDOFF.md`, `.agents/skills/bikin-faktacuil/SKILL.md` (bagian CTA emoji)

- [ ] **Step 1:** Render frame CTA (`npx remotion render --frames`) timeline sintetis: klip terang + gelap dari `source.mp4` run `dUGWsSRQ3SQ`, `ctaScene` emoji 🐱 dan 🏀 dengan `likeSrc`, di 30fps dan 60fps. Cek contact sheet: ikon kelihatan di atas footage terang, nggak kepotong, timing tap pas.
- [ ] **Step 2:** Atur ukuran/bayangan kalau perlu, ulang Step 1.
- [ ] **Step 3:** Docs: D-085, HANDOFF, SKILL.md.
- [ ] **Step 4:** `uv run pytest -q`, `uvx ruff check --select F,I` file yang berubah, `npx tsc --noEmit -p .`, `graphify update .`.
- [ ] **Step 5:** commit `docs: record youtube like cta (D-085)`.
