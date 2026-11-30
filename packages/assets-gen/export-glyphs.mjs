#!/usr/bin/env node
// node packages/assets-gen/export-glyphs.mjs — export the authored SVGs with Chromium's HUD rasterizer.
import { readdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { launchBrowser } from '../../tools/qa-visual/browser.mjs';

const sources = new URL('./glyphs/', import.meta.url);
const assets = new URL('../client/public/assets/', import.meta.url);
const jobs = [];
// 160px HUD art (public/assets/hud/<path>.png) rendered from the same glyph sources.
const hudArt = {
  ...Object.fromEntries(['archery_range', 'barracks', 'castle', 'dock', 'farm', 'house', 'lumber_camp', 'mill',
    'mining_camp', 'outpost', 'stable', 'stone_gate'].map(id => [`buildings/${id}`, [`command/${id}`]])),
  ...Object.fromEntries(['archer', 'knight', 'spearman', 'villager'].map(id => [`units/${id}`, [`selection/${id}`]])),
  'buildings/town_center': ['selection/town-center'],
  'units/militia': ['selection/infantry'],
  ...Object.fromEntries(['dark', 'feudal', 'castle', 'imperial'].map(age => [`technology/age-${age}`, [`era/${age}`]])),
  'technology/urban_charters': ['policy/edict'],
  'identity/match': ['policy/armament'],
  'buildings/stone_bastion': ['policy/bastion'],
  'buildings/granary': ['policy/granary'],
  'identity/encyclopedia': ['policy/manual'],
};

for (const set of ['buildings', 'units', 'controls', 'identity', 'technology']) {
  const directory = new URL(set + '/', sources);
  const files = await readdir(directory).catch(error => {
    if (error.code === 'ENOENT') return [];
    throw error;
  });
  for (const file of files.sort()) {
    if (!/^[a-z][a-zA-Z0-9_-]*\.svg$/.test(file)) continue;
    const id = file.slice(0, -4);
    const outputs = [[128, `ui/generated/${set}/${id}.png`]];
    for (const path of hudArt[`${set}/${id}`] ?? []) outputs.push([160, `hud/${path}.png`]);
    jobs.push({ svg: await readFile(new URL(file, directory), 'utf8'), outputs });
  }
}
// Glyphs drawn only for a HUD art set (glyphs/hud/<set>/<name>.svg → hud/<set>/<name>.png).
for (const set of await readdir(new URL('hud/', sources)).catch(() => [])) {
  for (const file of (await readdir(new URL(`hud/${set}/`, sources))).sort()) {
    if (!file.endsWith('.svg')) continue;
    jobs.push({ svg: await readFile(new URL(`hud/${set}/${file}`, sources), 'utf8'), outputs: [[160, `hud/${set}/${file.slice(0, -4)}.png`]] });
  }
}

const browser = await launchBrowser();
const rendered = [];
try {
  const page = await browser.newPage(256, 256);
  for (const { svg, outputs } of jobs) {
    for (const [size, path] of outputs) {
      const png = await page.evaluate(async ({ svg, size }) => {
        const root = new DOMParser().parseFromString(svg, 'image/svg+xml').documentElement;
        if (root.localName !== 'svg' || root.getAttribute('viewBox') !== '0 0 48 48') {
          throw new Error('Expected a valid 48 × 48 glyph');
        }
        root.setAttribute('width', size);
        root.setAttribute('height', size);
        const image = new Image();
        image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(root));
        await image.decode();
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = size;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(image, 0, 0);
        ctx.globalCompositeOperation = 'source-in';
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, size, size);
        return canvas.toDataURL('image/png').split(',')[1];
      }, { svg, size });
      rendered.push({ dest: new URL(path, assets), data: Buffer.from(png, 'base64') });
    }
  }
} finally {
  await browser.close();
}

for (const { dest, data } of rendered) {
  const previous = await readFile(dest).catch(error => {
    if (error.code === 'ENOENT') return null;
    throw error;
  });
  if (!previous?.equals(data)) await writeFile(dest, data);
  console.log(fileURLToPath(dest));
}
