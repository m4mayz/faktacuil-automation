---
name: bikin-faktacuil
description: Bikin 1 video YouTube Shorts format FaktaCuil (fakta unik bahasa Indonesia, channel FaktaCuil, `narration_mode` "faktacuil") dari video source Inggris sampai final.mp4 dan upload terjadwal ke channel FaktaCuil. Pakai kalau Akmal minta bikin video atau Short baru.
---

# Bikin FaktaCuil

Satu-satunya format pipeline faktacuil (D-051, D-080): satu video satu fakta, bahasa Indonesia santai, 20–30 detik. Aturan umum di `AGENTS.md` (Keamanan, Biaya, Review video) tetap berlaku.

Alurnya:

source → **[agent tulis naskah]** → **[Akmal review naskah]** → suara → plan → **[Akmal isi link]** → fetch → timeline → render → **[Akmal cek preview]** → versi final 60fps → metadata → upload ke channel FaktaCuil

Jangan lompatin checkpoint. Di tiap checkpoint, berhenti dan bilang ke Akmal persis apa yang harus dia lakuin.

## Ciri format

- Naskah wajib `"narration_mode": "faktacuil"`. Tanpa itu pipeline nolak.
- Source video Inggris atau Indonesia. Agent nulis ulang ke bahasa Indonesia santai.
- Visual: intro + SFX hook di detik 0, 1 panah di shot pertama, 1 transisi `@remotion/transitions` di cut habis hook (`blurSlide`, `crossZoom`, atau `pushCut`, diundi per video ID; D-084), SFX transisi cuma habis hook dan pas kelompok shot ganti. Blur teks klip default mati (D-086), nyala cuma kalau `text_blur: true` di `settings.local.json`. Nggak ada emoji per beat.
- Caption default 1 kata pakai Fredoka Bold (D-072), kata `keyword` kuning (`#FFC53D`). Mode opt-in `"caption_style": "box"` tetap Arimo Bold (D-069), lihat di bawah `cta_quiz`.
- Watermark bawaan render: logo + nama FaktaCuil di tengah atas, opacity 64%, tanpa pill.
- CTA opsional (D-061): `lucky`/`subscribe` di tengah, `emoji`/`emoji_question`/`emoji_subscribe` di akhir, atau kuis hitung kata di akhir. Kuis bisa digabung dengan CTA tengah, bukan CTA emoji.
- BGM 1 lagu sepanjang video, dari folder lokal.
- Suara ElevenLabs voice Eric, slot tayang 09.00/12.00/19.00 WIB (1 video per hari), upload ke channel FaktaCuil.

## 1. Source

```bash
uv run faktacuil run <url atau id> --no-render
```

Run pertama bikin `runs/<id>/source.json` (transcript + durasi) dan `source.mp4`, terus berhenti dengan exit 3 "Naskah belum ada". Kalau `runs/<id>/` udah ada, perintah yang sama ngelanjutin video itu, nggak mulai dari awal. `--mode faktacuil` masih diterima (cuma nilai itu). Transkrip Indonesia asli dicoba dulu.

Transkrip asli Indonesia tetap disimpan di `source.json` field `transcript_id`; kosong kalau videonya nggak punya (D-052).

Kalau source-nya Top N, boleh ambil **1 item** aja; semua fakta di naskah harus dari item itu. Frame referensi brief diambil dari `source.mp4` di step plan.

## 2. Tulis naskah

Agent nulis `runs/<id>/script.json`. Kalau `transcript_id` nggak kosong, tulis dari teks Indonesia itu dan `check-script` ngebandingin overlap 4-gram ke teks itu (tulis ulang, jangan nyalin kalimat asli); kalau kosong, pakai `transcript` Inggris kayak biasa. Aturan isi: tiap beat harus punya dasar kalimat di source, jangan nambah fakta, angka, atau perbandingan, jangan ngerasin klaim ("can/may/some" tetap "bisa/mungkin/sebagian"), dan pertahankan kata pembatas source. Terjemahan nggak boleh nambah apa pun.

**Rewrite saja.** Pakai transkrip yang dipilih sebagai satu-satunya rujukan narasi. Jangan riset tambahan, fact-check klaim, ganti angle buat membantah source, atau sisipkan "katanya" dan "belum terverifikasi" kalau pembatas itu nggak ada di source. Ringkas dengan kata baru tanpa mengubah isi atau urutan.

**Bahasa.** Indonesia santai: `nggak`, `udah`, `banget` boleh. Jangan maksa slang. Kata teknis yang biasa dipakai orang Indonesia tetap dipakai.

