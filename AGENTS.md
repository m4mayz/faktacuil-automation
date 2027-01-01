# AGENTS.md — faktacuil-automation

Panduan buat AI agent (Claude Code, Codex, OpenCode, Antigravity, dan lainnya) yang bantu Akmal di repo ini. Baca sampai habis sebelum mulai kerja.

## Project ini apa

Pipeline YouTube Shorts. Input-nya video YouTube source, output-nya `runs/<id>/final.mp4`:

source → naskah (ditulis agent, direview Akmal) → suara ElevenLabs → klip → edit FaktaCuil → render Remotion.

Target kualitasnya setara source `i2xag_1OJfM`. Peta besarnya ada di `flow.svg`.

Peran agent di sini:

- **Operator:** jalanin CLI, berhenti di checkpoint yang butuh Akmal, ngecek hasilnya.
- **Developer:** benerin bug dan nambah fitur.

Naskah dan query klip ditulis **agent** ke `runs/<id>/script.json`. Untuk FaktaCuil, tulis ulang transkrip source tanpa fact-check eksternal atau disclaimer tambahan. Jalankan `faktacuil check-script` untuk cek format dan overlap. Kirim naskah final persis ke chat dan tunggu approval Akmal sebelum bikin suara atau buka brief upload audio. Approval angle bukan approval naskah. Nggak ada LLM eksternal di pipeline. Aturan lengkap ada di skill `bikin-faktacuil`.

## Bikin video

**Repo ini cuma FaktaCuil (D-080).** Pakai `.agents/skills/bikin-faktacuil/SKILL.md`. Format MayzFact Top 3 udah dihapus; run dan kodenya cuma ada di git history.

Codex, OpenCode, dan Antigravity nemu skill-skill ini otomatis. Agent lain baca file-nya langsung.

## Struktur

| Path | Isi |
| --- | --- |
| `faktacuil/` | package Python: CLI `faktacuil`, step pipeline di `steps/`, aturan naskah di `steps/script.py` |
| `remotion/` | komponen video (React + Remotion 4) |
| `runs/<id>/` | hasil per video; Git cuma simpan `youtube.json` dan `timeline.json`, termasuk timeline di `revisions/` |
| `assets/bgm/` | `main.mp3`: BGM cadangan kalau koleksi lagu FaktaCuil lokal kosong |
| `assets/channels/faktacuil/` | branding FaktaCuil (avatar, banner, watermark, deskripsi) ikut di-commit. `bgm/` isinya lagu FaktaCuil dari Akmal, lokal dan di-gitignore (berhak cipta, D-051) |
| `assets/sfx/sfx.json` | momen → nama file SFX myinstants. File mp3-nya ke-download otomatis |
| `assets/emoji/`, `models/` | cache yang ke-download otomatis: Lottie Noto, model SigLIP + OWLv2 (±1,4 GB). Lottie like YouTube ke `cache/yt-like/` (aset Google, nggak di-commit, D-085) |
| `docs/DECISIONS.md` | keputusan project (D-001, D-002, …) |
| `docs/HANDOFF.md` | status tiap fase + masalah terbuka |
| `docs/superpowers/specs/`, `plans/` | spec + plan per fase |

File penting di `runs/<id>/`:

- `script.json`: naskah per beat (ditulis agent), termasuk `queries`, `keyword`, `subject`, dan `cta_scene`/`cta_quiz` opsional. `narration_mode` wajib `"faktacuil"` (D-051, D-080); field lama (`queries_zh`, `point`, `emoji`, `emoji_word`, `hook_queries`) tetap kebaca tapi nggak dipakai.
- `voice.wav`, `voice.mp3` dan `tts.json`: suara dan timing. Jangan dihapus. `tts-profile.json` mengunci voice hasil undian untuk retry TTS.
- `tts-request.txt` + `voice.upload.{mp3,wav,m4a}`: provider suara `manual` (D-067). Teks buat di-paste Akmal ke web ElevenLabs, dan file hasil upload-nya. Jangan dihapus.
- `links.json`: link klip per shot dari halaman brief (plus start/end detik kalau diisi, SFX kustom `sfx: {file, at_s}`, `speed`, dan `volume` 0–2 kalau shot di-unmute), plus `transition_sfx` (`click`/`none`; nggak ada = klik + random).
- `clips.json`: klip per shot, termasuk sumbernya (`provider`, `page_url`, `author`). `fps` (30, atau 60 di versi final) dan, di run 60fps, `interpolated` per shot video (`false` = RIFE nggak kepakai, alasannya di `interpolate_note`).
- `timeline.json`: props buat Remotion.
- `overlays.json`: cache deteksi subjek.
- `textblur.json`: cache kotak blur teks per klip.
- `final.mp4`: hasil render.
- `upload.json`: metadata YouTube yang ditulis agent.
- `tiktok.json`: caption + cover + label AI buat TikTok. Akmal upload ke TikTok manual.
- `facebook-caption.txt` dan `facebook.json`: caption dan hasil upload Reels Facebook (D-096). `facebook.mp4`: versi tanpa CTA like, dipakai buat upload kalau ada. `facebook.json` ikut di-commit, jangan dihapus tanpa izin Akmal.
- `youtube.json`: hasil upload (video ID, link, jadwal; FaktaCuil juga `channel: "faktacuil"`). Jangan dihapus tanpa izin Akmal.
- `prefetch.json`: status download link dari halaman brief (`antre`/`download`/`siap`/`gagal` per URL).

