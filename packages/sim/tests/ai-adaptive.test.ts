import { SIM_TPS, type PlayerView, type VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it } from 'vitest';
import { AdaptiveCampaign } from '../src/ai/adaptive-campaign.js';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { HarvestRecovery } from '../src/ai/harvest-recovery.js';
import type { Source } from '../src/ai/harvest-sites.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { SquadSkirmish } from '../src/ai/squad-skirmish.js';
import { TacticalMicro } from '../src/ai/tactical-micro.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const rules = DIFFICULTIES.grandmaster;
const resources = { food: 1000, wood: 1000, gold: 1000, stone: 1000 };
const unit = (id: number, defId: string, x: number, y: number, ownerId = 0): VisibleEntityView => ({
  id, defId, x, y, ownerId, hp: 100, maxHp: 100, action: 'idle',
});
const home = unit(1, 'town_center', 15_000, 15_000);
const workers = Array.from({ length: 12 }, (_, i) => unit(i + 10, 'villager', 16_000, 12_000 + 300 * i));
const line = Array.from({ length: 3 }, (_, i) => unit(i + 40, 'spearman', 16_500, 14_000 + 300 * i));

function frame(tick: number, army = line, crew = workers, visibleEnemies: VisibleEntityView[] = [],
  ownBuildings = [home]): AIFrame {
  const own = [...ownBuildings, ...crew, ...army];
  const view: PlayerView = {
    tick, playerId: 0, civId: 'xuanyao_dynasty', age: 'feudal', resources, population: own.length,
    populationCap: 200, mapWidth: 96, mapHeight: 96, ownEntities: own, visibleEnemies, visibleResources: [], exploredRatio: 0.5,
  };
  return { view, rules, defs: registry.entities, enemyDefs: registry.entities, own, army, workers: crew, home,
    buildings: [], disabled: new Set(), uniqueUnits: new Set(), uniqueBuildings: new Set(), uniqueTechs: new Set(),
    techs: [], researched: new Set(), safeLeg: () => true, budget: new OrderBudget(view, rules, []) };
}

describe('campaign response', () => {
  it('keeps a funded advance with an adequate screen and delays it against an uncovered raid', () => {
    const knights = Array.from({ length: 6 }, (_, i) => ({
      ...unit(90 + i, 'knight', 19_000, 14_000 + 300 * i, 1), action: 'attacking' as const,
    }));
    const memory = new ScoutMemory();
    const campaign = new AdaptiveCampaign();
    const age = registry.ages.get('castle')!;
    const light = campaign.plan(frame(0, line, workers, knights.slice(0, 1)), memory, age, false);
    expect(light.priority).toBe('develop');
    expect(light.screen?.ids.length).toBeGreaterThan(0);
    expect(light.postponeAge).toBe(false);
    const heavy = campaign.plan(frame(10, line, workers, knights), memory, age, false);
    expect(heavy.priority).toBe('defend');
    expect(heavy.postponeAge).toBe(true);
    expect(heavy.holdOffensive).toBe(true);
    const moving = knights.map(foe => ({ ...foe, action: 'moving' as const }));
    const pause = campaign.plan(frame(4 * SIM_TPS, line, workers, moving), memory, age, false);
    expect(pause.holdOffensive).toBe(true);
    const withdrawing = campaign.plan(frame(6 * SIM_TPS, line, workers, []), memory, age, false);
    expect(withdrawing.holdOffensive).toBe(true);
    const clear = campaign.plan(frame(10 * SIM_TPS, line, workers, []), memory, age, false);
    expect(clear.holdOffensive).toBe(false);
  });

  it('drops a stalled objective and chooses a freshly exposed alternative', () => {
    const tower = { ...unit(90, 'outpost', 44_000, 44_000, 1), lastSeenTick: 0 };
    const villager = { ...unit(91, 'villager', 48_000, 39_000, 1), lastSeenTick: 16 * SIM_TPS };
    const memory = new ScoutMemory();
    memory.campaignObjective = tower;
    memory.contacts = [tower, villager];
    const campaign = new AdaptiveCampaign();
    const open = frame(0, line, workers, [tower]);
    const initial = campaign.plan(open, memory, undefined, false);
    expect(initial.objective?.id).toBe(tower.id);
    open.budget.issue({ type: 'attack_move', playerId: 0, entityIds: line.map(u => u.id), target: tower });
    campaign.record(open);
    const next = campaign.plan(frame(16 * SIM_TPS, line, workers, [tower, villager]), memory, undefined, false);
    expect(next.objective?.id).toBe(villager.id);
    expect(next.holdOffensive).toBe(false);
  });

  it('lets hard recall its army under a heavy raid while retaining its standing attack objective', () => {
    const knights = Array.from({ length: 6 }, (_, i) => ({
      ...unit(100 + i, 'knight', 19_000, 14_000 + 300 * i, 1), action: 'attacking' as const,
    }));
    const memory = new ScoutMemory();
    memory.campaignObjective = { ...unit(90, 'market', 40_000, 30_000, 1), lastSeenTick: 0 };
    const campaign = new AdaptiveCampaign(false);
    const age = registry.ages.get('castle')!;
    const light = campaign.plan(frame(0, line, workers, knights.slice(0, 1)), memory, age, false);
    expect(light).toMatchObject({ holdOffensive: false, postponeAge: false });
    const heavy = campaign.plan(frame(20, line, workers, knights), memory, age, false);
    expect(heavy).toMatchObject({ priority: 'defend', holdOffensive: true, postponeAge: false });
    expect(heavy.objective).toBeUndefined();
    expect(memory.campaignObjective.id).toBe(90);
  });
});

