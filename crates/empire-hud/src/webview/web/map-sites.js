// A place to work / trade / worship is not the flag that controls its district.
// Only chart what the local RegionView has identified, never the skeleton's sites.
const site = (name, use, ink, path) => ({ name, use, ink, glyph: new Path2D(path) });
const SITES = {
  core_resource: site('采集地', '生产建筑紧邻市场，交货有加成', '#dfd7af', 'M-3 2V-1L0-3L3-1V2Z'),
  rich_mine: site('富矿', '护住矿区，派村民采金', '#ffda80', 'M-4 0L-2-3H2L4 0L0 4Z'),
  strategic_pass: site('山口', '扼守狭道，截断增援', '#dfdad0', 'M-5 3L-2-3L0 1L2-3L5 3Z'),
  trade_chokepoint: site('商道', '跨区商道 · 守旗或截车', '#abdfed', 'M-5 0L-1-3V-1H1V-3L5 0L1 3V1H-1V3Z'),
  neutral_city: site('商驿', '商车往返赚金 · 可截击', '#edbea0', 'M-5 0L-3-3H3L5 0H3V3H1V0H-1V3H-3V0Z'),
  sacred_site: site('圣地', '僧侣占领后持续获得黄金', '#f6efda', 'M0-5L1-1L4 0L1 1L0 5L-1 1L-4 0L-1-1Z'),
};

function advice(point, me) {
  const { region, value, flag } = point;
  const cap = (flag ?? point).live && region.capture;
  const held = region.controllerPlayerId ?? region.ownerPlayerId;
  const ours = held === me;
  if (cap?.contested) return '争夺中 · 驱离敌军，留兵守旗';
  if (cap?.progressPermille) {
    const progress = Math.floor(cap.progressPermille / 10);
    return cap.playerId === me ? `我方夺旗 ${progress}% · 留兵驻守` : `他方夺旗 ${progress}% · 留意旗位`;
  }
  if (cap?.tradeGuarded === false) return ours ? '商路缺守 · 派兵到旗下坚守' : '商路缺守 · 控旗后留兵';
  if (cap && ours && region.occupiedValuePermille < 1000) {
    return `占领 · 采集与称霸计 ${region.occupiedValuePermille / 10}%`;
  }
  if (value) return value.use;
  if (!cap) return '旧报 · 旗况不明，派斥候复探';
  if (cap.tradeGuarded) return '商路有守 · 保持旗下驻军';
  if (held == null) return '无主 · 派驻军队夺旗，计入称霸';
  if (!ours && region.ownerPlayerId === me) return '本土失守 · 驱离驻军收复';
  return ours ? '我方控旗 · 计入外交称霸' : '他方控旗 · 计入外交称霸';
}

// Invert the map's pitch for the marks, but never for their locations.
function badge(ctx, x, y, value, live) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-Math.PI / 4);
  ctx.scale(1, 5 / 3);
  if (!live) ctx.globalAlpha = .65;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = '#12161df2';
  ctx.lineWidth = 2.4;
  ctx.stroke(value.glyph);
  ctx.fillStyle = value.ink;
  ctx.fill(value.glyph);
  ctx.restore();
}

export function createSiteGuide(canvas) {
  // Reuse the title's footprint. Keep the original node intact: the end-of-match
  // chronicle observes its text, and a reading must not rename the battlefield.
  const title = canvas.closest('#minimap-panel').querySelector('#map-name');
  const report = document.createElement('h3');
  report.className = 'map-site';
  report.hidden = true;
  report.style.cssText = 'font:500 15px/16px var(--font-sans);letter-spacing:0;color:#ffe2ab;pointer-events:none';
  const line = document.createElement('span');
  line.style.color = '#f6f4eb';
  const name = document.createElement('span');
  report.append(name, document.createElement('br'), line);
  title.after(report);
  const points = [];
  function clear() {
    if (report.hidden) return;
    report.hidden = true;
    title.hidden = false;
  }
  function plot(ctx, regions, scale, fog, width) {
    points.length = 0;
    for (const region of regions) {
      const pin = (tile, value, flag) => {
        const state = fog[tile.y * width + tile.x];
        if (state !== '1' && state !== '2') return;
        const x = (tile.x + .5) * scale, y = (tile.y + .5) * scale;
        const point = { x, y, region, value, flag, live: state === '2' };
        points.push(point);
        if (value) badge(ctx, x, y, value, point.live);
        return point;
      };
      const flag = pin(region.captureTile);
      if (!flag) continue;
      for (const { tile, kind } of region.values) {
        if (tile && SITES[kind]) pin(tile, SITES[kind], flag);
      }
    }
  }
  function read(ctx, x, y, me) {
    // Closest in projected screen pixels, including closely spaced shrines
    // and markets on the river. No change to jump, drag or order coordinates.
    let hit, best = 9 ** 2;
    for (const point of points) {
      const dx = point.x - x, dy = point.y - y;
      const d = ((dx - dy) ** 2 + (.6 * (dx + dy)) ** 2) / 2;
      if (d <= best) { best = d; hit = point; }
    }
    if (!hit) return clear();
    const { flag, region, value } = hit;
    const labels = value ? value.name : [...new Set(points.filter(p => p.flag === hit).map(p => p.value.name))].join('、');
    const caption = [region.name, labels, value && !hit.live ? '旧报' : ''].filter(Boolean).join(' · ');
    const hint = advice(hit, me);
    if (name.textContent !== caption) name.textContent = caption;
    if (line.textContent !== hint) line.textContent = hint;
    if (report.hidden) { title.hidden = true; report.hidden = false; }

    ctx.translate(-x, -y);
    if (flag) {
      ctx.beginPath();
      ctx.setLineDash([2, 2]);
      ctx.moveTo(hit.x, hit.y);
      ctx.lineTo(flag.x, flag.y);
      ctx.strokeStyle = '#fff2c4cb';
      ctx.lineWidth = 1;
      ctx.stroke();
      badge(ctx, hit.x, hit.y, value, hit.live);
    }
  }
  return { plot, read, clear };
}