## Perintah

```bash
uv sync                                               # setup Python
uv run faktacuil run <url|id> --no-render              # lanjut dari step yang belum ada; exit 3 = nunggu naskah / nunggu link
uv run faktacuil check-script <id>                     # cek script.json yang ditulis agent
uv run faktacuil brief <id>                            # halaman isi link, port 3100, kebuka ke LAN + ngrok ber-password; link di-download di background. Provider manual sebelum plan: halaman upload suara
uv run faktacuil tunnel 3000                           # tunnel ngrok ber-password ke Studio (atau port lain)
uv run faktacuil run <id> --from fetch --no-render     # download + potong klip, terus timeline
uv run faktacuil run <id> --from timeline --no-render  # bikin ulang timeline aja
uv run faktacuil run <id> --from render                # render final.mp4 (5–8 menit)
uv run faktacuil run <id> --from fetch                 # FaktaCuil otomatis 60fps + RIFE, preview = final (D-078); --fps 30 cuma buat preview kilat
uv run faktacuil login youtube                         # login Google untuk FaktaCuil (YOUTUBE_TOKEN_JSON_FAKTACUIL)
uv run faktacuil voices                                # list voice ElevenLabs di akun
uv run faktacuil voice-sample <voice_id> --name <slug>  # sampel suara FaktaCuil, pakai kredit; nolak nimpa file
uv run faktacuil next-slot                             # slot kosong FaktaCuil (09.00/12.00/19.00 WIB, 1 video per hari)
uv run faktacuil upload <id> --at "YYYY-MM-DD HH:MM"  # upload terjadwal, jam WIB
uv run faktacuil upload <id> --now                     # langsung public (cuma kalau Akmal minta)
cd remotion && npx remotion studio src/index.ts --public-dir=../runs/<id> --props=../runs/<id>/timeline.json --port=3000 --no-open
```

Exit code CLI:

- `0`: beres.
- `3`: nunggu naskah dari agent, atau nunggu link klip dari Akmal (pesannya nyebut yang mana).
- `1`: error, pesannya di stderr.

## Test dan cek

```bash
uv run pytest                                   # semua test, tanpa API beneran (±3 menit)
uv run pytest -m render                         # render Remotion beneran (butuh Node 22)
uvx ruff check --select F,I <file yang diubah>
cd remotion && npx tsc --noEmit -p .
```

## Aturan

### Keamanan (wajib)

- Jangan print, log, atau commit isi `.env` (`ELEVENLABS_API_KEYS`, `YOUTUBE_CLIENT_SECRET_JSON`, `YOUTUBE_TOKEN_JSON_FAKTACUIL`, `NGROK_BASIC_AUTH`), cookie, atau apa pun di `browser-profiles/` (sisa mode auto, isinya cookie session).
- `.env` cuma buat rahasia. Setting lain ada di `Settings` (`faktacuil/config.py`); ubah di situ, jangan nambah variabel ke `.env`.
- Upload ke YouTube itu aksi keluar yang nggak bisa ditarik. Jalanin `faktacuil upload` cuma setelah Akmal oke preview video-nya. Jamnya langsung slot kosong berikutnya (`next-slot`), nggak usah nanya; kabarin jam tayangnya setelah upload (D-037). Run FaktaCuil otomatis ke channel FaktaCuil pakai token kedua dan dicek akunnya dulu; kalau akun salah, jangan diakalin, minta Akmal login ulang.
- Jangan solve captcha yang butuh manusia. Jangan rotasi proxy/IP. Jangan spoof fingerprint, termasuk impersonation `curl_cffi` di yt-dlp.
- Kalau link klip minta captcha atau login, jangan diakalin. Kasih tau Akmal shot mana, minta link lain atau upload file.
- Challenge yang diselesaiin browser biasa tanpa manusia (WAF proof-of-work Douyin) boleh (D-018).
- Jangan ubah atau hapus `flow.svg` dan `sources/`.
- Halaman brief selalu kebuka ke LAN dan ke internet lewat ngrok (biar bisa diisi dari HP). Brief sendiri nggak punya login; yang ngunci cuma basic-auth ngrok dari `NGROK_BASIC_AUTH`. Jangan pernah buka ngrok tanpa basic-auth, jangan print isi `NGROK_BASIC_AUTH`, dan matiin brief + tunnel kalau udah selesai. Siapa aja di WiFi yang sama tetap bisa buka alamat LAN, jadi jangan jalanin brief di WiFi publik.
- `assets/bgm/`, `assets/sfx/`, `assets/emoji/`, `runs/*/youtube.json`, `runs/*/timeline.json`, dan `runs/*/revisions/**/timeline.json` ikut di-commit biar project bisa dipindah pakai `git clone`. `models/`, `cache/`, `out/`, dan isi `runs/` lainnya tetap di-gitignore. Lagu FaktaCuil di `assets/channels/faktacuil/bgm/` juga di-gitignore (berhak cipta, repo public); jangan commit, jangan download atau copy lagu sendiri.

