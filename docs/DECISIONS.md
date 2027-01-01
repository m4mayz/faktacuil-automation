# Decision Log

Keputusan penting project mayzfact-automation. Detail teknis Fase 1 ada di [`docs/superpowers/specs/2026-09-30-fase1-pipeline-design.md`](superpowers/specs/2026-09-30-fase1-pipeline-design.md).

## D-001 — 2026-09-30 — Project dikerjain bertahap dalam 4 fase

- **Status:** accepted. Urutan Fase 2 dan 3 masih boleh dituker. Poin 4 diganti D-025.
- **Konteks:** Goal akhir project ini shorts yang kualitas edit-nya setara source `i2xag_1OJfM`, sesuai `flow.svg`. Kalau dikerjain sekaligus, scope-nya terlalu besar.
- **Keputusan:**
  1. Fase 1: pipeline dasar (naskah ulang + TTS + klip stock).
  2. Fase 2: hook matching (klip 1–10 detik awal sama/mirip source, cari di TikTok/Douyin/RedNote dengan login, visual matching).
  3. Fase 3: edit style ala `i2xag` (caption per kata, BGM, SFX, transisi, title card, CTA, panah/lingkaran/emoji).
  4. Fase 4: pilih source otomatis + upload terjadwal 21.00 & 04.00 WIB.
- **Alasan:** Fase 2 ditaruh sebelum 3 karena itu bagian paling nggak pasti (login, anti-bot, akurasi matching).
- **Konsekuensi:** tiap fase punya spec → plan → implementasi sendiri.
- **Authority:** diusulin agent. Akmal minta Fase 1 berupa "klip gabungan + TTS saja", terus approve design Fase 1 yang scope-nya ngikutin pembagian ini (chat 2026-09-30).

## D-002 — 2026-09-30 — Fase 1 ambil klip dari stock API

- **Status:** accepted
- **Konteks:** Di `flow.svg`, TikTok/Douyin/RedNote jadi sumber utama dan Pexels/Pixabay/Pinterest jadi fallback.
- **Keputusan:** Fase 1 cuma pakai Pexels + Pixabay lewat API resmi. TikTok/Douyin/RedNote/Pinterest masuk Fase 2 bareng hook matching.
- **Alasan:** stabil, legal, nggak perlu login. Scraping platform dengan login itu bagian paling berat dan rawan.
- **Authority:** pilihan Akmal (chat 2026-09-30).

## D-003 — 2026-09-30 — LLM pakai Gemini API

- **Status:** diganti D-028 (Gemini dicabut)
- **Keputusan:** rewrite naskah + keyword klip pakai Gemini (SDK `google-genai`, structured output). Model diatur lewat `GEMINI_MODEL`.
- **Konsekuensi:** vision buat Fase 2 juga bisa pakai Gemini.
- **Authority:** pilihan Akmal (chat 2026-09-30).

## D-004 — 2026-09-30 — Arsitektur Python orchestrator + Remotion renderer

- **Status:** accepted
- **Keputusan:** Python (uv) jalanin semua step dan nulis `timeline.json`. Remotion (TypeScript) cuma render dari `timeline.json`.
- **Alasan:** Fase 2 butuh CLIP/torch/opencv yang enaknya di Python. Remotion dipakai dari awal biar Fase 3 tinggal nambah komponen di timeline yang sama.
- **Alternatif yang ditolak:** full TypeScript (Fase 2 ribet), dan Python + ffmpeg dulu (render harus ditulis ulang di Fase 3).
- **Authority:** pilihan Akmal (chat 2026-09-30).

## D-005 — 2026-09-30 — Visual campuran video + foto, foto pakai zoom pelan

- **Status:** accepted
- **Keputusan:** sekitar 30% shot pakai foto (`PHOTO_RATIO`). Gemini yang nentuin beat mana jadi foto, dan ada fallback dua arah video ↔ foto. Foto dapat zoom-in pelan 1.00 → 1.08 di Remotion.
- **Authority:** Akmal minta foto ikut dipakai. Zoom pelan dipilih Akmal dari opsi "zoom pelan" vs "diam" (chat 2026-09-30).

## D-006 — 2026-09-30 — Klip landscape pakai layout blur background

- **Status:** accepted
- **Keputusan:** klip/foto landscape atau square nggak di-crop jadi full 9:16. Klipnya tetap tampil di tengah, dengan background versi blur dari media yang sama. Tinggi foreground minimal sekitar 50% frame (`FG_MIN_HEIGHT_RATIO`), dan kalau perlu kiri-kanannya di-crop.
- **Konsekuensi:** klip 16:9 kepotong ±37% di kiri-kanan. Kalau terlalu banyak yang hilang, rasio foreground bisa diturunin lewat config.
- **Authority:** aturan dari Akmal (chat 2026-09-30). Interpretasi angka 50% dan crop kiri-kanan dari agent, dikonfirmasi pas review spec.

## D-007 — 2026-09-30 — Naskah + suara dikunci setelah TTS pertama

- **Status:** accepted
- **Konteks:** test & review bakal jalan berkali-kali. Tiap panggilan ElevenLabs makan kredit.
- **Keputusan:**
  - Begitu `runs/<id>/voice.mp3` ada, `script.json`, `voice.mp3`, dan `tts.json` nggak di-generate ulang.
  - Suara baru cuma lewat flag `--new-voice`.
  - `--from source|script|tts` ditolak kalau suara udah ada.
  - Hash naskah di `tts.json` dicek biar naskah yang diedit manual nggak diam-diam manggil ElevenLabs.
  - Test otomatis selalu pakai response palsu.
- **Konsekuensi:** mau ganti naskah berarti bayar TTS lagi lewat `--new-voice`. `voice.mp3` jangan dihapus.
- **Authority:** permintaan Akmal (chat 2026-09-30). Mekanisme kunci + flag dari agent, dikonfirmasi pas review spec.

## D-008 — 2026-10-01 — ElevenLabs pakai banyak API key

- **Status:** accepted
- **Konteks:** Akmal punya 9 key ElevenLabs. Semua key cuma punya izin TTS: `user_read` dan `voices_read` ditolak, jadi sisa kredit nggak bisa dicek duluan.
- **Keputusan:**
  - Key ditulis di `ELEVENLABS_API_KEYS`, dipisah koma tanpa spasi.
  - Key dicoba berurutan. Kalau HTTP 401/402/403 (kuota habis, key salah, izin kurang), pindah ke key berikutnya. Request yang ditolak nggak makan kredit.
  - Error lain (400, 5xx yang udah di-retry, timeout) langsung stop tanpa ganti key, biar nggak ketagih dobel.
  - Pesan error cuma nyebut nomor key, bukan isinya.
- **Konsekuensi:** key yang kuotanya udah habis tetap dicoba duluan tiap run. Requestnya ditolak cepat dan gratis.
- **Authority:** permintaan Akmal (chat 2026-10-01). Aturan fallback-nya dari agent.

## D-009 — 2026-10-01 — Voice Liam + model eleven_v3

- **Status:** accepted
- **Konteks:** Akmal minta agent milih sendiri voice pria yang cocok buat nada "teacher for kids". Key-nya nggak bisa baca Voice Library, jadi pilihannya dari default voice.
- **Keputusan:**
  - `ELEVENLABS_VOICE_ID=TX3LPaxmHKxFdv7VOQHJ` (Liam: pria muda Amerika, confident, buat social media).
  - `ELEVENLABS_MODEL=eleven_v3`, karena paling ekspresif.
  - Udah dites pakai 1 request pendek: `with-timestamps` jalan, dan alignment-nya cocok persis sama teks.
- **Konsekuensi:** ElevenLabs bakal matiin default voice tanggal 2026-12-31. Pengganti resmi Liam adalah "Lawrence - Bright and Informative". ID-nya belum ketemu karena key nggak punya izin `voices_read`. Sebelum 2026-12-31, ganti `ELEVENLABS_VOICE_ID` ke Lawrence atau voice lain.
- **Authority:** pilihan agent atas permintaan Akmal (chat 2026-10-01).

## D-010 — 2026-10-01 — Gemini juga pakai banyak API key

- **Status:** diganti D-028 (Gemini dicabut)
- **Konteks:** Akmal ngisi 3 key Gemini dipisah koma. Ketiganya udah dicek valid, dan `gemini-3.8-flash` tersedia di semua key.
- **Keputusan:**
  - Variabelnya `GEMINI_API_KEYS`. Nama variabel di `.env` di-rename dari `GEMINI_API_KEY`, isinya nggak disentuh.
  - Key dicoba berurutan. Kalau 401/403/429 atau 400 `API_KEY_INVALID`, pindah ke key berikutnya.
  - 5xx di-retry di key yang sama. 400 lain langsung stop.
- **Authority:** pola multi key diminta Akmal buat ElevenLabs (D-008). Penerapan ke Gemini disimpulin agent dari isi `.env`.

## D-011 — 2026-10-03 — Fase 2 dikerjain dalam 1 spec

- **Status:** accepted
- **Keputusan:** hook matching, adapter 4 platform login, dan rerank SigLIP masuk 1 spec dan 1 plan ([spec Fase 2](superpowers/specs/2026-10-03-fase2-hook-matching-design.md)).
- **Alternatif yang ditolak:** 2a (tanpa login) dulu, baru 2b (platform login).
- **Konsekuensi:** plan-nya besar, dan bagian platform paling nggak pasti. Kalau satu platform macet, platform itu di-skip, jadi sisa pipeline tetap jalan.
- **Authority:** pilihan Akmal (chat 2026-10-03).

## D-012 — 2026-10-03 — Platform login cuma buat hook, SigLIP rerank buat semua shot

- **Status:** accepted
- **Keputusan:** TikTok/Douyin/RedNote/Pinterest cuma dicari buat klip `HOOK_SECONDS` awal. Shot lain tetap dari Pexels/Pixabay, tapi diurutkan ulang pakai skor SigLIP teks vs thumbnail.
- **Alasan:** request scraping per video tetap sedikit, jadi risiko akun ke-flag lebih rendah.
- **Authority:** Akmal awalnya milih platform buat semua shot, terus direvisi sendiri jadi cuma hook (chat 2026-10-03).

## D-013 — 2026-10-03 — SigLIP ViT-B-16 lewat open_clip, torch CPU

- **Status:** accepted
- **Keputusan:** embedding pakai `open_clip` model `ViT-B-16-SigLIP` (`webli`) di CPU.
- **Alternatif yang ditolak:**
  - CLIP ViT-B-32: lebih kecil tapi kurang akurat.
  - ViT-L / so400m: kegedean buat CPU.
  - Gemini vision buat scoring: kuota dan sering 503.
  - Torch CUDA di RTX 2050: download ±2.5 GB, padahal volume per run kecil.
- **Authority:** rekomendasi agent, disetujui Akmal (chat 2026-10-03).

## D-014 — 2026-10-03 — Playwright + yt-dlp, platform ke-blok di-skip

- **Status:** accepted
- **Keputusan:**
  - Search lewat Chrome Playwright pakai profil login, dengan cara nangkep JSON internal. Download pakai `yt-dlp` + cookies profil.
  - Kalau kena captcha atau login expired, platform itu di-skip buat sisa run, dan run tetap jalan.
  - Video source di-download di step `hook`, bukan `source`, karena step `source` dikunci begitu suara ada (D-007).
- **Authority:** approach A dan aturan skip dipilih Akmal. Lokasi download source dari agent (chat 2026-10-03).

## D-015 — 2026-10-03 — `HOOK_EXACT_THRESHOLD` tetap 0.85

- **Status:** accepted (sementara)
- **Konteks:** E2E pertama `i2xag_1OJfM`: skor pemenang 0.66–0.78, dan nggak ada pasangan yang klip persis sama. A (skor terendah pasangan "sama persis") nggak ada, jadi threshold nggak bisa dihitung.
- **Keputusan:** default tetap 0.85, dan semua pemenang dilabel `similar`.
- **Konsekuensi:** kalibrasi diulang setelah TikTok/Douyin/RedNote jalan stabil dan ada pasangan klip yang persis sama.
- **Authority:** aturan kalibrasi dari plan Task 14 Step 6, dijalanin agent (2026-10-03).

## D-016 — 2026-10-09 — Revisi setelah review video Fase 2

- **Status:** accepted
- **Konteks:** Review Akmal atas `i2xag_1OJfM` Fase 2:
  - hook udah cocok ±70%
  - layout oke
  - shot non-hook nggak nyambung, kecuali shot yang nyebut nama hewan
  - ganti shot terlalu sering
  - Douyin/RedNote susah login
- **Root cause shot nggak nyambung:** query-nya udah bener, tapi Pexels/Pixabay hampir nggak punya video hewan langka. Foto hewannya ada.
- **Keputusan:**
  - `MAX_SHOT_SECONDS` 2.5 → 4.
  - Rerank pakai query tiap kandidat, bukan kalimat narasi.
  - Batas relevansi 0.10. Kalau skor terbaik di bawah itu, grup media lain (biasanya foto) ikut dinilai, terus yang skornya paling tinggi dipakai.
  - Pinterest ikut jadi sumber shot non-hook (`CLIP_PLATFORMS=pinterest`, maksimal 40 search per run).
  - Default `HOOK_PLATFORMS` jadi `tiktok,pinterest`. Douyin/RedNote tetap ada di code dan bisa diaktifin lagi lewat `.env`.
- **Konsekuensi:** D-012 direvisi, karena platform login (Pinterest) sekarang juga dipakai buat shot non-hook. Run nambah ±16–32 search Pinterest, kira-kira 3–5 menit.
- **Authority:** semua usulan dari agent, disetujui Akmal (chat 2026-10-09). Angka 4 detik dipilih Akmal.

## D-017 — 2026-10-09 — Relevansi klip dinilai pakai nama subjek, hook cuma ke shot yang selesai di area hook

- **Status:** accepted
- **Konteks:** Review Studio Akmal:
  - Shot "Number five, horseshoe crab" (9.74–12.45s) masih kebagian klip hook pterosaurus, karena aturannya `start_s < 10`.
  - Shot aksi masih nampilin pemandangan doang (pasir, air, dasar sungai).
  - Pengukuran: skor SigLIP pakai query lengkap nggak bisa misahin yang meleset (0.145–0.147) dari yang nyambung (0.153). Pakai nama hewan aja, pemisahnya jelas: meleset 0.000–0.088, nyambung ≥0.105.
- **Keputusan:**
  - Klip hook cuma dipasang ke shot dengan `end_s ≤ HOOK_SECONDS + 0.5`.
  - Teks penilaian relevansi = nama subjek beat. Sumbernya field `subject` baru di schema naskah (prompt Gemini diupdate), atau beat countdown "Number X, …" yang dibawa ke beat berikutnya. Kalau nggak ada subjek, fallback ke query.
  - Batas relevansi tetap 0.10.
  - Flag `--no-render`: review di Remotion Studio dulu, render final setelah Akmal oke.
- **Authority:** Akmal minta "naikin batas" (shot aksi meleset diganti foto) dan review via Studio. Mekanisme subjek dari agent, berdasarkan pengukuran di atas (chat 2026-10-09).

## D-018 — 2026-10-11 — Risiko ToS platform diterima Akmal

- **Status:** accepted
- **Konteks:** search otomatis Douyin/RedNote gagal karena captcha (Douyin) dan blok IP "IP at risk" (RedNote, error 300012).
- **Keputusan:** Akmal secara eksplisit nerima risiko pelanggaran ToS platform (scraping, pakai klip creator lain) dan minta dicariin repo open source yang bisa search otomatis. Kutipan: "persetan dengan TOS, catat ini".
- **Batas yang tetap dipegang agent:**
  - Challenge otomatis yang diselesaiin browser biasa tanpa manusia (misalnya WAF proof-of-work Douyin) boleh dipakai.
  - Captcha yang butuh manusia nggak di-solve otomatis.
  - Blok IP nggak diakalin pakai proxy/rotasi IP.
- **Konsekuensi:** akun bisa ke-ban, dan video bisa kena klaim hak cipta atau takedown. Ini tanggung jawab Akmal.
- **Authority:** keputusan Akmal (chat 2026-10-11).

## D-019 — 2026-10-13 — Klip dicari manual oleh Akmal, Bilibili di-skip

- **Status:** accepted
- **Konteks:** Hasil spike 2026-10-11/12:
  - login web Douyin ditolak (QR udah dikonfirmasi, tetap "Please log in using the Douyin App")
  - RedNote diblok IP (300012)
  - MediaCrawler kena tembok yang sama
  - search lewat videosearch.io dianggap nggak akurat
