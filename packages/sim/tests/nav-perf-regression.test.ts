import { expect, it, vi } from 'vitest';
import { PassabilityDomain, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import * as parked from '../src/nav/parked-path.js';
import { ParkedWorkspace } from '../src/nav/parked-workspace.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 32;
const goal = { x: 16500, y: 10500 };

function gateScenario() {
  const engine = new SimEngine(registry, {
    seed: 119,
    map: {
      id: 'parked-gate', name: 'Parked gate', templateId: 'open_plains', formatVersion: 1, seed: 119,
      width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
    players: [0, 1].map(id => ({
      playerId: id, team: id, colorIndex: id, name: String(id), civId: 'aegis_kingdom', isAI: false,
    })),
  });
  // A one-tile pocket opens east into a large courtyard. The gate is passable
  // to the terrain planner, but parked bodies leave no room for the moving disc.
  engine.nav.stampObstacle(3, 10, 1, 1, 1);
  engine.nav.stampObstacle(4, 9, 2, 1, 1);
  engine.nav.stampObstacle(4, 11, 2, 1, 1);
  const mover = engine.spawnEntityAtTile('villager', 0, 4, 10, true);
  for (const x of [5, 6, 7]) {
    const blocker = engine.spawnEntityAtTile('villager', 1, x, 10, true);
    blocker.x -= 420;
    blocker.stance = 'no_attack';
  }
  const order: SimCommand = { type: 'move', playerId: 0, entityIds: [mover.id], target: goal };
  return { engine, mover, order };
}

it('keeps the exact point-agent raycast after a disc agent warms the same terrain cell', () => {
  const { engine: { nav } } = gateScenario();
  const work = new ParkedWorkspace(nav.width * nav.height);
  const cell = 10 * nav.width + 4; // Walkable gate with blocked neighbours.
  const disc = { mask: PassabilityDomain.LAND, team: 0, radius: 300 };
  const point = { ...disc, radius: 0 };
  work.beginTerrain(nav, disc, 1);
  expect(work.terrainFlag(nav, 4, 10, cell, disc)).toBeGreaterThan(4);
  work.beginTerrain(nav, point, 1);
  expect(work.terrainFlag(nav, 4, 10, cell, point)).toBe(0); // Exact edge check required.
});

it('limits fine parked searches over 120 blocked ticks, then finishes the original order through the opened gate', () => {
  const { engine, mover, order } = gateScenario();
  const detour = vi.spyOn(parked, 'aroundParked');
  const begin = vi.spyOn(ParkedWorkspace.prototype, 'beginEdges');
  try {
    const recoveryTicks: number[] = [];
    for (let t = 0; t < 120; t++) {
      const beforeRecovery = detour.mock.calls.length;
      engine.step(t === 0 ? [order] : []);
      if (detour.mock.calls.length !== beforeRecovery) recoveryTicks.push(engine.tick);
    }
    const fineSearches = begin.mock.calls.filter(([step]) => step === 40).length;
    expect(mover.action).toBe('moving');
    expect(mover.x).toBeLessThan(5000);
    expect(recoveryTicks[1]! - recoveryTicks[0]!).toBe(12);
    expect(recoveryTicks.length).toBeLessThanOrEqual(6);
    expect(fineSearches).toBeGreaterThan(0);
    expect(fineSearches).toBeLessThanOrEqual(4);
    const beforeY = mover.y;
    engine.nav.stampObstacle(4, 9, 2, 1, -1);
    for (let i = 0; i < 12; i++) engine.step();
    expect(beforeY - mover.y).toBeGreaterThan(170); // At least two full walking steps towards the opening.
    for (let i = 0; i < 240 && mover.action !== 'idle'; i++) engine.step();
    expect(mover.action).toBe('idle');
    expect((mover.x - goal.x) ** 2 + (mover.y - goal.y) ** 2).toBeLessThanOrEqual(24 ** 2);
  } finally {
    begin.mockRestore();
    detour.mockRestore();
  }
});

it('replays the congested gate and mid-order topology edit with the same state hash', () => {
  function play(engine: SimEngine, commands: ReadonlyMap<number, SimCommand[]>) {
    const hashes: number[] = [];
    for (let t = 0; t < 300; t++) {
      if (t === 76) engine.nav.stampObstacle(4, 9, 2, 1, -1);
      engine.step(commands.get(t));
      if (t % 20 === 0 || t === 75 || t === 76) hashes.push(engine.computeStateHash());
    }
    return hashes;
  }
  const first = gateScenario(), replay = gateScenario();
  const expected = play(first.engine, new Map([[0, [first.order]]]));
  const log = first.engine.exportReplay();
  expect(log.commandLog).toHaveLength(1);
  expect(play(replay.engine, new Map(log.commandLog.map(e => [e.tick, e.commands])))).toEqual(expected);
  expect(replay.engine.computeStateHash()).toBe(first.engine.computeStateHash());
  expect(replay.mover).toMatchObject({ action: 'idle', x: first.mover.x, y: first.mover.y });
});
