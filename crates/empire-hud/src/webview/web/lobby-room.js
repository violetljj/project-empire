// Room updates can also arrive from a co-ruler or a host transfer. Render only
// acknowledged values; never let a native <select> become a second source of truth.
import { mark } from './lobby-net-marks.js';

const $ = id => document.getElementById(id);
const teams = ['一', '二', '三', '四', '五', '六', '七', '八'];
const rules = [
  ['allowCoRule', '允许共管', '多人共用一个席位'],
  ['allowAutopilot', '允许副官', '可将事务交给电脑'],
  ['lockTeams', '锁定队伍', '仅房主可分队'],
  ['diplomacyLocked', '锁定外交', '固定敌我，开放同队信号'],
  ['startingAge', '起始时代', [['dark', '黑暗'], ['feudal', '封建'], ['castle', '城堡'], ['imperial', '帝王']]],
  ['startingResourcesMode', '起始资源', [['standard', '标准'], ['high', '富足'], ['deathmatch', '死亡竞赛']]],
  ['maxPopulationCap', '人口上限', [50, 100, 150, 200, 250, 300].map(n => [n, n])],
  ['treatyMinutes', '开局停战', [0, 3, 5, 10, 15, 20, 25, 30].map(n => [n, n ? n + ' 分钟' : '无'])],
  ['reconnectGraceSec', '断线等待', [0, 15, 30, 60, 90, 120].map(n => [n, n ? n + ' 秒' : '立即接管'])],
  ['adaptiveSync', '自适应同步', '随延迟调整回合长度'],
];
const insignia = {
  allowCoRule: 'pop', allowAutopilot: 'steward', lockTeams: 'shield', diplomacyLocked: 'realms',
  startingAge: 'garrison', startingResourcesMode: 'gold', maxPopulationCap: 'pop',
  treatyMinutes: 'cease', reconnectGraceSec: 'waiting', adaptiveSync: 'signal',
};
const shortRules = { startingAge: '时代', startingResourcesMode: '资源', maxPopulationCap: '人口', treatyMinutes: '停战' };
const members = seat => seat.coRulerMembers?.length ? seat.coRulerMembers :
  [{ name: seat.name, ready: seat.ready, clientId: seat.clientId, online: seat.connected }];

export const host = status => status.room.hostClientId === status.you;
export function ready(status) {
  const seat = status.room.seats.find(s => s.seatIndex === status.yourSeat);
  return seat && members(seat).find(m => m.clientId === status.you)?.ready;
}

// A guest's consent covers the actual roster as well as the room rules.
// Do not attribute a new opponent to a rule edit, or RTT churn to either.
export function readyReset(previous, next) {
  const old = previous.seats;
  const players = new Set(old.flatMap(members).map(m => m.clientId).filter(Boolean));
  if (next.seats.some(s => members(s).some(m => m.clientId && !players.has(m.clientId)))) {
    return '新玩家加入，请重新准备。';
  }
  const fields = ['occupant', 'team', 'civId', 'aiDifficulty', 'clientId'];
  const rosterChanged = old.length !== next.seats.length || next.seats.some((s, i) =>
    fields.some(k => s[k] !== old[i][k]) || members(s).length !== members(old[i]).length);
  return rosterChanged ? '席位有变，请重新准备。' : '房规已变，请重新准备。';
}

