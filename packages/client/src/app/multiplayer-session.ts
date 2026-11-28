import type { NetRoomState, ServerNetMessage } from '@empire/contracts';
import { LockstepClient } from '../net/lockstep-client.js';
import { MultiplayerLobby } from '../ui/multiplayer-lobby.js';
import { formatChatText, MpChatBar } from '../ui/mp-chat-bar.js';
import { setMultiplayerArchiveViewer } from '../storage/match-archive.js';
import { game, registry, showToast, sound } from './game-state.js';
import '../ui/network-status.css';

export class MultiplayerSession {
  readonly client: LockstepClient;
  readonly lobby: MultiplayerLobby;
  private readonly status = document.createElement('span');
  private chatBar?: MpChatBar;
  private roomCode = '';
  private connection = 0;
  private warning = false;
  private rtt?: number;

  constructor(private readonly launch: (room: NetRoomState, seat: number) => void) {
    this.client = new LockstepClient({
      onMessage: message => this.receive(message),
      onLatency: ms => { this.rtt = Math.round(ms); this.showLatency(); },
      onDisconnect: reason => {
        this.closeChatBar();
        if (!game.multiplayer) { this.lobby.error(reason, true); return; }
        game.readOnly = true;
        this.alert('房间连接已断开', reason + ' 可从 F10 返回主页。');
      },
    });
    this.lobby = new MultiplayerLobby(registry, {
      connect: async (address, request) => {
        const attempt = ++this.connection;
        try {
          await this.client.connect(address);
          if (attempt === this.connection && !this.client.send(request)) this.lobby.error('未能发送房间请求', true);
        } catch (error) {
          if (attempt === this.connection) this.lobby.error(error instanceof Error ? error.message : '连接房间服失败', true);
        }
      },
      send: message => {
        const sent = message.type === 'chat' ? this.client.sendChat(message.text) : this.client.send(message);
        if (!sent) this.lobby.error('与房间服的连接已中断', true);
      },
      leave: () => this.leave(),
    });
    this.status.id = 'net-status';
    this.status.hidden = true;
    document.querySelector('.time-group')!.append(this.status);
  }

  private showLatency(): void {
    if (!this.roomCode || this.warning) return;
    this.status.textContent = `联机 · ${this.rtt === undefined ? '同步中' : this.rtt + ' ms'} · ${this.roomCode}`;
    this.status.title = '房间往返延迟与房间码';
  }

  private alert(label: string, detail: string): void {
    this.warning = true;
    this.status.dataset.alert = 'true';
    this.status.textContent = label;
    this.status.title = detail;
    showToast(label + '　' + detail, 'error');
  }

  private receive(msg: ServerNetMessage): void {
    switch (msg.type) {
      case 'room_state':
        if (!game.multiplayer) this.lobby.sync(msg.room, msg.yourSeatIndex);
        break;
      case 'chat':
        sound.playChatChime(msg.text.trim());
        if (this.chatBar) this.chatBar.showMessage(msg.senderName, formatChatText(msg.text), msg.seatIndex);
        else this.lobby.chat(msg.senderName, formatChatText(msg.text));
        break;
      case 'error':
        if (game.multiplayer) showToast(msg.message, 'warn');
        else this.lobby.error(msg.message);
        break;
      case 'match_started':
        this.closeChatBar();
        this.roomCode = msg.room.roomCode;
        this.warning = false;
        delete this.status.dataset.alert;
        this.status.hidden = false;
        this.showLatency();
        this.lobby.hide();
        setMultiplayerArchiveViewer(msg.yourSeatIndex);
        this.launch(msg.room, msg.yourSeatIndex);
        this.chatBar = new MpChatBar(document.getElementById('orders-dock')!, text => {
          if (this.client.sendChat(text)) return true;
          showToast('聊天消息未能发送，请检查房间连接。', 'warn');
          return false;
        });
        break;
      case 'turn_bundle':
        if (game.multiplayer && !game.matchEnded) game.worker?.postMessage(msg);
        break;
      case 'player_disconnected':
        if (game.multiplayer) {
          game.worker?.postMessage(msg);
          showToast(`${msg.seatIndex + 1} 号席位断线${msg.replacedByAI ? '，由 AI 接管' : ''}`, 'warn');
        }
        break;
      case 'desync_detected':
        if (game.multiplayer) this.alert(`同步异常 · 第 ${msg.tick} tick`, '各方战局校验值不一致。');
        break;
    }
  }

  private closeChatBar(): void {
    this.chatBar?.dispose();
    this.chatBar = undefined;
  }

  leave(): void {
    this.connection++;
    this.client.close();
    this.closeChatBar();
    setMultiplayerArchiveViewer(undefined);
    this.status.hidden = true;
    this.roomCode = '';
    this.warning = false;
    this.rtt = undefined;
  }
}
