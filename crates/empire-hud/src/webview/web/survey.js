// Plates are oriented in tile space. Only the final composition is pitched
// by CSS; all cartographic layers share the inverse in minimap.position().
const byte = v => Math.max(0, Math.min(255, Math.round(v)));
const pack = (r, g, b, alpha) => (alpha << 24) | (byte(b) << 16) | (byte(g) << 8) | byte(r);

// Edge midpoints of a square of four tile centres, clockwise from north.
// A shore supersedes a height contour. Saddles produce two disjoint arcs.
const EDGES = [[1, .5], [1.5, 1], [1, 1.5], [.5, 1]];
const ISOLINES = [
  [], [3, 0], [0, 1], [3, 1], [1, 2], [3, 0, 1, 2], [0, 2], [3, 2],
  [2, 3], [2, 0], [0, 1, 2, 3], [2, 1], [1, 3], [1, 0], [0, 3], [],
];
function contours(w, h, water, levels) {
  const result = [];
  for (let y = 0; y + 1 < h; y++) for (let x = 0; x + 1 < w; x++) {
    const i = y * w + x;
    const coast = water[i] | water[i + 1] << 1 | water[i + w + 1] << 2 | water[i + w] << 3;
    if (coast === 15) continue;
    let code = coast;
    if (!coast) {
      const a = levels[i], b = levels[i + 1], c = levels[i + w + 1], d = levels[i + w];
      const low = Math.min(a, b, c, d);
      if (low === Math.max(a, b, c, d)) continue;
      code = (a > low) | (b > low) << 1 | (c > low) << 2 | (d > low) << 3;
    }
    result.push({ i, x, y, coast, edges: ISOLINES[code] });
  }
  return result;
}

// Interrupted graticule: registration crosses instead of a full grid. The
// longer witness marks transfer the quarter divisions to the four margins.
function register(ctx, width, height, ink) {
  const ticks = new Path2D(), grid = new Path2D(), corners = new Path2D();
  for (let i = 1; i < 16; i++) {
    const x = width * i / 16, y = height * i / 16;
    const length = i % 4 === 0 ? 8 : i % 2 === 0 ? 5 : 3;
    ticks.moveTo(x, 0); ticks.lineTo(x, length);
    ticks.moveTo(x, height); ticks.lineTo(x, height - length);
    ticks.moveTo(0, y); ticks.lineTo(length, y);
    ticks.moveTo(width, y); ticks.lineTo(width - length, y);
  }
  for (const x of [2, width - 2]) for (const y of [2, height - 2]) {
    corners.moveTo(x + (x === 2 ? 14 : -14), y); corners.lineTo(x, y);
    corners.lineTo(x, y + (y === 2 ? 14 : -14));
  }
  for (let i = 1; i < 4; i++) for (let j = 1; j < 4; j++) {
    const x = width * i / 4, y = height * j / 4;
    const arm = i === 2 && j === 2 ? 4.3 : 2.9;
    grid.moveTo(x - arm, y); grid.lineTo(x + arm, y);
    grid.moveTo(x, y - arm); grid.lineTo(x, y + arm);
  }
  rule(ctx, grid, 2.3, ink('ink', .35));
  rule(ctx, grid, 1, ink('map-umber', .54));
  rule(ctx, ticks, 2.4, ink('ink', .62));
  rule(ctx, ticks, 1.15, ink('map-umber', .83));
  rule(ctx, corners, 3.8, ink('map-umber', .9));
  rule(ctx, corners, 1.9, ink('ink'));
}
function rule(ctx, path, width, ink) {
  ctx.strokeStyle = ink;
  ctx.lineWidth = width;
  ctx.stroke(path);
}

