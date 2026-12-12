// The desktop minimap: the browser client's atlas (render/minimap.ts, minimap-ink.ts,
// minimap-cartography.ts), condensed to what the desktop feed carries (hud/webview/chart.rs).
// A square chart, tile x to the right and tile y down; hud.css turns it into the field's diamond.
//
// In: {type:'map', w, h, terrain, elevation, models, name, regions?, regionIds?} once, then {type:'chart',
// marks, view, fog?, neutral?, memory?}; setRegions(state.regions) with owners and capture progress. Out: {type:'jump', x, y} in tiles; a right click sends {type:'order', x, y, queue}
// (queue with Shift) to move the selection there, and rings the spot.

// Atlas pigments (minimap.ts ATLAS_INK), in chart.rs TERRAIN order.
const PIGMENTS = [[107, 122, 105], [129, 144, 119], [145, 130, 111], [176, 158, 124], [126, 129, 117],
  [202, 209, 202], [83, 124, 136], [62, 102, 121]];
// The indigo scene palette's chart inks (scene-palette.ts).
const PAPER = '#0c0e11', UNKNOWN = [20, 29, 39], MEMORY_LIFT = [24, 25, 29], OUTLINE = '#0c0e11';
const FRUSTUM_SHADOW = 'rgba(5,6,8,0.85)';
const TEAM = ['#2b6cb0', '#c53030', '#2f855a', '#d69e2e', '#00a3c4', '#805ad5', '#718096', '#dd6b20'];
const RESOURCE_INK = { gold_mine: ['#f4cb66', 2.7], stone_mine: ['#d7d5c2', 2.5], berry_bush: ['#a2554c', 1.7],
  relic: ['#ffe2a4', 2.5], sheep: ['#eee2b7', 1.4], deer: ['#9e6a42', 1.4] };
const NEUTRAL_INK = ['#42624f', 1.15];

