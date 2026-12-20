// Room membership, player identity and the right to start come from the
// relay. Never promote a seat or toggle a ready flag before its reply.
export function createNetwork({ submit, live, restore, present, config, names, crest, esc }) {
  const $ = id => document.getElementById(id);
  const table = $('table'), page = $('network'), start = $('start');
  const entry = $('enlist'), room = $('assembly'), note = $('net-note');
  const relay = $('net-relay'), code = $('net-code'), user = $('net-name');
  const primary = start.querySelector('span');
  const tabs = [...page.querySelectorAll('[data-network]')];
  const seats = $('net-seats');
  let mode = '', pending = '', status, leaving, timer;
  let hostSeat = 0, guestSeat = 1;
  const here = () => !!status?.room;
  const host = () => status.room.hostClientId === status.you;
  const own = () => status.room.seats.find(s => s.seatIndex === status.yourSeat);
  const mine = () => own()?.coRulerMembers?.find(m => m.clientId === status.you) ?? own();
  const members = s => s.coRulerMembers?.length ? s.coRulerMembers :
    [{ name: s.name, ready: s.ready, clientId: s.clientId, online: s.connected }];

  function message(text = '', warn = false) {
    note.textContent = text;
    note.hidden = !text;
    note.classList.toggle('warning', warn);
  }

  function drawSeats() {
    if (!mode || here()) return;
    const limit = mode === 'join' ? 8 : config().seats;
    const current = mode === 'join' ? guestSeat : Math.min(limit - 1, hostSeat);
    if (seats.childElementCount !== limit) {
      seats.innerHTML = Array.from({ length: limit }, (_, i) =>
        `<button type="button" role="radio" aria-label="第 ${i + 1} 席">${i + 1}</button>`).join('');
    }
    Array.from(seats.children).forEach((el, i) => {
      el.setAttribute('aria-checked', String(i === current));
      el.tabIndex = i === current ? 0 : -1;
    });
  }

  function draw() {
    const active = here(), joining = mode === 'join';
    table.dataset.session = active ? 'room' : mode;
    $('lan').setAttribute('aria-pressed', 'true');
    $('solo').setAttribute('aria-pressed', 'false');
    page.hidden = false;
    entry.hidden = active;
    room.hidden = !active || !!leaving;
    $('leave-room').hidden = !leaving;
    $('admit').hidden = !joining;
    $('sharing').hidden = joining;
    $('net-disconnect').hidden = !pending || active;
    $('net-map').hidden = !active;
    $('net-controls').hidden = !active || !!leaving;
    drawSeats();
    entry.inert = !!pending;
    $('solo').disabled = $('lan').disabled = !!leaving || !!pending;
    $('leave').disabled = !!leaving || !!pending;
    for (const tab of tabs) tab.setAttribute('aria-pressed', String(tab.dataset.network === mode));
    for (const el of table.querySelectorAll('.terms,.sizes,.atlas')) el.inert = !!pending || active || joining;
    $('net-leave').disabled = !!pending;
    start.disabled = !!pending || !!leaving;
    if (active) updateRoster();
    if (pending) primary.textContent = { start: '正在开战', ready: '等待确认', leave: '正在退出' }[pending] ?? '正在连接';
    else if (!active) primary.textContent = joining ? '加入房间' : '创建房间';
    else if (host()) {
      const waiting = status.room.seats.some(s => s.occupant === 'human' &&
        members(s).some(m => m.clientId !== status.you && m.online && !m.ready));
      start.disabled ||= waiting;
      primary.textContent = waiting ? '等待准备' : '开战';
    } else primary.textContent = mine()?.ready ? '取消准备' : '准备';
  }

  function updateRoster() {
    const r = status.room;
    $('net-key').textContent = r.roomCode;
    $('net-bench').textContent = r.seats.some(s => s.occupant === 'open') ? '空位由电脑补齐' : '席位已满';
    const html = r.seats.map(s => {
      const summary = s.occupant === 'human' ? members(s).map(m => {
        const state = !m.online ? '已离线' : m.clientId === r.hostClientId ? '房主' : m.ready ? '已准备' : '未准备';
        return `<div><span${m.clientId === status.you ? ' class="self"' : ''}>${esc(m.name)}${m.clientId === status.you ? ' · 你' : ''}</span>
          <em class="${m.ready && m.online ? 'ready' : ''}">${state}</em></div>`;
      }).join('') : `<div><span>${s.occupant === 'open' ? '空位' : esc(s.name)}</span></div>`;
      return `<li><b>${s.seatIndex + 1}</b>${crest(s.civId)}
        <strong>${esc(names(s.civId))}</strong><div class="net-members">${summary}</div></li>`;
    }).join('');
    const list = $('net-roll');
    if (html !== list.dataset.content) {
      list.dataset.content = html;
      list.innerHTML = html;
    }
  }

  function ask(action, data = {}) {
    if (!live) return message('请在桌面客户端中联机。');
    if (pending) return;
    message();
    pending = action;
    draw();
    submit({ action: 'lan', request: { action, ...data } });
  }

  function begin() {
    if (pending || leaving || start.disabled) return;
    if (mode === 'create' && !here() && $('seed').getAttribute('aria-invalid') === 'true') {
      $('seed').focus();
      return;
    }
    if (here()) {
      if (host()) ask('start');
      else ask('ready', { ready: !mine()?.ready });
      return;
    }
    const details = { relay: relay.value.trim(), name: user.value.trim() };
    if (!details.name) return invalid(user, '请先填写玩家名。');
    if (!address()) {
      toggleRelay(true);
      return invalid(relay, '请填写以 ws:// 或 wss:// 开头的中继地址。');
    }
    if (mode === 'join') {
      const key = code.value.trim().toUpperCase();
      if (!/^[A-Z0-9]{6}$/.test(key)) return invalid(code, '请输入 6 位房间码。');
      ask('join', { ...details, code: key, seat: guestSeat });
    } else {
      const { seats: count, ...options } = config();
      const allowCoRule = $('share-rule').getAttribute('aria-checked') === 'true';
      ask('create', { ...details, seats: count, seat: Math.min(hostSeat, count - 1), config: { ...options, allowCoRule } });
    }
  }

  function address() {
    try {
      const url = new URL(relay.value.trim());
      if (['ws:', 'wss:'].includes(url.protocol)) return url.host;
    } catch { /* the field may be mid-edit */ }
    return '';
  }
  function invalid(field, text) {
    field.setAttribute('aria-invalid', 'true');
    field.focus();
    message(text, true);
  }
  function select(kind) {
    mode = kind;
    message();
    for (const el of page.querySelectorAll('[aria-invalid]')) el.removeAttribute('aria-invalid');
    draw();
  }
  function toggleRelay(open) {
    $('net-address').hidden = !open;
    $('net-more').setAttribute('aria-expanded', String(open));
    if (open) { relay.focus(); relay.select(); }
  }

  function returnHome() {
    page.hidden = $('net-controls').hidden = $('net-map').hidden = true;
    $('lan').setAttribute('aria-pressed', 'false');
    $('solo').setAttribute('aria-pressed', 'true');
    mode = pending = '';
    status = leaving = null;
    table.removeAttribute('data-session');
    for (const el of table.querySelectorAll('.terms,.sizes,.atlas')) el.inert = false;
    $('leave').disabled = $('solo').disabled = $('lan').disabled = false;
    toggleRelay(false);
    primary.textContent = '开战';
    start.disabled = false;
    message();
    restore();
    $('solo').focus({ preventScroll: true });
  }

  function askLeave(exit) {
    leaving = exit ? 'exit' : 'return';
    $('leave-yes').textContent = exit ? '退出游戏' : '离开房间';
    $('leave-note').textContent = host() ? '离开后将不再担任房主。' : '离开后将放弃当前席位。';
    draw();
    $('leave-no').focus({ preventScroll: true });
  }

  function back(exit = false) {
    if (leaving && !pending) {
      leaving = null;
      draw();
      $('net-leave').focus({ preventScroll: true });
    } else if (pending && !here() && pending !== 'leave') {
      pending = '';
      ask('leave');
    } else if (pending) return;
    else if (here()) askLeave(exit);
    else if (exit) submit({ action: 'cancel' });
    else returnHome();
  }

  function receive(reply) {
    if (reply.type === 'left') {
      const exit = leaving === 'exit';
      returnHome();
      if (exit) submit({ action: 'cancel' });
      return;
    }
    if (reply.type === 'error') {
      pending = '';
      if (reply.disconnected) {
        if (here()) restore();
        status = leaving = null;
      }
      if (!mode) mode = 'create';
      draw();
      message(reply.message, true);
      return;
    }
    if (reply.type !== 'room' || pending === 'leave') return;
    const first = !here();
    if (!mode) mode = 'create';
    if (pending !== 'start') pending = '';
    status = reply.status;
    present(status.room);
    draw();
    if (first) {
      message();
      $('net-copy').focus({ preventScroll: true });
    }
    if (status.issue) message(status.issue, true);
    else if (!leaving) message();
  }

  seats.addEventListener('click', e => {
    const button = e.target.closest('button');
    if (!button) return;
    const index = Array.from(seats.children).indexOf(button);
    if (mode === 'join') guestSeat = index;
    else hostSeat = index;
    drawSeats();
    button.focus();
  });
  for (const tab of tabs) tab.addEventListener('click', () => select(tab.dataset.network));
  $('net-more').addEventListener('click', () => toggleRelay($('net-address').hidden));
  $('net-host').textContent = address();
  $('share-rule').addEventListener('click', e => {
    const el = e.currentTarget;
    el.setAttribute('aria-checked', String(el.getAttribute('aria-checked') !== 'true'));
  });
  $('net-disconnect').addEventListener('click', () => back());
  $('net-leave').addEventListener('click', () => back());
  $('leave-no').addEventListener('click', () => back());
  $('leave-yes').addEventListener('click', () => ask('leave'));
  $('net-copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText($('net-key').textContent);
      $('net-copy-hint').textContent = '已复制';
    } catch {
      const range = document.createRange();
      range.selectNodeContents($('net-key'));
      const sel = getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      $('net-copy-hint').textContent = '按 Ctrl+C';
    }
    clearTimeout(timer);
    timer = setTimeout(() => $('net-copy-hint').textContent = '复制', 2000);
  });
  entry.addEventListener('input', e => {
    e.target.removeAttribute('aria-invalid');
    if (e.target === code) code.value = code.value.toUpperCase().replace(/\s/g, '');
    if (e.target === relay) $('net-host').textContent = address() || '编辑地址';
    message();
  });
  entry.addEventListener('keydown', e => {
    if (e.isComposing || e.repeat || e.key !== 'Escape' || e.target.tagName !== 'INPUT') return;
    e.stopPropagation();
    if (e.target === relay) {
      toggleRelay(false);
      $('net-more').focus();
    } else e.target.blur();
  });
  $('leave-room').addEventListener('keydown', e => {
    if (e.key === 'Tab') {
      e.preventDefault();
      $(e.target.id === 'leave-no' ? 'leave-yes' : 'leave-no').focus();
    }
  });
  entry.addEventListener('submit', e => { e.preventDefault(); begin(); });
  user.addEventListener('focus', () => { if (user.value === '玩家') user.select(); });
  return { get active() { return !!mode; }, get inRoom() { return here(); },
    begin, receive, back, drawSeats, open() { if (!mode) select('create'); } };
}
