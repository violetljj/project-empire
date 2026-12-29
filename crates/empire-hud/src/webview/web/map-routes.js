// A compass beside the atlas. Its destinations are all known positions.
// A scout hint stops at the explored bank, never an undiscovered flag.
import { engraving } from './engraving.js';
import { activeClaim, flagTitle, SITES } from './map-sites.js';
import { reading } from './field-reading.js';

const spotted = code => code === '1' || code === '2';
const right = new Path2D('M-3-3L3 0-3 3');
const axes = [[0, -1], [1, 0], [0, 1], [-1, 0]];

export function ownerShape(ctx, owner, radius) {
  ctx.beginPath();
  switch (owner % 6) {
    case 1: ctx.moveTo(0, -radius * 1.28); ctx.lineTo(radius, radius); ctx.lineTo(-radius, radius); break;
    case 2: ctx.rect(-radius, -radius, 2 * radius, 2 * radius); break;
    case 3: ctx.moveTo(0, -radius * 1.25); ctx.lineTo(radius * 1.25, 0);
      ctx.lineTo(0, radius * 1.25); ctx.lineTo(-radius * 1.25, 0); break;
    case 4: ctx.moveTo(0, radius * 1.28); ctx.lineTo(radius, -radius); ctx.lineTo(-radius, -radius); break;
    case 5: {
      const arm = radius * .48, tip = radius * 1.27;
      ctx.moveTo(-arm, -tip); ctx.lineTo(arm, -tip); ctx.lineTo(arm, -arm);
      ctx.lineTo(tip, -arm); ctx.lineTo(tip, arm); ctx.lineTo(arm, arm);
      ctx.lineTo(arm, tip); ctx.lineTo(-arm, tip); ctx.lineTo(-arm, arm);
      ctx.lineTo(-tip, arm); ctx.lineTo(-tip, -arm); ctx.lineTo(-arm, -arm);
      break;
    }
    default: ctx.arc(0, 0, radius, 0, Math.PI * 2);
  }
  ctx.closePath();
}

// Choose an edge within the known land connected to home, preferring
// roads into the map. This is a bearing, not a claim of passability.
export function scoutBearing(map, fog, home) {
  if (!map || !home || fog.length !== map.w * map.h || !fog.includes('0')) return;
  const [ox, oy] = home.map(Math.floor);
  const { w, h, terrain } = map;
  const index = (x, y) => y * w + x;
  const valid = (x, y) => x >= 0 && y >= 0 && x < w && y < h;
  if (!valid(ox, oy)) return;
  const seen = new Uint8Array(fog.length);
  const queue = new Int32Array(fog.length);
  queue[0] = index(ox, oy);
  let length = 1;
  seen[index(ox,oy)] = 1;
  let best, score = Infinity;
  for (let i = 0; i < length; ++i) {
    const at = queue[i], x = at % w, y = (at-x)/w;
    if (!spotted(fog[at]) || terrain[at] === '7') continue;
    for (const [dx, dy] of axes) {
      const nx = x + dx, ny = y + dy;
      if (!valid(nx, ny)) continue;
      const next = index(nx, ny);
      if (!spotted(fog[next])) {
        if (fog[at] !== '2' || Math.abs(ox-x)+Math.abs(oy-y) < 4) continue;
        const road = terrain[at] === '2';
        const rank = Math.hypot(w/2 - nx, h/2 - ny) - (road ? 4 : 0);
        if (rank < score) {
          score = rank;
          best = { x: x+.5, y: y+.5, dx, dy, name: road ? '道路探口' : '视野边缘', hint: '从这里向外侦察' };
        }
      } else if (!seen[next]) {
        seen[next] = 1;
        queue[length++] = next;
      }
    }
  }
  return best;
}

function arrow(ctx, x, y, dx, dy, ink) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-Math.PI/4);
  ctx.scale(1,5/3);
  ctx.rotate(Math.atan2(.6*(dx+dy), dx-dy));
  ctx.lineJoin = 'round';
  ctx.strokeStyle = ink('night',.97);
  ctx.lineWidth = 3.7;
  ctx.stroke(right);
  ctx.strokeStyle = ink('gold');
  ctx.lineWidth = 1.65;
  ctx.stroke(right);
  ctx.restore();
}

