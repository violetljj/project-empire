import {
  LOCKSTEP_PIPELINE_DEPTH,
  type LockstepTurnBundle, type NetRoomState, type NetSeatState, type ServerNetMessage, type SimCommand,
} from '../../../packages/contracts/dist/index.js';

type SubmissionError = { code: string; message: string };
type GracePeriod = { expiresAt: number; timer: NodeJS.Timeout };

export class RoomLockstep {
  initialSeats: NetSeatState[] = [];
  readonly bundles: LockstepTurnBundle[] = [];
  nextTurn = 0;
  private nextStartTick = 0;
  private ticks = 0;
  private lastTickChange = -Infinity;
  private readonly submissions = new Map<number, Map<number, SimCommand[]>>();
  private systemCommands: SimCommand[] = [];
  private hostPaused = false;
  private deadline?: NodeJS.Timeout;
  private readonly grace = new Map<number, GracePeriod>();

  constructor(
    private readonly state: NetRoomState,
    private readonly broadcast: (message: ServerNetMessage) => void,
    private readonly onTimeout: (seatIndex: number) => void,
    private readonly publishSeats: () => void,
    private readonly turnTimeoutMs: number,
  ) {}

  prepareStart(): void {
    this.state.phase = 'playing';
    this.state.pipelineDepth = LOCKSTEP_PIPELINE_DEPTH;
    this.state.speed = 1;
    this.state.paused = false;
    this.initialSeats = structuredClone(this.state.seats);
    const { turnTicks, adaptiveSync } = this.state.config;
    this.ticks = adaptiveSync ? Math.max(2, Math.min(5, turnTicks)) : turnTicks;
  }

  start(): void {
    for (let i = 0; i < LOCKSTEP_PIPELINE_DEPTH; i++) this.emitBundle([]);
    this.armDeadline();
  }

  submit(seatIndex: number, turn: number, commands: SimCommand[]): SubmissionError | undefined {
    if (turn < this.nextTurn || turn >= this.nextTurn + LOCKSTEP_PIPELINE_DEPTH) {
      return { code: 'wrong_turn', message: '指令回合过期或超前。' };
    }
    const inputs = this.submissions.get(turn) ?? new Map<number, SimCommand[]>();
    if (inputs.has(seatIndex)) return { code: 'duplicate_turn', message: '此回合已提交。' };
    if (commands.some(command => command.playerId !== seatIndex)) {
      return { code: 'invalid_player_id', message: '指令玩家与发送席位不符。' };
    }
    if (commands.some(command => command.type.startsWith('debug_'))) {
      return { code: 'forbidden', message: '联机对局禁用调试指令。' };
    }
    inputs.set(seatIndex, commands);
    this.submissions.set(turn, inputs);
    this.advanceIfReady();
  }

  setHostPaused(paused: boolean): void {
    this.hostPaused = paused;
    this.refreshPauseRemaining();
    this.sendControl();
    this.advanceIfReady();
  }

  setSpeed(speed: number): void {
    this.state.speed = speed;
    this.refreshPauseRemaining();
    this.sendControl();
  }

  disconnect(seat: NetSeatState, allowReconnectGrace = true): void {
    this.discardInputs(seat.seatIndex);
    const ms = allowReconnectGrace ? this.state.config.reconnectGraceSec * 1000 : 0;
    if (ms === 0) {
      this.takeOver(seat);
      return;
    }
    const timer = setTimeout(() => this.forceTakeover(seat), ms).unref();
    this.grace.set(seat.seatIndex, { expiresAt: Date.now() + ms, timer });
    this.refreshPauseRemaining();
    this.broadcast({ type: 'player_disconnected', seatIndex: seat.seatIndex, replacedByAI: false, graceRemainingMs: ms });
    this.sendControl();
    this.publishSeats();
  }

  forceTakeover(seat: NetSeatState): boolean {
    if (!this.grace.has(seat.seatIndex)) return false;
    this.clearGrace(seat.seatIndex);
    this.takeOver(seat);
    return true;
  }

  private takeOver(seat: NetSeatState): void {
    const wasPaused = this.state.paused;
    seat.occupant = 'ai';
    seat.aiReplaced = true;
    this.queueAutopilot(seat, true);
    this.refreshPauseRemaining();
    this.broadcast({ type: 'player_disconnected', seatIndex: seat.seatIndex, replacedByAI: true });
    if (wasPaused) this.sendControl();
    this.publishSeats();
    this.advanceIfReady();
  }

