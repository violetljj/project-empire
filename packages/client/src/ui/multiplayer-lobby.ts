import type { ClientNetMessage, NetRoomConfig, NetRoomState, NetSeatState } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { campaignDialog } from './campaign-heraldry.js';
import { MAP_SIZES } from './lobby-roster.js';
import { hudIcon } from './svg-icons.js';
import './multiplayer-lobby.css';

type EntryRequest = Extract<ClientNetMessage, { type: 'create_room' | 'join_room' }>;
interface RoomActions {
  connect(address: string, request: EntryRequest): void;
  send(message: ClientNetMessage): void;
  leave(): void;
}
const defaultAddress = 'ws://127.0.0.1:8787';
const difficulties = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' };
const labels = {
  mapSize: '地图尺寸', templateId: '战场地图', victoryMode: '胜利条件', spawnLayout: '出生分布',
  startingAge: '起始时代', startingResourcesMode: '起始资源', revealMode: '地图探索',
  maxPopulationCap: '人口上限', treatyMinutes: '停战期', seed: '地图种子',
  seasonsEnabled: '动态四季', diplomacyLocked: '锁定外交',
} satisfies Partial<Record<keyof NetRoomConfig, string>>;
type Rule = keyof typeof labels;

function options(select: HTMLSelectElement, choices: Iterable<readonly [string | number, string]>) {
  for (const [value, label] of choices) select.add(new Option(label, String(value)));
}

export class MultiplayerLobby {
  private readonly dialog = campaignDialog('multiplayer-lobby', 'mp-title', () => this.close());
  private readonly get = <T extends HTMLElement>(selector: string) => this.dialog.querySelector<T>(selector)!;
  private room?: NetRoomState;
  private localSeat = -1;
  private rows: HTMLElement[] = [];