export function places(map, fog, regions, seat, scout) {
  const rows = [];
  const known = tile => tile && tile.x >= 0 && tile.x < map.w && tile.y >= 0 &&
    tile.y < map.h && spotted(fog[tile.y * map.w + tile.x]);
  if (scout) rows.push(scout);
  const observed = regions.filter(r => known(r.captureTile));
  for (const region of observed) {
    const { x, y } = region.captureTile;
    let status = '旧报 · 旗况待核';
    if (fog[y*map.w+x] === '2') {
      const ours = (region.controllerPlayerId ?? region.ownerPlayerId) === seat;
      const warning = region.capture?.contested ? '争夺中'
        : ours && region.capture?.tradeGuarded === false ? '缺守' : '';
      const title = flagTitle(region, seat), claim = activeClaim(region, seat);
      status = [warning, title].filter(Boolean).join(' · ');
      if (claim) status += (title.includes(' · ') || warning ? '\n' : ' · ') + claim;
    }
    rows.push({x:x+.5, y:y+.5, name:region.name, hint:status});
    for (const {tile, kind} of region.values ?? []) {
      if (!known(tile) || !['neutral_city','rich_mine','sacred_site','trade_chokepoint','strategic_pass'].includes(kind)) continue;
      const stale = fog[tile.y*map.w+tile.x] !== '2';
      const site = SITES[kind];
      rows.push({ x:tile.x+.5, y:tile.y+.5, name:region.name + ' · ' + site.name,
        hint:stale ? '旧报 · 先复探' : kind==='neutral_city' ? '商车往返 · 可截击' : site.use });
    }
  }
  for (const bridge of reading.field.bridges ?? []) {
    if (!known(bridge)) continue;
    const {x, y} = bridge;
    const ordinal = parseInt(map.regions?.[y*map.w+x],36);
    const regionId = map.regionIds?.[ordinal];
    const label = regionId == null ? null : observed.find(r => r.id === regionId)?.name;
    const style = bridge.style === 'wood' ? '木桥' : '石桥';
    const name = [label, label?.endsWith('桥') ? '桥面' : style].filter(Boolean).join(' · ');
    rows.push({ x:x+.5, y:y+.5, name, hint:fog[y*map.w+x] === '2' ? '桥面 · 留意两端' : '旧报 · 桥头待核' });
  }
  const copies = new Map();
  for (const row of rows) {
    const peers = copies.get(row.name) ?? [];
    peers.push(row);
    copies.set(row.name, peers);
  }
  for (const peers of copies.values()) {
    if (peers.length < 2) continue;
    // Only compare already revealed places. Use screen directions, not
    // a map-wide serial number that would reveal the existence of others.
    const span = values => Math.max(...values) - Math.min(...values);
    const width = p => p.x - p.y, depth = p => p.x + p.y;
    const horizontal = span(peers.map(width)) >= .6 * span(peers.map(depth));
    const project = horizontal ? width : depth;
    const ends = horizontal ? ['左','右'] : ['上','下'];
    peers.sort((a,b) => project(a) - project(b)).forEach((row,i) => {
      row.name += ' · ' + (peers.length === 2 ? ends[i] : '第 ' + (i+1) + ' 处');
    });
  }
  return rows;
}

