export type Shot = {
  src: string;
  kind: 'video' | 'photo';
  layout: 'full' | 'blur';
  from: number;
  durationInFrames: number;
  fgHeight?: number;
  blurs?: BlurBox[]; // kotak blur teks, piksel layar
  volume?: number; // shot di-unmute di brief: volume audio klip (0-2)
};

export type Caption = {
  text: string;
  from: number;
  durationInFrames: number;
  color: string;
  group?: number; // caption "faktacuil-box": nomor tampilan (1 beat atau potongannya)
};

export type CaptionStyle = 'faktacuil' | 'faktacuil-box';

export type Sfx = {
  src: string;
  from: number;
  volume: number;
};

export type Bgm = {
  src: string;
  volume: number;
  fadeOutFrames: number;
  from?: number; // segmen BGM (hook / utama); tanpa from = satu BGM sepanjang video (timeline lama)
  durationInFrames?: number;
};

export type BlurBox = {
  x: number;
  y: number;
  w: number;
  h: number;
};

export type Transition = {
  from: number;
  durationInFrames: number;
};

// Transisi @remotion/transitions di satu cut, berpusat di `from` (cut-nya). pushCut cuma buat timeline lama.
export type HookTransition = {
  type: 'blurSlide' | 'crossZoom' | 'pushCut' | 'slide';
  from: number;
  durationInFrames: number;
};

export type OverlayKeyframe = {
  frame: number;
  x: number;
  y: number;
  w: number;
  h: number;
};

export type Overlay = {
  type: 'arrow' | 'circle';
  color: string;
  from: number;
  durationInFrames: number;
  keyframes: OverlayKeyframe[];
};

export type CtaStage = {
  kind: 'like' | 'transform' | 'subscribe' | 'comment';
  from: number;
  durationInFrames: number;
  timing: 'word' | 'structure';
  triggerAt?: number;
};

export type StickerTheme =
  | 'volcano' | 'unicorn' | 'honey' | 'puppy' | 'lion' | 'shark' | 'toilet' | 'cat' | 'zebra' | 'wheel' | 'chili' | 'golfball';

// Scene CTA FaktaCuil v2: tengah (lucky/subscribe) atau akhir (emoji). Lihat D-061.
export type FaktaCuilSceneData = {
  style: 'faktacuil';
  format: 'lucky' | 'subscribe' | 'emoji' | 'emoji_question' | 'emoji_subscribe';
  theme?: StickerTheme;
  emoji?: string;
  emojiSrc?: string; // Lottie Noto dari step timeline; tanpa ini CTA pakai emoji statis
  likeSrc?: string; // Lottie like YouTube (D-085); ada = tombol like + stiker pakai animasi YouTube
  from: number;
  durationInFrames: number;
  stages: CtaStage[];
  cues: {kind: CtaStage['kind']; from: number; word: string}[];
};

export type Intro = {
  durationInFrames: number;
};

// Pakai `type`, bukan `interface`: props Remotion harus cocok sama Record<string, unknown>.
export type TimelineProps = {
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  audio: string;
  photoZoom: number;
  shots: Shot[];
  captions?: Caption[];
  bgm?: Bgm | Bgm[] | null;
  sfx?: Sfx[];
  intro?: Intro | null;
  overlays?: Overlay[];
  ctaScene?: FaktaCuilSceneData;
  captionStyle?: CaptionStyle;
  hookTransition?: HookTransition | null; // timeline lama (D-084)
  cutTransitions?: HookTransition[];
};
