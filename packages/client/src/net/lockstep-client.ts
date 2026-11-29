import {
  LOCKSTEP_PIPELINE_DEPTH, LOCKSTEP_PROTOCOL_VERSION, REPLAY_SIMULATION_VERSION, SIM_TICK_MS,
  type ClientNetMessage, type NetRoomState, type ServerNetMessage, type SimCommand,
} from '@empire/contracts';
import { parseRelayMessage } from './relay-message.js';

declare const __EMPIRE_SIMULATION_BUILD__: string;
const simulationBuild = typeof __EMPIRE_SIMULATION_BUILD__ === 'string' ? __EMPIRE_SIMULATION_BUILD__ : REPLAY_SIMULATION_VERSION;

interface LockstepEvents {
  onMessage(message: ServerNetMessage): void;
  onLatency(milliseconds: number): void;
  onDisconnect(reason: string, retryable?: boolean): void;
}

const connectionHelp = '无法连接房间服。请检查地址，或在项目目录运行 pnpm mp:server 后重试。';

export class LockstepClient {
  private socket?: WebSocket;
  private cancelOpening?: () => void;
  private heartbeat?: ReturnType<typeof setInterval>;
  private flushTimer?: ReturnType<typeof setTimeout>;
  private defaultTicks = 0;
  private allowAutopilot = false;
  private effectiveTicks = 0;
  private depth = LOCKSTEP_PIPELINE_DEPTH;
  private speed = 1;
  private paused = false;
  private nextBundle = 0;
  private nextSendTurn = 0;
  // Each authoritative bundle opens exactly one future input slot, with its own tick budget.
  private readonly sendSlots: number[] = [];
  private paceAnchor = 0;
  private lastRttMs?: number;
  private pending: SimCommand[] = [];
  private openingTurns?: Extract<ServerNetMessage, { type: 'turn_bundle' | 'player_disconnected' | 'player_reconnected' }>[];
  localPlayerId = -1;

  constructor(private readonly events: LockstepEvents) {}

  get turnTicks(): number { return this.effectiveTicks; }

  async connect(address: string): Promise<void> {
    this.close();
    let socket: WebSocket;
    try {
      const url = new URL(address);
      if (url.protocol !== 'ws:' && url.protocol !== 'wss:') throw new Error();
      socket = new WebSocket(url);
    } catch {
      throw new Error('请输入有效的 ws:// 或 wss:// 房间服地址。' + connectionHelp);
    }
    this.socket = socket;
    await new Promise<void>((resolve, reject) => {
      const timeout = setTimeout(() => fail(connectionHelp), 8000);
      let opened = false;
      this.cancelOpening = () => {
        clearTimeout(timeout);
        reject(new Error('连接已取消'));
      };
      const fail = (reason: string, retryable = true) => {
        if (socket !== this.socket) return;
        clearTimeout(timeout);
        this.cancelOpening = undefined;
        this.close();
        if (opened) this.events.onDisconnect(reason, retryable);
        else reject(new Error(reason));
      };
      socket.onopen = () => {
        if (socket !== this.socket) return;
        clearTimeout(timeout);
        this.cancelOpening = undefined;
        opened = true;
        const ping = () => this.send({ type: 'ping', sentAt: performance.now(), rttMs: this.lastRttMs });
        ping();
        this.heartbeat = setInterval(ping, 3000);
        resolve();
      };
      socket.onerror = () => fail(connectionHelp);
      socket.onclose = () => fail(opened ? '与房间服的连接已中断。' : connectionHelp);
      socket.onmessage = ({ data }) => {
        if (socket !== this.socket) return;
        let message: ServerNetMessage;
        try {
          message = parseRelayMessage(JSON.parse(data));
        } catch {
          fail('房间服消息格式不兼容，请确认双方游戏版本一致。', false);
          return;
        }
        if (message.type === 'welcome' && message.protocolVersion !== LOCKSTEP_PROTOCOL_VERSION) {
          fail('房间服协议版本不一致，请同步游戏版本。', false);
          return;
        }
        this.receive(message);
      };
    });
  }

  send(message: ClientNetMessage): boolean {
    if (this.socket?.readyState !== WebSocket.OPEN) return false;
    if (message.type === 'create_room' || message.type === 'join_room' || message.type === 'reconnect_room') {
      this.socket.send(JSON.stringify({ ...message, protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild,
        ...(message.type === 'reconnect_room' && { waitForOpening: true }) }));
      return true;
    }
    this.socket.send(JSON.stringify(message));
    return true;
  }

  setMatchPause(paused: boolean): boolean { return this.send({ type: 'set_match_pause', paused }); }
  setMatchSpeed(speed: 1 | 1.5 | 2): boolean { return this.send({ type: 'set_match_speed', speed }); }
  forceAiTakeover(seatIndex: number): boolean { return this.send({ type: 'force_ai_takeover', seatIndex }); }

  sendChat(text: string): boolean {
    const body = text.trim();
    return this.localPlayerId >= 0 && body.length > 0 && body.length <= 160 &&
      this.send({ type: 'chat', text: body });
  }

  queueCommand(command: SimCommand): boolean {
    if (!this.defaultTicks || this.openingTurns || !this.isPlayerInput(command)) return false;
    this.pending.push(command);
    return true;
  }

  sendTurnCommands(turn: number, commands: SimCommand[]): boolean {
    if (this.paused || this.openingTurns || !this.sendSlots.length || turn !== this.nextSendTurn ||
        commands.some(command => !this.isPlayerInput(command))) return false;
    if (!this.send({ type: 'turn_commands', turn, commands })) return false;
    this.nextSendTurn++;
    this.sendSlots.shift();
    this.paceAnchor = performance.now();
    clearTimeout(this.flushTimer);
    this.flushTimer = undefined;
    this.scheduleFlush();
    return true;
  }

