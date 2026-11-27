import { SIM_TPS, type AgeId, type EntityDef, type MatchAnalytics, type PlayerId,
  type PlayerMatchSummary, type ResourceType, type SimEvent } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';

const SAMPLE_INTERVAL = 30 * SIM_TPS;
type GameOver = Readonly<Extract<SimEvent, { type: 'game_over' }>>;

export function emptyMatchAnalytics(finalTick: number): MatchAnalytics {
  return { finalTick, sampleIntervalTicks: SAMPLE_INTERVAL, players: [] };
}

/** Observer data is owned by recording matches and kept outside the authoritative state hash. */
export class MatchAnalyticsTracker {
  private readonly summaries = new Map<PlayerId, PlayerMatchSummary>();
  private finishedAt?: number;

  constructor(players: ReadonlyMap<PlayerId, SimPlayerState>) {
    for (const player of [...players.values()].sort((a, b) => a.playerId - b.playerId)) {
      const { playerId, name, civId, team, colorIndex } = player;
      this.summaries.set(playerId, {
        playerId, name, civId, team, colorIndex,
        unitsKilled: 0, unitsLost: 0, buildingsDestroyed: 0, buildingsLost: 0,
        resourcesCollected: { food: 0, wood: 0, gold: 0, stone: 0 },
        tradeGoldEarned: 0, peakPopulation: 0, ageReachedTicks: {}, timeline: [],
      });
    }
  }

  recordKill(playerId: PlayerId, victim: SimEntity, def: EntityDef): void {
    if (this.finishedAt !== undefined || playerId === victim.ownerId) return;
    const summary = this.summaries.get(playerId);
    if (!summary) return;
    if (def.kind === 'unit') summary.unitsKilled++;
    if (def.kind === 'building') summary.buildingsDestroyed++;
  }

  recordLoss(entity: SimEntity, def: EntityDef): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(entity.ownerId);
    if (!summary) return;
    if (def.kind === 'unit') summary.unitsLost++;
    if (def.kind === 'building') summary.buildingsLost++;
  }

  recordDeposit(playerId: PlayerId, resource: ResourceType, amount: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary) summary.resourcesCollected[resource] += amount;
  }

  recordTradeGold(playerId: PlayerId, amount: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary) summary.tradeGoldEarned += amount;
  }

  recordAge(playerId: PlayerId, age: AgeId, tick: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary) summary.ageReachedTicks[age] ??= tick;
  }

  recordPopulation(playerId: PlayerId, population: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary && population > summary.peakPopulation) summary.peakPopulation = population;
  }

  capture(engine: SimEngine, tick: number): void {
    const counts = new Map<PlayerId, { villagers: number; military: number }>();
    for (const id of engine.players.keys()) counts.set(id, { villagers: 0, military: 0 });
    for (const unit of engine.entities.roster.units) {
      if (unit.action === 'dead' || !unit.isComplete) continue;
      const count = counts.get(unit.ownerId);
      if (!count) continue;
      const { tags } = engine.getDefForEntity(unit);
      if (tags.includes('villager')) count.villagers++;
      if (tags.includes('military')) count.military++;
    }

    for (const player of engine.players.values()) {
      const summary = this.summaries.get(player.playerId)!;
      summary.peakPopulation = Math.max(summary.peakPopulation, player.population);
      summary.ageReachedTicks[player.age] ??= tick;
      const { food, wood, gold, stone } = player.resources;
      const sample = {
        tick, score: player.score, totalResources: food + wood + gold + stone,
        ...counts.get(player.playerId)!, population: player.population,
      };
      const last = summary.timeline.length - 1;
      // Victory at a previously sampled tick replaces that sample with the final state.
      if (summary.timeline[last]?.tick === tick) summary.timeline[last] = sample;
      else summary.timeline.push(sample);
    }
  }

  /** Called after the simulation phases and before advancing the engine tick counter. */
  step(engine: SimEngine, result?: GameOver): void {
    if (this.finishedAt !== undefined) return;
    if (result) {
      this.capture(engine, result.tick);
      this.finishedAt = result.tick;
    } else if ((engine.tick + 1) % SAMPLE_INTERVAL === 0) {
      this.capture(engine, engine.tick + 1);
    }
  }

  report(engine: SimEngine): MatchAnalytics {
    return {
      finalTick: this.finishedAt ?? engine.tick,
      sampleIntervalTicks: SAMPLE_INTERVAL,
      players: structuredClone([...this.summaries.values()]),
    };
  }
}