**Struktur.** Ikut posisi CTA:

- **CTA tengah (`lucky`/`subscribe`):** hook → salah kaprah (minimal 1 beat) → CTA 1–3 beat → jawaban minimal 2 beat. CTA-2 kuis (kalau ada) di beat paling akhir dan nggak dihitung sebagai beat jawaban.
- **CTA akhir (`emoji`, `emoji_question`, `emoji_subscribe`, kuis) atau tanpa CTA:** hook → isi bebas. Nggak ada cek salah kaprah atau jumlah beat jawaban. Blok emoji (1–2 beat) dan beat kuis wajib ada di akhir.

Kata pembuka "Padahal…"/"Ternyata…" cuma pola; kode nggak ngecek, jadi boleh divariasi. Hook juga bebas: satu-satunya patokan cuma ≤10 kata per beat.

**Aturan yang dicek `check-script`** (pesannya English):

| Aturan | Isi |
| --- | --- |
| F3 | CTA opsional: `cta_scene` diisi = harus ada blok CTA; `cta_scene` kosong = jangan ada kata `like*`/`subscribe`/`komen`/`komentar`/`comment` di beat mana pun. Detektor blok pakai kata-kata itu sebagai anchor (nggak harus ajakan like), jadi "like" biasa pun bisa dianggap CTA. Kata `emoji` sendiri bukan anchor; dia cuma nempel ke blok yang udah ada. |
| F4 | `lucky`/`subscribe`: blok CTA 1–3 beat + minimal 1 beat salah kaprah sebelumnya. |
| F5 | `lucky`/`subscribe`: minimal 2 beat jawaban setelah CTA (beat kuis nggak dihitung). |
| F6 | Tepat 1 ajakan like Indonesia ("tekan/pencet/klik/kasih like", "tekan tombol like"; `emoji_question` pakai "menekan [tombol] like"). Nol `komen`/`komentar`/`comment`. `subscribe` cuma boleh di format `subscribe`/`emoji_subscribe` dan harus **setelah** ajakan like. |
| F7 | `lucky`/`subscribe` wajib `muncul*` + nama objek tema; `subscribe` wajib kata `subscribe`. `emoji` tetap wajib kata `emoji`. `emoji_question` pakai "Lalu mengapa … saat kamu menekan [tombol] like?" tanpa wajib menyebut `emoji` atau `muncul`. `emoji_subscribe` wajib kata `subscribe`. Semua format emoji pakai 1–2 beat paling akhir; `emoji` dan `emoji_question` tutup dengan `?`. |
| F8 | Beat CTA dan beat kuis: `subject` kosong, `point` false, tanpa `keyword`. |
| F9 | Semua beat: `point` false, `emoji` dan `emoji_word` kosong. |
| F10 | `keyword` (kalau diisi) 1 kata yang ada di teks beat itu, bukan di beat CTA/kuis. |
| F11 | Jumlah kata total di rentang (lihat bawah). |
| kuis | `cta_quiz` dan beat kuis harus muncul bareng; beat kuis terakhir, nyebut `cta_quiz.word`, kata itu diucapin minimal 2x sebelum kuis, dan `answer` sama dengan hasil hitungan. `emoji` nggak boleh digabung kuis. |
| queries | Minimal 2 query English per beat, ASCII only. `queries_zh` diabaikan. |
| umum | ≤10 kata per beat, foto 15–45% beat, overlap 4-gram dengan source ≤15%. |

**Default `emoji_question` (D-094).** Naskah baru langsung pakai CTA like di akhir tanpa subscribe: "Lalu mengapa muncul [objek]" / "saat kamu menekan tombol like?" Emoji ikut topik, fallback 😂 ("emoji ketawa"). CTA source yang formatnya beda ikut diganti ke ini. Format lain (termasuk `emoji_subscribe`), kuis, atau tanpa CTA cuma kalau Akmal minta.

**CTA opsional (D-061).** Kombinasi yang valid: tanpa CTA; `lucky`; `subscribe`; `emoji`; `emoji_question`; `emoji_subscribe`; kuis; `lucky`+kuis; `subscribe`+kuis. Semua format emoji nggak digabung CTA lain, termasuk kuis.

