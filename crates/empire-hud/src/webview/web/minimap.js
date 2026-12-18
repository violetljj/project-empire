// The desktop minimap: the browser client's atlas (render/minimap.ts, minimap-ink.ts,
// minimap-cartography.ts), condensed to what the desktop feed carries (hud/webview/chart.rs).
// A square chart, tile x to the right and tile y down; hud.css turns it into the field's diamond.
//
// In: {type:'map', w, h, terrain, elevation, models, name, regions?, regionIds?} once, then {type:'chart',
// marks, view, fog?, neutral?, memory?}; setRegions(state.regions) with owners and capture progress. Out: {type:'jump', x, y} in tiles; a right click sends {type:'order', x, y, queue}
// (queue with Shift) to move the selection there, and rings the spot.

import { createSurvey } from './survey.js';
import { createSiteGuide } from './map-sites.js';

const OUTLINE = '#0d1014e8';
const FRUSTUM_SHADOW = '#0a0b0ed6';
const TEAM = ['#69bdff', '#ff554c', '#5be6ae', '#ffdb66', '#49efff', '#b687ff', '#eeeefa', '#ff9643'];
const RESOURCE_INK = { gold_mine: ['#f4cb66', 2.7], stone_mine: ['#d7d5c2', 2.5], berry_bush: ['#a2554c', 1.7],
  relic: ['#ffe2a4', 2.5], sheep: ['#eee2b7', 1.4], deer: ['#9e6a42', 1.4] };
const NEUTRAL_INK = ['#354950', 1.25];
const diamond = matchMedia('(min-width: 821px)');
const keep = new Path2D('M-5 -4h2v2h2v-3h2v3h2v-2h2v4l-1 1v3h-3v-3h-2v3h-3v-3l-1-1Z');

