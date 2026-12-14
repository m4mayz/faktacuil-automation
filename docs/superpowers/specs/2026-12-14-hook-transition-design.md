# Transisi habis hook + SFX transisi dikurangin (FaktaCuil)

Tanggal: 2026-12-14. Branch: `fase-hook-transition` (dari `fase-brief-redesign`, soalnya teks brief ikut berubah).

## Kenapa

Akmal ngerasa SFX transisi di tiap ganti klip kebanyakan. Bunyinya cukup di 2 momen: habis hook, dan pas pindah ke kelompok shot lain. Habis hook juga butuh transisi visual biar masuk ke isi kerasa.

## Yang dibangun

1. **SFX transisi cuma di 2 momen.** Klik + SFX `extra_*` acak (tetap ngikutin pilihan "SFX transisi" di brief) cuma bunyi di:
   - cut habis hook: shot pertama yang beat-nya bukan beat 0 (hook FaktaCuil = beat pertama naskah);
   - cut yang kelompoknya ganti: kelompok shot ini beda dari shot sebelumnya. Kelompok dihitung sama persis kayak plan/brief (`subject` per beat, CTA = 1 kelompok).

   Cut lain senyap. Shot lanjutan dari klip yang sama tetap bukan transisi. SFX hook + intro di detik 0, klik CTA, dan SFX kustom per shot nggak berubah.
2. **Transisi visual habis hook** dari package `@remotion/transitions` (di-install, versi sama kayak Remotion lain: `4.0.538`). Kandidat: `slide` dari kanan, `wipe` dari kanan, `iris`, `flip` dari kanan. Satu dipilih acak per video pakai seed video ID, jadi render ulang hasilnya sama. Kalau cut habis hook itu lanjutan klip yang sama, atau semua shot masih beat 0, nggak ada transisi.

## Pendekatan

Dipilih **A: presentasi dipasang manual di titik cut.** Python (`build_timeline`) nentuin cut dan jenis transisi, nulis `hookTransition: {type, from, durationInFrames}` ke `timeline.json`. Remotion (`ShortVideo`) bungkus shot yang keluar pakai komponen presentasi arah `exiting`, shot yang masuk arah `entering`. Transisinya 12 frame (0,4 detik) dan berpusat di cut: shot lama diperpanjang 6 frame, shot baru mulai 6 frame lebih awal. Dua-duanya muat di cadangan footage 0,2 detik yang udah dipotong fetch (`TAIL_S`). Timing suara, caption, overlay, dan shot lain nggak berubah. Run lama cukup `--from timeline`.

Ditolak:

- **B: `<TransitionSeries>` buat semua shot.** Tiap transisi motong total durasi, jadi shot sebelumnya harus dipanjangin 0,4 detik penuh. Itu lebih dari cadangan footage, jadi `TAIL_S` harus naik dan run lama harus fetch ulang. Semua shot juga pindah ke struktur render baru.
- Efek bikinan sendiri ala `IntroWhip`. Akmal minta pakai package-nya.

## Batasan

- Langkah hiasan nggak boleh bikin run gagal: data kurang (clip tanpa `beat`, naskah nggak ada) = transisi dilewat + log, bukan error.
- `hookTransition` lewat `scale_frames` buat render 60fps (pakai key `from`/`durationInFrames` yang udah dikenal).
- SFX dan BGM tetap pilihan Akmal: nggak ada file SFX baru.

## Diserahin ke builder

Easing transisi, cara ngitung progress, dan penanganan kalau footage shot habis lebih cepat (shot speed > 1). Dicek pakai `npx remotion still` di frame sekitar cut.
