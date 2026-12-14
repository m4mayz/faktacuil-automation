import React from 'react';
import {HtmlInCanvas, Sequence, useVideoConfig} from 'remotion';
import {linearTiming, TransitionSeries} from '@remotion/transitions';
import {blurSlide} from '@remotion/transitions/blur-slide';
import {crossZoom} from '@remotion/transitions/cross-zoom';
import {pushCut} from '@remotion/transitions/push-cut';
import {presentationName} from './hookTransition';
import {ShotView} from './ShotView';
import type {HookTransition, Shot} from './types';

// 2 shot di batas hook: shot lama +half, shot baru mulai half lebih awal, jadi total & shot lain nggak geser.
export const HookTransitionShots: React.FC<{prev: Shot; next: Shot; transition: HookTransition; photoZoom: number}> = ({
  prev, next, transition, photoZoom,
}) => {
  const {fps} = useVideoConfig();
  const half = Math.floor(transition.durationInFrames / 2);
  const name = presentationName(transition.type, HtmlInCanvas.isSupported());
  const timing = linearTiming({durationInFrames: half * 2});
  return (
    <Sequence from={prev.from} durationInFrames={prev.durationInFrames + next.durationInFrames} premountFor={fps}>
      <TransitionSeries>
        <TransitionSeries.Sequence durationInFrames={prev.durationInFrames + half}>
          <ShotView shot={prev} photoZoom={photoZoom} />
        </TransitionSeries.Sequence>
        {name === 'blurSlide' ? (
          <TransitionSeries.Transition presentation={blurSlide({direction: 'from-right'})} timing={timing} />
        ) : name === 'crossZoom' ? (
          <TransitionSeries.Transition presentation={crossZoom({})} timing={timing} />
        ) : (
          // cutProgress 0.5: hard cut-nya jatuh persis di cut timeline
          <TransitionSeries.Transition presentation={pushCut({cutProgress: 0.5})} timing={timing} />
        )}
        <TransitionSeries.Sequence durationInFrames={next.durationInFrames + half}>
          <ShotView shot={next} photoZoom={photoZoom} />
        </TransitionSeries.Sequence>
      </TransitionSeries>
    </Sequence>
  );
};
