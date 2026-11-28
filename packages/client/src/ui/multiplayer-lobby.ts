import { TEAM_COLORS, type ClientNetMessage, type MapTemplateDef, type NetRoomConfig, type NetRoomState, type NetSeatState } from '@empire/contracts';
import { SeededRng } from '@empire/math';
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

// Land, contour, canopy and water inks for the small topographic sketch.
const inks: Record<MapTemplateDef['biome'], [string, string, string, string]> = {
  temperate: ['#959767','#d8c78c','#4e684d','#679799'],
  forest: ['#747c55','#b3b487','#354e3b','#62898b'],
  golden_highland: ['#a38a59','#e3c58b','#53624b','#729595'],
  riverlands: ['#87966c','#c8c799','#486a51','#53868c'],
  desert: ['#c69e65','#f0d698','#6c8454','#559c99'],
  alpine: ['#b2c4be','#f4f0da','#507572','#81a3ab'],
  archipelago: ['#a0a479','#dbd4a5','#4c745b','#507e89'],
  mineral_crater: ['#988369','#d6b985','#586249','#657f84'],
  east_asia_jiangnan: ['#879f86','#c3cea5','#456e60','#6c9b9c'],
  japanese_sakura: ['#a89984','#e6d3ab','#cf929c','#829d9b'],
  european_valley: ['#91926a','#d8c89e','#546c52','#648493'],
  desert_oasis: ['#bd9563','#efd093','#73875b','#5e9d91'],
  nordic_fjord: ['#bac7c1','#f3ead8','#547777','#547e92'],
};

/** A terrain schematic. Markers show the room's team arrangement, not surveyed starting coordinates. */
export function terrainPreview(map: MapTemplateDef, config: NetRoomConfig, seats: readonly NetSeatState[]): string {
  const [land, contour, forest, water] = inks[map.biome];
  const rng = new SeededRng(config.seed ^ 0x51a9c3);
  const teams = new Map<number, number>();
  const markers = seats.map(s => {
    const rank = teams.get(s.team) ?? 0;
    teams.set(s.team, rank + 1);
    return { seat: s.seatIndex, team: s.team, rank };
  });
  if (config.spawnLayout === 'random') {
    for (let i = markers.length - 1; i > 0; i--) {
      const j = rng.nextInt(0, i);
      [markers[i], markers[j]] = [markers[j]!, markers[i]!];
    }
  } else markers.sort((a, b) => (config.spawnLayout === 'interleaved' ? a.rank - b.rank : 0) || a.team - b.team || a.seat - b.seat);
  const sites = markers.map((marker, i) => {
    const angle = Math.PI * (1.12 + 2 * i / markers.length);
    return { ...marker, x: Math.round(112 + 81 * Math.cos(angle)), y: Math.round(49 + 32 * Math.sin(angle)) };
  });
  const islands = map.biome === 'archipelago';
  const contours = Array.from({ length: 5 }, (_, i) =>
    `<path d="M-8 ${20 + i * 6} Q31 ${-14 + i * 4} 62 ${8 + i * 5} T122 ${-9 + i * 4} M92 ${107 - i * 3} Q133 ${63 - i * 5} 174 ${75 - i * 5} T235 ${49 - i * 5}"/>`).join('');
  const river = (d: string, width: number) => `<path d="${d}" fill="none" stroke="${contour}" stroke-width="${width + 2}"/><path d="${d}" fill="none" stroke="${water}" stroke-width="${width}"/>`;
  const meander = 'M62 -5C49 17 109 28 90 52S54 76 96 105';
  let terrain = '';
  if (islands) {
    terrain = [...sites, { x:112, y:49 }].map(({ x,y }) =>
      `<path transform="translate(${x} ${y})" d="M-22 3Q-26-9-9-10Q0-18 14-8Q30-1 17 6Q13 15-3 12Q-18 15-22 3Z" fill="${land}" stroke="${contour}" stroke-width="2"/>`).join('');
  } else if (map.biome === 'nordic_fjord' || map.id === 'highland_fjords') {
    terrain = river('M145 -8Q167 9 130 33T106 60Q90 74 61 80', 15) + river('M131 34Q154 29 169 41T207 45', 5);
  } else if (map.biome === 'desert' || map.biome === 'desert_oasis') {
    terrain = `<path d="M64 63Q93 22 155 34Q125 35 110 53Q85 76 64 63Z" fill="${water}" stroke="${contour}" stroke-width="3"/>`;
  } else if (map.biome === 'east_asia_jiangnan') {
    terrain = river('M9 -4L51 35 70 40 138 102 M131 -5L170 29 175 46 221 77', 5) +
      river('M-5 88L58 59 95 57 169 28 228 12', 4);
  } else if (map.biome === 'golden_highland' || map.biome === 'mineral_crater') {
    terrain = [0,1,2].map(i => `<ellipse cx="112" cy="50" rx="${55 - i * 11}" ry="${29 - i * 6}" fill="none" stroke="${contour}" stroke-width="2"/>`).join('');
  } else if (map.waterCoveragePercent > 0) {
    terrain = river(meander, map.waterCoveragePercent >= 18 ? 8 : 3);
    if (map.biome === 'riverlands') terrain += river('M158 -4Q185 17 154 46T159 104', 6);
  }
  const ridges = (map.biome === 'alpine' || map.biome === 'nordic_fjord') ?
    `<path d="M17 31l19-22 17 18 13-12 20 17 M119 85l18-17 9 8 16-20 27 24" fill="none" stroke="${contour}" stroke-width="4"/>` : '';
  const grove = (x: number, y: number) => `<g fill="${forest}" transform="translate(${x} ${y})"><path d="M-6 1l3-6 3 6zm5 2 4-8 4 8zM0-2l3-6 3 6z"/></g>`;
  const woods = (islands ? sites.map(p => [p.x+9, p.y+1]) :
    [[18,14],[42,22],[175,16],[192,18],[48,83],[175,76],[195,65],[26,68],[151,61],[139,70]])
    .slice(0, Math.max(3, Math.ceil(map.forestDensityPercent / 4))).map(([x,y]) => grove(x!,y!)).join('');
  const flags = sites.map(p => `<g data-seat="${p.seat}" transform="translate(${p.x} ${p.y})">
    <circle r="6.8" fill="${TEAM_COLORS[p.seat]}" stroke="#f4e7bf" stroke-width="1.3"/>
    <text y="3.1" text-anchor="middle" fill="white" font-size="9" font-weight="bold">${p.seat + 1}</text></g>`).join('');
  return `<svg viewBox="0 0 224 98" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="224" height="98" fill="${islands ? water : land}"/>
    <g stroke="${contour}" fill="none" opacity=".46" stroke-width="1">${contours}</g>${terrain}${ridges}${woods}${flags}</svg>`;
}

