// Plates are oriented in tile space. Only the final composition is pitched
// by CSS; all cartographic layers share the inverse in minimap.position().
const PIGMENTS = [ // chart.rs TERRAIN
  [156, 159, 151], [168, 171, 158], [177, 163, 144], [207, 192, 162],
  [136, 137, 138], [222, 228, 229], [86, 126, 141], [49, 85, 105],
];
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
function register(ctx, width, height) {
  const ticks = new Path2D(), grid = new Path2D(), corners = new Path2D();
  for (let i = 1; i < 16; i++) {
    const x = width * i / 16, y = height * i / 16;
    const length = i % 4 === 0 ? 7.5 : i % 2 === 0 ? 4.5 : 2.5;
    ticks.moveTo(x, 0); ticks.lineTo(x, length);
    ticks.moveTo(x, height); ticks.lineTo(x, height - length);
    ticks.moveTo(0, y); ticks.lineTo(length, y);
    ticks.moveTo(width, y); ticks.lineTo(width - length, y);
  }
  for (const x of [2, width - 2]) for (const y of [2, height - 2]) {
    corners.moveTo(x + (x === 2 ? 10 : -10), y); corners.lineTo(x, y);
    corners.lineTo(x, y + (y === 2 ? 10 : -10));
  }
  for (let i = 1; i < 4; i++) for (let j = 1; j < 4; j++) {
    const x = width * i / 4, y = height * j / 4;
    const arm = i === 2 && j === 2 ? 4.3 : 2.9;
    grid.moveTo(x - arm, y); grid.lineTo(x + arm, y);
    grid.moveTo(x, y - arm); grid.lineTo(x, y + arm);
  }
  rule(ctx, grid, 2.5, '#0f111535');
  rule(ctx, grid, 1.35, '#faf9f599');
  rule(ctx, ticks, 2.4, '#0f11154d');
  rule(ctx, ticks, 1.35, '#faf9f5c0');
  rule(ctx, corners, 3.1, '#0f111580');
  rule(ctx, corners, 2.1, '#faf9f5ef');
}
function rule(ctx, path, width, ink) {
  ctx.strokeStyle = ink;
  ctx.lineWidth = width;
  ctx.stroke(path);
}

export function createSurvey({ w, h, terrain, elevation }) {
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
    const x = i % w, y = (i - x) / w;
    const grain = ((x * 13 + y * 7 + x * y * 3) % 9) * .5 - 2;
    // The blank sheet has no knowledge of any terrain, not even its height.
    blank[i] = pack(38 + grain, 40 + grain, 43 + grain, 168);
    const kind = Number(terrain[i]), z = parseInt(elevation[i], 36);
    water[i] = kind >= 6;
    levels[i] = Math.floor(z / 2);
    const [r, g, b] = PIGMENTS[kind];
    const relief = grain + (water[i] ? 0 : Math.min(22, z * 4) - 8);
    lit[i] = pack(r + relief, g + relief, b + relief, 215);
    seen[i] = pack((r + relief) * .58 + 12, (g + relief) * .58 + 15, (b + relief) * .58 + 20, 204);
  }
  const features = contours(w, h, water, levels);
  let bakedScale = 0;
  function reveal(fog) {
    for (let i = 0; i < n; i++) {
      const state = fog[i];
      const explored = Number(state === '1' || state === '2');
      pixels[i] = state === '2' ? lit[i] : explored ? seen[i] : blank[i];
      if (known[i] !== explored) {
        known[i] = explored;
        bakedScale = 0;
      }
    }
    ground.putImageData(image, 0, 0);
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
    plate.lineCap = 'round';
    rule(plate, contours, 1, '#29292559');
    rule(plate, shores, 1.65, '#eef4f1b8');
    register(plate, width, height);
  }
  return {
    reveal,
    draw(ctx, scale) {
      if (scale !== bakedScale) bake(scale);
      ctx.drawImage(ground.canvas, 0, 0, w * scale, h * scale);
      ctx.drawImage(plate.canvas, 0, 0, w * scale, h * scale);
    },
  };
}
