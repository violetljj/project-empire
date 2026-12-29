import { medal } from './field-icons.js';
import { closeSheet, openSheet, sheetHeading } from './sheets.js';
import { createTeamControls } from './network-signals.js';
import { orderNames } from './order-names.js';

const lag = ms => Number.isFinite(ms) ? ms + ' ms' : '测量中';
const tone = ms => ms > 180 ? 'bad' : ms > 110 ? 'slow' : '';
const level = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' };
const clock = (tick, rate) => {
  const s = Math.floor(tick / rate);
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
  if (live.failure) {
    const fault = live.localOwner ? '本机托管中断 · ' + live.failure : live.failure;
    return ['离线', fault, 'bad'];
  }
  if (!connected) {
    if (live.replay) {
      const [done, total] = live.replay;
      if (total && done < total) {
        return [Math.floor(done * 100 / total) + '%', `重连补帧 · ${done} / ${total} 回合`, 'slow'];
      }
      return ['重连', '补帧完成 · 等待中继确认', 'slow'];
    }
    const delay = seconds > 0 ? `${seconds} 秒后重试` : '连接中';
    const reason = live.localOwner ? '本机中继连接中断'
      : live.route === 'direct' ? '直连中断' : '网络中断';
    return ['重连', `${reason} · 第 ${live.retry ?? 1} 次重连 · ${delay}`, 'bad'];
  }
  if (live.desyncTick != null) return ['失步', `第 ${live.desyncTick} 刻校验不一致 · 对局可能不同步`, 'bad'];
  const delay = lag(live.rttMs);
  if (phase === 'ended') return ['结束', '对局已结束', ''];
  if (pauseReason === 'reconnect') {
    if (seconds == null) return [delay, '对局暂停 · 等待玩家同步进度', 'slow'];
    const time = seconds > 0 ? ` · 剩余 ${seconds} 秒` : '';
    return [delay, '对局暂停 · 等待玩家重连' + time, 'slow'];
  }
  if (pauseReason === 'host') return [delay, '房主已暂停对局', ''];
  return [delay, '', tone(live.rttMs)];
}

