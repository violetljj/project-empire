import { describe, expect, it } from 'vitest';
import { PassabilityDomain, type MapDocument, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import { SimEngine } from '../src/engine.js';
import { FlowField } from '../src/nav/flow-field.js';
import { NavGrid } from '../src/nav/nav-grid.js';
import { wading } from '../src/systems/tactics-m10b.js';

const { LAND, WATER, SHALLOW } = PassabilityDomain;
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const center = (x: number, y: number): Vec2i => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });

// Both HPA chunk boundaries (x=16 and y=16) separate the bridge route from the straight ford.
function river(): MapDocument {
  const width = 40, height = 32;
  return { formatVersion: 1, id: 'bridge', name: 'Bridge and ford', templateId: 'open_plains', seed: 195, width, height,
    terrain: Array.from({ length: width * height }, (_, i) => {
      const x = i % width, y = Math.floor(i / width);
      if (x < 14 || x > 20) return 'grass';
      return y >= 15 && y <= 19 ? 'shallow_water' : 'deep_water';
    }), elevation: Array(width * height).fill(1), playerStarts: [], placements: [], triggers: [],
    bridges: [{ id: 'crossing', style: 'stone', startTileX: 13, endTileX: 21, startTileY: 14, endTileY: 14,
      widthTiles: 3, deckHeightOffset: 0.4 }] };
}

describe('bridge navigation', () => {
  it('stamps both abutments, blocks ship clipping & lateral railing crossing, and survives winter', () => {
    const map = river(), nav = new NavGrid(map);
    expect(nav.isBridgeTile(nav.index(13, 13))).toBe(true);
    expect(nav.isBridgeTile(nav.index(21, 15))).toBe(true);
    expect(nav.isBridgeTile(nav.index(15, 16))).toBe(false);
    expect(nav.isWalkable(17, 14, LAND)).toBe(true);
    // Low timber/stone bridges block naval hulls from clipping straight through decks and pilings.
    expect(nav.isWalkable(17, 14, WATER)).toBe(false);
    // Lateral bridge railings prevent land units from stepping sideways off/onto the bridge.
    expect(nav.isStepBlockedByRailing(13, 15, 13, 16)).toBe(true);
    expect(nav.isStepBlockedByRailing(13, 16, 13, 15)).toBe(true);
    expect(nav.isStepBlockedByRailing(13, 14, 12, 14)).toBe(false);
    expect(nav.canPlaceBuilding(16, 14, 2, 2)).toBe(false);
    nav.setWinterFreeze(true);
    expect(nav.isWalkable(17, 14, LAND)).toBe(true);
    nav.setWinterFreeze(false);
    expect(nav.isWalkable(17, 14, LAND)).toBe(true);
    const legacy = new NavGrid({ ...map, bridges: undefined });
    expect(legacy.isWalkable(17, 14, LAND)).toBe(false);
    expect(legacy.findPath(center(6, 17), center(30, 17), LAND | SHALLOW)).toEqual([center(30, 17)]);
  });

  it('selects the nearby bridge in HPA and the army flow field, but accepts a ford when a bridge is too distant', () => {
    const map = river(), nav = new NavGrid(map), start = center(6, 17), goal = center(30, 17);
    const profile = LAND | SHALLOW;
    const waypoints = nav.findPath(start, goal, profile);
    expect(waypoints.at(-1)).toEqual(goal);
    let prev = start;
    for (const p of waypoints) {
      expect(nav.canTravel(prev, p, LAND)).toBe(true);
      prev = p;
    }
    const field = new FlowField(nav, nav.index(30, 17), profile);
    const directFordCost = (24 + 7) * 10;
    expect(field.distance(start)).toBeLessThan(directFordCost);
    for (let step = 0, p = start; step < 50; step++) {
      const next = field.next(p);
      if (!next) { expect(p).toEqual(goal); break; }
      expect(nav.isUnfrozenShallows(nav.index(milliToTile(next.x), milliToTile(next.y)))).toBe(false);
      p = next;
      expect(step).toBeLessThan(49);
    }
    const far = new NavGrid({ ...map, bridges: map.bridges!.map(b => ({ ...b, startTileY: 2, endTileY: 2 })) });
    const ford = far.findPath(start, goal, profile, undefined, undefined, false);
    expect(ford.at(-1)).toEqual(goal);
    expect(ford.some(p => far.isUnfrozenShallows(far.index(milliToTile(p.x), milliToTile(p.y))))).toBe(true);
    expect(ford.some(p => p.y < 10_000)).toBe(false);
  });

  it('marches carts, troops and a siege engine across the deck without wading and reproduces their arrival hash', () => {
    function march() {
      const sim = new SimEngine(registry, { seed: 195, map: river(),
        players: [{ playerId: 0, name: 'Trade', civId: 'aegis_kingdom', team: 0, colorIndex: 0, isAI: false }] });
      const units = ['trade_cart', 'spearman', 'mangonel'].map((id, i) => sim.spawnEntityAtTile(id, 0, 4 + 2 * i, 17, true));
      const goal = center(29, 17), crossed = new Set<number>();
      const cart = units[0]!, def = sim.getDefForEntity(cart);
      expect(wading(sim.nav, { ...cart, ...center(17, 17) }, def)).toBe(true);
      expect(wading(sim.nav, { ...cart, ...center(17, 15) }, def)).toBe(false);
      for (let t = 0; t < 1600; t++) {
        sim.step(t ? [] : [{ type: 'move', playerId: 0, entityIds: units.map(u => u.id), target: goal }]);
        for (const u of units) {
          const x = milliToTile(u.x), y = milliToTile(u.y);
          if (x < 15 || x > 19) continue;
          if (!sim.nav.isBridgeTile(sim.nav.index(x, y)) || wading(sim.nav, u, sim.getDefForEntity(u))) {
            throw new Error(`unit ${u.defId} left the deck at ${x},${y}`);
          }
          crossed.add(u.id);
        }
        if (units.every(u => u.x >= 27_000 && u.action === 'idle')) break;
      }
      expect(crossed.size).toBe(units.length);
      expect(units.every(u => u.x >= 27_000 && u.action === 'idle')).toBe(true);
      return sim.computeStateHash();
    }
    expect(march()).toBe(march());
  });
});
