import { readdirSync, readFileSync } from 'node:fs';
import { dirname, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';
import { describe, expect, it } from 'vitest';
import {
  FogState, GAIA_PLAYER_ID, MILLI_TILE, SIM_TPS,
  type AIDifficulty, type MapDocument, type PlayerView, type SimCommand, type Vec2i,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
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
        e => e.id === cmd.resourceEntityId && (e.resourceRemaining ?? 0) > 0,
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
      expect(advances(tick)).toEqual([{ type: 'advance_age', playerId: 0, buildingId: home.id, targetAge: next }]);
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
