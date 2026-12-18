// The roster is the selection, not a second local selection model. Only the
// next host state confirms a narrow, a reinforcement or the loss of a member.
const RALLY = {
  wavering: '动摇 · 向敌军反方向移动约一格，稳住阵脚',
  withdrawing: '整队后撤 · 拉开距离后再接战',
  routing: '溃退 · 暂时无法进攻，仍可指定撤离方向',
};
const STATUS = { idle: '待命', moving: '行军', engaged: '交战', charging: '冲锋', braced: '架枪', charge_blocked: '冲锋受阻', wavering: '动摇', withdrawing: '整队后撤', routing: '溃退' };
const SHAPE = { box: '方阵', staggered: '错列', line: '横列', flank: '两翼' };
const hp = unit => Math.round(unit.hpPermille / 10);
const low = unit => hp(unit) <= 28;

function groupSelection(state) {
  const byId = new Map((state.regiments ?? []).map(r => [r.id, r]));
  const groups = new Map();
  for (const item of state.selection) {
    const own = item.ownerId === state.playerId;
    const unit = item.kind === 'unit';
    // Same partition as the native selection filter: an independent unit of
    // the same type as a regiment never becomes part of that regiment.
    const id = own && unit ? item.regimentId : null;
    const key = `${item.ownerId}:${item.kind}:${id != null ? 'r/' + id : 'd/' + item.defId}`;
    if (!groups.has(key)) groups.set(key, { own, unit, id, regiment: byId.get(id), items: [] });
    groups.get(key).items.push(item);
  }
  // Regiment IDs identify the first soldier, not a player-facing squad
  // number. Distinguish repeated types by their position in this roster.
  const repeated = new Map();
  for (const group of groups.values()) {
    const type = group.items[0].defId;
    if (!repeated.has(type)) repeated.set(type, []);
    repeated.get(type).push(group);
  }
  for (const same of repeated.values()) {
    if (same.length > 1) same.forEach((g, i) => { g.number = i + 1; });
  }
  return [...groups.values()];
}

// One mark per soldier, including empty places. A crowd of independent units
// uses a single average bar rather than a tangle of subpixel hairlines.
function marks(items, size, average) {
  const values = size <= 16 ? items.map(hp) : [average];
  const meter = values.map(n => `<i class="${n <= 28 ? 'crit' : n <= 55 ? 'warn' : ''}" style="--hp:${n}%"></i>`).join('');
  return meter + (size <= 16 ? '<i class="vacant"></i>'.repeat(Math.max(0, size - values.length)) : '');
}

