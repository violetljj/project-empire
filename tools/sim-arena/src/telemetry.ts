import { SIM_TPS, type AgeId, type EntityDef, type ResourceBundle } from '@empire/contracts';
import type { SimEngine, SimEntity, SimPlayerState } from '@empire/sim';
import { DepositCounter } from './statistics.js';
import { PackedSamples, type SamplePolicy } from './trace.js';

const resourceKeys = ['food', 'wood', 'gold', 'stone'] as const;
const zeroResources = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const sumResources = (r: ResourceBundle) => r.food + r.wood + r.gold + r.stone;
const armyTypes = ['infantry', 'archer', 'cavalry', 'siege', 'other'] as const;
type ArmyType = typeof armyTypes[number];
type ArmyCounts = Record<ArmyType, number>;
type AgeTicks = Record<AgeId, number | null>;

export interface PlayerTelemetry {
  playerId: number;
  civId: string;
  team: number;
  defeated: boolean;
  conquestAssets: number;
  score: number;
  population: number;
  populationCap: number;
  workers: number;
  gathering: number;
  workerTicks: number;
  idleWorkerTicks: number;
  idleWorkerPct: number;
  resources: ResourceBundle;
  resourceFloat: number;
  delivered: ResourceBundle;
  income: ResourceBundle;
  resPerMinute: number;
  farms: number;
  tradeCarts: number;
  age: AgeId;
  ageArrivalTicks: AgeTicks;
  researchedTechCount: number;
  economicPolicyId: string | null;
  prosperityTier: number;
  doctrineId: string | null;
  army: number;
  armyPeak: number;
  armyLost: number;
  kills: number;
  unitLosses: number;
  killDeathRatio: number | null;
  armyComposition: { counts: ArmyCounts; pct: ArmyCounts };
  controlledWaystations: number;
  controlledSacredSites: number;
}

export interface TelemetryResult {
  samples: Array<{ tick: number; players: PlayerTelemetry[] }>;
  players: PlayerTelemetry[];
  /** CLI-only gzip members. Materialized reports still use the v1 samples array. */
  packed?: ReturnType<PackedSamples['finish']>;
}

interface Counters {
  ageArrivalTicks: AgeTicks;
  income: ResourceBundle;
  army: number;
  armyPeak: number;
  armyLost: number;
  kills: number;
  unitLosses: number;
}

// Capture each credit, including trade/taxes and deposits spent within the same step.
// Enumerable accessors preserve cloning, serialization, value reads and arithmetic.
// Restore normal properties before handing the engine back to the caller.
function watchCredits(stock: ResourceBundle, credits: ResourceBundle): () => void {
  for (const key of resourceKeys) {
    let value = stock[key];
    Object.defineProperty(stock, key, {
      configurable: true, enumerable: true,
      get: () => value,
      set: (next: number) => {
        if (next > value) credits[key] += next - value;
        value = next;
      },
    });
  }
  return () => {
    for (const key of resourceKeys) {
      Object.defineProperty(stock, key, { value: stock[key], configurable: true, enumerable: true, writable: true });
    }
  };
}

function armyType(def: EntityDef): ArmyType | undefined {
  if (def.kind !== 'unit' || def.gatherer || !def.combat) return;
  if (def.tags.includes('siege')) return 'siege';
  if (def.tags.includes('cavalry') || def.tags.includes('camel')) return 'cavalry';
  if (def.tags.includes('archer')) return 'archer';
  if (def.tags.includes('infantry')) return 'infantry';
  return 'other';
}

function census() {
  return {
    workers: 0, gathering: 0, conquestAssets: 0, farms: 0, tradeCarts: 0,
    controlledWaystations: 0, controlledSacredSites: 0,
    counts: { infantry: 0, archer: 0, cavalry: 0, siege: 0, other: 0 },
  };
}

interface UnitRecord {
  entity: SimEntity;
  owner: number;
  kills: number;
  armyType?: ArmyType;
}

/** Headless observer. Only the live unit roster and two players are polled per tick. */
export class Telemetry {
  readonly income: DepositCounter;
  private readonly samples: TelemetryResult['samples'] = [];
  private readonly packed?: PackedSamples;
  private latest?: TelemetryResult['samples'][number];
  private readonly counters = new Map<number, Counters>();
  private readonly units = new Map<number, UnitRecord>();
  private readonly restoreStock: Array<() => void> = [];
  private highestId = 0;

  constructor(engine: SimEngine, private readonly sampleEvery: number, private readonly policy: SamplePolicy = 'all') {
    if (policy === 'compact') this.packed = new PackedSamples();
    this.income = new DepositCounter(engine);
    for (const player of engine.players.values()) {
      const income = zeroResources();
      this.restoreStock.push(watchCredits(player.resources, income));
      this.counters.set(player.playerId, {
        income, ageArrivalTicks: { dark: null, feudal: null, castle: null, imperial: null },
        army: 0, armyPeak: 0, armyLost: 0, kills: 0, unitLosses: 0,
      });
    }
    this.updateCounters(engine);
    if (policy !== 'final') this.capture(engine);
  }

  observe(engine: SimEngine): void {
    this.income.sample(engine);
    this.updateCounters(engine);
    if (this.policy !== 'final' && engine.tick % this.sampleEvery === 0) this.capture(engine);
  }

