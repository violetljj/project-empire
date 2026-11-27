import { createHash } from 'node:crypto';
import { expect, it } from 'vitest';
import { MILLI_TILE, type MapDocument, type MapEntityPlacement } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { distMilli } from '@empire/math';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const trees = new Set(['oak_tree', 'pine_tree', 'palm_tree', 'bamboo_grove', 'sakura_tree']);
const ores = new Set(['gold_mine', 'stone_mine', 'rich_gold_mine', 'rich_stone_mine']);
const grazers = new Set(['sheep', 'deer', 'wild_boar']);
const footprints = new Map(BASE_CONTENT_PACK.entities.map(def => [def.id, def.footprint]));
const cases = [{ seed: 147, playerCount: 2 }, { seed: 941, playerCount: 4 }, { seed: 202611, playerCount: 2 }];
const digest = (map: MapDocument) => createHash('sha256').update(JSON.stringify(map)).digest('hex');

function neighbors(i: number, w: number, area: number): number[] {
  const cells: number[] = [];
  if (i % w > 0) cells.push(i - 1);
  if (i % w + 1 < w) cells.push(i + 1);
  if (i >= w) cells.push(i - w);
  if (i + w < area) cells.push(i + w);
  return cells;
}

function habitatViolations(map: MapDocument): string[] {
  const failures = new Map<string, { count: number; example: string }>();
  for (const p of map.placements) {
    const i = p.tileY * map.width + p.tileX, soil = map.terrain[i]!;
    const slope = neighbors(i, map.width, map.terrain.length)
      .reduce((max, n) => Math.max(max, Math.abs(map.elevation[n]! - map.elevation[i]!)), 0);
    const fertile = soil === 'grass' || soil === 'meadow';
    const wet = soil === 'shallow_water' || soil === 'deep_water';
    let invalid = false;
    if (p.defId === 'berry_bush') invalid = !fertile || slope > 0;
    else if (trees.has(p.defId)) {
      // The serialized terrain enum uses dirt for imperial roads.
      invalid = wet || soil === 'dirt' || soil === 'rock' || slope > 1 ||
        ((p.defId === 'bamboo_grove' || p.defId === 'sakura_tree') && !fertile);
    } else if (ores.has(p.defId)) invalid = soil !== 'rock';
    else if (grazers.has(p.defId)) invalid = !fertile && (soil !== 'snow' || p.defId === 'sheep');
    else if (p.defId === 'desert_lion') invalid = !fertile && soil !== 'sand';
    else if (p.defId === 'brown_bear' || p.defId === 'gray_wolf') invalid = !fertile && soil !== 'snow';
    else if (p.defId === 'shore_fish') invalid = soil !== 'shallow_water';
    else if (p.defId === 'deep_fish') invalid = soil !== 'deep_water';
    if (invalid) {
      const issue = failures.get(p.defId) ?? { count: 0, example: `(${p.tileX},${p.tileY}) ${soil} slope=${slope}` };
      issue.count++;
      failures.set(p.defId, issue);
    }
  }
  return [...failures].map(([id, issue]) => `${id} ×${issue.count}, first ${issue.example}`);
}

/** Label actual walkable land once. Each island's starting kit must be harvestable
 * from its own TC, including after any late road or mineral-ground edits. */
function landComponents(map: MapDocument): Int32Array {
  const { width, terrain, elevation } = map;
  const land = Int32Array.from(terrain, t => t === 'deep_water' ? -1 : 0);
  function block(x: number, y: number, id: string) {
    const fp = footprints.get(id)!;
    if (fp.blocksMovement) for (let dy = 0; dy < (fp.tilesY ?? 1); dy++) {
      const at = (y + dy) * width + x;
      land.fill(-1, at, at + (fp.tilesX ?? 1));
    }
  }
  for (const p of map.placements) block(p.tileX, p.tileY, p.defId);
  for (const s of map.playerStarts) block(s.tileX - 2, s.tileY - 2, 'town_center');
  const queue = new Int32Array(land.length);
  let id = 0;
  for (let i = 0; i < land.length; i++) {
    if (land[i] !== 0) continue;
    land[i] = ++id;
    queue[0] = i;
    let tail = 1;
    for (let head = 0; head < tail; head++) {
      const p = queue[head]!;
      for (const n of neighbors(p, width, land.length)) {
        if (land[n] !== 0 || Math.abs(elevation[n]! - elevation[p]!) > 1) continue;
        land[n] = id;
        queue[tail++] = n;
      }
    }
  }
  return land;
}