  constructor(registry: ContentRegistry, private readonly actions: RoomActions) {
    this.dialog.innerHTML = `
      <section class="campaign-book mp-book">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('formationFlank')}</span><h2 id="mp-title">多人联机房间</h2></div>
          <button class="campaign-close" type="button" aria-label="关闭联机房间">${hudIcon('close')}</button>
        </header>
        <div class="mp-content">
          <div id="mp-feedback" role="status" hidden><span></span> <small hidden>在项目目录运行 <code>pnpm mp:server</code> 启动本地房间服。</small></div>
          <form id="mp-entry">
            <div class="mp-identity">
              <label>玩家昵称<input id="mp-name" required maxlength="24" autocomplete="nickname"></label>
              <label>房间服务器<input id="mp-address" required spellcheck="false" autocomplete="url" inputmode="url"></label>
            </div>
            <div class="mp-paths">
              <section><h3>${hudIcon('lobby')} 创建房间</h3><label>参战席位<select id="mp-seat-count"></select></label>
                <button class="mp-gold" type="submit" id="mp-create">创建联机房间</button></section>
              <section><h3>${hudIcon('compass')} 加入房间</h3><label>房间码<input id="mp-code-input" maxlength="6" spellcheck="false" autocomplete="off" placeholder="6 位房间码"></label>
                <button type="submit" id="mp-join">凭码加入</button></section>
            </div>
          </form>
          <div id="mp-room" hidden>
            <div class="mp-room-head"><div><span>房间码</span><button id="mp-room-code" type="button" title="复制房间码"></button></div><small id="mp-occupancy"></small></div>
            <div class="mp-room-columns">
              <section class="mp-roster"><h3>参战席位</h3><div id="mp-seats"></div></section>
              <section class="mp-chat"><h3>房间聊天</h3><div role="log" aria-label="聊天记录" id="mp-chat-log"></div>
                <form id="mp-chat-form"><input id="mp-chat-input" aria-label="聊天消息" placeholder="输入消息…" maxlength="160" autocomplete="off">
                  <button type="submit" id="mp-chat-send">发送</button></form>
              </section>
            </div>
            <details id="mp-rules"><summary>开局规则 <span id="mp-map-summary"></span></summary><fieldset class="mp-rules-grid"></fieldset></details>
          </div>
        </div>
        <footer id="mp-footer" hidden><button id="mp-leave" type="button">离开房间</button><span id="mp-readiness"></span>
          <button id="mp-ready" type="button"></button><button id="mp-start" class="mp-gold" type="button">开始联机对局</button></footer>
      </section>`;
    this.get('.campaign-close').onclick = () => this.close();
    const seatCount = this.get<HTMLSelectElement>('#mp-seat-count');
    for (let n = 2; n <= 8; n++) seatCount.add(new Option(`${n} 席`, String(n)));
    const name = this.get<HTMLInputElement>('#mp-name'), address = this.get<HTMLInputElement>('#mp-address');
    address.value = defaultAddress;
    name.value = '指挥官';
    try {
      address.value = localStorage.getItem('empire.mp.address') || defaultAddress;
      name.value = localStorage.getItem('empire.mp.name') || name.value;
    } catch { /* The form also works without persistent storage. */ }
    const code = this.get<HTMLInputElement>('#mp-code-input');
    code.oninput = () => { code.value = code.value.toUpperCase(); code.setCustomValidity(''); };
    code.onkeydown = event => {
      if (event.key === 'Enter') { event.preventDefault(); this.get<HTMLButtonElement>('#mp-join').click(); }
    };
    this.get<HTMLFormElement>('#mp-entry').onsubmit = event => {
      event.preventDefault();
      const join = (event as SubmitEvent).submitter?.id === 'mp-join';
      this.enter(join, name, address, code, Number(seatCount.value));
    };
    this.get('#mp-leave').onclick = () => this.close();
    this.get('#mp-room-code').onclick = () => { void this.copyCode(); };
    this.get('#mp-ready').onclick = () => {
      const seat = this.room?.seats.find(s => s.seatIndex === this.localSeat);
      if (seat) actions.send({ type: 'update_seat', seatIndex: seat.seatIndex, ready: !seat.ready });
    };
    this.get('#mp-start').onclick = () => actions.send({ type: 'start_match' });
    this.get<HTMLFormElement>('#mp-chat-form').onsubmit = event => {
      event.preventDefault();
      const input = this.get<HTMLInputElement>('#mp-chat-input');
      if (!input.value.trim()) return;
      actions.send({ type: 'chat', text: input.value.trim() });
      input.value = '';
      input.focus();
    };
    const choices: Partial<Record<Rule, Iterable<readonly [string | number, string]>>> = {
      templateId: Array.from(registry.mapTemplates.values(), m => [m.id, m.displayName]),
      mapSize: Array.from(MAP_SIZES, ([n, label]) => [n, `${label} · ${n}×${n}`]),
      victoryMode: Object.entries({ standard: '标准', conquest: '征服', regicide: '弑君' }),
      spawnLayout: Object.entries({ together: '同队同侧', interleaved: '敌我交错', random: '完全随机' }),
      startingAge: Object.entries({ dark: '黑暗', feudal: '封建', castle: '城堡', imperial: '帝王' }),
      startingResourcesMode: Object.entries({ standard: '标准', high: '富足', deathmatch: '死亡竞赛' }),
      revealMode: Object.entries({ normal: '标准迷雾', explored: '已探索', visible: '全图可见' }),
      maxPopulationCap: [100, 150, 200, 250, 300].map(n => [n, String(n)]),
      treatyMinutes: [[0, '关闭'], [5, '5 分钟'], [10, '10 分钟']],
    };
    const fieldset = this.get<HTMLFieldSetElement>('.mp-rules-grid');
    for (const key of Object.keys(labels) as Rule[]) {
      const label = document.createElement('label');
      label.textContent = labels[key];
      const list = choices[key];
      const input = list ? document.createElement('select') : document.createElement('input');
      if (input instanceof HTMLSelectElement && list) options(input, list);
      else if (input instanceof HTMLInputElement) input.type = key === 'seed' ? 'number' : 'checkbox';
      input.dataset.rule = key;
      input.onchange = () => {
        if (!this.room) return;
        if (input instanceof HTMLInputElement && input.type === 'number' &&
          (!input.value || !Number.isSafeInteger(input.valueAsNumber))) { input.value = String(this.room.config[key]); return; }
        const value = input instanceof HTMLInputElement && input.type === 'checkbox' ? input.checked
          : typeof this.room.config[key] === 'number' ? Number(input.value) : input.value;
        actions.send({ type: 'update_room_config', config: { [key]: value } });
      };
      label.append(input);
      fieldset.append(label);
    }
    this.civs = Array.from(registry.civilizations.values(), c => [c.id, c.displayName]);
  }
  private readonly civs: [string, string][];