  finish(engine: SimEngine): TelemetryResult {
    if (this.latest?.tick !== engine.tick) this.capture(engine);
    for (const restore of this.restoreStock.splice(0)) restore();
    const result: TelemetryResult = { samples: this.samples, players: this.latest!.players };
    if (this.packed) result.packed = this.packed.finish();
    return result;
  }

  private updateCounters(engine: SimEngine): void {
    // A newly spawned unit can die in the same tick. The actors roster still includes it.
    const actors = engine.entities.roster.actors;
    for (let i = actors.length - 1; i >= 0; i--) {
      const entity = actors[i]!;
      if (entity.id <= this.highestId) break;
      const def = engine.getDefForEntity(entity);
      if (def.kind === 'unit') this.units.set(entity.id, {
        entity, owner: entity.ownerId, kills: 0, armyType: armyType(def),
      });
    }
    if (actors.length) this.highestId = Math.max(this.highestId, actors[actors.length - 1]!.id);
    for (const player of engine.players.values()) {
      const c = this.counters.get(player.playerId)!;
      c.ageArrivalTicks[player.age] ??= engine.tick;
      c.army = 0;
    }
    for (const [id, record] of this.units) {
      const entity = record.entity;
      const current = this.counters.get(entity.ownerId);
      const kills = entity.killCount ?? 0;
      if (kills > record.kills) {
        // Combat credits unit kills before monks can convert their killer in the same step.
        const killer = this.counters.get(record.owner);
        if (killer) killer.kills += kills - record.kills;
        record.kills = kills;
      }
      if (entity.action === 'dead' || !engine.entities.has(id)) {
        if (current) {
          current.unitLosses++;
          if (record.armyType) current.armyLost++;
        }
        this.units.delete(id);
      } else if (current && record.armyType) current.army++;
      record.owner = entity.ownerId;
    }
    for (const c of this.counters.values()) c.armyPeak = Math.max(c.armyPeak, c.army);
  }

  private capture(engine: SimEngine): void {
    const players = [...engine.players.values()].sort((a, b) => a.playerId - b.playerId);
    const totals = new Map(players.map(p => [p.playerId, census()]));
    for (const e of engine.entities.roster.actors) {
      if (e.action === 'dead' || e.hp <= 0) continue;
      const waystation = e.waystationOwnerId === undefined ? undefined : totals.get(e.waystationOwnerId);
      const sacredSite = e.sacredOwnerId === undefined ? undefined : totals.get(e.sacredOwnerId);
      if (waystation) waystation.controlledWaystations++;
      if (sacredSite) sacredSite.controlledSacredSites++;
      const side = totals.get(e.ownerId);
      if (!side) continue;
      const def = engine.getDefForEntity(e);
      if (def.gatherer) {
        side.workers++;
        if (e.action === 'gathering' || e.action === 'returning') side.gathering++;
      }
      if (def.kind === 'unit' || (def.kind === 'building' && def.production?.trainableIds.length)) side.conquestAssets++;
      if (def.kind === 'building' && e.isComplete && def.tags.includes('farm')) side.farms++;
      if (def.kind === 'unit' && def.tags.includes('trade')) side.tradeCarts++;
      const category = this.units.get(e.id)?.armyType;
      if (category) side.counts[category]++;
    }
    this.latest = { tick: engine.tick, players: players.map(p => this.snapshot(p, totals.get(p.playerId)!, engine.tick)) };
    if (this.packed) this.packed.push(this.latest);
    else this.samples.push(this.latest);
  }

  private snapshot(p: SimPlayerState, totals: ReturnType<typeof census>, tick: number): PlayerTelemetry {
    const id = p.playerId;
    const c = this.counters.get(id)!;
    const workerTicks = this.income.workerTicks.get(id)!;
    const idleWorkerTicks = this.income.idleWorkerTicks.get(id)!;
    const { counts, ...current } = totals;
    const pct = { ...counts };
    for (const type of armyTypes) pct[type] = c.army ? 100 * counts[type] / c.army : 0;
    return {
      ...current, playerId: id, civId: p.civId, team: p.team, defeated: p.defeated,
      age: p.age, ageArrivalTicks: { ...c.ageArrivalTicks }, researchedTechCount: p.researchedTechIds.size,
      economicPolicyId: p.economicPolicyId ?? null, prosperityTier: p.prosperityTier ?? 0,
      doctrineId: p.doctrineId ?? null, score: p.score, population: p.population, populationCap: p.populationCap,
      resources: { ...p.resources }, resourceFloat: sumResources(p.resources),
      delivered: { ...this.income.totals.get(id)! }, income: { ...c.income },
      resPerMinute: tick ? sumResources(c.income) * SIM_TPS * 60 / tick : 0,
      workerTicks, idleWorkerTicks, idleWorkerPct: workerTicks ? idleWorkerTicks * 100 / workerTicks : 0,
      army: c.army, armyPeak: c.armyPeak, armyLost: c.armyLost, armyComposition: { counts, pct },
      // The engine credits hostile unit-on-unit kills to veterans. Death events have no killer ID.
      kills: c.kills, unitLosses: c.unitLosses, killDeathRatio: c.unitLosses ? c.kills / c.unitLosses : null,
    };
  }
}