- **Keputusan:**
  - Mode `CLIP_SOURCE=manual` jadi default: semua shot dicari Akmal sendiri, link/file diinput lewat halaman brief lokal, harness yang download + pilih bagian pakai SigLIP. Spec: [manual clip source](superpowers/specs/2026-10-13-manual-clip-source-design.md).
  - Semua shot wajib diisi sebelum `fetch` jalan.
  - Post foto ganda dipilih otomatis pakai SigLIP, atau dipaksa pakai `#n`.
  - Mode `auto` (Fase 2) tetap ada sebagai opsi.
  - Bilibili nggak ditambah.
- **Authority:** keputusan Akmal (chat 2026-10-12/13). Pendekatan A (manual default, auto disimpan) dipilih Akmal.

## D-020 — 2026-10-13 — Link manual diisi per konteks, bukan per shot

- **Status:** accepted (revisi D-019)
- **Konteks:** Di brief pertama, run i2xag minta 16 link. Padahal shot 1–3 itu 1 klip hook yang sama, dan shot 4–6 sama-sama horseshoe crab.
- **Keputusan:**
  - Shot dikelompokin per konteks: semua shot hook jadi 1 kelompok `hook`, sisanya per subjek beat. Kalau subjeknya kosong, per beat.
  - Link/file diisi per kelompok. Boleh lebih dari 1 per kelompok.
  - `fetch` yang ngebagi: tiap shot dapat potongan video yang nggak tumpang tindih, atau foto yang beda. Kalau stok kurang, kelompok error "tambah link". Revisi D-021: awalnya boleh dipakai ulang plus peringatan.
- **Authority:** keputusan Akmal (chat 2026-10-13: "link yang ditambahin itu sesuai konteksnya, bukan sesuai shot").

## D-021 — 2026-10-13 — Klip nggak boleh tampil 2 kali, dan momen "Number X" pakai number card Remotion

- **Status:** accepted. No-reuse udah diimplementasi, number card baru dicatat dan belum dibikin.
- **Konteks:** Review Studio run i2xag (Akmal, 2026-10-13).
- **Keputusan:**
  - **No-reuse:** potongan klip yang udah tampil nggak dipakai lagi di shot setelahnya, termasuk lintas kelompok kalau link-nya sama. Urutan pilihan `fetch`:
    1. video/foto yang belum kepakai
    2. bagian lain (nggak overlap) dari video yang udah kepakai, plus peringatan
    3. kalau dua-duanya nggak ada, kelompok error "tambah link"
  - **Number card:** pas narasi nyebut "Number X" (countdown), yang tampil itu number card buatan Remotion, bukan klip dari link.
    - Gaya di source i2xag: angka besar warna chrome/silver di background gelap berpartikel, abis itu gambar subjek dalam frame menyala plus label nama subjek.
    - Momen ini dideteksi dari teks beat ("Number five, …") + timing alignment TTS.
    - Bagian narasi "Number X" nggak masuk brief.
- **Authority:** Akmal (chat 2026-10-13: "klip yang udah digunakan jangan digunakan lagi setelahnya", "pas audio nyebutin 'number ...' itu harusnya muncul klip number … tolong catat agar buat kustom dengan remotion").

## D-022 — 2026-10-13 — RedNote dihapus dari sumber link klip

- **Status:** accepted (revisi D-019)
- **Konteks:** Tes link beneran `xhslink.com/o/44jNwnYztNq` diarahkan ke `/login`, karena note RedNote minta login. Download tanpa login nggak jalan, dan dari Fase 2 cookie login RedNote juga belum beres.
- **Keputusan:**
  - Link RedNote (`xiaohongshu.com`, `xhslink.com`, `rednote.com`) ditolak di brief dengan pesan "save file-nya dari app, terus upload".
  - Resolver RedNote dihapus.
  - Upload file tetap jalan, jadi video dari app RedNote masih bisa dipakai lewat upload.
  - Mode `auto` nggak diubah. RedNote juga nggak masuk default `HOOK_PLATFORMS`.
- **Authority:** Akmal (chat 2026-10-13: "rednote hapus aja dari source clip").

## D-023 — 2026-10-13 — Timing ikut suara asli; panah/lingkaran sebentar + muter; nanti dipicu script

- **Status:** accepted. Poin 1–3 diimplementasi di 3C-1, poin 4 di 3C-2 (lihat D-024).
- **Konteks:** Akmal review 3C-1 + 3B di Studio.
  - Panah tampil sepanjang shot dan geraknya kelambatan.
  - Angka countdown kerasa "nunggu SFX".
- **Keputusan:**
  1. **Awal kata digeser ke suara beneran.** Alignment ElevenLabs ngitung jeda sebelum kata sebagai bagian dari kata itu, makanya bisa kecepetan 0,1–0,9 detik. Sekarang awal kata ditentuin dari energi `voice.mp3` (`mayzfact/voice_onset.py`). Ini kepakai di caption dan card countdown.
  2. **Number card:**
     - Background tampil dari awal beat.
     - Angkanya melesat masuk pas "Number" kedengeran, barengan puncak SFX `whoosh-clean.mp3`.
     - Subject card mulai pas nama subjek kedengeran.
  3. **Panah/lingkaran:**
     - Muncul 6 frame setelah shot mulai, barengan `quick-ting.mp3`.
     - Tampil sampai fade-nya selesai 0,5 detik (15 frame) sebelum ganti klip. Batas 40 frame awal dihapus atas permintaan Akmal.
     - Panah nyapu 1× setengah putaran (kanan → atas → kiri) sepanjang durasi tampil. Sempat diganti muter terus, tapi Akmal minta balik ke 1 sapuan.
     - Volume quick-ting 0,35.
     - Query dari keyword dipotong 2 kata, karena keyword panjang bikin OWLv2 nangkep benda lain.
     - Panah muter setengah putaran di sekeliling subjek.
     - Lingkaran digambar dalam 6 frame.
  4. **Panah dipicu script (nanti):** nggak semua klip dapat panah. Panah muncul kalau narasinya ngajak lihat, misalnya "look at this". Ini butuh perubahan di logic script dan cuma buat kasus tertentu, jadi dikerjain nanti.
- **Authority:** Akmal (chat 2026-10-13).

## D-024 — 2026-10-14 — Emoji animasi + CTA like/subscribe; panah cuma di beat yang ngajak lihat

- **Status:** accepted, diimplementasi di 3C-2.
- **Konteks:** Fase 3C-2. Akmal mau emoji yang ada animasinya kayak di source i2xag, dan SFX-nya dia yang milih.
- **Keputusan:**
  1. **Tanda beat "Gabungan".** Naskah baru dapat `point`/`emoji`/`emoji_word` dari prompt rewrite. Naskah lama ditandain Gemini tanpa ganti suara, hasilnya di-cache di `annotations.json`.
  2. **Emoji:** Noto Emoji Animation (Lottie, CC BY 4.0). Pilihannya dibatasi 28 emoji yang udah dicek ada animasinya. Muncul barengan `pop_7e9Is8L.mp3`.
  3. **Timing emoji:**
     - Mulai di `emoji_word`. Kalau jatuh di tengah CTA, mulainya digeser ke akhir CTA.
     - Boleh nyambung lewat akhir beat-nya, maksimal 2,5 detik.
     - Berhenti sebelum card countdown, emoji, atau CTA berikutnya, atau pas video habis.
     - Kalau kata pemicunya kurang dari 1 detik sebelum card/CTA, mulainya dimajuin ke kata sebelumnya.
     - Kalau tetap kurang dari 20 frame, emojinya nggak dipasang.
  4. **CTA like/subscribe:**
     - Animasinya ngikutin source frame per frame. Bunyi klik pakai `mouse-click-by-ek6_VR0O6PL.mp3`.
     - "like" cuma dihitung kalau ngajak (misalnya "hit like" atau "like and subscribe"), bukan yang artinya "mirip".
     - Subscribe nunggu like selesai, dan dua-duanya harus muat sebelum video habis.
  5. **Panah/lingkaran** cuma di shot yang beat-nya `point`. Beat tanpa tanda nggak dapat panah. Ini nutup D-023 #4.
- **Authority:** Akmal (chat 2026-10-14).

## D-025 — 2026-10-14 — Fase 4 jadi versi harness: project dijalanin lewat AI agent

- **Status:** accepted. Ngegantiin D-001 poin 4. Poin 4 di bawah diganti D-027.
- **Konteks:** Alur sekarang tetap butuh Akmal di tiap video: isi link klip, review di Studio, oke-in render. Jadi pipeline yang jalan sendiri pakai cron udah nggak relevan. Akmal mau project ini dipakai lewat harness AI agent: Claude Code, Codex, OpenCode, Antigravity.
- **Keputusan:**
  1. Aturan main agent ada di `AGENTS.md`. `CLAUDE.md` cukup import `AGENTS.md`, karena Claude Code bacanya `CLAUDE.md`.
  2. Alur bikin 1 video ada di skill `.agents/skills/bikin-short/SKILL.md`. Codex, OpenCode, dan Antigravity nemu skill ini otomatis, sedangkan Claude Code diarahin lewat `CLAUDE.md`.
  3. Metadata upload (judul, deskripsi, credit klip, jadwal) ditulis agent ke `runs/<id>/upload.md`. Nggak perlu kode baru.
  4. Akmal upload sendiri di YouTube Studio. Upload lewat YouTube Data API ditunda: project Google Cloud yang belum lolos audit bakal ngunci video upload-annya jadi private.
  5. Milih source otomatis jadi opsional. Akmal tetap ngasih URL, atau agent nyariin kandidat.
- **Authority:** Akmal (chat 2026-10-14).

## D-026 — 2026-10-14 — Link klip diisi per shot, brief kebuka ke LAN

- **Status:** accepted. Ngubah cara isi link di D-020 (kelompok konteks tetap ada buat ngelompokin tampilan dan frame source).
- **Konteks:** Akmal ngisi link dari HP, dan pengen milih klip yang pas buat tiap shot, termasuk bagian detik tertentu.
- **Keputusan:**
  1. Link diisi per shot: 1 shot = 1 link atau 1 file upload, plus Mulai/Selesai (detik) opsional. Disimpan di `links.json` bagian `shots`.
  2. Shot berurutan yang pakai link sama, videonya nyambung (nggak loncat ke awal klip).
  3. Server brief selalu bind `0.0.0.0` biar bisa dibuka dari HP. Host cuma boleh localhost atau IP privat, POST tetap dicek Origin. Nggak ada login, jadi jangan dijalanin di WiFi publik.
  4. Naskah: tiap item countdown minimal punya 2 beat penjelasan.
- **Authority:** Akmal (chat dengan harness lain, 2026-10-14).

## D-027 — 2026-10-15 — Upload terjadwal lewat YouTube Data API

- **Status:** accepted. Ngegantiin D-025 poin 4.
- **Konteks:** Akmal mau agent sekalian upload dan jadwalin video setelah `final.mp4` oke. Project Google Cloud-nya udah lolos audit YouTube API, jadi video yang di-upload lewat API nggak kekunci private.
- **Keputusan:**
  1. Login OAuth sekali lewat `mayzfact login youtube` (scope `youtube.upload`). Token ditulis ke baris `YOUTUBE_TOKEN_JSON` di `.env`, sama kayak `YOUTUBE_CLIENT_SECRET_JSON`.
  2. Agent nulis metadata ke `runs/<id>/upload.json`: judul bahasa Inggris ≤ 100 karakter + `#Shorts`, deskripsi (ringkasan + hashtag, tanpa daftar credit klip: Akmal minta dihapus setelah upload pertama), 5–10 tag, kategori sesuai isi, bahasa `en`, made for kids `false`.
  3. Agent ngusulin slot kosong berikutnya (04.00/21.00 WIB) lewat `mayzfact next-slot`. Upload cuma jalan setelah Akmal konfirmasi jamnya.
  4. Video di-upload sebagai private + `publishAt`, jadi YouTube yang bikin public di jamnya. Hasilnya di `runs/<id>/youtube.json`, dan run yang sama nggak bisa ke-upload 2 kali.
  5. Kalau Akmal minta langsung tayang, `mayzfact upload <id> --now` upload sebagai public tanpa `publishAt`.
- **Authority:** Akmal (chat 2026-10-15).

## D-028 — 2026-10-15 — Naskah ditulis agent, Gemini dicabut

- **Status:** accepted. Ngegantiin D-003 dan D-010.
- **Konteks:** Naskah dari Gemini kaku dan humornya hilang (run `4735ZE89GXQ`). Akmal mau naskah jadi tanggung jawab harness agent dan dia review dulu sebelum suara dibikin.
- **Keputusan (dari interview):**
  1. Naskah = nulis ulang source: fakta, urutan, dan momen tetap, kata-katanya baru. Nggak nambah fakta dari luar source.
  2. Nada persis source, termasuk "bro" dan celetukan penutup tiap item.
  3. Panjang ±80% durasi source, intro dipadetin.
  4. CTA dipadetin ke comment + like + subscribe (1–2 beat), harus pakai kata "like"/"subscribe" beneran. `check-script` nolak kalau kata CTA source hilang.
  5. Panah/ajakan lihat: agent yang nentuin, nggak ada kuota.
  6. Review di chat per beat (teks baru | sumber | keyword). Suara setelah Akmal oke.
  7. Gemini dicabut total: naskah, keyword klip (EN + ZH), tanda emoji/panah, BGM, keyword hook semua ditulis agent di `script.json`. `run` berhenti exit 3 sampai naskah ada; frame hook dibikin di step `source` biar agent bisa lihat.
- **Authority:** Akmal (chat 2026-10-15).

## D-029 — 2026-10-15 — Brief: audio naskah, download duluan, frame per shot wajib

- **Status:** accepted, diimplementasi.
- **Konteks:** Revisi brief dari Akmal setelah ngisi link video pertama lewat harness.
- **Keputusan:**
  1. Tombol waktu di tiap shot muter `voice.mp3` dari `start_s` sampai `end_s` (waktu itu milik suara kita, bukan source). Video source tetap ada dengan kontrol bawaan.
  2. Link yang disimpan langsung di-download worker di server brief, pakai `Obtainer` + cache yang sama dengan fetch. Status per URL di `runs/<id>/prefetch.json`, kelihatan di halaman. Link gagal nggak diulang sama autosave (biar link captcha nggak dihajar tiap ketik); klik Simpan atau start server lagi = coba lagi. Link `siap` nggak diulang sama sekali.
  3. Tiap shot punya 3 frame referensi dari source: hook dari segmen hook, shot subjek dari rentang subjeknya di transcript, sisanya (CTA/intro) dari posisi proporsional. `mayzfact brief` nolak jalan kalau ada shot tanpa frame. Frame per kelompok dihapus.
- **Authority:** Akmal (chat 2026-10-15).

## D-030 — 2026-10-16 — ngrok default buat brief dan Studio

- **Status:** accepted, diimplementasi.
- **Konteks:** WiFi yang dipakai Akmal ngeblok akses HP ke laptop (client isolation), jadi alamat LAN brief nggak kepake.
- **Keputusan:** `mayzfact brief` otomatis buka `ngrok http <port>` dengan `--basic-auth` dari `NGROK_BASIC_AUTH` (`.env`), dan ngrok ikut mati bareng brief (`taskkill /T`, karena ngrok scoop jalan lewat shim). `--no-ngrok` buat skip. `mayzfact tunnel <port>` buat Studio (3000). Tanpa `NGROK_BASIC_AUTH` yang valid (password ≥ 8 karakter), ngrok nggak dinyalain sama sekali. Server brief nerima Host `*.ngrok-free.app`/`.dev`/`.io` (commit `8ee0f39`).
- **Authority:** Akmal (chat 2026-10-16).

## D-031 — 2026-10-17 — Mode auto dihapus, `.env` cuma rahasia

- **Status:** accepted, diimplementasi.
- **Konteks:** Semua video lewat jalur manual sejak D-019/D-028. Mode auto (`CLIP_SOURCE=auto`: step `hook` + `clips`, Pexels/Pixabay, scraping TikTok/Douyin/Pinterest pakai Playwright) nggak kepake.
- **Keputusan:**
  1. Pipeline cuma `source → tts → plan → fetch → timeline → render`. Kode, test, env, dan dependency `playwright` khusus auto dihapus. `mayzfact login` tinggal `youtube`. Field naskah `fallback_query` dicabut (naskah lama yang masih punya field ini tetap kebaca).
  2. `.env` cuma 4 rahasia: `ELEVENLABS_API_KEYS`, `YOUTUBE_CLIENT_SECRET_JSON`, `YOUTUBE_TOKEN_JSON`, `NGROK_BASIC_AUTH`. Setting lain jadi default di `Settings` (`mayzfact/config.py`), biar harness bisa langsung ngubah di kode.
  3. Keputusan lama (D-002, D-011–D-017, D-019) nggak diedit, cuma digantiin di sini.
