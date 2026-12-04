const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const {transformSync} = require('esbuild');
const React = require('react');
const {renderToStaticMarkup} = require('react-dom/server');

const load = Module._load;
Module._load = function(request, parent, isMain) {
  const actual = load.apply(this, arguments);
  if (request !== 'remotion') return actual;
  return {...actual, Sequence: ({children}) => children, useCurrentFrame: () => 5, useVideoConfig: () => ({fps: 30})};
};
for (const ext of ['.ts', '.tsx']) {
  require.extensions[ext] = (mod, file) => {
    if (file.endsWith(`${path.sep}fonts.ts`)) {
      mod.exports = {ANTON: 'Anton', ARIMO: 'Arimo', FREDOKA: 'Fredoka'};
      return;
    }
    mod._compile(transformSync(fs.readFileSync(file, 'utf8'), {loader: ext.slice(1), format: 'cjs'}).code, file);
  };
}
const {Captions} = require('../src/Captions.tsx');
const captions = [{text: 'ORKA', from: 0, durationInFrames: 12, color: '#FFC53D'}];
const mark = (style) => renderToStaticMarkup(React.createElement(Captions, {captions, style}));
assert.match(mark('faktacuil'), /font-family:Fredoka;font-weight:700[^>]*>ORKA</);
assert.match(mark(undefined), /font-family:Anton[^>]*>ORKA</);
console.log('caption fonts: OK');
