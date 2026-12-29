import { friendSession } from './friends-session.js';

const $ = id => document.getElementById(id);
const format = id => id.replace(/^(\d{3})(\d{3})(\d{4})$/, '$1 $2 $3');
function node(tag, text, style = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  if (style) el.className = style;
  return el;
}
function action(label, onClick, primary = false) {
  const button = node('button', label, primary ? 'friend-primary' : '');
  button.type = 'button';
  button.addEventListener('click', onClick);
  return button;
}

export function createFriends({ live, invite, join, available, hosting }) {
  const url = document.querySelector('meta[name="empire-friends"]')?.content;
  if (!live || !url) return;
  const trigger = $('friends'), panel = $('roster'), list = $('friend-list'), toast = $('friend-toast');
  const account = $('friend-name'), number = $('friend-id'), code = $('friend-code'), power = $('friend-power');
  const note = $('friend-note'), status = $('friend-status'), count = $('friend-count');
  const player = $('net-name');
  const invitations = new Map();
  let state, previousName, accepting, timer, retrying, flash, lastRequest;
  const session = friendSession(url, disconnected, receive, () => player.value.trim() || '玩家');
  trigger.hidden = false;

  function show(text, warn = false) {
    clearTimeout(timer);
    note.textContent = text;
    note.classList.toggle('warning', warn);
    flash = panel.open ? '' : text;
    drawToast();
    timer = setTimeout(() => { note.textContent = flash = ''; drawToast(); }, 5500);
  }
  function send(type, data) {
    if (session.send(type, data)) return true;
    show('好友暂时离线。也可用「公网联机」手动邀请。', true);
    return false;
  }
  function clear(token) {
    const item = invitations.get(token);
    if (!item) return;
    clearTimeout(item.expiry);
    if (accepting === token) accepting = undefined;
    invitations.delete(token);
    drawToast();
  }
  function drawToast() {
    const box = panel.open ? $('friend-inbox') : toast;
    const other = panel.open ? toast : $('friend-inbox');
    other.replaceChildren();
    box.replaceChildren();
    const item = invitations.get(accepting) || invitations.values().next().value;
    toast.hidden = panel.open || (!item && !flash);
    if (!item) {
      if (!panel.open && flash) toast.append(node('span', flash));
      return;
    }
    const info = node('div', '', 'friend-caller');
    info.append(node('b', item.name + ' 邀请你加入对局'),
      node('small', available() ? '公网房间 · 优先直连时会与对方交换 IP' : '请先退出当前房间或等待连接结束'));
    const accept = action(accepting ? '正在接受' : '接受', () => {
      if (!accepting && available() && send('accept', { token: item.token })) {
        accepting = item.token;
        drawToast();
      }
    }, true);
    accept.id = 'friend-accept';
    accept.disabled = !!accepting || !available();
    const dismiss = action('婉拒', () => {
      send('dismiss', { token: item.token });
      clear(item.token);
    });
    dismiss.disabled = !!accepting;
    box.append(info, dismiss, accept);
  }

  function row(person, kind) {
    const item = node('div', '', 'friend-row ' + kind);
    item.dataset.person = person.id;
    const mark = node('span', Array.from(person.name)[0] || '友', 'friend-seal');
    const label = node('div', '', 'friend-label');
    const hint = kind === 'incoming' ? '申请加你为好友' : kind === 'outgoing'
      ? '等待同意' : person.online ? '在线' : '离线';
    label.append(node('b', person.name), node('small', hint + '  ·  ' + format(person.id)));
    item.append(mark, label);
    const ask = type => () => send(type, { id: person.id });
    if (kind === 'incoming') item.append(action('忽略', ask('decline')), action('同意', ask('approve'), true));
    if (kind === 'outgoing') item.append(action('撤回', ask('withdraw')));
    if (kind === 'friend') {
      const go = action('邀请', () => {
        if (!(member(person.id)?.online && (available() || hosting()))) return;
        panel.close();
        invite(person.id);
      }, true);
      go.dataset.invite = person.id;
      go.disabled = !person.online || !(available() || hosting());
      if (person.online) item.classList.add('online');
      const more = action('···', () => {
        const cancel = action('取消', drawList);
        const remove = action('删除好友', ask('remove'));
        remove.className = 'friend-remove';
        go.replaceWith(cancel);
        more.replaceWith(remove);
        cancel.focus();
      });
      more.setAttribute('aria-label', '管理好友 ' + person.name);
      item.append(go, more);
    }
    return item;
  }
  const member = id => state?.friends.find(p => p.id === id);
  function drawList() {
    list.replaceChildren();
    count.hidden = !state;
    if (!state) {
      list.append(node('p', retrying ? '正在连接好友服务。单机和手动邀请不受影响。' : '上线后可查看好友和邀请。', 'friend-empty'));
      return;
    }
    const { friends, incoming, outgoing } = state;
    const online = friends.filter(p => p.online).length;
    count.textContent = incoming.length ? '+' + incoming.length : String(online);
    count.classList.toggle('request', !!incoming.length);
    const requests = [...incoming.map(f => row(f, 'incoming')), ...outgoing.map(f => row(f, 'outgoing'))];
    if (requests.length) list.append(node('h3', '好友申请'), ...requests);
    list.append(node('h3', '我的好友  ·  ' + online + ' / ' + friends.length + ' 在线'));
    if (!friends.length) list.append(node('p', '首次互加只需一人填写好友号，对方同意即可。', 'friend-empty'));
    else {
      if (available()) list.append(node('p', '点「邀请」将按当前地图创建公网房间。', 'friend-hint'));
      else if (!hosting()) list.append(node('p', '请在大厅或自己创建的临时公网房间里邀请。', 'friend-hint'));
      for (const f of [...friends].sort((a, b) => Number(b.online) - Number(a.online))) list.append(row(f, 'friend'));
    }
  }

  function accountStatus(text) {
    status.textContent = text;
    status.classList.toggle('online', !!state);
    power.textContent = state || retrying ? '下线' : '上线';
    account.disabled = $('friend-save').disabled = $('friend-copy').disabled = !state;
    $('friend-add').querySelector('button').disabled = !state;
    number.textContent = state ? format(state.self.id) : '—';
    drawList();
  }
  function disconnected(text) {
    state = undefined;
    retrying = text.startsWith('正在连接') || text.includes('重连');
    for (const token of invitations.keys()) clear(token);
    accountStatus(text);
  }
  function receive(msg) {
    if (msg.type === 'state') {
      state = msg;
      retrying = false;
      if (!previousName || previousName !== state.self.name) {
        if (!player.value.trim() || player.value === '玩家' || player.value === previousName) player.value = state.self.name;
        account.value = previousName = state.self.name;
      }
      accountStatus('在线');
      const latest = state.incoming.at(-1);
      if (latest && latest.id !== lastRequest && !panel.open) show(latest.name + ' 发来好友申请，请打开「好友」查看。');
      lastRequest = latest?.id;
      for (const [token, item] of invitations) if (!member(item.id)?.online) clear(token);
    } else if (msg.type === 'knock' && member(msg.id)) {
      for (const [token, item] of invitations) if (item.id === msg.id) clear(token);
      invitations.set(msg.token, { id: msg.id, token: msg.token, name: member(msg.id).name,
        expiry: setTimeout(() => clear(msg.token), 90000) });
      drawToast();
    } else if (msg.type === 'join') {
      // A server response alone is never permission to enter a game.
      if (!accepting || accepting !== msg.token || invitations.get(msg.token)?.id !== msg.id) return;
      clear(msg.token);
      if (!available() || !member(msg.id)) return show('无法加入，请先退出当前房间。', true);
      if (panel.open) panel.close();
      join(msg.invite);
    } else if (msg.type === 'revoke') clear(msg.token);
    else if (msg.type === 'notice' || msg.type === 'error') {
      if (msg.type === 'error' && accepting) clear(accepting);
      show(msg.message, msg.type === 'error');
    }
  }

  trigger.addEventListener('click', () => {
    if (panel.open) return;
    if (!state && !retrying && !power.dataset.offline) session.connect();
    panel.showModal();
    drawToast();
    drawList();
  });
  power.addEventListener('click', () => {
    if (state || retrying) {
      power.dataset.offline = 'yes';
      session.offline();
    } else {
      delete power.dataset.offline;
      session.connect();
    }
  });
  $('friend-close').addEventListener('click', () => panel.close());
  panel.addEventListener('close', () => { drawToast(); trigger.focus(); });
  $('friend-alias').addEventListener('submit', e => {
    e.preventDefault();
    if (!account.value.trim()) return show('请填写昵称。', true);
    if (account.value.trim() === previousName) { account.select(); return; }
    send('rename', { name: account.value.trim() });
  });
  $('friend-add').addEventListener('submit', e => {
    e.preventDefault();
    const id = code.value.replace(/[\s-]/g, '');
    if (!/^\d{10}$/.test(id)) return show('请输入 10 位数字好友号。', true);
    if (id === state?.self.id) return show('这是你自己的好友号。', true);
    if (send('add', { id })) code.value = '';
  });
  $('friend-copy').addEventListener('click', async () => {
    if (!state) return;
    try { await navigator.clipboard.writeText(state.self.id); show('已复制好友号。'); }
    catch { show('可直接选中好友号，按 Ctrl+C 复制。'); }
  });
  session.restore();
  return {
    offer(id, value) {
      if (!member(id)?.online || !value) return show('邀请未送达，请确认好友在线后重试。', true);
      send('invite', { id, invite: value });
    },
    cancel() { if (state) session.send('cancel'); },
    refresh() { if (invitations.size) drawToast(); if (panel.open) drawList(); },
  };
}
