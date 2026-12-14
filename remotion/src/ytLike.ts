// Lottie like YouTube: f0 jempol outline, f4–46 ikon tema + efek, lalu jempol penuh (D-085).
export const STICKER_START_FRAME = 4;
// Ikon penuh di ke-17 tema dan nggak lagi di tengah gerakan (bola basket di f36 masih gepeng).
export const STICKER_HOLD_FRAME = 24;

// t = frame basis 30fps sejak tap, boleh pecahan di render 60fps; fr = fps asli Lottie.
export const likeButtonFrame = (t: number, fr: number, totalFrames: number): number =>
  t < 0 ? 0 : Math.min((t * fr) / 30, totalFrames - 1);

export const likeStickerFrame = (t: number, fr: number): number =>
  Math.min(STICKER_HOLD_FRAME, STICKER_START_FRAME + (Math.max(0, t) * fr) / 30);

// Pusat ikon putih di STICKER_HOLD_FRAME (kanvas 48), diukur dari render lottie-web;
// bola olahraga masih terbang di pojok, jadi stiker digeser biar ikonnya di tengah lingkaran.
const STICKER_CENTER: Record<string, readonly [number, number]> = {
  'animated_like_learning_dark_v2.json': [23.9, 26.1],
  'animated_like_music_dark_v5.json': [24.6, 23.4],
  'animated_like_travel_dark_v2.json': [23.6, 24.4],
  'animated_like_motorvehicle_dark_v3.json': [25.5, 23.9],
  'animated_like_cooking_dark_v2.json': [23.9, 24.3],
  'animated_like_cat_dark_v2.json': [24, 23.6],
  'animated_like_dog_dark_v2.json': [23.6, 23.2],
  'animated_like_comedy_dark_v3.json': [23.9, 24.1],
  'animated_like_horror_dark_v2.json': [24.6, 24.6],
  'animated_like_tv_dark_v4.json': [23.9, 21.8],
  'animated_like_basketball_dark_v2.json': [23.9, 14.8],
  'animated_like_americanfootball_dark_v2.json': [26.4, 21.5],
  'animated_like_soccer_dark_v2.json': [32.8, 23.9],
  'animated_like_cricket_dark_v2.json': [32.8, 14.1],
  'animated_like_baseball_dark_v2.json': [32.8, 14.1],
  'animated_like_tennis_dark_v2.json': [32.8, 14.1],
  'animated_like_golf_dark_v2.json': [26.3, 21.6],
};

const shift = (center: number): number => Math.round((24 - center) * 10) / 10 || 0;

// Geser (satuan kanvas 48) yang bikin ikon tema pas di tengah; file di luar tabel nggak digeser.
export const stickerShift = (src: string | undefined): [number, number] => {
  const center = STICKER_CENTER[(src ?? '').split('/').pop() ?? ''];
  return center ? [shift(center[0]), shift(center[1])] : [0, 0];
};
