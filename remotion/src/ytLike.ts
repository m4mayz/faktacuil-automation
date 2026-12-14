// Lottie like YouTube: f0 jempol outline, f4–46 ikon tema + efek, lalu jempol penuh (D-085).
export const STICKER_START_FRAME = 4;
// Ikon penuh di ke-17 tema dan nggak lagi di tengah gerakan (bola basket di f36 masih gepeng).
export const STICKER_HOLD_FRAME = 24;

// t = frame basis 30fps sejak tap, boleh pecahan di render 60fps; fr = fps asli Lottie.
export const likeButtonFrame = (t: number, fr: number, totalFrames: number): number =>
  t < 0 ? 0 : Math.min((t * fr) / 30, totalFrames - 1);

export const likeStickerFrame = (t: number, fr: number): number =>
  Math.min(STICKER_HOLD_FRAME, STICKER_START_FRAME + (Math.max(0, t) * fr) / 30);
