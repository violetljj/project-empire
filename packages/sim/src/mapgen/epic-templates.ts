import type { TerrainType } from '@empire/contracts';
import { sinDegMilli, type SeededRng } from '@empire/math';
import type { RmsBoard } from './board.js';
import { noiseField } from './noise.js';

// Integer design coordinates: the map centre is (0,0), the four edges are ±128.
// A noise field softens contour edges; valleys, summits and crossings keep their shape across scales.
function coordinates(length: number): Int16Array {
  return Int16Array.from({ length }, (_, i) => Math.trunc((2 * i + 1 - length) * 128 / length));
}

function wave(position: number, period: number, amplitude: number): number {
  return Math.trunc(sinDegMilli(Math.trunc(position * 360 / period)) * amplitude / 1000);
}

/** Paint paired channels in the safe strip between the two populated banks. */
function twinRivers(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts, terrain, elevation } = board.map;
  const vertical = height >= width;
  const length = Math.max(width, height), span = Math.min(width, height);
  const towns = playerStarts.map(s => vertical ? s.tileX : s.tileY);
  const left = Math.max(1, ...towns.filter(v => v * 2 < span).map(v => v + 7));
  const right = Math.min(span - 2, ...towns.filter(v => v * 2 >= span).map(v => v - 7));
  const available = right - left + 1;
  const channel = Math.max(2, Math.min(Math.floor(span / 12), Math.floor((available - 5) / 3)));
  const amplitude = Math.max(0, Math.floor((available - 2 * channel - 5) / 6));
  const narrow = Math.max(3, Math.min(Math.floor(span / 12), available - 2 * channel - 2 * amplitude));
  const broad = Math.max(narrow, Math.min(Math.floor(span / 5), available - 2 * channel - 2 * amplitude));
  const count = span >= 144 && playerStarts.length >= 5 ? 4 : span >= 96 || playerStarts.length >= 5 ? 3 : 2;
  const fordRows = new Uint8Array(length);
  const fordRadius = Math.max(1, Math.min(4, Math.floor(length / 48)));
  for (let f = 0; f < count; f++) {
    const row = Math.floor((2 * f + 1) * length / (2 * count));
    fordRows.fill(1, row - fordRadius, row + fordRadius + 1);
  }
  const sign = rng.nextInt(0, 1) ? 1 : -1;
  for (let y = 0; y < length; y++) {
    const bankSway = sign * wave(y, length, amplitude);
    const centre = ((left + right) >> 1) + bankSway;
    // Widen the island into a stronghold at midstream, tapering to sand spits at either end.
    const bulge = length - Math.abs(2 * y - length);
    const island = narrow + Math.trunc((broad - narrow) * bulge * bulge / (length * length));
    const start = Math.max(left, Math.min(right + 1 - 2 * channel - island, centre - channel - (island >> 1)));
    // Dry gravel shoulders pinch each shipping channel only at the two roads.
    const nearRoad = Math.min(Math.abs(y - Math.floor(length * 35 / 100)), Math.abs(y - Math.floor(length * 65 / 100)));
    const shoulder = Math.max(0, (channel - 10 - nearRoad) >> 1);
    for (let p = -1; p <= 2 * channel + island; p++) {
      const x = start + p;
      const i = vertical ? y * width + x : x * width + y;
      const inLeft = p >= 0 && p < channel;
      const inRight = p >= channel + island && p < 2 * channel + island;
      if (inLeft || inRight) {
        const bank = inRight ? p - channel - island : p;
        const depth = Math.min(bank, channel - 1 - bank) - shoulder;
        terrain[i] = depth < 0 ? 'sand' : fordRows[y] || channel >= 5 && depth === 0 ? 'shallow_water' : 'deep_water';
        elevation[i] = depth < 0 ? 1 : 0;
        board.woodland[i] = 0;
      } else if (p < 0 || p === channel || p === channel + island - 1 || p === 2 * channel + island) {
        terrain[i] = 'sand';
        elevation[i] = 1;
        board.woodland[i] = 0;
      } else if (Math.abs(y * 2 - length) < length / 3 && p > channel + 1 && p < channel + island - 2) {
        elevation[i] = 2;
        terrain[i] = 'meadow';
        board.woodland[i] = 0;
      }
    }
  }
}

