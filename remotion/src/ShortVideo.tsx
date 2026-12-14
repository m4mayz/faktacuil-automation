import React from 'react';
import {AbsoluteFill, Sequence, staticFile, useVideoConfig} from 'remotion';
import {Audio} from '@remotion/media';
import {Captions} from './Captions';
import {FaktaCuilCta} from './FaktaCuilCta';
import {FaktaCuilWatermark} from './FaktaCuilWatermark';
import {HookTransitionShots} from './HookTransitionShots';
import {hookPair} from './hookTransition';
import {IntroWhip} from './Intro';
import {Overlays} from './Overlays';
import {ShotView} from './ShotView';
import {SoundLayer} from './SoundLayer';
import type {TimelineProps} from './types';

// Narator 90% pilihan Akmal; volume BGM/SFX tetap, jadi relatif ke suara jadi lebih keras.
const VOICE_VOLUME = 0.9;

export const ShortVideo: React.FC<TimelineProps> = ({audio, shots, photoZoom, captions = [], bgm = null, sfx = [], intro = null, overlays = [], ctaScene, captionStyle, hookTransition = null}) => {
  const {fps} = useVideoConfig();
  const pair = hookPair(shots, hookTransition);
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <IntroWhip intro={intro}>
      {shots.map((shot, i) => {
        if (pair && hookTransition && i === pair.prev) {
          return <HookTransitionShots key={`${shot.src}-${shot.from}`} prev={shot} next={shots[pair.next]} transition={hookTransition} photoZoom={photoZoom} />;
        }
        if (pair && i === pair.next) return null;
        // premountFor: shot dimuat 1 detik sebelum tayang, biar preview Studio nggak kedip hitam.
        return (
          <Sequence key={`${shot.src}-${shot.from}`} from={shot.from} durationInFrames={shot.durationInFrames} premountFor={fps}>
            <ShotView shot={shot} photoZoom={photoZoom} />
          </Sequence>
        );
      })}
      </IntroWhip>
      <Overlays overlays={overlays} />
      {ctaScene ? <FaktaCuilCta scene={ctaScene}/> : null}
      <Captions captions={captions} style={captionStyle} />
      {captionStyle?.startsWith('faktacuil') ? <FaktaCuilWatermark /> : null}
      {audio ? <Audio src={staticFile(audio)} volume={VOICE_VOLUME} /> : null}
      <SoundLayer bgm={bgm} sfx={sfx} />
    </AbsoluteFill>
  );
};
