import {
  LOCKSTEP_PIPELINE_DEPTH, SIM_TICK_MS,
  type LockstepCommand, type NetRoomState, type NetSeatState, type ServerNetMessage, type SimCommand,
} from '../../../packages/contracts/dist/index.js';
import type { Player } from './room-members.js';
import { TurnHistory } from './turn-history.js';

type SubmissionError = { code: string; message: string };
type GracePeriod = { expiresAt: number; timer: NodeJS.Timeout };
type Submission = { seatIndex: number; commands: LockstepCommand[] };
type DelegationModule = Extract<SimCommand, { type: 'set_delegation' }>['module'];
const DELEGATION_MODULES = ['economy', 'military', 'diplomacy'] satisfies DelegationModule[];
const DESKTOP_DEPTH = 4;

export class RoomLockstep {
  initialSeats: NetSeatState[] = [];
  readonly bundles = new TurnHistory();
  nextTurn = 0;
  private nextStartTick = 0;
  private ticks = 0;
  private lastTickChange = -Infinity;
  private readonly submissions = new Map<number, Map<string, Submission>>();
  private systemCommands: SimCommand[] = [];
  private readonly delegated = new Map<number, Set<DelegationModule>>();
  private hostPaused = false;
  private deadline?: NodeJS.Timeout;
  private readonly grace = new Map<number, GracePeriod>();
  private readonly finished = new Set<number>();
  private readonly restoring = new Map<string, { player: Player; timer: NodeJS.Timeout }>();

  constructor(
    private readonly state: NetRoomState,
    private readonly onlinePlayers: () => Player[],
    private readonly broadcast: (message: ServerNetMessage) => void,
    private readonly onTimeout: (player: Player) => void,
    private readonly publishSeats: () => void,
    private readonly turnTimeoutMs: number,
    private readonly desktop: boolean,
    private readonly resignationEnabled: boolean,
  ) {}

  prepareStart(): void {
    this.state.phase = 'playing';
    this.state.pipelineDepth = LOCKSTEP_PIPELINE_DEPTH;
    this.state.speed = 1;
    this.state.paused = false;
    this.initialSeats = structuredClone(this.state.seats);
    const { turnTicks, adaptiveSync } = this.state.config;
    this.ticks = adaptiveSync ? Math.max(2, Math.min(5, turnTicks)) : turnTicks;
    if (this.desktop && adaptiveSync) {
      const initial = this.ticks;
      this.adaptTicks(this.connectedHumans());
      // A high reported RTT must never create more command-free game time.
      this.ticks = Math.min(initial, this.ticks);
    }
  }

  start(): void {
    if (this.state.config.autoShelterStart) {
      for (const seat of this.initialSeats) {
        if (seat.occupant === 'human') {
          this.systemCommands.push({ type: 'toggle_auto_shelter', playerId: seat.seatIndex, enabled: true });
        }
      }
    }
    for (let i = 0; i < LOCKSTEP_PIPELINE_DEPTH; i++) this.emitBundle([]);
    this.armDeadline();
  }