export function paintLandscape(board: RmsBoard, rng: SeededRng): void {
  const { width, height, terrain, elevation, playerStarts } = board.map;
  const id = board.template.id;
  const span = Math.min(width, height);
  const xAxis = coordinates(width), yAxis = coordinates(height);
  const canopy = noiseField(width, height, Math.max(4, Math.floor(span / 14)), rng);
  const grain = noiseField(width, height, Math.max(3, Math.floor(span / 34)), rng);
  const phase = rng.nextInt(-12, 12);
  const eightGates = playerStarts.length >= 5 || span >= 144;
  // The plains stream and the forest's glades drift together along a broad meander.
  const turns = Int16Array.from(xAxis, n => wave(n + phase, 210, 15));
  const cuts = Int16Array.from(yAxis, n => wave(n - phase, 190, 13));
  for (let y = 0; y < height; y++) {
    const ny = yAxis[y]!, ay = Math.abs(ny);
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const nx = xAxis[x]!, ax = Math.abs(nx);
      const longest = Math.max(ax, ay), shortest = Math.min(ax, ay);
      const radius = longest + (shortest >> 2);
      const grove = canopy[i]!, detail = grain[i]!;
      const ripple = (grove - 128) >> 5;
      let ground: TerrainType = grove < 113 ? 'meadow' : 'grass';
      let z = 1, tree = 0;

      if (id === 'imperial_crown') {
        // Clipped corners give each nested terrace a long readable retaining face.
        const terrace = Math.max(longest, Math.trunc((ax + ay) * 7 / 10));
        const gate = shortest < 7 || eightGates && Math.abs(ax - ay) < 9;
        const outerBank = shortest < 28 ? Math.max(59, 51 + Math.ceil(3 * 256 / span)) : 59;
        z = terrace < 25 ? 4 : terrace < 35 ? 3 : terrace < 45 ? 2 : 1;
        if (terrace < 45) ground = terrace < 19 || grove > 118 ? 'rock' : 'meadow';
        if (terrace >= 51 && terrace <= outerBank) {
          ground = gate || terrace < 53 || terrace > 57 ? 'shallow_water' : 'deep_water';
          z = 0;
        } else if (terrace >= 49 && terrace <= outerBank + 3) ground = 'sand';
        else if (terrace > 76 && grove + ((detail - 128) >> 2) > 146) tree = grove > 178 ? 1 : 2;
      } else if (id === 'highland_fjords') {
        // Four tidal inlets narrow toward the middle. At two old sills per inlet the
        // bottom rises across its entire width, even on the largest maps.
        const bend = nx * ny < 0 ? cuts[y]! : -cuts[y]!;
        const landfall = Math.max(0, Math.abs(ay - 56) - 5);
        const halfWidth = Math.min(5 + (longest >> 3) + ripple, Math.ceil(1000 / width) + landfall);
        const shore = Math.abs(ax - ay + bend) - halfWidth;
        const sill = Math.abs(longest - 49) < 6 || Math.abs(longest - 95) < 8;
        if (longest > 29 && shore < 0) {
          ground = sill || shore > -4 || longest < 35 ? 'shallow_water' : 'deep_water';
          z = 0;
        } else if (longest > 26 && shore < 4) ground = 'sand';
        else {
          z = shore > 40 && longest < 107 ? 3 : shore > 24 && longest < 114 ? 2 : 1;
          ground = z === 3 && grove < 118 ? 'rock' : ground;
          if (longest > 18 && shore > 6 && grove + (detail >> 3) > 168) tree = z > 1 ? 1 : 2;
        }
      } else if (id === 'frostspine_highlands') {
        const crest = longest + (shortest >> 1) + ripple;
        const saddle = shortest < 12 || eightGates && Math.abs(ax - ay) < 9;
        z = crest < 49 ? 4 : crest < (saddle ? 66 : 55) ? 3 : crest < 83 ? 2 : 1;
        ground = z === 4 ? 'snow' : z > 1 ? 'rock' : ground;
        if (!saddle && ((crest > 35 && crest < 79 && grove > 121) || z === 1 && grove > 167)) tree = z > 1 ? 1 : 2;
      } else if (id === 'silk_road_oasis') {
        // An ellipse cut by an overlapping, north-facing dune makes a crescent:
        // a wet southern belly, two narrow horns and a green tongue of land.
        const bowl = 4 * nx * nx + 9 * ny * ny;
        const tongue = 4 * nx * nx + 9 * (ny + 46) ** 2;
        const rim = 122 + ripple;
        if (bowl < rim * rim && tongue > 114 ** 2) {
          ground = bowl < 109 ** 2 && tongue > 131 ** 2 && ny > 13 && nx < 25 ? 'deep_water' : 'shallow_water';
          z = 0;
        } else {
          const green = bowl < (rim + 36) ** 2 && tongue > 70 ** 2;
          ground = green ? (grove > 115 ? 'meadow' : 'grass') : 'sand';
          const dune = (ny + (nx >> 2) + turns[x]! + 256) % 33;
          z = !green && dune > 20 + ripple ? 2 : 1;
          if (green && grove + (detail >> 3) > 137) tree = 3;
        }
      } else if (id === 'golden_basin') {
        const ring = radius + ripple;
        const gap = shortest < 11 || Math.abs(ax - ay) < 11;
        z = ring < 24 ? 3 : ring < 40 ? 2 : ring < 49 ? 3 : ring < 61 ? 4 : ring < 70 ? 3 : ring < 81 ? 2 : 1;
        if (gap && ring >= 36 && ring < 81) z = 2;
        if (ring < 23 || ring > 43 && ring < 66 && !gap) ground = 'rock';
        if (ring > 72 && grove + ((detail - 128) >> 2) > 147) tree = grove > 172 ? 1 : 2;
      } else if (id === 'blackwood_pass') {
        const valley = Math.min(Math.abs(nx - cuts[y]!), Math.abs(ny - turns[x]!));
        const dell = Math.abs(ax - 52) + Math.abs(ay - 48) + ripple;
        z = valley > 23 && grove > 122 ? 2 : 1;
        if (valley > 6 + ripple && dell > 15 && grove + Math.min(60, valley) + (detail >> 3) > 153) {
          tree = detail > 156 ? 2 : 1;
        } else ground = 'meadow';
      } else if (id === 'twin_rivers') {
        z = longest > 72 && grove > 119 ? 2 : 1;
        if (grove + ((detail - 128) >> 2) > 152) tree = detail > 120 ? 2 : 1;
      } else {
        const mesa = (Math.abs(ax - 47) * 5 >> 2) + Math.abs(ay - 42) + ripple;
        z = mesa < 13 ? 3 : mesa < 24 ? 2 : 1;
        if (mesa < 17) ground = grove > 158 ? 'rock' : 'meadow';
        const stream = Math.abs(ny - turns[x]! + Math.trunc(nx / 6));
        const shore = Math.max(4, Math.ceil(280 / height));
        const ford = Math.abs(ax - 98) < 8;
        if (stream <= shore) { ground = ford || stream > shore - 2 ? 'shallow_water' : 'deep_water'; z = 0; }
        else if (stream <= shore + 2) ground = 'sand';
        else if ((Math.abs(radius - 84 - ripple) < 8 && grove + (detail >> 3) > 97) ||
            (radius > 101 && grove > 180)) tree = detail < 118 ? 1 : 2;
      }
      // Flare the fjord shore outward around each settled valley.
      const home = board.local[i];
      if (home && id === 'highland_fjords') {
        const start = playerStarts[home - 1]!;
        const dist = (x - start.tileX) ** 2 + (y - start.tileY) ** 2;
        if (dist < (12 + ripple) ** 2) {
          ground = 'meadow';
          z = 1;
          tree = 0;
        } else if (dist < (15 + ripple) ** 2 && ground === 'deep_water') ground = 'shallow_water';
      }
      elevation[i] = z;
      terrain[i] = ground;
      board.woodland[i] = tree;
    }
  }
  if (id === 'twin_rivers') twinRivers(board, rng);
  // A one-cell apron at steep transitions keeps the plateaus readable and all banks climbable.
  for (let i = 0; i < elevation.length; i++) {
    if (i % width) elevation[i] = Math.min(elevation[i]!, elevation[i - 1]! + 1);
    if (i >= width) elevation[i] = Math.min(elevation[i]!, elevation[i - width]! + 1);
  }
  for (let i = elevation.length - 1; i >= 0; i--) {
    if (i % width !== width - 1) elevation[i] = Math.min(elevation[i]!, elevation[i + 1]! + 1);
    if (i + width < elevation.length) elevation[i] = Math.min(elevation[i]!, elevation[i + width]! + 1);
  }
}
