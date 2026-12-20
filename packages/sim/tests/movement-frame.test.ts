import { expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';

function field(ruleset?: 'legacy' | 'desktop_v1') {
  const size = 24;
  return new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), {
    seed: 1, ruleset, map: {
      formatVersion: 1, id: 'motion-frame', name: 'motion-frame', templateId: 'motion-frame', seed: 1,
      width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
    players: [{ playerId: 0, civId: 'aegis_kingdom', team: 0, colorIndex: 0, name: 'P0', isAI: false }],
  });
}

it('preserves unversioned two-body reversals and records the street rules for desktop', () => {
  function reverse(ruleset?: 'legacy' | 'desktop_v1') {
    const sim = field(ruleset);
    const entityIds = [4, 5].map(x => sim.spawnEntityAtTile('spearman', 0, x, 6, true).id);
    const order = (x: number) => sim.step([{ type: 'move', playerId: 0, entityIds, target: { x, y: 6500 } }]);
    order(12500);
    for (let i = 0; i < 7; i++) sim.step();
    const before = sim.computeStateHash();
    order(1500);
    expect(sim.exportReplay().ruleset).toBe(ruleset);
    return { before, after: sim.computeStateHash() };
  }
  const original = reverse(), desktop = reverse('desktop_v1');
  expect(reverse('legacy')).toEqual(original);
  expect(desktop.before).toBe(original.before);
  expect(desktop.after).not.toBe(original.after);
});

it('wakes a resting body when a neighbour crosses a cell edge or leaves a garrison', () => {
  const sim = field();
  const a = sim.spawnEntityAtTile('spearman', 0, 7, 9, true);
  const b = sim.spawnEntityAtTile('spearman', 0, 14, 9, true);
  const home = sim.spawnEntityAtTile('town_center', 0, 17, 15, true);
  a.x = 7975;
  sim.step();
  sim.step();
  expect(a.x).toBe(7975);
  b.x = 8025;
  sim.step();
  expect(a.x).toBeLessThan(7975);
  expect(b.x).toBeGreaterThan(8025);

  b.garrisonedInId = home.id;
  const parkedX = a.x;
  sim.step();
  sim.step();
  expect(a.x).toBe(parkedX);
  b.garrisonedInId = undefined;
  b.x = parkedX + 25;
  sim.step();
  expect(a.x).toBeLessThan(parkedX);
});
