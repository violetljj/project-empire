import { readdirSync, readFileSync } from 'node:fs';
import { dirname, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';
import { describe, expect, it } from 'vitest';
import {
  AGE_ORDER, FogState, GAIA_PLAYER_ID, MILLI_TILE, SIM_TPS,
  type AIDifficulty, type MapDocument, type PlayerView, type SimCommand, type Vec2i,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';
import { StarterAIController } from '../src/ai/starter-ai.js';
import { DIFFICULTIES } from '../src/ai/ai-context.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

// Identical, horizontally mirrored resource access isolates the AI from RMS changes.
// Both sides use the same civilization, normal costs, gathering speeds and build times.
function plains(): MapDocument {
  const width = 48;
  const height = 40;
  const map: MapDocument = {
    formatVersion: 1, id: 'ai_duel', name: 'AI duel', templateId: 'open_plains', seed: 303,
    width, height, terrain: Array(width * height).fill('grass'),
    elevation: Array(width * height).fill(1), triggers: [], placements: [],
    playerStarts: [{ playerIndex: 0, tileX: 10, tileY: 20 }, { playerIndex: 1, tileX: 38, tileY: 20 }],
  };
  for (const start of map.playerStarts) {
    const direction = start.playerIndex === 0 ? 1 : -1;
    for (const [defId, dx, dy, count] of [
      ['berry_bush', 3, 4, 8], ['sheep', 3, -4, 4], ['deer', 8, -4, 4],
      ['pine_tree', -5, 4, 16], ['gold_mine', 3, 8, 4], ['stone_mine', -4, -5, 4],
    ] as const) {
      for (let i = 0; i < count; i++) {
        map.placements.push({
          defId, ownerId: GAIA_PLAYER_ID, facingMilliDeg: 0,
          tileX: start.tileX + direction * (dx + Math.floor(i / 4)) - Number(direction < 0),
          tileY: start.tileY + dy + i % 4,
        });
      }
    }
  }
  return map;
}

function match(levels: readonly AIDifficulty[], map = plains()) {
  return new SimEngine(registry, {
    seed: map.seed, map,
    players: levels.map((aiDifficulty, playerId) => ({
      playerId, name: `P${playerId}`, civId: 'aegis_kingdom', team: playerId,
      colorIndex: playerId, isAI: true, aiDifficulty,
    })),
  });
}

const distance = (a: Vec2i, b: Vec2i) => Math.hypot(a.x - b.x, a.y - b.y);

function auditCommands(view: PlayerView, commands: readonly SimCommand[], engine: SimEngine) {
  const owns = (id: number) => view.ownEntities.some(e => e.id === id);
  for (const cmd of commands) {
    expect(cmd.playerId).toBe(view.playerId);
    if ('entityIds' in cmd) expect(cmd.entityIds.every(owns)).toBe(true);
    if ('buildingId' in cmd) expect(owns(cmd.buildingId)).toBe(true);
    if (cmd.type === 'attack_target') {
      expect(view.visibleEnemies.some(e => e.id === cmd.targetEntityId)).toBe(true);
    }
    if (cmd.type === 'gather') {
      expect([...view.ownEntities, ...view.visibleResources].some(
        e => e.id === cmd.resourceEntityId &&
          ((e.resourceRemaining ?? 0) > 0 || (e.ownerId === view.playerId && (e.constructionProgress ?? 1) < 1)),
      )).toBe(true);
    }
    if (cmd.type === 'build') {
      expect(cmd.builderIds.every(owns)).toBe(true);
      const footprint = registry.getEntity(cmd.buildingDefId).footprint;
      const grid = engine.fog.getTeamGrid(engine.players.get(view.playerId)!.team);
      for (let y = cmd.tileY; y < cmd.tileY + (footprint.tilesY ?? 1); y++) {
        for (let x = cmd.tileX; x < cmd.tileX + (footprint.tilesX ?? 1); x++) {
          expect(x).toBeGreaterThanOrEqual(0);
          expect(y).toBeGreaterThanOrEqual(0);
          expect(x).toBeLessThan(view.mapWidth);
          expect(y).toBeLessThan(view.mapHeight);
          expect(grid[y * view.mapWidth + x]).toBeGreaterThan(FogState.UNEXPLORED);
        }
      }
    }
  }
}

describe('hierarchical AI', () => {
  it('delivers food and timber without a prolonged housing block in the open-plains arena opening', () => {
    const seed = 1000;
    const map = generateStarterMap({ templateId: 'open_plains', seed, width: 64, height: 64, playerCount: 2 });
    const sim = new SimEngine(registry, { seed, map, players: ['aegis_kingdom', 'steppe_khanate'].map((civId, playerId) => ({
      playerId, civId, team: playerId, colorIndex: playerId, name: `P${playerId}`, isAI: true,
      aiDifficulty: playerId === 0 ? 'grandmaster' : 'casual',
    })) });
    const town = [...sim.entities.values()].find(e => e.ownerId === 0 && sim.getDefForEntity(e).production?.canAdvanceAge)!;
    const player = sim.players.get(0)!;
    let food = 0, wood = 0, housingIdle = 0;
    for (let tick = 0; tick < 3 * 60 * SIM_TPS; tick++) {
      const returning = [...sim.entities.values()].filter(e => e.ownerId === 0 && e.action === 'returning' && e.carryAmount > 0)
        .map(e => ({ e, type: e.carryType, load: e.carryAmount }));
      sim.step();
      for (const { e, type, load } of returning) {
        if (e.carryAmount || e.carryType !== type) continue;
        if (type === 'food') food += load;
        if (type === 'wood') wood += load;
      }
      if (!town.productionQueue.length && player.population === player.populationCap) housingIdle++;
    }
    // The reported regression produced 210 food / 30 wood and spent 870 ticks blocked.
    // Starting resources, edict grants and purchases are excluded from these totals.
    expect(food).toBeGreaterThan(210);
    expect(wood).toBeGreaterThan(30);
    expect(food + wood).toBeGreaterThanOrEqual(300);
    expect(housingIdle).toBeLessThan(10 * SIM_TPS);
  }, 30_000);

  it('isolates controller imports from the engine, world, map generator and fog grid', () => {
    const root = fileURLToPath(new URL('../src/ai/', import.meta.url));
    for (const file of readdirSync(root, { recursive: true, encoding: 'utf8' }).filter(f => f.endsWith('.ts'))) {
      const path = resolve(root, file);
      const { importedFiles } = ts.preProcessFile(readFileSync(path, 'utf8'));
      for (const imported of importedFiles) {
        const module = imported.fileName;
        if (module.startsWith('.')) {
          expect(relative(root, resolve(dirname(path), module)).split(sep)[0], file).not.toBe('..');
        } else {
          expect(['@empire/contracts', '@empire/math', '@empire/data'], file).toContain(module);
        }
      }
    }
  });

  it('produces identical decisions when only unobserved enemy locations differ', () => {
    const map = plains();
    const other = structuredClone(map);
    other.playerStarts[1]!.tileY = 8;
    const a = match(['hard', 'casual'], map);
    const b = match(['hard', 'casual'], other);
    const aLog: SimCommand[] = [];
    const bLog: SimCommand[] = [];
    for (const [engine, log] of [[a, aLog], [b, bLog]] as const) {
      const ai = engine.aiControllers.get(0)!;
      expect(ai).toBeInstanceOf(StarterAIController);
      engine.setAIController(0, {
        id: ai.id, difficulty: ai.difficulty,
        decide(view) {
          expect(view.visibleEnemies).toHaveLength(0);
          const commands = ai.decide(view);
          log.push(...commands);
          return commands;
        },
      });
      for (let tick = 0; tick < 64; tick++) engine.step();
    }
    expect(a.getPlayerView(1).ownEntities[0]!.y).not.toBe(b.getPlayerView(1).ownEntities[0]!.y);
    expect(aLog.length).toBeGreaterThan(0);
    expect(aLog).toEqual(bLog);
  });

  it('switches range production to an armor-class counter after the scout loses sight', () => {
    function rangeOrder(enemyDef: string) {
      const ai = new StarterAIController('hard');
      const base = match(['hard', 'casual']).getPlayerView(0);
      const home = base.ownEntities.find(e => e.defId === 'town_center')!;
      const scout = base.ownEntities.find(e => e.defId === 'scout_cavalry')!;
      const range = { ...home, id: 1000, defId: 'archery_range', x: home.x - 4500 };
      const enemy = { ...scout, defId: enemyDef, ownerId: 1, id: 2000, x: 40000, y: 10000 };
      const view: PlayerView = {
        ...base, age: 'feudal', populationCap: 20, resources: { food: 0, wood: 0, gold: 0, stone: 0 },
        ownEntities: [home, range, { ...scout, x: enemy.x - 4000, y: enemy.y }],
        visibleEnemies: [enemy], visibleResources: [],
      };
      ai.decide(view);
      // A later observation, after the scout rode home and the stockpile recovered.
      for (let tick = 240; tick <= 440; tick++) {
        const commands = ai.decide({
          ...view, tick, ownEntities: [home, range, scout], visibleEnemies: [],
          resources: { food: 500, wood: 500, gold: 500, stone: 0 },
        });
        for (const cmd of commands) {
          if (cmd.type === 'attack_target') throw new Error('Entity lock on a hidden contact');
          if (cmd.type === 'train' && cmd.buildingId === range.id) return cmd.unitDefId;
        }
      }
      throw new Error('The idle, supplied archery range did not train a unit');
    }
    expect(rangeOrder('archer')).toBe('skirmisher');
    expect(rangeOrder('scout_cavalry')).not.toBe('skirmisher');
  });

  it('orders each of the three age advances exactly once after the buildings and stockpile are ready', () => {
    const ai = new StarterAIController('standard');
    const cadence = DIFFICULTIES.standard.cadence;
    const start = match(['standard', 'casual']).getPlayerView(0);
    const home = start.ownEntities.find(e => e.defId === 'town_center')!;
    const villager = start.ownEntities.find(e => e.defId === 'villager')!;
    const workers = Array.from({ length: 24 }, (_, i) => ({
      ...villager, id: 2000 + i, x: 4000 + (i % 8) * 1000, y: 28000 + Math.floor(i / 8) * 1000,
    }));
    const view: PlayerView = { ...start, population: workers.length, visibleEnemies: [], visibleResources: [] };
    const buildings = [home];
    let tick = 0;
    function advances(at: number) {
      return ai.decide({ ...view, tick: at, ownEntities: [...buildings, ...workers] })
        .filter(command => command.type === 'advance_age');
    }
    for (const [age, next, required] of [
      ['dark', 'feudal', ['house']],
      ['feudal', 'castle', ['archery_range', 'stable']],
      ['castle', 'imperial', ['siege_workshop', 'university']],
    ] as const) {
      view.age = age;
      const { advanceCost, advanceTicks } = registry.getAge(next);
      view.resources = { ...advanceCost };
      for (const defId of required) {
        // Before the last completion there are too few completed previous-age buildings.
        expect(advances(tick)).toHaveLength(0);
        tick += cadence;
        buildings.push({ ...home, defId, id: 3000 + buildings.length, x: 4000 + buildings.length * 4500, y: 13000 });
      }
      view.resources = { ...advanceCost, food: advanceCost.food - 1 };
      expect(advances(tick)).toHaveLength(0);
      tick += cadence;
      view.resources = { ...advanceCost };
      const militaryBranch = registry.getAge(next).branches.find(branch => branch.focus === 'military')!;
      expect(advances(tick)).toEqual([{ type: 'advance_age', playerId: 0, buildingId: home.id,
        targetAge: next, branchId: militaryBranch.id }]);
      // Keep showing sufficient funds while the town center is busy, including the final decision before completion.
      const duration = Math.ceil(advanceTicks / cadence) * cadence;
      for (const offset of [cadence, Math.floor(duration / cadence / 2) * cadence, duration - cadence]) {
        expect(advances(tick + offset)).toHaveLength(0);
      }
      tick += duration;
    }
    view.age = 'imperial';
    expect(advances(tick)).toHaveLength(0);
  });

  it('enforces all four rolling-minute action limits even when idle workers continually request new jobs', () => {
    const start = match(['standard', 'casual']).getPlayerView(0);
    const home = start.ownEntities.find(e => e.defId === 'town_center')!;
    const villager = start.ownEntities.find(e => e.defId === 'villager')!;
    const workers = Array.from({ length: 16 }, (_, i) => ({ ...villager, id: 1000 + i }));
    const view: PlayerView = {
      ...start, ownEntities: [home, ...workers], resources: { food: 0, wood: 0, gold: 0, stone: 0 },
      population: workers.length, visibleEnemies: [],
    };
    const minute = SIM_TPS * 60;
    for (const level of ['casual', 'standard', 'hard', 'grandmaster'] as const) {
      const ai = new StarterAIController(level);
      const { apm, cadence, burst } = DIFFICULTIES[level];
      const issued: number[] = [];
      let startIndex = 0;
      let peak = 0;
      // Offset the workload from the minute boundary to catch fixed-bucket resets.
      for (let tick = 617; tick < 617 + 2 * minute; tick++) {
        const commands = ai.decide({ ...view, tick });
        if (!commands.length) continue;
        expect(tick % cadence).toBe(0);
        expect(commands.length).toBeLessThanOrEqual(burst);
        for (const _ of commands) issued.push(tick);
        while (issued[startIndex]! <= tick - minute) startIndex++;
        peak = Math.max(peak, issued.length - startIndex);
      }
      expect(peak, level).toBe(apm);
      expect(issued.length, level).toBeGreaterThan(apm);
    }
  });

  it('deposits food and timber, expands housing, completes a barracks and sends trained troops on offense within 15 game minutes', () => {
    const sim = match(['standard', 'casual']);
    const ai = sim.aiControllers.get(0)!;
    const player = sim.players.get(0)!;
    const home = sim.getPlayerView(0).ownEntities.find(e => registry.getEntity(e.defId).production?.canAdvanceAge)!;
    const firstCap = player.populationCap;
    const initial = new Set(sim.getPlayerView(0).ownEntities.map(e => e.id));
    const sightings = new Map<number, Vec2i>();
    let trainedAttacked = false;
    let firstHousePopulation: number | undefined;
    let house = false;
    let barracks = false;
    let foodIncome = 0;
    let woodIncome = 0;
    sim.setAIController(0, {
      id: ai.id, difficulty: ai.difficulty,
      decide(view) {
        const commands = ai.decide(view);
        for (const e of view.visibleEnemies) sightings.set(e.id, { x: e.x, y: e.y });
        auditCommands(view, commands, sim);
        for (const cmd of commands) {
          if (cmd.type === 'build' && cmd.buildingDefId === 'house') firstHousePopulation ??= view.population;
          if (cmd.type !== 'attack_target' && cmd.type !== 'attack_move') continue;
          if (!cmd.entityIds.some(id => !initial.has(id) && view.ownEntities.some(
            e => e.id === id && registry.getEntity(e.defId).tags.includes('military'),
          ))) continue;
          const target = cmd.type === 'attack_target' ? sightings.get(cmd.targetEntityId) : cmd.target;
          if (target && distance(home, target) > 10 * MILLI_TILE &&
              [...sightings.values()].some(pos => distance(pos, target) <= 3 * MILLI_TILE)) {
            trainedAttacked = true;
          }
        }
        return commands;
      },
    });
    for (let tick = 0; tick < 15 * 60 * SIM_TPS; tick++) {
      const { food, wood } = player.resources;
      sim.step();
      // Positive per-tick deltas are a lower bound on actual deposits (orders can spend on the same tick).
      foodIncome += Math.max(0, player.resources.food - food);
      woodIncome += Math.max(0, player.resources.wood - wood);
      if (tick % 100 === 99) {
        for (const e of sim.getRenderSnapshot(0).events) {
          if (e.type !== 'building_completed' || e.ownerId !== 0) continue;
          house ||= e.defId === 'house';
          barracks ||= e.defId === 'barracks';
        }
        if (house && barracks && trainedAttacked && player.population > firstCap &&
            foodIncome >= 50 && woodIncome >= 50) break;
      }
    }
    expect({ house, barracks, trainedAttacked, expanded: player.populationCap > firstCap,
      usedHousing: player.population > firstCap, fed: foodIncome >= 50, logged: woodIncome >= 50 })
      .toEqual({ house: true, barracks: true, trainedAttacked: true, expanded: true,
        usedHousing: true, fed: true, logged: true });
    expect(firstHousePopulation).toBeLessThan(firstCap);
  }, 90_000);

  it('repeats commands and state hashes, and holds a material score lead when grandmaster and casual swap seats', () => {
    const ticks = 6000;
    function play(highSeat: number) {
      const sim = match(highSeat === 0 ? ['grandmaster', 'casual'] : ['casual', 'grandmaster']);
      for (let t = 0; t < ticks; t++) sim.step();
      return { replay: sim.exportReplay(), hash: sim.computeStateHash(),
        high: sim.players.get(highSeat)!.score, low: sim.players.get(1 - highSeat)!.score };
    }
    const west = play(0);
    const east = play(1);
    const repeat = play(0);
    expect(repeat.hash).toBe(west.hash);
    expect(repeat.replay.checksums).toEqual(west.replay.checksums);
    expect(repeat.replay.commandLog).toEqual(west.replay.commandLog);
    expect(west.high).toBeGreaterThan(west.low);
    expect(east.high).toBeGreaterThan(east.low);
    expect(west.high + east.high).toBeGreaterThan((west.low + east.low) * 1.2);
  }, 90_000);
});

// Scenario rules accelerate queues, never alter prices, prerequisites, bans, damage or gathering rates.
// This isolates technology-tree correctness from the separate real-time economy and balance tests above.
function trainingPack(startingFood = 6500) {
  const pack = structuredClone(BASE_CONTENT_PACK);
  for (const civ of pack.civilizations) {
    civ.startingResources = { food: startingFood, wood: 4500, gold: 3500, stone: 1600 };
    for (const stack of civ.startingUnits) {
      if (registry.getEntity(stack.defId).gatherer) stack.count = 12;
    }
  }
  for (const age of pack.ages) age.advanceTicks = Math.ceil(age.advanceTicks / 20);
  for (const def of pack.entities) {
    def.buildTicks = Math.ceil(def.buildTicks / 12);
    def.trainTicks = Math.ceil(def.trainTicks / 8);
  }
  for (const tech of pack.techs) tech.researchTicks = Math.ceil(tech.researchTicks / 8);
  return pack;
}

function trainingEngine(rules: ContentRegistry, civId: string, level: AIDifficulty, fortifiedEnemy = false) {
  const map = plains();
  map.placements = map.placements.filter(p => p.tileX < map.width / 2);
  for (const [defId, tileX, tileY] of [
    ['house', 6, 13], ['house', 9, 13], ['lumber_camp', 2, 23], ['mill', 16, 26],
  ] as const) map.placements.push({ defId, tileX, tileY, ownerId: 0, facingMilliDeg: 0 });
  if (fortifiedEnemy) map.placements.push({ defId: 'stone_wall', tileX: 17, tileY: 20, ownerId: 1, facingMilliDeg: 0 });
  const players = [{
    playerId: 0, name: civId, civId, team: 0, colorIndex: 0, isAI: true, aiDifficulty: level,
  }];
  if (fortifiedEnemy) players.push({ playerId: 1, name: 'Castle garrison', civId, team: 1, colorIndex: 1, isAI: false, aiDifficulty: level });
  const sim = new SimEngine(rules, { seed: map.seed, map, players });
  const ai = new StarterAIController(level, rules);
  const civ = rules.getCivilization(civId);
  const uniqueUnits = new Set([...rules.civilizations.values()].map(c => c.uniqueUnitId));
  const uniqueTechs = new Set([...rules.civilizations.values()].flatMap(c => c.uniqueTechIds));
  sim.setAIController(0, {
    id: ai.id, difficulty: level,
    decide(view) {
      const orders = ai.decide(view);
      for (const cmd of orders) {
        if (cmd.type === 'build' || cmd.type === 'train') {
          const id = cmd.type === 'build' ? cmd.buildingDefId : cmd.unitDefId;
          expect(civ.disabledEntityIds, civId).not.toContain(id);
          expect(AGE_ORDER.indexOf(rules.getEntity(id).age)).toBeLessThanOrEqual(AGE_ORDER.indexOf(view.age));
          if (uniqueUnits.has(id)) expect(id).toBe(civ.uniqueUnitId);
          if (cmd.type === 'train') {
            const building = view.ownEntities.find(e => e.id === cmd.buildingId)!;
            const producer = rules.getEntity(building.defId);
            expect(producer.production?.trainableIds.includes(id) ||
              (producer.tags.includes('castle') && civ.uniqueUnitId === id), id).toBe(true);
          }
        } else if (cmd.type === 'research') {
          const tech = rules.getTech(cmd.techId);
          const building = view.ownEntities.find(e => e.id === cmd.buildingId)!;
          const producer = rules.getEntity(building.defId);
          expect(tech.researchedAtIds.includes(building.defId) ||
            producer.production?.researchableIds.includes(tech.id) ||
            (producer.tags.includes('castle') && civ.uniqueTechIds.includes(tech.id)), tech.id).toBe(true);
          expect(civ.disabledTechIds).not.toContain(tech.id);
          if (uniqueTechs.has(tech.id)) expect(civ.uniqueTechIds).toContain(tech.id);
          expect(AGE_ORDER.indexOf(tech.age)).toBeLessThanOrEqual(AGE_ORDER.indexOf(view.age));
          // The observer sees real completion, including any queue delay. The controller only gets view.
          const completed = sim.players.get(0)!.researchedTechIds;
          expect(completed.has(tech.id)).toBe(false);
          expect(tech.requiresTechIds.every(id => completed.has(id)), tech.id).toBe(true);
        }
      }
      return orders;
    },
  });
  return sim;
}

describe('asymmetric civilization tech trees', () => {
  // Fund the extra building research introduced in M23 alongside the original elite/tech objectives.
  const training = new ContentRegistry([trainingPack(8500)]);
  const civs = [...training.civilizations.keys()].sort();

  it.each(civs)('%s reaches early Castle from Dark on standard and hard with legal orders and repeatable hashes', civId => {
    expect(civs.length).toBeGreaterThanOrEqual(8);
    function run(level: AIDifficulty) {
      const sim = trainingEngine(training, civId, level);
      const player = sim.players.get(0)!;
      const ages = new Set([player.age]);
      let deposits = 0, laterDeposits = 0;
      let castleTick = 0;
      const hasUpgrade = () => [...player.researchedTechIds].some(id => training.getTech(id).age !== 'dark');
      const civ = training.getCivilization(civId);
      const hasElite = () => sim.getPlayerView(0).ownEntities.some(e => e.defId === civ.uniqueUnitId);
      const hasUniqueTech = () => civ.uniqueTechIds.some(id => player.researchedTechIds.has(id));
      for (let t = 0; t < 3600; t++) {
        const stock = { ...player.resources };
        sim.step();
        ages.add(player.age);
        // Demand varies with civilization and the stocked scenario. Count actual returning
        // shipments across all four resources, including income after the first advance.
        for (const key of ['food', 'wood', 'gold', 'stone'] as const) {
          const received = Math.max(0, player.resources[key] - stock[key]);
          deposits += received;
          if (player.age !== 'dark') laterDeposits += received;
        }
        if (!castleTick && player.age === 'castle') castleTick = sim.tick;
        if (t % 32 === 31 && castleTick && sim.tick >= castleTick + 160 && deposits >= 30 && laterDeposits >= 10 &&
            hasUpgrade() && (level === 'standard' || (hasUniqueTech() && hasElite()))) break;
      }
      expect([...ages], level).toEqual(expect.arrayContaining(['dark', 'feudal', 'castle']));
      expect(deposits, level).toBeGreaterThanOrEqual(30);
      expect(laterDeposits, level).toBeGreaterThanOrEqual(10);
      expect(hasUpgrade(), level).toBe(true);
      if (level === 'hard') {
        expect(hasElite(), civ.uniqueUnitId).toBe(true);
        expect(hasUniqueTech(), civ.uniqueTechIds.join('/')).toBe(true);
      }
      const replay = sim.exportReplay();
      return { hash: sim.computeStateHash(), checksums: replay.checksums, orders: replay.commandLog };
    }
    for (const level of ['standard', 'hard'] as const) expect(run(level)).toEqual(run(level));
  }, 60_000);

  it('completes its own elite and castle tech and waits for completed smith prerequisites', () => {
    const pack = trainingPack();
    const civ = pack.civilizations.find(c => c.id === 'aegis_kingdom')!;
    // Keep the stock castle. The engine admits its civilization's unique unit at this producer.
    civ.disabledTechIds.push('scale_mail_armor');
    // Exercise the castle research window at the regular imperial transition speed.
    pack.ages.find(a => a.id === 'imperial')!.advanceTicks = registry.getAge('imperial').advanceTicks;
    const castleTech = civ.uniqueTechIds.find(id => registry.getTech(id).age === 'castle')!;
    const relevant = new Set(['forging', 'iron_casting', 'scale_mail_armor', 'chain_mail_armor', ...civ.uniqueTechIds]);
    pack.techs = pack.techs.filter(tech => relevant.has(tech.id));
    const rules = new ContentRegistry([pack]);
    const sim = trainingEngine(rules, civ.id, 'hard');
    const player = sim.players.get(0)!;
    for (let t = 0; t < 3000; t++) {
      sim.step();
      if (t % 32 === 31 && player.researchedTechIds.has('iron_casting') &&
          player.researchedTechIds.has(castleTech) &&
          sim.getPlayerView(0).ownEntities.some(e => e.defId === civ.uniqueUnitId)) break;
    }
    expect(player.researchedTechIds).toContain('forging');
    expect(player.researchedTechIds).toContain('iron_casting');
    expect(player.researchedTechIds).not.toContain('scale_mail_armor');
    expect(player.researchedTechIds).not.toContain('chain_mail_armor');
    expect(player.researchedTechIds).toContain(castleTech);
    expect(sim.getPlayerView(0).ownEntities.some(e => e.defId === civ.uniqueUnitId)).toBe(true);
  }, 30_000);

  it('restarts a lost smith prerequisite at the replacement before requesting its successor', () => {
    const pack = trainingPack();
    pack.techs = pack.techs.filter(t => ['forging', 'iron_casting'].includes(t.id));
    const rules = new ContentRegistry([pack]);
    const ai = new StarterAIController('hard', rules);
    const base = match(['hard', 'casual']).getPlayerView(0);
    const home = base.ownEntities.find(e => e.defId === 'town_center')!;
    const scout = base.ownEntities.find(e => e.defId === 'scout_cavalry')!;
    const smith = { ...home, id: 500, defId: 'blacksmith' };
    const militia = { ...scout, defId: 'militia' };
    const view: PlayerView = { ...base, age: 'castle', resources: { food: 1000, gold: 1000, wood: 0, stone: 0 },
      ownEntities: [home, militia, smith], visibleEnemies: [], visibleResources: [] };
    const started = () => ai.decide(view).filter(c => c.type === 'research');
    expect(started()).toMatchObject([{ buildingId: smith.id, techId: 'forging' }]);
    view.tick = DIFFICULTIES.hard.cadence;
    view.ownEntities = [home, militia];
    expect(started()).toHaveLength(0);
    const duration = Math.ceil(rules.getTech('forging').researchTicks / DIFFICULTIES.hard.cadence) * DIFFICULTIES.hard.cadence;
    view.tick = duration + DIFFICULTIES.hard.cadence;
    view.ownEntities = [home, militia, { ...smith, id: 501 }];
    expect(started()).toMatchObject([{ buildingId: 501, techId: 'forging' }]);
    view.tick += duration;
    expect(started()).toMatchObject([{ buildingId: 501, techId: 'iron_casting' }]);
  });

  it('builds a siege workshop and produces its first machine against a scouted wall', () => {
    const siegeRules = new ContentRegistry([trainingPack()]);
    for (const level of ['hard', 'grandmaster'] as const) {
      const sim = trainingEngine(siegeRules, 'ironforge_guild', level, true);
      const firstView = sim.getPlayerView(0);
      expect(firstView.visibleEnemies.some(e => e.defId === 'stone_wall')).toBe(true);
      expect(firstView.ownEntities.some(e => e.defId === 'siege_workshop')).toBe(false);
      const products = siegeRules.getEntity('siege_workshop').production!.trainableIds;
      let built = false, deployed = false;
      for (let t = 0; t < 3000 && !(built && deployed); t++) {
        sim.step();
        if (t % 32 !== 31) continue;
        for (const event of sim.getRenderSnapshot(0).events) {
          if (event.type === 'building_completed' && event.ownerId === 0 && event.defId === 'siege_workshop') built = true;
          if (built && event.type === 'entity_spawned' && event.ownerId === 0 && products.includes(event.defId)) deployed = true;
        }
      }
      expect({ built, deployed }, level).toEqual({ built: true, deployed: true });
    }
  }, 30_000);

  it('redirects a forager to a safe farm when a last-seen town center covers the closer food', () => {
    const base = match(['hard', 'casual']).getPlayerView(0);
    const home = base.ownEntities.find(e => e.defId === 'town_center')!;
    const scout = base.ownEntities.find(e => e.defId === 'scout_cavalry')!;
    const worker = { ...base.ownEntities.find(e => e.defId === 'villager')!, x: 22500, y: 20000 };
    const mill = { ...home, id: 801, defId: 'mill', x: 23500 };
    const farm = { ...home, id: 802, defId: 'farm', x: 8500, y: 22000, resourceRemaining: 175 };
    const sheep = { ...farm, id: 803, defId: 'sheep', ownerId: GAIA_PLAYER_ID, x: 27800, y: 20000 };
    const enemyTC = { ...home, id: 804, ownerId: 1, x: 34000 };
    function firstFood(sawFort: boolean) {
      const ai = new StarterAIController('hard');
      const view: PlayerView = {
        ...base, ownEntities: [home, mill, farm, { ...scout, x: 27000, y: 20000 }],
        resources: { food: 0, wood: 0, gold: 0, stone: 0 },
        visibleResources: [sheep], visibleEnemies: sawFort ? [enemyTC] : [],
      };
      ai.decide(view);
      return ai.decide({ ...view, tick: 240, ownEntities: [home, mill, farm, scout, worker], visibleEnemies: [] })
        .find(c => c.type === 'gather' && c.entityIds.includes(worker.id));
    }
    expect(firstFood(false)).toMatchObject({ resourceEntityId: sheep.id });
    expect(firstFood(true)).toMatchObject({ resourceEntityId: farm.id });
  });

  it('waits for escorts, marches toward a last-seen fort, and acquires it only on renewed sight', () => {
    const base = match(['hard', 'casual']).getPlayerView(0);
    const home = base.ownEntities.find(e => e.defId === 'town_center')!;
    const scout = base.ownEntities.find(e => e.defId === 'scout_cavalry')!;
    const escort = Array.from({ length: 4 }, (_, i) => ({ ...scout, id: 3000 + i, x: 19000 + i * 500, defId: 'militia' }));
    const ram = { ...scout, defId: 'battering_ram', id: 4000, x: 18000 };
    const fort = { ...home, defId: 'castle', id: 5000, ownerId: 1, x: 36500, y: 25500 };
    for (const level of ['hard', 'grandmaster'] as const) {
      const ai = new StarterAIController(level);
      const view: PlayerView = { ...base, age: 'castle', visibleResources: [],
        resources: { food: 0, wood: 0, gold: 0, stone: 0 }, visibleEnemies: [fort],
        ownEntities: [home, { ...scout, x: fort.x - 7500, y: fort.y }, ...escort.map(u => ({ ...u, x: u.x - 11000 })), ram] };
      ai.decide(view);
      const cadence = DIFFICULTIES[level].cadence;
      const march = (orders: SimCommand[]) => orders.some(c => (c.type === 'move' || c.type === 'attack_move') &&
        c.entityIds.includes(ram.id) && distance(c.target, fort) < distance(ram, fort));
      view.visibleEnemies = [];
      view.ownEntities = [home, scout, ...escort.map(u => ({ ...u, x: u.x - 11000 })), ram];
      for (let n = 1; n <= 4; n++) expect(march(ai.decide({ ...view, tick: n * cadence })), level).toBe(false);
      view.ownEntities = [home, scout, ...escort, ram];
      const covered = ai.decide({ ...view, tick: 12 * cadence });
      expect(march(covered), level).toBe(true);
      expect(covered.some(c => c.type === 'attack_target' && c.targetEntityId === fort.id)).toBe(false);
      view.ownEntities = [home, scout, ...escort.map(u => ({ ...u, x: fort.x - 3500, y: fort.y })), { ...ram, x: fort.x - 2200, y: fort.y }];
      view.visibleEnemies = [fort, { ...fort, id: 5001, defId: 'villager', hp: 5, maxHp: 25 }];
      const engaged = ai.decide({ ...view, tick: 36 * cadence });
      expect(engaged.find(c => c.type === 'attack_target' && c.entityIds.includes(ram.id)), level)
        .toMatchObject({ targetEntityId: fort.id });
    }
  });
});