// Regional title is not terrain. Precompute the turns, but never stroke them
// until all four tiles AND their flags are present in the viewer's knowledge.
function frontiers(w, h, areas) {
  const lines = [];
  if (!areas) return lines;
  for (let y = 0; y + 1 < h; y++) for (let x = 0; x + 1 < w; x++) {
    const i = y * w + x;
    const a = areas[i], b = areas[i + 1], c = areas[i + w + 1], d = areas[i + w];
    if (a === b && b === c && c === d) continue;
    const cuts = [];
    if (a !== b) cuts.push(EDGES[0]);
    if (b !== c) cuts.push(EDGES[1]);
    if (c !== d) cuts.push(EDGES[2]);
    if (d !== a) cuts.push(EDGES[3]);
    lines.push({ i, x, y, cuts });
  }
  return lines;
}

// Resolve the desktop palette once, never on a chart update or pointer move.
export function surveyInk(canvas) {
  const style = getComputedStyle(canvas);
  const channels = {};
  for (const role of ['night', 'ink', 'brass', 'gold', 'cool', 'alert', 'danger', 'map-umber', 'map-unseen']) {
    channels[role] = style.getPropertyValue(`--${role}-rgb`).trim();
  }
  const ramp = name => Array.from({ length: 8 }, (_, i) =>
    style.getPropertyValue(`--${name}-${i}-rgb`).trim().split(/\s+/).map(Number));
  return {
    team: ramp('team'),
    atlas: {
      pigments: ramp('map-ground'),
      umber: channels['map-umber'].split(/\s+/).map(Number),
      unseen: channels['map-unseen'].split(/\s+/).map(Number),
    },
    paint: key => style.getPropertyValue('--map-' + key).trim(),
    ink: (role, opacity = 1) => `rgb(${channels[role]} / ${opacity})`,
  };
}

