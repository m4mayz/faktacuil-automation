import type {HookTransition, Shot} from './types';

export type TransitionPair = {prev: number; next: number; transition: HookTransition};

// Pasangan shot di tiap cut bertransisi: shot yang mulai persis di `from` dan shot sebelumnya.
// Shot yang udah kepakai pasangan lain dilewat, karena satu shot cuma bisa masuk satu TransitionSeries.
export const transitionPairs = (
  shots: Pick<Shot, 'from'>[],
  transitions: HookTransition[],
): TransitionPair[] => {
  const used = new Set<number>();
  const pairs: TransitionPair[] = [];
  for (const transition of [...transitions].sort((a, b) => a.from - b.from)) {
    const next = shots.findIndex((shot) => shot.from === transition.from);
    if (next <= 0 || used.has(next - 1) || used.has(next)) continue;
    used.add(next - 1);
    used.add(next);
    pairs.push({prev: next - 1, next, transition});
  }
  return pairs;
};

// Timeline baru pakai `cutTransitions`; timeline lama cuma punya satu `hookTransition`.
export const timelineTransitions = (
  cutTransitions: HookTransition[] | undefined,
  hookTransition: HookTransition | null | undefined,
): HookTransition[] => cutTransitions ?? (hookTransition ? [hookTransition] : []);
