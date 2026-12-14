# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Satu orang: Akmal, pemilik channel YouTube Shorts FaktaCuil. Dia jalanin pipeline lewat AI agent, terus ngisi link klip per shot di halaman brief. Biasanya dari HP lewat tunnel ngrok, kadang dari PC (AGENTS.md: "biar bisa diisi dari HP").

## Product Purpose

Pipeline yang ngubah satu video YouTube Shorts source jadi Short FaktaCuil baru: naskah ditulis ulang, suara ElevenLabs, klip dari link yang diisi Akmal, terus dirender Remotion. Sukses = video yang setara source `i2xag_1OJfM`, siap di-upload ke slot berikutnya.

## Positioning

Alat kerja pribadi, bukan produk publik. Bedanya ada di alur kerjanya: agent nulis naskah dan plan shot, Akmal milih klip yang pas per shot, pipeline sisanya otomatis.

## Operating Context

- Halaman brief (`faktacuil brief <id>`) kebuka di LAN dan lewat ngrok ber-basic-auth. Isinya per shot: potongan naskah + waktunya di narasi, frame referensi, keyword pencarian (English/Mandarin), input link Douyin/TikTok/Pinterest/YouTube atau upload file, trim, preview klip, speed, volume, SFX kustom. Ada juga pilihan BGM, SFX transisi, dan frame referensi dari video source.
- Akmal nyari klip di app Douyin/TikTok di HP, copy link share-nya, terus paste ke brief. (inferred dari format link yang dipakai)
- Pas ngisi, Akmal sering lihat video source buat nyocokin visual shot (Akmal, 2026-12-14).
- Satu video punya sekitar 12 sampai 22 shot.

## Capabilities and Constraints

- Halaman di-render server Python (`faktacuil/brief/page.py`) + JS vanilla. Nggak ada framework atau build step frontend.
- Link disimpan otomatis (autosave) ke `links.json`, terus di-download di background (prefetch).
- Bahasa UI: Indonesia santai, istilah teknis tetap English.
- Repo public: jangan nampilin isi `.env`, token, atau URL ngrok.

## Brand Commitments

- Nama channel: FaktaCuil. Branding (avatar, banner, watermark) ada di `assets/channels/faktacuil/`. Brief itu alat internal, jadi branding channel nggak wajib tampil di sana. (inferred)

## Evidence on Hand

- Run lokal buat dicoba: `runs/ydA5gOdKvfc` (14 shot, ada `source.mp4` dan `voice.mp3`).
- Nggak ada data pengguna lain, testimoni, atau metrik yang boleh ditampilin.

## Product Principles

- Kecepatan ngisi per shot lebih penting dari hiasan.
- Semua harus bisa dipakai pakai satu tangan di HP.
- Fitur yang udah ada nggak boleh hilang gara-gara tampilan.
- Pipeline nggak boleh gagal gara-gara langkah yang cuma hiasan.

## Accessibility & Inclusion

Target WCAG AA buat kontras dan tap target minimal 44px. Belum ada kebutuhan khusus lain.
