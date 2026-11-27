import type { ResourceBundle, ResourceType, SimEvent } from '@empire/contracts';
import type { SimEngine, SimEntity } from '@empire/sim';
import type { PlayerTelemetry } from './telemetry.js';

interface WorkerLoad {
  worker: SimEntity;
  ownerId: number;
  alive: boolean;
  idle: boolean;
  amount: number;
  resource?: ResourceType;
}

/** Observe completed trips. Stockpile deltas alone miss deliveries on purchasing ticks. */
export class DepositCounter {
  private readonly workers = new Map<number, WorkerLoad>();
  private highestActorId = 0;
  readonly totals = new Map<number, ResourceBundle>();
  readonly workerTicks = new Map<number, number>();
  readonly idleWorkerTicks = new Map<number, number>();

  constructor(engine: SimEngine) {
    for (const id of engine.players.keys()) {
      this.totals.set(id, { food: 0, wood: 0, gold: 0, stone: 0 });
      this.workerTicks.set(id, 0);
      this.idleWorkerTicks.set(id, 0);
    }
    this.sample(engine);
  }

  sample(engine: SimEngine): void {
    const actors = engine.entities.roster.actors;
    // Monotonic IDs and an ID-sorted roster let us discover only newly spawned gatherers.
    for (let i = actors.length - 1; i >= 0; i--) {
      const worker = actors[i]!;
      if (worker.id <= this.highestActorId) break;
      if (worker.action !== 'dead' && this.totals.has(worker.ownerId) && engine.getDefForEntity(worker).gatherer) {
        this.workers.set(worker.id, { worker, ownerId: worker.ownerId, amount: 0, alive: false, idle: false });
      }
    }
    if (actors.length) this.highestActorId = Math.max(this.highestActorId, actors[actors.length - 1]!.id);
    for (const load of this.workers.values()) {
      const worker = load.worker;
      if (load.alive) {
        this.workerTicks.set(load.ownerId, this.workerTicks.get(load.ownerId)! + 1);
        if (load.idle) this.idleWorkerTicks.set(load.ownerId, this.idleWorkerTicks.get(load.ownerId)! + 1);
      }
      // A gather command can also manually return a load to the drop-off this tick.
      // Retargeting a different resource discards carried stock and changes carryType.
      if (load.resource && load.resource === worker.carryType &&
          load.amount > 0 && worker.carryAmount === 0) {
        // Economy deposits before the monk conversion phase in this step.
        this.totals.get(load.ownerId)![load.resource] += load.amount;
      }
      load.resource = worker.carryType;
      load.ownerId = worker.ownerId;
      load.alive = worker.action !== 'dead' && engine.entities.has(worker.id);
      load.idle = worker.action === 'idle';
      load.amount = worker.carryAmount;
      if (!load.alive) this.workers.delete(worker.id);
    }
  }
}

export type MatchResult = { mode: 'conquest' | 'game-over' | 'time-score'; winner?: number };

export function adjudicate(
  sides: PlayerTelemetry[],
  outcome: SimEvent[] | SimEngine['officialResult'],
): MatchResult {
  const gameOver = Array.isArray(outcome) ? outcome.find(event => event.type === 'game_over') : outcome;
  if (gameOver) {
    return { mode: 'game-over', winner: sides.find(s => s.team === gameOver.winnerTeam)?.playerId };
  }
  const alive = sides.filter(s => !s.defeated && s.conquestAssets > 0);
  if (alive.length < sides.length) return { mode: 'conquest', winner: alive[0]?.playerId };
  const [first, second] = sides;
  if (!first || !second) throw new Error('Arena adjudication requires two seats');
  const delta = first.score - second.score;
  return { mode: 'time-score', winner: delta > 0 ? first.playerId : delta < 0 ? second.playerId : undefined };
}
