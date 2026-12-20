import { closeSheet, openSheet, sheetHeading } from './sheets.js';

const orderNames = {
  move: '移动', attack_move: '进攻移动', attack_target: '攻击', gather: '采集',
  build: '建造', train: '训练', cancel_train: '取消训练', research: '研究',
  advance_age: '升代', select_age_branch: '选择时代路线', set_rally: '设置集结点',
  set_stance: '变更姿态', set_formation: '变更阵形', garrison: '驻扎', ungarrison: '出驻',
  guard: '守卫', stop: '停止', delete_entity: '移除', market_trade: '市场交易',
  set_diplomacy: '外交', propose_terms: '提出条款', respond_terms: '答复条款',
  declare_independence: '独立', tribute: '进贡', repair: '维修', town_bell: '城镇警铃',
  toggle_gate_lock: '城门开关', toggle_auto_reseed: '自动补种', toggle_auto_shelter: '自动避难',
  trade: '贸易', map_flare: '地图信号', set_delegation: '调整副官', attack_ground: '攻击地面',
  use_ability: '使用技能', set_worker_slots: '调整岗位', set_work_priority: '调整工作优先级',
  draft: '征召', disband: '解散', reinforce: '补员', subvert: '策反', levy_district: '征调',
  refit_unit: '改编', redeem_captive: '赎回', hire_mercenaries: '雇佣',
  pack_building: '收营', unpack_building: '扎营', slaughter_herd: '宰杀',
  enact_edict: '颁布法令', set_economic_policy: '调整经济', adopt_doctrine: '采用方略',
  set_trade_cargo: '调整货物', upgrade_turret: '升级炮塔', set_campaign_directive: '战役指示',
};
const lag = ms => Number.isFinite(ms) ? ms + ' ms' : '测量中';
const tone = ms => ms > 180 ? 'bad' : ms > 110 ? 'slow' : '';
const level = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' };
const clock = tick => {
  const s = Math.floor(tick / 20);
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
};
const members = seat => seat.coRulerMembers?.length ? seat.coRulerMembers
  : [{ clientId: seat.clientId, name: seat.name, online: seat.connected }];
const own = room => room.seats.find(seat => seat.seatIndex === room.yourSeat);
const shared = room => own(room)?.coRulerMembers?.length > 1;

// Only the native transport knows how this guest entered the room. Never infer
// a route from the room code, latency, or the (transferable) host permission.
function routeName({ connected, live }) {
  if (live.failure) return '';
  if (live.route === 'direct') return connected ? 'P2P 直连' : '转接公网';
  if (live.route === 'relay') return connected ? '公网转发' : '公网重连';
  return '';
}

function signal({ live, connected, phase, seconds, pauseReason }) {
  if (live.failure) return ['离线', live.failure + ' · 请按 Esc 退出本局', 'bad'];
  if (!connected) {
    if (live.replay) {
      const [done, total] = live.replay;
      if (total && done < total) {
        return [Math.floor(done * 100 / total) + '%', `重连补帧 · ${done} / ${total} 回合`, 'slow'];
      }
      return ['重连', '补帧完成 · 等待中继确认', 'slow'];
    }
    const delay = seconds > 0 ? `${seconds} 秒后重试` : '连接中';
    const reason = live.route === 'direct' ? '直连中断' : '网络中断';
    return ['重连', `${reason} · 第 ${live.retry ?? 1} 次重连 · ${delay}`, 'bad'];
  }
  if (live.desyncTick != null) return ['失步', `第 ${live.desyncTick} 刻校验不一致 · 对局可能不同步`, 'bad'];
  const delay = lag(live.rttMs);
  if (phase === 'ended') return ['结束', '对局已结束', ''];
  if (pauseReason === 'reconnect') {
    const time = seconds > 0 ? ` · 剩余 ${seconds} 秒` : '';
    return [delay, '对局暂停 · 等待玩家重连' + time, 'slow'];
  }
  if (pauseReason === 'host') return [delay, '房主已暂停对局', ''];
  return [delay, '', tone(live.rttMs)];
}

