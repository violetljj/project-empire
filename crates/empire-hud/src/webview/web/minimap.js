// The desktop minimap: the browser client's atlas (render/minimap.ts, minimap-ink.ts,
// minimap-cartography.ts), condensed to what the desktop feed carries (hud/webview/chart.rs).
// A square chart, tile x to the right and tile y down; survey.css turns it into the field's diamond.
//
// In: {type:'map', w, h, terrain, elevation, models, name, regions?, regionIds?} once, then {type:'chart',
// marks, view, fog?, neutral?, memory?}; setRegions(state.regions) with owners and capture progress. Out: {type:'jump', x, y} in tiles; a right click sends {type:'order', x, y, queue}
// (queue with Shift) to move the selection there, and rings the spot.

import { createCompass } from './field-compass.js';
import { createSurvey, surveyInk } from './survey.js';
import { createSiteGuide } from './map-sites.js';
import { createRoutes, ownerShape } from './map-routes.js';
import { beaconPoint, drawBeacon } from './network-beacons.js';
import { caravanTrace, plotCaravan, plotTrack } from './path-vista.js';

const keep = new Path2D('M-5 -4h2v2h2v-3h2v3h2v-2h2v4l-1 1v3h-3v-3h-2v3h-3v-3l-1-1Z');
const alarm = new Path2D('M-5 -6L-10 0L-5 6M5 -6L10 0L5 6');
// At chart scale keep the forked silhouette, not two illegible blades.
const battleFlag = new Path2D('M0 -4V-15M0 -14H10L7 -11L10 -8H0Z');

// The native chart sends either a complete layer or one replacement of
// consecutive scalars. Slice, rather than spreading thousands of arguments.
function layer(message, name, previous) {
  const splice = message.splice?.[name];
  if (!splice) return message[name] ?? previous;
  const [start, drop, insert] = splice;
  return previous.slice(0, start).concat(insert, previous.slice(start + drop));
}

function patchFog(previous, runs) {
  let result = '', from = 0;
  for (const [start, digits] of runs) {
    result += previous.slice(from, start) + digits;
    from = start + digits.length;
  }
  return result + previous.slice(from);
}