  private isPlayerInput(command: SimCommand): boolean {
    return command.playerId === this.localPlayerId && !command.type.startsWith('debug_') &&
      (command.type !== 'set_player_autopilot' || this.allowAutopilot);
  }

  openingReady(): void {
    const turns = this.openingTurns;
    if (!turns) return;
    this.openingTurns = undefined;
    this.paceAnchor = performance.now();
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify({ type: 'match_opening_ready' }));
    for (const turn of turns) this.events.onMessage(turn);
    this.scheduleFlush();
  }

  finishMatch(): void {
    if (this.defaultTicks && this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ type: 'match_finished' }));
    }
    this.resetTurns();
    clearInterval(this.heartbeat);
  }

  private receive(message: ServerNetMessage): void {
    if (message.type === 'kicked' || (message.type === 'error' &&
        (message.code === 'turn_timeout' || message.code === 'version_mismatch'))) {
      this.close();
      this.events.onMessage(message);
      this.events.onDisconnect(message.type === 'kicked' ? message.reason : message.message, false);
      return;
    }
    if (message.type === 'match_started' || message.type === 'reconnect_snapshot') {
      this.beginMatch(message.room);
      this.localPlayerId = message.yourSeatIndex;
      if (message.type === 'reconnect_snapshot') {
        this.openingTurns = [];
        const history = message.bundles;
        const last = history.at(-1);
        this.nextBundle = Math.max(message.currentTurn, last ? last.turn + 1 : 0);
        this.nextSendTurn = Math.max(this.depth, this.nextBundle);
        this.effectiveTicks = last?.ticks ?? this.defaultTicks;
        // Historical bundles will be replayed by the worker. Only submit vacant future turns.
        for (let t = this.nextSendTurn; t < this.nextBundle + this.depth; t++) {
          this.sendSlots.push(history[t - this.depth]?.ticks ?? this.effectiveTicks);
        }
      }
    } else if (message.type === 'room_state') {
      this.localPlayerId = message.yourSeatIndex;
      if (message.room.phase !== 'playing') this.resetTurns();
      else if (this.defaultTicks) this.applyControl(message.room.paused ?? this.paused, message.room.speed ?? this.speed);
    } else if (message.type === 'match_control') {
      this.applyControl(message.paused, message.speed);
    } else if (message.type === 'turn_bundle') {
      const { turn } = message.bundle;
      if (!this.defaultTicks || turn < this.nextBundle) return;
      if (turn !== this.nextBundle) {
        this.close();
        this.events.onDisconnect('回合记录不连续，需要重新同步战局。', true);
        return;
      }
      this.nextBundle++;
      this.effectiveTicks = message.bundle.ticks ?? this.defaultTicks;
      // A submission sent just before disconnect may already have advanced the relay.
      if (turn >= this.nextSendTurn) {
        clearTimeout(this.flushTimer);
        this.flushTimer = undefined;
        this.sendSlots.splice(0, turn + 1 - this.nextSendTurn);
        this.nextSendTurn = turn + 1;
      }
      this.sendSlots.push(this.effectiveTicks);
      if (this.openingTurns) { this.openingTurns.push(message); return; }
      this.scheduleFlush();
    } else if (this.openingTurns && (message.type === 'player_reconnected' ||
        (message.type === 'player_disconnected' && message.replacedByAI))) {
      // Preserve the notification's wire position for historical relays without source prefixes.
      this.openingTurns.push(message);
      return;
    } else if (message.type === 'pong') {
      this.lastRttMs = Math.min(60_000, Math.max(0, Math.round(performance.now() - message.sentAt)));
      this.events.onLatency(this.lastRttMs);
    }
    this.events.onMessage(message);
  }

  private beginMatch(room: NetRoomState): void {
    this.resetTurns();
    this.defaultTicks = this.effectiveTicks = room.config.turnTicks;
    this.allowAutopilot = room.config.allowAutopilot;
    this.depth = room.pipelineDepth ?? LOCKSTEP_PIPELINE_DEPTH;
    this.nextSendTurn = this.depth;
    this.speed = room.speed ?? 1;
    this.paused = !!room.paused;
    this.paceAnchor = performance.now();
  }

  private applyControl(paused: boolean, speed: number): void {
    if (paused === this.paused && speed === this.speed) return;
    clearTimeout(this.flushTimer);
    this.flushTimer = undefined;
    const now = performance.now();
    this.paceAnchor = this.paused ? now : now - (now - this.paceAnchor) * this.speed / speed;
    this.paused = paused;
    this.speed = speed;
    this.scheduleFlush();
  }

  private scheduleFlush(): void {
    const ticks = this.sendSlots[0];
    if (ticks === undefined || this.paused || this.openingTurns || this.flushTimer !== undefined) return;
    const delay = this.paceAnchor + ticks * SIM_TICK_MS / this.speed - performance.now();
    this.flushTimer = setTimeout(() => {
      this.flushTimer = undefined;
      if (this.sendTurnCommands(this.nextSendTurn, this.pending)) this.pending = [];
    }, Math.max(0, delay));
  }

  private resetTurns(): void {
    clearTimeout(this.flushTimer);
    this.flushTimer = undefined;
    this.defaultTicks = this.effectiveTicks = 0;
    this.allowAutopilot = false;
    this.nextBundle = this.nextSendTurn = 0;
    this.sendSlots.length = 0;
    this.pending = [];
    this.openingTurns = undefined;
  }

  close(): void {
    const socket = this.socket;
    this.socket = undefined;
    this.cancelOpening?.();
    this.cancelOpening = undefined;
    this.localPlayerId = -1;
    this.lastRttMs = undefined;
    this.resetTurns();
    clearInterval(this.heartbeat);
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
  }
}
