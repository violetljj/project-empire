// One bilateral audience. Numbers and preview text change independently;
// a simulation tick cannot take an order out from under a pressed pointer.
import { seal } from './heraldry.js';
import { engraving } from './engraving.js';
import { civName } from './court.js';
import { clock } from './realm-parts.js';

const relation = { war: '交战', peace: '和平', ally: '同盟', vassal: '我方藩属', overlord: '我方宗主' };
const types = { core_resource: '核心资源', strategic_pass: '要冲', rich_mine: '富矿',
  trade_chokepoint: '商路关口', neutral_city: '中立名城', sacred_site: '圣地' };
const terms = {
  peace: ['议和', 'laurel'], vassal: ['要求称臣', 'regent'], demand: ['劝降', 'scroll'],
  yield: ['请降', 'lowerFlag'], declare: ['宣战', 'swords'],
};
const figure = n => Number(n ?? 0).toLocaleString('zh-CN');
const icon = name => engraving('controls', name);
const seat = id => id == null ? 'var(--dim)' : `var(--team-${id % 8})`;
const leader = d => d.overlordId != null;
const danger = (s, id) => s.hegemony?.clocks?.find(c => c.playerId === id && c.relation === 'enemy');
const deadline = c => Math.min(c?.economy ?? Infinity, c?.diplomacy ?? Infinity);
const active = g => g.capture && (g.capture.contested || g.capture.progressPermille > 0);
const occupied = g => g.ownerPlayerId != null && g.controllerPlayerId != null && g.ownerPlayerId !== g.controllerPlayerId;
const share = g => Math.round((g.occupiedValuePermille ?? 1000) / 10);