it('defends exposed workers on standard with nearby troops while the distant column stays free', () => {
  const miner = { ...unit(10, 'villager', 27_000, 15_000), action: 'gathering' as const };
  const knight = unit(90, 'knight', 28_500, 15_000, 1);
  const guards = line.map(u => ({ ...u, x: 24_000 }));
  const distant = unit(52, 'spearman', 40_000, 15_000);
  const threats = [knight];
  for (const level of ['casual', 'standard'] as const) {
    const f = frame(0, [...guards, distant], [miner], threats);
    f.rules = DIFFICULTIES[level];
    f.budget = new OrderBudget(f.view, f.rules, []);
    new TacticalMicro().defend(f, new ScoutMemory(), []);
    const orders = f.budget.commands.filter(c => c.type === 'attack_target' && c.targetEntityId === knight.id);
    const interceptors = orders.flatMap(c => c.entityIds).sort((a, b) => a - b);
    expect(interceptors).toEqual(level === 'standard' ? guards.map(u => u.id) : []);
    expect(f.budget.available(distant.id)).toBe(true);
  }
});

it('keeps two fresh casual guards near town while the other troops march', () => {
  const troops = Array.from({ length: 12 }, (_, i) => unit(40 + i, 'spearman', 15_000 + i * 350, 15_000));
  const foe = { ...unit(90, 'market', 42_000, 15_000, 1), lastSeenTick: 0 };
  const f = frame(0, troops, workers, [foe]);
  f.rules = DIFFICULTIES.casual;
  f.budget = new OrderBudget(f.view, f.rules, []);
  const memory = new ScoutMemory();
  memory.contacts = [foe];
  new TacticalMicro().maneuver(f, memory, 'pressure');
  const marching = f.budget.commands.flatMap(c => c.type === 'move' || c.type === 'attack_move' ? c.entityIds : []);
  expect(marching.length).toBeGreaterThanOrEqual(2);
  expect(marching).not.toContain(40);
  expect(marching).not.toContain(41);
  expect([f.budget.available(40), f.budget.available(41)]).toEqual([false, false]);
});