| format | posisi | contoh kalimat | kata kunci wajib | visual |
| --- | --- | --- | --- | --- |
| `lucky` | tengah | "tapi sebelum lanjut coba tekan like, jika beruntung bisa muncul madu" | ajakan like + `muncul` + nama objek tema | tombol hati HP di-tap → hati merah + burst (D-070) → stiker objek |
| `subscribe` | tengah | "tapi sebelum lanjut coba tekan like, nanti muncul madu, subscribe jika berhasil" | ajakan like + `muncul` + nama objek + `subscribe` **setelah** ajakan like | tombol hati HP di-tap → stiker → baris avatar + @FaktaCuil + pill putih "Subscribe" di-tap → "Disubscribe" |
| `emoji` | akhir, satu-satunya CTA | "tapi mengapa ada emoji kucing saat tekan like?" | `emoji` + `tekan like` + diakhiri `?` | tombol like di-tap → animasi like YouTube (jempol → ikon tema) → ikon tema besar (D-085) |
| `emoji_question` | akhir, satu-satunya CTA | "Lalu mengapa kucing muncul saat kamu menekan like?" | `Lalu mengapa … saat kamu menekan [tombol] like?` | klik di kata pertama yang nyebut emoji setelah `mengapa` (mis. `roda` di "muncul roda mobil", `emoji` di "ada emoji kucing"), kalau nggak ada baru di kata `like`; emoji sesuai topik muncul bersamaan |
| `emoji_subscribe` | akhir, satu-satunya CTA | "Coba tekan like, nanti muncul pesawat, subscribe kalau berhasil." | ajakan like + `subscribe` **setelah** ajakan like | tombol hati di-tap di kata `like` → animasi like YouTube, tahan sampai habis → tombol Subscribe di-tap di kata `subscribe`. Tanpa stiker (D-089) |
| kuis (CTA-2) | akhir | "nah coba tebak berapa kali aku bilang kardus" | `berapa kali aku bilang` + kata target | caption biasa, tanpa visual tambahan |

Pecah CTA kalau lebih dari 10 kata per beat. Contoh pembagian beat:

- `lucky`: "Tapi sebelum lanjut, coba tekan like," / "jika beruntung bisa muncul madu."
- `subscribe`: "Tapi sebelum lanjut, coba tekan like," / "nanti muncul madu," / "subscribe jika berhasil."
- `emoji`: "Tapi mengapa ada emoji kucing" / "saat tekan like?"
- `emoji_question`: "Lalu mengapa kucing muncul" / "saat kamu menekan like?"
- `emoji_subscribe`: "Coba tekan like, nanti muncul pesawat," / "subscribe kalau berhasil."

Untuk CTA tengah, beat yang nyebut `muncul` ada setelah ajakan like. Untuk `emoji` lama, lead-in yang nyebut `emoji` ada sebelum "tekan like". Lead-in `emoji_question` cukup mulai dengan "Lalu mengapa". Kalau pakai `subscribe`, taruh setelah ajakan like.

`cta_scene` opsional:

```json
"cta_scene": {"format": "lucky", "theme": "honey"}
"cta_scene": {"format": "subscribe", "theme": "honey"}
"cta_scene": {"format": "emoji", "emoji": "🐱"}
"cta_scene": {"format": "emoji_question", "emoji": "🐱"}
"cta_scene": {"format": "emoji_subscribe", "emoji": "✈️"}
```

`cta_quiz` opsional (sendiri atau bareng `lucky`/`subscribe`):

```json
"cta_quiz": {"word": "kardus", "answer": 2}
```

- `answer` = jumlah kata `cta_quiz.word` sebelum beat kuis. Hitung manual, `check-script` yang mastiin (case-insensitive, kata utuh; "kardusnya" atau "kardus-kardus" nggak ikut, kalimat kuis sendiri nggak dihitung).
- `emoji` di semua format emoji wajib salah satu animasi like bertema YouTube (D-079, D-081, `YT_LIKE_EMOJI` di `faktacuil/faktacuil.py`): 💡 edukasi/sains, 🎵 musik, ✈️ travel/tempat, 🛞 kendaraan, 🍴 masak/makanan, 🐱 kucing, 🐾 tapak kaki anjing, 😂 komedi, 😱 horor, 📺 TV, dan bola/alat tiap olahraga (🏀 🏈 ⚽ 🏏 ⚾ 🎾 ⛳). Hoki 🏒 nggak dipakai karena animasinya nggak ada (D-085). Pilih yang cocok sama topik dominan Short; kalau tidak ada yang cocok, fallback **😂**, bukan 💡. Jangan menganggap semua video fakta otomatis bertema 💡. Objek/reaksi di kalimat CTA harus sama dengan target (kucing ↔ 🐱, tapak kaki anjing ↔ 🐾, ketawa ↔ 😂). Deskripsi dan hashtag wajib mengikuti target yang sama, termasuk template comedy untuk fallback meski topiknya berbeda. Ikuti [pasangan CTA dan metadata](references/youtube-like-metadata.md). `check-script` mengecek allowlist; kecocokan topik, CTA, dan deskripsi dicek agent.
- Format `question`/`reveal`/`escape`/`escalate` udah dihapus. `emoji_question` format baru yang terpisah, bukan nama baru untuk `question` atau `emoji`.