- **Voice ID pindah ke kode:** tugas D-009 (ganti voice Liam sebelum 2026-12-31) sekarang dikerjain di `Settings.elevenlabs_voice_id` (`mayzfact/config.py`), bukan `ELEVENLABS_VOICE_ID` di `.env` (variabel itu udah diabaikan).
- **Nanti, kalau auto balik:** yang otomatis cuma nyari klip, pakai browser Akmal sendiri yang udah login TikTok. Kode Playwright lama nggak dipakai ulang, ditulis dari nol.
- **Authority:** Akmal (chat 2026-10-17).

## D-032 — 2026-10-18 — Slot tayang jadi 01.00 dan 04.00 WIB

- **Status:** accepted, diimplementasi.
- **Keputusan:** `SLOT_HOURS` di `mayzfact/youtube.py` jadi `(1, 4)`. Slot 21.00 diganti 01.00 WIB, slot 04.00 tetap. Keduanya jatuh pas jam siang-sore US (01.00 WIB = 14.00 EDT, 04.00 WIB = 17.00 EDT; mulai 1 November jadi 13.00 dan 16.00 EST).
- **Revisi:** D-027 dan angka 21.00 di Fase 4 (yang lama nggak diedit).
- **Authority:** Akmal (chat 2026-10-18).

## D-033 — 2026-10-20 — Hook naskah dipoles, target kata pakai 2.2 kata/detik

- **Status:** accepted, diimplementasi.
- **Konteks:** Data YouTube Studio Akmal: ±40% penonton swipe di awal, retensi turun di detik 20–40. 4 video terakhir dibuka label tanpa kata kerja ("Five most beautiful white animals."), celetukan nyontek source, dan durasinya 81–98% source (target 80%) karena `check-script` ngitung 2.6 kata/detik, padahal ElevenLabs v3 cuma 2.07–2.28.
- **Keputusan:**
  - `WORDS_PER_SECOND` di `mayzfact/steps/script.py` jadi 2.2.
  - Skill `bikin-short` langkah 2 dapat bagian Hook: beat 1 kalimat "These…" lengkap dengan kata kerja + pembatas source, beat 2 teaser nomor 1 yang nggak dilemahin, teaser nggak dibuka "Number one,".
  - Celetukan pakai gambaran sendiri, bukan salinan source.
  - Fakta, urutan item, bagian tengah, dan posisi CTA nggak diubah.
- **Ukuran:** "Viewed vs swiped away" 2–3 video berikutnya. Kalau nggak turun dari 40%, coba pamerin nomor 1 di detik 0.
- **Authority:** Akmal (chat 2026-10-20).

## D-034 — 2026-10-20 — Token YouTube bisa baca Analytics

- **Status:** accepted, diimplementasi.
- **Keputusan:** `SCOPES` di `mayzfact/youtube.py` nambah `yt-analytics.readonly` dan `youtube.readonly` (cuma baca), buat ngambil kurva retensi per video lewat YouTube Analytics API. Butuh login ulang sekali (`mayzfact login youtube`). "Viewed vs swiped away" belum ada di API, tetap dari YouTube Studio.
- **Authority:** Akmal (chat 2026-10-20).

## D-035 — 2026-10-20 — Review di Studio diganti preview render

- **Status:** accepted.
- **Konteks:** Akmal nggak bisa review di Remotion Studio (chat 2026-10-20).
- **Keputusan:** Checkpoint review di Studio (langkah 7 skill `bikin-short`) dilewat. Habis fetch + timeline langsung render, terus agent ngirim preview 720p (`runs/<id>/preview.mp4`) ke Akmal. Itu checkpoint review-nya: revisi dikerjain setelah Akmal nonton, terus render ulang. Upload tetap nunggu oke video + konfirmasi jam. Studio cuma dibuka kalau Akmal minta.
- **Konsekuensi:** Tiap revisi visual = 1 render ulang (±5–8 menit).
- **Authority:** Akmal (chat 2026-10-20: "untuk sekarang dan seterusnya render aja langsung terus kirim previewnya").

## D-036 — 2026-10-20 — Suara TTS nyambung antar beat: stability 1.0 + kalimat disambung

- **Status:** accepted, diimplementasi.
- **Konteks:** Akmal: suara antar shot kedengeran kayak konteksnya ganti. Suara dibikin sekali jalan dan diputer utuh (bukan per shot), jadi sumbernya cara v3 baca naskah. Naskah 5 video terakhir 4,5–6,5 kata per kalimat (source 7,4–12,5) dan tiap beat diakhiri titik. Nada antar beat loncat rata-rata 2,6–4,1 semitone (maks 10,7). Request TTS nggak ngirim `voice_settings`, jadi pakai setting bawaan voice.
- **Tes A/B** (beat 5–12 `PPZhbe711qg`, seed sama, `_notes/tools/tts_ab.py` + `voice_flow.py`), nada loncat antar beat: bawaan 5,0 st (maks 11,3), stability 1.0 3,4 (6,8), kalimat disambung 4,3 (8,1), disambung + stability 1.0 2,5 (4,6). Kalimat disambung juga lebih cepat (1,88 → 2,20 kata/dtk). `eleven_multilingual_v2` jeda antar beat 0,60 dtk, kepanjangan.
- **Keputusan:**
  1. `Settings.elevenlabs_stability = 1.0` dikirim sebagai `voice_settings.stability` dan dicatat di `tts.json`.
  2. Aturan **Alur** di skill `bikin-short`: satu ide = satu kalimat yang dipecah ke beberapa beat (koma + kata sambung). Titik cuma di akhir CTA, countdown, kalimat sebelum celetukan, celetukan, dan beat terakhir.
  3. CTA disambung pakai kata penghubung ("So comment…," / "and don't forget to like and subscribe."), bukan "Like and subscribe." yang berdiri sendiri. Berlaku mulai video berikutnya; `PPZhbe711qg` di-upload apa adanya.
- **Konsekuensi:** Variasi nada di dalam kalimat sedikit turun (5,5 → 3,8 st di tes). Kalau Akmal ngerasa terlalu datar, turunin stability ke 0.5 (Natural).
- **Authority:** Akmal (chat 2026-10-20: "do the best aja terserah lu"; poin 3 dari review preview `PPZhbe711qg` v3: "harusnya pake kata penghubung lah biar nyambung").

## D-037 — 2026-10-20 — Upload langsung ke slot kosong, tanpa nanya jam

- **Status:** accepted.
- **Konteks:** Akmal nggak mau ditanya jam tayang tiap video.
- **Keputusan:** Setelah Akmal oke preview (D-035), agent langsung upload ke slot kosong berikutnya (`mayzfact next-slot`), terus ngabarin jam tayang + link. Ini gantiin checkpoint "konfirmasi jam" di D-035 dan langkah 10 skill `bikin-short`. Kalau Akmal nyebut jam sendiri, pakai jam itu. `--now` tetap cuma kalau Akmal minta.
- **Konsekuensi:** Upload nggak bisa ditarik, jadi oke Akmal di preview jadi satu-satunya checkpoint sebelum upload.
- **Authority:** Akmal (chat 2026-10-20: "gausah nunggu konfirmasi dari gua lain kali, upload dan kasih tau aja jam berapa lu jadwalin").

## D-038 — 2026-10-23 — Polish edit: SFX per transisi, 2 BGM, blur teks, 1,2x, api di kartu

- **Status:** accepted.
- **Konteks:** Akmal review salinan run `NSua7RPoFJg` di Studio dan minta edit-nya lebih mirip source `i2xag_1OJfM`.
- **Keputusan:**
  1. **SFX transisi.** Di dalam hook, ganti klip = `camera-flash-sound-effect.mp3` + whip ala source (blur horizontal, terus putih + blur vertikal, 3 frame). Setelah hook, ganti klip = klik `mouse-click-by-ek6_VR0O6PL.mp3` + 1 SFX `extra_*` acak (oof, alert, rizz, fart, punch), termasuk kemungkinan nggak ada. Klip pertama habis kartu dapet `magic-reveal-audio.mp3` + efek pembuka, bukan klik. Shot berurutan dari link yang sama (`page_url`) nggak dapet transisi.
  2. **SFX kartu.** Angka: `fire-whoosh-transition-sound-effect-yleggs.mp3` (mulai 9 frame sebelum angka). Box foto subjek: `check-mark_oPG7Xo5.mp3`.
  3. **BGM cuma 2.** `mystery.mp3` dari awal sampai "Number" pertama, `main.mp3` sesudahnya. Riser `riser-reveal-sound-effect_aOQs8d9.mp3` selesai pas angka pertama (pakai panjang bagian yang kedengeran). Field `bgm` di naskah nggak dipakai lagi.
  4. **Blur teks.** RapidOCR baca 3 frame sampel per klip (1 buat foto). Teks yang yakin kebaca (skor ≥ 0,8, bentuk baris, ≥ 2 huruf) ditutup kotak blur. Cache di `textblur.json`. Gagal = klip itu tanpa blur, run tetap jalan.
  5. **Video 1,2x.** Remotion render normal, terus ffmpeg mempercepat gambar + suara (`atempo`, nada tetap). Setting: `Settings.video_speed`.
  6. **Kartu angka.** Angka muncul bareng kartu, masuk dari 2,5x ke 1x dalam 4 frame. Di belakang angka ada ledakan api biru (VFX blackscreen "Blue Fire Powers Pack", `youtube.com/watch?v=Q46O_LHNDns` detik 64,8–65,45, diputer portrait, blend `screen`). 10 frame pertama kecepatan normal biar barengan puncak SFX, sisanya slow-mo sampai box foto masuk.
  7. **Box foto subjek.** Dibuka pas nama subjek disebut, ditutup `max(akhir nama + 0,1, awal nama + 0,5)` detik, maksimal awal nama + 0,9. Masuk 3 frame (2,4x ke 1x + blur), keluar 4 frame (makin terang + blur vertikal). Api yang sama di belakang box, mulai dari cincinnya, tanpa pudar.
  8. Remotion naik ke 4.0.538, video pakai `Video` dari `@remotion/media`.
- **Konsekuensi:** Durasi final jadi ±83% dari durasi sebelum dipercepat. SFX dan BGM tetap dipilih Akmal; file yang nggak kepake (`whoosh-clean.mp3`) dihapus.
- **Authority:** Akmal (chat 2026-10-22 s/d 2026-10-23, review di Studio dan preview; "udah oke, tolong cleanup, merge dan push").

## D-039 — 2026-10-23 — Revisi hook + kartu angka dari preview `NkixGkCxOg8`

- **Status:** accepted.
- **Konteks:** Akmal review Studio + preview run `NkixGkCxOg8` (D-038 pertama kali dipakai di run baru).
- **Keputusan:**
  1. **Flash hook lebih tipis.** Lapisan putih di frame cut 0,75/0,3 jadi 0,4/0,15, brightness 1,8/1,3 jadi 1,4/1,15 (`Intro.tsx`). `camera-flash-sound-effect.mp3` volume 0,8 jadi 0,45.
  2. **+1 SFX acak di cut hook.** Tiap ganti klip di hook: camera flash + persis 1 dari `hook_extra_*` (`uy.mp3`, `fahhh_KcgAXfs.mp3`, `gasp_SJHmiqB.mp3`, link myinstants dari Akmal), volume 0,3. Pilihan pakai rng sendiri biar SFX setelah hook nggak berubah.
  3. **Box foto +0,5 detik.** Ditutup `max(akhir nama + 0,6, awal nama + 1,0)`, maksimal awal nama + 1,4 (dulu 0,1 / 0,5 / 0,9). Box boleh masuk ke awal beat berikutnya asal shot berikutnya sisa ≥ 1 detik; kartu habis pas shot beat berikutnya mulai.
  4. **"Number" barengan api + angka.** Alignment ElevenLabs ngitung jeda sebelum "Number" sebagai bagian katanya (di run ini telat 0,5–1,1 detik). Plan sekarang mulai shot countdown pas "Number" kedengeran (`voice_onset`), jeda sebelumnya ikut shot sebelumnya (minimal 0,5 detik); timeline naruh kartu + angka di situ, SFX api tetap 9 frame sebelumnya.
  5. **Video 1,1x** (dulu 1,2x di D-038 no. 5). `Settings.video_speed`.
  6. **SFX transisi lebih pelan + sejajar.** Klik setelah hook 0,6 jadi 0,4, `extra_*` 0,6 jadi 0,3 (`extra_punch` 0,15, filenya ±6 dB lebih keras), camera flash 0,4, `hook_extra_*` 0,3. SFX tumpukan (`extra_*`, `hook_extra_*`) digeser lebih awal sebesar selisih hening di depan file-nya dibanding SFX utama (klik / camera flash), jadi bunyinya kedengeran barengan (punch dulu telat ±0,34 detik). `extra_fart` (`dry-fart.mp3`) dihapus.
- **Konsekuensi:** Durasi final ±91% dari durasi sebelum dipercepat. Run lama perlu `--from plan` biar awal shot countdown ikut aturan no. 4; `--from timeline` doang bikin klip countdown nongol sebentar sebelum kartu.
- **Authority:** Akmal (chat 2026-10-23, review Studio + preview `NkixGkCxOg8`).

## D-040 — 2026-10-24 — Brief: preview klip + SFX kustom per shot

- **Status:** accepted.
- **Konteks:** Akmal mau lihat bagian video yang bakal jadi klip sebelum fetch, terus nambah SFX sendiri di momen tertentu. Spec: [2026-10-24-brief-preview-sfx-design.md](superpowers/specs/2026-10-24-brief-preview-sfx-design.md). Akmal minta langsung dikerjain tanpa sesi tanya, jadi pilihan library SFX, volume, dan batas 1 SFX per shot itu pilihan agent.
- **Keputusan:**
  1. **SFX tambahan setelah hook lebih keras.** `extra_*` 0,3 jadi 0,45, `extra_punch` 0,15 jadi 0,22 (kata Akmal 0,3 kepelanan, 0,6 kekerasan).
  2. **Preview klip di brief.** Tombol "Preview klip" di tiap shot yang link-nya udah `siap` atau file-nya udah di-upload. Preview ngulang bagian yang bakal dipakai: kolom Mulai, kalau kosong lanjutan link yang sama dari shot sebelumnya, terus `source_s` hasil fetch terakhir kalau link-nya masih sama. Selain itu "otomatis", baru dipilih SigLIP pas fetch. Tombol "Pakai detik ini" ngisi Mulai dari posisi preview.
  3. **SFX kustom per shot.** Pill radio dari semua file audio di `assets/sfx/` (1 per shot, "Tanpa" buat ngosongin). Klik pill muter SFX-nya. Detik-nya dihitung dari awal shot muncul, bisa diisi dari posisi preview ("Dari preview"). Pas preview jalan, SFX-nya ikut bunyi di detik itu.
  4. Disimpan di `links.json`: `"sfx": {"file", "at_s"}`. Server nolak nama di luar library dan detik di luar durasi shot. Timeline baca langsung dari `links.json` + `shots_plan.json`, jadi ganti SFX cukup `--from timeline`. Volume 0,5, hening di depan file dihitung, nambah di atas SFX otomatis.
  5. Fetch nganggep entry tetap "link sama" walaupun SFX-nya beda, jadi hook nyambung dan klip lanjutan nggak putus.
  6. **Fix fetch:** shot setelah hook 1 video nyambung yang link-nya sama sekarang lanjut dari ujung hook. Dulu dipilih ulang pakai SigLIP, padahal komentarnya bilang nyambung. Preview brief ngikutin aturan yang sama.
- **Konsekuensi:** Brief nyajiin file hasil download dari `cache/manual/` lewat `/media/<shot>` (cuma file yang tercatat di `prefetch.json` buat link shot itu) dan SFX lewat `/sfx/<nama>`.
- **Authority:** Akmal (chat 2026-10-24).

## D-041 — 2026-10-27 — SFX tambahan nggak keulang + volume per file

- **Status:** accepted.
- **Konteks:** Revisi Akmal: SFX "plus satu" yang sama kepake 2 transisi berturut-turut, SFX tambahan di hook kepelanan, punch kegedean.
- **Keputusan:**
  1. SFX tambahan (`extra_*` setelah hook, `hook_extra_*` di hook) tetap acak, tapi nggak boleh sama kayak transisi sebelumnya. Setelah hook, "tanpa SFX" 2x berturut-turut tetap boleh.
  2. Volume ngikutin loudness file-nya (ebur128, hening depan dibuang): `hook_extra_*` 0,5 (dulu 0,3), `hook_extra_gasp` 0,4, `hook_extra_fahhh` 1,0, `extra_punch` 0,15 (dulu 0,22). Extra lain tetap 0,45.
