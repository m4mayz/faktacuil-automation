import React from 'react';
import {AbsoluteFill, Sequence, staticFile, useVideoConfig} from 'remotion';
import {Audio} from '@remotion/media';
import {Captions} from './Captions';
import {FaktaCuilCta} from './FaktaCuilCta';
import {FaktaCuilWatermark} from './FaktaCuilWatermark';
import {IntroWhip} from './Intro';
import {Overlays} from './Overlays';
import {ShotView} from './ShotView';
import {SoundLayer} from './SoundLayer';
import type {TimelineProps} from './types';

// Narator 80% pilihan Akmal; volume BGM/SFX tetap, jadi relatif ke suara jadi lebih keras.
const VOICE_VOLUME = 0.8;

export const ShortVideo: React.FC<TimelineProps> = ({audio, shots, photoZoom, captions = [], bgm = null, sfx = [], intro = null, overlays = [], ctaScene, captionStyle}) => {
  const {fps} = useVideoConfig();
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <IntroWhip intro={intro}>
      {shots.map((shot) => (
        // premountFor: shot dimuat 1 detik sebelum tayang, biar preview Studio nggak kedip hitam.
        <Sequence key={`${shot.src}-${shot.from}`} from={shot.from} durationInFrames={shot.durationInFrames} premountFor={fps}>
          <ShotView shot={shot} photoZoom={photoZoom} />
        </Sequence>
      ))}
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
