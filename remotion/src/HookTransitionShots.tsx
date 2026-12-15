import React from 'react';
import {AbsoluteFill, Easing, Freeze, interpolate, Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import {ShotView} from './ShotView';
import type {HookTransition, Shot} from './types';

const ease = Easing.inOut(Easing.cubic);
const MAX_BLUR = 28;

// CSS biasa, bukan HTML-in-canvas: versi canvas sempat ke-capture sebelum ke-paint, jadi ada 1 frame nyelip tanpa efek.
export const layerStyle = (type: HookTransition['type'], p: number, entering: boolean): React.CSSProperties => {
  const blur = Math.sin(Math.PI * p) * MAX_BLUR;
  if (type === 'blurSlide' || type === 'slide') {
    const x = entering ? (1 - ease(p)) * 100 : -ease(p) * 35;
    return {transform: `translateX(${x}%)`, filter: `blur(${blur}px)`};
  }
  const scale = entering ? interpolate(ease(p), [0, 1], [1.35, 1]) : interpolate(ease(p), [0, 1], [1, 1.6]);
  return {transform: `scale(${scale})`, filter: `blur(${blur}px)`, opacity: entering ? ease(p) : 1};
};

// Transisi makan durasi klip: shot lama freeze di frame terakhirnya, shot baru freeze di frame pertamanya
// sampai cut. Timing footage shot baru nggak geser, jadi shot sesudahnya yang lanjutin klip yang sama tetap nyambung.
export const HookTransitionShots: React.FC<{prev: Shot; next: Shot; transition: HookTransition; photoZoom: number}> = ({
  prev, next, transition, photoZoom,
}) => {
  const {fps} = useVideoConfig();
  const frame = useCurrentFrame() - prev.from;
  const half = Math.floor(transition.durationInFrames / 2);
  const cut = next.from - prev.from;
  const p = interpolate(frame, [cut - half, cut + half], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const inTransition = frame >= cut - half && frame < cut + half;
  return (
    <Sequence from={prev.from} durationInFrames={prev.durationInFrames + next.durationInFrames} premountFor={fps}>
      <Sequence durationInFrames={cut + half}>
        <AbsoluteFill style={inTransition ? layerStyle(transition.type, p, false) : undefined}>
          <Freeze frame={prev.durationInFrames - 1} active={(f) => f >= prev.durationInFrames}>
            <ShotView shot={prev} photoZoom={photoZoom} />
          </Freeze>
        </AbsoluteFill>
      </Sequence>
      <Sequence from={cut - half} durationInFrames={next.durationInFrames + half} premountFor={fps}>
        <AbsoluteFill style={inTransition ? layerStyle(transition.type, p, true) : undefined}>
          <Freeze frame={half} active={(f) => f < half}>
            <Sequence from={half}>
              <ShotView shot={next} photoZoom={photoZoom} />
            </Sequence>
          </Freeze>
        </AbsoluteFill>
      </Sequence>
    </Sequence>
  );
};