- **Konsekuensi:** `fahhh_KcgAXfs.mp3` (-28 LUFS) di volume 1,0 masih ±7 dB lebih pelan dari `uy`/`gasp`. Kalau mau setara, file-nya harus dikerasin, atau Akmal kasih file lain.
- **Authority:** Akmal (chat 2026-10-27).

## D-042 — 2026-10-27 — Klip tanpa Mulai diambil dari detik 0

- **Status:** accepted. Gantiin aturan "otomatis dipilih SigLIP" di D-040 no. 2.
- **Konteks:** Akmal: "klip otomatis mengambil dari detik 0, bukan otomatis ngambil".
- **Keputusan:**
  1. Kolom Mulai kosong: video diambil dari detik 0, nggak dipilih SigLIP lagi. Ini juga berlaku buat hook 1 video nyambung.
  2. Link yang sama dari shot sebelumnya tetap lanjut nyambung. Link yang sama tapi nggak berurutan mulai dari bagian pertama yang belum tampil. Kalau video-nya udah kepakai semua, diulang dari detik 0 dan ada peringatan.
  3. Foto dari post galeri tetap kayak dulu: `#n`, atau dipilih SigLIP kalau `#n` nggak diisi. Mode lama per kelompok (`groups`) juga nggak diubah.
  4. Preview brief ngikutin aturan yang sama. `clips.json` dari fetch lama nggak dipakai lagi buat preview.
- **Konsekuensi:** Skor relevansi (`match`) masih dihitung di detik yang dipakai, cuma buat info.
- **Authority:** Akmal (chat 2026-10-27).

## D-043 — 2026-10-30 — Opsi TTS VoiceStudio, aktif lokal dengan Gen

- **Status:** accepted.
- **Keputusan:** Default repo tetap `Settings.tts_provider = "elevenlabs"`. Override per-PC di `settings.local.json` (gitignored; bukan `.env`). PC Akmal memakai `voicestudio`, backend `http://127.0.0.1:3900`, engine `cosyvoice`, profil `Gen` (ID terverifikasi `49a69f8b`).
- **Kontrak:** Tidak ada fallback berbayar otomatis. Pilih profil/engine eksplisit; nama duplikat atau profil hilang menghentikan step. Runtime VoiceStudio terpisah dari environment mayzfact.
- **Timing:** Speech API menghasilkan MP3; ASR word timestamps dipetakan kembali ke teks naskah asli. Karakter dalam satu kata berbagi batas waktu kata asli (bukan estimasi fonem). Normalisasi case/punctuation dan angka ekuivalen 0–10 (`five` ↔ `5`) boleh; kata hilang/berubah, urutan atau durasi tidak valid ditolak.
- **Keamanan audio:** Cache audio berbasis request + profil dibuat sebelum ASR. Gagal alignment tidak menagih ElevenLabs atau memaksa sintesis ulang. Pending audio dari provider/naskah lain tidak boleh ditimpa. Run yang sudah punya `voice.mp3` tetap dikunci.
- **Verifikasi nyata:** Gen menghasilkan MP3 8,088 detik; 24 kata dan 4 beat berhasil lewat `run_tts`, `word_timings`, `beat_timings`. Bukti lokal: `cache/voicestudio-verification/verification.json`. Sampel bukan run produksi; kualitas subjektif belum direview Akmal. Cold-start membutuhkan model alignment tambahan ±360 MB di storage D: VoiceStudio.
- **Authority:** Akmal (chat 2026-10-30: default ElevenLabs, aktifkan VoiceStudio di PC ini, gunakan Gen).

## D-044 — 2026-10-30 — Gen: arahan intonasi + WAV native

- **Status:** accepted.
- **Scope:** Akmal menyetujui lima saran: arahkan delivery, pertahankan reference Gen, lossless sebelum render, abaikan knob OmniVoice yang tidak berlaku pada CosyVoice, A/B sampel sekitar 15 detik pada 1.0x. Tidak mengganti model/reference, naskah atau voice/video lama; tidak render penuh atau upload.
- **Keputusan:** Default repo tetap ElevenLabs. `voicestudio_instruct` default kosong dan `voicestudio_audio_format` default mp3; override lokal PC memilih arahan narator fakta ekspresif dan WAV. Instruksi dikirim terpisah dari teks, bukan tag dalam caption.
- **Audio:** WAV native dipertahankan untuk master dan alignment. MP3 hanya kompatibilitas brief/marker lama; `tts.json.audio_file` memilih file native. File native yang dipilih tapi hilang harus gagal, bukan diam-diam memakai MP3.
- **Cache/resume:** Format dan instruct menjadi bagian identitas cache. Native audio disimpan sebelum konversi MP3; retry tidak memanggil sintesis ulang atau menimpa pending audio dari format/provider/naskah lain.
- **Verifikasi:** TDD + regression dan A/B nyata; penilaian subjektif intonasi tetap oleh Akmal, bukan disimpulkan dari HTTP 200, seed, bitrate, atau sample rate. A/B naskah identik 35 kata berhasil: A netral 12,427 detik, B arahan ekspresif 16,165 detik; keduanya WAV native, speed 1.0, seed 0, alignment valid. Profil/reference Gen dan run lama terverifikasi tidak berubah. Bukti lokal di `cache/quality-ab/Gen-v1/comparison.json`.
- **Authority:** Akmal (chat 2026-10-30: "oke gas terapin semua saran lu", "fix ke 5 poin itu ya").

## D-045 — 2026-11-01 — Top 3 dan CTA tantangan sebelum nomor satu

- **Status:** accepted, implementasi pada branch `fase-top3-cta`; belum push/merge.
- **Keputusan:** Video baru mengambil peringkat source asli 3/2/1 dan membuang item 5/4; urutan hook → 3 → 2 → CTA → 1. CTA 1–2 beat berurutan sebelum Number one, wajib like/subscribe/comment, gaya tantangan/pilih kubu yang bervariasi sesuai tema. Contoh acuan: `Subscribe if you'd touch it, like if you'd watch,` / `or comment 'nope' if you'd run.` Tidak memakai ancaman agama, hadiah/janji palsu, atau mengunci nomor satu di balik subscribe.
- **Durasi:** Target final sesudah speed-up 30–40 detik, anggaran sasaran 80 kata/rentang 76–84 pada 1.1x. Speed berbeda menskalakan anggaran secara deterministik. Estimasi dari audio nyata di luar target hanya memperingatkan; audio dibayar tetap disimpan dan tidak digenerate ulang otomatis.
- **Kompatibilitas:** Script baru menyatakan `narration_mode: top3`; field hilang berarti source legacy, tanpa migrasi massal. Tidak mengganti voice/provider/stability atau mengubah run upload lama. Like kondisional dideteksi helper bersama; event like/subscribe mode Top 3 mengikuti urutan ucapan dan berakhir sebelum nomor satu. Ajakan comment tetap narasi/caption, tanpa komponen animasi baru.
- **Plan:** Hanya beat sebelum countdown pertama boleh dipetakan sebagai hook; CTA tidak mewarisi subjek nomor dua. Aturan fakta, hedges, media, keyword, dan semua checkpoint tetap berlaku.
- **Authority:** Akmal menyetujui source 3/2/1, CTA gaya A, spec tertulis, dan meminta implementasi langsung dengan commit lokal tanpa push (chat 2026-11-01).

## D-046 — 2026-11-02 — CTA Top 3 transisi + transformasi tombol fiktif

- **Status:** accepted; revisi bounded terhadap bagian CTA/anggaran D-045. Belum commit/push/merge.
- **Gaya baru:** setelah item dua, transisi sebelum Number one → ajakan like → pertanyaan transformasi tombol fiktif sesuai tema → subscribe jika berhasil → comment. Contoh empat beat: `But before number one, try tapping like.` / `Did the button turn into a volcano?` / `Subscribe if it worked,` / `and comment 'erupted'.` Gimmick berubah mengikuti topik berikutnya; fiksi untuk hiburan diizinkan, bukan fitur platform atau klaim perilaku nyata yang telah dites. Tanpa ancaman agama, hadiah palsu, atau mengunci nomor satu. Semantik dijaga saat authoring/review, bukan regex validator.
- **Batas struktur:** satu blok 1–4 beat tepat sebelum Number one, ≤10 kata/beat, subject kosong dan point=false untuk seluruh blok. Detektor bersama `cta_beat_indices` memasukkan beat tanpa pemicu di antara anchor ajakan/lead-in `But before number one` / `Before number one`, tidak menyeberangi countdown; dipakai validator, budget, plan, timeline, dan audit operator. Pertanyaan tidak menjadi penjelasan item atau mewarisi subjek item dua. Animasi tetap hanya like/subscribe pada kata ajakan aktual, selesai sebelum nomor satu; tidak menambah fitur/animasi transformasi tombol.
- **Anggaran:** tuple dasar speed-scaled tetap `(80,76,84)` pada 1.1x, lalu tambah `max(0, kata CTA aktual - 10)` ke target/low/high tanpa menskalakan delta lagi. Contoh 21 kata CTA → `(91,87,95)`; batas 4×10 tetap membatasi total. Wording non-CTA pada revisi CTA dipertahankan. Target final 30–40 detik tetap baseline, CTA ekstra boleh memperpanjangnya; laporkan durasi audio nyata / speed setelah TTS yang diizinkan, jangan mengubah speed/provider atau regenerate otomatis.
- **Kompatibilitas/scope:** mode source, peringkat 3/2/1, fakta/hedges, dan jalur resume audio dibayar tidak berubah; bentuk CTA lama tetap didukung. Implementasi/test tanpa TTS/render/upload atau perubahan run produksi. Parent menangani backup/update Q0zEnOUT3mM, revoice dengan audio lama dipertahankan, plan dan brief secara terpisah.
- **Spec / plan:** [desain](superpowers/specs/2026-11-02-top3-playful-cta-design.md), [plan](superpowers/plans/2026-11-02-top3-playful-cta.md).
- **Authority:** Akmal menyetujui contoh baru, fiksi transformasi tombol sebagai hiburan, dan implementasi pipeline CTA saja; tanpa commit, parent review/commit (chat 2026-11-02).

## D-047 — 2026-11-02 — ElevenLabs calm delivery, sample 2 sebagai default

- **Status:** accepted; implementasi uncommitted untuk parent review.
- **Pilihan Akmal:** sample 2 `2-kalem-natural`: prefix request `[calm] ` + stability `0.5`; voice `TX3LPaxmHKxFdv7VOQHJ`, model `eleven_v3` tetap. Berlaku untuk seluruh revoice video saat ini dan short baru berikutnya; menggantikan default stability D-036, bukan aturan alur/wording.
- **Implementasi:** `Settings.elevenlabs_delivery_tag="calm"`, stability `0.5`, override lokal tervalidasi; tag kosong mematikan prefix. Tag hanya di request provider, tidak masuk script/hash/karakter/caption. Provider tetap mengembalikan audio/raw alignment; run_tts menyimpannya sebelum normalisasi. Buang entri prefix persis dari characters/start/end dengan slicing seragam, tanpa retiming. Provider yang menghilangkan tag atau spasi pemisah didukung jika suffix persis sama dengan teks asli. Mismatch/panjang array tidak cocok gagal sesudah save; retry tidak sintesis ulang. Metadata sukses menyimpan delivery tag dan raw alignment.
- **Cache/scope:** identity menambah tag hanya saat digunakan; pending legacy/tanpa tag/tag lain tidak dipakai untuk request calm dan tidak ditimpa. No-tag/fake tetap kompatibel. Voice historis tetap terkunci. Tidak ada API TTS, render, brief, perubahan run/settings lokal, commit atau push dalam implementasi ini; parent menangani produksi dan backup.
- **Verifikasi:** strict RED→GREEN untuk setiap slice; focused `160 passed`; full offline `639 passed, 1 skipped, 3 deselected in 57.94s`; Ruff F/I dan diff check bersih. Caption/timing fixture memakai teks asli dan timestamp provider tidak berubah. Tidak mengklaim audio produksi baru sudah dibuat.
- **Spec / plan:** [desain](superpowers/specs/2026-11-02-elevenlabs-calm-design.md), [plan](superpowers/plans/2026-11-02-elevenlabs-calm.md).
- **Authority:** persetujuan eksplisit Akmal atas sample 2 untuk video penuh saat ini dan default berikutnya (chat 2026-11-02); parent review/commit.

## D-048 — 2026-11-02 — Scene CTA besar dengan background reuse otomatis

- **Status:** accepted, revisi bounded desain di chat; uncommitted pada `fase-top3-cta` untuk parent review. Menggantikan batas visual legacy D-045/D-046 hanya bila opt-in.
- **Opt-in:** root script `"cta_scene":{"theme":"volcano","transform_word":"turn","comment_text":"ERUPTED"}`. Kata pemicu harus ada pada narasi; `turn` memulai morph, sehingga gunung sudah tampil saat `volcano`. Tema alternatif `word` wajib `label`, misalnya CRYSTAL; penulis menyesuaikan tema/comment pada naskah baru. Nested unknown fields ditolak. Tanpa metadata, source/Top3/audio lama tetap legacy, tidak dimigrasi. Metadata visual tidak masuk hash teks suara.
- **Revisi motion:** Alex terakhir dipilih untuk video ini. Like naik/spring+klik/ripple/jempol, morph volcano tumbuh+erupsi, subscribe melebar/huruf stagger+klik/confetti, comment mengetik lalu mengecil/fade. Semua stage entrance/exit frame-based, tanpa perubahan voice/timing/klip/blur atau SFX baru. Desain+plan bounded: `docs/superpowers/specs/2026-11-02-cta-motion-design.md`.
- **Revisi preview Akmal:** background tetap terlihat lewat blur kaca 10px/brightness 0.78, bukan blur 58px/brightness 0.38 yang menutup footage. Lead-in sebelum ajakan tidak menampilkan like; kemunculan dimulai dari timestamp kata try pada frasa try tapping like, klik tetap timestamp like. Hook suara yang disukai dipertahankan; perbaikan voice setelah hook dievaluasi terpisah.
- **Visual:** satu stage dominan bergantian sepanjang CTA: like besar → transformasi SVG volcano/word → subscribe besar → comment card. Frame-based Remotion, tanpa CSS timer/Math.random. Cue hanya kata alignment asli; event hilang memakai batas beat berlabel structure tanpa mengarang timestamp ucapan. Selesai sebelum kartu satu; caption tetap di bawah, panah/emoji dan CTA kecil ganda dibuang pada rentang scene. Tidak menambah pilihan BGM/SFX.
- **Footage/brief:** detektor CTA bersama menandai seluruh shot/durasi sebagai AUTO CTA. Plan/brief/API/preflight/fetch/operator tidak meminta link/upload/frame referensi CTA; input CTA basi diabaikan, non-CTA pinned link/timestamp tetap. Fetch hanya memakai video lokal non-CTA sebelum CTA, seeded deterministik, offset terus maju dan loop jika pendek. Tidak mengambil footage item satu. Tidak ada video sebelumnya → warna bergerak, bukan permintaan footage baru. Reuse eksplisit `reused=true`, `match=null`, dikecualikan dari peringatan overlap/relevansi dekorasi.
- **Verifikasi:** TDD schema/plan/manual/brief/API/fetch/timing/detector/operator; node SSR lima kasus visual dan TypeScript lolos. Render fixture nyata H.264 1080×1920 30fps, 5.533333 detik, sembilan frame contact sheet diperiksa visual (termasuk tail dan kartu satu); background motion delta 0.2316108843537415. Fixture memakai media lokal buatan ffmpeg dan alignment synthetic berlabel, bukan klaim suara produksi. Artefak `out/cta-scene-fixture/` di-ignore.
- **Scope:** tidak menyentuh runs, voice generation, ASR/provider/defaults, settings lokal atau server produksi; parent menerapkan metadata/rebuild plan dan menjaga link Akmal. Helper luar Git `D:/akmal/_notes/tools/short_ops.py` diperbarui untuk completeness plan bersama dan laporan scene/reuse; tidak dijalankan pada produksi.
- **Spec/plan:** `docs/superpowers/specs/2026-11-02-cta-scene-design.md`, `docs/superpowers/plans/2026-11-02-cta-scene.md`. Authority: persetujuan eksplisit Akmal atas desain bounded existing-CTA dan implementasi TDD/render fixture, tanpa commit/push.

## D-049 — 2026-11-04 — Objek CTA wajib ilustrasi, bukan kartu kata

