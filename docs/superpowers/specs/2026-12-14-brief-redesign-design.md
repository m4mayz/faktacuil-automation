# Redesign halaman brief klip + mini player source

Tanggal: 2026-12-14. Status: disetujui Akmal ("oke langsung implemen aja"). Pendekatan 1 (mini player nempel) dipilih Akmal.

## Tujuan

Halaman brief (`faktacuil/brief/page.py`) itu alat kerja Akmal buat ngisi link klip per shot. Biasanya diisi dari HP lewat ngrok. Akmal minta tampilannya dirombak total, harus enak di HP dan desktop, pakai `unslop` dan semua skill frontend.

Yang paling bikin lambat sekarang (Akmal, 2026-12-14): di HP, video source cuma ada di paling atas halaman. Tiap ngisi shot, Akmal harus scroll balik ke atas atau buka-tutup fullscreen buat lihat source.

Kondisi sekarang (dicek dari screenshot run `ydA5gOdKvfc`, 390px dan 1440px):

- Gayanya template SaaS buatan AI: brand `zentra` palsu, angka persen gede "Kesiapan Klip", striped bar per kelompok, filter "Flagged", judul "Pacing & Timeline Shot".
- Di HP, chip keyword kepotong keluar kartu, pill SFX scroll ke samping, Paste/Clear/Upload makan 2 baris, dan nav filter kepotong.
- Tiap kartu shot nampilin semua kontrol sekaligus: naskah, frame, keyword, link + trim, preview, speed, mute/volume, dan 20-an pill SFX.

## Goal

1. **Mini player source nempel di HP.** Source selalu kelihatan dari shot mana pun tanpa scroll ke atas atau fullscreen.
2. **Kartu shot yang gampang dipindai.** Aksi utama (dengar narasi, baca naskah, isi link) langsung kelihatan, kontrol lanjutan nggak menuhin layar.
3. **Tampilan baru yang nggak kerasa template AI**, rapi di 360px sampai desktop lebar, tanpa horizontal overflow.
4. Semua fitur yang ada sekarang tetap jalan.

## Non-goal

- Fitur baru selain mini player dan tombol PiP.
- Sinkron otomatis source ke shot. Naskah FaktaCuil ditulis ulang, jadi nggak ada mapping shot → detik source.
- Perubahan API server (`/api/links`, `/api/bgm`, `/api/progress`, upload), format `links.json`, atau prefetch.
- Halaman upload suara (`voice_page.py`).
- Ganti stack. Halaman tetap HTML dari Python + JS vanilla, tanpa framework atau build step.

## Anti-goal

- Ada fungsi yang hilang atau rusak: autosave, Simpan, Paste, Clear, Upload, preview klip, trim, speed, mute/volume, SFX kustom + "Dari preview", BGM + preview BGM, SFX transisi, lightbox frame, copy keyword, filter, badge prefetch, panel progress fetch + reload otomatis.
- Mini player nutupin input pas Akmal lagi ngetik atau paste link.
- Halaman jadi berat atau lambat di HP lewat ngrok (library gede, banyak request eksternal).
- Horizontal scroll atau elemen kepotong di lebar 360px.
- Tampilan baru tetap kelihatan kayak template AI.

## Pendekatan (HP)

1. **Mini player nempel (dipilih Akmal).** Video source jadi kotak kecil 9:16 di pojok bawah, tetap ada pas scroll. Bisa digedein jadi panel dan dikecilin lagi. Ditambah tombol Picture-in-Picture bawaan browser. Minusnya nutup sedikit pojok kartu.
2. **Layar dibagi atas-bawah.** Video nempel di atas ±35% layar. Ditolak karena pas keyboard HP muncul, ruang buat ngisi tinggal sedikit.
3. **Tombol "Source" per shot yang buka panel bawah.** Ditolak karena tetap buka-tutup tiap shot, cuma lebih ringan dari fullscreen.

## Desain

### Mini player source

- Cuma ada kalau `source` ada. Run tanpa `source.mp4` nggak punya mini player.
- Pakai satu elemen `<video id="source-video">` yang sama di HP dan desktop. Yang berubah cuma posisi dan ukurannya lewat CSS/JS, bukan elemen kedua, biar posisi putar nggak loncat.
- **HP (layout satu kolom):**
  - Mode kecil: kotak 9:16 di pojok kanan bawah, di atas dock bawah. Tap video = play/pause. Ada waktu putar dan tombol perbesar.
  - Mode besar: panel ±55% tinggi layar. Kontrol putar + seek lengkap, plus tombol kecilin.
  - Mode sembunyi: jadi tab kecil di pinggir layar. Tap buat munculin lagi.
  - Pas input teks fokus (keyboard kebuka), mini player otomatis minggir atau sembunyi, terus balik setelah blur.
  - Mode terakhir (kecil/besar/sembunyi) diingat di `localStorage`.
- **Desktop (layout dua kolom):** source tetap di kolom kiri yang nempel (sticky) kayak sekarang. Mode mini cuma buat layout satu kolom.
- **Tombol PiP:** pakai `requestPictureInPicture()` kalau `document.pictureInPictureEnabled`. Kalau browser nggak support (atau halaman dibuka lewat LAN http dan API-nya nggak ada), tombolnya disembunyiin, bukan dimatiin.

### Kartu shot

Urutan isi:

