import { AGE_ORDER, SIM_TPS, type AgeId, type EntityDef, type ResourceBundle, type ResourceType, type SimEvent } from '@empire/contracts';
import type { SimEngine, SimEntity } from '@empire/sim';

interface WorkerLoad {
  worker: SimEntity;
  alive: boolean;
  amount: number;
  resource?: ResourceType;
}

/** Observe completed trips. Stockpile deltas alone miss deliveries on purchasing ticks. */
export class DepositCounter {
  private readonly workers = new Map<number, WorkerLoad>();
  private entityCount = -1;
  readonly totals = new Map<number, ResourceBundle>();
  readonly workerTicks = new Map<number, number>();

  constructor(engine: SimEngine) {
    for (const id of engine.players.keys()) {
      this.totals.set(id, { food: 0, wood: 0, gold: 0, stone: 0 });
      this.workerTicks.set(id, 0);
    }
    this.sample(engine);
  }

  sample(engine: SimEngine): void {
    if (this.entityCount !== engine.entities.size) {
      this.entityCount = engine.entities.size;
      for (const worker of engine.entities.values()) {
        if (!this.totals.has(worker.ownerId) || this.workers.has(worker.id)) continue;
        if (engine.getDefForEntity(worker).gatherer) {
          this.workers.set(worker.id, { worker, amount: 0, alive: false });
        }
      }
    }
    for (const load of this.workers.values()) {
      const worker = load.worker;
      if (load.alive) this.workerTicks.set(worker.ownerId, this.workerTicks.get(worker.ownerId)! + 1);
      // A gather command can also manually return a load to the drop-off this tick.
      // Retargeting a different resource discards carried stock and changes carryType.
      if (load.resource && load.resource === worker.carryType &&
          load.amount > 0 && worker.carryAmount === 0) {
        this.totals.get(worker.ownerId)![load.resource] += load.amount;
      }
      load.resource = worker.carryType;
      load.alive = worker.action !== 'dead';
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
  const ageUps: Extract<SimEvent, { type: 'age_advanced' }>[] = [];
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
      ageUps.push(event);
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

function newRecord() {
  return {
    games: 0, ticks: 0, workerTicks: 0, deposited: 0,
    decisive: { wins: 0, losses: 0, draws: 0 },
    timed: { wins: 0, losses: 0, draws: 0 },
    advances: new Map<AgeId, { reached: number; ticks: number }>(),
  };
}

export class TournamentStandings {
  private readonly records = new Map<string, ReturnType<typeof newRecord>>();

  add(side: ReturnType<typeof summarizePlayer>, result: MatchResult, ticks: number, income: DepositCounter): void {
    const { civId, playerId } = side.player;
    let row = this.records.get(civId);
    if (!row) {
      row = newRecord();
      this.records.set(civId, row);
    }
    row.games++;
    row.ticks += ticks;
    row.workerTicks += income.workerTicks.get(playerId)!;
    const stock = income.totals.get(playerId)!;
    row.deposited += stock.food + stock.wood + stock.gold + stock.stone;
    const counts = result.mode === 'time-score' ? row.timed : row.decisive;
    if (result.winner === undefined) counts.draws++;
    else if (result.winner === playerId) counts.wins++;
    else counts.losses++;
    for (const { newAge, tick } of side.ageUps) {
      const advance = row.advances.get(newAge) ?? { reached: 0, ticks: 0 };
      advance.reached++;
      advance.ticks += tick + 1; // zero-based event tick, measured at the end of the step
      row.advances.set(newAge, advance);
    }
  }

  table(civIds: string[]) {
    return civIds.map(civ => {
      const row = this.records.get(civ)!;
      const record = (r: typeof row.timed) => `${r.wins}-${r.losses}-${r.draws}`;
      const wins = row.decisive.wins + row.timed.wins;
      const perMinute = row.deposited * SIM_TPS * 60;
      const times: Record<string, string> = {};
      for (const age of AGE_ORDER.slice(1)) {
        const advance = row.advances.get(age);
        if (!advance) {
          times[age] = `-- (0/${row.games})`;
          continue;
        }
        const seconds = Math.round(advance.ticks / (SIM_TPS * advance.reached));
        times[age] = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} (${advance.reached}/${row.games})`;
      }
      return {
        civilization: civ, games: row.games, 'win %': (100 * wins / row.games).toFixed(1),
        conquest: record(row.decisive), score: record(row.timed),
        'res/min': (perMinute / row.ticks).toFixed(1),
        'res/worker-min': row.workerTicks ? (perMinute / row.workerTicks).toFixed(2) : '--',
        ...times, verified: `${row.games}/${row.games}`,
      };
    });
  }
}