export class MultiplayerLobby {
  private readonly dialog = campaignDialog('multiplayer-lobby', 'mp-title', () => this.close());
  private readonly get = <T extends HTMLElement>(selector: string) => this.dialog.querySelector<T>(selector)!;
  private room?: NetRoomState;
  private localSeat = -1;
  private rows: HTMLElement[] = [];

  constructor(private readonly registry: ContentRegistry, private readonly actions: RoomActions) {
    this.dialog.innerHTML = `
      <section class="campaign-book mp-book">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('multiplayer')}</span><h2 id="mp-title">多人联机房间</h2></div>
          <button class="campaign-close" type="button" aria-label="关闭联机房间" data-tip-title="关闭" data-tip-key="Esc">${hudIcon('close')}</button>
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
            <div class="mp-room-head"><div><span>房间码</span><button id="mp-room-code" type="button" data-tip-title="复制房间码" data-tip="点击复制房间码发送给战友"></button></div><small id="mp-occupancy"></small></div>
            <div class="mp-room-columns">
              <section class="mp-roster"><h3>参战席位</h3><div id="mp-seats"></div></section>
              <section class="mp-chat"><h3>房间聊天</h3><div role="log" aria-label="聊天记录" id="mp-chat-log"></div>
                <form id="mp-chat-form"><input id="mp-chat-input" aria-label="聊天消息" placeholder="输入消息…" maxlength="160" autocomplete="off">
                  <button type="submit" id="mp-chat-send">发送</button></form>
              </section>
            </div>
            <figure class="mp-map-card"><div class="mp-chart"></div><figcaption>
              <h3></h3><p></p><small></small></figcaption></figure>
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
    const mapSizes = [...new Set([...MAP_SIZES.keys(), ...Array.from(registry.mapTemplates.values(), m => m.defaultSizeTiles)])]
      .sort((a, b) => a - b);
    const choices: Partial<Record<Rule, Iterable<readonly [string | number, string]>>> = {
      templateId: Array.from(registry.mapTemplates.values(), m => [m.id, m.displayName]),
      mapSize: mapSizes.map(n => [n, [MAP_SIZES.get(n), `${n}×${n}`].filter(Boolean).join(' · ')]),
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
        const config = { [key]: value };
        if (key === 'templateId' || key === 'spawnLayout' || key === 'seed') {
          this.preview({ ...this.room.config, ...config }, this.room.seats);
        }
        actions.send({ type: 'update_room_config', config });
      };
      label.append(input);
      fieldset.append(label);
    }
    this.civs = Array.from(registry.civilizations.values(), c => [c.id, c.displayName]);
  }
  private readonly civs: [string, string][];

  private preview(config: NetRoomConfig, seats: NetSeatState[]) {
    const card = this.get('.mp-map-card');
    const map = this.registry.mapTemplates.get(config.templateId);
    card.hidden = !map;
    if (!map) return;
    const key = [map.id, config.seed, config.spawnLayout, ...seats.map(s => s.team)].join('/');
    if (card.dataset.chart === key) return;
    card.dataset.chart = key;
    this.get('.mp-chart').innerHTML = terrainPreview(map, config, seats);
    this.get('.mp-map-card h3').textContent = map.displayName;
    this.get('.mp-map-card p').textContent = map.description;
    const layout = { together: '同队同侧', interleaved: '敌我交错', random: '随机分布' }[config.spawnLayout];
    this.get('.mp-map-card small').textContent = `推荐 ${map.defaultSizeTiles}×${map.defaultSizeTiles} 格 · 出生示意：${layout}`;
  }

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
  show() {
    if (!this.dialog.open) {
      this.dialog.tabIndex = -1;
      this.dialog.showModal();
      this.dialog.focus({ preventScroll: true });
    }
  }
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
    this.preview(room.config, room.seats);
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
    const mapName = this.registry.mapTemplates.get(room.config.templateId)?.displayName
      ?? this.get<HTMLSelectElement>('select[data-rule="templateId"]').selectedOptions[0]?.text
      ?? room.config.templateId;
    this.get('#mp-map-summary').textContent = `${mapName} · ${room.config.mapSize}×${room.config.mapSize}`;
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