export function createMinimap(canvas, send, onLayout = () => {}) {
  const ctx = canvas.getContext('2d');
  // Keep terrain, trees and last sightings on one native-resolution plate.
  // Bake against the actual ground, never a transparent sprite: overlapping
  // half-opacity marks must be composited in the same order and precision.
  const base = document.createElement('canvas').getContext('2d');
  let dirty = true, overlayDirty = true, shown = true;
  let lastDirty = false, baseReady = false;
  const { ink, team, atlas, paint } = surveyInk(canvas);
  const colours = team.map(rgb => `rgb(${rgb.join(' ')})`);
  const madder = paint('berry');
  const resources = {
    gold_mine: [paint('gold'), 2.7], stone_mine: [paint('stone'), 2.5], berry_bush: [madder, 1.7],
    relic: [paint('relic'), 2.5], sheep: [paint('sheep'), 1.4], deer: [paint('deer'), 1.4],
  };
  const neutralMark = [paint('neutral'), 1.25];
  const outline = ink('map-umber', .94);
  const compass = createCompass(canvas, draw, ink);
  const sites = createSiteGuide(canvas, ink);
  const routes = createRoutes(canvas, send, onLayout, ink, draw);
  let trader;
  let contrast = false, routeKey = '', active = true;
  let fog = '';
  let map = null, survey = null;
  let marks = [], neutral = [], memory = [], view = null, playerId = 0;
  let width = 1, height = 1, scale = 1, offsetX = 0, offsetY = 0;
  let regions = [], assaults = [], nextFront = 0;
  const pings = [];   // right-click orders still ringing

  function resize() {
    // Retain the last projection while a reference sheet hides the dock.
    shown = !!canvas.clientWidth && !!canvas.clientHeight;
    if (!shown) return;
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    // Supersample the tiny projected marks even at 100% desktop scaling.
    const dpr = 2;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    base.canvas.width = canvas.width;
    base.canvas.height = canvas.height;
    dirty = true;
    if (map) {
      scale = Math.min(width / map.w, height / map.h);
      offsetX = (width - map.w * scale) / 2;
      offsetY = (height - map.h * scale) / 2;
    }
    draw();
  }
  new ResizeObserver(resize).observe(canvas);

  function chartSpace(target) {
    target.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    target.translate(offsetX, offsetY);
    target.save();
    target.beginPath();
    target.rect(0, 0, map.w * scale, map.h * scale);
    target.clip();
    target.imageSmoothingEnabled = true;
    target.imageSmoothingQuality = 'high';
  }

  function draw() {
    // A hidden chart still consumes every delta. ResizeObserver paints the
    // complete current projection before the dock becomes visible again.
    if (!shown) return;
    // drawView leaves a bevel join and square cap for subsequent marks.
    // Preserve that initial style change after a resize, even on a heartbeat.
    overlayDirty = !!view && ctx.lineJoin !== 'bevel';
    ctx.resetTransform();
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!map) return;
    if (dirty && lastDirty) {
      // During discovery the ground may change every sample. Draw straight
      // into the chart instead of forcing a second canvas to raster and copy.
      chartSpace(ctx);
      survey.draw(ctx, scale);
      drawNeutral(ctx);
      drawMemory(ctx);
      baseReady = false;
    } else {
      // Keep the plate on isolated changes; rebuild after a burst only
      // once there is an overlay-only draw that can reuse the same ground.
      if (dirty || !baseReady) {
        base.resetTransform();
        base.clearRect(0, 0, canvas.width, canvas.height);
        chartSpace(base);
        survey.draw(base, scale);
        drawNeutral(base);
        drawMemory(base);
        base.restore();
        baseReady = true;
      }
      ctx.drawImage(base.canvas, 0, 0);
      chartSpace(ctx);
    }
    lastDirty = dirty;
    dirty = false;
    if (focus) sites.plot(ctx, regions, scale, fog, map.w);
    plotTrack(ctx, ink, trader, scale, map, fog);
    drawSeats();
    drawCaptures();
    routes.sync(map, fog, regions, playerId, home());
    routes.plot(ctx, scale);
    plotCaravan(ctx, ink, trader, scale, map, fog);
    compass.plot(ctx, scale);
    ctx.restore();
    if (view) drawView();
    // The same dated, player-visible notices as the Tab jump. Open
    // brackets leave the actual dots visible, even over a friendly town.
    for (let i = 0; i < assaults.length; i++) {
      const point = assaults[i];
      ctx.save();
      ctx.translate(point.x * scale, point.y * scale);
      ctx.rotate(-Math.PI / 4);
      ctx.scale(1, 5 / 3);
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.strokeStyle = ink('night');
      ctx.lineWidth = 4.5;
      ctx.stroke(alarm);
      ctx.strokeStyle = ink(i === nextFront ? 'danger' : 'alert');
      ctx.lineWidth = 2;
      ctx.stroke(alarm);
      ctx.restore();
    }
    if (pings.length) drawPings();
    if (focus) drawLens();
  }

  // Ring = current holder, contrasting centre = title still held by another
  // seat. Faded rings are last sightings. Never resurrect old progress arcs.
  function drawCaptures() {
    for (const g of regions) {
      const { x, y } = g.captureTile;
      const state = fog[y * map.w + x];
      if (state !== '1' && state !== '2') continue;
      const holder = g.controllerPlayerId ?? g.ownerPlayerId;
      const split = holder != null && g.ownerPlayerId != null && holder !== g.ownerPlayerId;
      ctx.save();
      ctx.translate((x + .5) * scale, (y + .5) * scale);
      ctx.rotate(-Math.PI / 4);
      ctx.scale(1, 5 / 3);
      ctx.globalAlpha = state === '2' ? 1 : .67;
      if (state === '1') ctx.setLineDash([2.8,1.5]);
      ownerShape(ctx, contrast ? holder : 0, (split ? 4.35 : 3.35) + (contrast ? 1 : 0));
      ctx.lineWidth = 3.3;
      ctx.strokeStyle = outline;
      ctx.stroke();
      ctx.fillStyle = ink('map-umber', .87);
      ctx.fill();
      ctx.lineWidth = 1.65;
      ctx.strokeStyle = holder == null ? ink('ink', .82) : colours[holder % colours.length];
      ctx.stroke();
      ctx.setLineDash([]);
      if (split) {
        ownerShape(ctx, contrast ? g.ownerPlayerId : 0, contrast ? 2.6 : 2.25);
        ctx.fillStyle = colours[g.ownerPlayerId % colours.length];
        ctx.fill();
      }
      if (state === '2' && holder === playerId && g.capture?.tradeGuarded === false) {
        // An unguarded trade flag is a broken bar, not another red dot.
        ctx.beginPath();
        ctx.moveTo(-5,7); ctx.lineTo(-1.5,7);
        ctx.moveTo(1.5,7); ctx.lineTo(5,7);
        ctx.lineWidth=3.6; ctx.strokeStyle=outline; ctx.stroke();
        ctx.lineWidth=1.5; ctx.strokeStyle=ink('alert'); ctx.stroke();
      }
      const p = g.capture?.progressPermille;
      if (state === '2' && g.capture?.contested) {
        // A standoff can begin at zero and freeze old progress. Preserve
        // the holder's seal below it; no live flag on a remembered tile.
        ctx.lineJoin = 'round';
        ctx.strokeStyle = outline;
        ctx.lineWidth = 3.2;
        ctx.stroke(battleFlag);
        ctx.fillStyle = madder;
        ctx.fill(battleFlag);
        ctx.strokeStyle = ink('gold');
        ctx.lineWidth = 1.1;
        ctx.stroke(battleFlag);
      } else if (state === '2' && p > 0) {
        ctx.beginPath();
        ctx.arc(0, 0, 7.5, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * p / 1000);
        ctx.lineWidth = 3.6;
        ctx.strokeStyle = outline;
        ctx.stroke();
        ctx.lineWidth = 2;
        ctx.strokeStyle = g.capture.playerId == null
          ? ink('gold') : colours[g.capture.playerId % colours.length];
        ctx.stroke();
      }
      ctx.restore();
    }
  }

  // Resources and wildlife (minimap-ink.ts chartNeutralInk): small squares in their own inks.
  function drawNeutral(ctx) {
    for (let i = 0; i < neutral.length; i += 5) {
      const [ink, size] = resources[map.models[neutral[i + 4]]] ?? neutralMark;
      ctx.fillStyle = ink;
      ctx.fillRect(neutral[i] / 10 * scale - size / 2, neutral[i + 1] / 10 * scale - size / 2, size, size);
    }
  }
  // Sites last seen in fog: their owner's ink, faded.
  function drawMemory(ctx) {
    ctx.globalAlpha = .5;
    for (let i = 0; i < memory.length; i += 4) {
      const owner = memory[i + 2];
      const [ink, size] = owner < 0 ? resources[map.models[memory[i + 3]]] ?? neutralMark : [colours[owner % colours.length], 3.4];
      const x = memory[i] / 10 * scale, y = memory[i+1] / 10 * scale;
      if (owner < 0) {
        ctx.fillStyle = ink;
        ctx.fillRect(x - size / 2, y - size / 2, size, size);
      } else {
        // Only remembered buildings have a hollow diamond. Never draw the
        // same solid shape used for a building currently in sight.
        ctx.strokeStyle = ink;
        ctx.lineWidth = contrast ? 1.8 : 1.2;
        ctx.strokeRect(x - size / 2, y - size / 2, size, size);
      }
    }
    ctx.globalAlpha = 1;
  }
  // Buildings, moving units and the home keep have distinct silhouettes.
  function drawSeats() {
    const dot = Math.min(1.55, Math.max(1.3, scale * .72));
    for (let i = 0; i < marks.length; i += 5) {
      const x = marks[i] / 10 * scale, y = marks[i + 1] / 10 * scale, owner = marks[i + 2];
      const radius = marks[i + 3];
      if (contrast) {
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(-Math.PI/4);
        ctx.scale(1,5/3);
        ownerShape(ctx,owner,radius >= 8 ? 3.6 : 2.5);
        ctx.fillStyle = colours[owner % colours.length] ?? ink('ink');
        ctx.fill();
        ctx.lineWidth = 2.5; ctx.strokeStyle = outline; ctx.stroke();
        ctx.lineWidth = .9; ctx.strokeStyle = ink('ink'); ctx.stroke();
        if (radius >= 8) { ctx.fillStyle=outline; ctx.fillRect(-1,-.5,2,2); }
        ctx.restore();
        continue;
      }
      ctx.beginPath();
      if (radius >= 8) {
        const side = Math.max(2.8, Math.min(5.8, radius / 10 * scale));
        ctx.rect(x - side / 2, y - side / 2, side, side);
      } else {
        // Counter the desktop pitch along the projected vertical. A moving
        // unit stays round, in contrast to the diamond of a static building.
        ctx.ellipse(x, y, dot * 5 / 3, dot, Math.PI / 4, 0, Math.PI * 2);
      }
      ctx.lineWidth = 1.8;
      ctx.strokeStyle = outline;
      ctx.stroke();
      ctx.fillStyle = colours[owner % colours.length] ?? ink('ink');
      ctx.fill();
    }
    const site = home();
    if (!site) return;
    // Undo the field's pitch for the white keep, not for the coordinate it marks.
    ctx.save();
    ctx.translate(site[0] * scale, site[1] * scale);
    ctx.rotate(-Math.PI / 4);
    ctx.scale(1, 5 / 3);
    ctx.lineWidth = 2.6;
    ctx.lineJoin = 'round';
    ctx.strokeStyle = outline;
    ctx.stroke(keep);
    ctx.fillStyle = ink('ink');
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
    ctx.fillStyle = ink('ink', .09);
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = ink('map-umber', .85);
    ctx.stroke();
    ctx.lineWidth = 1.1;
    ctx.strokeStyle = ink('ink', .8);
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
    ctx.strokeStyle = ink('map-umber', .86);
    ctx.stroke();
    ctx.lineWidth = 1.7;
    ctx.strokeStyle = ink('ink');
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
    optic.fillStyle = ink('map-unseen', .88);
    optic.fillRect(0, 0, 300, 300);
    optic.save();
    optic.translate(150, 150);
    optic.scale(2.6, 2.6 * .6);
    optic.rotate(Math.PI / 4);
    optic.drawImage(canvas, -focus.x, -focus.y, width, height);
    sites.read(optic, focus.x - offsetX, focus.y - offsetY, playerId);
    optic.restore();
    optic.strokeStyle = ink('ink', .95);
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
    optic.strokeStyle = ink('gold', .83);
    optic.stroke();
  }
  canvas.addEventListener('pointermove', e => {
    if (!active || !map || !lens.offsetWidth || e.pointerType !== 'mouse') return;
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
  function leaveChart() {
    if (!focus) return;
    focus = null;
    sites.clear();
    lens.classList.remove('reading');
    draw();
  }
  canvas.addEventListener('pointerleave', leaveChart);

  // Invert the projection in viewport coordinates. CSS zoom and OS scale
  // affect the rectangle and the pointer equally, including captured drags.
  function position(e) {
    const rect = canvas.getBoundingClientRect();
    const u = (e.clientX - rect.left) / rect.width;
    const v = (e.clientY - rect.top) / rect.height;
    return { x: (v + u - .5) * width, y: (v - u + .5) * height };
  }
  function tile(e) {
    const point = position(e);
    return {
      x: Math.max(0, Math.min(map.w - .001, (point.x - offsetX) / scale)),
      y: Math.max(0, Math.min(map.h - .001, (point.y - offsetY) / scale)),
    };
  }
  let dragging = null;
  const jump = e => { if (map) send({ type: 'jump', pan: true, ...tile(e) }); };
  canvas.addEventListener('pointerdown', e => {
    if (!active || e.button !== 0 || dragging !== null) return;
    dragging = e.pointerId;
    canvas.setPointerCapture(e.pointerId);
    jump(e);
  });
  canvas.addEventListener('pointermove', e => {
    if (dragging !== e.pointerId) return;
    if (active && (e.buttons & 1)) jump(e);
    else release();
  });
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  canvas.addEventListener('pointerdown', e => {
    if (!active || e.button !== 2 || !map) return;
    const { x, y } = tile(e);
    send({ type: 'order', x, y, queue: e.shiftKey });
    pings.push({ x, y, at: performance.now() });
    if (pings.length === 1) requestAnimationFrame(ring);
  });
  // The order's ring (minimap.ts order ping): two widening circles fading over .7 s.
  const PING_MS = 700;
  function beacon(marker) {
    const point = beaconPoint(marker, map);
    if (!point) return;
    pings.push(point);
    if (pings.length === 1) requestAnimationFrame(ring);
  }
  function ring(now) {
    for (let i = pings.length - 1; i >= 0; --i) {
      if (now - pings[i].at > (pings[i].life ?? PING_MS)) pings.splice(i, 1);
    }
    draw();
    if (pings.length) requestAnimationFrame(ring);
  }
  function drawPings() {
    const now = performance.now();
    for (const p of pings) {
      const t = Math.min(1, (now - p.at) / (p.life ?? PING_MS));
      if (p.kind) { drawBeacon(ctx, p, scale, ink, t); continue; }
      for (const lag of [0, .28]) {
        const k = Math.max(0, t - lag) / (1 - lag);
        if (k <= 0) continue;
        ctx.beginPath();
        ctx.arc(p.x * scale, p.y * scale, 2 + k * 9, 0, Math.PI * 2);
        ctx.lineWidth = 1.4;
        ctx.strokeStyle = ink('ink', (1 - k) * .95);
        ctx.stroke();
      }
    }
  }
  canvas.addEventListener('lostpointercapture', e => { if (dragging === e.pointerId) dragging = null; });
  function release() {
    if (dragging !== null && canvas.hasPointerCapture(dragging)) canvas.releasePointerCapture(dragging);
    dragging = null;
    leaveChart();
  }
  window.addEventListener('blur', release);
  canvas.addEventListener('pointercancel', release);

  function reset() {
    map = null;
    survey = null;
    routeKey = '';
    view = null;
    fog = '';
    neutral = []; marks = []; memory = []; regions = [];
    pings.length = 0;
    assaults = [];
    release();
    compass.reset();
    routes.reset();
    trader = undefined;
    dirty = true;
    draw();
  }

  function home() {
    const tc = map?.models.indexOf('town_center') ?? -1;
    if (tc === -1) return null;
    for (let i = 0; i < marks.length; i += 5) {
      if (marks[i + 2] === playerId && marks[i + 4] === tc) return [marks[i] / 10, marks[i + 1] / 10];
    }
    return null;
  }

  return {
    reset,
    beacon,
    markFronts(fronts, focus) {
      assaults = fronts;
      nextFront = focus;
      if (map) draw();
    },
    dismiss: routes.dismiss,
    route({ march, bridges, appActive = true }) {
      // Top-level activation can change without a DOM blur. A stale press
      // must not restart a drag or draw an unactionable right-click ring.
      if (active !== appActive) {
        active = appActive;
        if (!active) {
          release();
          routes.dismiss();
        }
      }
      const next = JSON.stringify([march,bridges]);
      if (routeKey === next) return;
      routeKey = next;
      if (map) draw();
    },
    contrast(high) {
      if (contrast === high) return;
      contrast = high;
      dirty = true;
      draw();
    },
    receive(message) {
      if (message.type === 'map') {
        if (map) reset();
        map = message;
        marks = [];
        neutral = [];
        memory = [];
        view = null;
        fog = '';
        survey = createSurvey(message, ink, atlas);
        dirty = true;
        survey.reveal(fog);
        survey.setRegions(regions);
        resize();
        return;
      }
      if (!map) return;
      // A status heartbeat may contain only the already painted camera.
      // Don't dirty a large transparent window for a no-op canvas update.
      const footprint = message.view ?? null;
      const moved = footprint == null ? view != null : footprint.some((v, i) => v !== view?.[i]);
      const next = layer(message, 'marks', marks);
      const changed = compass.casualties(message.fallen, playerId) || next !== marks || moved || overlayDirty || focus || pings.length;
      marks = next;
      view = footprint;
      if (message.neutral || message.memory || message.splice?.neutral || message.splice?.memory) dirty = true;
      neutral = layer(message, 'neutral', neutral);
      memory = layer(message, 'memory', memory);
      if (message.fog != null || message.fogRuns) {
        fog = message.fog ?? patchFog(fog, message.fogRuns);
        dirty = true;
        survey.reveal(fog, message.fog == null && message.fogRuns);
      }
      if (dirty || changed) draw();
    },
    setPlayer(id) {
      if (playerId !== id) { compass.reset(); assaults = []; trader = undefined; overlayDirty = true; }
      playerId = id;
    },
    sectors: compass.sectors,
    survey: () => map && ({ w: map.w, h: map.h, regionIds: map.regionIds }),
    setRegions(next, state) {
      // Compare only inputs read by drawCaptures. The site lens receives
      // the complete current rows regardless of changes in this key.
      const pins = (next ?? []).filter(g => g.captureTile);
      if (pins.length !== regions.length || pins.some((p, i) => {
        const old = regions[i];
        return p.captureTile.x !== old.captureTile.x || p.captureTile.y !== old.captureTile.y
          || p.ownerPlayerId !== old.ownerPlayerId || p.controllerPlayerId !== old.controllerPlayerId
          || p.capture?.progressPermille !== old.capture?.progressPermille
          || p.capture?.contested !== old.capture?.contested || p.capture?.playerId !== old.capture?.playerId
          || p.capture?.tradeGuarded !== old.capture?.tradeGuarded;
      })) overlayDirty = true;
      if (compass.sync(map, regions, pins, state)) overlayDirty = true;
      const cart = caravanTrace(trader, state);
      if (cart?.trail !== trader?.trail || cart?.receipt !== trader?.receipt ||
          cart?.x !== trader?.x || cart?.y !== trader?.y) overlayDirty = true;
      trader = cart;
      regions = pins;
      if (survey?.setRegions(regions)) dirty = true;
      if (map && (dirty || overlayDirty)) draw();
    },
    // The local town centre's tile position, for the back-home button.
    home,
    name: () => map?.name ?? '',
  };
}
