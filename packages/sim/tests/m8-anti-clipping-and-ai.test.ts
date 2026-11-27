import { describe, expect, it } from 'vitest';
import {
  GAIA_PLAYER_ID, type MapDocument, type PlayerView, type Vec2i, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES } from '../src/ai/ai-context.js';
import { StarterAIController } from '../src/ai/starter-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

function field() {
  const size = 40;
  const map: MapDocument = {
    formatVersion: 1, id: 'm8-field', name: 'Field', templateId: 'open_plains', seed: 71,
    width: size, height: size, terrain: Array(size * size).fill('grass'),
    elevation: Array(size * size).fill(1), playerStarts: [], placements: [], triggers: [],
  };
  return new SimEngine(registry, { seed: map.seed, map, players: [0, 1].map(playerId => ({
    playerId, name: String(playerId), civId: 'aegis_kingdom', team: playerId, colorIndex: playerId, isAI: false,
  })) });
}

// Check positions against the building's actual faces, independently of navigation's target choice.
function edgeSq(unit: Vec2i, building: Vec2i & { defId: string }) {
  const footprint = registry.getEntity(building.defId).footprint;
  const dx = Math.max(0, Math.abs(unit.x - building.x) - footprint.tilesX! * 500);
  const dy = Math.max(0, Math.abs(unit.y - building.y) - footprint.tilesY! * 500);
  return dx * dx + dy * dy;
}

function observed(id: number, defId: string, x: number, y: number, ownerId = 0): VisibleEntityView {
  const maxHp = registry.getEntity(defId).health?.maxHp ?? 100;
  return { id, defId, ownerId, x, y, hp: maxHp, maxHp, action: 'idle' };
}

const home = observed(1, 'town_center', 11000, 11000);
function seat(own: VisibleEntityView[], enemies: VisibleEntityView[] = []): PlayerView {
  return {
    playerId: 0, civId: 'aegis_kingdom', age: 'castle', tick: 0, exploredRatio: 0.5,
    resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: own.length, populationCap: 80,
    mapWidth: 48, mapHeight: 48, ownEntities: own, visibleEnemies: enemies, visibleResources: [],
  };
}

