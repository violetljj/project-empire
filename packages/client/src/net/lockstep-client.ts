import {
  SIM_TICK_MS, ServerNetMessageSchema,
  type ClientNetMessage, type ServerNetMessage, type SimCommand,
} from '@empire/contracts';

interface LockstepEvents {
  onMessage(message: ServerNetMessage): void;
  onLatency(milliseconds: number): void;
  onDisconnect(reason: string): void;
}

const connectionHelp = '无法连接房间服。请检查地址，或在项目目录运行 pnpm mp:server 后重试。';

export class LockstepClient {
  private socket?: WebSocket;
  private cancelOpening?: () => void;
  private heartbeat?: ReturnType<typeof setInterval>;
  private flushTimer?: ReturnType<typeof setTimeout>;
  private turnMs = 0;
  private nextTurn = 0;
  private nextDeadline = 0;
  private lastSentTurn = -1;
  private pending: SimCommand[] = [];
  localPlayerId = -1;

  constructor(private readonly events: LockstepEvents) {}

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
      const fail = (reason: string) => {
        if (socket !== this.socket) return;
        clearTimeout(timeout);
        this.cancelOpening = undefined;
        this.close();
        if (opened) this.events.onDisconnect(reason);
        else reject(new Error(reason));
      };
      socket.onopen = () => {
        if (socket !== this.socket) return;
        clearTimeout(timeout);
        this.cancelOpening = undefined;
        opened = true;
        const ping = () => this.send({ type: 'ping', sentAt: performance.now() });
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
          message = ServerNetMessageSchema.parse(JSON.parse(data));
        } catch {
          fail('房间服消息格式不兼容，请确认双方游戏版本一致。');
          return;
        }
        this.receive(message);
      };
    });
  }

  send(message: ClientNetMessage): boolean {
    if (this.socket?.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify(message));
    return true;
  }

  sendChat(text: string): boolean {
    const body = text.trim();
    return this.localPlayerId >= 0 && body.length > 0 && body.length <= 160 &&
      this.send({ type: 'chat', text: body });
  }

  queueCommand(command: SimCommand): boolean {
    if (!this.turnMs || command.playerId !== this.localPlayerId || command.type.startsWith('debug_')) return false;
    this.pending.push(command);
    return true;
  }

  sendTurnCommands(turn: number, commands: SimCommand[]): boolean {
    if (!this.turnMs || turn !== this.nextTurn || turn <= this.lastSentTurn ||
        commands.some(command => command.playerId !== this.localPlayerId || command.type.startsWith('debug_'))) return false;
    if (!this.send({ type: 'turn_commands', turn, commands })) return false;
    this.lastSentTurn = turn;
    return true;
  }

  private receive(message: ServerNetMessage): void {
    if (message.type === 'error' && message.code === 'turn_timeout') {
      // The relay released this seat to its AI without closing the socket.
      this.close();
      this.events.onDisconnect(message.message);
      return;
    }
    if (message.type === 'match_started') {
      this.resetTurns();
      this.localPlayerId = message.yourSeatIndex;
      this.turnMs = message.room.config.turnTicks * SIM_TICK_MS;
    } else if (message.type === 'room_state') {
      this.localPlayerId = message.yourSeatIndex;
      if (message.room.phase !== 'playing') this.resetTurns();
    } else if (message.type === 'turn_bundle') {
      const { turn } = message.bundle;
      if (!this.turnMs || turn < this.nextTurn) return;
      this.nextTurn = turn + 1;
      clearTimeout(this.flushTimer);
      const now = performance.now();
      // Pace the relay using simulation time. One empty submission per seat also advances quiet turns.
      this.nextDeadline = this.nextDeadline ? Math.max(now, this.nextDeadline + this.turnMs) : now + this.turnMs;
      this.flushTimer = setTimeout(() => {
        if (this.sendTurnCommands(turn + 1, this.pending)) this.pending = [];
      }, this.nextDeadline - now);
    } else if (message.type === 'pong') {
      this.events.onLatency(Math.max(0, Math.round(performance.now() - message.sentAt)));
    }
    this.events.onMessage(message);
  }

  private resetTurns(): void {
    clearTimeout(this.flushTimer);
    this.turnMs = 0;
    this.nextTurn = 0;
    this.nextDeadline = 0;
    this.lastSentTurn = -1;
    this.pending = [];
  }

  close(): void {
    const socket = this.socket;
    this.socket = undefined;
    this.cancelOpening?.();
    this.cancelOpening = undefined;
    this.localPlayerId = -1;
    this.resetTurns();
    clearInterval(this.heartbeat);
    if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
  }
}