function checkStartingKits(map: MapDocument) {
  const land = landComponents(map);
  const island = map.templateId === 'archipelago_seas';
  const nearestByRing = new Map<string, number[]>();
  for (const s of map.playerStarts) {
    const district = land[(s.tileY + 3) * map.width + s.tileX]!;
    expect(district, `${map.id} P${s.playerIndex} TC exit`).toBeGreaterThan(0);
    const kit = (kind: string, amount: number, inner: number, outer: number) => {
      const candidates = map.placements.filter(p => {
        const d2 = (s.tileX - p.tileX) ** 2 + (s.tileY - p.tileY) ** 2;
        return (kind === 'wood' ? trees.has(p.defId) : p.defId === kind) && d2 >= inner ** 2 && d2 <= outer ** 2;
      });
      const accessible = (p: MapEntityPlacement) => {
        const i = p.tileY * map.width + p.tileX;
        return land[i] === district || neighbors(i, map.width, land.length).some(n => land[n] === district);
      };
      const message = `${map.id} P${s.playerIndex}: ${kind} within ${inner}..${outer}`;
      expect(candidates.length, message).toBeGreaterThanOrEqual(amount);
      expect(candidates.some(accessible), message + ' gathering face').toBe(true);
      if (kind === 'deer') return; // Hunts follow the coast; starting sheep are the symmetric food supply.
      const ring = kind + '/' + inner;
      const nearest = Math.min(...candidates.map(p =>
        distMilli(s.tileX * MILLI_TILE, s.tileY * MILLI_TILE, p.tileX * MILLI_TILE, p.tileY * MILLI_TILE)));
      const distances = nearestByRing.get(ring) ?? [];
      distances.push(nearest);
      nearestByRing.set(ring, distances);
    };
    // Island maps fit both deposits around sheltered coves rather than in two annuli.
    if (island) {
      for (const [kind, count] of [['sheep', 4], ['berry_bush', 5], ['wood', 16], ['gold_mine', 11],
        ['stone_mine', 5], ['deer', 2]] as const) kit(kind, count, 0, 22);
    } else {
      kit('sheep', 4, 4, 6);
      kit('berry_bush', 5, 6, 10);
      kit('wood', 14, 5, 13); // Cultural templates have a six-tree grove and an eight-tree woodline.
      kit('gold_mine', 7, 8, 13);
      kit('gold_mine', 4, 15, 22);
      kit('stone_mine', 5, 10, 16);
      kit('deer', 2, 9, 15);
    }
  }
  for (const [ring, distances] of nearestByRing) {
    // A mixed forest can run into a starting grove before its intended edge.
    const tolerance = ring.startsWith('wood/') ? 4 : 2;
    expect(Math.max(...distances) - Math.min(...distances), map.id + ' TC distance spread for ' + ring)
      .toBeLessThanOrEqual(tolerance * MILLI_TILE);
  }
}

it.each(BASE_CONTENT_PACK.mapTemplates.map(t => t.id))('%s keeps its habitats and fair starting kits after generation', templateId => {
  const issues = [];
  for (const scenario of cases) {
    const config = { templateId, width: 128, height: 128, ...scenario };
    const map = generateStarterMap(config);
    expect(digest(generateStarterMap(config)), map.id + ' reproducibility').toBe(digest(map));
    checkStartingKits(map);
    for (const issue of habitatViolations(map)) issues.push(`${map.id}: ${issue}`);
  }
  expect(issues).toEqual([]);
});
