import { expect, it } from 'vitest';
import type { ResourceBundle, VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { AgeAdvancement } from '../src/ai/age-advancement.js';
import { EconomyManager } from '../src/ai/economy-manager.js';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { expansionCenter, expansionGoal, fieldingFirstWave } from '../src/ai/macro-expansion.js';

const rules = new ContentRegistry([BASE_CONTENT_PACK]);
const entity = (id: number, defId: string, x: number, y: number): VisibleEntityView =>
  ({ id, defId, x, y, ownerId: 0, action: 'idle', hp: 25, maxHp: 25 });

function town(stock: Partial<ResourceBundle> = {}): AIFrame {
  const defs = new Map(rules.entities);
  const home = entity(1, 'town_center', 7000, 7000);
  const workers = Array.from({ length: 12 }, (_, i) => entity(i + 3, 'villager', 9000, 10000));
  const own = [home, entity(2, 'house', 9000, 5000), ...workers];
  const view = { tick: 0, playerId: 0, age: 'dark' as const, civId: 'aegis_kingdom',
    resources: { food: 3000, wood: 600, gold: 1500, stone: 500, ...stock }, ownEntities: own,
    visibleEnemies: [], visibleResources: [], population: 12, populationCap: 30, mapWidth: 40, mapHeight: 40, exploredRatio: 1 };
  return { view, defs, enemyDefs: rules.entities, buildings: [...defs.values()].filter(d => d.kind === 'building'),
    disabled: new Set(), uniqueUnits: new Set(), uniqueBuildings: new Set(), uniqueTechs: new Set(), researched: new Set(),
    techs: [], rules: DIFFICULTIES.grandmaster, own, home, workers, army: [], safeLeg: () => true,
    placeLandmark: () => ({ landmarkTile: { x: 10, y: 10 }, builderIds: workers.slice(0, 4).map(w => w.id) }),
    budget: new OrderBudget(view, DIFFICULTIES.grandmaster, []) };
}

it('funds a field after a full food cycle of shortage and uses idle fields before building again', () => {
  const frame = town({ food: 10 });
  frame.view = { ...frame.view, age: 'castle' };
  const economy = new EconomyManager();
  expect(economy.foodSecurity(frame)).toBeUndefined();
  const worker = frame.defs.get(frame.workers[0]!.defId)!.gatherer!;
  frame.view = { ...frame.view, tick: Math.ceil(1000 * worker.carryCapacity / worker.gatherPerTickMilli.food!) };
  const field = economy.foodSecurity(frame);
  expect(field?.def.resourceNode?.isFarm).toBe(true);
  frame.own = [...frame.own, { ...entity(40, field!.def.id, 10500, 7500), resourceRemaining: 100 }];
  expect(economy.foodSecurity(frame)).toBeUndefined();
});

it('compares the actual builder team, construction work and visible danger with the TC clock', () => {
  const age = rules.getAge('feudal'), branch = age.branches.find(b => b.landmarkBuildingId)!;
  const site = rules.getEntity(branch.landmarkBuildingId!);
  const choose = (work: number, power: number, threatened = false) => {
    const frame = town(), worker = frame.defs.get('villager')!;
    frame.defs = new Map(frame.defs).set(site.id, { ...site, buildTicks: work })
      .set(worker.id, { ...worker, gatherer: { ...worker.gatherer!, buildPowerPerTick: power } });
    if (threatened) frame.view = { ...frame.view, visibleEnemies: [{ ...entity(45, 'knight', 10000, 10500), ownerId: 1 }] };
    return new AgeAdvancement().start(frame, age, branch.id, frame.home!, true);
  };
  expect(choose(age.advanceTicks * 4, 8)).toBe('landmark');
  expect(choose(age.advanceTicks * 8, 1)).toBe('queue');
  expect(choose(age.advanceTicks * 80, 8)).toBe('queue');
  expect(choose(age.advanceTicks * 4, 8, true)).toBe('queue');
});

it('plans to gather the missing stone for a Castle TC and fields a second Feudal line at all competitive levels', () => {
  const frame = town({ stone: 0 });
  frame.view = { ...frame.view, age: 'castle' };
  expect(expansionGoal(frame)?.production?.canAdvanceAge).toBe(true);
  expect(expansionCenter(frame)).toBeUndefined();
  frame.view = { ...frame.view, age: 'feudal' };
  for (const difficulty of ['standard', 'hard', 'grandmaster'] as const) {
    frame.rules = DIFFICULTIES[difficulty];
    expect(fieldingFirstWave(frame)).toBe(true);
  }
});