### Biaya

- Suara baru FaktaCuil pakai ElevenLabs, voice Eric, model `eleven_v3`. Jangan beralih ke VoiceStudio kalau ElevenLabs gagal. Audio lama tetap dikunci dan boleh dilanjutkan dari cache yang cocok.
- Kalau `voice.mp3` udah ada, jangan hapus `script.json`/`voice.mp3` atau jalanin `--from tts` tanpa izin Akmal.

### Review video

- Akmal nggak review di Remotion Studio (D-035). Habis fetch + timeline langsung render, terus kirim preview 720p (`runs/<id>/preview.mp4`) ke Akmal. Revisi dikerjain setelah dia nonton preview, terus render ulang. FaktaCuil langsung 60fps dari fetch pertama, jadi master yang dipreview itu juga yang di-upload (D-078).
- Upload setelah Akmal oke video-nya, langsung ke slot kosong berikutnya tanpa nanya jam (D-037).
- Cek `git diff remotion/src` sebelum render.
- Kalau Akmal minta Studio lagi: Studio cuma baca `--props` pas start (kalau `timeline.json` berubah, matiin dulu proses lama di port 3000, baru start lagi), toggle layer bisa nulis ke `remotion/src/`, dan jangan nyetir Studio Akmal pakai browser automation.
- Buat ngecek visual sendiri, pakai `npx remotion still` atau `npx remotion render ... --sequence --frames=<a>-<b>`.

### Laporan bug visual

- Fix yang dilaporin aja. Jangan redesain yang udah disetujui.
- Kalau laporannya ambigu, tanya 1 kali.
- Animasi baru ditiru dari source frame per frame. Ekstrak frame source pakai ffmpeg, terus bandingin sama hasil render.

### Pilihan kreatif

- SFX dan BGM yang milih Akmal. Jangan milih atau download sendiri.
- Kalau butuh SFX baru, minta link myinstants ke Akmal.

### Kode

- Komentar kode pakai bahasa Indonesia santai, sama kayak kode yang udah ada. Istilah teknis tetap English.
- Fitur baru: spec → plan → TDD (test merah dulu) → review → merge.
- Satu branch per fase. Di akhir fase, update `docs/HANDOFF.md` dan `docs/DECISIONS.md`.
- Langkah yang cuma hiasan (BGM, SFX, emoji, panah) nggak boleh bikin run gagal. Bungkus pakai try/except, terus tulis log.

### Git

- Commit boleh langsung tanpa nanya. Setelah upload YouTube sukses, langsung commit hasil upload lalu push ke origin tanpa nanya lagi (izin tetap Akmal). Push di luar alur selesai upload tetap harus nanya dulu. Jangan ikutkan perubahan lain yang belum disetujui; kalau push gagal, laporkan, jangan force-push.
- Pesan commit pakai Conventional Commits, bahasa Inggris, 1 baris, tanpa body.
- Jangan tambahin trailer `Co-Authored-By` atau atribusi AI dalam bentuk apa pun.

### Ngobrol sama Akmal

- Bahasa Indonesia santai, istilah teknis tetap English.
- Singkat. Kalimat pertama langsung langkah berikutnya.
- Jujur soal verifikasi: bilang mana yang udah dites dan mana yang belum.

## Windows (mesin Akmal)

- Shell yang dipakai Git Bash dan PowerShell.
- Python Windows nggak bisa baca path `/tmp/...`. Pakai `cygpath -m` atau path Windows.
- Escape kayak `\n` dan `\b` bisa rusak di heredoc Bash. Kalau patch-nya ada escape, tulis jadi file script dulu, baru dijalanin.
- Node 22: `nvm use 22.23.1`.
- Step yang lama (deteksi OWLv2 ±3 menit, render 5–8 menit, versi final 60fps ±15–20 menit) jalanin di background.
- RIFE buat versi 60fps: ambil `rife-ncnn-vulkan-20221029-windows.zip` dari GitHub `nihui/rife-ncnn-vulkan`, salin `rife-ncnn-vulkan.exe`, `vcomp140.dll`, dan folder `rife-v4.6` (±17 MB) ke `tools/rife/` di samping repo (`E:/APROJECT/tools/rife`). Lokasi lain: isi `rife_path` di `settings.local.json`. Butuh driver GPU yang support Vulkan (GTX 1070 cukup), CUDA nggak perlu. Binary-nya jangan di-commit. Kalau nggak ketemu, fetch tetap jalan pakai frame dobel dan log-nya bilang.
