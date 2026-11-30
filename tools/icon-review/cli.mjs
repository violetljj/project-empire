#!/usr/bin/env node
// HUD icon review sheet: renders a set the way the HUD does (CSS masks in HUD ink, 19–56 px, shade / bright terrain /
// selected) next to the reference glyphs, and saves a PNG. Needs the client dev server (`pnpm dev`).
//   node tools/icon-review/cli.mjs --set buildings [--names house,barracks] [--dir /assets/ui/generated/buildings]
//                                  [--base http://127.0.0.1:5173] [--out tools/icon-review/out/buildings.png]
//   node tools/icon-review/cli.mjs --pilot [--names town_center,knight]   # samples vs references, 4 sizes × 3 grounds
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, '../..');
const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
};
const set = arg('set', 'buildings');
const names = arg('names', '');
const pilot = process.argv.includes('--pilot');
const base = arg('base', 'http://127.0.0.1:5173');
const out = resolve(repo, arg('out', pilot ? 'tools/icon-review/out/pilot.png' : `tools/icon-review/out/${set}${names ? '-subset' : ''}.png`));
const chrome = process.env.CHROME_BIN ?? [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
].find(existsSync);
if (!chrome) throw new Error('Chrome not found: set CHROME_BIN');

const count = (names ? names.split(',').length : 120) + 6;
const params = new URLSearchParams({ set });
if (pilot) params.set('pilot', '1');
if (names) params.set('names', names);
if (arg('dir')) params.set('dir', arg('dir'));
const url = `${base}/@fs/${repo.replaceAll('\\', '/')}/tools/icon-review/review.html?${params}`;
mkdirSync(dirname(out), { recursive: true });
execFileSync(chrome, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--virtual-time-budget=4000',
  `--window-size=1100,${pilot ? 150 + (6 + (names ? names.split(',').length : 6)) * 73 : Math.min(16000, 110 + count * 81)}`, `--screenshot=${out}`, url], { stdio: 'ignore' });
console.log(`[icon-review] ${out}`);
