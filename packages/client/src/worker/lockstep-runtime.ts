import type { LockstepTurnBundle, NetRoomState, NetSeatState, SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap, SimEngine } from '@empire/sim';
import { replayRules } from './replay-runtime.js';
import { assignPlayerStarts, resolveSeatCivilizations } from './roster-builder.js';

type Step = (engine: SimEngine, commands: SimCommand[]) => void;
type HashReport = (tick: number, stateHash: number) => void;
const stepSim: Step = (engine, commands) => engine.step(commands);

/** One engine per browser. Only ordered relay bundles can advance its clock. */
export class LockstepRuntime {
  readonly engine: SimEngine;
  private readonly seats: NetSeatState[];
  private readonly pendingAI = new Set<number>();
  private readonly turnTicks: number;
  private nextTurn = 0;

  constructor(room: NetRoomState, readonly localPlayerId: number) {
    const { config } = room;
    this.seats = [...room.seats].sort((a, b) => a.seatIndex - b.seatIndex);
    if (!this.seats.some(s => s.seatIndex === localPlayerId && s.occupant === 'human')) {
      throw new Error('联机对局缺少你的真人席位，请重新加入房间。');
    }
    this.turnTicks = config.turnTicks;
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const civs = resolveSeatCivilizations(registry, config.seed, this.seats);
    const players = this.seats.map((seat, index) => {
      const isAI = seat.occupant !== 'human';
      return { playerId: seat.seatIndex, name: seat.name, team: seat.team, colorIndex: seat.seatIndex,
        civId: civs[index]!, isAI, aiDifficulty: isAI ? seat.aiDifficulty : undefined };
    });
    const terrain = generateStarterMap({ templateId: config.templateId, seed: config.seed,
      width: config.mapSize, height: config.mapSize, playerCount: players.length });
    const map = assignPlayerStarts(terrain, players, config.spawnLayout);
    this.engine = new SimEngine(registry, { ...replayRules(config), seed: config.seed, map, players });
  }

  replaceDisconnectedSeat(seatIndex: number): void {
    if (this.seats.some(s => s.seatIndex === seatIndex && s.occupant === 'human')) this.pendingAI.add(seatIndex);
  }

  apply(bundle: LockstepTurnBundle, advance: Step = stepSim, onHash?: HashReport): boolean {
    if (this.engine.officialResult || bundle.turn < this.nextTurn) return false;
    if (bundle.turn !== this.nextTurn || bundle.startTick !== this.engine.tick) {
      throw new Error(`联机回合不连续：等待回合 ${this.nextTurn}（tick ${this.engine.tick}），收到回合 ${bundle.turn}（tick ${bundle.startTick}）。`);
    }
    // The engine records this standard handoff in the replay and installs StarterAIController
    // at the same pre-command boundary for every participant, before the first AI decision.
    const commands = bundle.commands.filter(cmd => !cmd.type.startsWith('debug_'));
    for (const seat of this.seats) {
      if (this.pendingAI.has(seat.seatIndex)) commands.push({ type: 'set_player_autopilot',
        playerId: seat.seatIndex, enabled: true, mode: 'full', difficulty: seat.aiDifficulty });
    }
    this.pendingAI.clear();
    for (let i = 0; i < this.turnTicks; i++) {
      advance(this.engine, i === 0 ? commands : []);
      if (onHash && this.engine.tick % 30 === 0) onHash(this.engine.tick, this.engine.computeStateHash());
      if (this.engine.officialResult) break;
    }
    this.nextTurn++;
    return true;
  }
}
