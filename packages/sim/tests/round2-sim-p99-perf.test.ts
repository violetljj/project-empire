import { expect, it, vi } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import { SimEngine } from '../src/engine.js';
import { DisconnectedRoutes } from '../src/nav/disconnected-routes.js';
import { NavGrid } from '../src/nav/nav-grid.js';

const center = (x: number, y: number): Vec2i => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });
const { LAND, AIR } = PassabilityDomain;
const width = 36, height = 18;

function field(): MapDocument {
  return {
    formatVersion: 1, id: 'split', name: 'Split field', templateId: 'open_plains',
    seed: 1000, width, height, terrain: Array(width * height).fill('grass'),
    elevation: Array(width * height).fill(0), playerStarts: [], placements: [], triggers: [],
  };
}

it('shares a complete disconnection proof across destinations and invalidates it after a gate edit', () => {
  const nav = new NavGrid(field());
  nav.stampObstacle(16, 0, 1, 8, 1);
  nav.stampObstacle(16, 9, 1, height - 9, 1);
  nav.stampObstacle(16, 8, 1, 1, 1, 1);
  const search = vi.spyOn(nav.pathfinder as unknown as {
    search: (...args: unknown[]) => Vec2i[];
  }, 'search');
  const from = center(4, 4);
  expect(nav.findPath(from, center(28, 8), LAND, undefined, 2, false)).toEqual([]);
  expect(nav.findPath(center(6, 5), center(29, 10), LAND, undefined, 2, false)).toEqual([]);
  expect(nav.findPath(center(28, 4), center(6, 8), LAND, undefined, 2, false)).toEqual([]);
  expect(search).toHaveBeenCalledTimes(1);
  expect(nav.findPath(from, center(28, 8), LAND, undefined, 1, false).at(-1)).toEqual(center(28, 8));
  expect(nav.findPath(from, center(28, 8), AIR, undefined, 2)).toEqual([center(28, 8)]);
  nav.stampObstacle(16, 8, 1, 1, -1, 1);
  expect(nav.findPath(from, center(28, 8), LAND, undefined, 2, false).at(-1)).toEqual(center(28, 8));
});

it('leaves a budget-limited miss separate from an exhaustive result', () => {
  const nav = new NavGrid(field());
  const from = center(4, 4), to = center(28, 8);
  expect(nav.findPath(from, to, LAND, 0, undefined, false)).toEqual([]);
  expect(nav.findPath(from, to, LAND, undefined, undefined, false).at(-1)).toEqual(to);
});

it('matches uncached movement hashes each tick and records the reference checksum at the original tick', () => {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  function match() {
    const sim = new SimEngine(registry, { seed: 1000, map: field(), players: [0, 1].map(playerId => ({
      playerId, civId: 'aegis_kingdom', name: String(playerId), colorIndex: playerId, team: playerId, isAI: false,
    })) });
    sim.spawnEntityAtTile('town_center', 0, 2, 12, true);
    sim.spawnEntityAtTile('town_center', 1, 28, 12, true);
    sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 11, 13, true);
    const worker = sim.spawnEntityAtTile('villager', 0, 6, 8, true);
    sim.nav.stampObstacle(16, 0, 1, height, 1);
    const move: SimCommand = { type: 'move', playerId: 0, entityIds: [worker.id], target: center(27, 8) };
    return { sim, move };
  }
  const cached = match(), uncached = match();
  const separates = DisconnectedRoutes.prototype.separates;
  const probe = vi.spyOn(DisconnectedRoutes.prototype, 'separates');
  try {
    for (let tick = 0; tick < 24; tick++) {
      if (tick === 12) for (const { sim } of [cached, uncached]) sim.nav.stampObstacle(16, 8, 1, 1, -1);
      const issue = tick === 0 || tick === 12;
      probe.mockImplementation(separates);
      cached.sim.step(issue ? [cached.move] : []);
      probe.mockReturnValue(false);
      uncached.sim.step(issue ? [uncached.move] : []);
      expect(cached.sim.computeStateHash()).toBe(uncached.sim.computeStateHash());
      if (tick === 0) {
        // No flares in this fixture. Rewind only the hash's tick prefix to compare
        // the recorded tick-zero checksum with the ordinary byte-at-a-time hasher.
        uncached.sim.tick = 0;
        expect(cached.sim.exportReplay().checksums[0]).toEqual({ tick: 0, stateHash: uncached.sim.computeStateHash() });
        uncached.sim.tick = 1;
      }
    }
  } finally {
    probe.mockRestore();
  }
});