- **Authority:** Akmal melaporkan honey tampil sebagai teks, sama seperti kasus unicorn, lalu menyetujui desain fix bounded di chat.
- **Kontrak baru:** naskah baru memakai ilustrasi objek yang disebut pada pertanyaan transformasi. `volcano`, `unicorn`, `honey` didukung. `word` tetap dapat dibaca untuk run legacy, tetapi ditolak validasi naskah baru. Tema lain ditolak schema/renderer; tidak ada fallback diam-diam ke kartu kata. Nama tema harus cocok dengan objek frasa `into [a/an/the] <objek>` di beat transformasi; objek baru memerlukan implementasi ilustrasi sebelum TTS.
- **Honey:** SVG dipper kayu, aliran/tetes madu emas, jar kaca dan riak deterministik berdasarkan frame. Bukan teks HONEY. Entrance/morph/exit dan stage like/subscribe/comment tetap.
- **Perlindungan produksi:** revisi pG-Y-ICCAXQ hanya metadata visual script/plan/timeline setelah fixture diperiksa. Jangan ubah ucapan, timing, audio, klip atau link; simpan backup dan verifikasi hash. Tes mencakup larangan word, mismatch objek, unknown theme, determinisme dan legacy. Hasil eksekusi final dicatat di handoff.

## D-050 — 2026-11-10 — Pipeline cuma format top3

- **Status:** accepted, diimplementasi pada branch `fase-top3-only`.
- **Authority:** Akmal lewat lead (2026-11-10).
- **Kontrak:** `narration_mode` wajib `"top3"`, `cta_scene` wajib dengan tema ilustrasi (`volcano`, `unicorn`, `honey`, `puppy`, `lion`, `shark`). Tema `word`, field `label`, overlay `Cta` legacy di Remotion, dan prop `timeline.cta` dihapus. Scene CTA jadi satu-satunya representasi visual CTA; click SFX dan detector CTA bersama tetap dipertahankan.
- **Alasan field tetap ada:** `narration_mode` tetap dipertahankan di schema sebagai pemilih format karena nantinya ada format untuk channel lain; tidak membuat abstraksi prematur (registry/strategy) sebelum format berikutnya ada.
- **Run lama:** 5 run format lama tanpa `narration_mode` (`4735ZE89GXQ`, `NSua7RPoFJg`, `i2xag_1OJfM`, `piD9Fjp-mG8`, `ydA5gOdKvfc`) dibiarkan apa adanya di disk; pipeline menolak run ini lewat `load_script` sebelum menghapus output resume apa pun (`shots_plan.json`, `clips.json`, `timeline.json`, `final.mp4`).
- **Hubungan dengan keputusan lama:** menggantikan cabang mode `source` dan varian CTA legacy dari D-045, D-046, D-048 (scene tidak lagi opt-in melainkan wajib; tema `word` dan `label` dihapus), dan D-049 (kompatibilitas baca tema `word` dihapus). D-045 s/d D-049 tetap dipertahankan sebagai riwayat keputusan.

## D-051 — 2026-11-10 — Format FaktaCuil (`narration_mode: "faktacuil"`)

- **Status:** accepted, diimplementasi di branch `fase-faktacuil-format` (plan Task 1–14). Bagian spec yang beda dari draft awal sudah diupdate 2026-11-10 (spec bagian 13 mencatat deviasinya).
- **Authority:** Akmal lewat lead (2026-11-10).
- **8 keputusan desain:**
  1. Sumber naskah: video Inggris, sama kayak MayzFact. Agent menerjemahkan + menulis ulang ke bahasa Indonesia santai; tidak boleh menambah fakta dari luar source.
  2. Durasi final 20–30 detik (setelah speed-up).
  3. CTA: gimmick "coba tekan like, like-mu berubah jadi X?" memakai `CtaScene` yang sudah ada, di tengah sebelum jawaban, cuma like (tanpa subscribe/comment). Detektor pemicu bahasa Indonesia terpisah dari aturan Inggris.
  4. Dimatikan: panah/lingkaran, card countdown, emoji, intro whip, flash. Tetap: SFX transisi dan blur teks klip.
  5. Caption 1 kata, Fredoka putih outline hitam, animasi pop, kata kunci kuning brand `#FFC53D`.
  6. Voice ElevenLabs bahasa Indonesia, sampel pendek dipilih Akmal dulu.
  7. BGM 1 lagu sepanjang video, dipilih Akmal; lagu berhak cipta tidak boleh di-commit (repo public).
  8. Upload ke channel FaktaCuil lewat OAuth token kedua, slot jadwal sendiri terpisah dari MayzFact, metadata bahasa Indonesia (`#faktaunik #faktamenarik` + topik + generik).
- **Jawaban Akmal atas pertanyaan terbuka (2026-11-10):**
  - Voice: cowok. Akun ElevenLabs free, jadi hanya voice premade yang bisa dipakai lewat API. Dipilih **Eric** `cjVigY5qzO86Huf0OWal`. FaktaCuil juga harus bisa VoiceStudio (`faktacuil_tts_provider`, `faktacuil_voicestudio_voice`, `faktacuil_voicestudio_instruct`, diisi di `settings.local.json`); profil bahasa Indonesia belum ada, default tetap ElevenLabs.
  - Tempo: `FAKTACUIL_RAW_WPS = 2.27` dari sampel Eric (40 kata, 17,60 detik, `eleven_v3`, stability 0.5, tanpa delivery tag). Di speed 1.1 rentang kata `faktacuil_word_range(1.1)` = target 62, rentang 50–74 (speed 1.15 VoiceStudio: 65, 53–78).
  - Slot: 12.00 dan 18.00 WIB, maksimal 2 video per hari; upload tidak tentu tiap hari, jadi `next-slot` cukup ambil slot kosong berikutnya.
  - Panjang shot: mengikuti referensi, ±2 detik per klip, `faktacuil_max_shot_seconds = 2.0` (MayzFact tetap 4,0).
  - BGM: Bully "Welcome to Bullworth" (117,5 BPM). File lokal di `assets/channels/faktacuil/bgm/` (gitignored); Akmal/lead yang menaruh file, agent tidak download atau copy. Sementara belum ada file, `main.mp3`.
  - Belum dijawab, pakai default spec: TikTok FaktaCuil (tidak dibuat), source listicle (boleh ambil 1 item), SFX click CTA (sama seperti MayzFact), `video_speed` khusus FaktaCuil (tetap 1.1).
- **Kontrak:** `narration_mode` menerima `"top3"` dan `"faktacuil"`; `Beat.keyword` (default kosong, top3 menolak kalau diisi); `cta_scene` tetap wajib. Aturan naskah F1–F11 dicek `check-script` (hook "Kenapa…?", tanpa countdown, blok CTA 1–3 beat, ≥1 salah kaprah sebelum CTA, ≥2 jawaban sesudah, tepat 1 ajakan like Indonesia tanpa subscribe/comment, objek tema ↔ frasa `jadi <objek>`, `point`/`emoji` kosong, `keyword` 1 kata bukan di beat CTA, jumlah kata dalam rentang). Detektor dan aturan murni ada di `mayzfact/faktacuil.py`; cabang `if mode == "faktacuil"` hanya di titik yang memang beda (check-script, `settings_for_mode`, plan, scene CTA, timeline, BGM, caption Remotion, upload/slot). Tidak ada registry atau strategy class (sejalan D-050).
- **Settings:** `settings_for_mode(settings, mode)`: top3 identity; FaktaCuil mengganti provider/voice/instruct/tag, `hook_seconds=0`, dan `max_shot_seconds` dari field `faktacuil_*`, jadi `tts_provider` global MayzFact tidak terbawa. `video_speed` 1.1→1.15 oleh `__post_init__` untuk voicestudio ikut dihitung per format; 1.15 hasil bump MayzFact diturunkan ke 1.1 untuk FaktaCuil ElevenLabs. `_require_script` menolak FaktaCuil + VoiceStudio kalau `faktacuil_voicestudio_voice` kosong. Semua field baru bukan rahasia dan bukan `.env`.
- **Dimatikan di FaktaCuil:** card countdown, panah, emoji, intro, flash, SFX `hook`/`hook_cut`/`hook_extra_*`, segmen hook (`hook_seconds=0`), `marks`/`overlay` (pipeline tidak memanggil, timeline mengabaikan kalau dikirim). Kode CTA bersama top3 (`cta.py`) tidak disentuh.
- **BGM:** 1 lagu sepanjang video dari `assets/channels/faktacuil/bgm/` (file audio pertama urut nama; non-audio diabaikan; kosong → `main.mp3` + log). Folder di-gitignore (berhak cipta, rawan Content ID). Catatan: ini pengecualian dari aturan "`assets/bgm/` ikut di-commit" di `AGENTS.md`.
- **Upload/slot:** token kedua `YOUTUBE_TOKEN_JSON_FAKTACUIL` (rahasia, `.env`), `faktacuil_youtube_channel_id` (bukan rahasia, diisi Akmal setelah login). Upload FaktaCuil mengecek channel akun yang login sebelum `videos().insert`; `upload.json` wajib `language: "id"`; `youtube.json` mendapat `"channel": "faktacuil"`. Slot dipisah per channel lewat field itu; `youtube.json` lama tanpa field = MayzFact. `youtube.login` mengembalikan token (jangan di-print) dan `youtube.run_mode` membaca mode dari `script.json` mentah (file rusak atau mode tak dikenal = error, tanpa file = top3).
- **Top3 tidak berubah:** dijaga golden test (`tests/golden/`, dibuat sebelum kode apa pun diubah, tidak boleh di-regenerate), `settings_for_mode(s, "top3") is s`, `timeline.json` top3 tanpa `captionStyle`, still Remotion top3 sebelum/sesudah identik (PSNR inf). Satu-satunya test lama yang diubah: `test_env_holds_only_secrets` (set `ENV_FIELDS` + `YOUTUBE_TOKEN_JSON_FAKTACUIL`).
- **Hubungan dengan keputusan lama:** melengkapi D-050 (`narration_mode` sebagai pemilih format channel). Tidak menggantikan D-045 s/d D-049 (aturan CTA/scene top3 tetap).
- **Spec/plan:** `docs/superpowers/specs/2026-11-10-faktacuil-format-design.md`, `docs/superpowers/plans/2026-11-10-faktacuil-format.md`.

## D-052 — 2026-11-11 — Source FaktaCuil boleh video Indonesia

- **Keputusan:** Akmal (2026-11-11) milih source FaktaCuil boleh video berbahasa Indonesia, dan cek jiplak pakai teks asli.
- **Implementasi:** step source tetap ambil transkrip `en`, ditambah transkrip asli `id` (bukan terjemahan) ke `source.json` field `transcript_id` (kosong kalau nggak ada; gagal ambil cuma di-log). `check-script` mode `faktacuil` pakai `transcript_id` kalau nggak kosong, kalau kosong balik ke Inggris. Top3 tetap Inggris. `source.json` lama tanpa field itu tetap jalan.
- **Setting:** `faktacuil_youtube_channel_id` default `UCsEAAYtfNZis0dB5TkxtKQA` (bukan rahasia).

## D-053 — 2026-11-11 — Revisi FaktaCuil dari preview pertama (`gu2M14rfRlU`)

- **Keputusan:** Akmal (2026-11-11) setelah nonton preview pertama FaktaCuil. Semua perubahan cuma buat `narration_mode: "faktacuil"`; top3 nggak berubah (golden test tetap lolos).
- **Caption:** jeda ElevenLabs nempel ke tanda baca ujung kata (`rumah?` 2,46–3,52 padahal suara habis 2,80), jadi `word_timings` nyimpen `voice_end_s` (akhir huruf terakhir). Kalau jeda ke kata berikutnya ≥0,25 detik, caption ngilang 0,15 detik setelah `voice_end_s`. Kata terakhir kalimat tanya tampil pakai "?". Shadow caption ditebelin (10/13 px + glow gelap). Lebar maksimal 648 px (60% frame, sisa kiri-kanan ±20%).
- **Intro:** efek masuk + SFX `hook` di detik 0 sama kayak MayzFact. Riser intro sempat dicoba lalu dicabut atas permintaan Akmal.
- **CTA gaya FaktaBor** (ditiru frame per frame dari `pJe_Qok8qDA`, bukan scene MayzFact): pill gelap "LIKE" muncul di awal blok CTA, kursor panah masuk 10 frame sebelum klik lalu jadi tangan, klik di kata "like" → pill biru "LIKED" 20 frame, lalu stiker flat objek tema (6 tema, `FaktaCuilStickers.tsx`) pop-in sampai scene selesai. `ctaScene.style = "faktacuil"` milih `FaktaCuilCta.tsx`.
- **Shot CTA diisi link:** plan FaktaCuil nandain shot CTA `cta: true` (grup brief "CTA", keyword dari `queries` beat CTA), bukan `auto_cta`. Klipnya tampil normal tanpa blur. Top3 tetap AUTO CTA.
- **BGM:** diganti Bully "Main Theme" (dari link Akmal), hening 0,43 detik di awal file dipotong. File lokal, gitignored.
- **SFX transisi di link yang sama:** shot dianggap nyambung (tanpa SFX) cuma kalau link sama **dan** `source_s` lanjut dari shot sebelumnya. Link sama dengan Mulai yang lompat = potongan beneran, dapet SFX transisi. Berlaku juga buat top3 (golden tetap lolos).
- **Panjang shot:** `faktacuil_max_shot_seconds` 2,0 → 3,0 (Akmal milih opsi "1 beat = 1 shot"). Preview pertama: 19 shot, median 1,19 detik final, kecepetan dibanding FaktaBor (`gu2M14rfRlU` 12 shot median 1,95; `pJe_Qok8qDA` median 1,94). Dengan 3,0: 12 shot, median ±1,9 detik. Ini ngegantiin angka 2,0 di D-051.
- **Metadata YouTube disamain FaktaBor:** judul Title Case + 😱, deskripsi 2–4 kalimat + 1 emoji, hashtag `#faktaunik #faktamenarik` + topik + generik (`#shorts #shortvideo #youtubeshorts #fyp #viral #viralshorts`), kategori 22 People & Blogs. Tags tetap diisi (Akmal: beda dari FaktaBor yang kosong). Ngegantiin format metadata D-051. Video pertama (`RNZ4iZy4iIU`) di-upload pakai format lama; metadatanya diganti manual di Studio.
- **Izin edit YouTube:** `SCOPES` ditambah `youtube.force-ssl` biar agent bisa `videos.update` (ganti judul/deskripsi video terjadwal). Token MayzFact dan FaktaCuil harus login ulang sekali.

## D-054 — 2026-11-12 — Jeda voice FaktaCuil maksimal 0,2 detik + BGM lebih pelan

- **Status:** accepted; branch `fase-jeda-voice`, belum push/merge.
- **Masalah:** preview pertama `gNA8gTQriOQ` punya jeda 0,4–1,3 detik antar kalimat (terasa nunggu), dan BGM `bully-main-theme.m4a` (terukur -8,2 LUFS) cuma ~8 dB di bawah voice Eric (-18,4 LUFS) sehingga musik kerasa lebih dominan dari suara.
- **Aturan jeda:** hening di voice FaktaCuil dipotong sampai maksimal `faktacuil_max_gap_s` (0,2 detik). Deteksi pakai `silencedetect` (-35 dB, minimal 0,15 detik), potongan = kelebihan di atas 0,2 detik, timestamp alignment karakter digeser sesuai total potongan. Berlaku hanya `narration_mode: "faktacuil"`, tidak mengubah Top 3.
- **Pengaman:** potongan dilewati kalau sisa audio < 1 detik atau total potongan > 60% durasi (fixture/dummy yang hampir semua hening jangan habis). Audio berbayar tetap disimpan: run yang sudah ada diproses manual dan backup-nya `voice.pretrim.mp3`.
- **BGM:** `FAKTACUIL_BGM_VOLUME = 0.06` (±-32,6 LUFS, ~14 dB di bawah voice) menggantikan 0,12 khusus FaktaCuil; volume Top 3 tidak berubah.
- **Verifikasi:** `tests/test_faktacuil_pauses.py` (7 tes fungsi murni) + suite penuh `839 passed, 1 skipped, 4 deselected`. Hasil nyata: voice 31,76 → 26,74 detik (9 jeda dipotong, 5,02 detik), plan 16 → 15 shot, link Akmal di-remap per beat (link lama shot 4 dibuang), render 1080x1920.
- **Authority:** Akmal (chat 2026-11-12: "bgm terlalu besar atau voicenya terlalu kecil", "buat aturan untuk memotong jeda pada voice ... langsung sambung 0,2 detik").

## D-055 — 2026-11-12 — Slot FaktaCuil pindah ke 08.00 & 12.00 WIB

- **Status:** diganti D-073.