describe('M8 physical contact', () => {
  it('reserves separate berths for distant miners and avoids a newly arrived body before docking', () => {
    const sim = field();
    const mine = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 24, 15, true);
    const miners = [4, 6].map(x => sim.spawnEntityAtTile('villager', 0, x, 15, true));
    const ids = miners.map(worker => worker.id);
    const harvest = () => sim.step([{ type: 'gather', playerId: 0, entityIds: ids, resourceEntityId: mine.id }]);
    const radius = sim.getDefForEntity(miners[0]!).footprint.radiusMilli!;
    harvest();
    const firstBerth = miners[0]!.waypoints.at(-1)!;
    expect(sq(firstBerth, miners[1]!.waypoints.at(-1)!)).toBeGreaterThanOrEqual((2 * radius) ** 2);

    sim.step([{ type: 'stop', playerId: 0, entityIds: ids }]);
    const rider = sim.spawnEntityAtTile('knight', 0, 24, 15, true);
    Object.assign(rider, firstBerth);
    harvest();
    const clearance = radius + sim.getDefForEntity(rider).footprint.radiusMilli!;
    for (const worker of miners) expect(sq(worker.waypoints.at(-1)!, firstBerth)).toBeGreaterThanOrEqual(clearance ** 2);
  });

  it('separates two idle knights pinned against a wall with bounded steps and a stable resting pose', () => {
    const sim = field();
    const wall = sim.spawnEntityAtTile('stone_wall', 0, 12, 12, true);
    const twins = [0, 1].map(() => sim.spawnEntityAtTile('knight', 0, 11, 12, true));
    const def = registry.getEntity('knight');
    const radius = def.footprint.radiusMilli!;
    for (const u of twins) u.x = 12000 - radius; // Exactly touching the west face.
    const positions = () => twins.map(({ x, y }) => ({ x, y }));
    let closest = Infinity, longestStep = 0;
    for (let t = 0; t < 80; t++) {
      const before = positions();
      sim.step();
      twins.forEach((u, i) => {
        closest = Math.min(closest, edgeSq(u, wall));
        longestStep = Math.max(longestStep, sq(u, before[i]!));
      });
    }
    expect(closest).toBeGreaterThanOrEqual(radius ** 2);
    expect(longestStep).toBeLessThanOrEqual(def.locomotion!.speedMilliPerTick ** 2);
    expect(sq(twins[0]!, twins[1]!)).toBeGreaterThanOrEqual((2 * radius) ** 2);
    const settled = positions();
    for (let t = 0; t < 20; t++) sim.step();
    expect(positions()).toEqual(settled);
  });

  it.each(['knight', 'battering_ram'])('%s reaches and strikes the near corner of a town center from outside its body', defId => {
    const sim = field();
    // Both attackers can see the center tile from here, including the short-sighted ram.
    const unit = sim.spawnEntityAtTile(defId, 0, 15, 14, true);
    const target = sim.spawnEntityAtTile('town_center', 1, 16, 16, true);
    target.stance = 'no_attack';
    const radius = registry.getEntity(defId).footprint.radiusMilli!;
    const hp = target.hp;
    let nearest = Infinity;
    for (let t = 0; t < 300 && target.hp === hp; t++) {
      sim.step(t === 0 ? [{ type: 'attack_target', playerId: 0, entityIds: [unit.id], targetEntityId: target.id }] : []);
      nearest = Math.min(nearest, edgeSq(unit, target));
    }
    expect(target.hp).toBeLessThan(hp);
    expect(nearest).toBeGreaterThanOrEqual((radius + 80) ** 2);
  });

  it('lets sheep and deer graze beside a house and a walkable farm while keeping their entire body outside', () => {
    const sim = field();
    const buildings = [
      sim.spawnEntityAtTile('house', 0, 10, 10, true),
      sim.spawnEntityAtTile('farm', 0, 20, 20, true),
    ];
    const animals = [
      sim.spawnEntityAtTile('sheep', GAIA_PLAYER_ID, 9, 10, true),
      sim.spawnEntityAtTile('deer', GAIA_PLAYER_ID, 19, 20, true),
    ];
    const moves = [0, 0];
    const minimum = [Infinity, Infinity];
    for (let t = 0; t < 500; t++) {
      const before = animals.map(({ x, y }) => ({ x, y }));
      sim.step();
      for (const [i, animal] of animals.entries()) {
        if (sq(animal, before[i]!)) moves[i]!++;
        const building = buildings[i]!;
        minimum[i] = Math.min(minimum[i]!, edgeSq(animal, building),
          ...animal.waypoints.map(goal => edgeSq(goal, building)));
      }
    }
    expect(Math.min(...moves)).toBeGreaterThan(20);
    expect(Math.min(...minimum)).toBeGreaterThanOrEqual(380 ** 2);
  });
});

