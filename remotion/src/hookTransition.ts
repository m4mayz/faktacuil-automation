import type {HookTransition, Shot} from './types';

// Pasangan shot di cut habis hook: shot yang mulai persis di `from` dan shot sebelumnya.
export const hookPair = (
  shots: Pick<Shot, 'from'>[],
  transition: HookTransition | null | undefined,
): {prev: number; next: number} | null => {
  if (!transition) return null;
  const next = shots.findIndex((shot) => shot.from === transition.from);
  return next > 0 ? {prev: next - 1, next} : null;
};

// blurSlide/crossZoom butuh HTML-in-canvas; tanpa itu Remotion ngelempar error pas render, jadi pakai pushCut.
export const presentationName = (type: HookTransition['type'], htmlInCanvas: boolean): HookTransition['type'] =>
  type === 'pushCut' || htmlInCanvas ? type : 'pushCut';
