import { readFile, writeFile } from 'node:fs/promises';

// Use Chromium's own PNG decoder and canvas font rendering on every platform.
export async function writeOverview(browser, rows, path) {
  const tiles = await Promise.all(rows.filter(row => row.screenshot).map(async row => ({
    label: row.name + '   ' + row.width + ' × ' + row.height,
    ok: row.ok,
    data: (await readFile(row.screenshot)).toString('base64'),
  })));
  if (!tiles.length) return null;
  const page = await browser.newPage(800, 600);
  try {
    const png = await page.evaluate(async tiles => {
      const width = 600, height = 450, caption = 36, gap = 10;
      const columns = Math.min(tiles.length, tiles.length > 4 ? 3 : 2);
      const sheet = document.createElement('canvas');
      sheet.width = columns * (width + gap) + gap;
      sheet.height = Math.ceil(tiles.length / columns) * (height + caption + gap) + gap;
      const ctx = sheet.getContext('2d');
      ctx.fillStyle = '#171b21';
      ctx.fillRect(0, 0, sheet.width, sheet.height);
      for (const [i, tile] of tiles.entries()) {
        const img = new Image();
        img.src = 'data:image/png;base64,' + tile.data;
        await img.decode();
        const scale = Math.min(width / img.width, height / img.height);
        const w = Math.round(img.width * scale), h = Math.round(img.height * scale);
        const x = gap + i % columns * (width + gap);
        const y = gap + Math.floor(i / columns) * (height + caption + gap);
        ctx.drawImage(img, x + (width - w) / 2, y + (height - h) / 2, w, h);
        ctx.font = '18px sans-serif';
        ctx.fillStyle = tile.ok ? '#c1e2c6' : '#ffb3a6';
        ctx.fillText((tile.ok ? 'PASS   ' : 'FAIL   ') + tile.label, x + 4, y + height + 24);
      }
      return sheet.toDataURL('image/png').split(',')[1];
    }, tiles);
    await writeFile(path, Buffer.from(png, 'base64'));
    return path;
  } finally { await page.close(); }
}