`caption_style` opsional (D-069). Pakai cuma kalau Akmal minta tes style ini:

```json
"caption_style": "box"
```

- `"word"` (default): caption 1 kata kayak biasa. `"box"`: 1 tampilan per beat (beat panjang dibagi rata, maks 8 kata/36 huruf), kata muncul satu per satu (font Arimo Bold) di kotak gelap, kata yang lagi diucapin jadi kotak lime miring. Huruf ikut naskah, bukan kapital.
- Nggak ngaruh ke suara. Ganti style run yang udah ada cukup ubah field ini terus `faktacuil run <id> --from timeline --no-render`, lalu render.
- Objek stiker harus salah satu dari tema di bawah. Nggak ada yang cocok = jangan bikin stiker baru, pakai format emoji akhir (D-089). Stiker baru cuma kalau Akmal minta.

| theme | nama objek di kalimat CTA |
| --- | --- |
| `volcano` | `gunung berapi`, `gunung meletus`, `gunung api` |
| `unicorn` | `unicorn` |
| `honey` | `madu` |
| `puppy` | `anak anjing`, `anjing` |
| `lion` | `singa` |
| `shark` | `hiu`, `ikan hiu` |
| `toilet` | `kloset jongkok`, `toilet` |
| `cat` | `kucing`, `anak kucing` |
| `zebra` | `zebra`, `zebra cross` |
| `wheel` | `roda mobil`, `ban mobil` |
| `chili` | `cabai`, `cabe` |
| `golfball` | `bola golf` |

**Stiker baru.** Kalau objek nggak cocok sama tema yang ada, STOP sebelum render dan kerjain dulu:

1. Komponen SVG 200x200 di `remotion/src/FaktaCuilStickers.tsx` + `case` di `Sticker`.
2. Literal tema di `StickerTheme` (`remotion/src/types.ts`).
3. Literal tema di `FaktaCuilTheme` (`faktacuil/models.py`).
4. Nama Indonesia di `THEME_NOUNS_ID` (`faktacuil/faktacuil.py`).
5. Cek pakai `uv run pytest tests/test_faktacuil_cta_v2.py`, `cd remotion && npx tsc --noEmit -p .`, dan `npx remotion still` buat lihat gambarnya.

**Per beat.**

- `keyword`: 1 kata yang ditekankan (caption-nya kuning), isi di ±1 dari 3 beat, bukan beat CTA/kuis. Kata yang dipilih sering bukan subjek ("ternyata", "aman"). Tanda hubung boleh (`kupu-kupu`).
- `point` selalu false, `emoji` dan `emoji_word` selalu kosong.
- `subject`: hewan/objek yang dibahas, kosong di beat CTA dan beat kuis.
- `queries`: minimal 2 query bahasa Inggris (ASCII) per beat; panduannya 2–4 query (`check-script` cuma ngecek minimal 2), nyebut hal yang beneran keliatan di kalimat beat itu (subjek + aksi/objek). Contoh beat "Padahal kardus itu sempit dan nggak empuk" → `cat squeezing into small cardboard box`, bukan cuma `cat`. Beat CTA juga wajib punya `queries`: isi background yang cocok sama kalimat CTA (shot CTA minta link di brief kayak shot lain, D-053). `queries_zh` nggak dipakai (diabaikan).
- `hook_queries` nggak usah diisi (field lama, diabaikan).
- Beat pertama otomatis jadi video.

**Panjang.** Kata CTA ikut dihitung. Rumusnya `kata = detik_final × video_speed × FAKTACUIL_RAW_WPS` (2.27, dari sampel Eric). Default suara ElevenLabs dipercepat **1,1×** di step tts, videonya tetap 1× (D-077), target **62 kata, rentang 50–74**. Pakai angka yang diprint `check-script` ("target T") kalau beda.

Selesai nulis:

```bash
uv run faktacuil check-script <id>
```

`OK` berarti cek format, jumlah kata, dan overlap lolos. Cocokkan isi tiap beat dengan transkrip, bukan dengan sumber luar, sebelum kirim naskah ke Akmal.

## 3. Checkpoint: Akmal review naskah

