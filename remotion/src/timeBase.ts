import {useCurrentFrame, useVideoConfig} from 'remotion';

// Animasi dihitung di satuan 30fps biar timing-nya sama persis waktu dirender 60fps (D-076).
export const BASE_FPS = 30;

// frame: frame sekarang dalam satuan 30 (pecahan di 60fps). step: versi bulat buat efek yang ditiru frame per frame.
export const useTimeBase = () => {
  const now = useCurrentFrame();
  const {fps} = useVideoConfig();
  const k = fps / BASE_FPS;
  const frame = now / k;
  return {frame, step: Math.floor(frame), k};
};
