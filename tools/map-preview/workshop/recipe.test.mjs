import { test } from 'node:test';
import assert from 'node:assert/strict';
import { compileRecipe } from './recipe.mjs';
import { BASE_MAP_SKELETONS } from '../skeletons.mjs';

const setup = {
  seed: 1000,
  seats: 2,
  competitive: false,
  custom: false,
  forest: 92,
  range: 4,
  pass: 4,
  trail: 2,
  gold: { amount: 8, group: 4, region: 'basin' },
  stone: { amount: 5, group: 3, region: 'wing' },
  deer: { amount: 0, group: 3, region: 'scatter' },
  berries: { amount: 0, group: 1, region: 'home' },
};
const lots = (overrides) =>
  compileRecipe({ ...setup, custom: true, ...overrides }).skeleton.sites.filter((s) =>
    s.id.startsWith('lot_')
  );

test('unmodified controls retain the standard map, even after a custom survey', () => {
  lots({ forest: 0, range: 6 });
  assert.deepEqual(
    compileRecipe(setup).skeleton,
    BASE_MAP_SKELETONS.find((s) => s.id === 'blackwood_pass')
  );
});

test('distribution and splitting never change the granted amount', () => {
  const sites = lots({});
  assert.deepEqual(
    sites.filter((s) => s.kind === 'stone').map((s) => s.contents[0].count.min),
    [3, 2]
  );
  assert.ok(sites.every((s) => s.kind === 'stone' || s.kind === 'extra_gold'));
  const gold = sites.filter((s) => s.kind === 'extra_gold');
  const other = lots({ gold: { amount: 8, group: 2, region: 'wing' } }).filter(
    (s) => s.kind === 'extra_gold'
  );
  assert.equal(gold.length, 2);
  assert.equal(other.length, 4);
  assert.notDeepEqual(gold[0].candidates, other[0].candidates);
  for (const group of [gold, other]) {
    assert.equal(
      group.reduce((n, s) => n + s.contents[0].count.min, 0),
      8
    );
  }
});

test('manual grants respect the opposite half and cannot cover a gate or spawn', () => {
  assert.deepEqual(lots({ pins: { gold_0: [25, 66] } })[0].candidates, [{ x: 0.25, y: 0.66 }]);
  for (const point of [
    [17, 17],
    [61, 61],
    [50, 50],
    [83, 83],
    [-4, 66],
  ]) {
    assert.throws(() => lots({ pins: { gold_0: point } }));
  }
  assert.throws(() => lots({ pins: { gold_0: [25, 66], stone_1: [75, 34] } }));
  assert.throws(() => lots({ gold: { ...setup.gold, group: 0 } }));
});
