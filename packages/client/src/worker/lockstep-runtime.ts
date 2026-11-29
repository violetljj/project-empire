import type { LockstepTurnBundle, NetRoomState, NetSeatState, SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap, SimEngine } from '@empire/sim';
import { replayRules } from './replay-runtime.js';
import { assignPlayerStarts, resolveSeatCivilizations } from './roster-builder.js';
import type { RelayBundle } from '../net/relay-message.js';

type Step = (engine: SimEngine, commands: SimCommand[]) => void;
type HashReport = (tick: number, stateHash: number) => void;
const stepSim: Step = (engine, commands) => engine.step(commands);

/** One engine per browser. Only ordered relay bundles can advance its clock. */
export class LockstepRuntime {
  readonly engine: SimEngine;
  private readonly seats: NetSeatState[];
  private readonly legacyHandoffs = new Map<number, number>();
  private readonly legacyControlled = new Set<number>();
  private replayingHistory = false;
  private readonly serverHandoffs: boolean;
  private readonly allowAutopilot: boolean;
  private readonly queue: LockstepTurnBundle[] = [];
  private readonly turnTicks: number;
  private nextEnqueueTurn = 0;
  private tickOffset = 0;
  private remainingTicks = 0;

  constructor(room: NetRoomState, readonly localPlayerId: number, initialSeats?: NetSeatState[]) {
    const { config } = room;
    this.serverHandoffs = initialSeats !== undefined;
    this.allowAutopilot = config.allowAutopilot;
    this.seats = [...(initialSeats ?? room.seats)].sort((a, b) => a.seatIndex - b.seatIndex);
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
    if (this.legacyHandoffs.has(seatIndex)) return;
    if (this.seats.some(s => s.seatIndex === seatIndex && s.occupant === 'human')) {
      // A legacy notification belongs to the next wire turn, even if playback is several turns behind.
      this.legacyHandoffs.set(seatIndex, this.nextEnqueueTurn);
    }
  }

  get queuedTicks(): number { return this.remainingTicks; }
  get currentTurnTicks(): number { return this.queue[0]?.ticks ?? this.turnTicks; }

  enqueue(bundle: LockstepTurnBundle): boolean {
    if (this.engine.officialResult || bundle.turn < this.nextEnqueueTurn) return false;
    const startTick = this.engine.tick + this.remainingTicks;
    if (bundle.turn !== this.nextEnqueueTurn || bundle.startTick !== startTick) {
      throw new Error(`联机回合不连续：等待回合 ${this.nextEnqueueTurn}（tick ${startTick}），收到回合 ${bundle.turn}（tick ${bundle.startTick}）。`);
    }
    this.queue.push(bundle);
    this.nextEnqueueTurn++;
    this.remainingTicks += bundle.ticks ?? this.turnTicks;
    return true;
  }

  private openingCommands(bundle: RelayBundle): SimCommand[] {
    const commands = bundle.commands.filter((cmd, index) => {
      if (cmd.type !== 'set_player_autopilot') return !cmd.type.startsWith('debug_');
      // The relay verifies seat ownership before broadcasting ordinary deputy orders to every peer.
      if (this.allowAutopilot && this.seats.some(seat => seat.seatIndex === cmd.playerId && seat.occupant === 'human')) return true;
      if (bundle.systemCommandCount !== undefined) return index < bundle.systemCommandCount;
      // Legacy saved histories came directly from the relay before the prefix existed.
      // On the live channel, even legacy clients need a matching disconnect notification.
      const seat = cmd.playerId;
      if (!cmd.enabled) return this.legacyControlled.delete(seat);
      if (this.legacyHandoffs.get(seat) !== bundle.turn && !(this.replayingHistory && this.serverHandoffs)) return false;
      if (cmd.mode !== 'full' ||
          !this.seats.some(s => s.occupant === 'human' && s.seatIndex === seat && s.aiDifficulty === cmd.difficulty)) return false;
      this.legacyControlled.add(seat);
      return true;
    });
    if (this.legacyHandoffs.size) {
      for (const seat of this.seats) {
        const id = seat.seatIndex;
        if (this.legacyHandoffs.get(id) !== bundle.turn) continue;
        this.legacyHandoffs.delete(id);
        if (bundle.systemCommandCount === undefined && !this.serverHandoffs && !this.engine.players.get(id)?.autopilotEnabled &&
            !commands.some(cmd => cmd.type === 'set_player_autopilot' && cmd.playerId === id)) {
          commands.push({ type: 'set_player_autopilot', playerId: id, enabled: true, mode: 'full', difficulty: seat.aiDifficulty });
        }
      }
    }
    return commands;
  }

  stepOneTick(advance: Step = stepSim, onHash?: HashReport): boolean {
    const bundle = this.queue[0];
    if (!bundle || this.engine.officialResult) return false;
    advance(this.engine, this.tickOffset === 0 ? this.openingCommands(bundle) : []);
    this.remainingTicks--;
    if (++this.tickOffset === this.currentTurnTicks) {
      this.queue.shift();
      this.tickOffset = 0;
    }
    if (this.engine.officialResult) {
      this.queue.length = this.remainingTicks = 0;
    }
    if (onHash && this.engine.tick % 30 === 0) onHash(this.engine.tick, this.engine.computeStateHash());
    return true;
  }

  apply(bundle: LockstepTurnBundle, advance: Step = stepSim, onHash?: HashReport): boolean {
    this.enqueue(bundle);
    let advanced = false;
    while (this.queue.length && this.queue[0]!.turn <= bundle.turn && this.stepOneTick(advance, onHash)) advanced = true;
    return advanced;
  }

  fastForward(bundles: readonly LockstepTurnBundle[], onProgress?: (done: number, total: number) => void): void {
    this.replayingHistory = true;
    try {
      for (const [index, bundle] of bundles.entries()) {
        this.apply(bundle);
        const done = index + 1;
        if (done % 40 === 0 || done === bundles.length) onProgress?.(done, bundles.length);
      }
    } finally { this.replayingHistory = false; }
  }
}
