// Tes markup CTA emoji: stiker animasi like YouTube (D-085), tombol selalu hati (D-088), plus fallback ke Noto.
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

// Tombol selalu hati (D-088): jempol YouTube di tombol bikin ikon tema muncul dua.
const before = parts(markup(yt, 5));
assert.match(before.button, /data-cta-heart="outline"/);
assert.doesNotMatch(before.button, /youtube|data-lottie/);
assert.match(before.button, /data-cta-touch="true"/);
assert.doesNotMatch(before.sticker, /data-cta-emoji/);

// 5 frame setelah tap: hati + burst + +1 di tombol, stiker YouTube f14 tanpa lingkaran.
const after = parts(markup(yt, 15));
assert.match(after.button, /data-cta-heart="filled"/);
assert.match(after.button, /data-cta-burst="true"/);
assert.match(after.button, /data-cta-plus-one="true"/);
assert.doesNotMatch(after.button, /youtube/);
assert.match(after.sticker, /data-cta-emoji="youtube"[\s\S]*?data-freeze="14"/);
assert.doesNotMatch(after.sticker, /backdrop|border-radius:50%/);
assert.doesNotMatch(after.sticker, /data-cta-emoji="(lottie|static)"/);
assert.equal((after.sticker.match(/data-lottie/g) || []).length, 1);

// Lama setelah tap: stiker ditahan di f24, tombol udah hilang.
const late = markup(yt, 100);
assert.match(late, /data-cta-emoji="youtube"[\s\S]*?data-freeze="24"/);
assert.doesNotMatch(late, /data-cta-like="mobile"/);

// Stiker kriket digeser (24-32.8, 24-14.1) × 600/48 px biar ikonnya di tengah.
const cricket = parts(markup({likeSrc: 'emoji/animated_like_cricket_dark_v2.json'}, 15));
assert.match(cricket.sticker, /translate:calc\(-50% \+ -110px\) calc\(-50% \+ 123\.75px\)/);

// Tanpa likeSrc, atau file-nya gagal dimuat: tampilan lama (hati + emoji statis).
for (const scene of [{}, {likeSrc: 'emoji/rusak.json'}]) {
  const old = markup(scene, 15);
  assert.match(old, /data-cta-heart="filled"/);
  assert.match(old, /data-cta-burst="true"/);
  assert.match(old, /data-cta-emoji="static"/);
  assert.doesNotMatch(old, /youtube/);
}
// emoji_subscribe: ikon YouTube tetap tampil pas tombol subscribe muncul, tanpa stiker tema.
const subScene = {
  ...yt, format: 'emoji_subscribe',
  stages: [...base.stages, {kind: 'subscribe', from: 60, durationInFrames: 90, timing: 'word', triggerAt: 0}],
  cues: [...base.cues, {kind: 'subscribe', from: 60, word: 'subscribe'}],
};
const subscribed = markup(subScene, 80);
assert.match(subscribed, /data-cta-emoji="youtube"/);
assert.match(subscribed, /data-cta-subscribe="mobile"[\s\S]*Disubscribe/);
assert.doesNotMatch(subscribed, /data-cta-sticker|data-cta-like="mobile"/);
assert.doesNotMatch(markup(subScene, 40), /data-cta-subscribe/);
console.log('faktacuil cta ytlike: OK');