- **Status:** accepted; `master`.
- **Data:** 78 video publik `@faktabor` hampir semua diupload 07.00–09.00 WIB (08.00 = 42 video, 07.00 = 15, 09.00 = 10), 1 video/hari. Slot lama FaktaCuil (12.00 & 18.00) nggak nyamain jendela itu.
- **Keputusan:** `faktacuil_slot_hours = (8, 12)` — pagi ikut jendela kompetitor, siang buat video kedua. MayzFact (01.00/04.00) nggak berubah; audiensnya beda pasar.
- **Bukti belum ada:** channel FaktaCuil baru 1 video tayang, jadi ini ikut pola kompetitor + prime time, bukan hasil Analytics sendiri. Evaluasi setelah 6–8 video: bandingkan views 48 jam pertama per slot.
- **Authority:** Akmal (chat 2026-11-12: "buat next video, better upload jam 8 sama jam 12 siang aja").

## D-056 — 2026-11-12 — Transkrip Indonesia diutamakan, tapi cuma untuk FaktaCuil

- **Status:** accepted; `master`.
- **Masalah:** `run_source` wajib transkrip `en`; source `@faktabor` berbahasa Indonesia sering nggak punya track EN, jadi step source mati `NoTranscriptFound` (kejadian di `S8ugKgZh1kg`, `P9udoZRaH6o`, `q3QsqNQxqUc`) padahal transkrip Indonesianya ada.
- **Keputusan:** `run_source(..., prefer_id=True)` mencoba transkrip **Indonesia** dulu, English cuma referensi (kalau EN nggak ada, plan pakai teks Indonesia). Flag ini cuma aktif lewat `mayzfact run <id> --mode faktacuil` atau kalau `script.json` run itu `narration_mode: "faktacuil"` — Top 3 tetap wajib EN.
- **Verifikasi:** 13 tes di `tests/test_faktacuil_source_id.py` (termasuk Top 3 tetap gagal tanpa EN), run `P9udoZRaH6o` dan `q3QsqNQxqUc` sekarang dapat `transcript_id` dan lanjut.
- **Authority:** Akmal (chat 2026-11-12: "emang harus pake transkrip EN? kan emang source nya indo", "transcript indo itu buat faktacuil aja ya").

## D-057 — 2026-11-13 — Tema ilustrasi CTA `toilet`

- **Status:** accepted; branch `feat/cta-theme-toilet`, belum push/merge.
- **Masalah:** source FaktaCuil `6CzrwICt7Dk` (kenapa bule Eropa susah jongkok) nggak punya objek yang cocok dari 6 tema ilustrasi lama (`volcano`, `unicorn`, `honey`, `puppy`, `lion`, `shark`). Akmal nolak memilih tema cuma karena asetnya sudah ada dan minta objek yang nyambung topik.
- **Keputusan:** tambah tema `toilet` (kloset jongkok). Schema `CtaScene.theme` + `THEME_NOUNS_ID` (`kloset jongkok`, `toilet`), komponen besar `remotion/src/Toilet.tsx` (top3) dan stiker flat di `remotion/src/FaktaCuilStickers.tsx` (FaktaCuil). Gimmick yang dipakai: "apakah like-mu berubah jadi kloset jongkok?".
- **Pengaman:** tema tak dikenal tetap error lewat routing exhaustive, bukan fallback kartu teks; `data-toilet-*` dipasang di ilustrasi supaya tes markup membuktikan gambarnya, bukan label.
- **Verifikasi:** `tests/test_cta_illustration_policy.py` (tema `toilet` diterima, varian top3 `into a toilet` lolos), `remotion/tests/cta-scene.cjs` (11 kasus, determinisme frame, keramik/pijakan statis sementara air + flush bergerak), `tests/test_cta_scene.py` (71 tes lolos), `npx tsc --noEmit`, dan fixture render `out/toilet-fixture` (34 frame transform, 1080x1920) — dibaca vision sebagai kloset jongkok.
- **Authority:** Akmal (chat 2026-11-13: "skip, ganti ke 6CzrwICt7Dk", "saranin tema lain, jangan karena tema itu udah ada", "oke toilet").
## D-059 — 2026-11-15 — Tema ilustrasi CTA `cat` (kucing)

- **Status:** accepted; langsung di `master` (tanpa branch, sesuai koreksi Akmal).
- **Masalah:** source FaktaCuil `LVp0vwcAYl0` (kenapa kucing gampang nyelip ke celah sempit) nggak punya objek yang cocok dari tema lama, dan tema `puppy` bakal nyebut anak anjing di video kucing. Akmal pilih bikin tema kucing.
- **Keputusan:** tambah tema `cat` — schema `CtaScene.theme` + `THEME_NOUNS_ID` (`kucing`, `anak kucing`), komponen besar `remotion/src/Cat.tsx` (kucing oranye; ekor, telinga, kumis, kelopak mata bergerak dari frame) dan stiker flat 200x200 di `remotion/src/FaktaCuilStickers.tsx`. Gimmick yang dipakai: "apakah like-mu berubah jadi seekor kucing?".
- **Pengaman:** routing `const unsupported: never` tetap error untuk tema tak dikenal; `data-cat-*` dipasang di bagian bermakna supaya tes markup membuktikan gambar, bukan label.
- **Verifikasi:** `node tests/cta-scene.cjs` 12 kasus lolos (ekor/telinga/mata/kumis harus bergerak, badan + kaki statis), `npx tsc --noEmit` bersih, `tests/test_cta_illustration_policy.py` + `tests/test_cta_scene.py` 48 tes lolos.
- **Authority:** Akmal (chat 2026-11-15: "Bikin tema baru `kucing`").

## D-058 — 2026-11-13 — Panah pembuka FaktaCuil di shot pertama

- **Status:** accepted; langsung di `master` (tanpa branch, sesuai koreksi Akmal).
- **Masalah:** FaktaCuil sebelumnya nggak punya penunjuk visual sama sekali (validator nolak `point=true`, timeline membuang overlay), jadi penonton nggak langsung tahu objek yang dibahas di kalimat hook.
- **Keputusan:** FaktaCuil dapat **tepat 1 panah, hanya di shot pertama**, mulai `OVERLAY_DELAY_FRAMES` (6) selama maksimal `FAKTACUIL_ARROW_FRAMES` (48 frame) — selalu `type: "arrow"`, warna `#ff2a2a`, tanpa lingkaran. Posisi nunjuk subjek hasil OWLv2 dengan keyword **Inggris** dari `shots_plan` (`person squatting on the floor`), deteksi dibatasi 1 klip (`first_only=True`) supaya build nggak nambah 11x. Kalau subjek nggak kedeteksi atau kotaknya < 2% luas frame, panah pakai `FAKTACUIL_ARROW_BOX` (tengah frame) — panah tetap muncul. Shot pertama berupa background CTA = tanpa panah.
- **Kenapa bukan dari naskah:** kolom `queries`/`subject` FaktaCuil berbahasa Indonesia dan OWLv2 cuma paham Inggris; query Indonesia bikin deteksi nyangkut kotak kecil di pinggir frame.
- **Verifikasi:** `tests/test_faktacuil_timeline.py` (1 panah di shot 1, koordinat dari deteksi shot 1, fallback tengah, tanpa panah kalau auto_cta), `test_faktacuil_script.py` (validator tetap nolak `point=true`), pipeline test memastikan `overlay` dipanggil dengan `first_only=True`; render `6CzrwICt7Dk` menunjukkan panah nunjuk dua orang yang jongkok.
- **Authority:** Akmal (chat 2026-11-13: "faktacuil gua mau diawal panah selalu muncul, nunjuk konteks dari voice, hanya di shot awal saja").

## D-060 — 2026-11-21 — Brief v2: speed per shot, preview live, shot urut, kartu frame source

- **Status:** accepted; branch `fase-brief-v2`, belum push/merge.
- **Masalah:** brief lama dirender per kelompok (shot nggak urut 1..N), tombol preview baru ada kalau link udah punya file, dan FaktaCuil nyimpen 3 frame referensi per shot padahal shot-nya banyak. Nggak ada cara ngatur speed klip per shot.
- **Keputusan:** speed dipasang waktu fetch (approach A spec `2026-11-21-faktacuil-brief-cta-v2-design.md`): sumber dibaca `durasi shot × speed` detik lalu ffmpeg `setpts` memadatkannya ke durasi shot, jadi Remotion/blur/overlay nggak berubah. `end_s` tetap nggak dibaca fetch dan preview. Pilihan speed `0.5, 0.75, 1, 1.25, 1.5, 2`, disimpan sebagai `speed` di entry shot `links.json` (tanpa key = 1, foto diabaikan, hook `_continuous` tetap 1). Brief nge-render semua shot urut `index` dalam 1 kartu (label grup cuma info); tombol preview selalu ada dan aktif sendiri pas prefetch `siap`. Frame referensi FaktaCuil pindah ke 1 kartu dari shot `source.mp4`: 2 frame acak per shot pakai seed `video_id`, maksimal 60 shot yang nyebar rata sampai shot terakhir, `t` disimpan per frame, `narration_mode` ditulis ke `plan.json`. Top3 tetap `ref_frames` per shot.
- **Konsekuensi:** `_continues` di timeline ngenalin lanjutan link pakai durasi source (`durasi shot × speed`). Brief FaktaCuil nggak nolak run gara-gara `ref_frames` kosong; kartu frame yang kosong cuma nampilin pesan `--from plan`.
- **Verifikasi:** `uv run pytest -q` 874 passed, 6 failed (failure lama yang sama: 2 golden top3, panah FaktaCuil tanpa model, 2 overlay pipeline, node CTA tanpa `remotion/node_modules`); Ruff F/I bersih; `node --check` JS brief OK. Cek browser/HP belum dites, QA terpisah.
- **Authority:** Akmal (spec + plan brief v2, 2026-11-21).

## D-061 — 2026-11-21 — CTA FaktaCuil v2: opsional, `lucky`/`subscribe`/`emoji` + kuis

- **Status:** accepted; branch `fase-cta-v2`, belum push/merge. Implementasi Task 1–5 plan `docs/superpowers/plans/2026-11-21-faktacuil-cta-v2.md`.
- **Masalah:** CTA FaktaCuil wajib dan formatnya cuma gimmick like di tengah (`question`/`reveal`/`escape`/`escalate`). Akmal mau CTA opsional, format yang lebih jelas visualnya (like → muncul objek, subscribe, emoji), plus CTA-2 kuis hitung kata di akhir. Keyword klip juga harus English biar nyambung ke klip, bukan terjemahan Mandarin.
- **Keputusan:**
  - `cta_scene` FaktaCuil **opsional**. Format: `{"format": "lucky"|"subscribe", "theme": "<tema>"}` di tengah, atau `{"format": "emoji", "emoji": "<karakter>"}` di akhir. `cta_quiz = {"word", "answer"}` opsional di akhir; kombinasi valid: tanpa CTA, `lucky`, `subscribe`, `emoji`, kuis, `lucky`+kuis, `subscribe`+kuis. `emoji` nggak pernah digabung.
  - Aturan struktur ikut posisi CTA: tengah (`lucky`/`subscribe`) tetap butuh ≥1 beat salah kaprah + ≥2 beat jawaban (beat kuis nggak dihitung); akhir (`emoji`/kuis) atau tanpa CTA nggak dicek begitu.
  - Format lama (`question`/`reveal`/`escape`/`escalate`) dihapus. Naskah lama ditolak `check-script`/pipeline dengan pesan jelas (sebut "CTA v2"), file run dibiarin apa adanya.
  - Deteksi blok CTA pakai anchor like/subscribe/comment **plus kata penghubung**: `muncul*` cuma nambah beat objek setelah like, `emoji` cuma nambah lead-in sebelum anchor di CTA akhir. Beat kuis nggak pernah jadi anchor.
  - `CtaQuiz.answer` dihitung `check-script` (case-insensitive, kata utuh, kalimat kuis nggak dihitung); agent wajib isi angka yang sama, kalau beda ditolak dengan saran angka benar.
  - `FaktaCuilTheme`/`StickerTheme` dipisah dari tema top3, biar stiker baru FaktaCuil nggak ikut ke top3. Stiker baru: SVG di `FaktaCuilStickers.tsx`, literal di `types.ts`, `models.py`, dan `THEME_NOUNS_ID`.
  - `emoji` menerima karakter apa aja (nggak dibatasi `EMOJI`). Lottie Noto di-download ke `assets/emoji/`, divalidasi JSON-nya, disalin ke `runs/<id>/emoji/`, dan timeline pakai `emojiSrc`. Kalau nggak ada/HTML/offline: log `PERINGATAN` dan CTA pakai emoji statis — langkah hiasan nggak boleh bikin run gagal.
  - `queries` FaktaCuil English only: 2–4 per beat, ASCII. `queries_zh` diabaikan (tidak dicek, `plan.json` `zh` selalu kosong).
- **Pengaman:** schema strict `extra="forbid"`; validator `Script` memilih model `cta_scene` sesuai `narration_mode` (error menyebut alasan asli, lokasi `cta_scene.*`); top3 wajib `CtaScene` dan nolak `cta_quiz`; test top3 golden nggak di-regenerate; klik subscribe di timeline dan `SUB_CLICK` di Remotion sama-sama clamp ke durasi scene; `prepare_cta_emoji` nolak file non-Lottie sebelum masuk cache.
- **Verifikasi:** `uv run pytest -q` (cuma 3 gagal lama di luar scope), `tests/test_faktacuil_cta_v2.py`, `tests/test_cta_emoji.py`, `node remotion/tests/faktacuil-cta.cjs`, `node remotion/tests/cta-scene.cjs` (13 kasus top3 tetap), `npx tsc --noEmit -p .`. Render beneran per format belum (Task 7).
- **Authority:** Akmal, spec `docs/superpowers/specs/2026-11-21-faktacuil-brief-cta-v2-design.md` (disetujui chat 2026-11-21).

## D-062: FaktaCuil jadi channel aktif, VoiceStudio undi voice per video

- Akmal, 2026-11-22: berhenti produksi untuk MayzFact. Kalau channel nggak disebut, pakai FaktaCuil. CLI `run`, `login youtube`, dan `next-slot` mengikuti default itu. Mode dan rute upload run lama tetap mengikuti naskahnya.
- TTS baru pakai VoxCPM2 lokal, WAV, bahasa Indonesia untuk sintesis dan ASR. Pool: `Finn`, `vivian`, `tyo`, `rocky`, `rafiq`, `dakocan`. Undi sekali sebelum TTS, simpan di `tts-profile.json` untuk retry. Pilihan profil eksplisit tetap bisa lewat `faktacuil_voicestudio_voice`.
- Nggak ada fallback ke provider berbayar. Kalau ASR nggak cocok, simpan audio di cache dan hentikan step. Jangan mengubah naskah atau suara yang sudah terkunci.

## D-063: Judul upload baru FaktaCuil langsung sebut objek

- Akmal menyetujui judul spesifik tanpa emoji setelah perbandingan dengan ShortTime. Gantikan aturan judul D-053 saja. Deskripsi, hashtag, tags, kategori, bahasa, dan video yang sudah di-upload tetap.
- Aturan tanpa emoji dan metadata terkait diganti D-081 untuk upload baru; catatan historis ini bukan aturan aktif.

## D-064: Stiker CTA roda mobil untuk FaktaCuil

- Akmal memilih roda mobil dan narasi “subscribe jika berhasil” untuk run `IeeRKhqFYzI`.
- `wheel` hanya didukung CTA FaktaCuil. Stiker SVG menampilkan ban dan velg berputar; alur CTA serta tema Top 3 tetap.

## D-065: Dakocan keluar dari pool VoiceStudio FaktaCuil

- Akmal memilih take Finn default untuk `IeeRKhqFYzI` dan minta profil Dakocan dihapus. Pool baru: `Finn`, `vivian`, `tyo`, `rocky`, `rafiq`. Audio run lain tetap.

## D-066: FaktaCuil kembali ke ElevenLabs

- Akmal minta ElevenLabs (Eric, `eleven_v3`) jadi default untuk suara baru FaktaCuil. Ini mengganti default TTS D-062, bukan pilihan channel atau rute upload.
- Override speed 1× untuk semua Short berikutnya dibatalkan. Aturan render lama kembali, termasuk default ElevenLabs 1,1×. Render BMW yang sudah diunggah dan audio run lama tetap.

## D-067: Suara manual dari web ElevenLabs (opt-in)

