# Transisi habis hook + SFX transisi dikurangin (FaktaCuil)

Tanggal: 2026-12-14. Branch: `fase-hook-transition` (dari `fase-brief-redesign`, soalnya teks brief ikut berubah).

## Kenapa

Akmal ngerasa SFX transisi di tiap ganti klip kebanyakan. Bunyinya cukup di 2 momen: habis hook, dan pas pindah ke kelompok shot lain. Habis hook juga butuh transisi visual biar masuk ke isi kerasa.

## Yang dibangun

1. **SFX transisi cuma di 2 momen.** Klik + SFX `extra_*` acak (tetap ngikutin pilihan "SFX transisi" di brief) cuma bunyi di:
   - cut habis hook: shot pertama yang beat-nya bukan beat 0 (hook FaktaCuil = beat pertama naskah);
   - cut yang kelompoknya ganti: kelompok shot ini beda dari shot sebelumnya. Kelompok dihitung sama persis kayak plan/brief (`subject` per beat, CTA = 1 kelompok).

   Cut lain senyap. Shot lanjutan dari klip yang sama tetap bukan transisi. SFX hook + intro di detik 0, klik CTA, dan SFX kustom per shot nggak berubah.
2. **Transisi visual habis hook** dari package `@remotion/transitions` (di-install, versi sama kayak Remotion lain: `4.0.538`). Kandidat dipilih Akmal: `blurSlide`, `crossZoom`, `pushCut`. Satu diundi per video pakai seed video ID, jadi render ulang hasilnya sama. Kalau cut habis hook itu lanjutan klip yang sama, atau semua shot masih beat 0, nggak ada transisi.

## Pendekatan

Dipilih **A: transisi cuma di titik cut habis hook, berpusat di cut.** Python (`build_timeline`) nentuin cut dan jenis transisi, nulis `hookTransition: {type, from, durationInFrames}` ke `timeline.json`. Remotion (`ShortVideo`) render 2 shot di batas hook di dalam `<TransitionSeries>` lokal (`blurSlide`/`crossZoom` butuh koordinasi gambar keluar-masuk dari `TransitionSeries`, jadi nggak dipasang manual). Shot lama `durasi + 6`, transisi 12 frame (0,4 detik), shot baru `durasi + 6`: total sama kayak tanpa transisi dan shot baru mulai 6 frame sebelum cut. Dua-duanya muat di cadangan footage 0,2 detik yang udah dipotong fetch (`TAIL_S`). Timing suara, caption, overlay, dan shot lain nggak berubah. Run lama cukup `--from timeline`.

Ditolak:

- **B: `<TransitionSeries>` buat semua shot.** Tiap transisi motong total durasi, jadi shot sebelumnya harus dipanjangin 0,4 detik penuh. Itu lebih dari cadangan footage, jadi `TAIL_S` harus naik dan run lama harus fetch ulang. Semua shot juga pindah ke struktur render baru.
- Efek bikinan sendiri ala `IntroWhip`. Akmal minta pakai package-nya.

## Batasan

- Langkah hiasan nggak boleh bikin run gagal: data kurang (clip tanpa `beat`, naskah nggak ada) = transisi dilewat + log, bukan error.
- `hookTransition` lewat `scale_frames` buat render 60fps (pakai key `from`/`durationInFrames` yang udah dikenal).
- SFX dan BGM tetap pilihan Akmal: nggak ada file SFX baru.
- `blurSlide` dan `crossZoom` pakai HTML-in-canvas (+ WebGL2 buat `crossZoom`). Kalau browser render nggak support, Remotion ngelempar error dan render gagal. Jadi `ShortVideo` ngecek `HtmlInCanvas.isSupported()` dan jatuh ke `pushCut` kalau nggak support.

## Diserahin ke builder

Easing transisi, cara ngitung progress, dan penanganan kalau footage shot habis lebih cepat (shot speed > 1). Dicek pakai `npx remotion still` di frame sekitar cut.