it('keeps hard able to recall under contact while respecting the rolling action cap', () => {
  const { view } = frame(100, line, workers, [unit(90, 'knight', 19_000, 14_000, 1)]);
  const rules = DIFFICULTIES.hard;
  const history = Array<number>(rules.apm - 4).fill(99);
  const tactical = Array<number>(Math.ceil(rules.apm * 2 / 3)).fill(99);
  const budget = new OrderBudget(view, rules, history, tactical);
  budget.useTacticalLane(0);
  expect(budget.canIssueOrder()).toBe(false);
  budget.spendEmergencyReserve(true);
  for (let i = 0; i < 4; i++) {
    expect(budget.issue({ type: 'move', playerId: 0, entityIds: [10 + i], target: home })).toBe(true);
  }
  expect(history).toHaveLength(rules.apm);
  expect(budget.canIssueOrder()).toBe(false);
});

it('fires together, withdraws after the volley, and preserves the withdrawal order', () => {
  const bows = [unit(40, 'archer', 18_000, 15_000), unit(41, 'archer', 18_000, 15_500)];
  const foe = unit(80, 'spearman', 20_500, 15_000, 1);
  const squads = new SquadSkirmish();
  const observe = (tick: number, cooldown: number) => {
    const troop = bows.map(b => ({ ...b, attackCooldownTicks: cooldown }));
    const f = frame(tick, troop, workers, [foe]);
    squads.run(f, troop, {
      focus: (units, target) => { f.budget.issue({
        type: 'attack_target', playerId: 0, entityIds: units.map(u => u.id), targetEntityId: target.id,
      }); },
      move: (units, _key, target, formation) => f.budget.issue({
        type: 'move', playerId: 0, entityIds: units.map(u => u.id), target, formation,
      }),
    });
    return f;
  };
  expect(observe(20, 0).budget.commands).toMatchObject([{ type: 'attack_target', entityIds: [40, 41] }]);
  const afterVolley = observe(30, 20);
  expect(afterVolley.budget.commands).toMatchObject([{ type: 'move', entityIds: [40, 41] }]);
  expect(afterVolley.budget.commands[0]).toHaveProperty('target.x', expect.any(Number));
  const inTransit = observe(40, 0);
  expect(inTransit.budget.commands).toHaveLength(0);
  expect(inTransit.budget.available(40)).toBe(false);
});

it('reseats stalled construction crews on a resource while leaving advancing work in place', () => {
  const stalledBuilding = { ...unit(90, 'house', 16_500, 15_500), constructionProgress: 0.2 };
  const advancingBuilding = { ...unit(91, 'house', 17_500, 15_500), constructionProgress: 0.2 };
  const builders = workers.slice(0, 7).map((w, i) => ({
    ...w, action: 'building' as const, workTargetId: i < 6 ? stalledBuilding.id : advancingBuilding.id,
  }));
  const berries = { ...unit(200, 'berry_bush', 16_000, 11_000, -1), resourceRemaining: 200 };
  const source: Source = { x: berries.x, y: berries.y, node: berries, type: 'food', depotId: home.id,
    capacity: 6, haul: 4000, haul2: 4000 ** 2, farm: false, circular: true, faceRadius: 750,
    productivity: 100, yieldBonus: 0, ratePct: 100 };
  const recovery = new HarvestRecovery();
  const start = frame(0, [], builders, [], [home, stalledBuilding, advancingBuilding]);
  expect(recovery.observe(start)).toBe(false);
  const next = frame(10 * SIM_TPS, [], builders, [],
    [home, stalledBuilding, { ...advancingBuilding, constructionProgress: 0.7 }]);
  expect(recovery.observe(next)).toBe(true);
  const resumed: number[] = [];
  expect(recovery.recover(next, () => [source], worker => resumed.push(worker.id))).toBe(true);
  expect(resumed).toEqual([10, 11, 12, 13]);
  expect(next.budget.commands).toMatchObject([{ type: 'gather', resourceEntityId: berries.id, entityIds: resumed }]);
  expect(next.budget.available(16)).toBe(true);
  const pending = frame(11 * SIM_TPS, [], builders, [], [home, stalledBuilding, advancingBuilding]);
  expect(recovery.recover(pending, () => [source], worker => resumed.push(worker.id))).toBe(true);
  expect(pending.budget.commands).toHaveLength(0);
});
