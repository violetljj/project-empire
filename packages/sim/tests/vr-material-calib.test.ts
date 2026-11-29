import { FogState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { createSandboxScenario, SimEngine } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function openGallery() {
  const seed = 202611;
  const { map, players, setup } = createSandboxScenario('material_calib', registry, seed);
  const sim = new SimEngine(registry, { seed, map, players });
  setup(sim);
  return sim;
}

it('exhibits the complete material set on level ground with the two western architectural ages', () => {
  const sim = openGallery();
  const snap = sim.getRenderSnapshot(0);
  expect(new Set(snap.entities.map(e => e.defId))).toEqual(new Set([
    'stone_wall', 'stone_gate', 'palisade_wall', 'town_center', 'house', 'market', 'mill',
    'gold_mine', 'stone_mine', 'knight', 'shield_swordsman', 'archer', 'oak_tree', 'pine_tree',
  ]));
  for (const [id, age] of [['town_center', 'dark'], ['house', 'castle']] as const)
    expect(snap.entities.find(e => e.defId === id)).toMatchObject({ age, archStyle: 'west_europe' });
  expect(new Set(snap.players.map(p => p.colorIndex)).size).toBe(1);
  expect(new Set(sim.map.terrain)).toEqual(new Set(['grass', 'rock']));
  expect(new Set(sim.map.elevation).size).toBe(1);
  expect(snap.fogGrid.every(value => value === FogState.VISIBLE)).toBe(true);
});

it('keeps the same live exhibits and state hash on two independent 60-tick runs', () => {
  const a = openGallery(), b = openGallery();
  expect(a.map).toEqual(b.map);
  const poses = (sim: SimEngine) => sim.getRenderSnapshot(0).entities.map(e => [e.id, e.x, e.y, e.hp]);
  const start = poses(a);
  expect(a.computeStateHash()).toBe(b.computeStateHash());
  for (let i = 0; i < 60; i++) {
    a.step();
    b.step();
    expect(a.computeStateHash()).toBe(b.computeStateHash());
  }
  expect(poses(a)).toEqual(start);
  expect(a.officialResult).toBeUndefined();
});
