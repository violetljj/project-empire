import { engraving } from './engraving.js';
const signals = {flag:'rally',convoy:'caravan',wood:'wood',economy:'gold',ack:'check'};
const glyph = key => engraving('controls',key);
// These phrases are routed by the relay, never entered into the simulation tape.
// If diplomacy can change, only co-rulers are safe recipients.
const phrases = {
  flag: '来守旗', convoy: '请护车', wood: '先留木材', economy: '我管经营', ack: '收到',
};
const positioned = kind => kind === 'flag' || kind === 'convoy';
const members = seat => seat?.coRulerMembers?.length ? seat.coRulerMembers
  : [{ clientId: seat?.clientId, name: seat?.name, online: seat?.connected }];
const mine = room => room.seats.find(s => s.seatIndex === room.yourSeat);
const support = room => room.live.fieldControls === true;
const shared = room => members(mine(room)).length > 1;

export function anchor(view, size) {
  if (view?.length !== 8 || !view.every(Number.isFinite) || !(size > 0)) return null;
  // The chart footprint is in tenths of a tile; average all four corners.
  const axis = i => Math.max(0, Math.min(size - 1,
    Math.floor((view[i] + view[i + 2] + view[i + 4] + view[i + 6]) / 40)));
  return { x: axis(0), y: axis(1) };
}

