import type { ClientNetMessage, NetRoomState, ServerNetMessage } from '@empire/contracts';
import { LockstepClient } from '../net/lockstep-client.js';
import { MultiplayerLobby } from '../ui/multiplayer-lobby.js';
import { formatChatText, MpChatBar } from '../ui/mp-chat-bar.js';
import { setMultiplayerArchiveViewer } from '../storage/match-archive.js';
import { game, registry, showToast, sound } from './game-state.js';
import '../ui/network-status.css';

type MatchEntry = Extract<ServerNetMessage, { type: 'match_started' | 'reconnect_snapshot' }>;
type RoomEntry = Extract<ClientNetMessage, { type: 'create_room' | 'join_room' | 'reconnect_room' }>;
const sessionKey = 'empire.mp.session';
const retryDelays = [1000, 2000, 4000, 8000, 12000] as const;

export class MultiplayerSession {
  readonly client: LockstepClient;
  readonly lobby: MultiplayerLobby;
  private readonly status = document.createElement('span');
  private readonly banner = document.createElement('aside');
  private chatBar?: MpChatBar;
  private address = '';
  private myClientId?: string;
  private currentRoom?: NetRoomState;
  private reconnectToken?: string;
  private savedAt = 0;
  private connection = 0;
  private rtt?: number;
  private ended = false;
  private retrying = false;
  private openingRetry = false;
  private timedOut = false;
  private restoring = false;
  private attempts = 0;
  private timer?: ReturnType<typeof setTimeout>;
  private disconnected?: string;
  private syncPercent?: number;
  private desyncTick?: number;
  private readonly grace = new Map<number, number>();
  private clock?: ReturnType<typeof setInterval>;

  constructor(
    private readonly launch: (entry: MatchEntry) => void,
    private readonly onControl: (paused: boolean, speed: number) => void,
    private readonly exportDesync: (tick: number) => void,
  ) {
    this.client = new LockstepClient({
      onMessage: message => this.receive(message),
      onLatency: ms => {
        this.rtt = Math.round(ms);
        this.showLatency();
        // The lobby offers credentials from the last 30 minutes, including in long live matches.
        if (!this.ended && !this.disconnected && this.reconnectToken && Date.now() - this.savedAt >= 15 * 60_000) {
          this.saveCredential(this.client.localPlayerId);
        }
      },
      onDisconnect: (reason, retryable) => this.linkLost(reason, retryable),
    });
    this.lobby = new MultiplayerLobby(registry, {
      connect: (address, request) => { void this.enter(address, request); },
      send: message => {
        const sent = message.type === 'chat' ? this.client.sendChat(message.text) : this.client.send(message);
        if (!sent) this.lobby.error('与房间服的连接已中断', true);
      },
      leave: () => this.leave(),
    });
    this.status.id = 'net-status';
    this.status.hidden = true;
    document.querySelector('.time-group')!.append(this.status);
    this.banner.id = 'mp-banner';
    this.banner.hidden = true;
    this.banner.setAttribute('role', 'status');
    document.body.append(this.banner);
  }

  get isHost(): boolean {
    return !!this.myClientId && this.currentRoom?.hostClientId === this.myClientId;
  }

  private async enter(address: string, request: RoomEntry): Promise<void> {
    this.address = address;
    this.restoring = request.type === 'reconnect_room';
    this.myClientId = undefined;
    this.rtt = undefined;
    const attempt = ++this.connection;
    try {
      await this.client.connect(address);
      if (attempt !== this.connection) return;
      if (!this.client.send(request)) throw new Error('未能发送房间请求');
      if (this.retrying) {
        this.timer = setTimeout(() => this.retryFailed('房间服未返回战局快照。'), 8000);
      }
    } catch (error) {
      if (attempt !== this.connection) return;
      const reason = error instanceof Error ? error.message : '连接房间服失败';
      if (this.retrying) this.retryFailed(reason);
      else this.lobby.error(reason, true);
    }
  }

