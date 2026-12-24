import { searchSectors } from './field-compass.js';

// Match the diamond and the information boundary of the live map. The end
// screen can also open while other seats play on. Never ask for a world view.
export function flagRecap(state, map) {
  if (state.outcome?.reason !== 'diplomatic_hegemony' || state.observing || !state.matchEnded
      || !state.regions?.length || !map?.w || !map.h) return '';
  const project = (x, y) => [80 + 74 * (x / map.w - y / map.h), 4 + 44 * (x / map.w + y / map.h)];
  const counts = { own: 0, other: 0, open: 0 };
  const pins = [];
  for (const r of state.regions) {
    if (!r.captureTile) continue;
    const [x, y] = project(r.captureTile.x + .5, r.captureTile.y + .5);
    const side = r.controllerPlayerId == null ? 'open' : r.controllerPlayerId === state.playerId ? 'own' : 'other';
    counts[side]++;
    const mark = side === 'other' ? '<path d="M0 -5L5 0 0 5 -5 0Z"/>'
      : side === 'own' ? '<circle r="4.5"/>' : '<rect x="-3" y="-3" width="6" height="6"/>';
    pins.push(`<g transform="translate(${x},${y})" class="${side}" fill="${r.capture ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2">${mark}</g>`);
  }
  if (!pins.length) return '';
  for (const s of searchSectors(map, state.regions)) {
    const [x, y] = project(s.x, s.y);
    pins.push(`<text x="${x}" y="${y+5}" fill="currentColor" text-anchor="middle">?</text>`);
  }
  const open = counts.open ? `<span class="open">■ 无主 ${counts.open}</span>` : '';
  return `<svg viewBox="0 0 160 96" aria-hidden="true"><path d="M80 4 154 48 80 92 6 48Z" fill="var(--night)" fill-opacity=".68" stroke="var(--brass)"/>
    <path d="M43 26L117 70M117 26L43 70" stroke="var(--brass)" opacity=".5"/>${pins.join('')}</svg>
    <div><b>终局所见</b>　空心为旧报 · 旗数不等于旗权<br>
    <span class="own">● 我方 ${counts.own}</span><span class="other">◆ 他方 ${counts.other}</span>${open}</div>`;
}