- Akmal mau generate suara sendiri di web ElevenLabs (voice dan model dia yang pilih), karena API akun free nggak bisa pakai Voice Library dan Default voice dilaporkan dihapus 31 Desember 2026. Otomasi browser ke web ElevenLabs ditolak (Prohibited Use Policy §12).
- `faktacuil_tts_provider: "manual"` di `settings.local.json`. Step tts nulis `tts-request.txt`, berhenti exit 3, lalu nunggu `voice.upload.{mp3,wav,m4a}` dari brief mode suara atau ditaruh langsung. Whisper lokal (`openai/whisper-small`, `manual_asr_model`) bikin timing kata, dipasangin ke naskah pakai difflib; kurang dari 70% kata cocok = file ditolak.
- Diukur di `gu2M14rfRlU` (suara ElevenLabs asli): 64/64 kata, selisih start median 0,03 detik, p90 0,07 detik, ±70 detik di CPU. Default provider tetap ElevenLabs API (D-066). Spec: `docs/superpowers/specs/2026-11-23-manual-voice-design.md`.

## D-068: Naskah FaktaCuil cukup rewrite transkrip

- Akmal minta narasi mengikuti isi, urutan, dan pembatas klaim di transkrip. Agent nggak riset tambahan, fact-check eksternal, atau nambah disclaimer yang nggak ada di source.
- `check-script` tetap ngecek format dan overlap. Akmal review naskah final di chat sebelum tahap suara; approval konsep nggak menggantikan approval naskah.

## D-069: Caption FaktaCuil style "box" (opt-in buat tes)

- Akmal mau tes style caption neobrutalism dari referensi TikTok: satu potong kalimat tampil sekaligus (maks 2 baris), tiap kata kotak gelap, kata yang lagi diucapin jadi kotak lime miring + glow. Style 1 kata tetap default.
- Dipilih per video lewat `caption_style: "box"` di `script.json` (cuma FaktaCuil), biar bisa dibandingin retensinya sama video style lama. Field ini nggak ikut hash suara.
- 1 tampilan = 1 beat; beat panjang dibagi rata, maks 8 kata / 36 huruf. Timeline: `captionStyle: "faktacuil-box"` + `group` per caption.
- Revisi Akmal: font Arimo Bold (mirip Arial Bold di referensi), kata muncul satu per satu pas diucapin dengan pop cepat, kata pertama di tengah, baris geser halus ke kiri tiap ada kata baru, baris kedua bikin blok naik. Ukuran box 70% dari versi awal (font 45 px, lebar baris maks 630 px); font turun otomatis sampai 33 px kalau 1 tampilan lebih dari 2 baris. Spec: `docs/superpowers/specs/2026-11-27-caption-box-design.md`.

## D-070: Ikon like FaktaCuil jadi hati, caption 1 kata pakai Arimo

- YouTube ngganti tombol like Shorts dari jempol ke hati dan ngapus dislike (blog YouTube, 25 Juni 2026: "How we're updating the YouTube Shorts experience"). Revisi Akmal: pill + kursor mouse itu gaya desktop, padahal audiens rata-rata nonton di HP. Like FaktaCuil sekarang ilustrasi versi HP (`FaktaCuilLike.tsx`): tombol hati bulat kayak rail kanan Shorts + label "Suka", titik sentuh jari nge-tap, lalu hati ketekan dan mantul jadi merah, ring burst, partikel hati/titik, hati kecil melayang, "+1", dan ripple di titik tap. Alur dan timing (klik di kata pemicu, tahan 20 frame) tetap. Subscribe ikut versi HP (`FaktaCuilSubscribe.tsx`): baris avatar + @FaktaCuil + pill putih "Subscribe", di-tap jadi pill abu "Disubscribe" (label YouTube bahasa Indonesia, sama kayak "Suka") + lonceng goyang, ring, confetti. Titik sentuhnya sama kayak like (`TouchTap`). CTA MayzFact top3 (`CtaScene.tsx`) nggak diubah.
- Caption 1 kata waktu itu ganti ke Arimo Bold biar sama kayak `box`; keputusan font ini diganti D-072. Watermark tetap Fredoka.

## D-071: Audio klip per shot + mode SFX transisi

- Akmal mau beberapa shot ngeluarin suara asli klipnya. Brief sekarang punya checkbox Mute per shot video (default mute). Kalau di-uncheck, muncul Volume 0–200 % dan label volume BGM video ini (read-only, dihitung pakai rumus timeline `faktacuil_bgm_volume`).
- `links.json` nyimpen `volume` (fraksi) per shot. Fetch motong audio cuma buat shot itu (AAC, `atempo` buat speed ≠ 1, source tanpa audio tetap jalan). `clips.json` → timeline `Shot.volume` → `<Video volume>` di Remotion. Remotion 4.0.538 dukung volume > 1, dicek `volumedetect`: 150 % = +3,5 dB, 50 % = −6 dB.
- Radio "SFX transisi" per video (`transition_sfx`): `click_random` (default, perilaku lama), `click`, `none`. Yang diatur: `cut`/`extra_*`, `hook_cut`/`hook_extra_*`, `item_reveal`. Klik CTA dan SFX kustom per shot nggak ikut.
- Narasi nggak otomatis dikecilin (ducking) dan loudness audio klip nggak dinormalisasi. Spec: `docs/superpowers/specs/2026-11-28-shot-audio-design.md`.

## D-072: Balikin Fredoka untuk caption satu kata

- Akmal pilih Fredoka Bold lagi untuk default FaktaCuil satu kata. Mode `box` tetap Arimo Bold. Timing, animasi, ukuran, dan watermark nggak berubah. Render ulang pakai timeline lama; nggak perlu bikin ulang suara atau klip.

## D-073: Slot FaktaCuil pindah ke 12.00 & 17.00 WIB

- **Status:** diganti D-082.

- Akmal minta jam tayang FaktaCuil jadi 12.00 dan 17.00 WIB (sebelumnya 08.00 & 12.00, D-055). `faktacuil_slot_hours = (12, 17)`, tetap maksimal 2 video per hari.
- Data 3 Des 2026: median views 12 video jam 08.00 ±29rb, 7 video jam 12.00 ±28,5rb. 96% views dari feed Shorts, jadi jam tayang belum kelihatan ngaruh; ini keputusan Akmal, bukan hasil data.
- Video yang udah terjadwal nggak dipindah (geko 4 Des tetap 08.00). Slot MayzFact (01.00/04.00) nggak berubah.

## D-074: Keyword tren pencarian masuk metadata FaktaCuil

- "Penelusuran teratas" cuma ada di app YouTube Studio HP (tab Tren lama); di Studio desktop tab-nya udah jadi Riset tanpa daftar keyword, dan API juga nggak nyediain. Akmal nyalin keyword yang dia simpan ke `assets/channels/faktacuil/search-trends.txt` secara manual.
- Agent baca file itu pas nulis `upload.json`: keyword yang nyambung sama topik masuk tags, boleh juga ke judul/deskripsi kalau natural (Akmal 2026-12-03). Prioritasnya diganti D-075. Kata umum tanpa topik (kerjanya, beberapa, alasanmu) di-skip.
- Nggak ada perubahan code; validasi `upload.json` tetap.

## D-075: Keyword tren diutamain di judul, bukan tags

- Perbandingan data publik 3 Des 2026: FaktaBor nggak pakai tags sama sekali, tapi tetap punya video 9,4 jt views; ShortTime pakai tags generik. Tags kecil pengaruhnya ke distribusi Shorts.
- Keyword tren dari `search-trends.txt` yang nyambung sama topik sekarang diutamain masuk judul (maksimal 1, tetap natural), terus ikut di tags (Akmal 2026-12-03).

## D-076: Versi final FaktaCuil 60fps, klip diinterpolasi RIFE

- Akmal minta video 60fps semua, termasuk klip dari link, kayak "Optical flow" CapCut (2026-12-04). Spike: `minterpolate` ffmpeg belepotan di tangan dan objek cepat, RIFE (`rife-ncnn-vulkan` 20221029, model `rife-v4.6`) bersih dan jalan ±12 frame/detik di 1080×1920 (RTX 2050). Runner pakai GTX 1070, cukup lewat Vulkan, tanpa CUDA.
- Preview tetap 30fps biar cepat (Akmal: "kalo pas preview, render biasa aja biar ga lama"). Versi 60 cuma dibikin sekali setelah preview dioke: `mayzfact run <id> --from fetch --fps 60`. `--fps 60` cuma buat FaktaCuil dan harus bareng step fetch.
- Animasi tetap dihitung di satuan 30fps (pendekatan 1 pilihan Akmal). Timeline Python nggak berubah, terus `scale_frames` ngali 2 semua field frame dari allowlist, dan field mirip frame yang belum dikenal bikin error. Remotion pakai `useTimeBase()` (frame satuan 30, pecahan di 60fps). Efek intro/cut yang ditiru frame per frame ditahan 1/30 detik. Lottie emoji CTA dikasih `playbackRate` 1/2, karena `@remotion/lottie` pakai frame komposisi langsung.
- `final.mp4` nggak di-interpolasi (teks/grafis bakal melengkung). Yang diinterpolasi cuma klip video per shot pas fetch.
- RIFE nggak ketemu atau error: klip tetap 60fps pakai frame dobel, run nggak gagal. `clips.json` nyimpen `fps` dan `interpolated` per shot video, dan fetch nge-log satu baris ringkasan.
- Diverifikasi pakai test kesetaraan still: 168 pasang still 30fps di frame f vs 60fps di frame 2f identik (2 timeline FaktaCuil, caption kata + box, CTA like/subscribe/emoji, panah, intro, cut).

## D-077: `video_speed` cuma ke suara, video dirender 1×

- Akmal (2026-12-04): 1,1× itu buat suara aja, bukan video. Opsi speed di ElevenLabs nggak bisa dipakai, jadi dipercepat di pipeline.
- Step tts: setelah jeda dipotong, suara di-`atempo` sebesar `video_speed` (nada tetap), timing karakter dibagi speed, dan `tts.json` nyimpen `voice_speed`. Plan, timeline, dan BGM langsung pakai durasi final.
- Render: kalau `tts.json` punya `voice_speed`, render 1×, jadi klip nggak dipercepat dan nggak ada frame kebuang di 60fps. Run lama tanpa `voice_speed` tetap dipercepat di render kayak D-038.
- Audio mentah di `voice.incoming.*` nggak ditimpa (hasil cepat ditulis ke `voice.sped.*` dulu), jadi retry nggak mempercepat dua kali.
- Akibatnya ganti speed per run sekarang butuh suara diproses ulang (step tts), bukan cuma `--from render`. `max_shot_seconds` sekarang berlaku ke durasi final.

## D-078: FaktaCuil langsung 60fps, preview = final

- Akmal (2026-12-05): daripada render 2 kali (preview 30fps, terus final 60fps), preview langsung pakai versi final.
- Ukuran di Short bola golf (36CcGS7-3sI): preview 30fps ±4,3 menit (TTS-fetch-timeline ±3,2 + render/export ±1,1), final 60fps RIFE ±6,5 menit (fetch 275 dtk + render 118 dtk). Dua kali render ±11 menit, sekali 60fps ±6,5 menit.
- `run --fps` default `None`: FaktaCuil yang ikut step fetch jadi 60, selain itu 30 (Top 3 tetap 30, `--from timeline/render` ikut fps klip yang udah ada). `--fps 30` masih bisa buat preview kilat.
- Ganti D-076 bagian "preview tetap 30fps". Revisi klip sekarang lebih lama (fetch pakai RIFE), revisi timeline/caption tetap cepat.

## D-079: Emoji CTA FaktaCuil wajib animasi like YouTube

- Akmal (2026-12-06): emoji di CTA `emoji`/`emoji_question` harus benar-benar muncul pas penonton tekan like, jadi cuma boleh pakai animasi like bertema YouTube (redesign Okt 2025) yang cocok sama topik.
- Dasar: list 20 kategori Andreas Storm (dikutip Android Authority, The Verge) plus tes Akmal di Shorts: konten golf muncul bola golf, konten kucing muncul kucing. Tiap olahraga dapet bola/alatnya sendiri, jadi golf dan hockey ikut walau nggak ada di list 20.
- `YT_LIKE_EMOJI` di `mayzfact/faktacuil.py`: 💡 learning, 🎵 music, ✈️ travel, 🛞 motorvehicle, 🍴 cooking, 🐱 cat, 🐾 dog, 😂 comedy, 😱 horror, 📺 TV, 🏀 🏈 ⚽ 🏏 ⚾ 🎾 ⛳ 🏒 olahraga. Film, love, romance, thriller belum masuk karena bentuk animasinya belum kebukti.
- `check-script` nolak emoji di luar daftar. Model nggak diubah, jadi `script.json` run lama (🍯, 🐈‍⬛) tetap kebaca. Kecocokan topik tetap dicek waktu review naskah.

## D-080: MayzFact Top 3 dihapus, repo cuma FaktaCuil

- Akmal (2026-12-06): MayzFact Top 3 udah nggak dipakai, jadi dihapus total. FaktaCuil satu-satunya format dan channel.
- Kode yang dibuang: `narration_mode` `top3`, card countdown, tanda emoji/panah per beat (`marks`), CTA scene tema top3 + CTA playful, BGM mystery→main + riser, login/upload/slot channel MayzFact, komponen Remotion yang cuma dipakai top3, dan skill `bikin-short`.
- CLI tetap nerima `--mode faktacuil` dan `--channel faktacuil` biar perintah lama nggak rusak; nilai lain ditolak. `upload` cuma jalan buat run `narration_mode` `"faktacuil"`.
- File run FaktaCuil lama tetap kebaca: field `point`/`emoji`/`emoji_word`/`queries_zh`/`hook_queries` masih diterima, `shots_plan.json` tetap nulis field lama (null/kosong).
- Timeline FaktaCuil nggak nulis lagi key `countdown`/`emojis`/`transitions`/`flashes` yang dulu selalu kosong; isinya selain itu sama persis (dicek regen 7 run).
- 23 run Top 3 (`youtube.json`, `timeline.json`, `revisions/`) dihapus dari repo, masih ada di git history. Folder lokal + media-nya nggak dihapus.

## D-081: CTA emoji berpasangan dengan deskripsi bertema animasi like

- Disetujui Akmal (2026-12-09) setelah membandingkan ShortTime: deskripsi dipakai sebagai sinyal target animasi like. Ini dasar aturan operator dari pengamatan Akmal, bukan fitur API pemilih animasi atau klaim bahwa judul/category memicunya.
- Pilih target dari allowlist D-079 yang cocok dengan topik dominan. Anjing memakai tapak kaki 🐾, bukan 🐶. Kalau tidak ada target yang cocok, fallback 😂 dan deskripsi comedy meskipun topiknya jauh dari komedi; fallback 💡 lama tidak berlaku. 💡 tetap boleh untuk topik edukasi/sains yang cocok.
- CTA `emoji`/`emoji_question`: objek/reaksi narasi, `cta_scene.emoji`, tema deskripsi, dan hashtag harus satu target. Deskripsi bergaya ShortTime: frasa English bertema animasi + emoji terkait, baris kosong, lalu hashtag tema; bukan ringkasan video + emoji. Arahan final Akmal membatalkan gabungan hashtag: CTA emoji hanya memakai hashtag template target, tanpa blok fakta/topik/shorts/fyp/viral lama. Format non-CTA-emoji tetap. Template comedy dikunci persis: `Unexpected Laughs, Silly Moments & Everyday Humor 😂🤣 A Little Comedy to Make You Smile`, lalu `#comedy #funny #humor #laugh #funnymoments #comedyshorts`; jangan diubah lagi atau kembali memakai salinan ShortTime. Contoh/template semua target ada di `.agents/skills/bikin-faktacuil/references/youtube-like-metadata.md`; template baru bukan klaim sudah diuji di YouTube.
- Judul tetap Indonesia, Title Case, spesifik dan ditulis sendiri, maksimal 100 karakter. Akhiri satu dari ❓ (pertanyaan), ‼️ (pernyataan/peringatan tegas), atau ⁉️ (pertanyaan heran). Tanpa emoji lain atau hashtag. Ini mengganti larangan emoji D-063.
- Category upload baru menjadi Entertainment (`24`). Bahasa video tetap `id`; tags tetap Indonesia yang relevan ke isi, maksimal 450 karakter. Format deskripsi non-CTA-emoji tetap; tidak memaksa semua video punya CTA.
- Scope upload baru saja. Jangan migrasi run lama, ubah suara/render, atau edit video yang sudah di-upload tanpa permintaan. Metadata ditulis agent; validator/upload API yang sudah menerima emoji judul dan category eksplisit tidak perlu diubah.

## D-082: Slot FaktaCuil balik ke 08.00 & 12.00 WIB