export function createNetworkStatus({ esc, send, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('network-chip'), sheet = $('network-sheet'), flash = $('network-flash');
  const meter = chip.querySelector('span');
  const route = document.createElement('small');
  chip.append(route);
  let room, timer, deputy = '', paintRequested, loss;
  sheet.innerHTML = `${sheetHeading('联机状态')}
    <div class="sheet-scroll">
      <div class="net-line"><span role="img" tabindex="0" aria-label="我的延迟" data-ink="我的往返延迟">${medal('network')}</span><b></b><small></small></div>
      <div class="net-summary"></div>
      <div class="net-delivery" hidden>
        <span></span>
        <details hidden><summary></summary>
          <table aria-label="本局累计耗时统计">
            <thead><tr><th>本局累计</th><th>次数</th><th>最长</th><th>超半秒</th><th>超 1 秒</th></tr></thead>
            <tbody>
              <tr data-metric="syncTail"><th scope="row">发令批次</th><td></td><td></td><td></td><td></td></tr>
              <tr data-metric="hudTail"><th scope="row">界面采样</th><td></td><td></td><td></td><td></td></tr>
              <tr data-metric="rttTail"><th scope="row">往返延迟</th><td></td><td></td><td></td><td></td></tr>
              <tr data-metric="turnTail"><th scope="row">回合间隔</th><td></td><td></td><td></td><td></td></tr>
            </tbody>
          </table>
          <small>回合间隔含本机处理和重连，不计房主暂停。同步不代表执行成功，界面耗时为估算。</small>
        </details>
      </div>
      <section class="net-team" hidden></section>
      <ul class="net-seats"></ul>
      <p class="net-legend"></p>
      <section class="net-recent" hidden><h3>同席指令</h3><ol></ol></section>
    </div>`;
  const list = sheet.querySelector('.net-seats'), recent = sheet.querySelector('.net-recent');
  const delivery = sheet.querySelector('.net-delivery');
  const detail = delivery.querySelector('details');
  detail.addEventListener('toggle', () => onLayout());
  const time = tick => clock(tick, room.ticksPerSecond || 20);
  const signals = createTeamControls({ sheet, chip, send, esc, onLayout, clock: time });
  const flags = (member, sharing) => [
    member.clientId === room.you && '你',
    member.clientId === room.leader && '房主',
    sharing && room.connected && (member.online ? '在线' : '离线'),
  ].filter(Boolean).join(' · ');

  function row(seat) {
    const ai = seat.occupant === 'ai';
    const suffix = ai ? seat.aiReplaced ? '电脑接管' : level[seat.aiDifficulty] ?? '—' : !room.connected ? '—'
      : !seat.connected ? '离线' : lag(seat.rttMs);
    const label = members(seat).map(m => {
      const flag = ai && !seat.aiReplaced ? '' : flags(m, seat.coRulerMembers?.length > 1);
      return `<div class="net-member${room.connected && !m.online && !ai ? ' absent' : ''}">
        <bdi>${esc(m.name)}</bdi><small>${esc(flag)}</small></div>`;
    }).join('');
    return `<li>
      <b class="net-seat" style="--seat:var(--team-${Number(seat.seatIndex)})">${seat.seatIndex + 1}</b>
      <div>${label}</div><span data-tone="${ai || !room.connected || !seat.connected ? '' : tone(seat.rttMs)}">${suffix}</span>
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
    summary.textContent = room.note || [room.host ? '你可暂停或调速' : '房主可暂停、调速',
      room.localOwner && '本机开房，离开将结束全局'].filter(Boolean).join(' · ');
    summary.dataset.tone = room.note ? chip.dataset.tone : '';
    list.innerHTML = room.seats.map(row).join('');
    const assignments = room.allowAutopilot ? (deputy || '允许副官托管') : '副官托管关闭';
    const share = room.seats.some(s => s.coRulerMembers?.length > 1);
    const team = room.seats.some(s => s !== own(room) && s.occupant === 'human' && s.team === own(room)?.team);
    const legend = sheet.querySelector('.net-legend');
    legend.title = share && room.connected ? '共管席取在线成员中的最高延迟' : '';
    legend.textContent = room.connected
      ? [assignments, share && '共管席取最高延迟',
          team && !room.diplomacyLocked && '跨席信号需开局锁定外交'].filter(Boolean).join(' · ')
      : '连接中断 · 名单为断线前记录';
    recent.hidden = !shared(room);
    if (!recent.hidden) {
      recent.querySelector('ol').innerHTML = room.live.orders.slice().reverse().map(order =>
        `<li><time>${time(order.tick)}</time>${marker(order)}</li>`).join('') || '<li>尚无同席指令</li>';
    }
  }
  function toggle(open = sheet.hidden) {
    sheet.hidden = !open;
    signals.toggle(open);
    // The request and its locate button are now visible. Retire only
    // that cue, never a concurrent reconnect or unconfirmed-order alert.
    if (open && flash.dataset.tone === 'team') announce('');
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
  function notices(previous, level, markerNote) {
    if (room.live.failure || room.phase === 'ended') loss = undefined;
    else if (!room.connected && !loss) {
      const old = previous?.live || room.live;
      loss = { route: old.route, expired: old.delivery?.expired || 0, uncertain: old.delivery?.uncertain || 0 };
    }
    if (room.note) {
      if (previous?.note !== room.note) {
        const instruction = room.live.failure ? ' · 按 Esc 打开菜单，选择「返回大厅」' : '';
        announce(esc(room.note + instruction), true, level);
      }
      return;
    }
    // The first restored frame can still be paused while peers finish
    // replaying. Keep the pre-loss totals until the persistent notice clears.
    const recovered = loss;
    loss = undefined;
    const d = room.live.delivery, old = recovered || previous?.live.delivery;
    if (d?.expired > (old?.expired || 0)) {
      return announce(`${recovered ? '重连完成 · ' : ''}${d.expired - (old?.expired || 0)} 条指令未同步，请核对后重发`, false, 'slow');
    }
    if (recovered) {
      const route = recovered.route === 'direct' && room.live.route === 'relay' ? '已转公网' : '对局恢复';
      const suffix = d?.uncertain > (old?.uncertain || 0) ? ' · 旧指令未确认，请先核对' : '';
      return announce('已重连 · ' + route + suffix);
    }
    if (previous?.note) announce('');
    if (markerNote) return announce(markerNote, false, 'team');
    if (d?.merged > (old?.merged || 0)) return announce('相同指令待确认 · 未重复发送');
    if (previous && shared(previous) && !shared(room)) return announce('共管结束 · 现由你独立发令');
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
  function receipts(d) {
    const pending = d?.pending > 0;
    const measured = d?.turnTail?.samples || d?.rttTail?.samples;
    delivery.hidden = !d || !(measured || pending || d.confirmed || d.uncertain || d.expired);
    if (delivery.hidden) return;
    const progress = [
      pending && (orderNames[d.kind] || '指令') + (d.pending > 1 ? '等 ' + d.pending + ' 条' : '') + (room.connected ? '待确认' : '待核对'),
      d.confirmed > 0 && `已同步 ${d.confirmed}`,
      d.expired > 0 && `未同步 ${d.expired}`,
      d.uncertain > 0 && `未确认 ${d.uncertain}`,
    ].filter(Boolean).join(' · ');
    delivery.querySelector('span').textContent = progress;
    detail.hidden = !measured && d.ackMs == null;
    if (!detail.hidden) {
      const heading = detail.querySelector('summary');
      heading.title = '本局延迟与回合间隔';
      heading.textContent = d.ackMs == null
        ? '延迟明细'
        : '最近发令 → 同步 ' + lag(d.ackMs)
        + (d.hudFrameMs != null ? ' · 界面 +' + lag(d.hudFrameMs) : '');
      detail.querySelectorAll('tbody tr').forEach(row => {
        const stats = d[row.dataset.metric];
        const values = stats?.samples
          ? [stats.samples, lag(stats.maxMs), stats.overHalfSecond, stats.overSecond] : ['—', '—', '—', '—'];
        row.querySelectorAll('td').forEach((cell, n) => { cell.textContent = values[n]; });
      });
    }
    delivery.dataset.tone = pending || d.expired || d.uncertain ? 'slow' : '';
    // Wait for a chance to paint instead of claiming a JavaScript message
    // was already displayed. Native timing drops stale acknowledgements.
    if (d.confirmed && d.hudFrameMs == null && d.confirmed !== paintRequested && !document.hidden) {
      paintRequested = d.confirmed;
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (!document.hidden && paintRequested === d.confirmed) send({ type: 'network_paint', confirmed: d.confirmed });
      }));
    }
  }
  function receive(message, beacon) {
    const previous = room;
    room = { connected: true, seats: [], live: { orders: [] }, ...message };
    // A dead relay has no remaining participants to disconnect. Preserve
    // the all-player warning during retries, but not after a terminal error.
    room.localOwner = room.live.localOwner === true && !room.live.failure && room.phase !== 'ended';
    room.controlsChanged = !previous || previous.host !== room.host || previous.connected !== room.connected;
    const [raw, note, level] = signal(room);
    const pending = room.live.delivery?.pending;
    const value = pending && room.connected ? `待确认 ${pending}` : raw;
    room.note = note;
    route.textContent = routeName(room);
    meter.textContent = !pending && value.length > 7 && Number.isFinite(room.live.rttMs)
      ? (room.live.rttMs / 1000).toFixed(1) + ' s' : value;
    chip.dataset.tone = level || (pending ? 'slow' : '');
    chip.hidden = false;
    chip.setAttribute('aria-label', ['联机状态', route.textContent, note || value].filter(Boolean).join(' · '));
    receipts(room.live.delivery);
    const markerNote = signals.update(room, beacon);
    if (!sheet.hidden) draw();
    notices(previous, level, markerNote);
    return room;
  }
  function field(state) {
    if (!room?.allowAutopilot) return;
    const active = [['economy','经营'], ['military','军事'], ['diplomacy','外交']]
      .filter(([key]) => state.delegation?.[key]).map(([, label]) => label);
    const next = active.length ? '副官：' + active.join('、') : '副官未托管';
    if (deputy === next) return;
    deputy = next;
    if (!sheet.hidden) draw();
  }
  return { receive, chart: signals.chart, field };
}