  submit(player: Player, turn: number, commands: SimCommand[]): SubmissionError | undefined {
    const { id, seat } = player;
    const { seatIndex } = seat;
    if (this.state.phase !== 'playing' || this.finished.has(seatIndex)) {
      return { code: 'wrong_phase', message: '此席位已结束对局。' };
    }
    const mayDelegate = this.state.config.allowAutopilot && seat.connected && seat.occupant === 'human';
    if (commands.some(command => command.type.startsWith('debug_')
      || (command.type === 'set_player_autopilot' && (this.desktop || !mayDelegate))
      || (command.type === 'set_delegation' && (!this.desktop || !mayDelegate)))) {
      return { code: 'forbidden', message: '联机席位不能提交系统指令。' };
    }
    const depth = this.state.pipelineDepth ?? LOCKSTEP_PIPELINE_DEPTH;
    if (turn < this.nextTurn || turn >= this.nextTurn + depth) {
      return { code: 'wrong_turn', message: '指令回合过期或超前。' };
    }
    const inputs = this.submissions.get(turn) ?? new Map<string, Submission>();
    if (inputs.has(id)) return { code: 'duplicate_turn', message: '此回合已提交。' };
    if (commands.some(command => command.playerId !== seatIndex)) {
      return { code: 'invalid_player_id', message: '指令玩家与发送席位不符。' };
    }
    // Resolve this against the opening roster, just as historical turn
    // validation does. Being promoted when the primary drops does not grant
    // a deputy permission to end the country, and room ownership is unrelated.
    if (commands.some(command => command.type === 'resign') &&
      (!this.desktop || !this.resignationEnabled || seat.clientId !== id ||
        this.initialSeats.find(s => s.seatIndex === seatIndex)?.clientId !== id)) {
      return { code: 'forbidden', message: '仅支持认输的桌面对局可由本席开局主控认输。' };
    }
    // A valid first batch also proves readiness for older clients.
    if (this.restoring.has(id)) {
      this.clearRestore(id);
      this.syncOpeningPause();
    }
    const attributed = this.state.config.allowCoRule || this.desktop;
    inputs.set(id, { seatIndex, commands: attributed ? commands.map(command => ({ ...command, clientId: id })) : commands });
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

  disconnect(player: Player, allowReconnectGrace = true): void {
    const { seat } = player;
    this.clearRestore(player.id);
    if (!allowReconnectGrace && this.desktop) this.discardAuthor(player.id);
    if (this.state.phase !== 'playing' || this.finished.has(seat.seatIndex) || this.finishIfDone()) {
      this.publishSeats();
      return;
    }
    if (seat.connected) {
      this.syncOpeningPause();
      this.publishSeats();
      this.advanceIfReady();
      return;
    }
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
    if (this.finishIfDone()) { this.publishSeats(); return; }
    this.queueAutopilot(seat, true);
    this.refreshPauseRemaining();
    this.broadcast({ type: 'player_disconnected', seatIndex: seat.seatIndex, replacedByAI: true });
    if (wasPaused) this.sendControl();
    this.publishSeats();
    this.advanceIfReady();
  }

  reclaim(player: Player, previousId: string, wasConnected: boolean, waitForOpening: boolean): void {
    const { id, seat } = player;
    this.clearRestore(previousId);
    if (waitForOpening) {
      // Replaying a long history and prewarming assets can take longer than the live turn clock.
      this.restoring.set(id, { player, timer: setTimeout(() => this.onTimeout(player), 120_000).unref() });
      if (this.waitingForOpening()) this.clearDeadline();
    }
    this.clearGrace(seat.seatIndex);
    if (!wasConnected || !this.state.config.allowCoRule) this.discardInputs(seat.seatIndex);
    // A co-ruler can keep the seat live while a second member reconnects.
    // The replay includes only committed turns. Drop this member's old pending
    // batches at that boundary, or fresh submissions would get duplicate_turn.
    else if (this.desktop) this.discardAuthor(previousId);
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

  openingReady(clientId: string): void {
    if (!this.restoring.has(clientId)) return;
    this.clearRestore(clientId);
    this.syncOpeningPause();
    this.advanceIfReady();
  }

  sendOutstandingGrace(send: (message: ServerNetMessage) => void): void {
    for (const [seatIndex, period] of this.grace) {
      send({ type: 'player_disconnected', seatIndex, replacedByAI: false,
        graceRemainingMs: Math.max(0, period.expiresAt - Date.now()) });
    }
  }

  acknowledgeEnd(player: Player): void {
    const seat = player.seat.seatIndex;
    if (this.finished.has(seat) || this.state.phase !== 'playing') return;
    this.finished.add(seat);
    for (const [id, restore] of this.restoring) if (restore.player.seat === player.seat) this.clearRestore(id);
    this.discardInputs(seat);
    if (this.finishIfDone()) this.publishSeats();
    else {
      this.syncOpeningPause();
      this.advanceIfReady();
    }
  }

  hasFinished(seat: number): boolean { return this.finished.has(seat); }

  get remainingGraceMs(): number {
    let end = 0;
    for (const period of this.grace.values()) end = Math.max(end, period.expiresAt);
    return Math.max(0, end - Date.now());
  }

  private finishIfDone(): boolean {
    // Disconnected human seats still have the right to replay and confirm during their grace.
    if (this.state.seats.some(s => (s.occupant === 'human' || (this.state.config.allowCoRule && s.aiReplaced))
      && !this.finished.has(s.seatIndex))) return false;
    this.state.phase = 'ended';
    this.close();
    this.state.paused = false;
    delete this.state.pauseReason;
    delete this.state.pauseRemainingMs;
    return true;
  }

  private clearRestore(id: string): void {
    clearTimeout(this.restoring.get(id)?.timer);
    this.restoring.delete(id);
  }

  private discardInputs(seatIndex: number): void {
    for (const turn of this.submissions.values()) {
      for (const [id, submission] of turn) if (submission.seatIndex === seatIndex) turn.delete(id);
    }
  }

  private discardAuthor(id: string): void {
    for (const turn of this.submissions.values()) turn.delete(id);
  }

  revoke(ids: string[]): void {
    for (const id of ids) {
      this.clearRestore(id);
      this.discardAuthor(id);
    }
    this.syncOpeningPause();
    this.publishSeats();
    this.advanceIfReady();
  }

  private queueAutopilot(seat: NetSeatState, enabled: boolean): void {
    if (this.desktop) {
      const previouslyDelegated = this.delegated.get(seat.seatIndex);
      for (const module of DELEGATION_MODULES) {
        this.systemCommands.push({ type: 'set_delegation', playerId: seat.seatIndex, module,
          delegated: enabled || !!previouslyDelegated?.has(module) });
      }
      return;
    }
    this.systemCommands.push({
      type: 'set_player_autopilot', playerId: seat.seatIndex, enabled, mode: 'full', difficulty: seat.aiDifficulty,
    });
  }

  private clearGrace(seatIndex: number): void {
    clearTimeout(this.grace.get(seatIndex)?.timer);
    this.grace.delete(seatIndex);
  }

  private syncOpeningPause(): void {
    if (!this.desktop || this.state.phase !== 'playing') return;
    const previous = this.state.pauseReason;
    this.refreshPauseRemaining();
    if (previous !== this.state.pauseReason) this.sendControl();
  }

  refreshPauseRemaining(): void {
    // Transport recovery is not simulation recovery. Until a player has
    // replayed the missing seat's history, unpausing lets other clients fill
    // their entire submission pipelines and stay several turns out of phase.
    const syncing = this.desktop && this.restoring.size > 0 && this.waitingForOpening();
    const reason = this.hostPaused ? 'host' : this.grace.size || syncing ? 'reconnect' : undefined;
    this.state.paused = reason !== undefined;
    this.state.pauseReason = reason;
    if (reason === 'reconnect' && this.grace.size) {
      // The room resumes once the last missing seat is resolved.
      this.state.pauseRemainingMs = this.remainingGraceMs;
    } else {
      delete this.state.pauseRemainingMs;
    }
    if (reason) this.clearDeadline();
  }

  private sendControl(): void {
    const { paused, pauseReason, pauseRemainingMs, speed } = this.state;
    this.broadcast({ type: 'match_control', paused: paused ?? false, pauseReason, pauseRemainingMs, speed: speed ?? 1 });
  }

  private connectedHumans(): Player[] {
    return this.onlinePlayers().filter(({ id, seat }) => seat.occupant === 'human'
      && !this.finished.has(seat.seatIndex) && !this.restoring.has(id));
  }

  private waitingForOpening(humans = this.connectedHumans()): boolean {
    return [...this.restoring.values()].some(({ player }) => !humans.some(human => human.seat === player.seat));
  }

  private adaptTicks(humans: Player[]): void {
    if (!this.state.config.adaptiveSync) return;
    let maxRtt = -1;
    for (const seat of humans) maxRtt = Math.max(maxRtt, seat.rttMs ?? -1);
    if (maxRtt < 0) return;
    let target: number;
    if (this.desktop) {
      // Fit an RTT plus jitter into four paced submissions. Increase immediately;
      // reductions respect a cooldown and wait for every active peer to report.
      const coverage = (maxRtt * 1.25 + 18) * (this.state.speed ?? 1);
      target = Math.min(10, Math.ceil(coverage / (DESKTOP_DEPTH * SIM_TICK_MS)));
      if (target < this.ticks && (this.nextTurn - this.lastTickChange < 10
        || humans.some(player => player.rttMs === undefined))) return;
    } else {
      if (this.nextTurn - this.lastTickChange < 10) return;
      target = maxRtt < 45 ? 2 : maxRtt <= 110 ? 3 : maxRtt <= 180 ? 4 : 5;
    }
    if (target !== this.ticks) {
      this.ticks = target;
      this.lastTickChange = this.nextTurn;
    }
  }

  private advanceIfReady(): void {
    if (this.state.phase !== 'playing' || this.state.paused) return;
    const humans = this.connectedHumans();
    if (!humans.length || this.waitingForOpening(humans)) return;
    for (;;) {
      const inputs = this.submissions.get(this.nextTurn);
      if (!inputs || !humans.every(player => inputs.has(player.id))) break;
      this.adaptTicks(humans);
      const commands = this.state.config.allowCoRule
        ? [...inputs.values()].flatMap(input => input.commands)
        : humans.flatMap(player => inputs.get(player.id)!.commands);
      this.submissions.delete(this.nextTurn);
      this.clearDeadline();
      this.emitBundle(commands);
      // Grow admission, not the bootstrap tape: still require every human input
      // for every turn after the original two. Even a reconnect right here has
      // enough history to rebuild the larger window without skipping a turn.
      if (this.desktop && this.state.config.adaptiveSync && this.nextTurn === DESKTOP_DEPTH) {
        this.state.pipelineDepth = DESKTOP_DEPTH;
        this.publishSeats();
      }
    }
    this.armDeadline();
  }

  private emitBundle(playerCommands: LockstepCommand[]): void {
    for (const command of playerCommands) {
      if (command.type !== 'set_delegation') continue;
      const modules = this.delegated.get(command.playerId) ?? new Set<DelegationModule>();
      if (command.delegated) modules.add(command.module);
      else modules.delete(command.module);
      this.delegated.set(command.playerId, modules);
    }
    const systemCommandCount = this.systemCommands.length;
    const commands = systemCommandCount ? this.systemCommands.concat(playerCommands) : playerCommands;
    this.systemCommands.length = 0;
    const bundle = { turn: this.nextTurn++, startTick: this.nextStartTick, ticks: this.ticks, commands, systemCommandCount };
    this.nextStartTick += this.ticks;
    this.bundles.push(bundle);
    this.broadcast({ type: 'turn_bundle', bundle });
  }

  private armDeadline(): void {
    if (this.deadline || this.waitingForOpening() || this.state.phase !== 'playing') return;
    this.deadline = setTimeout(() => {
      this.deadline = undefined;
      const inputs = this.submissions.get(this.nextTurn);
      const missing = this.connectedHumans().filter(player => !inputs?.has(player.id));
      for (const player of missing) this.onTimeout(player);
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
    for (const { timer } of this.restoring.values()) clearTimeout(timer);
    this.restoring.clear();
    this.submissions.clear();
    this.systemCommands.length = 0;
  }
}