  private enter(join: boolean, name: HTMLInputElement, address: HTMLInputElement, code: HTMLInputElement, seatCount: number) {
    const playerName = name.value.trim();
    if (!playerName) { this.error('请输入玩家昵称。'); name.focus(); return; }
    let url: URL;
    try {
      url = new URL(address.value.trim());
      if (!['ws:', 'wss:'].includes(url.protocol) || url.hash) throw new Error();
    } catch { this.error('请输入 ws:// 或 wss:// 开头的房间服务器地址。'); address.focus(); return; }
    const roomCode = code.value.trim().toUpperCase();
    if (join && !/^[A-Z0-9]{6}$/.test(roomCode)) {
      this.error('请输入 6 位字母或数字房间码。');
      code.focus();
      return;
    }
    try { localStorage.setItem('empire.mp.address', address.value.trim()); localStorage.setItem('empire.mp.name', playerName); }
    catch { /* The connection is independent of storage. */ }
    this.busy(true);
    this.notice('正在联系房间服…');
    this.actions.connect(address.value.trim(), join ? { type: 'join_room', roomCode, playerName } : { type: 'create_room', playerName, seatCount });
  }

  private busy(busy: boolean) {
    for (const button of this.dialog.querySelectorAll<HTMLButtonElement>('#mp-entry button')) button.disabled = busy;
  }
  private notice(text = '', guide = false) {
    const feedback = this.get('#mp-feedback');
    feedback.hidden = !text;
    feedback.querySelector('span')!.textContent = text;
    feedback.querySelector('small')!.hidden = !guide;
  }
  private close() { this.actions.leave(); this.hide(); }
  show() { if (!this.dialog.open) this.dialog.showModal(); }
  hide() {
    if (this.dialog.open) this.dialog.close();
    this.resetRoom();
    this.notice();
  }
  private resetRoom() {
    this.room = undefined;
    this.localSeat = -1;
    this.rows = [];
    this.get('#mp-seats').replaceChildren();
    this.get('#mp-chat-log').replaceChildren();
    this.get('#mp-entry').hidden = false;
    this.get('#mp-room').hidden = this.get('#mp-footer').hidden = true;
    this.get<HTMLDetailsElement>('#mp-rules').open = false;
    this.busy(false);
  }
  error(message: string, disconnected = false) {
    if (!this.dialog.open) return;
    if (disconnected) this.resetRoom();
    this.busy(false);
    this.notice(message, disconnected && !message.includes('pnpm mp:server'));
  }
  private async copyCode() {
    if (!this.room) return;
    try {
      await navigator.clipboard.writeText(this.room.roomCode);
      this.notice('房间码已复制，可发给战友。');
    } catch {
      const selection = window.getSelection(), range = document.createRange();
      range.selectNodeContents(this.get('#mp-room-code'));
      selection?.removeAllRanges(); selection?.addRange(range);
      this.notice('已选中房间码，按 Ctrl+C 复制。');
    }
  }
  chat(senderName: string, text: string) {
    if (!this.dialog.open || !this.room) return;
    const log = this.get('#mp-chat-log'), line = document.createElement('p'), from = document.createElement('strong');
    from.textContent = senderName;
    line.append(from, document.createTextNode(text));
    log.append(line);
    if (log.childElementCount > 100) log.firstElementChild?.remove();
    log.scrollTop = log.scrollHeight;
  }

  private makeSeat(index: number) {
    const row = document.createElement('div');
    row.className = 'mp-seat';
    row.dataset.seat = String(index);
    row.innerHTML = `<span class="mp-num">${index + 1}</span><div class="mp-player"><b></b><small></small></div>
      <select data-seat-field="occupant" aria-label="${index + 1} 号席位类别"></select>
      <select data-seat-field="civId" aria-label="${index + 1} 号玩家文明"></select>
      <select data-seat-field="team" aria-label="${index + 1} 号玩家队伍"></select>
      <select data-seat-field="aiDifficulty" aria-label="${index + 1} 号 AI 强度"></select>`;
    const [occupant, civ, team, difficulty] = [...row.querySelectorAll('select')] as [HTMLSelectElement, HTMLSelectElement, HTMLSelectElement, HTMLSelectElement];
    options(occupant, [['human', '真人'], ['open', '空位'], ['ai', 'AI']]);
    occupant.options[0]!.disabled = true;
    options(civ, this.civs);
    options(team, [[0, '第 1 队'], [1, '第 2 队'], [2, '第 3 队'], [3, '第 4 队']]);
    options(difficulty, Object.entries(difficulties));
    row.onchange = event => {
      if (!(event.target instanceof HTMLSelectElement)) return;
      const key = event.target.dataset.seatField!;
      this.actions.send({ type: 'update_seat', seatIndex: index, [key]: key === 'team' ? Number(event.target.value) : event.target.value });
    };
    this.get('#mp-seats').append(row);
    return row;
  }