  private updateRoom(msg: MatchEntry | Extract<ServerNetMessage, { type: 'room_state' }>): void {
    this.currentRoom = msg.room;
    game.multiplayerAutopilotAllowed = Boolean(msg.room.config.allowAutopilot);
    if (msg.reconnectToken && msg.yourSeatIndex >= 0 && !this.ended) {
      this.reconnectToken = msg.reconnectToken;
      this.saveCredential(msg.yourSeatIndex);
    }
    for (const seat of msg.room.seats) {
      if (seat.occupant !== 'human' || seat.connected) this.grace.delete(seat.seatIndex);
    }
    this.showLatency();
  }

  private saveCredential(seatIndex: number): void {
    const seat = this.currentRoom?.seats.find(seat => seat.seatIndex === seatIndex);
    if (!this.currentRoom || !seat) return;
    this.savedAt = Date.now();
    try {
      sessionStorage.setItem(sessionKey, JSON.stringify({
        address: this.address, roomCode: this.currentRoom.roomCode, seatIndex,
        reconnectToken: this.reconnectToken, playerName: seat.name, savedAt: this.savedAt,
      }));
    } catch { /* Private browsing can still reconnect within this page. */ }
  }

  private forgetCredential(): void {
    this.reconnectToken = undefined;
    try { sessionStorage.removeItem(sessionKey); } catch { /* Storage may be disabled. */ }
  }

  private linkLost(reason: string, retryable = true): void {
    game.multiplayerAutopilotAllowed = false;
    this.closeChatBar();
    if (!game.multiplayer) { this.lobby.error(reason, true); return; }
    if (this.ended || game.matchEnded) return;
    game.readOnly = true;
    this.syncPercent = undefined;
    this.disconnected = reason;
    this.rtt = undefined;
    this.showLatency();
    if (retryable && this.reconnectToken) this.retryFailed(reason);
    else {
      this.stopRetry();
      this.drawBanner();
    }
  }

  private retryFailed(reason: string): void {
    this.disconnected = reason;
    this.retrying = true;
    this.openingRetry = false;
    this.connection++;
    this.client.close();
    clearTimeout(this.timer);
    const delay = retryDelays[this.attempts];
    if (delay !== undefined) this.timer = setTimeout(() => this.retryNow(), delay);
    this.drawBanner();
  }

  private retryNow(): void {
    if (!this.retrying || !this.currentRoom || !this.reconnectToken) return;
    clearTimeout(this.timer);
    this.attempts++;
    this.openingRetry = true;
    this.drawBanner();
    void this.enter(this.address, {
      type: 'reconnect_room', roomCode: this.currentRoom.roomCode, reconnectToken: this.reconnectToken,
    });
  }

  private stopRetry(): void {
    clearTimeout(this.timer);
    this.retrying = false;
    this.openingRetry = false;
    this.attempts = 0;
  }

  requestSpeed(requested: number): void {
    if (this.disconnected) { showToast('连接恢复后可调整对局速度。', 'warn'); return; }
    if (!this.isHost) { showToast('联机对局的暂停与倍速仅由房主控制', 'warn'); return; }
    if (requested === 0) {
      if (this.currentRoom?.pauseReason === 'reconnect') showToast('队友正在重连，可等待或选择由 AI 接管。');
      else this.client.setMatchPause(!this.currentRoom?.paused);
      return;
    }
    const speed = requested >= 2 ? 2 : requested === 1.5 ? 1.5 : 1;
    if (requested > 2) showToast('联机最高支持 2× 倍速。', 'warn');
    if (speed !== (this.currentRoom?.speed ?? 1)) this.client.setMatchSpeed(speed);
    if (this.currentRoom?.paused && this.currentRoom.pauseReason !== 'reconnect') this.client.setMatchPause(false);
  }