export function createMinimap(canvas, send) {
  const ctx = canvas.getContext('2d');
  const sites = createSiteGuide(canvas);
  let fog = '';
  let map = null, survey = null;
  let marks = [], neutral = [], memory = [], view = null, playerId = 0;
  let width = 1, height = 1, scale = 1, offsetX = 0, offsetY = 0;
  // Regions (TASK-249 segment 3): borders traced once per map, an owner tint per tile, capture rings.
  const tint = document.createElement('canvas').getContext('2d');
  let borders = null, regions = [], ownerKey = '';
  const pings = [];   // right-click orders still ringing

  function resize() {
    // Retain the last projection while a reference sheet hides the dock.
    if (!canvas.clientWidth || !canvas.clientHeight) return;
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    // Supersample the tiny projected marks even at 100% desktop scaling.
    const dpr = 2;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    if (map) {
      scale = Math.min(width / map.w, height / map.h);
      offsetX = (width - map.w * scale) / 2;
      offsetY = (height - map.h * scale) / 2;
    }
    draw();
  }
  new ResizeObserver(resize).observe(canvas);

  function draw() {
    ctx.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    ctx.clearRect(0, 0, width, height);
    if (!map) return;
    ctx.translate(offsetX, offsetY);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, map.w * scale, map.h * scale);
    ctx.clip();
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    survey.draw(ctx, scale);
    drawRegions();
    drawNeutral();
    drawMemory();
    if (focus) sites.plot(ctx, regions, scale, fog, map.w);
    drawSeats();
    drawCaptures();
    ctx.restore();
    if (view) drawView();
    if (pings.length) drawPings();
    if (focus) drawLens();
  }

  // Trace in tile units, once. Join the midpoints of neighbouring boundary
  // edges rather than drawing steps across a diagonal. A junction of three
  // or more borders meets at the tile corner. Titles still use exact tiles.
  function traceBorders() {
    borders = null;
    const r = map.regions;
    if (!r) return;
    const at = (x, y) => r[Math.max(0, Math.min(map.h - 1, y)) * map.w + Math.max(0, Math.min(map.w - 1, x))];
    for (let y = 0; y <= map.h; y++) for (let x = 0; x <= map.w; x++) {
      const a = at(x - 1, y - 1), b = at(x, y - 1), c = at(x, y), d = at(x - 1, y);
      if (a === b && b === c && c === d) continue;
      const cuts = [];
      if (a !== b) cuts.push([x, y - .5]);
      if (b !== c) cuts.push([x + .5, y]);
      if (c !== d) cuts.push([x, y + .5]);
      if (d !== a) cuts.push([x - .5, y]);
      borders ??= new Path2D();
      if (cuts.length === 2) {
        borders.moveTo(...cuts[0]); borders.lineTo(...cuts[1]);
      } else for (const end of cuts) {
        borders.moveTo(x, y); borders.lineTo(...end);
      }
    }
  }
  // Owner tint: each held region washed in its owner's ink, repainted only when an owner changes. An
  // occupation (control without title) is hatched: diagonal bands of the holder's ink over the title's.
  function paintTint() {
    const key = regions.map(g => `${g.ownerPlayerId ?? ''}/${g.controllerPlayerId ?? ''}`).join(',');
    if (key === ownerKey || !map.regions) return;
    ownerKey = key;
    tint.canvas.width = map.w;
    tint.canvas.height = map.h;
    const held = new Map(regions.map(g => [g.id, [g.controllerPlayerId ?? g.ownerPlayerId, g.ownerPlayerId ?? g.controllerPlayerId]]));
    const inks = (map.regionIds ?? []).map(id => held.get(id));
    const rgb = seat => { const hex = TEAM[seat % 8]; return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)); };
    const image = tint.createImageData(map.w, map.h);
    for (let i = 0; i < map.w * map.h; i++) {
      const [holder, title] = inks[parseInt(map.regions[i], 36)] ?? [];
      if (holder == null || Number.isNaN(holder)) continue;
      const x = i % map.w, y = (i - x) / map.w;
      const band = holder !== title && (x + y) % 6 < 3;
      image.data.set([...rgb(band ? holder : title), band ? 84 : 38], i * 4);
    }
    tint.putImageData(image, 0, 0);
  }
  function drawRegions() {
    if (!borders) return;
    if (ownerKey) ctx.drawImage(tint.canvas, 0, 0, map.w * scale, map.h * scale);
    ctx.save();
    ctx.scale(scale, scale);
    ctx.lineCap = 'round';
    ctx.lineWidth = 1.45 / scale;
    ctx.strokeStyle = 'rgb(245 243 234 / .43)';
    ctx.stroke(borders);
    ctx.restore();
  }
  // Each region's capture point as a small ring in its holder's ink; a point being taken (or reclaimed by
  // its title holder) gets an arc of progress in the taker's ink.
  function drawCaptures() {
    for (const g of regions) {
      const x = (g.captureTile.x + .5) * scale, y = (g.captureTile.y + .5) * scale;
      const owner = g.controllerPlayerId ?? g.ownerPlayerId;
      ctx.beginPath();
      ctx.arc(x, y, 3.2, 0, Math.PI * 2);
      ctx.lineWidth = 2.6;
      ctx.strokeStyle = OUTLINE;
      ctx.stroke();
      ctx.lineWidth = 1.2;
      ctx.strokeStyle = owner == null ? 'rgb(243 233 212 / .7)' : TEAM[owner % 8];
      ctx.stroke();
      const p = g.capture?.progressPermille ?? 0;
      if (p <= 0) continue;
      ctx.beginPath();
      ctx.arc(x, y, 6, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * p / 1000);
      ctx.lineWidth = 3.4;
      ctx.strokeStyle = OUTLINE;
      ctx.stroke();
      ctx.lineWidth = 2;
      ctx.strokeStyle = g.capture.contested || g.capture.playerId == null ? '#f3e9d4' : TEAM[g.capture.playerId % 8];
      ctx.stroke();
    }
  }

  // Resources and wildlife (minimap-ink.ts chartNeutralInk): small squares in their own inks.
  function drawNeutral() {
    for (let i = 0; i < neutral.length; i += 5) {
      const [ink, size] = RESOURCE_INK[map.models[neutral[i + 4]]] ?? NEUTRAL_INK;
      ctx.fillStyle = ink;
      ctx.fillRect(neutral[i] / 10 * scale - size / 2, neutral[i + 1] / 10 * scale - size / 2, size, size);
    }
  }
  // Sites last seen in fog: their owner's ink, faded.
  function drawMemory() {
    ctx.globalAlpha = .5;
    for (let i = 0; i < memory.length; i += 4) {
      const owner = memory[i + 2];
      const [ink, size] = owner < 0 ? RESOURCE_INK[map.models[memory[i + 3]]] ?? NEUTRAL_INK : [TEAM[owner % 8], 3.4];
      ctx.fillStyle = ink;
      ctx.fillRect(memory[i] / 10 * scale - size / 2, memory[i + 1] / 10 * scale - size / 2, size, size);
    }
    ctx.globalAlpha = 1;
  }
  // Buildings, moving units and the home keep have distinct silhouettes.
  function drawSeats() {
    const dot = Math.min(1.7, Math.max(1.4, scale * .72));
    for (let i = 0; i < marks.length; i += 5) {
      const x = marks[i] / 10 * scale, y = marks[i + 1] / 10 * scale, owner = marks[i + 2];
      const radius = marks[i + 3];
      ctx.beginPath();
      if (radius >= 8) {
        const side = Math.max(2.9, Math.min(8, radius / 10 * scale));
        ctx.rect(x - side / 2, y - side / 2, side, side);
      } else {
        // Counter the desktop pitch along the projected vertical. A moving
        // unit stays round, in contrast to the diamond of a static building.
        ctx.ellipse(x, y, diamond.matches ? dot * 5 / 3 : dot, dot, Math.PI / 4, 0, Math.PI * 2);
      }
      ctx.lineWidth = 1.8;
      ctx.strokeStyle = OUTLINE;
      ctx.stroke();
      ctx.fillStyle = TEAM[owner % 8] ?? '#fff';
      ctx.fill();
    }
    const site = home();
    if (!site) return;
    // Undo the field's pitch for the white keep, not for the coordinate it marks.
    ctx.save();
    ctx.translate(site[0] * scale, site[1] * scale);
    if (diamond.matches) {
      ctx.rotate(-Math.PI / 4);
      ctx.scale(1, 5 / 3);
    }
    ctx.lineWidth = 2.6;
    ctx.lineJoin = 'round';
    ctx.strokeStyle = OUTLINE;
    ctx.stroke(keep);
    ctx.fillStyle = 'white';
    ctx.fill(keep);
    ctx.restore();
  }
  // The camera's footprint (minimap-cartography.ts paintAtlasViewport): a faint quad with bright corners.
  function drawView() {
    const p = i => [view[i * 2] / 10 * scale, view[i * 2 + 1] / 10 * scale];
    ctx.beginPath();
    ctx.moveTo(...p(0));
    for (let i = 1; i < 4; i++) ctx.lineTo(...p(i));
    ctx.closePath();
    ctx.fillStyle = '#e3f5ff0e';
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#04081888';
    ctx.stroke();
    ctx.lineWidth = 1.1;
    ctx.strokeStyle = '#ffffffb5';
    ctx.stroke();
    ctx.beginPath();
    for (let i = 0; i < 4; i++) {
      const [x, y] = p(i), [px, py] = p((i + 3) % 4), [nx, ny] = p((i + 1) % 4);
      const before = Math.min(.28, 6 / Math.max(.001, Math.hypot(px - x, py - y)));
      const after = Math.min(.28, 6 / Math.max(.001, Math.hypot(nx - x, ny - y)));
      ctx.moveTo(x + (px - x) * before, y + (py - y) * before);
      ctx.lineTo(x, y);
      ctx.lineTo(x + (nx - x) * after, y + (ny - y) * after);
    }
    ctx.lineCap = 'square';
    ctx.lineJoin = 'bevel';
    ctx.lineWidth = 3.1;
    ctx.strokeStyle = FRUSTUM_SHADOW;
    ctx.stroke();
    ctx.lineWidth = 1.7;
    ctx.strokeStyle = '#fff';
    ctx.stroke();
  }

  // A non-interactive lens reads only the already fogged chart. No second world
  // render, no shifting the click target on hover or during a drag.
  const lens = document.createElement('canvas');
  lens.className = 'map-lens';
  lens.setAttribute('aria-hidden', 'true');
  lens.width = lens.height = 300;
  canvas.parentElement.append(lens);
  const optic = lens.getContext('2d');
  let focus = null, pending = 0;
  function drawLens() {
    if (!focus) return;
    optic.setTransform(1, 0, 0, 1, 0, 0);
    optic.clearRect(0, 0, 300, 300);
    optic.fillStyle = '#17191cc4';
    optic.fillRect(0, 0, 300, 300);
    optic.save();
    optic.translate(150, 150);
    optic.scale(2.6, 2.6 * .6);
    optic.rotate(Math.PI / 4);
    optic.drawImage(canvas, -focus.x, -focus.y, width, height);
    sites.read(optic, focus.x - offsetX, focus.y - offsetY, playerId);
    optic.restore();
    optic.strokeStyle = '#f6f6f0e6';
    optic.lineWidth = 2;
    optic.beginPath();
    optic.translate(150, 150);
    for (let i = 0; i < 4; i++) {
      optic.moveTo(0, 25);
      optic.lineTo(0, 37);
      optic.rotate(Math.PI / 2);
    }
    optic.stroke();
    optic.beginPath();
    for (let i = 0; i < 32; i++) {
      optic.moveTo(0, i % 8 === 0 ? 116 : 127);
      optic.lineTo(0, 134);
      optic.rotate(Math.PI / 16);
    }
    optic.strokeStyle = '#f6f6f0b8';
    optic.stroke();
  }
  canvas.addEventListener('pointermove', e => {
    if (!map || !lens.offsetWidth || e.pointerType !== 'mouse') return;
    focus = position(e);
    if (!pending) pending = requestAnimationFrame(() => {
      pending = 0;
      if (!focus) return;
      // Only entering/leaving the chart changes the underlying survey.
      if (lens.classList.contains('reading')) drawLens();
      else {
        lens.classList.add('reading');
        draw();
      }
    });
  });
  canvas.addEventListener('pointerleave', () => {
    if (!focus) return;
    focus = null;
    sites.clear();
    lens.classList.remove('reading');
    draw();
  });

  // Invert the projection in viewport coordinates. CSS zoom and OS scale
  // affect the rectangle and the pointer equally, including captured drags.
  function position(e) {
    const rect = canvas.getBoundingClientRect();
    const u = (e.clientX - rect.left) / rect.width;
    const v = (e.clientY - rect.top) / rect.height;
    return diamond.matches
      ? { x: (v + u - .5) * width, y: (v - u + .5) * height }
      : { x: u * width, y: v * height };
  }
  function tile(e) {
    const point = position(e);
    return {
      x: Math.max(0, Math.min(map.w, (point.x - offsetX) / scale)),
      y: Math.max(0, Math.min(map.h, (point.y - offsetY) / scale)),
    };
  }
  let dragging = null;
  const jump = e => { if (map) send({ type: 'jump', ...tile(e) }); };
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0 || dragging !== null) return;
    dragging = e.pointerId;
    canvas.setPointerCapture(e.pointerId);
    jump(e);
  });
  canvas.addEventListener('pointermove', e => { if (dragging === e.pointerId) jump(e); });
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 2 || !map) return;
    const { x, y } = tile(e);
    send({ type: 'order', x, y, queue: e.shiftKey });
    pings.push({ x, y, at: performance.now() });
    if (pings.length === 1) requestAnimationFrame(ring);
  });
  // The order's ring (minimap.ts order ping): two widening circles fading over .7 s.
  const PING_MS = 700;
  function ring(now) {
    while (pings.length && now - pings[0].at > PING_MS) pings.shift();
    draw();
    if (pings.length) requestAnimationFrame(ring);
  }
  function drawPings() {
    const now = performance.now();
    for (const p of pings) {
      const t = Math.min(1, (now - p.at) / PING_MS);
      for (const lag of [0, .28]) {
        const k = Math.max(0, t - lag) / (1 - lag);
        if (k <= 0) continue;
        ctx.beginPath();
        ctx.arc(p.x * scale, p.y * scale, 2 + k * 9, 0, Math.PI * 2);
        ctx.lineWidth = 1.4;
        ctx.strokeStyle = `rgb(255 255 255 / ${(1 - k) * .95})`;
        ctx.stroke();
      }
    }
  }
  canvas.addEventListener('lostpointercapture', e => { if (dragging === e.pointerId) dragging = null; });

  function home() {
    const tc = map?.models.indexOf('town_center') ?? -1;
    if (tc === -1) return null;
    for (let i = 0; i < marks.length; i += 5) {
      if (marks[i + 2] === playerId && marks[i + 4] === tc) return [marks[i] / 10, marks[i + 1] / 10];
    }
    return null;
  }

  return {
    receive(message) {
      if (message.type === 'map') {
        map = message;
        marks = [];
        neutral = [];
        memory = [];
        view = null;
        fog = '';
        survey = createSurvey(message);
        survey.reveal('');
        ownerKey = '';
        traceBorders();
        paintTint();
        resize();
        return;
      }
      if (!map) return;
      marks = message.marks ?? marks;
      view = message.view ?? null;
      if (message.neutral) neutral = message.neutral;
      if (message.memory) memory = message.memory;
      if (message.fog) {
        fog = message.fog;
        survey.reveal(fog);
      }
      draw();
    },
    setPlayer(id) { playerId = id; },
    setRegions(next) {
      regions = (next ?? []).filter(g => g.captureTile);
      if (map) paintTint();
    },
    // The local town centre's tile position, for the back-home button.
    home,
    name: () => map?.name ?? '',
  };
}