export function createRoomView({ ask, names, crest, esc, levels, picker }) {
  const roll = $('net-roll'), terms = $('net-rules');
  let status, busy, roomCode, choosing;
  const editableCiv = seat => seat.occupant === 'human' ? seat.seatIndex === status.yourSeat : host(status);
  const seatAt = index => status.room.seats.find(s => s.seatIndex === index);

  function select(field, label, value, options, canEdit) {
    const selected = options.find(([key]) => key === value);
    if (!canEdit) return `<span class="net-value">${esc(selected?.[1] ?? value)}</span>`;
    const choices = selected ? options : [...options, [value, value]];
    return `<span class="net-select"><select aria-label="${label}" data-choice="${field}">` +
      choices.map(([key, text]) => `<option value="${esc(key)}"${value === key ? ' selected' : ''}>${esc(text)}</option>`).join('') +
      '</select></span>';
  }

  function member(m) {
    const own = m.clientId === status.you;
    const [state, glyph] = !m.online ? ['已离线', 'close']
      : m.clientId === status.room.hostClientId ? ['房主', 'regent']
      : m.ready ? ['已准备', 'check'] : ['未准备', 'waiting'];
    const label = esc((own ? '你 · ' : '') + m.name);
    return `<div${own ? ' class="self"' : ''} data-ink="${label} · ${state}">
      <span class="net-person">${label}</span>
      <em role="img" aria-label="${state}" data-status="${glyph}">${mark(glyph)}${m.online ? '' : '离线'}</em></div>`;
  }

  function row(s) {
    const { seatIndex: i, team, civId, occupant, aiDifficulty } = s;
    const label = `第 ${i + 1} 席`, leader = host(status);
    const chooseTeam = leader || (i === status.yourSeat && !status.room.config.lockTeams);
    const options = status.room.seats.map((_, index) => [index, teams[index] + '队']);
    const side = select('team', label + '队伍', team, options, chooseTeam);
    const civ = esc(names(civId));
    const seal = `${crest(civId)}<strong>${civ}</strong>`;
    const emblem = editableCiv(s)
      ? `<button type="button" class="net-civ" data-net-civ="${i}" aria-controls="picker" aria-label="${label}文明：${civ}">${seal}</button>`
      : `<div class="net-civ">${seal}</div>`;
    const population = occupant === 'human'
      ? `<div class="net-members">${members(s).map(member).join('')}</div>`
      : `<div class="net-vacancy">
          ${select('occupant', label + '类型', occupant, [['open', '空位'], ['ai', '电脑']], leader)}
          ${select('aiDifficulty', label + '电脑难度', aiDifficulty, levels, leader)}
        </div>`;
    return `<li data-slot="${i}">
      <b style="--dye:var(--team-${i})">${i + 1}</b>${emblem}
      <div class="net-side" style="--team:var(--team-${team})">${side}<small data-ink="本席在线玩家最高延迟"></small></div>${population}</li>`;
  }

  function rule([key, label, options]) {
    const current = status.room.config[key];
    const title = `<span class="net-rule-name">${mark(insignia[key])}${shortRules[key] ?? label}</span>`;
    if (Array.isArray(options)) {
      return `<div class="net-line" data-option="${key}" data-ink="${label}" role="group" aria-label="${label}">${title}${select(key, label, current, options, host(status))}</div>`;
    }
    return `<button type="button" class="net-line toggle" role="switch" data-rule="${key}"
        aria-label="${label}" aria-description="${options}" data-ink="${label} · ${options}" aria-checked="${!!current}" ${host(status) ? '' : 'disabled'}>
      ${title}<small>${options}</small><span class="field-switch" aria-hidden="true"></span></button>`;
  }

  function showRules(view) {
    roll.hidden = view;
    terms.hidden = !view;
    $('show-seats').setAttribute('aria-pressed', String(!view));
    $('show-rules').setAttribute('aria-pressed', String(view));
  }

  // Keep focus and scrolling through readiness, RTT and seat broadcasts.
  function render(list, html) {
    if (list.dataset.content === html) return;
    const before = [...list.querySelectorAll('button, select')].indexOf(document.activeElement);
    list.dataset.content = html;
    list.innerHTML = html;
    if (before >= 0) list.querySelectorAll('button, select')[before]?.focus({ preventScroll: true });
  }

  function selectSeat(index) {
    const seat = seatAt(index);
    if (roll.hidden || $('assembly').hidden || !seat || !editableCiv(seat)) return picker.close();
    choosing = index;
    for (const b of roll.querySelectorAll('[data-net-civ]')) {
      b.setAttribute('aria-pressed', String(+b.dataset.netCiv === index));
    }
    picker.show(index, `第 ${index + 1} 席`, seat.civId, false, busy);
  }

  function draw(next, pending) {
    status = next;
    busy = !!pending;
    const room = status.room;
    if (room.roomCode !== roomCode) {
      roomCode = room.roomCode;
      choosing = status.yourSeat;
      $('net-key').textContent = roomCode;
      showRules(false);
      roll.scrollTop = terms.scrollTop = 0;
    }
    const sameTeam = room.seats.every(s => s.team === room.seats[0].team);
    $('net-bench').textContent = sameTeam ? '请至少分为两队' :
      !terms.hidden ? (host(status) ? '更改后需重新准备' : '仅房主可改房规') :
      room.seats.some(s => s.occupant === 'open') ? '空位由电脑补齐' : '席位已满';
    $('net-bench').classList.toggle('warning', sameTeam);
    render(roll, room.seats.map(row).join(''));
    roll.querySelectorAll('.net-side small').forEach((text, i) => {
      const delay = room.seats[i].rttMs;
      text.textContent = delay == null ? '' : `${delay} ms`;
      text.classList.toggle('warning', delay > 220);
    });
    render(terms, rules.map(rule).join(''));
    const origin = seatAt(choosing);
    selectSeat(origin && editableCiv(origin) ? choosing : status.yourSeat);
    if (!host(status)) return ready(status) ? '取消准备' : '准备';
    const waiting = room.seats.some(s => s.occupant === 'human' &&
      members(s).some(m => m.clientId !== status.you && m.online && !m.ready));
    if (sameTeam || waiting) $('start').disabled = true;
    return sameTeam ? '等待分队' : waiting ? '等待准备' : '开战';
  }

  $('show-seats').addEventListener('click', () => { showRules(false); draw(status, busy); });
  $('show-rules').addEventListener('click', () => { showRules(true); draw(status, busy); });
  $('assembly').addEventListener('change', event => {
    const field = event.target.dataset.choice;
    if (!field) return;
    const seat = event.target.closest('[data-slot]');
    const value = event.target.value;
    event.target.selectedIndex = [...event.target.options].findIndex(option => option.defaultSelected);
    if (busy) return;
    if (seat) ask('seat', { seat: +seat.dataset.slot, [field]: field === 'team' ? +value : value });
    else ask('rules', { config: { [field]: typeof status.room.config[field] === 'number' ? +value : value } });
  });
  terms.addEventListener('click', event => {
    const field = event.target.closest('button')?.dataset.rule;
    if (field && !busy && host(status)) ask('rules', { config: { [field]: !status.room.config[field] } });
  });
  roll.addEventListener('click', event => {
    const button = event.target.closest('[data-net-civ]');
    if (!button || busy) return;
    const index = +button.dataset.netCiv;
    selectSeat(index);
    if (!event.detail) $('picker').querySelector('[aria-pressed=true]')?.focus({preventScroll:true});
  });

  return {
    draw,
    choose(seat, civId) {
      const current = seatAt(seat);
      if (!busy && current && editableCiv(current) && civId && current.civId !== civId) ask('seat', { seat, civId });
    },
  };
}
