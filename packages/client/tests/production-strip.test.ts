import type { EntityRenderState, ProductionQueueItemView } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { buildingProjects, collectProduction } from '../src/ui/production-strip.js';

vi.mock('../src/app/game-state.js', () => ({ assets: {}, registry: {} }));

function site(id: number, state: Partial<EntityRenderState>): EntityRenderState {
  return { id, defId: 'barracks', kind: 'building', ownerId: 0, archStyle: 'west_europe',
    age: 'feudal', x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle', ...state };
}

it('merges waiting and active orders, focuses the furthest active producer and includes separate upgrade channels', () => {
  const soldier: ProductionQueueItemView = { kind: 'unit', id: 'spearman', progressTicks: 0, totalTicks: 100 };
  const tech: ProductionQueueItemView = { ...soldier, kind: 'tech', id: 'fletching', progressTicks: 10 };
  const work = collectProduction([
    site(1, { productionQueue: [tech, soldier, soldier] }),
    site(2, { productionQueue: [{ ...soldier, progressTicks: 60 }] }),
    site(3, { productionQueue: [soldier] }),
    site(4, { ownerId: 1, productionQueue: [soldier] }),
    site(5, { action: 'dead', productionQueue: [soldier] }),
    site(6, { landmarkAgeTarget: 'castle', constructionProgress: 0.73 }),
    site(7, { landmarkAgeTarget: 'feudal', constructionProgress: 1 }),
    site(8, { pendingTurretUpgrade: 'springald', turretUpgradeProgress: 0.44 }),
  ], 0);
  expect(work.size).toBe(4);
  expect(work.get('unit/spearman')).toMatchObject({ count: 4, building: { id: 2 }, progress: 0.6 });
  expect(work.get('tech/fletching')).toMatchObject({ count: 1, progress: 0.1 });
  expect(work.get('age/castle')).toMatchObject({ building: { id: 6 }, progress: 0.73 });
  expect(work.get('turret/springald')).toMatchObject({ building: { id: 8 }, progress: 0.44 });
});

it('keeps installation alongside research and clears each channel on its own completion', () => {
  const tower = site(12, {
    productionQueue: [{ kind: 'tech', id: 'masonry', progressTicks: 4, totalTicks: 20 }],
    pendingTurretUpgrade: 'cannon', turretUpgradeProgress: 0.6,
  });
  expect(buildingProjects(tower)).toEqual([{ kind: 'turret', id: 'cannon', progress: 0.6 }]);
  expect([...collectProduction([tower], 0).keys()]).toEqual(['tech/masonry', 'turret/cannon']);
  expect([...collectProduction([{ ...tower, productionQueue: [] }], 0).keys()]).toEqual(['turret/cannon']);
  expect(buildingProjects({ ...tower, pendingTurretUpgrade: undefined, turretUpgrade: 'cannon' })).toEqual([]);
});
