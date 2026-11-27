import { expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';

it('wakes a resting body when a neighbour crosses a cell edge or leaves a garrison', () => {
  const size = 24;
  const sim = new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), {
    seed: 1, map: {
      formatVersion: 1, id: 'motion-frame', name: 'motion-frame', templateId: 'motion-frame', seed: 1,
      width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
    players: [{ playerId: 0, civId: 'aegis_kingdom', team: 0, colorIndex: 0, name: 'P0', isAI: false }],
  });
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
