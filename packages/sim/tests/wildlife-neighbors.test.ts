import { expect, it } from 'vitest';
import { MILLI_TILE, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';

it('separates a later sheep when an earlier push brings a previously distant pair into contact on the same tick', () => {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const width = 32;
  const map: MapDocument = {
    formatVersion: 1, id: 'sheep-contact', name: 'Sheep contact', templateId: 'open_plains', seed: 3,
    width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
    placements: [], playerStarts: [], triggers: [],
  };
  const sim = new SimEngine(registry, { map, seed: map.seed, players: [
    { playerId: 0, civId: 'aegis_kingdom', team: 0, colorIndex: 0, name: 'Herder', isAI: false },
  ] });
  const first = sim.spawnEntityAtTile('sheep', 0, 10, 10, true);
  const later = sim.spawnEntityAtTile('sheep', 0, 12, 10, true);
  const herder = sim.spawnEntityAtTile('villager', 0, 4, 10, true);
  const contact = sim.getDefForEntity(first).footprint.radiusMilli! * 2 + 140;
  later.x = first.x + contact + MILLI_TILE;
  sim.step();

  first.x += MILLI_TILE / 2;
  later.x -= MILLI_TILE / 2;
  herder.x = first.x - 300;
  const before = later.x;
  sim.step();
  // Initially tangent, then pushed together by the herder. The later sheep
  // must not wait until next tick to see its neighbour's new position.
  expect(later.x).toBeGreaterThan(before);
});