export function createRoutes(canvas, send, onLayout, ink, repaint) {
  const panel = canvas.closest('#minimap-panel');
  const button = document.createElement('button');
  button.id = 'map-compass';
  button.className = 'hit';
  button.type = 'button';
  button.title = '已探地名与侦察方向';
  button.innerHTML = engraving('controls', 'compass');
  button.setAttribute('aria-label', button.title);
  button.setAttribute('aria-controls', 'map-register');
  button.setAttribute('aria-expanded', 'false');
  button.hidden = true;
  const book = document.createElement('nav');
  book.id = 'map-register';
  book.className = 'hit';
  book.hidden = true;
  book.setAttribute('aria-label', '已探地名');
  panel.append(button, book);
  let origin, prior, scout, early, active, rows = [], signature = '';
  function show(open) {
    if (!open && book.hidden) return false;
    const focused = book.contains(document.activeElement);
    book.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
    active = null;
    if (!open && focused) button.focus({preventScroll:true});
    onLayout();
    repaint();
    return true;
  }
  function sync(map, fog, regions, seat, home) {
    const source = home?.join('/');
    if (!map || !fog) return;
    const opening = !regions.some(r => spotted(fog[r.captureTile.y*map.w+r.captureTile.x]) && r.ownerPlayerId !== seat);
    if (fog !== prior || source !== origin || early !== opening) {
      early = opening;
      scout = early || !book.hidden ? scoutBearing(map, fog, home) : null;
      prior = fog;
      origin = source;
    }
    if (button.hidden) { button.hidden = false; onLayout(); }
    if (book.hidden) return;
    const focused = book.contains(document.activeElement) ? rows[document.activeElement.dataset.place] : null;
    rows = places(map, fog, regions, seat, scout);
    const key = rows.map(p => [p.x,p.y,p.name].join('/')).join('|');
    if (key !== signature || !book.childElementCount) {
      signature = key;
      active = null;
      const controls = rows.map((r,i) => {
        const el = document.createElement('button');
        el.type = 'button';
        el.dataset.place = String(i);
        const name = document.createElement('span');
        name.textContent = r.name;
        el.append(name, document.createElement('small'));
        return el;
      });
      if (!controls.length) {
        const empty = document.createElement('small');
        empty.textContent = '暂未探明地标';
        controls.push(empty);
      }
      book.replaceChildren(...controls);
      // The scout's bearing can change while the player is using the arrow
      // keys. Keep focus on their actual destination, not a shifted row.
      if (focused) {
        const found = rows.findIndex(row => focused.dx != null ? row.dx != null
          : row.dx == null && row.x === focused.x && row.y === focused.y);
        active = rows[found] ?? null;
        (found < 0 ? button : controls[found]).focus({preventScroll:true});
      }
      onLayout();
    }
    rows.forEach((row,i) => {
      const el = book.children[i].lastElementChild;
      if (el.textContent !== row.hint) el.textContent = row.hint;
    });
  }
  button.addEventListener('click', event => {
    prior = null;
    show(book.hidden);
    if (!event.detail && !book.hidden) book.querySelector('button')?.focus({preventScroll:true});
  });
  const point = e => rows[e.target.closest('[data-place]')?.dataset.place];
  function pick(e) {
    const row = point(e);
    if (row !== active) { active = row; repaint(); }
  }
  book.addEventListener('pointerover', pick);
  book.addEventListener('focusin', pick);
  book.addEventListener('click', e => {
    const row = point(e);
    if (!row) return;
    send({type:'jump',x:row.x,y:row.y});
    show(false);
  });
  book.addEventListener('keydown', e => {
    if (!['ArrowUp','ArrowDown','Home','End'].includes(e.key)) return;
    e.preventDefault();
    const controls = Array.from(book.querySelectorAll('button'));
    const i = controls.indexOf(document.activeElement);
    const next = e.key === 'Home' ? 0 : e.key === 'End' ? controls.length - 1
      : (i + controls.length + (e.key === 'ArrowUp' ? -1 : 1)) % controls.length;
    controls[next]?.focus();
  });
  document.addEventListener('pointerdown', e => {
    if (!e.target.closest('#map-compass, #map-register')) show(false);
  },true);
  window.addEventListener('blur', () => show(false));
  function plot(ctx, scale) {
    if (scout && (early || !book.hidden)) arrow(ctx,scout.x*scale,scout.y*scale,scout.dx,scout.dy,ink);
    if (active && !book.hidden) {
      ctx.beginPath();
      ctx.arc(active.x*scale,active.y*scale,8,0,Math.PI*2);
      ctx.strokeStyle=ink('night');
      ctx.lineWidth=4;
      ctx.stroke();
      ctx.strokeStyle=ink('gold');
      ctx.lineWidth=2;
      ctx.stroke();
    }
    const route = reading.field.march;
    if (!route?.length || route.length < 2) return;
    ctx.save();
    ctx.strokeStyle=ink('night',.86);
    ctx.lineWidth=3.8;
    ctx.beginPath();
    route.forEach(([x,y],i) => i ? ctx.lineTo(x*scale, y*scale) : ctx.moveTo(x*scale,y*scale));
    ctx.stroke();
    ctx.setLineDash([4,2.5]);
    ctx.strokeStyle=ink('ink');
    ctx.lineWidth=1.9;
    ctx.stroke();
    ctx.restore();
    const [x,y]=route.at(-1), [prevX,prevY]=route.at(-2);
    if (Math.hypot(x-prevX,y-prevY)*scale>6) arrow(ctx,x*scale,y*scale,x-prevX,y-prevY,ink);
  }
  return {
    sync, plot,
    dismiss: () => show(false),
    reset() {
      prior = origin = scout = active = null;
      rows = [];
      signature = '';
      book.replaceChildren();
      button.hidden = true;
      show(false);
    },
  };
}
