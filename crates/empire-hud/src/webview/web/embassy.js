import { sheetHeading } from './sheets.js';
// One bilateral audience. Numbers and preview text change independently;
// a simulation tick cannot take an order out from under a pressed pointer.
import { medal } from './field-icons.js';
import { seal } from './heraldry.js';
import { engraving } from './engraving.js';
import { civName, seatTitle } from './court.js';
import { hegemonyClocks } from './hegemony.js';
import { clock, fmt } from './realm-parts.js';
import { allianceReading, treatyTime, draftPeace, exchange, peaceReading, treatyRows } from './treaty.js';

const relation = { war: '交战中', peace: '和平共处', ally: '同盟', vassal: '我方藩属', overlord: '我方宗主' };
const types = { core_resource: '核心资源', strategic_pass: '要冲', rich_mine: '富矿',
  trade_chokepoint: '商路关口', neutral_city: '中立名城', sacred_site: '圣地' };
const goods = { core_resource: 'wood', strategic_pass: 'garrison', rich_mine: 'gold',
  trade_chokepoint: 'caravan', neutral_city: 'lobby', sacred_site: 'ministry' };
const terms = {
  peace: ['议和', 'laurel'], vassal: ['要求称臣', 'regent'], demand: ['劝降', 'scroll'],
  yield: ['我方投降', 'lowerFlag'], declare: ['宣战', 'swords'],
};
const icon = name => engraving('controls', name);
const seat = id => id == null ? 'var(--dim)' : `var(--team-${id % 8})`;
const leader = d => d.overlordId != null;
const wearinessRule = '厌战度超过 60 点，采集速度降低 10%';
const active = g => g.capture && (g.capture.contested || g.capture.progressPermille > 0);
const occupied = g => g.ownerPlayerId != null && g.controllerPlayerId != null && g.ownerPlayerId !== g.controllerPlayerId;
const share = g => Math.round((g.occupiedValuePermille ?? 1000) / 10);

