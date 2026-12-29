// Render the actual lobby plate once, at build time. The player needs no browser
// or network access to see the launcher, including on a failed first install.
import { build } from 'esbuild';
import { readFile, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { launchBrowser } from '../../../qa-visual/browser.mjs';

const [, , output, icon, riders] = process.argv;
if (!output) throw new Error('Usage: node ShellArt.mjs <new hall.jpg> [new icon.ico] [new sortie.png]');
const hud = fileURLToPath(new URL('../../../../crates/empire-hud/src/webview/web/', import.meta.url));
// Only depend on the river plate, not the changing selection of playable maps.
const { outputFiles } = await build({
  stdin: { resolveDir: hud, contents: `
    import { landscape } from './plates.js';
    import { river } from './atlas-river.js';
    import { sortie } from './lobby-insignia.js';
    window.vanguard = sortie;
    const stage = document.createElement('div');
    landscape(stage, river)('longwater_demesne', true);
    window.plate = stage.querySelector('.revealed').toDataURL('image/jpeg', 0.95);
  ` },
  write: false, bundle: true, format: 'iife',
});

// Windows ICO can store PNG entries; supply actual small renditions for Explorer.
function encodeIcon(images) {
  const table = Buffer.alloc(6 + 16 * images.length);
  table.writeUInt16LE(1, 2);
  table.writeUInt16LE(images.length, 4);
  let offset = table.length;
  const data = images.map(({ size, png }, i) => {
    const bytes = Buffer.from(png.split(',')[1], 'base64');
    const row = 6 + 16 * i;
    table[row] = table[row + 1] = size % 256;
    table.writeUInt16LE(1, row + 4);
    table.writeUInt16LE(32, row + 6);
    table.writeUInt32LE(bytes.length, row + 8);
    table.writeUInt32LE(offset, row + 12);
    offset += bytes.length;
    return bytes;
  });
  return Buffer.concat([table, ...data]);
}

process.env.TMP = process.env.TEMP = dirname(resolve(output));
const browser = await launchBrowser();
try {
  const page = await browser.newPage(1920, 1080);
  const jpg = await page.evaluate(`() => { ${outputFiles[0].text} return window.plate; }`);
  if (!jpg.startsWith('data:image/jpeg;base64,')) throw new Error('No lobby painting returned.');
  if (riders) {
    const sprite = await page.evaluate(async () => {
      const canvas = document.createElement('canvas');
      canvas.width = 615;
      canvas.height = 216;
      const svg = window.vanguard.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" width="615" height="216" color="#213643" ');
      const image = new Image();
      image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
      await image.decode();
      canvas.getContext('2d').drawImage(image, 0, 0);
      return canvas.toDataURL();
    });
    await writeFile(riders, Buffer.from(sprite.split(',')[1], 'base64'), { flag: 'wx' });
  }
  if (icon) {
    const lobby = await readFile(resolve(hud, 'lobby.html'), 'utf8');
    const mark = lobby.match(/<svg class="brand"[^>]*>([\s\S]+?)<\/svg>/)?.[1];
    if (!mark) throw new Error('Lobby brand missing');
    const frames = await page.evaluate(async paths => {
      const img = new Image();
      const artwork = `<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="-7 -7 62 62">
        <rect x="-6" y="-6" width="60" height="60" rx="13" fill="#112a40" stroke="#dbb679" stroke-width="1.45"/>
        <g color="#ffe3a5" fill="currentColor">${paths}</g></svg>`;
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(artwork);
      await img.decode();
      return [16, 24, 32, 48, 64, 128, 256].map(size => {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = size;
        const g = canvas.getContext('2d');
        g.imageSmoothingQuality = 'high';
        g.drawImage(img, 0, 0, size, size);
        return { size, png: canvas.toDataURL() };
      });
    }, mark);
    await writeFile(icon, encodeIcon(frames), { flag: 'wx' });
  }
  await writeFile(output, Buffer.from(jpg.split(',')[1], 'base64'), { flag: 'wx' });
} finally {
  await browser.close();
}