describe('M8 decisions from the fog-filtered player view', () => {
  it('repairs a damaged town center with nearby villagers and withholds the repair crew under attack', () => {
    const damaged = { ...home, hp: Math.trunc(home.maxHp / 2) };
    const locals = [observed(2, 'villager', 8500, 11000), observed(3, 'villager', 8300, 11000)];
    const own = [damaged, ...locals, observed(4, 'villager', 24000, 9000)];
    function repairs(enemies: VisibleEntityView[]) {
      const ai = new StarterAIController('hard', registry);
      const view = seat(own, enemies);
      view.resources = { food: 0, gold: 0, wood: 100, stone: 60 };
      return ai.decide(view).filter(cmd => cmd.type === 'repair');
    }
    const commands = repairs([]);
    expect(commands.map(c => c.targetEntityId)).toContain(damaged.id);
    const crew = commands.flatMap(c => c.entityIds);
    expect(crew.length).toBeGreaterThanOrEqual(1);
    expect(crew.length).toBeLessThanOrEqual(2);
    expect(crew.every(id => locals.some(u => u.id === id))).toBe(true);
    expect(repairs([observed(91, 'knight', 8500, 10900, 1)])).toHaveLength(0);
  });

  it('a supplied standard controller expands to a second TC in Castle Age and defers expansion near raiders', () => {
    const workers = Array.from({ length: 22 }, (_, i) =>
      observed(10 + i, 'villager', 7000 + (i % 8) * 1400, 14900 + Math.floor(i / 8) * 1000));
    const own = [home, observed(2, 'house', 4000, 10000), observed(3, 'barracks', 12500, 4500),
      observed(4, 'archery_range', 21500, 12500), observed(5, 'stable', 6500, 4500), ...workers];
    function orders(age: PlayerView['age'], enemies: VisibleEntityView[]) {
      const ai = new StarterAIController('standard', registry);
      const view = seat(own, enemies);
      view.age = age;
      view.resources = { food: 1500, wood: 1500, gold: 800, stone: 1000 };
      return Array.from({ length: 6 }, (_, i) =>
        ai.decide({ ...view, tick: i * DIFFICULTIES.standard.cadence })).flat()
        .filter(c => c.type === 'build' && c.buildingDefId === 'town_center');
    }
    expect(orders('castle', []).length).toBeGreaterThan(0);
    expect(orders('feudal', [])).toHaveLength(0);
    expect(orders('castle', [observed(90, 'knight', 14000, 12000, 1)])).toHaveLength(0);
  });

  it('places an emergency farm within the food drop-off influence circle, clear of the TC footprint', () => {
    const ai = new StarterAIController('standard', registry);
    const view = seat([home, observed(2, 'villager', 14500, 12500)]);
    view.age = 'dark';
    view.resources.wood = registry.getEntity('farm').cost!.wood;
    const commands = Array.from({ length: 4 }, (_, i) =>
      ai.decide({ ...view, tick: i * DIFFICULTIES.standard.cadence })).flat();
    const farm = commands.filter(c => c.type === 'build').find(c => c.buildingDefId === 'farm');
    expect(farm).toBeDefined();
    const half = registry.getEntity('farm').footprint.tilesX! * 500;
    const center = { x: 1000 * farm!.tileX + half, y: 1000 * farm!.tileY + half };
    expect(sq(center, home)).toBeLessThanOrEqual(4500 ** 2);
    expect(Math.max(Math.abs(center.x - home.x), Math.abs(center.y - home.y))).toBeGreaterThanOrEqual(2000 + half);
  });

  it('reassigns a working lumberjack to a newly scouted gold deposit during a stockpile imbalance', () => {
    const ai = new StarterAIController('hard', registry);
    const workers = [0, 1].map(i => observed(11 + i, 'villager', 14800, 10500 + 600 * i));
    const trees = [0, 1].map(i => ({ ...observed(31 + i, 'pine_tree', 15500, 10500 + 1000 * i, GAIA_PLAYER_ID),
      resourceRemaining: 100 }));
    const ore = { ...observed(35, 'gold_mine', 14500, 14500, GAIA_PLAYER_ID), resourceRemaining: 500 };
    const view = seat([home, ...workers]);
    view.age = 'feudal';
    const start = ai.decide({ ...view, visibleResources: trees });
    const cutters = start.filter(c => c.type === 'gather').flatMap(c => c.entityIds);
    expect([...cutters].sort()).toEqual(workers.map(w => w.id));
    workers.forEach(w => { w.action = 'gathering'; });
    view.resources = { food: 2000, wood: 1600, gold: 0, stone: 0 };
    const orders = Array.from({ length: 9 }, (_, i) => ai.decide({
      ...view, tick: (i + 1) * DIFFICULTIES.hard.cadence, visibleResources: [...trees, ore],
    })).flat();
    expect(orders.some(c => c.type === 'gather' && c.resourceEntityId === ore.id &&
      c.entityIds.some(id => cutters.includes(id)))).toBe(true);
  });

  it('uses each matching combat effect with a renamed ability ID and respects cooldown and difficulty', () => {
    const renamed = new ContentRegistry([{ ...BASE_CONTENT_PACK, abilities:
      BASE_CONTENT_PACK.abilities.map(a => ({ ...a, id: 'test_' + a.id })) }]);
    for (const [defId, abilityId] of [['spearman', 'shield_wall'], ['knight', 'forced_march'], ['archer', 'volley_salvo']] as const) {
      const troops = Array.from({ length: 4 }, (_, i) => observed(10 + i, defId, 23000 + i * 200, 17000));
      const enemies = [observed(80, 'archer', 25500, 17100, 1), observed(81, 'archer', 25700, 17100, 1)];
      troops.forEach(u => { u.action = 'attacking'; });
      const view = seat([home, ...troops], enemies);
      const ai = new StarterAIController('hard', renamed);
      const casts = ai.decide(view).filter(c => c.type === 'use_ability');
      expect(casts.map(c => c.abilityId), defId).toContain('test_' + abilityId);
      const used = new Set(casts.flatMap(c => c.entityIds));
      expect([...used].every(id => troops.some(u => u.id === id))).toBe(true);
      const next = ai.decide({ ...view, tick: DIFFICULTIES.hard.cadence }).filter(c => c.type === 'use_ability');
      expect(next.flatMap(c => c.entityIds).some(id => used.has(id))).toBe(false);
      expect(new StarterAIController('standard', renamed).decide(view).some(c => c.type === 'use_ability')).toBe(false);
    }
  });

  it('withdraws an outnumbered field detachment from a visible tower with no siege cover', () => {
    const troops = [0, 1, 2].map(i => observed(10 + i, 'spearman', 27000, 18000 + i * 400));
    const tower = observed(80, 'watch_tower', 30000, 18000, 1);
    const guards = Array.from({ length: 9 }, (_, i) => observed(81 + i, 'knight', 28400 + i * 200, 18500, 1));
    const orders = new StarterAIController('hard', registry).decide(seat([home, ...troops], [tower, ...guards]));
    const escaped = orders.filter(c => c.type === 'move').flatMap(c =>
      troops.filter(u => c.entityIds.includes(u.id) && sq(c.target, tower) > sq(u, tower)).map(u => u.id));
    expect(new Set(escaped).size).toBe(troops.length);
    expect(orders.some(c => c.type === 'attack_target' || c.type === 'attack_move')).toBe(false);
  });

  it('stages a lone reinforcement after the first wave departs and releases the next wave together', () => {
    const ai = new StarterAIController('hard', registry);
    const waveSize = DIFFICULTIES.hard.attackSize;
    const first = Array.from({ length: waveSize }, (_, i) => observed(10 + i, 'spearman', 19000, 11000 + 400 * i));
    const goal = observed(90, 'house', 36500, 11000, 1);
    const view = seat([home, ...first], [goal]);
    const starts = ai.decide(view).filter(c => c.type === 'attack_move').flatMap(c => c.entityIds);
    expect(starts.sort()).toEqual(first.map(u => u.id));
    const recruit = observed(20, 'spearman', 12200, 14400);
    const orders = ai.decide({ ...view, ownEntities: [...view.ownEntities, recruit], tick: DIFFICULTIES.hard.cadence });
    const muster = orders.filter(c => c.type === 'move').find(c => c.entityIds.includes(recruit.id));
    expect(muster).toBeDefined();
    expect(muster!.target.x).toBeGreaterThan(home.x);
    expect(muster!.target.x).toBeLessThan(goal.x);
    expect(orders.some(c => (c.type === 'attack_move' || c.type === 'attack_target') && c.entityIds.includes(recruit.id))).toBe(false);
    const second = Array.from({ length: waveSize }, (_, i) =>
      observed(recruit.id + i, 'spearman', muster!.target.x, muster!.target.y + i * 400));
    const released = ai.decide({ ...view, tick: 2 * DIFFICULTIES.hard.cadence,
      ownEntities: [...view.ownEntities, ...second] }).filter(c => c.type === 'attack_move').flatMap(c => c.entityIds);
    expect(second.every(u => released.includes(u.id))).toBe(true);
  });
});
