// Tes logic murni transisi cut: pasangan shot + timeline lama.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {transformSync} = require('esbuild');

require.extensions['.ts'] = (mod, file) => {
  mod._compile(transformSync(fs.readFileSync(file, 'utf8'), {loader: 'ts', format: 'cjs'}).code, file);
};
const {transitionPairs, timelineTransitions} = require('../src/hookTransition.ts');

const t = (from) => ({type: 'blurSlide', from, durationInFrames: 12});
const shots = [0, 40, 70, 120, 160].map((from) => ({from, durationInFrames: 40}));
const pairs = (list) => transitionPairs(shots, list).map(({prev, next}) => [prev, next]);

assert.deepEqual(pairs([t(40)]), [[0, 1]]);
assert.deepEqual(pairs([t(160), t(40)]), [[0, 1], [3, 4]]);
// shot 1 udah kepakai cut 40, jadi cut 70 dilewat
assert.deepEqual(pairs([t(40), t(70)]), [[0, 1]]);
assert.deepEqual(pairs([t(0), t(55)]), []);
assert.deepEqual(transitionPairs(shots, [t(120)])[0].transition, t(120));

assert.deepEqual(timelineTransitions([t(40), t(160)], t(70)), [t(40), t(160)]);
assert.deepEqual(timelineTransitions(undefined, t(70)), [t(70)]);
assert.deepEqual(timelineTransitions(undefined, null), []);
assert.deepEqual(timelineTransitions(undefined, undefined), []);

console.log('hook transition: OK');