Kirim naskah final persis seperti yang bakal dibacain, per beat beserta dasar dari transkrip, `queries`, dan `keyword` caption. Beat CTA dasarnya "CTA gimmick" (kalau ada). Buat format emoji, cek target di allowlist D-079, cocok topik atau fallback 😂 sesuai D-081, sama dengan objek/reaksi di kalimat, dan punya pasangan tema deskripsi di [referensi metadata](references/youtube-like-metadata.md). **Tunggu Akmal okein versi naskah ini** sebelum bikin suara atau buka brief upload audio. Kalau naskah direvisi, kirim ulang dan tunggu approval baru. Approval angle atau konsep nggak cukup.

## 4. Suara dan plan

```bash
uv run faktacuil run <id> --no-render
```

Exit 1: baca pesan error-nya, lapor ke Akmal. Jangan retry berkali-kali.

- TTS baru pakai ElevenLabs dengan voice Eric (`cjVigY5qzO86Huf0OWal`), model `eleven_v3`, tanpa delivery tag. Butuh `ELEVENLABS_API_KEYS`. Kalau gagal, laporkan error; jangan fallback ke VoiceStudio.
- Kalau `settings.local.json` berisi `"faktacuil_tts_provider": "manual"` (D-067): run berhenti exit 3 "Nunggu suara" dan nulis `runs/<id>/tts-request.txt`, yaitu naskah diawali tag `[cheerful, energetic]` (D-092; tag jangan ditulis di `script.json`). Jalanin `uv run faktacuil brief <id>` (mode suara), kasih link-nya ke Akmal. Dia paste teks di web ElevenLabs, generate, terus upload di halaman itu. Setelah Akmal bilang udah, jalanin lagi `uv run faktacuil run <id> --no-render` dan matiin brief. Kalau error "nggak cocok sama naskah", minta Akmal cek file-nya; jangan ubah naskah buat nyocokin suara.
- VoiceStudio sudah dihapus total (2026-11-25): jangan pasang ulang, jangan jalankan launcher-nya, jangan pakai port 3900. Kalau audio run lama sudah ada, pakai ulang; jangan ganti provider atau buat suara baru tanpa izin.
- Jangan generate ulang suara, dan jangan hapus `voice.mp3`/`script.json` tanpa izin Akmal.
- Log `[tts] FaktaCuil estimasi final …` ngasih peringatan kalau estimasi di luar 20–30 detik. Audio tetap disimpan; jangan regenerate atau ubah speed otomatis.
- Plan nggak bikin segmen hook. Shot maksimal 3 detik (`faktacuil_max_shot_seconds`, D-053), jadi biasanya 1 beat = 1 shot. Kalau beberapa shot pakai link yang sama, isi Mulai beda-beda biar dapet adegan lain.

Exit 3 "Nunggu input" = plan udah jadi, lanjut ke brief.

## 5–7. Brief, fetch, timeline, render

**Brief.** Jalanin di background pakai `PYTHONUNBUFFERED=1` (servernya jalan terus):

```bash
uv run faktacuil brief <id>
```