export function embassy({ sheet, esc, send, onLayout, truce, ticks }) {
  let state, visit, confirm, filter = 'focus';
  const find = q => sheet.querySelector(q);
  const action = id => state.actions?.find(a => a.id === id);
  const cache = new WeakMap();
  function update(node, html) {
    if (cache.get(node) === html || node.querySelector('button:active')) return;
    const key = node.contains(document.activeElement) && document.activeElement.dataset.key;
    cache.set(node, html);
    node.innerHTML = html;
    if (key) node.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
  }
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };
  sheet.innerHTML = `<header class="legation"><h2>列国</h2><i></i><nav aria-label="选择国家"></nav>
      <button type="button" data-close aria-label="收起列国">${icon('close')}</button></header>
    <section class="audience"></section>
    <section class="pact">
      <div class="realm-terms"></div>
      <p id="pact-advice"></p>
    </section>
    <section class="region-list">
      <header><h3>地区</h3><i></i><button data-filter="focus" type="button">焦点</button>
        <button data-filter="all" type="button">全部</button></header>
      <ul></ul>
    </section>`;
  const nav = find('nav'), audience = find('.audience'), orders = find('.realm-terms');
  const advice = find('#pact-advice'), lands = find('.region-list'), rows = find('.region-list ul');
  const seatName = id => id === state.playerId ? '我方'
    : state.diplomacy.seats.find(c => c.playerId === id)?.civ ?? '无主';

  function side(civ, name, side) {
    return `<div class="party" data-side="${side}">${seal(civ, 58)}<h3>${esc(name)}</h3></div>`;
  }
  function audienceFor(r) {
    const d = state.diplomacy;
    const war = !r.defeated && r.relation === 'war';
    const status = r.defeated ? '已覆灭' : relation[r.relation] ?? '';
    update(audience, `${side(state.civId, civName(state) || '我方', 'own')}
      <div class="bond" data-war="${war}">${icon(war ? 'swords' : 'laurel')}<span>${status}</span></div>
      ${side(r.civId, r.civ, 'rival')}
      <b data-score="power"></b><span class="measure-name">国力</span><b data-score="power"></b>
      <b data-score="weariness"></b><span class="measure-name">厌战</span><b data-score="weariness"></b>`);
    for (const key of ['power','weariness']) {
      const [us, them] = audience.querySelectorAll(`[data-score="${key}"]`);
      text(us, figure(d[key]));
      text(them, r.defeated ? '—' : figure(r[key]));
      if (key === 'weariness') {
        us.classList.toggle('worn', d[key] >= 80);
        them.classList.toggle('worn', !r.defeated && r[key] >= 80);
      }
    }
  }

  // The letter is a proposal, never a promise about what a rival will accept.
  function treaty(r) {
    const keys = r.defeated ? [] : r.relation === 'war'
      ? ['peace','vassal','demand','yield'] : r.relation === 'peace' ? ['declare'] : [];
    // Keep the confirmation away from the original hit target. A second
    // click at the same spot must never surrender or break a peace.
    const choices = keys.flatMap(key => {
      const id = `terms/${r.playerId}/${key}`, a = action(id);
      if (!a || (confirm && confirm !== id)) return [];
      const [label, mark] = terms[key];
      if (confirm === id && a.enabled) {
        return `<button type="button" class="grave" data-id="${id}" data-key="accept"
            aria-describedby="pact-advice">${icon(mark)}确认${label}</button>
          <button type="button" data-withdraw data-key="${id}">${icon('close')}取消</button>`;
      }
      const grave = key === 'declare' || key === 'yield';
      return `<button type="button" data-verb="${key}" data-key="${id}" aria-describedby="pact-advice"
        ${grave ? 'data-confirm' : 'data-id'}="${id}" aria-disabled="${!a.enabled}">${icon(mark)}${label}</button>`;
    });
    update(orders, choices.join(''));
    orders.hidden = !choices.length;
    preview();
  }
  function preview() {
    const d = state?.diplomacy;
    const r = d?.rivals.find(c => c.playerId === visit);
    if (!r || sheet.hidden) return;
    const sel = orders.querySelector('button:hover') ?? orders.querySelector('button:focus-visible');
    const key = confirm?.split('/').at(-1) ?? sel?.dataset.verb;
    const risk = danger(state, visit)?.economy;
    const truceRisk = risk != null && risk <= truce * ticks * 60 && action(`terms/${visit}/peace`)?.enabled;
    const held = (owner, taker) => (state.regions ?? []).filter(g =>
      g.capture && g.ownerPlayerId === owner && g.controllerPlayerId === taker);
    const gains = held(visit, state.playerId), losses = held(state.playerId, visit);
    const names = list => list.length > 2 ? `${list[0].name}等 ${list.length} 地` : list.map(g => g.name).join('、');
    const lord = leader(d) ? `宗主　${seatName(d.overlordId)}` : '';
    let line = '', warn = false;
    if (sel?.getAttribute('aria-disabled') === 'true') {
      line = d.locked ? '外交锁定，仅可劝降或请降' : leader(d) || leader(r) ? '藩属不能独立缔约' : '当前不可缔约';
    } else if (key === 'yield') {
      line = '对方接受后，我方战败'; warn = true;
    } else if (key === 'declare') {
      line = '结束和平，立即交战'; warn = true;
    } else if (key === 'demand') {
      line = '对方投降后退出战局，库存归我方';
    } else if (key === 'vassal') {
      line = gains.length ? `对方称臣，${names(gains)}归我，恢复全额产出` : '对方成为藩属，随我方作战并纳贡';
    } else if (key === 'peace' || (!key && truceRisk)) {
      const cost = losses.length ? ` · 须让出${names(losses)}` : '';
      line = `议和停战 ${truce} 分钟${cost}${truceRisk ? '　距对方经济称霸 ' + clock(risk) : ''}`;
      warn = truceRisk || !!cost;
    } else if (d.offers.some(o => o.from === visit)) line = '有国书待复';
    else if (r.defeated) line = '';
    else if (d.locked) line = '外交锁定';
    else if (gains.length && action(`terms/${visit}/vassal`)?.enabled) line = `称臣可得　${names(gains)}`;
    else if (losses.length && action(`terms/${visit}/peace`)?.enabled) line = `议和须让　${names(losses)}`;
    else line = lord || (leader(r) ? `宗主　${seatName(r.overlordId)}` : '');
    text(advice, line);
    advice.classList.toggle('risk', warn);
  }
  for (const event of ['mouseover','focusin']) orders.addEventListener(event, preview);
  for (const event of ['mouseleave','focusout']) orders.addEventListener(event, () => queueMicrotask(preview));

  function priority(g) {
    if (!g.capture) return 4;
    if (active(g)) return 0;
    if (occupied(g) && [g.controllerPlayerId,g.ownerPlayerId].includes(state.playerId)) return 1;
    return g.controllerPlayerId === visit || g.ownerPlayerId === visit ? 2 : 3;
  }
  function land(g) {
    const held = g.controllerPlayerId ?? g.ownerPlayerId;
    const occ = !!g.capture && occupied(g);
    const cap = active(g) ? g.capture : null;
    const values = [...new Set((g.values ?? []).map(v => types[v.kind]).filter(Boolean))].join('、');
    const owner = held == null ? '无主' : seatName(held);
    const action = cap?.contested ? '争夺' : cap?.playerId === g.ownerPlayerId ? '收回' : '夺旗';
    const taking = !cap ? '' : cap.progressPermille > 0 ? `${action} ${Math.max(1, Math.floor(cap.progressPermille / 10))}%` : '争夺中';
    const status = !g.capture ? `旧报 · ${owner}` : taking || (occ ? owner + '占领' : owner);
    const high = g.capture && held === state.playerId;
    const note = occ ? `归属 ${seatName(g.ownerPlayerId)} · 产出与计分 ${share(g)}%` : '';
    const help = occ ? `${status}，${note}，撤军后归还原主` : status;
    return `<li><button type="button" data-key="${esc(g.id)}" data-jump="${g.captureTile.x},${g.captureTile.y}"
      data-kind="${!g.capture ? 'old' : cap ? 'taking' : high ? 'own' : 'other'}" aria-label="定位${esc(g.name)}，${esc(values)}，${esc(help)}"
      style="--seat:${seat(held)};--title:${seat(occ ? g.ownerPlayerId : held)}">
      ${icon('pennon')}<span class="region-name">${esc(g.name)}</span>
      <span class="region-note">${esc(values)}</span><span class="region-owner">${esc(status)}</span>
      ${note ? `<span class="region-reading">${esc(note)}</span>` : ''}${icon('locate')}</button></li>`;
  }
  function territory() {
    const all = (state.regions ?? []).slice().sort((a, b) => priority(a) - priority(b));
    const busy = all.filter(g => priority(g) < 2);
    lands.hidden = !all.length;
    if (lands.hidden) return;
    const current = busy.length && filter === 'focus' ? 'focus' : 'all';
    for (const b of lands.querySelectorAll('button[data-filter]')) {
      const focus = b.dataset.filter === 'focus';
      b.hidden = focus && !busy.length;
      const active = b.dataset.filter === current;
      if (b.getAttribute('aria-pressed') !== String(active)) b.setAttribute('aria-pressed', String(active));
      text(b, (focus ? '焦点 ' : '全部 ') + (focus ? busy.length : all.length));
    }
    update(rows, (current === 'focus' ? busy : all).map(land).join(''));
  }
  function render(next) {
    if (sheet.hidden) return;
    if (state?.playerId !== next.playerId) { visit = null; confirm = null; }
    state = next;
    const rivals = state.diplomacy.rivals;
    const rank = r => r.defeated ? 3 : r.relation === 'war' ? 0 : 1;
    const first = rivals.slice().sort((a,b) => rank(a) - rank(b)
      || deadline(danger(state, a.playerId)) - deadline(danger(state, b.playerId)))[0];
    const r = rivals.find(c => c.playerId === visit) ?? first;
    if (confirm && (!action(confirm)?.enabled || r?.defeated)) confirm = null;
    if (visit !== r?.playerId) { visit = r?.playerId; confirm = null; }
    nav.hidden = rivals.length < 2;
    if (!nav.hidden) update(nav, rivals.map(c => `<button type="button" data-visit="${c.playerId}" data-key="${c.playerId}"
      aria-label="${esc(c.civ)}" aria-pressed="${c === r}">${seal(c.civId,24)}</button>`).join(''));
    audience.hidden = !r;
    orders.parentElement.hidden = !r;
    if (r) { audienceFor(r); treaty(r); }
    territory();
  }
  sheet.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || b.getAttribute('aria-disabled') === 'true') return;
    const d = b.dataset;
    if (d.jump) {
      const [x,y] = d.jump.split(',').map(Number);
      send({ type: 'jump', x: x + .5, y: y + .5 });
      return;
    }
    if ('close' in d) { close(); return; }
    if (d.visit) { visit = Number(d.visit); confirm = null; }
    if (d.filter) { filter = d.filter; rows.scrollTop = 0; }
    if (d.confirm) confirm = d.confirm;
    if ('withdraw' in d) confirm = null;
    if (d.id && action(d.id)?.enabled && Number(d.id.split('/')[1]) === visit) {
      if (['yield','declare'].includes(d.id.split('/')[2]) && confirm !== d.id) return;
      send({ type:'action', actionId: d.id });
      confirm = null;
    }
    render(state);
    onLayout();
  });
  function close() {
    sheet.hidden = true;
    document.getElementById('realms-chip').setAttribute('aria-expanded', 'false');
    onLayout();
  }
  return { render, open(next) { visit = null; confirm = null; filter = 'focus'; rows.scrollTop = 0; render(next); } };
}
