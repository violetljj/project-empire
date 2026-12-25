// A survey plate of the actual tile data, not a client screenshot.
export const keys = {
  gold_mine: ['金矿', '#ffcd4a'],
  stone_mine: ['石矿', '#d6eaff'],
  deer: ['鹿群', '#f78e55'],
  berry_bush: ['浆果', '#f97397'],
  sheep: ['绵羊', '#f9eac3'],
  relic: ['遗物', '#be91ff'],
  sacred_site: ['圣地', '#55f2ce'],
  neutral_market: ['市集', '#52cde7'],
};
const names = {
  grass: '草地',
  rock: '岩地',
  dirt: '道路',
  meadow: '草甸',
  pine_tree: '针叶林',
  oak_tree: '阔叶林',
  wild_boar: '野猪',
};
const rgb = (c, t) => 'rgb(' + c.map((v) => Math.round(v * t)).join(',') + ')';
const rnd = (i) => ((Math.imul(i ^ 0x6c87, 1597334677) >>> 5) % 997) / 997;

export function draw(canvas, { map, lots }, mode) {
  const ctx = canvas.getContext('2d'),
    w = map.width,
    s = canvas.width / w;
  const { terrain, elevation, placements } = map;
  const at = (x, y) => Math.min(w - 1, Math.max(0, x)) + Math.min(w - 1, Math.max(0, y)) * w;
  const tile = (x, y) => at(Math.floor(x), Math.floor(y));
  const item = new Map(placements.map((p) => [at(p.tileX, p.tileY), p.defId]));
  const heights = elevation.map((h, i) => h + (terrain[i] === 'rock' && h === 4 ? 2 : 0));
  const palette = {
    grass: [122, 136, 87],
    meadow: [163, 163, 97],
    rock: [124, 120, 105],
    dirt: [213, 179, 120],
  };
  const colors = [
    [58, 103, 104],
    [94, 133, 99],
    [164, 164, 100],
    [198, 153, 95],
    [188, 120, 81],
    [233, 197, 146],
    [224, 224, 211],
  ];
  ctx.setTransform(s, 0, 0, s, 0, 0);
  function triangle(x, y, r, color) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(x, y - r);
    ctx.lineTo(x + r * 0.68, y + r * 0.2);
    ctx.lineTo(x - r * 0.68, y + r * 0.2);
    ctx.fill();
  }
  for (let y = 0; y < w; y++)
    for (let x = 0; x < w; x++) {
      const i = at(x, y),
        h = heights[i],
        t = terrain[i];
      const shade = (heights[at(x + 1, y + 1)] - heights[at(x - 1, y - 1)]) * 0.063;
      const tree = item.get(i)?.endsWith('_tree');
      const c =
        mode === 'altitude' ? colors[h] : tree ? [45, 74, 57] : h === 6 ? [159, 168, 164] : palette[t];
      ctx.fillStyle = rgb(c, 0.93 + shade + rnd(i) * 0.1);
      ctx.fillRect(x, y, 1.04, 1.04);
      if (mode === 'altitude') continue;
      if (h === 6) {
        const light = rnd(i + 8);
        ctx.fillStyle = rgb([220, 231, 230], 0.78 + shade + light * 0.28);
        ctx.beginPath();
        ctx.moveTo(x, y + 1);
        ctx.lineTo(x + 0.3 + light * 0.4, y - 0.1);
        ctx.lineTo(x + 1, y + 0.8);
        ctx.lineTo(x + 0.6, y + 0.5);
        ctx.fill();
      } else if (tree) {
        const u = x + 0.22 + rnd(i) * 0.58,
          v = y + 0.52 + rnd(i + 21) * 0.42;
        triangle(u + 0.14, v + 0.14, 0.92, '#172f2a');
        const oak = item.get(i) === 'oak_tree';
        const tint = rgb(oak ? [105, 131, 64] : [58, 97, 69], 0.83 + rnd(i + 6) * 0.38 + shade);
        if (oak) {
          ctx.fillStyle = tint;
          ctx.beginPath();
          ctx.arc(u, v - 0.34, 0.52, 0, 7);
          ctx.fill();
        } else triangle(u, v, 0.88, tint);
      }
    }
  if (mode === 'economy') {
    ctx.fillStyle = 'rgba(8,23,23,.55)';
    ctx.fillRect(0, 0, w, w);
  }
  if (mode !== 'altitude') {
    for (const lot of lots) {
      ctx.strokeStyle = '#ffe9b7';
      ctx.lineWidth = 0.15;
      ctx.setLineDash([0.4, 0.3]);
      ctx.beginPath();
      ctx.arc(lot.tileX + 0.5, lot.tileY + 0.5, 3, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.setLineDash([]);
    for (const p of placements) {
      const key = keys[p.defId];
      if (!key) continue;
      const r = mode === 'economy' ? 0.9 : 0.65;
      ctx.save();
      ctx.translate(p.tileX + 0.5, p.tileY + 0.5);
      ctx.rotate(Math.PI / 4);
      ctx.lineWidth = 0.23;
      ctx.strokeStyle = '#18221e';
      ctx.fillStyle = key[1];
      ctx.fillRect(-r, -r, r * 2, r * 2);
      ctx.strokeRect(-r, -r, r * 2, r * 2);
      ctx.restore();
    }
  }
  for (const p of map.playerStarts) {
    const x = p.tileX + 0.5,
      y = p.tileY + 0.5;
    ctx.fillStyle = p.playerIndex < map.playerStarts.length / 2 ? '#194973' : '#913b32';
    ctx.strokeStyle = '#f7e6bc';
    ctx.lineWidth = 0.23;
    ctx.beginPath();
    ctx.arc(x, y, 2.45, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fff6db';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 2.6px Georgia';
    ctx.fillText(String(p.playerIndex + 1), x, y + 0.12);
  }
  canvas.onpointermove = (e) => {
    const b = canvas.getBoundingClientRect();
    const x = Math.floor(((e.clientX - b.left) * w) / b.width),
      y = Math.floor(((e.clientY - b.top) * w) / b.height);
    const k = tile(x, y),
      id = item.get(k) ?? terrain[k];
    document.querySelector('#pointer').textContent = [
      x + ' , ' + y,
      keys[id]?.[0] ?? names[id] ?? id,
      '高程 ' + elevation[k],
    ].join('　');
  };
}
