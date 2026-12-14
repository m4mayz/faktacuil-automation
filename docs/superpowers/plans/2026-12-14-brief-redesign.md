# Brief Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rombak tampilan halaman brief klip supaya video source selalu kelihatan di HP (mini player sticky + PiP) dan halaman enak dipakai di HP maupun desktop.

**Architecture:** Tetap satu file `faktacuil/brief/page.py` (f-string Python: `_CSS`, `_JS`, helper markup, `render_page`). Satu elemen `<video id="source-video">` dibungkus `#player`; CSS yang mindahin posisinya (kolom kiri sticky di desktop, fixed mini/besar/sembunyi di HP). API server, `links.json`, dan prefetch nggak berubah.

**Tech Stack:** Python 3 f-string HTML, CSS (container query, `dvh`, `env(safe-area-inset-*)`), vanilla JS, pytest + httpx, Playwright MCP buat screenshot.

**Spec:** `docs/superpowers/specs/2026-12-14-brief-redesign-design.md`

## Global Constraints

- `render_page(run_id, plan, links, status, source=None, voice=None, prefetch=None, sfx_names=None, previews=None, *, bgm_names=None, bgm_choice=None)` nggak berubah; `server.py` nggak disentuh.
- Hook yang dites tetap: atribut `data-shot`, `data-shot-box`, `data-status`, `data-time-start`, `data-time-end`, `data-speed`, `data-mute`, `data-volume`, `data-preview`, `data-preview-btn`, `data-sfx-at`, `data-shot-badge`, `data-prefetch-url`, `data-state-badge`, `data-token-badge`, `data-clip-tools`; id `source-video`, `voice`, `progress`, `source-frames`, `brief-bgm`, `bgm-preview`, `msg`, `toast`, `lightbox`, `count-*`; radio `sfx-N`, `transition-sfx`; fungsi JS `playBeat`, `togglePreview`, `syncSpeedSelect`, `setPrefetchUrls`, `renderPrefetch`, `openLightbox`.
- String yang dites persis: `class="time-seek-pill" disabled`, `class="z-badge group"` (3 kali untuk 3 shot), `class="refs"`, `.source-frames figure` (di CSS), `0/2 kelompok`, `Preview BGM`, `btn.getAttribute('aria-expanded') !== 'true'`, `links_done`. Urutan atribut `data-shot="N" value=`, `data-time-start="N" value=`, `<select data-speed=`, `<input type="checkbox" data-mute=`.
- CSS nggak boleh nyebut `time-seek-pill` (test ngitung split-nya) dan nggak boleh ada string `<video` di CSS/JS (test halaman tanpa source).
- Tema gelap tetap (`color-scheme: dark`): tool review video, footage dibaca di permukaan gelap. Font system stack, tanpa Google Fonts.
- Target browser: Chrome Android, Safari iOS lewat ngrok https, Chrome/Edge desktop. Tap target ≥ 44px di `pointer: coarse`.
- Komentar kode bahasa Indonesia santai, satu baris.

## Review Focus

- Pindah-pindah mode player pas video lagi diputer: video nggak boleh restart atau pause sendiri (satu elemen, cuma CSS yang berubah).
- Keyboard HP muncul pas ngetik detik Mulai/Selesai: player, dock, dan strip shot minggir, terus balik lagi setelah blur.
- Reload habis Simpan/upload/pipeline selesai: posisi scroll, detik video, filter aktif, dan `<details>` yang kebuka balik lagi; video tetap pause.
- Lebar 360px: tombol Paste/Upload/Clear muat satu baris, chip keyword dan pill SFX nge-wrap, nggak ada scroll samping.
- Format lama `links.groups` tetap ke-render (hitungan kelompok, value input).

---

### Task 1: Markup baru + test

**Files:**
- Modify: `faktacuil/brief/page.py` (helper markup + `render_page`)
- Modify: `tests/test_brief_server.py:314` (`openLightbox(this.src)` → `openLightbox(this.dataset.src)`, frame jadi tombol biar bisa dibuka pakai keyboard)
- Create: `tests/test_brief_page.py`

**Interfaces:**
- Produces: `_shot_state(entry, state) -> tuple[str, str, str]` (css, label, message) dipakai `_shot_row` dan hitungan `count-issue`; `_settings_summary(links, plan, bgm_names, bgm_choice) -> str`; markup `#player[data-mode]`, `#player-pip[hidden]`, `#player-size`, `#player-hide`, `#player-tab`, `.shot-chip#timeline-chip-N`, `.filter-btn[data-filter]`, `<details class="settings" id="settings">`, `<details class="sfx">` + `[data-sfx-summary=N]`, `<dialog id="lightbox">`.

