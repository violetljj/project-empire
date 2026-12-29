// The relay is authoritative for the roster, readiness and start rights.
// Discovery must never block or complete a connection request.
import { createLink } from './lobby-link.js';
import { mark, mountMarks } from './lobby-net-marks.js';
import { createFriends } from './lobby-friends.js';
import { createRoomView, host, ready, readyReset } from './lobby-room.js';

export function createNetwork(options) {
  const { submit, live, restore, present, config, picker } = options;
  const $ = id => document.getElementById(id);
  const table = $('table'), page = $('network'), start = $('start');
  const entry = $('enlist'), room = $('assembly'), note = $('net-note');
  const user = $('net-name'), seats = $('net-seats');
  const primary = start.querySelector('span');
  const tabs = [...page.querySelectorAll('[data-network]')];
  const link = createLink({ ...options, join: begin, invalid, message, refresh: draw });
  const view = createRoomView({ ...options, ask });
  mountMarks(page);
  let mode = '', scope, pending = '', status, leaving;
  let hostSeat = 0, guestSeat = -1;
  const here = () => !!status?.room;
  let invitee;
  const idle = () => !pending && !leaving && !table.inert && !start.disabled;
  const available = () => idle() && !here() && !$('public').disabled;
  const hosting = () => idle() && here() && !!link.hostInvite;
  const friends = createFriends({
    live, available, hosting,
    invite(id) {
      if (hosting()) return friends.offer(id, link.hostInvite);
      if (!enterPublic('create')) return;
      invitee = id;
      begin();
      if (pending !== 'create') invitee = undefined;
    },
    join(invite) {
      if (typeof invite === 'string' && enterPublic('join')) begin({ invite });
    },
  });

  function enterPublic(kind) {
    if (!available()) return false;
    options.connect('public');
    if (scope !== 'public') return false;
    link.useQuick();
    if (kind === 'join') guestSeat = -1;
    select(kind);
    return true;
  }

  function cancelInvites() {
    invitee = undefined;
    if (link.hostInvite) friends?.cancel();
  }

  function message(text = '', warn = false) {
    note.textContent = text;
    note.hidden = !text;
    note.classList.toggle('warning', warn);
    if (!warn) link.clearHelp();
  }

  function drawSeats() {
    if (!mode || here()) return;
    const joining = mode === 'join';
    const limit = joining ? options.guestLimit() : config().seats;
    const current = joining ? guestSeat : Math.min(limit - 1, hostSeat);
    if (seats.childElementCount !== limit + Number(joining)) {
      seats.innerHTML = Array.from({ length: limit + Number(joining) }, (_, n) => {
        const i = n - Number(joining);
        const name = i < 0 ? '自动选择席位' : '第 ' + (i + 1) + ' 席';
        return `<button type="button" role="radio" data-place="${i}"
          data-ink="${name}" aria-label="${name}">${i < 0 ? mark('dice') : i + 1}</button>`;
      }).join('');
    }
    for (const el of seats.children) {
      const selected = +el.dataset.place === current;
      el.setAttribute('aria-checked', String(selected));
      el.tabIndex = selected ? 0 : -1;
    }
  }

  function draw() {
    const active = here(), joining = mode === 'join';
    table.dataset.session = active ? 'room' : mode;
    for (const action of ['solo', 'lan', 'public']) {
      $(action).setAttribute('aria-pressed', String(scope === action));
      $(action).disabled = !!leaving || !!pending || (active && action !== 'solo' && action !== scope);
    }
    page.hidden = false;
    entry.hidden = active;
    room.hidden = !active || !!leaving;
    $('leave-room').hidden = !leaving;
    $('admit').hidden = !joining;
    $('sharing').hidden = joining;
    $('net-disconnect').hidden = !pending || active || pending === 'leave';
    $('net-map').hidden = !active;
    $('rendezvous').hidden = active || !joining;
    $('net-controls').hidden = !active || !!leaving;
    drawSeats();
    link.draw(mode, active, pending);
    entry.inert = !!pending;
    $('leave').disabled = !!leaving || !!pending;
    for (const tab of tabs) tab.setAttribute('aria-pressed', String(tab.dataset.network === mode));
    for (const el of table.querySelectorAll('.terms,.sizes,.atlas')) el.inert = !!pending || active || joining;
    $('net-leave').disabled = !!pending;
    start.disabled = !!pending || !!leaving;
    const label = active ? view.draw(status, pending) : joining ? '加入房间' :
      link.quick ? '邀请朋友' : '创建房间';
    const waiting = { start: '正在开战', ready: '等待确认', leave: '正在退出', rules: '更新房规', seat: '更新席位' };
    primary.textContent = pending ? waiting[pending] ?? '正在连接' : label;
    friends?.refresh();
  }

  function ask(action, data = {}) {
    if (!live) return message('请在桌面客户端中联机。');
    if (pending) return;
    message();
    pending = action;
    draw();
    submit({ action: 'lan', request: { action, ...data } });
  }

  function begin(selected) {
    if (pending || leaving || start.disabled) return;
    if (mode === 'create' && !here() && $('seed').getAttribute('aria-invalid') === 'true') {
      $('seed').focus();
      return;
    }
    if (here()) {
      if (host(status)) ask('start');
      else ask('ready', { ready: !ready(status) });
      return;
    }
    const name = user.value.trim();
    if (!name) return invalid(user, '请先填写玩家名。');
    const details = link.details(selected);
    if (!details) return;
    if (mode === 'join') {
      ask('join', { ...details, name, ...(guestSeat < 0 ? {} : { seat: guestSeat }) });
    } else {
      const { seats: count, ...settings } = config();
      const allowCoRule = $('share-rule').getAttribute('aria-checked') === 'true';
      const allowAutopilot = $('deputy-rule').getAttribute('aria-checked') === 'true';
      ask('create', { ...details, name, seats: count, seat: Math.min(hostSeat, count - 1),
        config: { ...settings, allowCoRule, allowAutopilot } });
    }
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
    if (kind === 'join') $('net-code').focus();
  }

  function returnHome() {
    cancelInvites();
    page.hidden = $('net-controls').hidden = $('net-map').hidden = $('rendezvous').hidden = true;
    for (const action of ['solo', 'lan', 'public']) {
      $(action).setAttribute('aria-pressed', String(action === 'solo'));
      $(action).disabled = false;
    }
    mode = pending = '';
    status = leaving = scope = null;
    link.close();
    table.removeAttribute('data-session');
    for (const el of table.querySelectorAll('.terms,.sizes,.atlas')) el.inert = false;
    $('leave').disabled = false;
    primary.textContent = '开战';
    start.disabled = false;
    message();
    restore();
    $('solo').focus({ preventScroll: true });
  }

  function askLeave(exit) {
    leaving = exit ? 'exit' : 'return';
    $('leave-yes').textContent = exit ? '退出游戏' : '离开房间';
    $('leave-note').textContent = link.owner ? '中继在本机运行，离开会关闭房间并断开所有玩家。'
      : host(status) ? '离开后将不再担任房主。' : '离开后将放弃当前席位。';
    draw();
    $('leave-no').focus({ preventScroll: true });
  }

  function back(exit = false) {
    if (leaving && !pending) {
      leaving = null;
      draw();
      $('net-leave').focus({ preventScroll: true });
    } else if (pending && !here() && pending !== 'leave') {
      invitee = undefined;
      pending = '';
      ask('leave');
    } else if (pending) return;
    else if (here()) askLeave(exit);
    else if (exit) submit({ action: 'cancel' });
    else returnHome();
  }

  function receive(reply) {
    if (!mode) {
      if (reply.type !== 'room') return;
      scope = link.restore(reply);
      mode = reply.localOwner || reply.invite || reply.addresses ? 'create' : 'join';
    }
    if (reply.version) link.version(reply.version);
    if (reply.type === 'version') return;
    if (reply.type === 'discovery') return link.receive(reply);
    if (reply.type === 'progress') {
      if (pending === 'create' || pending === 'join') message(reply.message);
      return;
    }
    if (reply.type === 'left') {
      const exit = leaving === 'exit';
      returnHome();
      if (exit) submit({ action: 'cancel' });
      return;
    }
    if (pending === 'leave') return;
    if (reply.type === 'error') {
      invitee = undefined;
      pending = '';
      if (reply.disconnected) {
        cancelInvites();
        picker.close();
        const wasHere = here();
        status = leaving = null;
        if (wasHere) {
          // Keep the player's local map and restore it after a remote room closes.
          options.resetMap();
        }
      }
      draw();
      message(reply.message, true);
      if (!here()) link.retry();
      return;
    }
    if (reply.type !== 'room') return;
    const first = !here();
    const created = first && pending === 'create';
    const previous = !first && ready(status) && pending !== 'ready' && status.room;
    if (pending !== 'start') pending = '';
    status = reply.status;
    link.updateRoom(reply, first);
    present(status.room);
    draw();
    if (first) {
      message();
      $('net-copy').focus({ preventScroll: true });
      if (created && invitee) friends?.offer(invitee, link.hostInvite);
      else if (created) link.shareCreatedRoom();
      invitee = undefined;
    }
    if (status.issue) message(status.issue, true);
    else if (previous && !ready(status) && !host(status)) message(readyReset(previous, status.room));
  }

  seats.addEventListener('click', e => {
    const button = e.target.closest('button');
    if (!button) return;
    if (mode === 'join') guestSeat = +button.dataset.place;
    else hostSeat = +button.dataset.place;
    drawSeats();
    button.focus();
  });
  for (const tab of tabs) tab.addEventListener('click', () => select(tab.dataset.network));
  for (const el of $('sharing').querySelectorAll('[role=switch]')) el.addEventListener('click', () => {
    el.setAttribute('aria-checked', String(el.getAttribute('aria-checked') !== 'true'));
  });
  $('net-disconnect').addEventListener('click', () => back());
  $('net-leave').addEventListener('click', () => back());
  $('leave-no').addEventListener('click', () => back());
  $('leave-yes').addEventListener('click', () => ask('leave'));
  entry.addEventListener('input', e => {
    e.target.removeAttribute('aria-invalid');
    message();
  });
  entry.addEventListener('keydown', e => {
    if (e.isComposing || e.repeat || e.key !== 'Escape' || e.target.tagName !== 'INPUT') return;
    e.stopPropagation();
    e.target.blur();
  });
  $('leave-room').addEventListener('keydown', e => {
    if (e.key === 'Tab') {
      e.preventDefault();
      $(e.target.id === 'leave-no' ? 'leave-yes' : 'leave-no').focus();
    }
  });
  entry.addEventListener('submit', e => { e.preventDefault(); begin(); });
  user.addEventListener('focus', () => { if (user.value === '玩家') user.select(); });
  return {
    get active() { return !!mode; }, get inRoom() { return here(); },
    begin, receive, back, drawSeats, choose: view.choose,
    open(next) {
      if (here() || pending || scope === next) return;
      scope = next;
      link.open(scope);
      select(mode || 'create');
      if (live) submit({ action: 'lan', request: { action: 'version' } });
    },
  };
}