export function createNetworkStatus({ esc, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('network-chip'), sheet = $('network-sheet'), flash = $('network-flash');
  const meter = chip.querySelector('span');
  const route = document.createElement('small');
  chip.append(route);
  let room, timer;
  sheet.innerHTML = `${sheetHeading('联机状态')}
    <div class="sheet-scroll">
      <div class="net-line"><span>我的延迟</span><b></b><small></small></div>
      <div class="net-summary"></div>
      <ul class="net-seats"></ul>
      <p class="net-legend"></p>
      <section class="net-recent" hidden><h3>同席指令</h3><ol></ol></section>
    </div>`;
  const list = sheet.querySelector('.net-seats'), recent = sheet.querySelector('.net-recent');
  const flags = (member, sharing) => [
    member.clientId === room.you && '你',
    member.clientId === room.leader && '房主',
    sharing && (member.online ? '在线' : '离线'),
  ].filter(Boolean).join(' · ');

  function row(seat) {
    const ai = seat.occupant === 'ai';
    const suffix = ai ? seat.aiReplaced ? '电脑接管' : level[seat.aiDifficulty] ?? '—' : !seat.connected ? '离线'
      : !room.connected ? '—' : lag(seat.rttMs);
    const label = members(seat).map(m => {
      const flag = ai && !seat.aiReplaced ? '' : flags(m, seat.coRulerMembers?.length > 1);
      return `<div class="net-member${!m.online && !ai ? ' absent' : ''}">
        <bdi>${esc(m.name)}</bdi><small>${esc(flag)}</small></div>`;
    }).join('');
    return `<li>
      <b class="net-seat" style="--seat:var(--team-${Number(seat.seatIndex)})">${seat.seatIndex + 1}</b>
      <div>${label}</div><span data-tone="${ai || !seat.connected ? '' : tone(seat.rttMs)}">${suffix}</span>
    </li>`;
  }

  function marker(order) {
    const name = members(own(room)).find(m => m.clientId === order.by)?.name;
    const mine = order.by === room.you;
    const verb = orderNames[order.kind] ?? '发令';
    return `<div class="net-order ${mine ? 'self' : ''}">
      <bdi>${mine ? '你' : esc(name || '同席玩家')}</bdi><span>${verb}${order.count > 1 ? ' ×' + order.count : ''}</span>
    </div>`;
  }

  function draw() {
    const summary = sheet.querySelector('.net-summary');
    sheet.querySelector('.net-line b').textContent = room.connected ? lag(room.live.rttMs) : '—';
    sheet.querySelector('.net-line small').textContent = route.textContent;
    summary.textContent = room.note || (room.host ? '你是房主 · 可暂停或调速' : '房主控制暂停和流速');
    summary.dataset.tone = room.note ? chip.dataset.tone : '';
    list.innerHTML = room.seats.map(row).join('');
    const deputy = room.allowAutopilot ? '允许副官托管' : '副官托管关闭';
    const share = room.seats.some(s => s.coRulerMembers?.length > 1);
    sheet.querySelector('.net-legend').textContent = room.connected
      ? deputy + (share ? ' · 共管席显示在线成员最高延迟' : '')
      : '连接中断 · 名单为断线前记录';
    recent.hidden = !shared(room);
    if (!recent.hidden) {
      recent.querySelector('ol').innerHTML = room.live.orders.slice().reverse().map(order =>
        `<li><time>${clock(order.tick)}</time>${marker(order)}</li>`).join('') || '<li>尚无同席指令</li>';
    }
  }
  function toggle(open = sheet.hidden) {
    sheet.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) { draw(); openSheet(sheet, chip); }
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  sheet.querySelector('[data-close]').addEventListener('click', () => closeSheet(sheet, chip, toggle));
  document.addEventListener('pointerdown', event => {
    if (!sheet.hidden && !event.target.closest('#network-chip, #network-sheet')) toggle(false);
  });

  function announce(markup, sticky = false, level = '') {
    clearTimeout(timer);
    flash.hidden = !markup;
    flash.dataset.tone = level;
    flash.innerHTML = markup;
    if (markup && !sticky) timer = setTimeout(() => { flash.hidden = true; }, 3500);
  }
  function notices(previous, level) {
    if (room.note) {
      if (previous?.note !== room.note) announce(esc(room.note), true, level);
      return;
    }
    if (previous?.live.route === 'direct' && room.live.route === 'relay') {
      return announce('已重连 · 已切换至公网转发');
    }
    if (previous?.connected === false) return announce('已重连 · 对局恢复');
    if (previous?.note) announce('');
    if (!shared(room)) return;
    const before = own(previous ?? room)?.coRulerMembers ?? [];
    const changed = members(own(room)).find(m => m.clientId !== room.you
      && before.some(old => old.clientId === m.clientId && old.online !== m.online));
    if (changed) {
      const status = changed.online ? '已回来' : '已离线 · 你仍可操作';
      return announce(`<bdi>${esc(changed.name)}</bdi> ${status}`, false, changed.online ? '' : 'slow');
    }
    const last = room.live.orders.at(-1);
    if (!last || last.tick === previous?.live.orders.at(-1)?.tick) return;
    // Two rulers can give conflicting orders in one turn. Keep both authors
    // visible in relay order, not just whichever happened to arrive last.
    const orders = room.live.orders.filter(order => order.tick > (previous?.live.orders.at(-1)?.tick ?? -1));
    announce(orders.slice(-2).map(marker).join(''));
  }
  function receive(message) {
    const previous = room;
    room = { connected: true, seats: [], live: { orders: [] }, ...message };
    room.controlsChanged = !previous || previous.host !== room.host || previous.connected !== room.connected;
    const [value, note, level] = signal(room);
    room.note = note;
    route.textContent = routeName(room);
    meter.textContent = value.length > 7 && Number.isFinite(room.live.rttMs)
      ? (room.live.rttMs / 1000).toFixed(1) + ' s' : value;
    chip.dataset.tone = level;
    chip.hidden = false;
    chip.setAttribute('aria-label', ['联机状态', route.textContent, note || value].filter(Boolean).join(' · '));
    if (!sheet.hidden) draw();
    notices(previous, level);
    return room;
  }
  return { receive };
}
