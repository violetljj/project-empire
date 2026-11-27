import { performance } from 'node:perf_hooks';
import type { AIDifficulty } from '../../../packages/contracts/src/ai.js';
import { ResourceTypeSchema, SIM_TPS, type ResourceBundle } from '../../../packages/contracts/src/primitives.js';
import { StarterAIController } from '../../../packages/sim/src/ai/starter-ai.js';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import { generateStarterMap } from '../../../packages/sim/src/mapgen/starter-map.js';
import type { SimEntity } from '../../../packages/sim/src/types.js';

export type EconomyRegistry = ConstructorParameters<typeof SimEngine>[0];
export const resourceTypes = ResourceTypeSchema.options;
export const total = (bundle: ResourceBundle) => resourceTypes.reduce((sum, key) => sum + bundle[key], 0);

/** Count credits even when a deposit and a purchase share a tick. */
function meterIncome(stockpile: ResourceBundle): ResourceBundle {
  const balances = { ...stockpile };
  const income = { food: 0, wood: 0, gold: 0, stone: 0 };
  for (const key of resourceTypes) {
    Object.defineProperty(stockpile, key, {
      enumerable: true, configurable: true,
      get: () => balances[key],
      set(value: number) {
        if (value > balances[key]) income[key] += value - balances[key];
        balances[key] = value;
      },
    });
  }
  return income;
}

function countUnits(engine: SimEngine) {
  let workers = 0, idle = 0, army = 0;
  const entities: ReadonlyMap<number, SimEntity> & { readonly roster?: { readonly units: readonly SimEntity[] } } = engine.entities;
  for (const entity of entities.roster?.units ?? entities.values()) {
    if (entity.ownerId !== 0 || entity.action === 'dead') continue;
    const def = engine.getDefForEntity(entity);
    if (def.kind !== 'unit') continue;
    if (def.gatherer) {
      workers++;
      if (entity.action === 'idle') idle++;
    } else if (def.combat) army++;
  }
  return { workers, idle, army };
}

function simulateCivilization(registry: EconomyRegistry, civId: string, difficulty: AIDifficulty, ticks: number, seed: number,
  map: ReturnType<typeof generateStarterMap>, checkpoints: Set<number>) {
  const civ = registry.getCivilization(civId);
  const engine = new SimEngine(registry, {
    seed, map, players: [{ playerId: 0, name: civ.displayName, civId, team: 0, colorIndex: 0, isAI: true, aiDifficulty: difficulty }],
  });
  engine.setAIController(0, new StarterAIController(difficulty, registry));
  const player = engine.players.get(0)!;
  const openingResources = { ...player.resources };
  const income = meterIncome(player.resources);
  let workerTicks = 0, idleWorkerTicks = 0;
  let feudalSeconds: number | null = null, castleSeconds: number | null = null;
  let units = countUnits(engine);
  const samples = [{ tick: 0, income: 0, workers: units.workers }];
  while (engine.tick < ticks) {
    workerTicks += units.workers;
    idleWorkerTicks += units.idle;
    engine.step();
    units = countUnits(engine);
    if (feudalSeconds === null && player.age === 'feudal') feudalSeconds = engine.tick / SIM_TPS;
    if (castleSeconds === null && player.age === 'castle') castleSeconds = engine.tick / SIM_TPS;
    if (checkpoints.has(engine.tick)) samples.push({ tick: engine.tick, income: total(income), workers: units.workers });
  }
  return {
    civId, displayName: civ.displayName, workers: units.workers, army: units.army, openingResources, income,
    closingResources: { ...player.resources }, age: player.age, ageName: registry.getAge(player.age).displayName,
    population: player.population, populationCap: player.populationCap,
    workerTicks, idleWorkerTicks, idleWorkerPct: workerTicks ? idleWorkerTicks * 100 / workerTicks : null,
    prosperityTier: player.prosperityTier ?? 0, economicPolicyId: player.economicPolicyId ?? null,
    feudalSeconds, castleSeconds, stateHash: '0x' + engine.computeStateHash().toString(16).padStart(8, '0'), samples,
  };
}

export type EconomyRow = ReturnType<typeof simulateCivilization>;
export interface TimedEconomy { row: EconomyRow; elapsedMs: number }

export function simulateEconomies(registry: EconomyRegistry, civIds: string[], ticks: number, difficulty: AIDifficulty, seed: number): TimedEconomy[] {
  if (!Number.isSafeInteger(ticks) || ticks < 1) throw new Error('ticks must be a positive safe integer');
  const checkpoints = new Set([1, 2, 3, 4].map(i => Math.floor(ticks * i / 4)));
  const map = generateStarterMap({ templateId: 'open_plains', seed, width: 64, height: 64, playerCount: 2 });
  return civIds.map(civId => {
    const started = performance.now();
    const row = simulateCivilization(registry, civId, difficulty, ticks, seed, map, checkpoints);
    return { row, elapsedMs: performance.now() - started };
  });
}
