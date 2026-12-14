"""HTML halaman brief: video source tetap kelihatan sambil ngisi link klip per shot, di HP maupun desktop."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from faktacuil.manual.links import IMAGE_EXTS, SPEEDS, TRANSITION_SFX

_CSS = """
:root {
  color-scheme: light;
  --bg: #eef3fb;
  --s1: #ffffff;
  --s2: #f2f5fa;
  --s3: #e4eaf4;
  --line: rgba(30, 60, 110, 0.10);
  --line-2: rgba(30, 60, 110, 0.18);
  --edge: #7d8aa1;
  --t1: #14213a;
  --t2: #46536b;
  --t3: #56627a;
  --ink: #ffffff;
  --accent: #1f6fd8;
  --blue-soft: #dbe9ff;
  --brand: #ffc53d;
  --brand-ink: #2a1a0e;
  --brand-text: #8f5c00;
  --blue-text: #1a5fc0;
  --field: #f7f9fd;
  --field-edge: #5b7fc0;
  --teal: #0a6f68;
  --teal-soft: #d6f5f2;
  --green-soft: #dcf5e6;
  --red-soft: #fde3e0;
  --yellow-soft: #fff1c7;
  --ok: #166b3a;
  --warn: #b45f06;
  --err: #b8322a;
  --r-sm: 6px;
  --r: 8px;
  --r-lg: 12px;
  --tap: 36px;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, "SF Mono", "Cascadia Mono", "Roboto Mono", Consolas, monospace;
  --topbar-h: 96px;
  --dock-h: 0px;
  accent-color: var(--accent);
  scrollbar-color: #b7c2d6 var(--bg);
}
@media (pointer: coarse) {
  :root { --tap: 44px; }
}
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
html {
  -webkit-text-size-adjust: 100%;
  scroll-padding-top: calc(var(--topbar-h) + 8px);
  scroll-padding-bottom: calc(var(--dock-h) + 16px);
}
body {
  margin: 0;
  background: var(--bg);
  color: var(--t1);
  font: 400 15px/1.5 var(--sans);
  overflow-wrap: break-word;
}
button, input, select { font: inherit; color: inherit; }
button, summary, select, label.btn, .pill, .check { cursor: pointer; }
button:disabled, select:disabled, input:disabled { cursor: not-allowed; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
img, video { max-inline-size: 100%; }
.mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
.sr-only {
  position: absolute; inline-size: 1px; block-size: 1px; overflow: hidden;
  clip-path: inset(50%); white-space: nowrap;
}
.skip {
  position: absolute; left: 8px; top: -64px; z-index: 50;
  padding: 8px 12px; border-radius: var(--r); background: var(--t1); color: var(--ink);
  font-weight: 500; text-decoration: none;
}
.skip:focus { top: 8px; }

/* Bar atas: judul, progres, dan strip shot. Satu-satunya bar sticky di atas. */
.topbar {
  position: sticky; top: 0; z-index: 20;
  background: var(--bg);
  border-bottom: 1px solid var(--line);
  padding-top: env(safe-area-inset-top, 0px);
}
.topbar-row {
  display: flex; align-items: center; gap: 12px;
  max-inline-size: 1440px; margin: 0 auto;
  min-block-size: 48px; padding: 6px 16px;
}
.title { margin: 0; font-size: 16px; font-weight: 600; white-space: nowrap; }
.title .mono { padding: 1px 6px; border-radius: 4px; background: var(--brand); color: var(--brand-ink); font-weight: 600; }
.stats { margin: 0; font-size: 13px; color: var(--t2); font-variant-numeric: tabular-nums; white-space: nowrap; }
.stats .dur { color: var(--t3); }
.sync { margin: 0 0 0 auto; font-size: 13px; color: var(--t2); min-inline-size: 0; text-align: right; }
.strip {
  position: relative;
  display: flex; gap: 4px; overflow-x: auto;
  max-inline-size: 1440px; margin: 0 auto;
  padding: 0 16px 8px;
}
.shot-chip {
  flex: 0 0 auto;
  inline-size: max(44px, calc(var(--d) * 14px));
  min-block-size: var(--tap);
  display: flex; flex-direction: column; justify-content: center; align-items: flex-start;
  padding: 2px 8px;
  position: relative;
  border: 1px dashed var(--edge); border-radius: var(--r-sm);
  background: transparent; color: var(--t3);
  font: 500 12px/1.15 var(--mono);
  transition: background-color 0.12s var(--ease), opacity 0.12s var(--ease);
}
.shot-chip .chip-dur { font-size: 10px; color: var(--t3); }
.shot-chip.is-filled { border-style: solid; border-color: transparent; background: var(--blue-soft); color: var(--t1); }
.shot-chip[data-state="error"]::after, .shot-chip[data-state="warn"]::after {
  content: ""; position: absolute; left: 6px; right: 6px; bottom: 3px;
  block-size: 2px; border-radius: 1px; background: var(--err);
}
.shot-chip[data-state="warn"]::after { background: var(--warn); }
.shot-chip[aria-current="true"] { box-shadow: inset 0 0 0 2px var(--accent); color: var(--t1); }
.shot-chip.is-dim { opacity: 0.35; }

/* Layout: satu kolom di HP/tablet, dua kolom (player sticky kiri) mulai 1024px. */
.app {
  max-inline-size: 1440px; margin: 0 auto;
  padding: 16px 12px calc(var(--dock-h) + 24px);
}
.main { display: flex; flex-direction: column; gap: 16px; min-inline-size: 0; }

.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-block-size: var(--tap); padding: 0 14px;
  border: 1px solid var(--edge); border-radius: var(--r);
  background: var(--s2); color: var(--t1);
  font-size: 14px; font-weight: 500; line-height: 1.2; text-align: center;
  transition: background-color 0.12s var(--ease), border-color 0.12s var(--ease);
}
.btn:active:not(:disabled) { transform: scale(0.98); }
.btn:disabled { color: var(--t3); border-style: dashed; background: transparent; }
.btn.primary { background: var(--brand); border-color: var(--brand); color: var(--brand-ink); font-weight: 600; }
.btn-blue { background: var(--accent); border-color: var(--accent); color: var(--ink); font-weight: 600; }
.btn-green { background: var(--green-soft); border-color: var(--ok); color: var(--ok); }
.btn-red { background: var(--red-soft); border-color: var(--err); color: var(--err); }
.btn-teal { background: var(--teal-soft); border-color: var(--teal); color: var(--teal); }
.btn.upload { position: relative; overflow: hidden; }
.btn.upload input { position: absolute; inset: 0; opacity: 0; cursor: pointer; font-size: 0; }
.btn.upload:focus-within { outline: 2px solid var(--accent); outline-offset: 2px; }
@media (hover: hover) {
  .btn:hover:not(:disabled) { background: var(--s3); }
  .btn.primary:hover:not(:disabled) { background: #ffd166; }
  .btn-blue:hover:not(:disabled) { background: #1a60bd; }
  .btn-green:hover:not(:disabled) { background: #c6eed6; }
  .btn-red:hover:not(:disabled) { background: #fbd0cb; }
  .btn-teal:hover:not(:disabled) { background: #bfeee9; }
  .shot-chip:hover { background: var(--s2); }
  .shot-chip.is-filled:hover { background: #c8dcfb; }
}
.icon-btn {
  position: relative;
  display: inline-grid; place-items: center;
  inline-size: var(--tap); block-size: var(--tap); padding: 0;
  border: 0; border-radius: var(--r); background: transparent; color: var(--t1);
}
.icon-btn svg { position: relative; }
@media (hover: hover) {
  .icon-btn:hover { background: var(--s3); }
}

/* Player source: satu elemen video, posisinya diatur CSS per mode. */
.player { position: relative; background: #000; }
.player video {
  display: block; inline-size: 100%;
  aspect-ratio: 9 / 16; object-fit: contain; background: #000;
}
.player-bar { display: flex; align-items: center; justify-content: space-between; gap: 4px; padding: 4px 8px; background: var(--s1); }
.player-btns { display: flex; align-items: center; gap: 2px; }
.player-time { font: 500 13px/1 var(--mono); font-variant-numeric: tabular-nums; color: var(--t2); }
.player-hint { display: none; }
.player-tab { display: none; }
.i-shrink { display: none; }
.player[data-mode="big"] .i-expand { display: none; }
.player[data-mode="big"] .i-shrink { display: block; }

@media (max-width: 1023.98px) {
  :root { --dock-h: calc(60px + env(safe-area-inset-bottom, 0px)); }
  .player {
    position: fixed; z-index: 25;
    right: 12px; bottom: calc(var(--dock-h) + 12px);
    border-radius: var(--r-lg); overflow: hidden;
    box-shadow: 0 8px 24px rgba(20, 33, 58, 0.28);
    transition: transform 0.18s var(--ease), visibility 0.18s;
  }
  .player[data-mode="mini"] { inline-size: clamp(104px, 26vw, 168px); }
  .player[data-mode="mini"] .player-bar, .player[data-mode="mini"] .player-btns { display: contents; }
  .player[data-mode="mini"] #player-size { position: absolute; top: 0; left: 0; }
  .player[data-mode="mini"] #player-hide { position: absolute; top: 0; right: 0; }
  .player[data-mode="mini"] #player-pip { display: none; }
  .player[data-mode="mini"] .icon-btn { color: #ffffff; background: transparent; }
  .player[data-mode="mini"] .icon-btn::before {
    content: ""; position: absolute; inset: 9px; border-radius: 50%;
    background: rgba(0, 0, 0, 0.62);
  }
  .player[data-mode="mini"] .player-time {
    position: absolute; left: 6px; bottom: 6px; pointer-events: none;
    padding: 2px 4px; border-radius: 4px; background: rgba(0, 0, 0, 0.62);
    font-size: 11px; color: #ffffff;
  }
  .player[data-mode="mini"]:not(.is-playing) .player-hint {
    display: grid; place-items: center;
    position: absolute; inset: 0; pointer-events: none; color: #ffffff;
  }
  .player[data-mode="mini"]:not(.is-playing) .player-hint span {
    display: grid; place-items: center; inline-size: 36px; block-size: 36px;
    border-radius: 50%; background: rgba(0, 0, 0, 0.62);
  }
  .player[data-mode="big"] {
    left: 0; right: 0; bottom: var(--dock-h);
    display: flex; flex-direction: column;
    border-radius: var(--r-lg) var(--r-lg) 0 0;
  }
  .player[data-mode="big"] .player-bar { order: -1; }
  .player[data-mode="big"] video { block-size: 55dvh; aspect-ratio: auto; }
  .player[data-mode="hidden"] { transform: translateX(calc(100% + 24px)); visibility: hidden; }
  body[data-player="hidden"] .player-tab {
    position: fixed; z-index: 25; right: 0; bottom: calc(var(--dock-h) + 12px);
    display: inline-flex; align-items: center; gap: 6px;
    min-block-size: var(--tap); padding: 0 12px 0 10px;
    border: 1px solid var(--line-2); border-right: 0; border-radius: var(--r) 0 0 var(--r);
    background: var(--s2); color: var(--t1); font-size: 13px; font-weight: 500;
  }
  body[data-player="mini"] .app { padding-bottom: calc(var(--dock-h) + 24px + clamp(104px, 26vw, 168px) * 16 / 9); }
  body[data-player="big"] .app { padding-bottom: calc(var(--dock-h) + 55dvh + 72px); }
  body.typing .player { transform: translateX(calc(100% + 24px)); visibility: hidden; }
  body.typing .player-tab, body.typing .dock { visibility: hidden; }
  body.typing .strip { display: none; }
  .desktop-only { display: none !important; }
}
@media (max-width: 479.98px) {
  .stats .grp, .stats .dur { display: none; }
}
@media (min-width: 1024px) {
  .app { padding: 24px 24px 48px; }
  .app:not(.has-player) { max-inline-size: 1040px; }
  .app.has-player {
    display: grid; align-items: start; gap: 24px;
    grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
  }
  .player-col { position: sticky; top: calc(var(--topbar-h) + 16px); }
  .player { border: 1px solid var(--line-2); border-radius: var(--r-lg); overflow: hidden; background-clip: padding-box; }
  .player video { max-block-size: calc(100dvh - var(--topbar-h) - 96px); }
  #player-size, #player-hide { display: none; }
  .dock { display: none !important; }
}

/* Dock HP: status simpan + tombol Simpan, nempel di bawah. */
.dock {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 30;
  display: flex; align-items: center; gap: 12px;
  padding: 8px 12px calc(8px + env(safe-area-inset-bottom, 0px));
  background: var(--s1); border-top: 1px solid var(--line);
}
.dock-msg {
  flex: 1; min-inline-size: 0; margin: 0;
  font-size: 13px; color: var(--t2);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.dock .btn { min-block-size: 44px; padding: 0 20px; }

/* Panel progres pipeline. */
.progress {
  display: grid; gap: 8px; padding: 12px 16px;
  background: var(--s1); border: 1px solid var(--line); border-radius: var(--r-lg);
}
.progress[data-state="failed"] { border-color: rgba(184, 50, 42, 0.45); }
.progress-head { margin: 0; font-weight: 600; }
.meter-row { display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; font-size: 13px; color: var(--t2); }
.meter-row progress { grid-column: 1 / -1; inline-size: 100%; block-size: 6px; }
.progress pre {
  margin: 0; max-block-size: 160px; overflow: auto;
  padding: 8px; border-radius: var(--r); background: var(--bg);
  font: 12px/1.5 var(--mono); color: var(--t2); white-space: pre-wrap;
}

/* Pengaturan video (BGM, SFX transisi), ketutup default. */
details > summary { list-style: none; }
details > summary::-webkit-details-marker { display: none; }
.settings > summary::after, .sfx > summary::after {
  content: ""; display: inline-block; flex: none;
  inline-size: 7px; block-size: 7px; margin: 0 4px 3px auto;
  border-right: 1.5px solid currentColor; border-bottom: 1.5px solid currentColor;
  transform: rotate(45deg); transition: transform 0.16s var(--ease);
}
details[open] > summary::after { transform: rotate(-135deg); margin-bottom: -3px; }
.settings { background: var(--s1); border: 1px solid var(--line); border-radius: var(--r-lg); }
.settings > summary {
  display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 2px 12px;
  min-block-size: 52px; padding: 10px 16px; font-weight: 600;
}
.settings > summary::after { grid-column: 2; grid-row: 1 / span 2; }
.settings-sum { grid-column: 1; font-weight: 400; font-size: 13px; color: var(--t2); }
.settings-body { display: grid; gap: 20px; padding: 4px 16px 16px; }
.settings-body h3, .bgm-picker > label {
  display: block; margin: 0 0 8px; font-size: 13px; font-weight: 600; color: var(--t2);
}
.settings-body p { margin: 8px 0 0; font-size: 13px; color: var(--t3); }
.bgm-controls { display: flex; flex-wrap: wrap; gap: 8px; }
.bgm-controls select { flex: 1 1 220px; }
select {
  min-block-size: var(--tap); padding: 0 8px;
  background: var(--field); border: 1px solid var(--field-edge); border-radius: var(--r);
}
.options { display: flex; flex-wrap: wrap; gap: 6px; }
.pill { position: relative; display: inline-flex; }
.pill input { position: absolute; inset: 0; margin: 0; opacity: 0; cursor: pointer; }
.pill span {
  display: inline-flex; align-items: center;
  min-block-size: var(--tap); padding: 0 12px;
  border: 1px solid var(--edge); border-radius: var(--r);
  font-size: 13px; color: var(--t2);
  transition: background-color 0.12s var(--ease);
}
.pill input:checked + span { background: var(--brand); border-color: var(--brand); color: var(--brand-ink); font-weight: 500; }
.pill input:focus-visible + span { outline: 2px solid var(--accent); outline-offset: 2px; }
.ref-time { font: 500 11px var(--mono); color: var(--t3); }

/* Daftar shot. */
.shots-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
.shots-head h2 { margin: 0; font-size: 16px; font-weight: 600; }
.filters { display: flex; gap: 4px; padding: 3px; background: var(--s1); border: 1px solid var(--line); border-radius: var(--r); }
.filter-btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-block-size: var(--tap); padding: 0 12px;
  border: 0; border-radius: 6px; background: transparent; color: var(--t2);
  font-size: 13px; font-weight: 500;
}
.filter-btn span { font-family: var(--mono); font-variant-numeric: tabular-nums; color: var(--t3); }
.filter-btn[aria-pressed="true"] { background: var(--blue-soft); color: var(--t1); box-shadow: inset 0 0 0 1px var(--line-2); }
.filter-btn[aria-pressed="true"] span { color: var(--t2); }
.filter-btn.has-issue span { color: var(--err); }
#count-filled { color: var(--ok); }
@media (max-width: 559.98px) {
  .filters { inline-size: 100%; overflow-x: auto; }
  .filter-btn { flex: 1 0 auto; padding: 0 10px; }
}
.filter-empty { margin: 0; padding: 24px 16px; text-align: center; color: var(--t2); background: var(--s1); border: 1px dashed var(--line-2); border-radius: var(--r-lg); }
.shots { display: flex; flex-direction: column; gap: 12px; container: shots / inline-size; }
.shot {
  display: grid; gap: 12px;
  grid-template-columns: minmax(0, 1fr);
  grid-template-areas: "head" "script" "ref" "link";
  padding: 12px;
  background: var(--s1); border: 1px solid var(--line); border-radius: var(--r-lg);
}
.shot[data-status="error"] { border-color: rgba(184, 50, 42, 0.45); }
.shot[data-status="warn"] { border-color: rgba(180, 95, 6, 0.45); }
@container shots (min-width: 720px) {
  .shot {
    gap: 12px 20px; padding: 16px;
    grid-template-columns: minmax(0, 5fr) minmax(0, 6fr);
    grid-template-areas: "head head" "script link" "ref link";
    grid-template-rows: auto auto 1fr;
    align-items: start;
  }
}
.shot-head { grid-area: head; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.shot-num { margin: 0 4px 0 0; padding: 5px 7px; border-radius: 6px; background: var(--brand); font: 700 15px/1 var(--mono); font-variant-numeric: tabular-nums; color: var(--brand-ink); }
.beat > button {
  display: inline-flex; align-items: center; gap: 6px;
  min-block-size: var(--tap); padding: 0 10px;
  border: 1px solid var(--teal); border-radius: var(--r);
  background: var(--teal-soft); color: var(--teal);
  font: 500 13px var(--mono); font-variant-numeric: tabular-nums;
}
.beat > button.is-playing { background: var(--teal); border-color: var(--teal); color: var(--ink); }
.beat > button:disabled { color: var(--t3); border-color: var(--edge); border-style: dashed; background: transparent; }
@media (hover: hover) {
  .beat > button:hover:not(:disabled):not(.is-playing) { background: #bfeee9; }
}
.z-badge { padding: 2px 8px; border-radius: var(--r-sm); background: var(--s2); font-size: 12px; font-weight: 500; color: var(--t2); }
.z-badge.video { background: var(--blue-soft); color: var(--blue-text); }
.z-badge.photo { background: var(--green-soft); color: var(--ok); }
.z-badge.group { background: var(--yellow-soft); color: var(--brand-text); }
.state { margin-left: auto; font-size: 12px; font-weight: 500; color: var(--t3); text-align: right; }
.state.saved { color: var(--t2); }
.state.ok { color: var(--ok); }
.state.warn { color: var(--warn); }
.state.error { color: var(--err); }
.prefetch { font: 500 12px var(--mono); color: var(--t3); }
.prefetch:empty { display: none; }
.prefetch.pf-download { color: var(--t2); }
.prefetch.pf-siap { color: var(--ok); }
.prefetch.pf-gagal { color: var(--err); }
.shot-script { grid-area: script; margin: 0; font-size: 15px; line-height: 1.55; text-wrap: pretty; }
.shot-ref { grid-area: ref; display: flex; flex-direction: column; gap: 8px; min-inline-size: 0; }
.refs { display: flex; flex-wrap: wrap; gap: 6px; }
.refs figure { margin: 0; display: flex; flex-direction: column; align-items: center; gap: 4px; }
.refs-label { margin: 0 0 6px; font-size: 12px; color: var(--t3); }
.refs-hint { margin: 0; padding: 12px 16px; font-size: 13px; color: var(--t2); background: var(--yellow-soft); border-radius: var(--r-lg); }
.refs-hint code { font: 12px var(--mono); overflow-wrap: anywhere; }
.ref {
  display: block; padding: 0; border: 0; border-radius: var(--r-sm); overflow: hidden;
  background: var(--s2);
}
.ref img { display: block; inline-size: 54px; block-size: 96px; object-fit: cover; }
.kw-row { display: flex; flex-wrap: wrap; gap: 6px; }
.kw {
  display: inline-flex; align-items: center; gap: 6px;
  min-block-size: var(--tap); max-inline-size: 100%; padding: 0 10px;
  border: 1px solid transparent; border-radius: var(--r);
  background: var(--s2); color: var(--t1); font-size: 13px; text-align: left;
}
.kw svg { flex: none; color: var(--brand-text); }
.kw.copied { border-color: var(--accent); color: var(--t1); }
.kw.copied svg { color: var(--accent); }
@media (hover: hover) {
  .kw:hover { background: var(--s3); }
}
.kw-empty { font-size: 13px; color: var(--t3); }
.shot-link { grid-area: link; display: flex; flex-direction: column; gap: 8px; min-inline-size: 0; }
.link-label { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; font-size: 13px; color: var(--t2); }
.source-token { font: 500 12px var(--mono); color: var(--blue-text); }
.link-input, .field input {
  background: var(--field); color: var(--t1);
  border: 1px solid var(--field-edge); border-radius: var(--r);
}
.link-input { inline-size: 100%; min-block-size: 44px; padding: 8px 12px; font-size: 16px; }
.link-input::placeholder, .field input::placeholder { color: var(--t3); }
.link-actions { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.tools { display: flex; flex-direction: column; gap: 8px; padding-top: 10px; border-top: 1px solid var(--line); }
.tool-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
.field { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: var(--t2); }
.field input { inline-size: 72px; min-block-size: var(--tap); padding: 0 8px; font: 500 16px var(--mono); font-variant-numeric: tabular-nums; }
.check { display: inline-flex; align-items: center; gap: 8px; min-block-size: var(--tap); font-size: 14px; color: var(--t2); }
.check input { inline-size: 18px; block-size: 18px; margin: 0; }
.vol-pick { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.bgm-ref { font: 500 12px var(--mono); color: var(--t3); }
.preview-stage { border-radius: var(--r); overflow: hidden; background: #000; }
.preview-stage:not(:has(video, img)) { padding: 12px; background: var(--s2); color: var(--t2); font-size: 13px; }
.preview-media { display: block; inline-size: 100%; max-block-size: 60dvh; object-fit: contain; background: #000; }
.preview-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 8px; background: var(--s2); }
.preview-pos { font: 500 12px var(--mono); font-variant-numeric: tabular-nums; color: var(--t2); }
.sfx > summary { display: flex; align-items: center; gap: 6px; min-block-size: var(--tap); font-size: 14px; color: var(--t2); }
.sfx > summary [data-sfx-summary] { color: var(--t1); }
.sfx-row { display: flex; flex-wrap: wrap; gap: 6px; padding: 4px 0 8px; }
.sfx-time { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }

.toast {
  position: fixed; z-index: 40; left: 50%; top: calc(var(--topbar-h) + 8px);
  max-inline-size: calc(100vw - 32px);
  padding: 8px 14px; border-radius: var(--r);
  background: var(--t1); color: var(--ink); font-size: 14px; font-weight: 500;
  opacity: 0; pointer-events: none; transform: translate(-50%, -6px);
  transition: opacity 0.16s var(--ease), transform 0.16s var(--ease);
}
.toast.show { opacity: 1; transform: translate(-50%, 0); }
.lightbox { padding: 0; border: 0; background: transparent; max-inline-size: 100vw; max-block-size: 100dvh; }
.lightbox::backdrop { background: rgba(0, 0, 0, 0.85); }
.lightbox img { display: block; max-inline-size: 92vw; max-block-size: 88dvh; border-radius: var(--r); }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition-duration: 0s !important; scroll-behavior: auto !important; }
}
"""

_JS = r"""
let toastTimer = null;
function showToast(text) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = text;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2200);
}

function setMsg(text, withToast = false) {
  const m1 = document.getElementById('msg');
  if (m1) m1.textContent = text || 'Tersimpan otomatis';
  const m2 = document.getElementById('mobile-msg');
  if (m2) m2.textContent = text || 'Tersimpan otomatis';
  if (withToast && text) showToast(text);
}

function clockNow() {
  return new Date().toLocaleTimeString('id-ID', {hour: '2-digit', minute: '2-digit'});
}

function reduceMotion() {
  return matchMedia('(prefers-reduced-motion: reduce)').matches;
}

async function saveBgm(select) {
  const audio = document.getElementById('bgm-audio');
  const previewButton = document.getElementById('bgm-preview');
  audio.removeAttribute('src');
  audio.load();
  bgmPreviewState('idle');
  const status = document.getElementById('bgm-status');
  const restoreFocus = document.activeElement === select;
  previewButton.disabled = true;
  select.disabled = true;
  status.textContent = 'Menyimpan BGM…';
  try {
    const response = await fetch('/api/bgm', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({track: select.value || null}),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'BGM gagal disimpan. Coba pilih lagi.');
    select.dataset.saved = result.track || '';
    status.textContent = 'BGM tersimpan untuk Short ini.';
    loadBgmVolume();
  } catch (error) {
    select.value = select.dataset.saved;
    status.textContent = 'BGM gagal disimpan. Refresh brief atau coba pilih lagi.';
  } finally {
    select.disabled = false;
    previewButton.disabled = false;
    if (restoreFocus && document.activeElement === document.body) select.focus({preventScroll: true});
    updateSettingsSummary();
  }
}

function bgmPreviewState(state) {
  const button = document.getElementById('bgm-preview');
  const playing = state === 'loading' || state === 'playing';
  button.textContent = playing ? 'Jeda preview' : 'Preview BGM';
  document.getElementById('bgm-preview-status').textContent = {
    loading: 'Memuat cuplikan BGM…',
    error: 'Preview BGM gagal. Coba putar lagi.',
  }[state] || '';
}

async function toggleBgmPreview() {
  const select = document.getElementById('brief-bgm');
  const audio = document.getElementById('bgm-audio');
  const track = select.value || select.dataset.default;
  if (!track) return;
  if (!audio.paused) return audio.pause();
  const src = '/api/bgm-preview?' + new URLSearchParams({track});
  if (audio.getAttribute('src') !== src || audio.error) audio.src = src;
  bgmPreviewState('loading');
  try {
    await audio.play();
  } catch (error) {
    if (error.name !== 'AbortError' && audio.getAttribute('src') === src) bgmPreviewState('error');
  }
}

function updateSettingsSummary() {
  const el = document.getElementById('settings-sum');
  if (!el) return;
  const parts = [];
  const bgm = document.getElementById('brief-bgm');
  if (bgm) parts.push('BGM: ' + (bgm.value ? bgm.options[bgm.selectedIndex].text : 'Default'));
  const tr = document.querySelector('input[name="transition-sfx"]:checked');
  if (tr && tr.nextElementSibling) parts.push('Transisi: ' + tr.nextElementSibling.textContent);
  el.textContent = parts.join(' · ');
}

function detectSourceToken(rawUrl) {
  const v = (rawUrl || '').trim().toLowerCase();
  if (!v) return '';
  if (v.startsWith('file:')) return 'File upload';
  if (v.includes('douyin.com')) return 'Douyin';
  if (v.includes('tiktok.com')) return 'TikTok';
  if (v.includes('pinterest.com') || v.includes('pin.it')) return 'Pinterest';
  if (v.includes('youtube.com') || v.includes('youtu.be')) return 'YouTube';
  if (v.includes('instagram.com')) return 'Instagram';
  return 'Link web';
}

function shotValue(idx) {
  const inp = document.querySelector(`input[data-shot="${idx}"]`);
  return inp ? inp.value.trim() : '';
}

function isIssue(box) {
  const st = box.dataset.status || '';
  return !!shotValue(box.dataset.shotBox) && (st === 'error' || st === 'warn');
}

function updateLiveCounts() {
  const boxes = document.querySelectorAll('[data-shot-box]');
  const total = boxes.length;
  let filled = 0;
  let issue = 0;
  const groups = {};

  boxes.forEach(box => {
    const idx = box.dataset.shotBox;
    const val = shotValue(idx);
    const hasVal = val.length > 0;
    const rawStatus = box.dataset.status || '';
    const badge = box.querySelector(`[data-state-badge="${idx}"]`);
    const tokenEl = box.querySelector(`[data-token-badge="${idx}"]`);
    const tools = document.querySelector(`[data-clip-tools="${idx}"]`);
    const chip = document.getElementById(`timeline-chip-${idx}`);

    if (tokenEl) tokenEl.textContent = detectSourceToken(val);
    if (tools) tools.hidden = !hasVal;
    box.classList.toggle('is-filled', hasVal);

    if (hasVal) {
      filled++;
      if ((rawStatus === 'missing' || !rawStatus) && badge) {
        badge.className = 'state saved';
        badge.textContent = 'Tersimpan';
      }
    } else if (badge) {
      badge.className = 'state missing';
      badge.textContent = 'Kosong';
    }
    if (isIssue(box)) issue++;

    if (chip) {
      chip.classList.toggle('is-filled', hasVal);
      chip.setAttribute('aria-label', `Shot ${+idx + 1} · ${badge ? badge.textContent : ''}`);
    }
    const g = box.dataset.groupId;
    if (g) {
      groups[g] = groups[g] || {n: 0, f: 0};
      groups[g].n++;
      if (hasVal) groups[g].f++;
    }
  });

  const setTxt = (id, v) => {
    const el = document.getElementById(id);
    if (el) el.textContent = v;
  };
  const groupList = Object.values(groups);
  setTxt('count-all', total);
  setTxt('count-missing', total - filled);
  setTxt('count-filled', filled);
  setTxt('count-issue', issue);
  setTxt('stats-shots', `${filled}/${total} shot`);
  if (groupList.length) setTxt('stats-groups', `${groupList.filter(g => g.f === g.n).length}/${groupList.length} kelompok`);
  const issueBtn = document.querySelector('.filter-btn[data-filter="issue"]');
  if (issueBtn) issueBtn.classList.toggle('has-issue', issue > 0);
}

let currentFilter = 'all';
const FILTER_EMPTY = {
  missing: 'Semua shot udah ada link-nya.',
  filled: 'Belum ada shot yang diisi.',
  issue: 'Nggak ada shot yang bermasalah.',
};
function filterShots(mode, btn) {
  currentFilter = mode;
  document.querySelectorAll('.filter-btn').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.filter === mode)));
  let visible = 0;
  document.querySelectorAll('[data-shot-box]').forEach(box => {
    const idx = box.dataset.shotBox;
    const hasVal = shotValue(idx).length > 0;
    let show = true;
    if (mode === 'missing') show = !hasVal;
    else if (mode === 'filled') show = hasVal;
    else if (mode === 'issue') show = isIssue(box);
    box.hidden = !show;
    const chip = document.getElementById(`timeline-chip-${idx}`);
    if (chip) chip.classList.toggle('is-dim', !show);
    if (show) visible++;
  });
  const empty = document.getElementById('filter-empty');
  if (empty) {
    empty.hidden = visible > 0;
    empty.textContent = FILTER_EMPTY[mode] || '';
  }
}

function setActiveChip(idx) {
  const chip = document.getElementById(`timeline-chip-${idx}`);
  if (!chip || chip.getAttribute('aria-current') === 'true') return;
  document.querySelectorAll('.shot-chip[aria-current]').forEach(c => c.removeAttribute('aria-current'));
  chip.setAttribute('aria-current', 'true');
  const strip = chip.parentElement;
  const left = chip.offsetLeft - strip.clientWidth / 2 + chip.offsetWidth / 2;
  strip.scrollTo({left, behavior: reduceMotion() ? 'auto' : 'smooth'});
}

function scrollToShot(idx) {
  const box = document.querySelector(`[data-shot-box="${idx}"]`);
  if (!box) return;
  if (box.hidden) filterShots('all');
  box.scrollIntoView({behavior: reduceMotion() ? 'auto' : 'smooth', block: 'start'});
  setActiveChip(idx);
  // di HP fokus input bikin keyboard nongol tiap lompat shot, jadi cuma di desktop
  if (matchMedia('(pointer: fine)').matches) {
    const inp = box.querySelector(`input[data-shot="${idx}"]`);
    if (inp) setTimeout(() => inp.focus({preventScroll: true}), 300);
  }
}

if ('IntersectionObserver' in window) {
  const chipObserver = new IntersectionObserver(entries => {
    entries.forEach(en => { if (en.isIntersecting) setActiveChip(en.target.dataset.shotBox); });
  }, {rootMargin: '-40% 0px -55% 0px'});
  document.querySelectorAll('[data-shot-box]').forEach(box => chipObserver.observe(box));
}

// Tombol waktu di tiap shot muter suara naskah beat itu (start_s/end_s itu waktu di voice.mp3, bukan di source).
let beatStop = null;
function clearPlaying() {
  document.querySelectorAll('.time-seek-pill.is-playing').forEach(b => b.classList.remove('is-playing'));
}
function playBeat(btn, start, end) {
  const a = document.getElementById('voice');
  if (!a) return;
  const active = document.querySelector('.time-seek-pill.is-playing');
  clearPlaying();
  if (active === btn) { a.pause(); beatStop = null; return; }
  a.currentTime = start;
  beatStop = end;
  btn.classList.add('is-playing');
  a.play().catch(() => {});
}
const voiceEl = document.getElementById('voice');
if (voiceEl) {
  voiceEl.addEventListener('timeupdate', () => {
    if (beatStop !== null && voiceEl.currentTime >= beatStop) { voiceEl.pause(); beatStop = null; clearPlaying(); }
  });
  voiceEl.addEventListener('ended', clearPlaying);
}

// Player source: mini/besar/sembunyi di HP; satu elemen video, jadi ganti mode nggak motong pemutaran.
const player = document.getElementById('player');
const sourceVideoEl = document.getElementById('source-video');
const desktopMq = matchMedia('(min-width: 1024px)');
const PLAYER_MODES = ['mini', 'big', 'hidden'];
function syncPlayerControls() {
  if (!player || !sourceVideoEl) return;
  sourceVideoEl.controls = desktopMq.matches || player.dataset.mode === 'big';
  const size = document.getElementById('player-size');
  if (size) size.setAttribute('aria-label', player.dataset.mode === 'big' ? 'Kecilkan video' : 'Besarkan video');
}
function setPlayerMode(mode) {
  if (!player) return;
  if (!PLAYER_MODES.includes(mode)) mode = 'mini';
  player.dataset.mode = mode;
  document.body.dataset.player = mode;
  try { localStorage.setItem('brief-player-mode', mode); } catch (e) {}
  syncPlayerControls();
}
function togglePlayerSize() {
  setPlayerMode(player && player.dataset.mode === 'big' ? 'mini' : 'big');
}
function toggleSourcePlay() {
  if (sourceVideoEl.paused) sourceVideoEl.play().catch(() => {});
  else sourceVideoEl.pause();
}
async function togglePip() {
  try {
    if (document.pictureInPictureElement) await document.exitPictureInPicture();
    else await sourceVideoEl.requestPictureInPicture();
  } catch (e) {
    showToast('Picture-in-picture nggak bisa dibuka di browser ini');
  }
}
if (player && sourceVideoEl) {
  let saved = null;
  try { saved = localStorage.getItem('brief-player-mode'); } catch (e) {}
  setPlayerMode(saved || player.dataset.mode);
  if (desktopMq.addEventListener) desktopMq.addEventListener('change', syncPlayerControls);
  sourceVideoEl.addEventListener('click', () => { if (!sourceVideoEl.controls) toggleSourcePlay(); });
  sourceVideoEl.addEventListener('keydown', (e) => {
    if (sourceVideoEl.controls || (e.key !== ' ' && e.key !== 'Enter')) return;
    e.preventDefault();
    toggleSourcePlay();
  });
  const syncPlaying = () => player.classList.toggle('is-playing', !sourceVideoEl.paused);
  sourceVideoEl.addEventListener('play', syncPlaying);
  sourceVideoEl.addEventListener('pause', syncPlaying);
  sourceVideoEl.addEventListener('timeupdate', () => {
    const ind = document.getElementById('video-time-indicator');
    if (!ind) return;
    const t = sourceVideoEl.currentTime;
    const m = String(Math.floor(t / 60)).padStart(2, '0');
    const s = (t % 60).toFixed(1).padStart(4, '0');
    ind.textContent = `${m}:${s}`;
  });
  const pipBtn = document.getElementById('player-pip');
  if (pipBtn && document.pictureInPictureEnabled && !sourceVideoEl.disablePictureInPicture) pipBtn.hidden = false;
}

// Lagi ngetik (keyboard HP kebuka): player, dock, dan strip shot minggir biar inputnya kelihatan.
const TYPING_SEL = 'input[type="text"], input[type="number"], textarea';
let typingTimer = null;
document.addEventListener('focusin', (e) => {
  if (!e.target.matches(TYPING_SEL)) return;
  clearTimeout(typingTimer);
  document.body.classList.add('typing');
});
document.addEventListener('focusout', (e) => {
  if (!e.target.matches(TYPING_SEL)) return;
  clearTimeout(typingTimer);
  typingTimer = setTimeout(() => {
    const el = document.activeElement;
    if (!el || !el.matches(TYPING_SEL)) document.body.classList.remove('typing');
  }, 150);
});

const topbar = document.querySelector('.topbar');
function syncTopbarHeight() {
  if (topbar) document.documentElement.style.setProperty('--topbar-h', topbar.offsetHeight + 'px');
}
if (topbar && 'ResizeObserver' in window) new ResizeObserver(syncTopbarHeight).observe(topbar);
syncTopbarHeight();

// Reload habis simpan/upload/pipeline: posisi scroll, detik video, filter, dan panel yang kebuka dibawa lewat sessionStorage.
const RESTORE_KEY = 'brief-restore';
function reloadKeepingState() {
  try {
    sessionStorage.setItem(RESTORE_KEY, JSON.stringify({
      t: sourceVideoEl ? sourceVideoEl.currentTime : null,
      y: window.scrollY,
      filter: currentFilter,
      open: [...document.querySelectorAll('details[open][id]')].map(d => d.id),
    }));
  } catch (e) {}
  location.reload();
}
function restoreState() {
  let st = null;
  try {
    st = JSON.parse(sessionStorage.getItem(RESTORE_KEY) || 'null');
    sessionStorage.removeItem(RESTORE_KEY);
  } catch (e) {}
  if (!st) return;
  (st.open || []).forEach(id => {
    const d = document.getElementById(id);
    if (d && d.tagName === 'DETAILS') d.open = true;
  });
  if (st.filter && st.filter !== 'all') filterShots(st.filter);
  if (typeof st.y === 'number') requestAnimationFrame(() => window.scrollTo(0, st.y));
  if (sourceVideoEl && typeof st.t === 'number' && st.t > 0) {
    const seek = () => { sourceVideoEl.currentTime = Math.min(st.t, sourceVideoEl.duration || st.t); };
    if (sourceVideoEl.readyState >= 1) seek();
    else sourceVideoEl.addEventListener('loadedmetadata', seek, {once: true});
  }
}

function openLightbox(src) {
  const lb = document.getElementById('lightbox');
  const img = document.getElementById('lightbox-img');
  if (!lb || !img) return;
  img.src = src;
  if (typeof lb.showModal === 'function') lb.showModal();
  else lb.setAttribute('open', '');
}

async function pasteToShot(idx) {
  const inp = document.querySelector(`input[data-shot="${idx}"]`);
  if (!inp) return;
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      inp.value = text.trim();
      inp.dispatchEvent(new Event('input', { bubbles: true }));
      showToast(`Link ter-paste di shot ${idx + 1}`);
    } else {
      inp.focus();
      showToast('Clipboard kosong');
    }
  } catch (e) {
    inp.focus();
    showToast('Tekan dan tahan kolom link buat paste');
  }
}

function clearShot(idx) {
  const inp = document.querySelector(`input[data-shot="${idx}"]`);
  if (!inp) return;
  inp.value = '';
  inp.dispatchEvent(new Event('input', { bubbles: true }));
  showToast(`Link shot ${idx + 1} dihapus`);
}

function collectShots() {
  const shots = {};
  document.querySelectorAll('input[data-shot]').forEach(inp => {
    let v = inp.value.trim();
    if (!v) return;
    const idx = inp.dataset.shot;
    const startInp = document.querySelector(`input[data-time-start="${idx}"]`);
    const endInp = document.querySelector(`input[data-time-end="${idx}"]`);
    const startVal = startInp ? startInp.value.trim() : '';
    const endVal = endInp ? endInp.value.trim() : '';
    if (startVal || endVal) {
      v = v.replace(/\s+(@\S+|#\S+)\s*$/, '');
      if (startVal && endVal) {
        v += ` @${startVal}-${endVal}`;
      } else if (startVal) {
        v += ` @${startVal}`;
      }
    }
    shots[idx] = v;
  });
  return shots;
}

let autoSaveTimer = null;
function scheduleAutoSave() {
  updateLiveCounts();
  setMsg('Menyimpan…');
  clearTimeout(autoSaveTimer);
  autoSaveTimer = setTimeout(async () => {
    const shots = collectShots();
    try {
      const res = await fetch('/api/links', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({shots, sfx: collectSfx(), speed: collectSpeed(), audio: collectAudio(), transition_sfx: collectTransition()})
      });
      if (res.ok) {
        setMsg(`Tersimpan ${clockNow()}`);
        const data = await res.json();
        document.querySelectorAll('input[data-shot]').forEach(inp => delete inp.dataset.dirty);
        if (data.urls) setPrefetchUrls(data.urls);
        if (data.previews) setPreviewStarts(data.previews);
        syncPreviewButtons();
        pollProgress();
      } else {
        const err = await res.json().catch(() => ({}));
        setMsg('Gagal simpan' + (err.error ? ': ' + err.error : ''), true);
      }
    } catch (e) {
      setMsg('Gagal simpan. Cek koneksi, terus ketik lagi atau klik Simpan.');
    }
  }, 750);
}

// Habis autosave, badge prefetch nempel ke URL yang baru disimpan; label lama dihapus sampai poll berikutnya.
function setPrefetchUrls(urls) {
  document.querySelectorAll('.prefetch[data-shot-badge]').forEach(el => {
    const url = urls[el.dataset.shotBadge] || '';
    if (el.dataset.prefetchUrl === url) return;
    el.dataset.prefetchUrl = url;
    el.textContent = '';
    el.className = 'prefetch pf-';
  });
  syncPreviewButtons();
}

document.addEventListener('input', (e) => {
  if (e.target.matches('input[data-shot]')) {
    e.target.dataset.dirty = '1';  // link baru: preview lama udah bukan klipnya
    const idx = e.target.dataset.shot;
    const btn = document.querySelector(`[data-preview-btn="${idx}"]`);
    if (previews[idx] || (btn && btn.getAttribute('aria-expanded') === 'true')) closePreview(idx);
    syncSpeedSelect(idx, e.target.value);
    syncPreviewButtons();
  }
  if (e.target.matches('input[data-sfx-at]')) syncSfxSummary(e.target.dataset.sfxAt);
  if (e.target.matches('input[data-shot], input[data-time-start], input[data-time-end], input[data-sfx-at]')) {
    scheduleAutoSave();
  }
  if (e.target.matches('input[data-volume]')) {
    applyPreviewAudio(e.target.dataset.volume);
    scheduleAutoSave();
  }
});

document.addEventListener('change', (e) => {
  if (e.target.matches('select[data-speed]')) scheduleAutoSave();
  if (e.target.matches('input[data-mute]')) {
    syncAudioRow(e.target.dataset.mute);
    scheduleAutoSave();
  }
  if (e.target.matches('input[name="transition-sfx"]')) {
    updateSettingsSummary();
    scheduleAutoSave();
  }
});

// Audio klip per shot: mute default; kalau dibuka, volume 0-200% dibandingin sama volume BGM video ini.
function collectAudio() {
  const out = {};
  document.querySelectorAll('input[data-mute]').forEach(box => {
    if (box.disabled) return;  // foto: audio diabaikan
    const vol = document.querySelector(`input[data-volume="${box.dataset.mute}"]`);
    out[box.dataset.mute] = box.checked ? null : Math.min(200, Math.max(0, Math.round(parseFloat(vol.value) || 0)));
  });
  return out;
}
function collectTransition() {
  const picked = document.querySelector('input[name="transition-sfx"]:checked');
  return picked ? picked.value : 'click_random';
}
function previewAudioState(idx) {
  const box = document.querySelector(`input[data-mute="${idx}"]`);
  const vol = document.querySelector(`input[data-volume="${idx}"]`);
  const pct = parseFloat(vol && vol.value) || 0;
  return {muted: !box || box.checked || box.disabled, volume: Math.min(1, pct / 100)};  // elemen video browser maksimal 100%
}
function applyPreviewAudio(idx) {
  const video = document.querySelector(`[data-preview-stage="${idx}"] video`);
  if (!video) return;
  const st = previewAudioState(idx);
  video.muted = st.muted;
  video.volume = st.volume;
}
function syncAudioRow(idx) {
  const box = document.querySelector(`input[data-mute="${idx}"]`);
  const row = document.querySelector(`[data-vol-row="${idx}"]`);
  if (box && row) row.hidden = box.checked || box.disabled;
  applyPreviewAudio(idx);
}
async function loadBgmVolume() {
  let text = 'BGM: ?';
  try {
    const res = await fetch('/api/bgm-volume');
    if (res.ok) text = `BGM: ${(await res.json()).percent}%`;
  } catch (err) {}
  document.querySelectorAll('[data-bgm-ref]').forEach(el => { el.textContent = text; });
}
loadBgmVolume();

// Preview klip + SFX kustom per shot. Bagian yang dipakai = [mulai, mulai + durasi shot]; mulai dari kolom Mulai,
// kalau kosong dari server (lanjutan link sama, atau detik 0 / bagian pertama link itu yang belum tampil, D-042).
// Detik SFX dihitung dari awal shot muncul di video.
const previews = {};
function toolsOf(idx) {
  return document.querySelector(`[data-clip-tools="${idx}"]`);
}
function shotDur(idx) {
  return parseFloat(toolsOf(idx).dataset.shotDur) || 0;
}
function speedOf(idx) {
  const sel = document.querySelector(`select[data-speed="${idx}"]`);
  return sel ? parseFloat(sel.value) || 1 : 1;
}
function srcDur(idx) {
  return shotDur(idx) * speedOf(idx);  // detik source yang dibaca fetch = durasi shot × speed
}
function collectSpeed() {
  const out = {};
  document.querySelectorAll('select[data-speed]').forEach(sel => {
    if (sel.disabled) return;  // foto: speed diabaikan
    out[sel.dataset.speed] = parseFloat(sel.value) || 1;
  });
  return out;
}
const IMAGE_LINK = /\.(jpe?g|png|webp)(?:[?#].*)?$/i;  // link/file foto: speed diabaikan
function syncSpeedSelect(idx, value) {
  const sel = document.querySelector(`select[data-speed="${idx}"]`);
  if (!sel) return;
  const clean = value.trim().replace(/\s+(@\S+|#\S+)\s*$/, '').replace(/^file:/i, '');  // buang @detik / #pick
  sel.disabled = IMAGE_LINK.test(clean);
  const box = document.querySelector(`input[data-mute="${idx}"]`);
  if (box) {
    box.disabled = sel.disabled;
    syncAudioRow(idx);
  }
}
function syncPreviewButtons() {
  document.querySelectorAll('[data-preview-btn]').forEach(btn => {
    const idx = btn.dataset.previewBtn;
    const inp = document.querySelector(`input[data-shot="${idx}"]`);
    const badge = document.querySelector(`.prefetch[data-shot-badge="${idx}"]`);
    const value = inp ? inp.value.trim() : '';
    const dirty = !!inp && inp.dataset.dirty === '1';
    const ready = !dirty && (value.startsWith('file:') ||
      (!!value && !!badge && !!badge.dataset.prefetchUrl && badge.classList.contains('pf-siap')));
    btn.disabled = !ready;
    if (!ready && (previews[idx] || btn.getAttribute('aria-expanded') === 'true')) closePreview(idx);
  });
}
function windowStart(idx, video) {
  const inp = document.querySelector(`input[data-time-start="${idx}"]`);
  let start = inp ? parseFloat(inp.value) : NaN;
  if (Number.isNaN(start)) {
    const auto = toolsOf(idx).dataset.autoStart;
    if (auto === '') return null;
    start = parseFloat(auto);
    // lanjutan yang lewat ujung video: fetch balik ke detik 0
    if (video && video.duration && start + srcDur(idx) + 0.2 > video.duration + 0.001) return 0;
  }
  if (!video || !video.duration) return start;
  return Math.max(0, Math.min(start, video.duration - srcDur(idx) - 0.2));  // dipotong kayak fetch
}
function setPreviewStarts(starts) {
  document.querySelectorAll('[data-clip-tools]').forEach(el => {
    const v = starts[el.dataset.clipTools];
    el.dataset.autoStart = (v === null || v === undefined) ? '' : String(v);
  });
}
function selectedSfx(idx) {
  const picked = document.querySelector(`input[name="sfx-${idx}"]:checked`);
  return picked && picked.value ? picked.value : '';
}
function sfxAt(idx) {
  return parseFloat(document.querySelector(`input[data-sfx-at="${idx}"]`).value) || 0;
}
function syncSfxSummary(idx) {
  const out = document.querySelector(`[data-sfx-summary="${idx}"]`);
  if (!out) return;
  const picked = document.querySelector(`input[name="sfx-${idx}"]:checked`);
  if (!picked || !picked.value) { out.textContent = 'Tanpa'; return; }
  const label = picked.nextElementSibling ? picked.nextElementSibling.textContent : picked.value;
  const at = parseFloat(document.querySelector(`input[data-sfx-at="${idx}"]`).value);
  out.textContent = Number.isNaN(at) ? label : `${label} · ${at}s`;
}
function collectSfx() {
  const out = {};
  document.querySelectorAll('[data-clip-tools]').forEach(el => {
    const idx = el.dataset.clipTools;
    const file = selectedSfx(idx);
    out[idx] = file ? {file, at_s: Math.max(0, Math.min(sfxAt(idx), shotDur(idx)))} : null;
  });
  return out;
}
let sfxAudio = null;
function playSfx(file) {
  if (sfxAudio) sfxAudio.pause();
  sfxAudio = new Audio('/sfx/' + encodeURIComponent(file));
  sfxAudio.play().catch(() => {});
}
document.addEventListener('click', (e) => {
  const radio = e.target.closest('input[type="radio"][name^="sfx-"]');
  if (!radio) return;
  const idx = radio.name.slice(4);
  document.querySelector(`[data-sfx-time="${idx}"]`).hidden = !radio.value;
  if (radio.value) playSfx(radio.value);
  syncSfxSummary(idx);
  scheduleAutoSave();
});
function setInput(inp, value) {
  inp.value = value;
  inp.dispatchEvent(new Event('input', {bubbles: true}));
}
function useCurrentSecond(idx) {
  const st = previews[idx];
  if (!st) return;
  const t = st.video.currentTime;
  const end = document.querySelector(`input[data-time-end="${idx}"]`);
  if (end && end.value && parseFloat(end.value) <= t) end.value = '';  // Selesai harus setelah Mulai
  setInput(document.querySelector(`input[data-time-start="${idx}"]`), t.toFixed(1));
  showToast(`Shot ${+idx + 1} mulai dari detik ${t.toFixed(1)}`);
}
function sfxFromPreview(idx) {
  const st = previews[idx];
  if (!st) { showToast('Buka preview klipnya dulu'); return; }
  const start = windowStart(idx, st.video);
  if (start === null) { showToast('Isi Mulai dulu, biar detik SFX kehitung dari awal shot'); return; }
  const rel = (st.video.currentTime - start) / speedOf(idx);
  if (rel < 0 || rel > shotDur(idx)) { showToast('Posisi preview di luar bagian yang dipakai'); return; }
  setInput(document.querySelector(`input[data-sfx-at="${idx}"]`), rel.toFixed(1));
}
function closePreview(idx) {
  const st = previews[idx];
  if (st) { st.video.pause(); st.video.removeAttribute('src'); st.video.load(); }
  delete previews[idx];
  const stage = document.querySelector(`[data-preview-stage="${idx}"]`);
  stage.replaceChildren();
  stage.hidden = true;
  const btn = document.querySelector(`[data-preview-btn="${idx}"]`);
  btn.setAttribute('aria-expanded', 'false');
  btn.textContent = 'Preview klip';
}
function previewButton(label, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'btn btn-teal';
  b.textContent = label;
  b.addEventListener('click', onClick);
  return b;
}
async function togglePreview(idx) {
  if (previews[idx] || document.querySelector(`[data-preview-btn="${idx}"]`).getAttribute('aria-expanded') === 'true') {
    closePreview(idx);
    return;
  }
  const btn = document.querySelector(`[data-preview-btn="${idx}"]`);
  const stage = document.querySelector(`[data-preview-stage="${idx}"]`);
  btn.setAttribute('aria-expanded', 'true');
  btn.textContent = 'Tutup preview';
  stage.hidden = false;
  stage.textContent = 'Memuat klip…';
  const src = `/media/${idx}?v=${Date.now()}`;
  let type = '';
  try {
    const res = await fetch(src, {headers: {Range: 'bytes=0-0'}});
    if (!res.ok) throw new Error(String(res.status));
    type = res.headers.get('Content-Type') || '';
  } catch (e) {
    stage.textContent = 'Klipnya belum ke-download. Tunggu tulisan "siap" di kartu shot, terus buka lagi.';
    return;
  }
  if (btn.getAttribute('aria-expanded') !== 'true') return;  // preview ditutup pas nunggu (link diganti): jangan bikin media
  stage.replaceChildren();
  if (type.startsWith('image/')) {
    const sel = document.querySelector(`select[data-speed="${idx}"]`);
    if (sel) sel.disabled = true;  // foto: speed diabaikan
    const box = document.querySelector(`input[data-mute="${idx}"]`);
    if (box) { box.disabled = true; syncAudioRow(idx); }
    const img = document.createElement('img');
    img.src = src;
    img.alt = `Foto shot ${+idx + 1}`;
    img.className = 'preview-media';
    stage.appendChild(img);
    return;
  }
  const video = document.createElement('video');
  video.className = 'preview-media';
  video.src = src;
  const audio = previewAudioState(idx);
  video.muted = audio.muted;
  video.volume = audio.volume;
  video.playsInline = true;
  video.controls = true;
  const pos = document.createElement('span');
  pos.className = 'preview-pos';
  pos.setAttribute('aria-live', 'off');
  const bar = document.createElement('div');
  bar.className = 'preview-bar';
  bar.append(pos, previewButton('Pakai detik ini', () => useCurrentSecond(idx)));
  stage.append(video, bar);
  const st = {video, prevT: null, fired: false};
  previews[idx] = st;
  video.addEventListener('error', () => {
    if (previews[idx] === st) stage.textContent = 'Video ini nggak bisa diputer di browser (codec-nya nggak didukung).';
  });
  video.addEventListener('loadedmetadata', () => {
    const start = windowStart(idx, video);
    video.currentTime = start === null ? 0 : start;
    video.play().catch(() => {});
  });
  const tick = () => {
    if (previews[idx] !== st) return;
    const start = windowStart(idx, video);
    const speed = speedOf(idx);
    const dur = shotDur(idx);
    const src = srcDur(idx);
    if (video.playbackRate !== speed) video.playbackRate = speed;
    const t = video.currentTime;
    const prev = st.prevT;
    const natural = prev !== null && !video.paused && t >= prev && t - prev < 0.5;  // diputer, bukan di-seek
    if (start !== null && natural && prev < start + src && t >= start + src) {
      video.currentTime = start;  // bagian yang dipakai diulang terus
      st.prevT = null;
      st.fired = false;
    } else {
      if (start !== null) {
        const rel = (t - start) / speed;  // detik shot, bukan detik source
        const file = selectedSfx(idx);
        const at = Math.min(sfxAt(idx), Math.max(0, dur - 0.05));  // detik terakhir keburu di-loop
        if (rel < at - 0.05) st.fired = false;  // di-seek mundur
        if (file && !st.fired && !video.paused && !video.seeking && rel >= at && rel - at < 0.3) {
          playSfx(file);
          st.fired = true;
        }
        pos.textContent = rel >= -0.05 && rel <= dur
          ? `${Math.max(0, rel).toFixed(1)}s / ${dur.toFixed(1)}s shot · detik ${t.toFixed(1)} video`
          : `detik ${t.toFixed(1)} video (di luar bagian yang dipakai)`;
      } else {
        pos.textContent = `detik ${t.toFixed(1)} video`;
      }
      st.prevT = t;
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

async function save() {
  clearTimeout(autoSaveTimer);
  setMsg('Menyimpan…');
  const shots = collectShots();
  try {
    const res = await fetch('/api/links', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({shots, sfx: collectSfx(), speed: collectSpeed(), audio: collectAudio(), transition_sfx: collectTransition(), retry: true})  // klik Simpan = link yang gagal dicoba lagi
    });
    if (res.ok) {
      const data = await res.json();
      const missingText = (data.missing || []).map(m => typeof m === 'number' ? `shot ${m + 1}` : m).join(', ') || '-';
      setMsg(`Tersimpan · Kosong: ${missingText}`, true);
      setTimeout(reloadKeepingState, 600);
      return;
    }
    const err = await res.json().catch(() => ({}));
    setMsg('Gagal simpan' + (err.error ? ': ' + err.error : ''), true);
    return;
  } catch (e) {}
  updateLiveCounts();
  setMsg('Gagal simpan. Cek koneksi ke brief, terus klik Simpan lagi.', true);
}

async function uploadShot(shotIndex, input) {
  const file = input.files[0];
  if (!file) return;
  setMsg(`Upload shot ${shotIndex + 1} (${file.name})…`, true);
  if (previews[shotIndex]) closePreview(shotIndex);  // Windows: file yang lagi di-stream nggak bisa ditimpa
  const shots = collectShots();
  try {
    const saved = await fetch('/api/links', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({shots, sfx: collectSfx(), speed: collectSpeed(), audio: collectAudio(), transition_sfx: collectTransition()})
    });
    if (saved.ok) {
      const res = await fetch(`/api/upload?shot=${encodeURIComponent(shotIndex)}`, {
        method: 'POST',
        headers: {'X-Filename': encodeURIComponent(file.name)},
        body: file
      });
      if (res.ok) {
        reloadKeepingState();
        return;
      }
    }
  } catch (e) {}

  const inp = document.querySelector(`input[data-shot="${shotIndex}"]`);
  if (inp) {
    inp.value = `file:${file.name}`;
    updateLiveCounts();
    setMsg(`Upload ${file.name} gagal. Coba upload lagi.`, true);
  }
}

const STATE_LABEL = {
  running: 'Lagi download dan potong klip…',
  done: 'Selesai, klip udah siap',
  awaiting: 'Nunggu link klip',
  failed: 'Berhenti karena error, cek log di bawah'
};

function addMeter(box, label, done, total) {
  if (!total) return;
  const d = Number(done) || 0;
  const row = document.createElement('div');
  row.className = 'meter-row';
  const name = document.createElement('span');
  name.textContent = label;
  const val = document.createElement('span');
  val.className = 'mono';
  val.textContent = `${d}/${total}`;
  const meter = document.createElement('progress');
  meter.max = total;
  meter.value = d;
  meter.setAttribute('aria-label', label);
  row.append(name, val, meter);
  box.appendChild(row);
}

function renderProgressUI(p) {
  const box = document.getElementById('progress');
  if (!box || !p.state) return;
  box.hidden = false;
  box.dataset.state = p.state;
  box.replaceChildren();
  const head = document.createElement('p');
  head.className = 'progress-head';
  head.textContent = STATE_LABEL[p.state] || p.state;
  box.appendChild(head);
  addMeter(box, 'Link ke-download', p.links_done, p.links_total);
  addMeter(box, 'Shot diproses', p.shots_done, p.shots_total);
  if (p.log && p.log.length) {
    const pre = document.createElement('pre');
    pre.textContent = p.log.slice(-8).join('\n');
    box.appendChild(pre);
  }
}

let lastState = null;
const PREFETCH_LABEL = {antre: 'antre', download: 'download…', siap: 'siap', gagal: 'gagal'};
function renderPrefetch(states) {
  for (const [url, st] of Object.entries(states)) {
    document.querySelectorAll('.prefetch').forEach(el => {
      if (el.dataset.prefetchUrl !== url) return;
      let label = PREFETCH_LABEL[st.state] || '';
      if (st.state === 'gagal' && st.message) label += ': ' + st.message;
      el.textContent = label;
      el.className = 'prefetch pf-' + st.state;
    });
  }
  syncPreviewButtons();  // badge siap → tombol Preview langsung aktif tanpa refresh
}
async function pollProgress() {
  try {
    const p = await (await fetch('/api/progress')).json();
    if (p.prefetch) renderPrefetch(p.prefetch);
    if (p.state) {
      renderProgressUI(p);
      if (lastState === 'running' && p.state !== 'running') reloadKeepingState();
      lastState = p.state;
    }
  } catch (e) {}
}
pollProgress(); setInterval(pollProgress, 2000);

function copyText(t, btn) {
  function done() {
    setMsg(`Ke-copy: ${t}`, true);
    if (btn) {
      btn.classList.add('copied');
      setTimeout(() => btn.classList.remove('copied'), 1200);
    }
  }
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(t).then(done).catch(() => fallbackCopy(t, done));
  } else {
    fallbackCopy(t, done);
  }
}

function fallbackCopy(t, cb) {
  const ta = document.createElement('textarea');
  ta.value = t;
  ta.style.position = 'fixed';
  ta.style.left = '-9999px';
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  try {
    document.execCommand('copy');
    if (cb) cb();
  } catch (e) {
    setMsg('Gagal copy', true);
  }
  document.body.removeChild(ta);
}

updateLiveCounts();
restoreState();
"""

_ICONS = {
    "play": '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor" stroke="none"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/>',
    "expand": '<path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/>',
    "shrink": '<path d="M4 14h6v6M20 10h-6V4M10 14l-6 6M14 10l6-6"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "pip": '<rect x="3" y="5" width="18" height="14" rx="2"/><rect x="12" y="12" width="6" height="4" rx="1" fill="currentColor" stroke="none"/>',
    "video": '<rect x="3" y="6" width="12" height="12" rx="2"/><path d="M15 10.5l6-3.5v10l-6-3.5z"/>',
}


def _icon(name: str, size: int = 16, cls: str = "") -> str:
    klass = f' class="{cls}"' if cls else ""
    return (f'<svg{klass} width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICONS[name]}</svg>')


def _detect_token(url: str) -> str:
    v = url.strip().lower()
    if not v:
        return ""
    if v.startswith("file:"):
        return "File upload"
    if "douyin.com" in v:
        return "Douyin"
    if "tiktok.com" in v:
        return "TikTok"
    if "pinterest.com" in v or "pin.it" in v:
        return "Pinterest"
    if "youtube.com" in v or "youtu.be" in v:
        return "YouTube"
    if "instagram.com" in v:
        return "Instagram"
    return "Link web"


PREFETCH_LABEL = {"antre": "antre", "download": "download…", "siap": "siap", "gagal": "gagal"}


def _prefetch_badge(idx: int, url: str, state: dict | None) -> str:
    """Selalu ada (kosong kalau belum ada link), biar JS bisa nempelin URL baru habis autosave tanpa reload."""
    st = (state or {}).get("state", "") if url else ""
    label = PREFETCH_LABEL.get(st, "")
    if st == "gagal" and (state or {}).get("message"):
        label += f": {state['message']}"
    return (f'<span class="prefetch pf-{escape(st)}" data-shot-badge="{idx}" data-prefetch-url="{escape(url, quote=True)}">'
            f'{escape(label)}</span>')


FILLER_WORDS = {"sound", "effect", "audio", "hd"}  # nempel di hampir semua nama file myinstants


def sfx_label(name: str) -> str:
    """'punch-gaming-sound-effect-hd_RzlG1GE.mp3' → 'punch gaming': id acak myinstants + kata pengisi dibuang."""
    words = Path(name).stem.split("_")[0].split("-")
    kept = [w for w in words if w.lower() not in FILLER_WORDS]
    return " ".join(kept or words)


def _track_label(name: str) -> str:
    return escape(name.rsplit(".", 1)[0].replace("-", " ").replace("_", " ").title())


def _entry_values(entry: dict | str | None) -> tuple[str, str, str]:
    """Isi kolom link + Mulai/Selesai dari entry links.json (dict baru atau teks lama)."""
    url_val = start_val = end_val = ""
    if isinstance(entry, dict):
        if entry.get("file"):
            url_val = f"file:{entry['file']}"
        elif entry.get("url"):
            url_val = entry["url"] + (f" #{entry['pick']}" if entry.get("pick") else "")
        if entry.get("start_s") is not None:
            start_val = f"{entry['start_s']:g}"
        if entry.get("end_s") is not None:
            end_val = f"{entry['end_s']:g}"
    elif isinstance(entry, str) and entry.strip():
        from faktacuil.manual.links import parse_time_range
        clean, s_s, e_s = parse_time_range(entry)
        url_val = clean
        if s_s is not None:
            start_val = f"{s_s:g}"
        if e_s is not None:
            end_val = f"{e_s:g}"
    return url_val, start_val, end_val


def _shot_state(has_val: bool, state: dict) -> tuple[str, str, str]:
    """(css, label, pesan) status shot; 'warn' = fetch OK tapi ada catatan."""
    css = state.get("state", "") if has_val else "missing"
    if css == "missing" and has_val:
        css = ""
    if css == "ok" and state.get("message"):
        css = "warn"
    label = {"ok": "OK", "warn": "OK", "error": "Gagal", "missing": "Kosong"}.get(css, "Tersimpan" if has_val else "Kosong")
    message = state.get("message", "") if css else ""
    return css, label, message


def _shot_entries(plan: dict, links: dict, status: dict) -> list[tuple[dict, dict, dict | str | None, dict]]:
    """(shot, kelompok, entry links, status) urut index; ngerti format links per shot dan format lama per kelompok."""
    rows = []
    for shot in sorted(plan["shots"], key=lambda s: s["index"]):
        s_idx = shot["index"]
        group = next((g for g in plan["groups"] if s_idx in g["shots"]), {"id": "", "label": "", "shots": []})
        entry = None
        if "shots" in links:
            entry = links["shots"].get(str(s_idx))
        elif "groups" in links:
            pos = group["shots"].index(s_idx) if s_idx in group["shots"] else -1
            group_entries = links["groups"].get(group["id"], [])
            if 0 <= pos < len(group_entries):
                entry = group_entries[pos]
        st = {}
        if "shots" in status and str(s_idx) in status["shots"]:
            st = status["shots"][str(s_idx)]
        elif "groups" in status and group["id"] in status["groups"]:
            st = status["groups"][group["id"]]
        rows.append((shot, group, entry, st))
    return rows


def _clip_tools(s_idx: int, dur: float, entry: dict | str | None, sfx_names: list[str], start: float | None,
                ready: bool = False, start_val: str = "", end_val: str = "", has_link: bool = False) -> str:
    """Trim, preview, speed, audio, dan SFX kustom; disembunyiin sampai shot punya link atau file."""
    current = entry.get("sfx") if isinstance(entry, dict) else None
    picked = current.get("file", "") if isinstance(current, dict) else ""
    at = f"{current['at_s']:g}" if picked else ""
    has_sfx = bool(picked) and picked in sfx_names
    disabled = "" if ready else " disabled"
    speed = float(entry.get("speed") or 1) if isinstance(entry, dict) else 1.0
    is_photo = isinstance(entry, dict) and Path(entry.get("file") or "").suffix.lower() in IMAGE_EXTS
    options = "".join(f'<option value="{s:g}"{" selected" if s == speed else ""}>{s:g}x</option>' for s in SPEEDS)
    volume = entry.get("volume") if isinstance(entry, dict) else None
    muted = volume is None or is_photo
    pills = "".join(
        f'<label class="pill" title="{escape(name, quote=True)}"><input type="radio" name="sfx-{s_idx}" '
        f'value="{escape(name, quote=True)}"{" checked" if name == picked else ""}><span>{escape(sfx_label(name))}</span></label>'
        for name in sfx_names
    )
    none_checked = "" if has_sfx else " checked"
    summary = f"{escape(sfx_label(picked))} · {escape(at)}s" if has_sfx else "Tanpa"
    auto = "" if start is None else f"{start:g}"
    return f"""
      <div class="tools" data-clip-tools="{s_idx}" data-shot-dur="{dur:.2f}" data-auto-start="{auto}"{"" if has_link else " hidden"}>
        <div class="tool-row">
          <label class="field">Mulai <input type="number" step="0.1" min="0" inputmode="decimal" data-time-start="{s_idx}" value="{escape(start_val)}" placeholder="auto"> s</label>
          <label class="field">Selesai <input type="number" step="0.1" min="0" inputmode="decimal" data-time-end="{s_idx}" value="{escape(end_val)}" placeholder="auto"> s</label>
          <label class="field">Speed <select data-speed="{s_idx}"{" disabled" if is_photo else ""}>{options}</select></label>
        </div>
        <div class="tool-row">
          <div class="preview-box" data-preview="{s_idx}">
            <button type="button" class="btn btn-teal" data-preview-btn="{s_idx}" aria-expanded="false"{disabled}
                    onclick="togglePreview({s_idx})">Preview klip</button>
          </div>
          <div class="audio-pick" data-audio-pick="{s_idx}">
            <label class="check"><input type="checkbox" data-mute="{s_idx}"{" checked" if muted else ""}{" disabled" if is_photo else ""}> Mute</label>
            <span class="vol-pick" data-vol-row="{s_idx}"{" hidden" if muted else ""}>
              <label class="field">Volume <input type="number" min="0" max="200" step="5" inputmode="numeric" data-volume="{s_idx}" value="{round((volume if volume is not None else 1.0) * 100)}"> %</label>
              <span class="bgm-ref" data-bgm-ref>BGM: …</span>
            </span>
          </div>
        </div>
        <div class="preview-stage" data-preview-stage="{s_idx}" hidden></div>
        <details class="sfx" id="sfx-box-{s_idx}">
          <summary>SFX: <span data-sfx-summary="{s_idx}">{summary}</span></summary>
          <div class="sfx-row" role="radiogroup" aria-label="SFX kustom shot {s_idx + 1}">
            <label class="pill"><input type="radio" name="sfx-{s_idx}" value=""{none_checked}><span>Tanpa</span></label>
            {pills}
          </div>
          <div class="sfx-time" data-sfx-time="{s_idx}"{"" if has_sfx else " hidden"}>
            <label class="field">Bunyi di detik <input type="number" step="0.1" min="0" max="{dur:.1f}" inputmode="decimal" data-sfx-at="{s_idx}" value="{escape(at)}" placeholder="0.0"> s</label>
            <button type="button" class="btn btn-teal" onclick="sfxFromPreview({s_idx})">Dari preview</button>
          </div>
        </details>
      </div>"""


def _ref_button(path: str, alt: str) -> str:
    src = f"/files/{escape(path, quote=True)}"
    return (f'<button type="button" class="ref" data-src="{src}" onclick="openLightbox(this.dataset.src)" '
            f'aria-label="Perbesar {escape(alt, quote=True)}"><img src="{src}" alt="{escape(alt, quote=True)}" '
            f'width="54" height="96" loading="lazy"></button>')


MAX_SOURCE_FRAMES = 4


def _source_frames_by_shot(plan: dict) -> dict[int, list[dict]]:
    """Frame shot source per shot narasi (FaktaCuil), dipasangin lewat posisi waktu relatif."""
    src = plan.get("source_shots") or []
    if plan.get("narration_mode") != "faktacuil" or not src:
        return {}
    # Naskah FaktaCuil ngikutin urutan source; CTA nggak ada di source jadi nggak ikut dihitung.
    shots = [s for s in plan["shots"] if not s.get("cta")]
    total = sum(max(0.0, s["end_s"] - s["start_s"]) for s in shots)
    src_end = max(s["end_s"] for s in src)
    if total <= 0 or src_end <= 0:
        return {}
    out, pos = {}, 0.0
    for shot in shots:
        dur = max(0.0, shot["end_s"] - shot["start_s"])
        a, b = pos / total * src_end, (pos + dur) / total * src_end
        pos += dur
        hits = [s for s in src if s["start_s"] < b and s["end_s"] > a]
        if not hits:  # shot source di atas 60 di-skip waktu plan, jadi bisa bolong
            hits = [min(src, key=lambda s: abs((s["start_s"] + s["end_s"]) / 2 - (a + b) / 2))]
        frames = [f for s in hits for f in s.get("frames", [])]
        if len(frames) > MAX_SOURCE_FRAMES:
            frames = [frames[round(i * (len(frames) - 1) / (MAX_SOURCE_FRAMES - 1))] for i in range(MAX_SOURCE_FRAMES)]
        out[shot["index"]] = frames
    return out


def _source_frames_hint(run_id: str, plan: dict) -> str:
    if plan.get("narration_mode") != "faktacuil" or plan.get("source_shots"):
        return ""
    return (f'<p class="refs-hint">Frame source belum ada (source.mp4 nggak ada atau cut detection gagal). '
            f'Jalanin: <code>faktacuil run {escape(run_id)} --from plan --no-render</code></p>')


def _source_figure(frame: dict, num: int) -> str:
    return (f'<figure>{_ref_button(frame["file"], f"frame source shot {num} detik {frame["t"]:.1f}")}'
            f'<figcaption class="ref-time">{frame["t"]:.1f}s</figcaption></figure>')


def _shot_row(shot: dict, group: dict, entry: dict | str | None, state: dict, voice_ok: bool = False,
              prefetch: dict | None = None, sfx_names: list[str] | None = None, preview_start: float | None = None,
              source_frames: list[dict] | None = None) -> str:
    s_idx = shot["index"]
    num = s_idx + 1
    pill_attr = (f'onclick="playBeat(this, {shot["start_s"]:.1f}, {shot["end_s"]:.1f})"' if voice_ok
                 else 'disabled title="Suara narasi belum ada"')
    refs = "".join(_ref_button(f, f"frame referensi shot {num}") for f in shot.get("ref_frames", []))
    refs += "".join(_source_figure(f, num) for f in source_frames or [])

    kw_list = []
    for lang in ("en", "zh"):
        kw_list.extend(shot.get("keywords", {}).get(lang, []))
    if not kw_list:
        for lang in ("en", "zh"):
            kw_list.extend(group.get("keywords", {}).get(lang, []))
    keywords = "".join(
        f'<button type="button" class="kw" onclick=\'copyText({escape(json.dumps(k), quote=True)}, this)\' '
        f'aria-label="Copy keyword {escape(k, quote=True)}">{_icon("copy", 14)}{escape(k)}</button>'
        for k in kw_list
    )
    media = shot.get("media", "video")
    media_label = {"video": "Video", "photo": "Foto"}.get(media, media)

    url_val, start_val, end_val = _entry_values(entry)
    has_val = bool(url_val)
    ready = False
    if isinstance(entry, dict):
        ready = bool(entry.get("file"))
        media_url = entry.get("url") or ""
    else:
        media_url = url_val
    if not ready and media_url:
        ready = ((prefetch or {}).get(media_url) or {}).get("state") == "siap"
    css, label, message = _shot_state(has_val, state)
    badge_text = escape(f"{label} · {message}" if message else label)
    badge_url = entry.get("url", "") if isinstance(entry, dict) else ""
    badge_state = (prefetch or {}).get(badge_url) if isinstance(entry, dict) else None

    return f"""
    <article class="shot{' is-filled' if has_val else ''}" id="shot-{s_idx}" data-shot-box="{s_idx}" data-status="{css}" data-group-id="{escape(group.get("id") or "", quote=True)}" aria-labelledby="shot-{s_idx}-title">
      <header class="shot-head">
        <h3 class="shot-num" id="shot-{s_idx}-title"><span class="sr-only">Shot </span>{num:02d}</h3>
        <span class="beat"><button type="button" class="time-seek-pill" {pill_attr} aria-label="Putar narasi shot {num}">{_icon("play", 12)}{shot['start_s']:.1f}–{shot['end_s']:.1f}s</button></span>
        <span class="z-badge {escape(media)}">{escape(media_label)}</span>
        <span class="z-badge group">{escape(group.get("label") or group["id"])}</span>
        <span class="state {css}" data-state-badge="{s_idx}">{badge_text}</span>
        {_prefetch_badge(s_idx, badge_url, badge_state)}
      </header>
      <p class="shot-script">{escape(shot.get('text', ''))}</p>
      <div class="shot-ref">
        {'<p class="refs-label">Frame source (perkiraan)</p>' if source_frames else ''}
        {f'<div class="refs">{refs}</div>' if refs else ''}
        <div class="kw-row">{keywords or '<span class="kw-empty">Tanpa keyword</span>'}</div>
      </div>
      <div class="shot-link">
        <div class="link-label"><label for="link-{s_idx}">Link klip</label><span class="source-token" data-token-badge="{s_idx}">{_detect_token(url_val)}</span></div>
        <input type="text" data-shot="{s_idx}" value="{escape(url_val)}" id="link-{s_idx}" class="link-input" placeholder="Link Douyin, TikTok, Pinterest, atau upload" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done">
        <div class="link-actions">
          <button type="button" class="btn btn-blue" onclick="pasteToShot({s_idx})" aria-label="Paste link shot {num}">Paste</button>
          <label class="btn btn-green upload">Upload<input type="file" accept="video/*,image/*" onchange="uploadShot({s_idx}, this)" aria-label="Upload file klip shot {num}"></label>
          <button type="button" class="btn btn-red" onclick="clearShot({s_idx})" aria-label="Clear link shot {num}">Clear</button>
        </div>
        {_clip_tools(s_idx, shot["end_s"] - shot["start_s"], entry, sfx_names or [], preview_start, ready,
                     start_val, end_val, has_val)}
      </div>
    </article>"""


def _bgm_picker(names: list[str], choice: str | None) -> str:
    available = choice in names
    saved = escape(choice, quote=True) if choice and available else ""
    default = f"Default ({_track_label(names[0])})" if names else "Default"
    default_track = escape(names[0], quote=True) if names else ""
    disabled = " disabled" if not names else ""
    options = [f'<option value=""{" selected" if not available else ""}>{default}</option>']
    options.extend(f'<option value="{escape(name, quote=True)}"{" selected" if name == choice else ""}>{_track_label(name)}</option>'
                   for name in names)
    message = "Pilihan tersimpan otomatis untuk Short ini."
    if choice and not available:
        message = f"BGM {_track_label(choice)} nggak ada di koleksi. Short ini pakai default sampai lu pilih lagi."
    elif not names:
        message = "Belum ada lagu di koleksi. Short ini pakai BGM bawaan kalau tersedia."
    return f"""
      <section class="bgm-picker">
        <label for="brief-bgm">Musik latar (BGM)</label>
        <div class="bgm-controls">
          <select id="brief-bgm" data-saved="{saved}" data-default="{default_track}" aria-describedby="bgm-status" onchange="saveBgm(this)"{disabled}>
            {''.join(options)}
          </select>
          <button id="bgm-preview" type="button" class="btn btn-teal" onclick="toggleBgmPreview()"{disabled}>Preview BGM</button>
        </div>
        <audio id="bgm-audio" preload="none" hidden onplaying="bgmPreviewState('playing')" onpause="bgmPreviewState(this.error ? 'error' : 'idle')" onended="bgmPreviewState('idle')" onerror="bgmPreviewState('error')"></audio>
        <p id="bgm-status" role="status">{message}</p>
        <p id="bgm-preview-status" role="status"></p>
      </section>"""


TRANSITION_LABELS = {"click_random": "Klik + SFX random", "click": "Klik aja", "none": "Tanpa SFX"}


def _transition_picker(choice: str) -> str:
    radios = "".join(
        f'<label class="pill"><input type="radio" name="transition-sfx" value="{value}"'
        f'{" checked" if value == choice else ""}><span>{TRANSITION_LABELS[value]}</span></label>'
        for value in TRANSITION_SFX
    )
    return f"""
      <section class="transition-picker" role="radiogroup" aria-labelledby="transition-title">
        <h3 id="transition-title">SFX transisi</h3>
        <div class="options">{radios}</div>
        <p>Bunyi cuma pas habis hook dan pas pindah kelompok shot. Klik CTA dan SFX kustom per shot nggak ikut.</p>
      </section>"""


def _settings_summary(transition: str, plan: dict, bgm_names: list[str] | None, bgm_choice: str | None) -> str:
    parts = []
    if bgm_names is not None:
        parts.append(f"BGM: {_track_label(bgm_choice) if bgm_choice in bgm_names else 'Default'}")
    parts.append(f"Transisi: {TRANSITION_LABELS[transition]}")
    return " · ".join(parts)


def _settings_card(run_id: str, plan: dict, links: dict, bgm_names: list[str] | None, bgm_choice: str | None) -> str:
    transition = links.get("transition_sfx") if links.get("transition_sfx") in TRANSITION_SFX else "click_random"
    return f"""
    <details class="settings" id="settings">
      <summary>Pengaturan video <span class="settings-sum" id="settings-sum">{_settings_summary(transition, plan, bgm_names, bgm_choice)}</span></summary>
      <div class="settings-body">
        {_bgm_picker(bgm_names, bgm_choice) if bgm_names is not None else ''}
        {_transition_picker(transition)}
      </div>
    </details>"""


def _player(source: str) -> str:
    return f"""
  <aside class="player-col" aria-label="Video source">
    <div class="player" id="player" data-mode="mini">
      <video src="/files/{escape(source, quote=True)}" id="source-video" playsinline preload="metadata" controls tabindex="0" aria-label="Video source"></video>
      <span class="player-hint" aria-hidden="true"><span>{_icon("play", 18)}</span></span>
      <div class="player-bar">
        <span class="player-time" id="video-time-indicator">00:00.0</span>
        <span class="player-btns">
          <button type="button" class="icon-btn" id="player-size" onclick="togglePlayerSize()" aria-label="Besarkan video">{_icon("expand", 16, "i-expand")}{_icon("shrink", 16, "i-shrink")}</button>
          <button type="button" class="icon-btn" id="player-pip" onclick="togglePip()" aria-label="Picture-in-picture" hidden>{_icon("pip")}</button>
          <button type="button" class="icon-btn" id="player-hide" onclick="setPlayerMode('hidden')" aria-label="Sembunyikan video">{_icon("close")}</button>
        </span>
      </div>
    </div>
    <button type="button" class="player-tab" id="player-tab" onclick="setPlayerMode('mini')" aria-label="Tampilkan video source">{_icon("video")}Video</button>
  </aside>"""


def render_page(run_id: str, plan: dict, links: dict, status: dict, source: str | None = None,
                voice: str | None = None, prefetch: dict | None = None, sfx_names: list[str] | None = None,
                previews: dict | None = None, *, bgm_names: list[str] | None = None, bgm_choice: str | None = None) -> str:
    groups = plan["groups"]
    entries = _shot_entries(plan, links, status)

    rows, chips = [], []
    source_frames = _source_frames_by_shot(plan)
    filled_ids: set[int] = set()
    issues = 0
    for shot, group, entry, st in entries:
        s_idx = shot["index"]
        has_val = bool(_entry_values(entry)[0])
        css, label, _ = _shot_state(has_val, st)
        if has_val:
            filled_ids.add(s_idx)
        if has_val and css in ("error", "warn"):
            issues += 1
        rows.append(_shot_row(shot, group, entry, st, voice is not None, prefetch, sfx_names, (previews or {}).get(s_idx),
                              source_frames.get(s_idx)))
        dur = max(0.5, shot["end_s"] - shot["start_s"])
        chips.append(f'<button type="button" class="shot-chip{" is-filled" if has_val else ""}" id="timeline-chip-{s_idx}" '
                     f'data-state="{css}" style="--d:{dur:.1f}" onclick="scrollToShot({s_idx})" '
                     f'aria-label="Shot {s_idx + 1} · {label}"><span>{s_idx + 1:02d}</span><span class="chip-dur">{dur:.1f}s</span></button>')

    total_shots = len(plan["shots"])
    filled_shots = len(filled_ids)
    filled_groups = sum(1 for g in groups if g["shots"] and all(i in filled_ids for i in g["shots"]))
    total_duration = plan["shots"][-1]["end_s"] if plan["shots"] else 0.0

    filters = "".join(
        f'<button type="button" class="filter-btn{" has-issue" if key == "issue" and issues else ""}" data-filter="{key}" '
        f'aria-pressed="{"true" if key == "all" else "false"}" onclick="filterShots(\'{key}\', this)">'
        f'{label} <span id="count-{key}">{count}</span></button>'
        for key, label, count in (("all", "Semua", total_shots), ("missing", "Kosong", total_shots - filled_shots),
                                  ("filled", "Terisi", filled_shots), ("issue", "Bermasalah", issues))
    )

    return f"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="color-scheme" content="light">
  <meta name="theme-color" content="#eef3fb">
  <link rel="icon" href="data:,">
  <title>Brief #{escape(run_id)} · FaktaCuil</title>
  <style>{_CSS}</style>
</head>
<body{' data-player="mini"' if source else ''}>
<a class="skip" href="#shots-title">Lompat ke daftar shot</a>
{f'<audio id="voice" src="/files/{escape(voice, quote=True)}" preload="metadata"></audio>' if voice else ''}
<header class="topbar">
  <div class="topbar-row">
    <h1 class="title">Brief <span class="mono">#{escape(run_id)}</span></h1>
    <p class="stats"><span id="stats-shots">{filled_shots}/{total_shots} shot</span><span class="grp"> · <span id="stats-groups">{filled_groups}/{len(groups)} kelompok</span></span><span class="dur"> · {total_duration:.1f}s</span></p>
    <p class="sync desktop-only"><span id="msg" role="status">Tersimpan otomatis</span></p>
    <button type="button" class="btn primary desktop-only" onclick="save()">Simpan</button>
  </div>
  <nav class="strip" aria-label="Lompat ke shot">{''.join(chips)}</nav>
</header>

<div class="app{' has-player' if source else ''}">
  {_player(source) if source else ''}
  <main class="main" id="main">
    <section id="progress" class="progress" aria-live="polite" hidden></section>
    {_settings_card(run_id, plan, links, bgm_names, bgm_choice)}
    <section class="shots-section" aria-labelledby="shots-title">
      <div class="shots-head">
        <h2 id="shots-title">Shot</h2>
        <div class="filters" role="group" aria-label="Saring shot">{filters}</div>
      </div>
      {_source_frames_hint(run_id, plan)}
      <p class="filter-empty" id="filter-empty" hidden></p>
      <div class="shots">{''.join(rows)}</div>
    </section>
  </main>
</div>

<div class="dock">
  <p class="dock-msg" id="mobile-msg" role="status">Tersimpan otomatis</p>
  <button type="button" class="btn primary" onclick="save()">Simpan</button>
</div>

<div id="toast" class="toast" role="status"></div>
<dialog id="lightbox" class="lightbox" aria-label="Frame referensi" onclick="this.close()">
  <img id="lightbox-img" alt="Frame referensi diperbesar">
</dialog>

<script>{_JS}</script>
</body>
</html>"""
