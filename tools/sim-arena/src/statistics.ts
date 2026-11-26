import type { EntityDef, ResourceBundle, ResourceType, SimEvent } from '@empire/contracts';
import type { SimEngine, SimEntity } from '@empire/sim';

interface WorkerLoad {
  worker: SimEntity;
  returning: boolean;
  amount: number;
  resource?: ResourceType;
}

/** Observe completed trips. Stockpile deltas alone miss deliveries on purchasing ticks. */
export class DepositCounter {
  private readonly workers = new Map<number, WorkerLoad>();
  private entityCount = -1;
  readonly totals = new Map<number, ResourceBundle>();

  constructor(engine: SimEngine) {
    for (const id of engine.players.keys()) {
      this.totals.set(id, { food: 0, wood: 0, gold: 0, stone: 0 });
    }
    this.sample(engine);
  }

  sample(engine: SimEngine): void {
    if (this.entityCount !== engine.entities.size) {
      this.entityCount = engine.entities.size;
      for (const worker of engine.entities.values()) {
        if (!this.totals.has(worker.ownerId) || this.workers.has(worker.id)) continue;
        if (engine.getDefForEntity(worker).gatherer) {
          this.workers.set(worker.id, { worker, amount: 0, returning: false });
        }
      }
    }
    for (const load of this.workers.values()) {
      const worker = load.worker;
      if (load.returning && load.resource && load.resource === worker.carryType &&
          load.amount > 0 && worker.carryAmount === 0) {
        this.totals.get(worker.ownerId)![load.resource] += load.amount;
      }
      load.resource = worker.carryType;
      load.returning = worker.action === 'returning';
      load.amount = worker.carryAmount;
    }
  }
}

function isArmyUnit(def: EntityDef): boolean {
  return def.kind === 'unit' && !def.gatherer && Boolean(def.combat);
}

export function summarizePlayer(engine: SimEngine, playerId: number, events: SimEvent[]) {
  const player = engine.players.get(playerId)!;
  let workers = 0;
  let gathering = 0;
  let army = 0;
  let armyPeak = 0;
  let armyLost = 0;
  let conquestAssets = 0;
  const ageUps: string[] = [];
  for (const entity of engine.entities.values()) {
    if (entity.ownerId !== playerId || entity.action === 'dead') continue;
    const def = engine.getDefForEntity(entity);
    if (def.gatherer) {
      workers++;
      if (entity.action === 'gathering' || entity.action === 'returning') gathering++;
    }
    // GDD conquest: every unit and every unit-producing building must be destroyed.
    if (def.kind === 'unit' || (def.kind === 'building' && def.production?.trainableIds.length)) {
      conquestAssets++;
    }
  }
  for (const event of events) {
    if (event.type === 'age_advanced' && event.playerId === playerId) {
      ageUps.push(`${event.newAge}@${event.tick}`);
    }
    if ((event.type !== 'entity_spawned' && event.type !== 'entity_died') ||
        event.ownerId !== playerId || !isArmyUnit(engine.registry.getEntity(event.defId))) continue;
    if (event.type === 'entity_spawned') {
      army++;
      armyPeak = Math.max(armyPeak, army);
    } else {
      army--;
      armyLost++;
    }
  }
  return { player, workers, gathering, army, armyPeak, armyLost, conquestAssets, ageUps };
}

export type MatchResult = { mode: 'conquest' | 'game-over' | 'time-score'; winner?: number };

export function adjudicate(
  sides: ReturnType<typeof summarizePlayer>[],
  events: SimEvent[],
): MatchResult {
  const gameOver = events.find(event => event.type === 'game_over');
  if (gameOver) {
    return { mode: 'game-over', winner: sides.find(s => s.player.team === gameOver.winnerTeam)?.player.playerId };
  }
  const alive = sides.filter(s => !s.player.defeated && s.conquestAssets > 0);
  if (alive.length < sides.length) return { mode: 'conquest', winner: alive[0]?.player.playerId };
  const [first, second] = sides;
  if (!first || !second) throw new Error('Arena adjudication requires two seats');
  const delta = first.player.score - second.player.score;
  return { mode: 'time-score', winner: delta > 0 ? first.player.playerId : delta < 0 ? second.player.playerId : undefined };
}