  private showLatency(): void {
    const room = this.currentRoom;
    if (!room) return;
    this.status.textContent = [this.isHost ? '房主' : '联机',
      this.disconnected ? '已断线' : this.rtt === undefined ? '同步中' : this.rtt + ' ms', room.roomCode].join(' · ');
    this.status.dataset.latency = this.disconnected || (this.rtt ?? 0) > 220 ? 'high' : (this.rtt ?? 0) > 120 ? 'medium' : 'low';
    this.status.title = `${room.config.adaptiveSync ? '自适应同步' : '固定步长同步'} · 每回合 ${this.client.turnTicks || room.config.turnTicks} tick`;
  }

  private start(msg: MatchEntry): void {
    this.stopRetry();
    this.restoring = false;
    this.timedOut = false;
    this.disconnected = undefined;
    this.desyncTick = undefined;
    this.ended = false;
    this.grace.clear();
    this.updateRoom(msg);
    this.status.hidden = false;
    this.lobby.hide();
    this.closeChatBar();
    this.syncPercent = msg.type === 'reconnect_snapshot' ? 0 : undefined;
    setMultiplayerArchiveViewer(msg.yourSeatIndex);
    game.readOnly = false;
    this.launch(msg);
    if (!game.multiplayer) return;
    this.onControl(!!msg.room.paused, msg.room.speed ?? 1);
    this.drawBanner();
    this.chatBar = new MpChatBar(document.getElementById('orders-dock')!, text => {
      if (this.client.sendChat(text)) return true;
      showToast('聊天消息未能发送，请检查房间连接。', 'warn');
      return false;
    });
  }

  catchUp(done: number, total: number): void {
    if (this.disconnected || this.ended) return;
    const percent = total ? Math.floor(100 * done / total) : 100;
    if (this.syncPercent === percent) return;
    this.syncPercent = percent;
    this.drawBanner();
  }

  openingReady(): void {
    if (this.ended || this.disconnected) return;
    this.client.openingReady();
    this.syncPercent = undefined;
    this.drawBanner();
  }

  private receive(msg: ServerNetMessage): void {
    switch (msg.type) {
      case 'welcome':
        this.myClientId = msg.clientId;
        break;
      case 'room_state':
        if (!this.ended) {
          this.updateRoom(msg);
          if (msg.room.phase === 'ended') this.matchEnded();
          else if (game.multiplayer) this.drawBanner();
          else this.lobby.sync(msg.room, msg.yourSeatIndex);
        }
        break;
      case 'chat':
        sound.playChatChime(msg.text.trim());
        if (this.chatBar) this.chatBar.showMessage(msg.senderName, formatChatText(msg.text), msg.seatIndex);
        else this.lobby.chat(msg.senderName, formatChatText(msg.text));
        break;
      case 'kicked':
        this.forgetCredential();
        break;
      case 'error':
        if (msg.code === 'turn_timeout') {
          this.timedOut = true;
        } else if (this.restoring && (msg.code === 'room_not_found' || msg.code === 'invalid_token' || msg.code === 'match_ended')) {
          this.client.close();
          this.forgetCredential();
          this.linkLost(msg.message, false);
        } else if (this.retrying) this.retryFailed(msg.message);
        else if (game.multiplayer) showToast(msg.message, 'warn');
        else this.lobby.error(msg.message);
        break;
      case 'match_started':
      case 'reconnect_snapshot':
        this.start(msg);
        break;
      case 'turn_bundle':
        if (game.multiplayer && !this.ended && !game.matchEnded) game.worker?.postMessage(msg);
        break;
      case 'match_control':
        if (!this.currentRoom || !game.multiplayer || this.ended) break;
        Object.assign(this.currentRoom, { paused: msg.paused, pauseReason: msg.pauseReason, speed: msg.speed });
        this.onControl(msg.paused, msg.speed);
        this.drawBanner();
        break;
      case 'player_disconnected':
        if (!game.multiplayer || this.ended) break;
        if (msg.replacedByAI) {
          this.grace.delete(msg.seatIndex);
          game.worker?.postMessage(msg);
          showToast(`${msg.seatIndex + 1} 号席位已由 AI 接管`, 'warn');
        } else {
          this.grace.set(msg.seatIndex, Date.now() + (msg.graceRemainingMs ?? 0));
        }
        this.drawBanner();
        break;
      case 'player_reconnected':
        if (game.multiplayer && !this.ended) {
          this.grace.delete(msg.seatIndex);
          this.drawBanner();
          showToast(`玩家 ${msg.name}（${msg.seatIndex + 1} 号）已重新连回战局`);
        }
        break;
      case 'desync_detected':
        if (game.multiplayer && !this.ended) {
          this.desyncTick = msg.tick;
          this.drawBanner();
        }
        break;
    }
  }

