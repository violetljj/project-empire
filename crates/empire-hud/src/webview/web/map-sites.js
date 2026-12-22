import { capturePercent } from './fronts.js';

// A place to work / trade / worship is not the flag that controls its district.
// Only chart what the local RegionView has identified, never the skeleton's sites.
const site = (name, use, ink, path) => ({ name, use, ink, glyph: new Path2D(path) });
export const SITES = {
  core_resource: site('采集地', '生产建筑紧邻市场，交货有加成', 'brass', 'M-3 2V-1L0-3L3-1V2Z'),
  rich_mine: site('富矿', '采矿营地与富金矿共边，市场就近收货', 'gold', 'M-4 0L-2-3H2L4 0L0 4Z'),
  strategic_pass: site('关隘', '扼守狭道，截断增援', 'ink', 'M-5 3L-2-3L0 1L2-3L5 3Z'),
  trade_chokepoint: site('商道', '跨区商道 · 守旗或截车', 'cool', 'M-5 0L-1-3V-1H1V-3L5 0L1 3V1H-1V3Z'),
  neutral_city: site('商驿', '商车往返赚金 · 可截击', 'alert', 'M-5 0L-3-3H3L5 0H3V3H1V0H-1V3H-3V0Z'),
  sacred_site: site('圣地', '僧侣占领后持续获得黄金', 'ink', 'M0-5L1-1L4 0L1 1L0 5L-1 1L-4 0L-1-1Z'),
};

export function flagTitle(region, me) {
  if (!region.capture) return '旗况待核';
  const who = id => id === me ? '我方' : '第 ' + (id + 1) + ' 席';
  const owner = region.ownerPlayerId;
  const held = region.controllerPlayerId ?? owner;
  if (held == null) return '无主';
  return owner != null && owner !== held
    ? who(owner) + '属地 · ' + who(held) + '实控'
    : who(held) + '控旗';
}

// Only for a currently observed flag, never a discovered place alone.
export function activeClaim(region, me) {
  const cap = region.capture;
  if (!cap || cap.contested || !(cap.progressPermille > 0) || cap.playerId == null) return '';
  const held = region.controllerPlayerId ?? region.ownerPlayerId;
  const who = cap.playerId === me ? '我方' : '第 ' + (cap.playerId + 1) + ' 席';
  const how = held == null ? '进驻' : region.ownerPlayerId === cap.playerId && held !== cap.playerId ? '收回' : '夺旗';
  return who + how + ' ' + capturePercent(cap.progressPermille) + '%';
}

function advice(point, me) {
  const { region, value, flag } = point;
  const cap = (flag ?? point).live && region.capture;
  const held = cap && (region.controllerPlayerId ?? region.ownerPlayerId);
  const ours = held === me;
  if (cap?.contested) return '争夺中 · 驱离敌军，留兵守旗';
  const progress = cap && activeClaim(region, me);
  if (progress) return progress + (cap.playerId === me ? ' · 留兵驻守' : ' · 留意旗位');
  // tradeGuarded tests the observer's own realm. False never certifies
  // the absence of a hostile sentry on a foreign road.
  if (cap?.tradeGuarded === false && ours) return '商路缺守 · 派兵到旗下坚守';
  if (cap && ours && region.occupiedValuePermille < 1000) {
    return `占领 · 采集与称霸计 ${region.occupiedValuePermille / 10}%`;
  }
  if (!point.live) return '上次所见 · 派斥候复探';
  if (value) return value.use;
  if (!cap) return '旗况待核 · 扩大周围视野';
  if (cap.tradeGuarded) return '商路有守 · 保持旗下驻军';
  if (held == null) return '无主 · 派驻军队夺旗，计入称霸';
  if (!ours && region.ownerPlayerId === me) return '本土失守 · 驱离驻军收复';
  return ours ? '我方控旗 · 计入外交称霸' : '他方控旗 · 计入外交称霸';
}

// Invert the map's pitch for the marks, but never for their locations.
function badge(ctx, x, y, value, live, ink) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-Math.PI / 4);
  ctx.scale(1, 5 / 3);
  if (!live) ctx.globalAlpha = .65;
  ctx.lineJoin = 'round';
  ctx.strokeStyle = ink('night', .95);
  ctx.lineWidth = 2.4;
  ctx.stroke(value.glyph);
  ctx.fillStyle = ink(value.ink);
  ctx.fill(value.glyph);
  ctx.restore();
}

export function createSiteGuide(canvas, ink) {
  // Reuse the title's footprint. Keep the original node intact: the end-of-match
  // chronicle observes its text, and a reading must not rename the battlefield.
  const title = canvas.closest('#minimap-panel').querySelector('#map-name');
  const report = document.createElement('h3');
  report.className = 'map-site';
  report.hidden = true;
  const line = document.createElement('span');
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
        if (value) badge(ctx, x, y, value, point.live, ink);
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
    const live = (flag ?? hit).live && region.capture;
    const split = live && region.ownerPlayerId != null && region.controllerPlayerId != null
      && region.ownerPlayerId !== region.controllerPlayerId;
    const caption = [region.name, split ? flagTitle(region, me) : labels, !hit.live ? '旧报' : !live ? '旗况待核' : '']
      .filter(Boolean).join(' · ');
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
      ctx.strokeStyle = ink('gold', .86);
      ctx.lineWidth = 1;
      ctx.stroke();
      badge(ctx, hit.x, hit.y, value, hit.live, ink);
    }
  }
  return { plot, read, clear };
}