- [ ] **Step 1: Tulis test merah** di `tests/test_brief_page.py`:
  - `test_source_player_is_one_inline_video_with_mode_controls`: `html.count("<video") == 1`, `<video ... id="source-video" ... playsinline`, `id="player"` + `data-mode="mini"`, `id="player-pip"` punya `hidden`, JS ada `setPlayerMode` dan `requestPictureInPicture`.
  - `test_no_source_means_no_player`: tanpa `source` → nggak ada `id="player"` dan `<video`.
  - `test_issue_count_is_computed_from_shot_status`: status error + ok-dengan-message → `id="count-issue">2<`, `count-missing">1<`, `count-filled">2<`.
  - `test_header_shows_compact_progress_without_old_dashboard`: `1/3 shot`, `1/2 kelompok`; `zentra`, `Kesiapan Klip`, `striped`, `fonts.googleapis.com` nggak ada.
  - `test_video_settings_are_collapsed_with_summary`: summary `<details class="settings" id="settings">` berisi `BGM: Default`, `Transisi: Klik aja`, `1 shot source`; urutan `id="settings"` < `id="brief-bgm"` < `data-shot-box="0"`.
  - `test_clip_tools_wait_for_a_link`: `data-clip-tools="0"` punya `hidden`, `data-clip-tools="1"` (ada link) nggak.
  - `test_sfx_collapses_to_summary`: `<details class="sfx"` dan `data-sfx-summary="0">punch gaming · 0.8s<`.
  - `test_reload_keeps_player_and_scroll_state`: ada `reloadKeepingState` + `sessionStorage`, `html.count("location.reload()") == 1`.
  - `test_lightbox_is_a_dialog`: `<dialog id="lightbox"`.
- [ ] **Step 2:** `uv run pytest tests/test_brief_page.py -q` → FAIL.
- [ ] **Step 3:** Tulis ulang helper markup dan `render_page` sesuai urutan kartu di spec (baris atas → naskah → frame + keyword → input link + Paste/Upload/Clear → clip tools yang `hidden` tanpa link → SFX `<details>`), header ringkas, strip shot, filter, `<details class="settings">`, dock HP, player.
- [ ] **Step 4:** `uv run pytest tests/test_brief_page.py tests/test_brief_server.py tests/test_brief_sfx.py tests/test_brief_prefetch.py -q` → PASS.
- [ ] **Step 5:** Commit `feat(brief): rebuild brief markup around sticky source player`.

### Task 2: CSS baru

**Files:** Modify `faktacuil/brief/page.py` (`_CSS`)

- [ ] **Step 1:** Ganti `_CSS` total: token graphite gelap (`--bg #0e0f11`, `--s1 #16171a`, `--s2 #1d1e22`, `--s3 #25272c`, teks `#ececee/#a9abb1/#8e9198`, accent `#6aa6ff`, ok `#6cc48f`, warn `#e3b341`, err `#ff7a6e`), grid 4px, radius 8/12, `:focus-visible` 2px accent.
- [ ] **Step 2:** Layout 3 state: < 1024px satu kolom + player fixed (mini 108px kanan bawah di atas dock, besar 55dvh pita bawah, sembunyi jadi tab), ≥ 1024px dua kolom dengan player sticky kiri. Kartu shot pakai container query: ≥ 720px dua kolom (naskah/frame kiri, link/tools kanan).
- [ ] **Step 3:** `body.typing` nyembunyiin player, tab, dock, dan strip shot.
- [ ] **Step 4:** Jalankan semua test brief → PASS. Commit `style(brief): dark editing-desk theme for brief page`.

### Task 3: JS player, filter, restore

**Files:** Modify `faktacuil/brief/page.py` (`_JS`)

- [ ] **Step 1:** `setPlayerMode(mode)` (mini/big/hidden, simpan di `localStorage` key `brief-player-mode`), `controls` cuma nyala di desktop atau mode besar, tap video di mini = play/pause, tombol PiP muncul kalau `document.pictureInPictureEnabled`.
- [ ] **Step 2:** `focusin`/`focusout` di input/select → toggle `body.typing` (delay 150ms pas blur biar nggak kedip pindah field).
- [ ] **Step 3:** `reloadKeepingState()` nyimpan `{t, scroll, filter, open}` ke `sessionStorage` key `brief-restore`, terus reload; dipakai `save()`, `uploadShot()`, `pollProgress()`. Pas load: balikin scroll, filter, `<details>` yang kebuka, dan `currentTime` video (tetap pause).
- [ ] **Step 4:** `filterShots(mode, btn)` pakai `.filter-btn` + `aria-pressed`, shot pakai `hidden`, chip yang kesaring di-dim. `updateLiveCounts()` update header (`stats-shots`, `stats-groups`), hitungan filter, chip, dan `hidden` clip tools. Chip aktif ngikutin shot yang lagi di tengah layar (IntersectionObserver). `scrollToShot` cuma fokus input di `pointer: fine`.
- [ ] **Step 5:** Ringkasan SFX diupdate pas radio/detik berubah; lightbox pakai `showModal()`.
- [ ] **Step 6:** Test brief → PASS. Commit `feat(brief): mini player modes, typing mode, state restore`.

### Task 4: Verifikasi + docs

- [ ] **Step 1:** `uv run pytest -q` (semua; `test_next_slot_prints_wib_time` memang gagal dari upstream), `uvx ruff check --select F,I faktacuil/brief/page.py tests/test_brief_page.py`.
- [ ] **Step 2:** Screenshot 360, 390, 1440 dari server preview `127.0.0.1:3199`; klik semua kontrol (filter, chip, Paste/Clear, Preview, speed, mute, SFX, BGM, transisi, mode player, PiP, lightbox, Simpan), cek console.
- [ ] **Step 3:** Update `docs/HANDOFF.md` + `docs/DECISIONS.md` (D-083), `graphify update .`, commit `docs: record brief redesign (D-083)`.