  reclaim(seat: NetSeatState): void {
    this.clearGrace(seat.seatIndex);
    this.discardInputs(seat.seatIndex);
    if (seat.aiReplaced) this.queueAutopilot(seat, false);
    seat.aiReplaced = false;
    seat.occupant = 'human';
    seat.connected = true;
    delete seat.rttMs;
    this.refreshPauseRemaining();
  }

  syncAfterReconnect(): void {
    this.sendControl();
    this.advanceIfReady();
  }

  private discardInputs(seatIndex: number): void {
    for (const turn of this.submissions.values()) turn.delete(seatIndex);
  }

  private queueAutopilot(seat: NetSeatState, enabled: boolean): void {
    this.systemCommands.push({
      type: 'set_player_autopilot', playerId: seat.seatIndex, enabled, mode: 'full', difficulty: seat.aiDifficulty,
    });
  }

  private clearGrace(seatIndex: number): void {
    clearTimeout(this.grace.get(seatIndex)?.timer);
    this.grace.delete(seatIndex);
  }

  refreshPauseRemaining(): void {
    const reason = this.hostPaused ? 'host' : this.grace.size ? 'reconnect' : undefined;
    this.state.paused = reason !== undefined;
    this.state.pauseReason = reason;
    if (reason === 'reconnect') {
      // The room resumes once the last missing seat is resolved.
      const end = Math.max(...Array.from(this.grace.values(), period => period.expiresAt));
      this.state.pauseRemainingMs = Math.max(0, end - Date.now());
    } else {
      delete this.state.pauseRemainingMs;
    }
    if (reason) this.clearDeadline();
  }

  private sendControl(): void {
    const { paused, pauseReason, pauseRemainingMs, speed } = this.state;
    this.broadcast({ type: 'match_control', paused: paused ?? false, pauseReason, pauseRemainingMs, speed: speed ?? 1 });
  }

  private connectedHumans(): NetSeatState[] {
    return this.state.seats.filter(seat => seat.connected && seat.occupant === 'human');
  }

  private adaptTicks(humans: NetSeatState[]): void {
    if (!this.state.config.adaptiveSync || this.nextTurn - this.lastTickChange < 10) return;
    let maxRtt = -1;
    for (const seat of humans) maxRtt = Math.max(maxRtt, seat.rttMs ?? -1);
    if (maxRtt < 0) return;
    const target = maxRtt < 45 ? 2 : maxRtt <= 110 ? 3 : maxRtt <= 180 ? 4 : 5;
    if (target !== this.ticks) {
      this.ticks = target;
      this.lastTickChange = this.nextTurn;
    }
  }

  private advanceIfReady(): void {
    if (this.state.paused) return;
    const humans = this.connectedHumans();
    if (!humans.length) return;
    for (;;) {
      const inputs = this.submissions.get(this.nextTurn);
      if (!inputs || !humans.every(seat => inputs.has(seat.seatIndex))) break;
      this.adaptTicks(humans);
      const commands = this.systemCommands.concat(humans.flatMap(seat => inputs.get(seat.seatIndex)!));
      this.systemCommands = [];
      this.submissions.delete(this.nextTurn);
      this.clearDeadline();
      this.emitBundle(commands);
    }
    this.armDeadline();
  }

  private emitBundle(commands: SimCommand[]): void {
    const bundle = { turn: this.nextTurn++, startTick: this.nextStartTick, ticks: this.ticks, commands };
    this.nextStartTick += this.ticks;
    this.bundles.push(bundle);
    this.broadcast({ type: 'turn_bundle', bundle });
  }

  private armDeadline(): void {
    if (this.deadline) return;
    this.deadline = setTimeout(() => {
      this.deadline = undefined;
      const inputs = this.submissions.get(this.nextTurn);
      const missing = this.connectedHumans().filter(seat => !inputs?.has(seat.seatIndex));
      for (const seat of missing) this.onTimeout(seat.seatIndex);
    }, this.turnTimeoutMs).unref();
  }

  private clearDeadline(): void {
    clearTimeout(this.deadline);
    this.deadline = undefined;
  }

  close(): void {
    this.clearDeadline();
    for (const period of this.grace.values()) clearTimeout(period.timer);
    this.grace.clear();
  }
}
