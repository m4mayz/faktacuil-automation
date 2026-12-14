# CTA emoji pakai animasi like YouTube

## Maksud

Akmal mau CTA "tekan like maka muncul X" pakai animasi like YouTube yang asli, bukan emoji Lottie Noto. Yang diganti dua-duanya: tombol like dan stiker emoji yang muncul habis like ditekan (Akmal, 2026-12-14).

## Sumber animasi

- YouTube ngirim animasi like bertema sebagai Lottie di `https://www.gstatic.com/youtube/img/lottie/custom_animated_like_icon/animated_like_<tema>_dark_<versi>.json`. Ketemu dari `ytInitialData` halaman watch (`animated_like_basketball_dark_v2.json`).
- Varian `dark` = ikon putih dengan aksen merah/pink, dipakai YouTube di atas video fullscreen. Varian ini yang dipakai.
- Tiap file: vektor 48×48, 60fps, 120 frame. f0 jempol outline → f4–46 ikon tema + efek → f46–120 jempol penuh.
- Nama file per emoji dikunci di kode (versi tertinggi yang ada per 2026-12-14):

| Emoji | File |
| --- | --- |
| 💡 | `animated_like_learning_dark_v2.json` |
| 🎵 | `animated_like_music_dark_v5.json` |
| ✈ | `animated_like_travel_dark_v2.json` |
| 🛞 | `animated_like_motorvehicle_dark_v3.json` |
| 🍴 | `animated_like_cooking_dark_v2.json` |
| 🐱 | `animated_like_cat_dark_v2.json` |
| 🐾 | `animated_like_dog_dark_v2.json` |
| 😂 | `animated_like_comedy_dark_v3.json` |
| 😱 | `animated_like_horror_dark_v2.json` |
| 📺 | `animated_like_tv_dark_v4.json` |
| 🏀 | `animated_like_basketball_dark_v2.json` |
| 🏈 | `animated_like_americanfootball_dark_v2.json` |
| ⚽ | `animated_like_soccer_dark_v2.json` |
| 🏏 | `animated_like_cricket_dark_v2.json` |
| ⚾ | `animated_like_baseball_dark_v2.json` |
| 🎾 | `animated_like_tennis_dark_v2.json` |
| ⛳ | `animated_like_golf_dark_v2.json` |

- 🏒 belum ketemu file-nya, jadi tetap pakai tampilan lama.

## Yang berubah

Cuma format CTA `emoji` dan `emoji_question`. Format lain (stiker tema, subscribe, kuis) nggak berubah.

- **Download:** step timeline download file di atas ke `cache/yt-like/` (di-gitignore; aset Google, repo public, jadi nggak di-commit), validasi kayak Lottie Noto, lalu copy ke `runs/<id>/emoji/` dan tulis `ctaScene.likeSrc`.
- **Tombol like:** lingkaran gelap, titik sentuh jari, dan label "Suka" tetap. Hati di dalamnya diganti Lottie YouTube: sebelum ditekan diam di f0 (jempol outline), pas ditekan main dari f0 dengan kecepatan asli (2 detik). Efek khusus hati (cincin, partikel hati, hati melayang, glow merah) dibuang di mode ini karena Lottie-nya udah punya efek sendiri. Angka +1 tetap.
- **Stiker:** emoji Noto diganti Lottie yang sama. Masuk pas like ditekan dengan pop yang sama kayak sekarang, main dari f4 (ikon muncul) sampai f24, lalu ditahan di f24 sampai scene selesai. f24 dipilih karena di ke-17 tema ikonnya penuh dan nggak lagi di tengah gerakan (bola basket di f36 masih gepeng). Ukuran ikonnya kira-kira sama kayak emoji sekarang; dicek pakai render.
- **Kebacaan (Akmal minta animasinya pasti kelihatan di video):** tombol like udah punya lingkaran gelap. Stiker juga dapet lingkaran gelap semi-transparan dengan gaya yang sama kayak tombol like, plus drop shadow di ikonnya. Dicek pakai render di atas footage terang.

## Fallback

Hiasan nggak boleh bikin run gagal. Kalau emoji nggak ada di tabel (🏒), gstatic nggak bisa dihubungi, atau isi file bukan Lottie valid: `likeSrc` nggak ditulis, log satu baris, dan CTA pakai tampilan lama (hati + Noto).

## Pendekatan

- **Dipilih:** Python download + copy ke folder run, Remotion baca dari `public-dir` kayak Lottie Noto. Render nggak butuh internet.
- **Ditolak:** commit 17 file ke repo, karena itu aset Google dan repo-nya public.
- **Ditolak:** Remotion fetch langsung dari gstatic pas render, karena render jadi bergantung ke jaringan.

## Diserahkan ke builder

- Frame Lottie dihitung manual (`<Freeze>` + `playbackRate` 1), kecepatan `fr / 30` per frame basis 30fps, jadi sama di render 30 dan 60fps.
- Ukuran persis kotak Lottie di tombol dan stiker, dicek visual pakai `npx remotion still` / render frame.