  private syncSeat(seat: NetSeatState, host: boolean) {
    const row = this.rows[seat.seatIndex] ??= this.makeSeat(seat.seatIndex);
    const self = this.localSeat === seat.seatIndex;
    const hostSeat = seat.clientId === this.room!.hostClientId;
    row.classList.toggle('mp-self', self);
    row.querySelector('b')!.textContent = seat.occupant === 'human' ? seat.name : seat.occupant === 'ai' ? 'AI 副官' : '等待加入';
    row.querySelector('small')!.textContent = seat.occupant === 'human'
      ? [self && '你', hostSeat ? '房主' : seat.ready ? '已准备 ✓' : '未准备'].filter(Boolean).join(' · ')
      : seat.occupant === 'ai' ? '电脑席位' : '开放席位';
    for (const field of row.querySelectorAll('select')) {
      const key = field.dataset.seatField as 'occupant' | 'civId' | 'team' | 'aiDifficulty';
      if (key === 'team') {
        const inherited = field.options[4];
        if (inherited && inherited.value !== String(seat.team)) inherited.remove();
        if (seat.team >= 4 && !field.options[4]) field.add(new Option(`第 ${seat.team + 1} 队`, String(seat.team)));
      }
      field.value = String(seat[key]);
      field.disabled = key === 'occupant' ? !host || seat.occupant === 'human'
        : key === 'aiDifficulty' ? !host || seat.occupant !== 'ai'
        : !(self || (host && seat.occupant !== 'human'));
      field.hidden = key === 'aiDifficulty' && seat.occupant !== 'ai';
    }
  }

  sync(room: NetRoomState, yourSeatIndex: number) {
    if (!this.dialog.open || room.phase !== 'lobby') return;
    if (this.room?.roomCode !== room.roomCode) this.resetRoom();
    this.room = room;
    this.localSeat = yourSeatIndex;
    this.busy(false);
    this.notice();
    this.get('#mp-entry').hidden = true;
    this.get('#mp-room').hidden = this.get('#mp-footer').hidden = false;
    const local = room.seats.find(s => s.seatIndex === yourSeatIndex);
    const host = local?.clientId === room.hostClientId;
    this.get('#mp-room-code').textContent = room.roomCode;
    this.get('#mp-occupancy').textContent = `${room.seats.filter(s => s.occupant === 'human').length} 位真人 · ${room.seats.length} 席`;
    for (const seat of room.seats) this.syncSeat(seat, host);
    this.get<HTMLFieldSetElement>('.mp-rules-grid').disabled = !host;
    for (const control of this.dialog.querySelectorAll<HTMLInputElement | HTMLSelectElement>('[data-rule]')) {
      const key = control.dataset.rule as Rule;
      if (control instanceof HTMLInputElement && control.type === 'checkbox') control.checked = Boolean(room.config[key]);
      else control.value = String(room.config[key]);
    }
    const map = this.get<HTMLSelectElement>('select[data-rule="templateId"]').selectedOptions[0]?.text;
    this.get('#mp-map-summary').textContent = `${map ?? room.config.templateId} · ${room.config.mapSize}×${room.config.mapSize}`;
    const ready = this.get<HTMLButtonElement>('#mp-ready'), start = this.get<HTMLButtonElement>('#mp-start');
    ready.hidden = host || !local;
    ready.textContent = local?.ready ? '取消准备' : '准备就绪';
    ready.setAttribute('aria-pressed', String(!!local?.ready));
    start.hidden = !host;
    const waiting = room.seats.filter(s => s.occupant === 'human' && s.clientId !== room.hostClientId && !s.ready).length;
    start.disabled = waiting > 0;
    this.get('#mp-readiness').textContent = waiting ? `等待 ${waiting} 位玩家准备` : '空位将在开局时由 AI 补齐';
  }
}