  private action(label: string, click: () => void): void {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.onclick = click;
    this.banner.append(button);
  }

  private drawBanner(): void {
    clearInterval(this.clock);
    this.banner.replaceChildren();
    if (this.ended) { this.banner.hidden = true; return; }
    if (this.disconnected) {
      if (this.retrying) {
        const attempt = this.attempts + (this.openingRetry ? 0 : 1);
        this.banner.append(attempt <= retryDelays.length
          ? `连接已中断，正在第 ${attempt}/5 次自动重连…`
          : `自动重连 5 次均未成功 · ${this.disconnected}`);
        this.action('手动重试', () => { this.attempts = 0; this.retryNow(); });
      } else {
        this.banner.append(this.disconnected + ' 可从 F10 返回主页。');
        if (this.timedOut && this.reconnectToken) this.action('手动重试', () => {
          this.retrying = true;
          this.retryNow();
        });
      }
    } else if (this.syncPercent !== undefined) {
      const progress = document.createElement('progress');
      progress.max = 100;
      progress.value = this.syncPercent;
      this.banner.append(`正在同步战局进度 ${this.syncPercent}%…`, progress);
    } else {
      for (const [seat, deadline] of this.grace) {
        const countdown = document.createElement('span');
        countdown.dataset.until = String(deadline);
        this.banner.append(`⏳ ${seat + 1} 号玩家断线，等待重连`, countdown);
        if (this.isHost) this.action('立即由 AI 接管并继续', () => { this.client.forceAiTakeover(seat); });
      }
      if (this.grace.size) {
        const tick = () => {
          for (const el of this.banner.querySelectorAll<HTMLElement>('[data-until]')) {
            el.textContent = `（剩余 ${Math.max(0, Math.ceil((Number(el.dataset.until) - Date.now()) / 1000))}s）`;
          }
        };
        tick();
        this.clock = setInterval(tick, 1000);
      }
      if (this.currentRoom?.paused && this.currentRoom.pauseReason !== 'reconnect') {
        this.banner.append('⏸ 房主已暂停对局');
        if (this.isHost) this.action('继续对局', () => { this.client.setMatchPause(false); });
      }
    }
    if (this.desyncTick !== undefined) {
      const tick = this.desyncTick;
      this.banner.append(`同步异常 · 第 ${tick} tick`);
      this.action('导出同步诊断录像', () => this.exportDesync(tick));
    }
    this.banner.hidden = !this.banner.hasChildNodes();
  }

  private closeChatBar(): void {
    this.chatBar?.dispose();
    this.chatBar = undefined;
  }

  matchEnded(): void {
    game.multiplayerAutopilotAllowed = false;
    this.client.finishMatch();
    this.ended = true;
    if (this.retrying) {
      this.connection++;
      this.client.close();
    }
    this.stopRetry();
    this.forgetCredential();
    this.grace.clear();
    this.drawBanner();
  }

  leave(): void {
    this.connection++;
    this.client.send({ type: 'leave_room' });
    this.client.close();
    this.matchEnded();
    this.closeChatBar();
    setMultiplayerArchiveViewer(undefined);
    this.status.hidden = true;
    this.currentRoom = undefined;
    this.myClientId = undefined;
    this.disconnected = undefined;
    this.ended = false;
    this.rtt = undefined;
  }
}
