// Tes logic murni transisi habis hook: pasangan shot + fallback kalau HTML-in-canvas nggak ada.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {transformSync} = require('esbuild');

require.extensions['.ts'] = (mod, file) => {
  mod._compile(transformSync(fs.readFileSync(file, 'utf8'), {loader: 'ts', format: 'cjs'}).code, file);
};
const {hookPair, presentationName} = require('../src/hookTransition.ts');

const shots = [{from: 0, durationInFrames: 40}, {from: 40, durationInFrames: 30}, {from: 70, durationInFrames: 50}];
assert.deepEqual(hookPair(shots, {type: 'pushCut', from: 40, durationInFrames: 12}), {prev: 0, next: 1});
assert.deepEqual(hookPair(shots, {type: 'pushCut', from: 70, durationInFrames: 12}), {prev: 1, next: 2});
assert.equal(hookPair(shots, {type: 'pushCut', from: 0, durationInFrames: 12}), null);
assert.equal(hookPair(shots, {type: 'pushCut', from: 55, durationInFrames: 12}), null);
assert.equal(hookPair(shots, null), null);
assert.equal(hookPair(shots, undefined), null);

assert.equal(presentationName('crossZoom', false), 'pushCut');
assert.equal(presentationName('blurSlide', false), 'pushCut');
assert.equal(presentationName('blurSlide', true), 'blurSlide');
assert.equal(presentationName('crossZoom', true), 'crossZoom');
assert.equal(presentationName('pushCut', false), 'pushCut');
console.log('hook transition: OK');
