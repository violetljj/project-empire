// The desktop minimap: the browser client's atlas (render/minimap.ts, minimap-ink.ts,
// minimap-cartography.ts), condensed to what the desktop feed carries (hud/webview/chart.rs).
// A square chart, tile x to the right and tile y down; hud.css turns it into the field's diamond.
//
// In: {type:'map', w, h, terrain, elevation, models, name, regions?, regionIds?} once, then {type:'chart',
// marks, view, fog?, neutral?, memory?}; setRegions(state.regions) with owners and capture progress. Out: {type:'jump', x, y} in tiles; a right click sends {type:'order', x, y, queue}
// (queue with Shift) to move the selection there, and rings the spot.

// Coastal blues, pale rock and slate. Team colours stay distinct from the ground.
const PIGMENTS = [[113, 125, 129], [135, 146, 148], [155, 143, 127], [182, 169, 143], [149, 151, 151],
  [211, 221, 227], [60, 100, 132], [32, 62, 95]];
const MEMORY_LIFT = [12, 18, 27], OUTLINE = '#060c1ade';
const FRUSTUM_SHADOW = '#030610b3';
const TEAM = ['#69bdff', '#ff554c', '#5be6ae', '#ffdb66', '#49efff', '#b687ff', '#eeeefa', '#ff9643'];
const RESOURCE_INK = { gold_mine: ['#f4cb66', 2.7], stone_mine: ['#d7d5c2', 2.5], berry_bush: ['#a2554c', 1.7],
  relic: ['#ffe2a4', 2.5], sheep: ['#eee2b7', 1.4], deer: ['#9e6a42', 1.4] };
const NEUTRAL_INK = ['#354950', 1.25];
const diamond = matchMedia('(min-width: 821px)');
const keep = new Path2D('M-5 -4h2v2h2v-3h2v3h2v-2h2v4l-1 1v3h-3v-3h-2v3h-3v-3l-1-1Z');

export function createMinimap(canvas, send) {
  const ctx = canvas.getContext('2d');
  const terrain = document.createElement('canvas').getContext('2d');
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
    const pack = (r, g, b, alpha = 255) => (alpha << 24) | (clamp(b) << 16) | (clamp(g) << 8) | clamp(r);
    for (let i = 0; i < n; i++) {
      const x = i % map.w, y = Math.floor(i / map.w);
      const grain = ((x * 13 + y * 7 + x * y * 3) % 9) * .28 - 1;
      // Never sample the ground (even height or a neighbouring tile) for unknown ink.
      const mist = grain + 2 * Math.cos(x * .12 + Math.sin(y * .15));
      inks[0][i] = pack(10 + mist, 19 + mist, 34 + mist, 187);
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
    ctx.drawImage(terrain.canvas, 0, 0, map.w * scale, map.h * scale);
    drawRegions();
    drawNeutral();
    drawMemory();
    drawSeats();
    drawCaptures();
    ctx.restore();
    if (view) drawView();
    if (pings.length) drawPings();
    if (focus) drawLens();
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
  // Buildings, moving units and the home keep have distinct silhouettes.
  function drawSeats() {
    const dot = Math.min(1.65, Math.max(1.18, scale * .7));
    for (let i = 0; i < marks.length; i += 5) {
      const x = marks[i] / 10 * scale, y = marks[i + 1] / 10 * scale, owner = marks[i + 2];
      const radius = marks[i + 3];
      ctx.beginPath();
      if (radius >= 8) {
        const side = Math.max(2.9, Math.min(8, radius / 10 * scale));
        ctx.rect(x - side / 2, y - side / 2, side, side);
      } else ctx.arc(x, y, dot, 0, Math.PI * 2);
      ctx.lineWidth = 1.55;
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
    ctx.strokeStyle = '#061123';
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
    optic.fillStyle = '#070f1d';
    optic.fillRect(0, 0, 300, 300);
    optic.save();
    optic.translate(150, 150);
    optic.scale(2.6, 2.6 * .6);
    optic.rotate(Math.PI / 4);
    optic.drawImage(canvas, -focus.x, -focus.y, width, height);
    optic.restore();
    optic.strokeStyle = '#ffffffee';
    optic.lineWidth = 2;
    optic.beginPath();
    optic.translate(150, 150);
    for (let i = 0; i < 4; i++) {
      optic.moveTo(0, 25);
      optic.lineTo(0, 37);
      optic.rotate(Math.PI / 2);
    }
    optic.stroke();
  }
  canvas.addEventListener('pointermove', e => {
    if (!map || !lens.offsetWidth || e.pointerType !== 'mouse') return;
    focus = position(e);
    if (!pending) pending = requestAnimationFrame(() => {
      pending = 0;
      drawLens();
      if (focus) lens.classList.add('reading');
    });
  });
  canvas.addEventListener('pointerleave', () => {
    focus = null;
    lens.classList.remove('reading');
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
    home,
    name: () => map?.name ?? '',
  };
}

const clamp = v => Math.max(0, Math.min(255, Math.round(v)));