export function embassy({ sheet, esc, send, onLayout }) {
  let state, visit, confirm, filter = 'focus', keyboard = false;
  let races = [], draftSignature;
  const danger = id => races.find(c => c.playerId === id && c.relation === 'enemy');
  const deadline = id => danger(id)?.left ?? Infinity;
  const find = q => sheet.querySelector(q);
  const readOnly = () => state.review || state.observing || document.body.classList.contains('archive-read-only');
  const action = id => readOnly() ? undefined : state.actions?.find(a => a.id === id);
  const cache = new WeakMap();
  function update(node, html) {
    if (cache.get(node) === html || node.querySelector('button:active')) return;
    const key = node.contains(document.activeElement) && document.activeElement.dataset.key;
    cache.set(node, html);
    node.innerHTML = html;
    if (key) node.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
  }
  const text = (node, value) => { if (node.textContent !== value) node.textContent = value; };
  sheet.innerHTML = `${sheetHeading('列国', '<i></i><nav aria-label="选择国家"></nav>')}
    <section class="audience"></section>
    <section class="pact">
      <div class="realm-terms"></div>
      <p id="pact-advice"></p>
      <div id="peace-draft" hidden></div>
    </section>
    <section class="region-list">
      <header><h3>地区</h3><i></i><button data-filter="focus" data-ink="焦点地区" type="button">${icon('aim')}<b></b></button>
        <button data-filter="all" data-ink="全部已知地区" type="button">${icon('realms')}<b></b></button></header>
      <ul></ul>
    </section>`;
  const nav = find('nav'), audience = find('.audience'), orders = find('.realm-terms');
  const advice = find('#pact-advice'), draft = find('#peace-draft');
  const lands = find('.region-list'), rows = find('.region-list ul');
  const seatName = id => id === state.playerId ? '本国'
    : seatTitle(state.diplomacy, id, '无主');

  function delegation({ playerId, civId, civ }, mirror) {
    const side = playerId === state.playerId ? '本国' : mirror ? seatName(playerId) : '对方';
    return `<div class="legate" aria-label="${esc(side)}：${esc(civ)}">
      ${seal(civId, 48)}<b>${esc(civ)}</b>${mirror ? `<small>${esc(side)}</small>` : ''}
    </div>`;
  }

  function balance(key, mark, label, note) {
    const score = `<span data-score="${key}"><b></b><em></em></span>`;
    return `<div class="power-scale ${key}" role="group" aria-label="${label}" tabindex="0"
      data-key="${key}" data-ink="${note}" aria-description="${note}">${score}${icon(mark)}${score}</div>`;
  }

  function audienceFor(r) {
    const d = state.diplomacy;
    const status = r.defeated ? '已覆灭' : relation[r.relation] ?? '';
    const badge = r.defeated ? icon('lowerFlag') : medal(({ war: 'army', ally: 'banner',
      vassal: 'castle', overlord: 'crown' })[r.relation] ?? 'peace');
    const home = { playerId: state.playerId, civId: state.civId, civ: civName(state) || '本国' };
    const mirror = seatName(r.playerId) !== r.civ;
    update(audience, `<div class="delegation" role="group" aria-label="两国对照">
        ${delegation(home, mirror)}
        <div class="relation">${badge}<b>${status}</b></div>
        ${delegation(r, mirror)}
      </div>
      ${balance('power', 'regent', '国力', '国力对比 · 左为本国，右为对方')}
      ${balance('weariness', 'breach', '厌战度', wearinessRule)}
      <p class="deadline" hidden><span></span> <time></time></p>`);
    const draw = (key, ours, theirs, scale) => {
      const label = key === 'power' ? '国力' : '厌战度';
      audience.querySelectorAll(`[data-score="${key}"]`).forEach((el, i) => {
        const value = i ? theirs : ours;
        const n = i && r.defeated ? '—' : fmt(value);
        text(el.querySelector('b'), n);
        const pct = i && r.defeated || !scale ? 0 : Math.max(0, Math.min(100, value * 100 / scale));
        el.style.setProperty('--value', pct.toFixed(1) + '%');
        el.toggleAttribute('data-drained', key === 'weariness' && pct > 60);
        const description = (i ? '对方' : '本国') + label + ' ' + n;
        if (el.getAttribute('aria-label') !== description) el.setAttribute('aria-label', description);
      });
    };
    draw('power', d.power, r.power, Math.max(d.power, r.defeated ? 0 : r.power));
    draw('weariness', d.weariness, r.weariness, 100);
    // The first race already has the central alarm. Only surface a different opponent's here.
    const race = danger(visit);
    const warning = find('.deadline');
    warning.hidden = r.defeated || !race || (race === races[0] && !!state.hegemony.targets);
    if (!warning.hidden) {
      text(warning.querySelector('span'), race.route === 'battle' ? '距对方战场征服' : race.route === 'economy' ? '距对方经济称霸' : '距对方领土称霸');
      text(warning.querySelector('time'), clock(race.left));
    }
  }

  // The letter is a proposal, never a promise about what a rival will accept.
  function treaty(r) {
    const alliance = allianceReading(r);
    // The host offers only legal actions, including a return declaration when
    // neutral under attack. Do not infer those rights from the shared "war" title.
    const keys = r.defeated ? [] : [alliance.verb,'peace','vassal','demand','declare','yield'];
    // Keep the confirmation away from the original hit target. A second
    // click at the same spot must never surrender or break a peace.
    const choices = keys.flatMap(key => {
      const id = `terms/${r.playerId}/${key}`, a = action(id);
      if (!a || (confirm && confirm !== id)) return [];
      const pact = key === alliance.verb;
      const [label, mark] = pact ? [alliance.label, key === 'ally' ? 'shield' : 'cease'] : terms[key];
      if (pact && confirm === id && a.enabled) {
        return `<button type="button" data-withdraw data-key="${id}">${icon('close')}取消</button>
          <button type="button" class="${key === 'ally' ? 'send-peace' : 'grave'}" data-id="${id}"
            data-key="accept" aria-describedby="pact-advice">${icon(mark)}${alliance.commit}</button>`;
      }
      if (key === 'peace' && confirm === id && a.enabled) {
        return `<button type="button" data-withdraw data-key="${id}">${icon('close')}取消</button>
          <button type="button" class="send-peace" data-id="${id}" data-key="accept"
            aria-describedby="pact-advice peace-draft">${icon(mark)}送出和书</button>`;
      }
      if (confirm === id && a.enabled) {
        return `<button type="button" class="grave" data-id="${id}" data-key="accept"
            aria-describedby="pact-advice">${icon(mark)}${key === 'yield' ? '确认投降' : '确认宣战'}</button>
          <button type="button" data-withdraw data-key="${id}">${icon('close')}取消</button>`;
      }
      const grave = key === 'declare' || key === 'yield';
      const badge = { peace: 'peace', vassal: 'crown', demand: 'scroll' }[key];
      return `<button type="button" data-verb="${key}" data-key="${id}" aria-label="${esc(label)}" data-ink="${esc(label)}" aria-describedby="pact-advice"
        ${grave ? 'data-confirm' : pact || key === 'peace' ? 'data-review' : 'data-id'}="${id}" aria-disabled="${!a.enabled}">${badge ? medal(badge) : icon(mark)}${grave ? `<span>${key === 'yield' ? '投降' : '宣战'}</span>` : ''}</button>`;
    });
    const selected = confirm?.split('/').at(-1);
    const name = selected === alliance.verb ? alliance.label : terms[selected]?.[0];
    const review = confirm && name ? `<div class="pact-review">${seal(r.civId, 34)}<b>${esc(seatName(r.playerId))}</b>${esc(name)}</div>` : '';
    update(orders, review + choices.join(''));
    orders.hidden = !choices.length;
    draft.hidden = !confirm?.endsWith('/peace');
    if (!draft.hidden) {
      const o = draftPeace(state, r.playerId);
      const lands = exchange(state, o);
      const signature = JSON.stringify([o, lands]);
      if (draftSignature && draftSignature !== signature) {
        confirm = draftSignature = null;
        treaty(r);
        text(advice, '旗权或贡金已变，请重新查阅和书');
        return;
      }
      draftSignature = signature;
      const { intro, races, change } = peaceReading(state, r.playerId, lands);
      const clocks = races.length ? `<b>${esc(intro)}</b><span>${esc(races.join('　'))}</span>` : '';
      const warning = clocks || change ? `<small class="peace-risk">${clocks}${esc(change)}</small>` : '';
      const seal = `<div class="truce-duration">${medal('peace')}<b>停战 ${esc(treatyTime(state).duration)}</b><span>期间不得宣战</span></div>`;
      update(draft, seal + treatyRows(o, lands, esc, true) + warning);
    } else draftSignature = null;
    preview();
  }
  function preview() {
    const d = state?.diplomacy;
    const r = d?.rivals.find(c => c.playerId === visit);
    if (!r || sheet.hidden) return;
    // Use the same, fixed line for pointers and keys. A stationary mouse
    // over a different order must not override a keyboard preview.
    const target = keyboard ? find(':focus-visible') : find('button:hover, .power-scale.weariness:hover');
    const sel = orders.contains(target) ? target : null;
    const other = target?.dataset.visit && d.rivals.find(c => c.playerId === Number(target.dataset.visit));
    const key = confirm?.split('/').at(-1) ?? sel?.dataset.verb;
    const risk = deadline(visit);
    const { truce, duration } = treatyTime(state);
    const truceRisk = truce != null && risk <= truce && action(`terms/${visit}/peace`)?.enabled;
    const held = (owner, taker) => (state.regions ?? []).filter(g =>
      g.capture && g.ownerPlayerId === owner && g.controllerPlayerId === taker);
    const gains = held(visit, state.playerId), losses = held(state.playerId, visit);
    const names = list => list.length > 2 ? `${list[0].name}等 ${list.length} 地` : list.map(g => g.name).join('、');
    const lord = leader(d) ? `宗主　${seatName(d.overlordId)}` : '';
    const alliance = allianceReading(r);
    const overture = !r.defeated && action(`terms/${visit}/${alliance.verb}`)?.enabled && alliance.notice;
    let line = '', tone = '';
    if (confirm?.endsWith('/peace')) {
      line = '仅列目前所见，递交时以实际旗权为准';
    } else if (!confirm && target?.matches('.power-scale.weariness')) {
      line = wearinessRule;
    } else if (!confirm && other) {
      line = `${other.civ}${seatName(other.playerId) === other.civ ? '' : ' · ' + seatName(other.playerId)} · ${other.defeated ? '已覆灭' : relation[other.relation]}`;
      if (!other.defeated && other.theirAlly && !other.ourAlly) line += ' · 愿意结盟';
    } else if (sel?.getAttribute('aria-disabled') === 'true') {
      line = d.locked ? '外交锁定，仅可劝降或投降' : leader(d) || leader(r) ? '藩属不能独立缔约' : '当前不可缔约';
    } else if (key === alliance.verb) {
      line = alliance.hint; tone = key === 'neutral' && r.theirAlly ? 'grave' : 'risk';
    } else if (key === 'yield') {
      line = `若${seatName(r.playerId)}接受投降，本局战败`; tone = 'grave';
    } else if (key === 'declare') {
      line = r.relation === 'war' ? '我方也将视对方为敌，立即参战' : '结束和平，立即交战'; tone = 'grave';
    } else if (key === 'demand') {
      line = '对方接受后退出战局，库存归我方';
    } else if (key === 'vassal') {
      line = gains.length ? `${names(gains)}归我，恢复全额产出` : '对方若称臣，将随我方作战';
      if (d.uniteIfAccepted?.includes(visit)) line = '若按现状称臣，我方将统一' + (gains.length ? ' · ' + line : '');
    } else if (!key && overture) {
      line = overture; tone = 'risk';
    } else if (key === 'peace' || (!key && truceRisk)) {
      const cost = losses.length ? `须让出${names(losses)}` : '';
      line = [`停战 ${duration}`, cost, gains.length && `获得${names(gains)}`,
        truceRisk && '对方可能称霸'].filter(Boolean).join(' · ');
      if (cost || truceRisk) tone = 'risk';
    } else if (d.offers.some(o => o.from === visit)) line = '有国书待复';
    else if (r.defeated) line = '';
    else if (d.locked) line = '外交锁定';
    else if (gains.length && action(`terms/${visit}/vassal`)?.enabled) line = `称臣可得　${names(gains)}`;
    else if (losses.length && action(`terms/${visit}/peace`)?.enabled) line = `议和须让　${names(losses)}`;
    else line = lord || (leader(r) ? `宗主　${seatName(r.overlordId)}` : '');
    text(advice, line);
    if (advice.className !== tone) advice.className = tone;
  }
  sheet.addEventListener('mouseover', () => { keyboard = false; preview(); });
  sheet.addEventListener('focusin', e => { keyboard = e.target.matches(':focus-visible'); preview(); });
  for (const event of ['mouseleave','focusout']) sheet.addEventListener(event, () => queueMicrotask(preview));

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
    const kinds = [...new Set((g.values ?? []).map(v => v.kind).filter(k => Object.hasOwn(goods, k)))];
    const values = kinds.map(k => types[k]).join('、');
    const owner = held == null ? '无主' : seatName(held);
    const action = cap?.contested ? '争夺' : cap?.playerId === g.ownerPlayerId ? '收回' : '夺旗';
    const taking = !cap ? '' : cap.progressPermille > 0 ? `${action} ${Math.max(1, Math.floor(cap.progressPermille / 10))}%` : '争夺中';
    const status = !g.capture ? `旧报 · ${owner}` : taking || (occ ? owner + '占领' : owner);
    const high = g.capture && held === state.playerId;
    const note = occ ? `归属 ${seatName(g.ownerPlayerId)} · 产出与计分 ${share(g)}%` : '';
    const help = occ ? `${status}，${note}，撤军后归还原主` : status;
    const label = [g.name, values, help].filter(Boolean).join('，');
    return `<li><button type="button" data-key="${esc(g.id)}" data-jump="${g.captureTile.x},${g.captureTile.y}"
      data-kind="${!g.capture ? 'old' : cap ? 'taking' : high ? 'own' : 'other'}" data-ink="${esc(label)}" aria-label="定位${esc(label)}"
      style="--seat:${seat(held)};--title:${seat(occ ? g.ownerPlayerId : held)}">
      ${icon('pennon')}<span class="region-name">${esc(g.name)}</span>
      <span class="region-note">${kinds.map(k => icon(goods[k])).join('')}</span><span class="region-owner">${esc(status)}</span>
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
      const n = String(focus ? busy.length : all.length);
      text(b.querySelector('b'), n);
      const label = b.dataset.ink + ' ' + n;
      if (b.getAttribute('aria-label') !== label) b.setAttribute('aria-label', label);
    }
    update(rows, (current === 'focus' ? busy : all).map(land).join(''));
  }
  function render(next) {
    if (sheet.hidden) return;
    if (state?.playerId !== next.playerId) { visit = null; confirm = null; }
    const previous = state?.diplomacy.rivals.find(c => c.playerId === visit);
    state = next;
    races = hegemonyClocks(state);
    const rivals = state.diplomacy.rivals;
    const rank = r => r.defeated ? 3 : r.relation === 'war' ? 0 : 1;
    const first = rivals.slice().sort((a,b) => rank(a) - rank(b)
      || deadline(a.playerId) - deadline(b.playerId))[0];
    const r = rivals.find(c => c.playerId === visit) ?? first;
    // A withdrawal can become a breakup while the pointer is down. Review
    // the new situation instead of recycling an old confirmation.
    if (confirm && previous && r && (previous.relation !== r.relation ||
        previous.ourAlly !== r.ourAlly || previous.theirAlly !== r.theirAlly)) confirm = null;
    if (confirm && (!action(confirm)?.enabled || r?.defeated)) confirm = null;
    if (visit !== r?.playerId) { visit = r?.playerId; confirm = null; }
    nav.hidden = rivals.length < 2;
    if (!nav.hidden) update(nav, rivals.map(c => {
      const name = seatName(c.playerId);
      const same = name !== c.civ;
      const seat = same ? '<b aria-hidden="true">' + (c.playerId + 1) + '</b>' : '';
      const invite = !c.defeated && c.theirAlly && !c.ourAlly && action(`terms/${c.playerId}/ally`)?.enabled;
      const title = (same ? c.civ + ' · ' + name : name) + (invite ? ' · 愿意结盟' : '');
      return `<button type="button" data-visit="${c.playerId}" data-key="${c.playerId}" ${invite ? 'data-invite' : ''}
        data-ink="${esc(title)}" aria-label="${esc(title)}" aria-pressed="${c === r}">${seal(c.civId,24)}${seat}</button>`;
    }).join(''));
    audience.hidden = !r;
    orders.parentElement.hidden = !r || readOnly();
    if (r) { audienceFor(r); treaty(r); }
    territory();
  }
  sheet.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || b.getAttribute('aria-disabled') === 'true') return;
    const d = b.dataset;
    if (d.jump) {
      if (confirm) dismiss();
      const [x,y] = d.jump.split(',').map(Number);
      send({ type: 'jump', x: x + .5, y: y + .5 });
      return;
    }
    if ('close' in d) { close(); return; }
    if (d.visit) { visit = Number(d.visit); confirm = null; }
    if (d.filter) { filter = d.filter; rows.scrollTop = 0; confirm = null; }
    if (d.confirm || d.review) confirm = d.confirm ?? d.review;
    if ('withdraw' in d) confirm = null;
    if (d.id && action(d.id)?.enabled && Number(d.id.split('/')[1]) === visit) {
      if (['yield','declare','peace','ally','neutral'].includes(d.id.split('/')[2]) && confirm !== d.id) return;
      send({ type:'action', actionId: d.id });
      confirm = null;
    }
    render(state);
    onLayout();
  });
  sheet.addEventListener('keydown', e => {
    const b = e.target.closest('button');
    if (!b || e.altKey || e.ctrlKey || e.metaKey) return;
    const list = b.hasAttribute('data-jump');
    const step = (list ? { ArrowUp: -1, ArrowDown: 1 } : { ArrowLeft: -1, ArrowRight: 1 })[e.key];
    const edge = list && (e.key === 'Home' || e.key === 'End');
    if (!step && !edge) return;
    const group = b.closest('nav, .realm-terms, .region-list header, ul');
    if (!group) return;
    const items = [...group.querySelectorAll('button:not([hidden])')];
    const index = items.indexOf(b) + step;
    const next = edge ? items.at(e.key === 'Home' ? 0 : -1)
      : items[list ? (index + items.length) % items.length : index];
    e.preventDefault();
    next?.focus();
  });
  function close() {
    const chip = document.getElementById('realms-chip');
    const restore = sheet.contains(document.activeElement);
    sheet.hidden = true;
    chip.setAttribute('aria-expanded', 'false');
    if (restore) chip.focus({ preventScroll: true });
    onLayout();
  }
  function dismiss() {
    if (sheet.hidden) return false;
    if (confirm) {
      confirm = null;
      treaty(state.diplomacy.rivals.find(c => c.playerId === visit));
      onLayout();
    } else close();
    return true;
  }
  return { render, dismiss, open(next) { visit = null; confirm = null; filter = 'focus'; rows.scrollTop = 0; render(next); } };
}
