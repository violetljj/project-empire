import { GAIA_PLAYER_ID, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function pasture() {
  const width = 32;
  const map: MapDocument = {
    formatVersion: 1, id: 'smooth-grazing', name: 'Pasture', templateId: 'open_plains', seed: 21, width, height: width,
    terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
    placements: [], playerStarts: [], triggers: [],
  };
  return new SimEngine(registry, { map, seed: map.seed, players: [
    { playerId: 0, name: 'Shepherd', civId: 'aegis_kingdom', team: 0, colorIndex: 0, isAI: false },
  ] });
}

it.each(['sheep', 'deer'])('advances a visible Gaia %s on every tick of its grazing leg', id => {
  const sim = pasture();
  sim.spawnEntityAtTile('town_center', 0, 8, 10, true);
  const animal = sim.spawnEntityAtTile(id, GAIA_PLAYER_ID, 16, 12, true);
  for (let t = 0; t < 20 && !animal.waypoints.length; t++) sim.step();
  expect(sim.getPlayerView(0).visibleResources.some(e => e.id === animal.id)).toBe(true);
  let steps = 0;
  while (animal.waypoints.length && steps < 100) {
    const { x, y } = animal;
    sim.step();
    const distanceSq = (animal.x - x) ** 2 + (animal.y - y) ** 2;
    expect(distanceSq, 'grazing tick ' + sim.tick).toBeGreaterThan(0);
    expect(distanceSq).toBeLessThanOrEqual(22 ** 2);
    steps++;
  }
  expect(steps).toBeGreaterThan(20);
  expect(animal.action).toBe('idle');
});

it('lets idle sheep hold their pose at the edge of the spacing buffer', () => {
  const sim = pasture();
  const a = sim.spawnEntityAtTile('sheep', 0, 16, 12, true);
  const b = sim.spawnEntityAtTile('sheep', 0, 17, 12, true);
  b.x = a.x + 2 * registry.getEntity('sheep').footprint.radiusMilli! + 140 - 1;
  const pose = () => [a, b].map(e => [e.x, e.y, e.facingMilliDeg, e.action]);
  const resting = pose();
  for (let t = 0; t < 20; t++) {
    sim.step();
    expect(pose()).toEqual(resting);
  }
});