// The ground plate has no access to seat colours, even in occupied areas.
export function createSurvey({ w, h, terrain, elevation, regions, regionIds }, ink, atlas) {
  const { pigments, umber, unseen } = atlas;
  const ground = document.createElement('canvas').getContext('2d');
  const plate = document.createElement('canvas').getContext('2d');
  ground.canvas.width = w;
  ground.canvas.height = h;
  const image = ground.createImageData(w, h);
  const pixels = new Uint32Array(image.data.buffer);
  const n = w * h;
  const blank = new Uint32Array(n), seen = new Uint32Array(n), lit = new Uint32Array(n);
  const water = new Uint8Array(n), levels = new Uint8Array(n), known = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    // A dry, non-repeating fleck, independent of the map contents in fog.
    const fleck = Math.imul(i + 1, 2654435761);
    const grain = ((fleck ^ (fleck >>> 17)) & 63) * .1 - 3.15;
    blank[i] = pack(unseen[0] + grain, unseen[1] + grain, unseen[2] + grain, 236);
    const kind = Number(terrain[i]), z = parseInt(elevation[i], 36);
    water[i] = kind >= 6;
    levels[i] = Math.floor(z / 2);
    const [r, g, b] = pigments[kind];
    const relief = grain + (water[i] ? 0 : Math.min(20, z * 3.6) - 6);
    lit[i] = pack(r + relief, g + relief, b + relief, 241);
    // A remembered district stays recognisable but loses the ivory highlights.
    seen[i] = pack((r + relief) * .64 + umber[0] * .36, (g + relief) * .64 + umber[1] * .36,
      (b + relief) * .64 + umber[2] * .36, 233);
  }
  const features = contours(w, h, water, levels);
  const areas = regions && Uint8Array.from(regions, c => c === '.' ? 255 : parseInt(c, 36));
  const lines = frontiers(w, h, areas);
  const flags = new Int32Array(regionIds?.length ?? 0).fill(-1);
  const reported = new Uint8Array(flags.length);
  let bakedScale = 0, fog = '';

  // A flag's discovery allows its boundaries to be engraved. A change of
  // hands is shown solely by the flag and does not repaint the ground.
  function setRegions(next) {
    if (!areas) return;
    let changed = false;
    for (let i = 0; i < flags.length; i++) {
      const g = next.find(row => row.id === regionIds[i]);
      const tile = g ? g.captureTile.y * w + g.captureTile.x : -1;
      if (tile === flags[i]) continue;
      flags[i] = tile;
      changed = true;
    }
    if (changed) reveal(fog);
    return changed;
  }
  function reveal(nextFog, runs) {
    fog = nextFog;
    for (let i = 0; i < flags.length; i++) {
      const state = fog[flags[i]];
      const knownFlag = Number(state === '1' || state === '2');
      // First sight or loss of a flag affects its entire border, including
      // tiles outside the fog patch. Recompute the whole plate in that case.
      if (knownFlag !== reported[i]) runs = null;
      reported[i] = knownFlag;
    }
    if (!runs?.length) {
      shade(0, n);
      ground.putImageData(image, 0, 0);
      return;
    }
    for (const [start, digits] of runs) shade(start, start + digits.length);
    const top = Math.floor(runs[0][0] / w), [last, tail] = runs[runs.length - 1];
    ground.putImageData(image, 0, 0, 0, top, w, Math.ceil((last + tail.length) / w) - top);
  }
  function shade(start, end) {
    for (let i = start; i < end; i++) {
      const state = fog[i];
      const explored = state === '1' || state === '2';
      pixels[i] = state === '2' ? lit[i] : explored ? seen[i] : blank[i];
      // 1 permits relief. 2 additionally permits known political boundaries.
      const detail = explored && areas && reported[areas[i]] ? 2 : Number(explored);
      if (known[i] !== detail) {
        known[i] = detail;
        bakedScale = 0;
      }
    }
  }
  // Only new exploration or a resize can change this plate. Require every
  // contributing sample to be known: clipping a complete map afterwards
  // would leak slopes or water just beyond the exploration frontier.
  function bake(scale) {
    bakedScale = scale;
    const width = w * scale, height = h * scale;
    plate.canvas.width = Math.ceil(width * 2);
    plate.canvas.height = Math.ceil(height * 2);
    plate.scale(plate.canvas.width / width, plate.canvas.height / height);
    const contours = new Path2D(), shores = new Path2D();
    for (const { i, x, y, coast, edges } of features) {
      if (!known[i] || !known[i + 1] || !known[i + w] || !known[i + w + 1]) continue;
      const path = coast ? shores : contours;
      for (let j = 0; j < edges.length; j += 2) {
        const [ax, ay] = EDGES[edges[j]], [bx, by] = EDGES[edges[j + 1]];
        path.moveTo((x + ax) * scale, (y + ay) * scale);
        path.lineTo((x + bx) * scale, (y + by) * scale);
      }
    }
    const borders = new Path2D();
    for (const { i, x, y, cuts } of lines) {
      if (known[i] !== 2 || known[i + 1] !== 2 || known[i + w] !== 2 || known[i + w + 1] !== 2) continue;
      if (cuts.length === 2) {
        borders.moveTo((x + cuts[0][0]) * scale, (y + cuts[0][1]) * scale);
        borders.lineTo((x + cuts[1][0]) * scale, (y + cuts[1][1]) * scale);
      } else for (const [dx, dy] of cuts) {
        borders.moveTo((x + 1) * scale, (y + 1) * scale);
        borders.lineTo((x + dx) * scale, (y + dy) * scale);
      }
    }
    plate.lineCap = 'round';
    rule(plate, contours, .94, ink('map-umber', .39));
    rule(plate, borders, 2.1, ink('ink', .47));
    rule(plate, borders, 1, ink('map-umber', .76));
    rule(plate, shores, 1.55, ink('ink', .86));
    register(plate, width, height, ink);
  }
  return {
    reveal,
    setRegions,
    draw(ctx, scale) {
      if (scale !== bakedScale) bake(scale);
      ctx.drawImage(ground.canvas, 0, 0, w * scale, h * scale);
      ctx.drawImage(plate.canvas, 0, 0, w * scale, h * scale);
    },
  };
}
