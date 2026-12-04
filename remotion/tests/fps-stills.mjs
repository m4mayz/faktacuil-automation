// Render banyak still dari 1 bundle, dipakai tests/test_fps_equivalence.py (30 vs 60fps, D-072).
// Pakai: node tests/fps-stills.mjs <jobs.json>; jobs.json = {publicDir, outDir, jobs: [{name, props, frames}]}
import fs from 'node:fs';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {openBrowser, renderStill, selectComposition} from '@remotion/renderer';

const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), publicDir: path.resolve(spec.publicDir)});
const browser = await openBrowser('chrome');
try {
  fs.mkdirSync(spec.outDir, {recursive: true});
  for (const job of spec.jobs) {
    const composition = await selectComposition({serveUrl, id: 'ShortVideo', inputProps: job.props, puppeteerInstance: browser});
    for (const frame of job.frames) {
      await renderStill({
        composition, serveUrl, inputProps: job.props, frame, scale: 0.5, puppeteerInstance: browser,
        output: path.join(spec.outDir, `${job.name}_${frame}.png`),
      });
    }
  }
} finally {
  await browser.close({silent: true});
}