export function createTeamControls({ sheet, chip, send, esc, onLayout, clock }) {
  const root = sheet.querySelector('.net-team');
  root.innerHTML = `<header><h3></h3>
      <button type="button" class="net-mute" aria-pressed="false" aria-label="队内信号静音" data-ink="静音">${glyph('soundOn')}</button></header>
    <p class="net-scope"></p>
    <div class="net-phrases">${Object.entries(phrases).map(([kind, name]) =>
      `<button type="button" data-signal="${kind}" data-ink="${name}" aria-label="${name}">${glyph(signals[kind])}</button>`).join('')}</div>
    <p class="net-echo" role="status"></p><ol class="net-markers"></ol>
    <button type="button" class="net-revoke" hidden>收回共管</button>
    <div class="net-confirm" hidden>
      <p>其余同席成员将离开，未同步的指令会撤销。本局不能再邀请他们。</p>
      <button type="button" data-keep>保留共管</button>
      <button type="button" data-end>确认收回</button>
    </div>`;
  const button = root.querySelector('.net-revoke');
  const confirm = root.querySelector('.net-confirm');
  const mute = root.querySelector('.net-mute');
  const list = root.querySelector('.net-markers');
  const scope = root.querySelector('.net-scope');
  const echo = root.querySelector('.net-echo');
  const keys = [...root.querySelectorAll('[data-signal]')];
  let room, footprint, muted = false, markerSeq, lastSeen = 0;
  let messages = [], online = false, waiting = false;
  let cooldown, timeout;

  function chart(message) {
    const before = !!footprint;
    footprint = message.type === 'map' ? null : message.view;
    if (room && before !== !!footprint) updateKeys();
  }

  function updateKeys() {
    for (const key of keys) {
      key.disabled = !online || waiting ||
        (positioned(key.dataset.signal) && !anchor(footprint, room.mapSize));
    }
  }

  function name(marker) {
    const seat = room.seats.find(s => s.seatIndex === marker.seat);
    return marker.by === room.you ? '你' : esc(members(seat).find(m => m.clientId === marker.by)?.name || '队友');
  }

  function addMarker(marker) {
    const li = document.createElement('li');
    const jump = positioned(marker.kind);
    li.innerHTML = `<time>${clock(marker.tick)}</time><bdi>${name(marker)}</bdi>
      <span>${phrases[marker.kind]}</span>` +
      (jump ? `<button type="button" data-marker="${marker.seq}">定位</button>` : '');
    // Keep existing buttons in place during RTT, roster and clock updates.
    list.prepend(li);
    while (list.children.length > 5) list.lastElementChild.remove();
    messages.unshift(marker);
    messages.length = Math.min(messages.length, 5);
  }

  function closeConfirm() {
    confirm.hidden = true;
    button.hidden = !room || !support(room) || !shared(room) ||
      mine(room)?.clientId !== room.you || !room.connected || room.phase !== 'playing';
  }

  function showEcho(text = '') {
    clearTimeout(timeout);
    echo.textContent = text;
    if (text) timeout = setTimeout(() => { echo.textContent = ''; }, 3600);
  }

  function update(next, beacon) {
    const previous = room;
    room = next;
    const own = mine(room);
    const eligible = room.seats.filter(s => s.occupant === 'human' &&
      (s === own || (room.diplomacyLocked && s.team === own?.team)));
    const audience = eligible.flatMap(members).filter(m => m.clientId !== room.you);
    const canEnd = support(room) && shared(room) && own?.clientId === room.you;
    root.hidden = !audience.length && !messages.length && !canEnd;
    if (root.hidden) return;
    online = room.connected && room.phase === 'playing' && support(room) && audience.some(p => p.online);
    root.querySelector('h3').textContent = room.diplomacyLocked ? '队内信号' : '同席信号';
    scope.textContent = !room.connected ? '已断开 · 无法发送'
      : !support(room) ? '中继不支持私密信号，请更新开房端。'
      : room.phase !== 'playing' ? '仅对局中可发送'
      : !online ? '没有可接收的在线队友'
      : (room.diplomacyLocked ? '仅开局队友' : '仅同席') + ' · 单选己方商车求护';
    scope.title = !online ? '' : (room.diplomacyLocked ? '' : '外交可变，不发给其他席位。')
      + '默认标记视野中心。求护标记商车当前所在格，不持续追踪。';
    updateKeys();
    if (confirm.hidden || !canEnd || !room.connected || room.phase !== 'playing') closeConfirm();
    const team = room.live.team;
    if (team?.error && team.error !== previous?.live.team?.error) showEcho(team.error);
    let notice;
    for (const marker of team?.markers ?? []) {
      if (marker.seq <= lastSeen || !Object.hasOwn(phrases, marker.kind)) continue;
      lastSeen = marker.seq;
      if (marker.by === room.you) showEcho('');
      else if (muted) continue;
      addMarker(marker);
      if (positioned(marker.kind)) beacon?.(marker);
      if (marker.by !== room.you && sheet.hidden) {
        markerSeq = marker.seq;
        chip.dataset.beacon = 'true';
        notice = `<bdi>${name(marker)}</bdi> · ${phrases[marker.kind]}` +
          (positioned(marker.kind) ? ' · 点联机状态定位' : '');
      }
    }
    return notice;
  }

  mute.addEventListener('click', () => {
    muted = !muted;
    mute.setAttribute('aria-pressed', String(muted));
    mute.innerHTML = glyph(muted ? 'soundOff' : 'soundOn');
    mute.dataset.ink = muted ? '恢复信号声音' : '静音';
  });
  root.addEventListener('click', event => {
    const target = event.target.closest('button');
    if (!target || target.disabled || !room) return;
    const kind = target.dataset.signal;
    if (kind && online && !waiting) {
      const site = positioned(kind) ? anchor(footprint, room.mapSize) : {};
      if (!site) return;
      send({ type: 'team_signal', signal: { kind, ...site } });
      showEcho('等待中继确认');
      waiting = true;
      clearTimeout(cooldown);
      cooldown = setTimeout(() => { waiting = false; updateKeys(); }, 440);
      updateKeys();
    } else if (target.dataset.marker) {
      const marker = messages.find(m => m.seq === Number(target.dataset.marker));
      if (marker) send({ type: 'jump', x: marker.x + .5, y: marker.y + .5 });
    }
  });
  button.addEventListener('click', () => {
    button.hidden = true;
    confirm.hidden = false;
    root.querySelector('[data-keep]').focus();
    onLayout();
  });
  root.querySelector('[data-keep]').addEventListener('click', () => {
    closeConfirm();
    button.focus();
    onLayout();
  });
  root.querySelector('[data-end]').addEventListener('click', () => {
    if (!confirm.hidden && room?.connected && ownPrimary()) {
      send({ type: 'end_co_rule', confirmed: true });
      closeConfirm();
      onLayout();
    }
  });
  function ownPrimary() {
    return support(room) && shared(room) && mine(room)?.clientId === room.you && room.phase === 'playing';
  }

  return {
    chart, update,
    toggle(open) {
      if (!open) closeConfirm();
      if (open && markerSeq) {
        delete chip.dataset.beacon;
        markerSeq = null;
      }
    },
  };
}