- Akmal minta jam tayang FaktaCuil balik ke 08.00 dan 12.00 WIB (2026-12-11), mengganti D-073. `faktacuil_slot_hours = (8, 12)`, tetap maksimal 2 video per hari.
- **Status:** diganti D-095.
- Video yang udah terjadwal nggak dipindah otomatis; `next-slot` cuma ngisi slot kosong berikutnya.

## D-083: Brief klip dirombak, video source tetap kelihatan di HP

- Akmal minta (2026-12-14) tampilan brief klip dirombak total dan harus enak di HP maupun desktop. Yang paling bikin lambat: di HP dia harus buka-tutup fullscreen atau scroll ke atas tiap mau lihat video source. Akmal pilih opsi mini player.
- Video source cuma satu `<video playsinline>`, jadi ganti mode nggak motong pemutaran. Desktop (≥1024px): kolom kiri sticky dengan controls native. Di bawah 1024px ada 3 mode: mini 9:16 di pojok kanan bawah (tap = play/pause), besar (pita 55dvh dengan controls native), dan sembunyi (tinggal tab "Video" di pinggir). Mode terakhir disimpan di `localStorage` `brief-player-mode`. Tombol PiP cuma muncul kalau browser-nya support.
- Pas kolom teks/angka kefokus (keyboard HP kebuka), player, dock, dan strip shot minggir dulu.
- Reload habis Simpan, upload, atau pipeline selesai bawa detik video, posisi scroll, filter, dan panel yang kebuka lewat `sessionStorage` `brief-restore`.
- Tema terang dengan warna branding FaktaCuil, font sistem (Google Fonts dibuang). Akmal nyoba 2 versi gelap dulu (abu-abu hampir hitam, lalu navy) dan dua-duanya kerasa terlalu gelap, jadi pindah ke terang. Kuning brand `#ffc53d` buat tombol Simpan, ID run, nomor shot, dan pilihan yang kepilih. Komponen dibedain warnanya per fungsi: Paste biru, Upload hijau, Clear merah, preview dan putar narasi toska, kolom isian bergaris biru, badge Video biru, Foto hijau, grup kuning. Status warning oranye biar nggak ketuker sama kuning brand. Semua pasangan teks dicek kontrasnya minimal 4.5:1.
- Kartu shot: naskah, frame referensi, dan keyword di kiri; link dan alat klip di kanan (container query ≥720px); satu kolom di HP. Alat klip baru muncul setelah shot punya link. SFX kustom dilipat jadi ringkasan (`SFX: punch gaming · 0.8s`).
- BGM dan SFX transisi digabung jadi panel "Pengaturan video" yang ketutup default, ringkasannya di judul panel.
- Frame source nggak lagi di panel terpisah (Akmal minta ini setelah lihat versi panel). Tiap kartu shot nampilin 2–4 frame dari bagian source yang posisinya sebanding: shot di 30% durasi narasi dapet frame sekitar 30% durasi source. Shot CTA nggak ikut dihitung dan nggak dapet frame. Detik source ditulis di bawah tiap frame. Ini cuma perkiraan, karena naskah FaktaCuil ngikutin urutan source tapi tempo-nya beda. Kalau `source_shots` kosong, hint `--from plan` muncul sekali di atas daftar shot.
- Filter Bermasalah sekarang beneran ngitung (status error, atau OK dengan catatan). Sebelumnya hardcode 0.
- API server, `links.json`, dan format file lain nggak berubah.

## D-084: SFX transisi cuma habis hook & ganti kelompok, plus transisi habis hook

- Akmal (2026-12-14) ngerasa SFX di tiap ganti klip kebanyakan. Sekarang klik + SFX `extra_*` cuma bunyi di cut habis hook (shot pertama yang bukan beat 0) dan di cut yang kelompoknya ganti. Kelompok = `subject` per beat (dibawa ke beat berikutnya, CTA 1 kelompok), dihitung pakai `beat_groups` yang sama kayak plan/brief. Cut lain senyap. Radio "SFX transisi" di brief tetap ngatur jenis bunyinya (klik + random, klik aja, tanpa).
- Cut habis hook dapet 1 transisi dari `@remotion/transitions` 4.0.538, dipilih Akmal: `blurSlide` (dari kanan), `crossZoom`, `pushCut`. Diundi per video pakai `random.Random(<video id>)`, jadi render ulang hasilnya sama. Ditulis ke `timeline.json` sebagai `hookTransition: {type, from, durationInFrames}`.
- Transisinya 12 frame (0,4 dtk) dan berpusat di cut. 2 shot di batas hook dirender dalam `<TransitionSeries>` lokal (`HookTransitionShots.tsx`): shot lama +6 frame, shot baru mulai 6 frame lebih awal. Total durasi, suara, caption, dan shot lain nggak geser, dan semuanya muat di cadangan 0,2 dtk yang udah dipotong fetch. Run lama cukup `--from timeline`.
- Nggak ada transisi kalau cut habis hook itu lanjutan klip yang sama, salah satu shot-nya < 12 frame, atau `clips.json` nggak punya `beat` (SFX balik ke semua cut kayak dulu). Kalau browser render nggak support HTML-in-canvas, `blurSlide`/`crossZoom` jatuh ke `pushCut` biar render nggak gagal.

## D-085: CTA emoji pakai animasi like YouTube

- Akmal (2026-12-14) mau emoji CTA "tekan like maka muncul X" persis animasi like YouTube, bukan Lottie Noto. Yang diganti dua-duanya: tombol like dan stiker.
- Sumbernya Lottie resmi YouTube di `gstatic.com/youtube/img/lottie/custom_animated_like_icon/animated_like_<tema>_dark_<versi>.json` (ketemu dari `ytInitialData` halaman watch). Varian dark = ikon putih + aksen merah. Tiap file vektor 48×48, 60fps, 120 frame: f0 jempol outline → f4–46 ikon tema → jempol penuh.
- 17 tema dicek ada dan dikunci di `YT_LIKE_LOTTIE` (`faktacuil/emoji.py`). Animasi hoki nggak ketemu, jadi 🏒 dihapus dari `YT_LIKE_EMOJI`; topik hoki pakai fallback comedy (D-081). Template deskripsi dapet kolom nama animasi; hashtag tiap template udah ngandung nama tema YouTube-nya.
- File di-download ke `cache/yt-like/` (aset Google, repo public, jadi nggak di-commit), lalu di-copy ke `runs/<id>/emoji/` dan ditulis ke `ctaScene.likeSrc`. Render nggak butuh internet.
- Tombol like: lingkaran gelap, titik sentuh, "Suka", dan +1 tetap; hati diganti jempol YouTube yang main pas di-tap. Efek khusus hati dibuang di mode ini. Stiker: ikon tema di lingkaran gelap semi-transparan + drop shadow (Akmal minta animasinya pasti kelihatan di video), main f4→f24 lalu ditahan. Bola olahraga di animasi YouTube masih terbang di pojok kanvas pada f24, jadi stiker digeser per tema biar ikonnya di tengah lingkaran (`STICKER_CENTER` di `remotion/src/ytLike.ts`, diukur dari render lottie-web); tombol like tetap pakai bingkai asli YouTube. Frame Lottie dihitung manual (`<Freeze>`), jadi 30fps dan 60fps sama.
- Hiasan: offline, file rusak, atau emoji di luar tabel → tanpa `likeSrc`, CTA balik ke hati + Noto.

## D-086: Blur teks klip default mati

- Akmal (2026-12-14) minta blur teks (D-038 no. 4) defaultnya mati.
- `Settings.text_blur = False`: `real_deps` nggak masang step `textblur`, jadi `timeline.json` nggak punya `blurs` dan RapidOCR nggak jalan. Nyalain lagi per PC lewat `settings.local.json` (`"text_blur": true`).
- Run lama yang `timeline.json`-nya udah punya `blurs` tetap ke-blur sampai di-rebuild `--from timeline`.

## D-087: Transisi + SFX klik cuma habis pengantar & masuk CTA akhir

- Akmal (2026-12-15): `pushCut` nggak kelihatan sama sekali di video (cuma zoom 4% + flash 2 frame), dan klik bunyi di 8 cut padahal animasinya cuma 1. Klik harus barengan animasi transisi, dan cuma di 2 tempat.
- `cutTransitions` (ganti `hookTransition`, D-084): cut ke shot pertama habis kalimat pengantar (beat pertama yang ditutup `.?!`) dan cut ke shot pertama CTA akhir (CTA emoji). CTA tengah nggak dapet transisi. Cut lain hard cut, tanpa bunyi.
- Tipe `blurSlide`/`crossZoom` acak per seed, 0,5 dtk (15 frame di 30fps, 30 frame di 60fps) berpusat di cut. Akmal sempat coba 0,8 dtk, lalu minta 0,5. `pushCut` dibuang.
- Efeknya CSS biasa (transform + blur), bukan `@remotion/transitions` HTML-in-canvas: versi canvas sempat ke-capture sebelum ke-paint, jadi ada 1 frame shot baru nyelip tanpa efek.
- Transisi makan durasi klip: shot lama freeze di frame terakhirnya, shot baru freeze di frame pertamanya sampai cut. Footage shot baru nggak geser, jadi shot berikutnya yang lanjutin klip yang sama tetap nyambung (dulu shot baru mulai 0,2 dtk lebih awal, jadi pas pindah ke lanjutannya video mundur).
- Dilewat kalau naskah/beat nggak ada, cut lanjutan klip yang sama, shot di sekitar cut < 0,5 dtk, atau dua cut nempel di shot yang sama.
- Timeline lama yang masih punya `hookTransition` tetap kebaca di Remotion.

## D-088: CTA emoji: satu animasi like YouTube di tengah, tombol hati, SFX like bukan klik mouse

- Akmal (2026-12-15): emoji tema muncul dua (jempol like YouTube di tombol ikut nampilin ikon tema, plus stiker di lingkaran gelap). Mau satu animasi emoji YouTube gede di tengah tanpa lingkaran, tombol like hati lagi, dan bunyi tap like jangan klik mouse. Berlaku mulai short berikutnya; video golf rFN34IMjt38 yang udah ke-upload nggak diubah.
- `likeSrc` (D-085) tetap dipasang, tapi cuma dipakai stiker. Tombol like selalu hati + burst, nggak pernah jempol YouTube.
- Stiker YouTube tanpa backdrop lingkaran, cuma drop shadow. Ukuran + posisi tetap kayak D-085 (Lottie 600px, `top` 1030); Akmal nggak mau digedein.
- SFX tap like: `assets/sfx/like-pop.mp3`, dibikin sendiri (sine naik 420→1100 Hz + chime G6/C7, 0,62 dtk, peak -3 dB, tanpa hening depan) jadi aman lisensi. Event `like` di `sfx.json`, volume 0,7, tanpa lead. Subscribe tetap klik mouse. `sfx.json` tanpa `like` balik ke klik.

## D-089: CTA akhir `emoji_subscribe`, tanpa stiker baru

- Akmal (2026-12-26) minta CTA like + subscribe di akhir video, pakai animasi like YouTube yang udah ada. Stiker buatan sendiri nggak perlu lagi buat CTA baru.
- Format `emoji_subscribe`: 1–2 beat terakhir, ajakan like lalu `subscribe`. Emoji ikut `YT_LIKE_EMOJI`; ikonnya tahan sampai video habis, tombol Subscribe muncul di posisi tombol like.
- `lucky`/`subscribe` (CTA tengah) dan stikernya nggak dihapus karena masih dipakai run lama.

## D-090: Volume narasi disamain otomatis, BGM selalu di bawahnya, download resolusi tertinggi

- Akmal (2026-12-26): suara narasi yang pelan harus otomatis setara volume biasanya, dan BGM nggak boleh lebih tinggi dari narasi.
- Step tts ngukur narasi setelah potong jeda + speed, lalu nyamain ke -19,5 LUFS (rata-rata 8 video sebelumnya). Naik maksimal 15 dB, puncak ditahan limiter di -1 dBFS. Selisih di bawah 0,5 dB dibiarkan. Run yang `voice.mp3`-nya udah ada nggak diubah.
- BGM tetap disamain ke Bully 6%, tapi sekarang minimal 4 dB di bawah narasi. Rude Boy (+8 dB, permintaan lama) jaraknya 4,5 dB, jadi volumenya nggak berubah.
- Download yt-dlp ambil resolusi tertinggi, lalu bitrate tertinggi, tanpa batas 1080p. File lama di `cache/manual` nggak di-download ulang.

## D-091: CTA default `emoji_subscribe`

- Akmal (2026-12-26): CTA default naskah baru jadi like + subscribe di akhir (`emoji_subscribe`, D-089), termasuk kalau CTA di source formatnya beda.
- Format lain, kuis, atau tanpa CTA cuma kalau Akmal minta. `cta_scene` tetap opsional di kode, jadi run lama nggak berubah.
- Deskripsi YouTube `emoji_subscribe` ikut template tema emoji (D-081), sama kayak `emoji`/`emoji_question`.

## D-092: Tag `[cheerful, energetic]` di teks suara manual

- Akmal (2026-12-26): mulai naskah berikutnya, teks buat di-paste ke ElevenLabs diawali `[cheerful, energetic]`. Voice pilihannya sekarang Finn (`zmTMXWr9TzPTCLvo0Uqr`), menggantikan Rafiq.
- Tag cuma ditambahin ke `tts-request.txt` (provider `manual`). `script.json`, caption, dan pencocokan Whisper tetap pakai naskah tanpa tag. Jalur API ElevenLabs nggak berubah.

## D-093: Hook judul FaktaCuil yang singkat

- Akmal (2026-12-26): inti judul Shorts adalah **hook** yang bikin orang ingin lanjut nonton, bukan ringkasan atau sekadar judul pendek. Target maksimal 40 karakter termasuk satu emoji penutup; 100 karakter adalah batas teknis YouTube.
- Objek atau aksi spesifik boleh dipakai untuk menguatkan hook, bukan rumus wajib. Akmal memilih `Orang Ini Masuk Tungku demi Roti‼️` karena hook-nya pas. Judul video terjadwal diubah tanpa mengubah jadwal atau metadata lain.

## D-094: CTA default `emoji_question`, tanpa subscribe

- Akmal (2026-12-31): CTA akhir tanpa subscribe jadi default naskah baru, menggantikan `emoji_subscribe` (D-091). Kalimatnya "Lalu mengapa muncul [objek]" / "saat kamu menekan tombol like?".
- `emoji_subscribe` tetap ada, dipakai cuma kalau Akmal minta. Kode dan run lama nggak berubah.

## D-095: Maksimal 1 video per hari, slot 09.00/12.00/19.00 WIB

- Akmal (2026-12-31): maksimal satu upload per hari, jamnya 09.00, 12.00, 19.00 WIB. Jamnya nggak digilir: `next-slot` selalu ambil jam paling awal yang masih bisa dipakai di hari yang belum ada videonya. Mengganti D-082.
- Dua video yang masih terjadwal ikut dipindah: `VxLiADlVkc8` ke 2027-01-01 09.00 dan `1vYWAJdL6mQ` ke 2027-01-02 09.00.

## D-096: Upload Reels ke Halaman Facebook lewat API resmi

- Akmal (2026-12-31): video tanpa CTA juga di-upload ke Halaman Facebook lewat API, maksimal 1 video per hari dengan slot D-095. Jadwal Facebook dihitung terpisah dari YouTube (`next-slot --to facebook`).
- Short baru tanpa CTA otomatis di-upload ke Facebook habis upload YouTube sukses. Short dengan CTA cuma ke YouTube.
- Video dengan CTA like/subscribe nggak dipakai apa adanya, karena efek emoji pas like cuma ada di YouTube.
- Caption ditulis di `runs/<id>/facebook-caption.txt`: ringkasan fakta, pertanyaan, 3-5 hashtag. Template metadata YouTube nggak dipakai.
- Token Halaman disimpan di `.env` (`FACEBOOK_PAGE_TOKEN`) lewat `faktacuil login facebook`. App Meta harus Live, kalau nggak Reels-nya cuma kelihatan sama orang yang punya role di app.

## D-097: Short dengan CTA akhir ikut ke Facebook dalam versi potong

- Akmal (2027-01-01): Short dengan CTA like/subscribe di akhir otomatis ikut di-upload ke Reels Facebook tanpa kalimat CTA-nya. Versi YouTube tetap utuh. Mengganti aturan "Short dengan CTA cuma ke YouTube" di D-096.
- Versi potong = `runs/<id>/facebook.mp4`, dirender ulang dari timeline yang dipotong. Master nggak dipotong langsung, karena klik transisi ke CTA mulai sebelum titik potong dan musiknya bakal putus mendadak.
- CTA di tengah nggak dipotong karena narasi dan musiknya jadi loncat. Short itu tetap cuma ke YouTube.
