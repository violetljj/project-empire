import { readFile, writeFile } from 'node:fs/promises';

// Use Chromium's own PNG decoder and canvas font rendering on every platform.
export async function writeOverview(browser, rows, path) {
  if (!rows.some(row => row.screenshot)) return null;
  const page = await browser.newPage(800, 600);
  try {
    await page.evaluate(count => {
      const width = 600, height = 450, caption = 36, gap = 10;
      const columns = Math.min(count, count > 4 ? 3 : 2);
      const sheet = document.createElement('canvas');
      sheet.width = columns * (width + gap) + gap;
      sheet.height = Math.ceil(count / columns) * (height + caption + gap) + gap;
      document.body.append(sheet);
      const ctx = sheet.getContext('2d');
      ctx.fillStyle = '#171b21';
      ctx.fillRect(0, 0, sheet.width, sheet.height);
      window.drawOverviewTile = async (i, tile) => {
        const x = gap + i % columns * (width + gap);
        const y = gap + Math.floor(i / columns) * (height + caption + gap);
        if (tile.data) {
          const img = new Image();
          img.src = 'data:image/png;base64,' + tile.data;
          await img.decode();
          const scale = Math.min(width / img.width, height / img.height);
          const w = Math.round(img.width * scale), h = Math.round(img.height * scale);
          ctx.drawImage(img, x + (width - w) / 2, y + (height - h) / 2, w, h);
        } else {
          ctx.font = '18px sans-serif';
          ctx.fillStyle = '#b0b7c0';
          ctx.fillText(tile.note, x + 12, y + height / 2);
        }
        ctx.font = '18px sans-serif';
        ctx.fillStyle = { PASS: '#c1e2c6', FAIL: '#ffb3a6', SKIP: '#b0b7c0' }[tile.status];
        ctx.fillText(tile.status + '   ' + tile.label, x + 4, y + height + 24);
      };
    }, rows.length);
    const tiles = await Promise.all(rows.map(async row => ({
      label: row.name + '   ' + row.width + ' × ' + row.height,
      status: row.status, note: row.skipReason ?? 'Screenshot unavailable',
      data: row.screenshot ? await readFile(row.screenshot, 'base64') : null,
    })));
    // Decoders can finish in any order. The index fixes placement, and each CDP frame carries one PNG.
    await Promise.all(tiles.map((tile, index) => page.evaluate(
      ({ index, tile }) => window.drawOverviewTile(index, tile), { index, tile },
    )));
    const length = await page.evaluate(() => {
      window.overviewPng = document.querySelector('canvas').toDataURL('image/png').split(',')[1];
      return window.overviewPng.length;
    });
    // Limit the return trip too. A full contact sheet can exceed a single Chromium WebSocket response.
    const chunkSize = 512 * 1024; // whole base64 quartets
    const reads = [];
    for (let offset = 0; offset < length; offset += chunkSize) {
      reads.push(page.evaluate(([start, end]) => window.overviewPng.slice(start, end), [offset, offset + chunkSize])
        .then(chunk => Buffer.from(chunk, 'base64')));
    }
    await writeFile(path, Buffer.concat(await Promise.all(reads)));
  } catch (error) {
    // A broken transport may reject tab cleanup as well. Preserve the original capture error.
    await page.close().catch(() => {});
    throw error;
  }
  await page.close();
  return path;
}