1. Baris atas: nomor shot, tombol putar narasi (`playBeat`, detik di `voice.mp3`), media (video/foto), label kelompok, status (kosong/tersimpan/OK/gagal + pesan), badge prefetch.
2. Naskah shot.
3. Frame referensi (kalau ada) dan keyword sebagai chip copy. Chip wrap ke baris baru, nggak boleh keluar kartu.
4. Input link: tombol Paste, Upload, dan Clear dalam satu baris yang muat di 360px.
5. Kontrol klip (trim mulai/selesai, Preview klip, speed, mute/volume) baru muncul kalau shot udah punya link atau file.
6. SFX kustom dilipat jadi satu baris ringkas (misal "SFX: Tanpa" / "SFX: gasp @1.2s"). Pill-nya baru kebuka pas di-tap.

### Header, navigasi, dan pengaturan

- Brand `zentra` dihapus. Judul cukup "Brief #<id>" plus progress ringkas, misal "9/14 shot" dan "1/4 kelompok". Teks "x/y kelompok" tetap ada.
- Filter shot: Semua / Kosong / Terisi / Bermasalah (ganti nama dari "Flagged"), lengkap dengan jumlahnya.
- Strip navigasi shot (pengganti "Pacing & Timeline Shot"): satu chip per shot dengan status terisi/kosong/bermasalah. Tap buat lompat ke shot itu. Di HP strip-nya scroll ke samping dan tetap gampang dijangkau.
- Angka persen gede "Kesiapan Klip" dan striped bar per kelompok dihapus.
- BGM, SFX transisi, dan frame referensi source dikumpulin jadi bagian "Pengaturan video" yang bisa dilipat. Di HP posisinya di atas daftar shot.
- Panel progress fetch (`#progress`) tetap ada dan tetap reload otomatis setelah fetch selesai, cuma tampilannya ikut gaya baru.
- Dock bawah di HP: status simpan + tombol Simpan. Mini player duduk di atas dock, nggak numpuk.

### Keputusan tambahan (keputusan agent, dari builder check)

- **Reload tetap, state dibawa.** `save()`, `uploadShot()`, dan fetch selesai tetap `location.reload()`, karena badge status dan `data-status` cuma di-render server. Sebelum reload, simpan ke `sessionStorage`: detik + status play/pause `source-video`, posisi scroll, filter aktif, dan bagian yang lagi kebuka (Pengaturan video, SFX per shot). Setelah reload, semuanya dibalikin. Video tetap di-pause setelah reload, karena autoplay dengan suara diblok browser HP.
- **"Bermasalah" = `error` + `warn`**, sama kayak filter "Flagged" sekarang. Warnanya dibedain: `warn` kuning (OK dengan catatan), `error` merah (gagal). Jumlah awalnya dihitung pas render, bukan `0` hardcode.
- **Pengaturan video** ada di atas daftar shot di kolom utama, baik di HP maupun desktop, dan ketutup secara default. Ringkasan pilihan sekarang tetap kelihatan pas ketutup, misal "BGM: Default · Transisi: Klik + SFX random · 4 shot source".
- **Strip navigasi shot di HP** nempel di atas, satu baris di bawah header. Pas input teks fokus, strip ini minggir bareng mini player biar ruang ngetik nggak kepotong. Chip shot yang ketutup filter tetap ada tapi diredupin.
- Kontrol klip shot yang belum punya link tetap ada di DOM tapi disembunyiin, biar atribut `data-*` dan state `disabled` yang dicek test tetap ada. JS yang munculin kontrolnya begitu link diisi.
- Format link lama (`groups`) tetap bisa dirender.

### Batasan teknis

- Signature `render_page(...)` dan `server.py` tetap. Kalau CSS/JS dipindah ke file terpisah, tetap di-inline pas render dan ikut ke wheel (hatchling).
- Test yang ngecek atribut `data-*`, `id`, dan nama fungsi JS (`playBeat`, `togglePreview`, `syncSpeedSelect`, `setPrefetchUrls`, `renderPrefetch`, `openLightbox`, dll) harus tetap lolos. Assert yang cuma soal nama class lama (`z-badge group`, `time-seek-pill`) boleh diubah, asal perilakunya tetap dites.
- Target browser: Chrome Android dan Safari iOS lewat ngrok https, plus Chrome/Edge desktop.
- Komentar kode pakai bahasa Indonesia santai.
- Kerja di branch `fase-brief-redesign`. Di akhir fase update `docs/HANDOFF.md` dan `docs/DECISIONS.md`.

### Verifikasi

- `uv run pytest` lolos (kecuali `test_next_slot_prints_wib_time` yang udah gagal dari upstream).
- Screenshot di 360px, 390px, dan 1440px dari server lokal `127.0.0.1` (tanpa ngrok) pakai copy run di `out/`. Cek tanpa horizontal overflow, mini player nggak nutup input, dan semua kontrol bisa di-tap.
- Coba manual di browser: isi link, Paste, Upload, Clear, preview klip, ganti speed/volume/SFX, filter, lompat dari strip shot, mini player (kecil/besar/sembunyi), dan PiP.

## Diserahkan ke builder

- Arah visual (warna, tipografi, spacing, ikon) diputusin pas implementasi pakai `unslop`, `impeccable`, dan `antislop` (ui, human, layoutmobile, copywriting), plus panduan `modern-web-guidance`. Kontras minimal WCAG AA.
- Font: boleh tetap Google Fonts atau ganti font sistem. Pertimbangannya request eksternal di HP.
- Breakpoint persisnya dan struktur markup.
- Apakah CSS/JS dipisah ke file sendiri.
- Gestur mini player (misal geser buat pindah pojok) cuma kalau murah. Bukan keharusan.