CLI nge-print 3 alamat: `Internet` (ngrok, login pakai `NGROK_BASIC_AUTH`), `HP / LAN`, dan `Lokal PC` (http://127.0.0.1:3100). Kalau ada `ngrok gagal: ...`, brief tetap jalan lokal; kasih tau Akmal. Akmal isi 1 link per shot (Douyin/TikTok/Pinterest/YouTube) atau upload file, Mulai/Selesai opsional, terus Simpan. Link langsung di-download di background (`antre`/`download…`/`siap`/`gagal`). Tunggu sampai Akmal bilang semua `siap`.

**Fetch + timeline** (OWLv2 deteksi subjek ±3 menit kalau belum ke-cache, jadi jalanin di background):

```bash
uv run faktacuil run <id> --from fetch --no-render
```

- Link yang udah `siap` nggak di-download lagi. Kalau cuma ganti SFX/volume/BGM, cukup `--from timeline --no-render`.
- Shot gagal = exit 3 dan shot itu muncul lagi di brief. Kasih tau Akmal shot mana + error-nya, terus ulang.
- Habis nggak butuh isi link lagi, matiin brief (kebuka ke LAN dan internet). Kalau dimatiin paksa, `Stop-Process -Name ngrok` di PowerShell.
- Kalau log nyebut BGM/SFX/panah dilewat, video tetap jadi. Sebutin ke Akmal.

**Render** (background):

```bash
uv run faktacuil run <id> --from render
```

Cek `ffprobe` (1080×1920, durasi masuk akal), kirim preview ke Akmal. Revisi ikutin "Laporan bug visual" di `AGENTS.md`. Studio cuma kalau Akmal minta (D-035): `cd remotion && npx remotion studio src/index.ts --public-dir=../runs/<id> --props=../runs/<id>/timeline.json --port=3000 --no-open` + `PYTHONUNBUFFERED=1 uv run faktacuil tunnel 3000` (matiin ngrok brief dulu); habis itu cek `git diff remotion/src`.

Detail brief/timeline FaktaCuil:

- Shot CTA masuk grup **CTA** dan minta link kayak shot lain (D-053).
- Shot di brief urut 1..N dalam satu kartu; badge kelompok cuma info, bukan pemisah kartu.
- Tiap shot punya pilihan speed 0.5x–2x (default 1x). Foto diabaikan (pilihannya disabled). Fetch ngambil `durasi shot × speed` detik source lalu dipadatkan ke durasi shot, jadi caption/timeline nggak berubah.
- Tiap shot video punya checkbox Mute (default dicentang). Di-uncheck → input Volume 0–200 % (default 100) + label volume BGM video ini buat perbandingan (D-071). Audio klip dipotong pas fetch (pakai `atempo` kalau speed ≠ 1), jadi ganti mute butuh `--from fetch`. Ganti volume aja cukup `--from timeline`.
- Radio "SFX transisi" per video: klik + SFX random (default), klik aja, atau tanpa SFX. Bunyinya cuma di cut habis hook dan cut yang kelompoknya (`subject`) ganti; cut lain senyap (D-084). Klik CTA dan SFX kustom per shot nggak ikut diatur. Cukup `--from timeline`.
- Tombol Preview klip aktif sendiri begitu badge unduhan `siap` (nggak perlu refresh). Ganti link nutup preview lama, dan "Dari preview" ngasih detik SFX dalam detik shot (dibagi speed).
- Frame referensi FaktaCuil diambil dari shot source (2 frame acak per shot source, maksimal 60 shot yang nyebar sampai shot terakhir) dan ditaruh di kartu shot yang posisi waktunya sebanding (perkiraan, D-083). Brief tetap jalan walau frame-nya kosong (hint-nya nyuruh `--from plan`).
- `intro` + SFX hook di detik 0, `overlays` cuma 1 panah di shot pertama. `timeline.json` punya `captionStyle: "faktacuil"`; `ctaScene` cuma ada kalau `cta_scene` diisi. `lucky`/`subscribe`: tombol hati bulat ala rail kanan Shorts di HP + label "Suka" → titik sentuh nge-tap → hati mantul jadi merah + ring burst, partikel, hati kecil melayang, "+1" (`FaktaCuilLike.tsx`, D-070; alur dan timing dari FaktaBor `pJe_Qok8qDA`) → stiker flat objek tema; `subscribe` nambah baris ala Shorts HP pas kata "subscribe" diucapin: avatar + @FaktaCuil + pill putih "Subscribe" → tap → pill abu "Disubscribe" + lonceng goyang, ring, confetti (`FaktaCuilSubscribe.tsx`). `emoji`/`emoji_question` (D-085): step timeline download Lottie like YouTube (`animated_like_<tema>_dark_vN.json` dari gstatic, tabel `YT_LIKE_LOTTIE` di `faktacuil/emoji.py`) ke `cache/yt-like/`, copy ke `runs/<id>/emoji/`, tulis `ctaScene.likeSrc`. Tombol like (naik ke y 560 biar nggak nutup emoji) isinya jempol YouTube yang di-tap lalu berubah jadi ikon tema, tanpa efek hati; ikon tema besar di lingkaran gelap + bayangan muncul pas tap, main f4→f24 lalu ditahan sampai video selesai. Kalau `likeSrc` nggak ada (offline, file rusak), balik ke tombol hati + Lottie Noto/emoji statis; run nggak gagal. Stiker objek format lain itu **SVG** (`FaktaCuilStickers.tsx`), bukan Lottie. Tombol like/subscribe dan titik sentuh selalu di atas stiker/emoji. Scene CTA tengah berhenti di shot jawaban pertama; scene `emoji` sampai akhir video. Klip CTA tampil normal, nggak di-blur.
- Tombol hati baru muncul maksimal 12 frame sebelum tap (0,4 detik di timeline 30 fps), untuk semua format CTA FaktaCuil. Cue klik, timing emoji/stiker, dan lama tampil setelah tap tetap sama.
- Caption: kalimat tanya kebawa "?", caption ngilang pas jeda ≥0,25 detik, lebar maksimal 60% frame.
- BGM: Akmal bisa pilih lagu di dropdown **Musik latar (BGM)** di brief. Tombol **Preview BGM** muter cuplikan 12 detik dari lagu terpilih tanpa mengubah pilihan. Pilihan tersimpan otomatis di `runs/<id>/bgm-choice.json`, terpisah dari `links.json`. Timeline pakai pilihan itu; kalau nggak ada pilihan atau file-nya hilang, pakai file pertama (urut nama) di `assets/channels/faktacuil/bgm/`. Bully tetap di volume 6%. Untuk lagu lain, pipeline ukur LUFS dari bagian yang kepakai dan samakan ke loudness Bully setelah gain 6%. Late Night Melancholy dapat tambahan +8 dB dari hasil itu. Kalau referensi atau pengukuran nggak tersedia, pakai basis 6% sebelum tambahan per lagu. Kalau koleksi kosong, sementara pakai `assets/bgm/main.mp3` dan log bilang begitu; sebutin ke Akmal. Folder koleksi **lokal dan di-gitignore** (lagu berhak cipta, repo public); jangan commit. Kalau timeline udah ada dan BGM berubah, ulang timeline dulu sebelum render.
- Kirim preview dan jam penting dari `timeline.json` (`ctaScene`, klik like di `sfx`), plus apa yang dilewat.

## 8. Metadata YouTube

Tulis `runs/<id>/upload.json` sesuai D-081 dan [template CTA + metadata](references/youtube-like-metadata.md). Berlaku untuk upload baru; jangan edit video yang sudah di-upload tanpa permintaan Akmal.

```json
{"title": "Kenapa Kawat Kandang Ayam Dicat Hitam❓", "description": "...", "tags": ["fakta unik", "..."], "category_id": "24", "language": "id"}
```

- **language** wajib `"id"`. Upload ditolak kalau bukan.
- **title:** judul harus bekerja sebagai **hook** yang bikin orang ingin lanjut nonton, bukan sekadar merangkum isi. **Target maksimal 40 karakter termasuk emoji (D-093);** 100 karakter cuma batas teknis YouTube. Tulis sendiri dalam bahasa Indonesia dan Title Case (kata tugas seperti `demi` boleh huruf kecil); sebut objek/aksi spesifik kalau itu memperkuat hook, jangan dipaksa. Akhiri dengan satu emoji sesuai judul: `❓` pertanyaan biasa, `‼️` pernyataan/peringatan tegas, atau `⁉️` pertanyaan heran/mengejutkan. Jangan tambah emoji lain, hashtag, `<`, atau `>`. Jangan copy judul source.
- **description:** untuk CTA `emoji`/`emoji_question`/`emoji_subscribe`, frasa English bertema target animasi + emoji terkait, baris kosong, hashtag tema yang sama, mengikuti gaya ShortTime; bukan ringkasan naskah + emoji. Anjing target 🐾 dengan tema dogs; fallback 😂 wajib template comedy walau topik berbeda. Hashtag cukup yang ada di template target; jangan gabungkan blok hashtag format lama. Template comedy yang sekarang sudah dikunci Akmal: frasa dan hashtag tetap persis di referensi, jangan diubah atau diganti salinan ShortTime. Template seluruh allowlist dan aturan deskripsi untuk CTA lain/tanpa CTA ada di [referensi metadata](references/youtube-like-metadata.md). Maksimal 5000 byte UTF-8, tanpa `<` atau `>`.
- **tags:** wajib diisi (Akmal, beda dari FaktaBor): tags bahasa Indonesia, topik + frasa pencarian (`fakta unik`, `rumah jepang`, `rumah tahan gempa`, …), total ≤450 karakter.
- **category_id:** `"24"` (Entertainment), pilihan format channel Akmal; bukan pemicu animasi yang diasumsikan.
- **Keyword tren (D-074, D-075):** baca `assets/channels/faktacuil/search-trends.txt` (baris `#` = komentar). Kalau ada keyword yang nyambung sama isi video, utamain masuk ke judul (tetap natural, maksimal 1 keyword), terus taruh juga di tags; tags pengaruhnya kecil (FaktaBor tanpa tags tetap tembus jutaan, D-075). Di deskripsi CTA emoji, pertahankan tema target animasi; jangan campur keyword tren yang mengaburkannya. Yang nggak nyambung jangan dipaksa. File ini diisi manual sama Akmal dari app YouTube Studio HP; jangan diubah kecuali Akmal minta.

## 9. Versi final 60fps, jadwal, dan upload

Sejak D-078 FaktaCuil langsung 60fps: tiap `run` yang ikut step fetch (termasuk `short_ops.py review`) otomatis `--fps 60`, jadi `final.mp4` yang dipreview itu juga yang di-upload. Nggak ada render kedua setelah preview oke. Ukuran di Short bola golf: fetch RIFE 15 shot ±4,6 menit, render ±2 menit.

- Fetch motong semua klip di 60fps. Frame sisipan dibikin RIFE, jadi gerakan klip (termasuk slow-mo) mulus kayak "Optical flow" CapCut. Timeline dan render ikut 60fps, dan timing caption/CTA sama persis kayak preview.
- Kalau log fetch punya baris `RIFE nggak dipakai di N dari M shot: <alasan>`, sampein ke Akmal sebelum upload. Shot itu tetap 60fps, tapi framenya dobel, jadi geraknya kayak 30fps. Run tetap jalan.
- Cek `final.mp4` beneran 60fps: `ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 runs/<id>/final.mp4` harus `60/1`. Cek ini sebelum kirim preview.
- Revisi: `--from timeline`/`--from render` tetap 60fps karena klipnya udah 60. Revisi klip (`--from fetch`) jalanin RIFE lagi. `--fps 30` cuma kalau Akmal minta preview kilat, dan habis oke harus `--from fetch` ulang tanpa flag sebelum upload.

```bash
uv run faktacuil next-slot
uv run faktacuil upload <id> --at "<YYYY-MM-DD HH:MM>"   # terjadwal
uv run faktacuil upload <id> --now                         # langsung public, cuma kalau Akmal minta
```

- Slot FaktaCuil **09.00, 12.00, dan 19.00 WIB**, maksimal 1 video per hari, diisi dari jam paling awal (Akmal 2026-12-31, D-095). Upload nggak tentu tiap hari, jadi pakai slot kosong berikutnya tanpa nanya Akmal, terus kabarin jam tayangnya setelah upload (D-037). Kalau Akmal nyebut jam sendiri, pakai jam itu.
- `upload` cuma jalan kalau `script.json` punya `narration_mode` `"faktacuil"`, pakai token `YOUTUBE_TOKEN_JSON_FAKTACUIL`. Jangan tambah flag.
- Sebelum `videos().insert`, kode ngecek akun yang login beneran channel FaktaCuil. Upload nggak bisa ditarik, jadi cek ini wajib.
- Error "Belum login channel FaktaCuil" atau "Token YouTube ditolak": minta Akmal jalanin `uv run faktacuil login youtube --channel faktacuil` (browser kebuka), terus ulang.
- Error "faktacuil_youtube_channel_id masih kosong": minta Akmal isi `Settings.faktacuil_youtube_channel_id` pakai ID channel yang diprint pas login.
- Error "Token FaktaCuil login ke channel …": akun yang kepilih salah. Minta Akmal login ulang pakai akun channel FaktaCuil. Jangan akalin.
- Error "udah pernah di-upload": jangan hapus `youtube.json`, tanya Akmal.
- Sukses: `youtube.json` punya `"channel": "faktacuil"`. Commit hasil upload lalu langsung push ke origin tanpa nanya lagi; jangan ikutkan perubahan lain yang belum disetujui, jangan force-push, dan verifikasi commit ada di remote (`AGENTS.md`, Git). Kabarin Akmal jam tayang, link video, dan link Studio.
- **Upload juga ke Reels Facebook (D-096, D-097).** Short tanpa CTA pakai `final.mp4`. Short dengan CTA like/subscribe di akhir pakai `runs/<id>/facebook.mp4`, yaitu render ulang dari master final tanpa kalimat CTA. Pastikan file itu ada dan lebih baru dari `final.mp4` sebelum upload, karena kalau nggak ada, CLI meng-upload `final.mp4` yang masih ada CTA-nya. Habis upload YouTube sukses, tulis `runs/<id>/facebook-caption.txt` (ringkasan fakta, pertanyaan, 3-5 hashtag), jalanin `uv run faktacuil next-slot --to facebook`, terus `uv run faktacuil upload <id> --to facebook --at "<slot>"` tanpa nanya lagi. Jadwalnya terpisah dari YouTube. Cek status copyright-nya, kabarin Akmal, dan ikutkan `facebook.json` di commit hasil upload. Short dengan CTA like/subscribe di tengah cuma ke YouTube.

## 10. TikTok

Dilewat. FaktaCuil belum punya metadata TikTok; jangan bikin `tiktok.json` kecuali Akmal minta.