export function createRoster({ hudIcon, portrait, nameOf, esc, put, putHtml, send, resources }) {
  const grid = document.getElementById('sel-grid');
  const list = document.getElementById('roster-rows');
  const dock = document.getElementById('orders-dock');
  const hint = document.getElementById('roster-hint');
  const title = document.getElementById('sel-title');
  const sub = document.getElementById('sel-sub');
  const orders = new Set();
  let groups = [], guide = '', hovered;

  list.addEventListener('click', event => {
    const button = event.target.closest('[data-narrow], [data-locate]');
    if (!button) return;
    const group = groups[button.closest('.roster-row').dataset.index];
    if (!group?.own || !group.unit) return;
    if (button.hasAttribute('data-narrow') && groups.length > 1) {
      send({ type: 'narrow', entityId: group.items[0].entityId });
    } else if (button.hasAttribute('data-locate') && group.regiment) {
      const { x, y } = group.regiment.center;
      send({ type: 'jump', x: x / 1000, y: y / 1000 });
    }
  });

  function explain() {
    const focus = list.contains(document.activeElement) ? document.activeElement : null;
    const tip = hovered?.isConnected && hovered.dataset.tip || focus?.dataset.tip;
    put(hint, grid.classList.contains('one-type') ? guide : tip || guide);
  }
  list.addEventListener('mouseover', event => {
    hovered = event.target.closest('[data-tip]');
    explain();
  });
  list.addEventListener('mouseleave', () => { hovered = null; explain(); });
  list.addEventListener('focusin', explain);
  list.addEventListener('focusout', () => put(hint, guide));

  function layout(g, i) {
    const first = g.items[0];
    const tag = g.narrow ? 'button' : 'div';
    const badge = first.camp ? portrait(first.camp.buildingDefId, 'building') : portrait(first.defId, first.kind);
    const locate = g.regiment ? `<button type="button" class="roster-locate" data-locate="${g.id}">${hudIcon('signalPin')}</button>` : '';
    const slot = g.id != null ? '<span class="roster-slot"></span>' : '';
    return `<div class="roster-row" role="listitem" data-index="${i}" data-def="${esc(first.defId)}"${g.id != null ? ' data-regiment="' + g.id + '"' : ''}>
      <${tag} class="roster-identity"${g.narrow ? ' type="button"' : ' tabindex="0" aria-describedby="roster-hint"'}>
        <span class="roster-face">${badge}</span>
        <span class="roster-name"></span><span class="roster-count"></span>
        <span class="roster-hp" aria-hidden="true"></span><span class="roster-state"></span>
      </${tag}>${locate}${slot}</div>`;
  }

  function detail(el, label, tip) {
    el.dataset.tip = tip;
    el.setAttribute('aria-label', label + '，' + tip);
  }

  function updateRow(row, g) {
    const { items, regiment, order } = g, first = items[0];
    const name = nameOf(first.camp?.buildingDefId ?? first.defId);
    const count = items.length;
    const size = regiment?.size ?? count;
    const health = Math.round(items.reduce((total, e) => total + e.hpPermille, 0) / (10 * count));
    const crit = items.filter(low).length;
    const progress = items.filter(e => e.buildPermille < 1000).length;
    const identity = row.querySelector('.roster-identity');
    const quantity = regiment ? `${count} / ${size}` : `× ${count}`;
    const tag = g.number ? `${name}·${g.number}` : name;
    const summary = `${tag} ${quantity}`;
    const injured = crit ? `重伤 ${crit}` : '';
    const formation = regiment ? SHAPE[regiment.formation] : '';
    const status = !g.own ? '非己方' : regiment ? STATUS[regiment.state]
      : progress ? `在建 ${progress}` : g.unit ? injured : '';
    const life = `生命 ${health}%`;
    identity.classList.toggle('long-name', tag.length > 4);
    identity.toggleAttribute('data-full', items.every(item => item.hpPermille === 1000) && !status);
    put(row.querySelector('.roster-name'), tag);
    const lineup = grid.classList.contains('lineup');
    put(row.querySelector('.roster-count'), lineup ? String(count) : quantity);
    putHtml(row.querySelector('.roster-hp'), marks(items, size, health));
    const reading = grid.classList.contains('one-type') ? health + '%' : life;
    put(row.querySelector('.roster-state'), [formation, status].filter(Boolean).join(' · ') || reading);
    row.classList.toggle('at-risk', crit > 0 || !!(g.own && RALLY[regiment?.state]));
    if (g.narrow) identity.dataset.narrow = first.entityId;
    const action = g.narrow ? '只选' + tag : tag;
    if (lineup) {
      detail(identity, '只选' + summary, [tag, health + '%', injured].filter(Boolean).join(' · '));
    } else {
      const rally = g.own && RALLY[regiment?.state];
      const stats = rally ? [rally] : [action, '平均' + life, g.unit ? injured : ''].filter(Boolean);
      detail(identity, [summary, status, formation].filter(Boolean).join('，'), stats.join(' · '));
    }
    if (regiment) detail(row.querySelector('.roster-locate'), '定位' + summary, '镜头移到这支编队，不改变选择');
    // A casualty can add a command in the middle of a long roster. Do not
    // replace other rows or pull the player's scrollbar back up.
    if (g.id != null) putHtml(row.querySelector('.roster-slot'), order
      ? `<button type="button" class="roster-fill" data-id="${esc(order.id)}">补员<kbd></kbd></button>`
      : regiment && count === size ? '<span class="roster-complete">满编</span>' : '');
    if (order) {
      const button = row.querySelector('.roster-fill');
      const cost = Object.entries(resources).filter(([k]) => order.cost?.[k] > 0)
        .map(([k, label]) => order.cost[k] + ' ' + label).join(' · ');
      const tip = order.enabled ? [tag + '补员', cost].filter(Boolean).join(' · ')
        : '暂不可补员 · 整队靠近兵营，检查资源和人口';
      button.setAttribute('aria-disabled', String(!order.enabled));
      if (order.enabled && order.hotkey) button.setAttribute('aria-keyshortcuts', order.hotkey);
      else button.removeAttribute('aria-keyshortcuts');
      put(button.querySelector('kbd'), order.enabled ? order.hotkey ?? '' : '');
      detail(button, summary + ' 补员', tip);
    }
  }

  function clear() {
    if (grid.hidden) return;
    grid.hidden = true;
    dock.style.removeProperty('--roster-lines');
    orders.clear();
    groups = [];
    hovered = null;
    putHtml(list, '');
  }

  function render(state) {
    const selected = state.selection;
    const buildings = selected.every(e => e.kind === 'building');
    const units = selected.every(e => e.kind === 'unit');
    const ours = selected.some(e => e.ownerId === state.playerId);
    const critical = selected.filter(low).length;
    const book = new Map(state.actions.map(action => [action.id, action]));
    // Attack-move is always available to a fighting selection unless the
    // whole command card is read-only. Civilian selections can lack it.
    const canNarrow = !state.defeated && !state.matchEnded && book.get('target/attack_move')?.enabled !== false;
    groups = groupSelection(state);
    orders.clear();
    for (const group of groups) {
      group.narrow = group.own && group.unit && groups.length > 1 && canNarrow;
      group.order = group.id != null && book.get('reinforce/' + group.id);
      if (group.order) orders.add(group.order.id);
    }
    grid.classList.toggle('one-type', groups.length === 1 && ours && units && groups[0].id == null);
    // Only replace the short list when every group has exactly one action.
    // Regiments keep their locate/reinforce controls and formation status.
    grid.classList.toggle('lineup', groups.length >= 2 && groups.length <= 5
      && groups.every(g => g.narrow && g.id == null && !g.items[0].camp));
    grid.hidden = false;
    dock.style.setProperty('--roster-lines', Math.min(4, groups.length));
    const squads = units && groups.every(g => g.regiment);
    const noun = buildings ? '座建筑' : squads ? '人' : units ? '个单位' : '个目标';
    put(title, `已选 ${selected.length} ${noun}`);
    const count = `${groups.length} ${squads ? '队' : '组'}`;
    const lowCount = critical ? `${units ? '重伤' : '危急'} ${critical}` : '';
    list.setAttribute('aria-label', [title.textContent, count, lowCount].filter(Boolean).join('，'));
    put(sub, [ours ? count : '非己方', lowCount].filter(Boolean).join(' · '));
    sub.className = 'faction-badge roster-summary' + (critical ? ' at-risk' : '');
    guide = groups.some(g => g.narrow) ? '点击只选该组  ·  Ctrl + 1–9 编组'
      : ours && canNarrow ? 'Ctrl + 1–9 编组  ·  双击数字定位' : '仅显示视野内的目标';
    if (ours && canNarrow) {
      const state = ['wavering', 'withdrawing', 'routing'].find(s => groups.some(g => g.own && g.regiment?.state === s));
      if (state) guide = RALLY[state];
    }
    // HP, costs and live coordinates never replace an in-flight click target.
    const html = groups.map(layout).join('');
    const changed = putHtml(list, html);
    if (changed) {
      hovered = null;
      list.scrollTop = 0;
    }
    groups.forEach((g, i) => updateRow(list.children[i], g));
    explain();
    return changed;
  }

  return { render, clear, orders };
}
