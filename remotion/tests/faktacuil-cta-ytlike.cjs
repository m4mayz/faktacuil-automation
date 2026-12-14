// Tes markup CTA emoji pakai animasi like YouTube (D-085): tombol + stiker, plus fallback ke hati + Noto.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const {transformSync} = require('esbuild');

const LIKE = {fr: 60, op: 120, w: 48, h: 48, layers: []};
const React = require('react');
const load = Module._load;
Module._load = function (request) {
  if (request === '@remotion/lottie') {
    return {Lottie: () => React.createElement('div', {'data-lottie': 'true'})};
  }
  if (request === './Emojis') {
    return {useLottieJson: (src) => (src && src.startsWith('emoji/animated_like_') ? LIKE : null)};
  }
  if (request === 'remotion') {
    // Freeze asli butuh context komposisi; di SSR cukup catat frame-nya.
    const real = load.apply(this, arguments);
    return {...real, Freeze: ({frame, children}) => React.createElement('div', {'data-freeze': String(frame)}, children)};
  }
  return load.apply(this, arguments);
};

for (const ext of ['.ts', '.tsx']) {
  require.extensions[ext] = (mod, file) => {
    if (file.endsWith(`${path.sep}fonts.ts`)) {
      mod.exports = {MONTSERRAT: 'Montserrat', ANTON: 'Anton', ARIMO: 'Arimo'};
      return;
    }
    if (file.endsWith(`${path.sep}faktacuilAvatar.tsx`)) {
      mod.exports = {FaktaCuilAvatar: () => React.createElement('img', {src: 'avatar.png'})};
      return;
    }
    mod._compile(transformSync(fs.readFileSync(file, 'utf8'), {loader: ext === '.tsx' ? 'tsx' : 'ts', format: 'cjs'}).code, file);
  };
}
const {renderToStaticMarkup} = require('react-dom/server');
const {likeButtonFrame, likeStickerFrame, stickerShift} = require('../src/ytLike.ts');
const {FaktaCuilCtaVisual} = require('../src/FaktaCuilCta.tsx');

assert.equal(likeButtonFrame(-3, 60, 120), 0);
assert.equal(likeButtonFrame(10, 60, 120), 20);
assert.equal(likeButtonFrame(2.5, 60, 120), 5);
assert.equal(likeButtonFrame(100, 60, 120), 119);
assert.equal(likeStickerFrame(0, 60), 4);
assert.equal(likeStickerFrame(5, 60), 14);
assert.equal(likeStickerFrame(50, 60), 24);

// Bola olahraga di f24 masih di pojok kanan atas kanvas 48: stiker digeser biar ikon di tengah lingkaran.
const [cx, cy] = stickerShift('emoji/animated_like_cricket_dark_v2.json');
assert.ok(Math.abs(cx + 8.8) < 0.01 && Math.abs(cy - 9.9) < 0.01, `${cx},${cy}`);
assert.deepEqual(stickerShift('emoji/animated_like_cat_dark_v2.json'), [0, 0.4]);
assert.deepEqual(stickerShift('emoji/lain.json'), [0, 0]);
assert.deepEqual(stickerShift(undefined), [0, 0]);

const base = {
  style: 'faktacuil', format: 'emoji', emoji: '🐱', from: 0, durationInFrames: 150,
  stages: [{kind: 'like', from: 0, durationInFrames: 60, timing: 'word', triggerAt: 10}],
  cues: [{kind: 'like', from: 10, word: 'like'}],
};
const markup = (scene, frame) => renderToStaticMarkup(
  React.createElement(FaktaCuilCtaVisual, {scene: {...base, ...scene}, frame}));
const yt = {likeSrc: 'emoji/animated_like_cat_dark_v2.json'};
const parts = (html) => {
  const at = html.indexOf('data-cta-like="mobile"');
  return {sticker: at < 0 ? html : html.slice(0, at), button: at < 0 ? '' : html.slice(at)};
};

// Sebelum tap: jempol YouTube diam di f0, hati nggak ada.
const before = parts(markup(yt, 5));
assert.match(before.button, /data-cta-like-icon="youtube"[\s\S]*?data-freeze="0"[\s\S]*?data-lottie/);
assert.doesNotMatch(before.button, /data-cta-heart/);
assert.match(before.button, /data-cta-touch="true"/);
assert.doesNotMatch(before.sticker, /data-cta-emoji/);

// 5 frame setelah tap: tombol main f10, efek hati hilang, +1 tetap, stiker YouTube f14 di atas lingkaran gelap.
const after = parts(markup(yt, 15));
assert.match(after.button, /data-cta-like-icon="youtube"[\s\S]*?data-freeze="10"/);
assert.doesNotMatch(after.button, /data-cta-burst|data-cta-heart/);
assert.match(after.button, /data-cta-plus-one="true"/);
assert.match(after.sticker, /data-cta-emoji="youtube"[\s\S]*?data-cta-emoji-backdrop="true"[\s\S]*?data-freeze="14"/);
assert.doesNotMatch(after.sticker, /data-cta-emoji="(lottie|static)"/);

// Lama setelah tap: stiker ditahan di f24, tombol udah hilang.
const late = markup(yt, 100);
assert.match(late, /data-cta-emoji="youtube"[\s\S]*?data-freeze="24"/);
assert.doesNotMatch(late, /data-cta-like="mobile"/);

// Stiker kriket digeser (24-32.8, 24-14.1) × 600/48 px; tombol like tetap pakai bingkai asli YouTube.
const cricket = parts(markup({likeSrc: 'emoji/animated_like_cricket_dark_v2.json'}, 15));
assert.match(cricket.sticker, /translate:calc\(-50% \+ -110px\) calc\(-50% \+ 123\.75px\)/);
assert.doesNotMatch(cricket.button, /calc\(-50%/);

// Tanpa likeSrc, atau file-nya gagal dimuat: tampilan lama (hati + emoji statis).
for (const scene of [{}, {likeSrc: 'emoji/rusak.json'}]) {
  const old = markup(scene, 15);
  assert.match(old, /data-cta-heart="filled"/);
  assert.match(old, /data-cta-burst="true"/);
  assert.match(old, /data-cta-emoji="static"/);
  assert.doesNotMatch(old, /youtube/);
}
console.log('faktacuil cta ytlike: OK');