export function createMinimap(canvas, send) {
  const ctx = canvas.getContext('2d', { alpha: false });
  const terrain = document.createElement('canvas').getContext('2d', { alpha: false });
  let map = null, inks = null, fog = '', image = null;
  let marks = [], neutral = [], memory = [], view = null, playerId = 0;
  let width = 1, height = 1, scale = 1, offsetX = 0, offsetY = 0;
  // Regions (TASK-249 segment 3): borders traced once per map, an owner tint per tile, capture rings.
  const tint = document.createElement('canvas').getContext('2d');
  let borders = [], borderPath = null, regions = [], ownerKey = '';
  const pings = [];   // right-click orders still ringing

  // One baked colour per tile and fog state (minimap.ts bakeInks): unknown paper by coordinates alone,
  // so it cannot outline an undiscovered river; remembered ground at 42 % over a cool lift.
  function bake() {
    const n = map.w * map.h;
    inks = [new Uint32Array(n), new Uint32Array(n), new Uint32Array(n)];
    const pack = (r, g, b) => (255 << 24) | (clamp(b) << 16) | (clamp(g) << 8) | clamp(r);
    for (let i = 0; i < n; i++) {
      const x = i % map.w, y = Math.floor(i / map.w);
      const grain = ((x * 13 + y * 7 + x * y * 3) % 9) * .28 - 1;
      // A survey grid only in uncharted water and land. It uses coordinates
      // alone and disappears as the real terrain is revealed.
      const rule = x % 12 === 0 || y % 12 === 0 ? 9 : 0;
      const paper = grain + rule + 2 * Math.cos(x * 0.13 + Math.sin(y * 0.15));
      inks[0][i] = pack(UNKNOWN[0] + paper, UNKNOWN[1] + paper, UNKNOWN[2] + paper);
      const [r, g, b] = PIGMENTS[Number(map.terrain[i])] ?? PIGMENTS[0];
      const relief = grain + Math.min(21, (parseInt(map.elevation[i], 36) - 1) * 3.2);
      inks[2][i] = pack(r + relief, g + relief, b + relief);
      inks[1][i] = pack((r + relief) * .42 + MEMORY_LIFT[0], (g + relief) * .42 + MEMORY_LIFT[1], (b + relief) * .42 + MEMORY_LIFT[2]);
    }
    terrain.canvas.width = map.w;
    terrain.canvas.height = map.h;
    image = terrain.createImageData(map.w, map.h);
  }
  function paintGround() {
    const pixels = new Uint32Array(image.data.buffer);
    for (let i = 0; i < pixels.length; i++) pixels[i] = inks[Math.min(2, Number(fog[i] ?? 0))][i];
    terrain.putImageData(image, 0, 0);
  }

  function resize() {
    width = Math.max(1, canvas.clientWidth);
    height = Math.max(1, canvas.clientHeight);
    const dpr = Math.min(devicePixelRatio || 1, 2);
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
    ctx.fillStyle = PAPER;
    ctx.fillRect(0, 0, width, height);
    if (!map) return;
    ctx.translate(offsetX, offsetY);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, map.w * scale, map.h * scale);
    ctx.clip();
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    if (scale > 1.3) ctx.filter = 'blur(.7px)';
    ctx.drawImage(terrain.canvas, 0, 0, map.w * scale, map.h * scale);
    ctx.filter = 'none';
    drawRegions();
    drawNeutral();
    drawMemory();
    drawSeats();
    drawCaptures();
    ctx.restore();
    if (view) drawView();
    if (pings.length) drawPings();
  }

  // Region borders: every tile edge between two different regions, traced once in tiles.
  function traceBorders() {
    borders = [];
    borderPath = null;
    const r = map.regions;
    if (!r) return;
    const at = (x, y) => r[y * map.w + x];
    for (let y = 0; y < map.h; y++) for (let x = 0; x < map.w; x++) {
      const here = at(x, y);
      if (x + 1 < map.w && at(x + 1, y) !== here) borders.push(x + 1, y, x + 1, y + 1);
      if (y + 1 < map.h && at(x, y + 1) !== here) borders.push(x, y + 1, x + 1, y + 1);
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
    if (!borders.length) return;
    if (ownerKey) ctx.drawImage(tint.canvas, 0, 0, map.w * scale, map.h * scale);
    if (borderPath?.scale !== scale) {
      const path = new Path2D();
      for (let i = 0; i < borders.length; i += 4) {
        path.moveTo(borders[i] * scale, borders[i + 1] * scale);
        path.lineTo(borders[i + 2] * scale, borders[i + 3] * scale);
      }
      borderPath = { scale, path };
    }
    ctx.lineWidth = .8;
    ctx.strokeStyle = 'rgb(243 233 212 / .3)';
    ctx.stroke(borderPath.path);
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
  // Seat-owned marks (minimap-ink.ts markerSize): buildings as squares sized by footprint, units as dots;
  // each set on a dark rim so it reads over any ground.
  function drawSeats() {
    for (let i = 0; i < marks.length; i += 5) {
      const x = marks[i] / 10 * scale, y = marks[i + 1] / 10 * scale, owner = marks[i + 2];
      const building = marks[i + 3] >= 8;
      const size = building ? Math.max(3.6, Math.min(9.2, marks[i + 3] / 10 * scale * 1.1)) : 2.8;
      ctx.fillStyle = OUTLINE;
      if (building) ctx.fillRect(x - size / 2 - .8, y - size / 2 - .8, size + 1.6, size + 1.6);
      else { ctx.beginPath(); ctx.arc(x, y, size / 2 + .8, 0, Math.PI * 2); ctx.fill(); }
      ctx.fillStyle = TEAM[owner % 8] ?? '#ccc';
      if (building) ctx.fillRect(x - size / 2, y - size / 2, size, size);
      else { ctx.beginPath(); ctx.arc(x, y, size / 2, 0, Math.PI * 2); ctx.fill(); }
    }
  }
  // The camera's footprint (minimap-cartography.ts paintAtlasViewport): a faint quad with bright corners.
  function drawView() {
    const p = i => [view[i * 2] / 10 * scale, view[i * 2 + 1] / 10 * scale];
    ctx.beginPath();
    ctx.moveTo(...p(0));
    for (let i = 1; i < 4; i++) ctx.lineTo(...p(i));
    ctx.closePath();
    ctx.lineWidth = 2.4;
    ctx.strokeStyle = 'rgb(15 16 17 / .64)';
    ctx.stroke();
    ctx.lineWidth = 1.35;
    ctx.strokeStyle = 'rgb(252 243 220 / .82)';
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
    ctx.strokeStyle = '#fff4cd';
    ctx.stroke();
  }

  // Click or drag to move the camera; offsetX/Y are in the canvas's own box, so the CSS diamond is free.
  let dragging = null;
  const jump = e => {
    if (!map) return;
    const x = Math.max(0, Math.min(map.w, (e.offsetX - offsetX) / scale));
    const y = Math.max(0, Math.min(map.h, (e.offsetY - offsetY) / scale));
    send({ type: 'jump', x, y });
  };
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
    const x = Math.max(0, Math.min(map.w, (e.offsetX - offsetX) / scale));
    const y = Math.max(0, Math.min(map.h, (e.offsetY - offsetY) / scale));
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
        ctx.strokeStyle = `rgb(242 220 166 / ${(1 - k) * .95})`;
        ctx.stroke();
      }
    }
  }
  canvas.addEventListener('lostpointercapture', e => { if (dragging === e.pointerId) dragging = null; });

  return {
    receive(message) {
      if (message.type === 'map') {
        map = message;
        fog = '';
        ownerKey = '';
        bake();
        traceBorders();
        paintTint();
        paintGround();
        resize();
        return;
      }
      if (!map) return;
      marks = message.marks ?? marks;
      view = message.view ?? null;
      if (message.neutral) neutral = message.neutral;
      if (message.memory) memory = message.memory;
      if (message.fog) { fog = message.fog; paintGround(); }
      draw();
    },
    setPlayer(id) { playerId = id; },
    setRegions(next) {
      regions = (next ?? []).filter(g => g.captureTile);
      if (map) paintTint();
    },
    // The local town centre's tile position, for the back-home button.
    home() {
      const tc = map?.models.indexOf('town_center') ?? -1;
      for (let i = 0; i < marks.length; i += 5) {
        if (marks[i + 2] === playerId && marks[i + 4] === tc) return [marks[i] / 10, marks[i + 1] / 10];
      }
      return null;
    },
    name: () => map?.name ?? '',
  };
}

const clamp = v => Math.max(0, Math.min(255, Math.round(v)));
