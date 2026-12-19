import { seal } from './heraldry.js';
import { clock as clockOf, fmt } from './realm-parts.js';

// Hegemony (TASK-256/259 HUD, main agent): the race to an economic or a diplomatic hegemony, made visible.
// A chip beside the crown fills two hairlines with this seat's standing; a banner under the bar names the
// clock closest to running out (the browser client's #victory-countdown, ported); the chip or the banner
// opens a ledger with the targets, the seat's standing and every running clock.
//
// In: state.hegemonyProgress = { economy: { guardedTradeRoutes, wealth, heldTicks }, diplomacy:
//       { controlledRegionMilli?, controlledRegions, totalRegions, heldTicks? } } and state.hegemony = { canTrade?, targets: { routes, wealth,
//       economyHold, regionPermille, diplomacyHold, leadDecay?, councilTick? }, clocks: [{ playerId, civ, relation: own|ally|enemy,
//       economy?, diplomacy? }] }, clocks in ticks left. A map without hegemony sends neither.

const TPS = 20;
const ROUTE = { economy: '经济称霸', diplomacy: '外交称霸' };
const WHO = { own: '我方', ally: '盟友', enemy: '敌方' };
const HINT = {
  own: '守住到期即胜。',
  ally: '盟友到期，我方同胜。',
  enemy: { economy: '袭扰其商路或压低其库存可以打断。', diplomacy: '夺回其控制的地区可以打断。' },
};

const share = (have, need) => (need > 0 ? Math.min(1, Math.max(0, have / need)) : 0);

// A near miss (e.g. 13,999 / 14,000) must never be labelled 100%.
const progress = ratio => ratio >= 1 ? 100 : Math.min(99, Math.round(ratio * 100));
const units = milli => String(milli / 1000);
const controlRace = t => t.regionPermille && t.diplomacyHold && !t.routes && !t.wealth;
// A missing capture report can mean fog, not a free point.
const openPoint = r => r.capture && r.controllerPlayerId == null && r.ownerPlayerId == null;
const openTradePost = r => openPoint(r) && r.values.some(v => v.kind === 'trade_chokepoint');

export function createHegemony({ esc, send, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('hegemony-chip'), banner = $('victory-countdown'), ledger = $('hegemony-ledger');
  // Keep a pressed map link alive as the treasury and clock tick independently.
  const section = selector => {
    const node = ledger.querySelector(selector);
    let previous;
    return html => {
      if (html === previous) return;
      node.hidden = !html;
      node.innerHTML = html;
      previous = html;
      return true;
    };
  };
  const economyRoute = ledger.querySelector('[data-route="economy"]');
  const updateBudget = section('.heg-budget');
  const updateWatch = section('.heg-watch');
  const updateDiplomacy = section('[data-route="diplomacy"]');
  const updateClocks = section('.heg-clocks');
  let timers = [];
  let state = null;

  // Every running clock, one row per seat and route, the nearest deadline first. Same-tick ties resolve in seat order, economy first.
  function clocks() {
    const rows = [];
    if (state?.outcome) return rows;   // the match is decided; the clocks stopped meaning anything
    for (const c of state?.hegemony?.clocks ?? []) {
      for (const route of ['economy', 'diplomacy']) {
        if (Number.isFinite(c[route])) rows.push({ ...c, route, left: c[route] });
      }
    }
    return rows.sort((a, b) => a.left - b.left || a.playerId - b.playerId || Number(a.route === 'diplomacy') - Number(b.route === 'diplomacy'));
  }

  function standing() {
    const t = state.hegemony.targets ?? {}, p = state.hegemonyProgress;
    const routes = p?.economy.guardedTradeRoutes ?? 0, wealth = p?.economy.wealth ?? 0;
    const total = p?.diplomacy.totalRegions ?? 0;
    // Old snapshots carried only whole regions. All new views use exactly
    // the same thousandths and denominator as the simulation.
    const held = p?.diplomacy.controlledRegionMilli ?? (p?.diplomacy.controlledRegions ?? 0) * 1000;
    const needRegions = total * (t.regionPermille ?? 0);
    // A tie can fill both control quotas without earning either seat any time.
    // Only banked credit measures progress. The projected clock includes future acceleration.
    const bank = p?.diplomacy.heldTicks ?? 0;
    const convened = t.councilTick && state.tick >= t.councilTick;
    // The race and hostile clocks are public. Only our own advice depends on the roster.
    const noCaravan = !!t.routes && state.hegemony.canTrade === false;
    // Capture is absent in fog. Only a completed leg of our own cart
    // marks a post, not every unguarded province that we control.
    const gap = !noCaravan && routes < t.routes && !state.matchEnded && !state.outcome && !state.defeated
      ? state.regions?.find(r => r.capture?.tradeGuarded === false) : undefined;
    return {
      t, routes, wealth, held, total, needRegions, bank, convened, noCaravan, gap,
      economy: t.routes || t.wealth ? Math.min(t.routes ? share(routes, t.routes) : 1,
        t.wealth ? share(wealth, t.wealth) : 1) : 0,
      diplomacy: t.leadDecay ? share(bank, t.diplomacyHold) : share(held, needRegions),
    };
  }

  function renderChip(s, rows) {
    chip.style.setProperty('--economy', String(s.economy));
    chip.style.setProperty('--diplomacy', String(s.diplomacy));
    chip.dataset.tone = rows[0]?.relation ?? '';
    const economy = s.noCaravan ? '无商车' : `经济 ${progress(s.economy)}%`;
    chip.setAttribute('aria-label', `霸业 · ${economy} · 外交 ${progress(s.diplomacy)}%`);
  }

  function renderBanner(rows, { t, gap, noCaravan, convened }) {
    const first = rows[0];
    const urgent = first?.relation === 'enemy' && first.left <= 60 * TPS;
    banner.dataset.urgent = String(urgent);
    banner.dataset.final = String(urgent && first.left <= 15 * TPS);
    if (urgent) banner.style.setProperty('--remaining', String(Math.max(0, first.left) / (60 * TPS)));
    if (!first && gap) {
      banner.hidden = false;
      banner.dataset.tone = '';
      const html = `<span id="victory-objective">护商 · ${esc(gap.name)}</span><small class="missing-watch">旗下缺守军</small>`;
      if (banner.dataset.html !== html) { banner.dataset.html = html; banner.innerHTML = html; }
      return;
    }
    if (!first) {
      // A visible trade crossing offers a second opening. Explored land
      // alone never tells us whether there are soldiers on its flag.
      const playing = !state.outcome && !state.matchEnded && !state.defeated;
      const trade = !noCaravan && t.routes && t.economyHold;
      const control = controlRace(t) || (noCaravan && t.regionPermille && t.diplomacyHold);
      const open = playing && (trade || control)
        ? (state.regions ?? []).filter(trade ? openTradePost : openPoint) : [];
      banner.hidden = open.length !== 1;
      if (!banner.hidden) {
        banner.dataset.tone = '';
        const goal = t.leadDecay ? (convened ? '领先进度 ×2' : '争取领先') : `守住 ${t.regionPermille / 10}% 地区`;
        const html = trade
          ? `<span id="victory-objective">护商 · ${esc(open[0].name)}</span><small>旗下驻军 · 商车跨区贸易</small>`
          : `<span id="victory-objective">争夺${esc(open[0].name)}</span><small>停兵夺旗 · ${goal}</small>`;
        if (banner.dataset.html !== html) { banner.dataset.html = html; banner.innerHTML = html; }
      }
      return;
    }
    banner.hidden = false;
    banner.dataset.tone = first.relation;
    const realm = state.diplomacy?.seats?.find(c => c.playerId === first.playerId);
    const crest = realm?.civId ?? state.diplomacy?.rivals?.find(c => c.playerId === first.playerId)?.civId
      ?? (first.playerId === state.playerId ? state.civId : undefined);
    const who = realm?.civ || first.civ || WHO[first.relation];
    const more = gap ? `<small class="missing-watch">${esc(gap.name)}缺守</small>` : rows.length > 1 ? `<small class="also-running">另有 ${rows.length - 1} 项</small>` : '';
    const task = controlRace(t) && first.route === 'diplomacy'
      ? (first.relation === 'enemy' ? '夺地打断' : '守住领地') : ROUTE[first.route];
    const html = `${crest ? seal(crest, 24) : ''}<span id="victory-objective">${esc(who)}</span>
      <small>${task}</small><time id="victory-clock">${clockOf(first.left)}</time>${more}`;
    if (banner.dataset.html !== html) { banner.dataset.html = html; banner.innerHTML = html; }
  }

  // One line of the ledger: a label, a figure against its target, and a hairline meter.
  const meter = (label, have, need, unit = '') => `<div class="heg-line">
      <span>${label}</span><b>${fmt(have)}<i>/${fmt(need)}${unit}</i></b>
      <span class="heg-meter" style="--fill:${share(have, need).toFixed(3)}"></span></div>`;
  // Each segment is one region. The tick can lie *inside* a segment.
  const cells = (held, total, need) => `<div class="heg-line">
      <span>实控折算 <strong>${units(held)} 区</strong></span><b><i>目标</i> ${units(need)} 区</b>
      <span class="heg-cells">${Array.from({ length: total }, (_, i) =>
        `<i style="--fill:${share(held - i * 1000, 1000)}">${need > i * 1000 && need <= (i + 1) * 1000
          ? `<em style="left:${(need - i * 1000) / 10}%"></em>` : ''}</i>`).join('')}</span></div>`;

  function frontier(rows, linked) {
    const me = state.playerId;
    const rival = rows.find(r => r.relation === 'enemy' && r.route === 'diplomacy')?.playerId;
    const links = (state.regions ?? []).flatMap((r, i) => {
      if (me == null || linked.has(r)) return [];
      if (openPoint(r)) {
        return [{ priority: 1, html:
          `<button type="button" data-region="${i}" title="定位到${esc(r.name)}">${esc(r.name)}<span>${r.capture.contested ? '争夺中' : '无主'} ↗</span></button>` }];
      }
      if (r.controllerPlayerId == null) return [];
      const own = r.controllerPlayerId === me;
      const lost = !own && r.ownerPlayerId === me;
      const threat = r.controllerPlayerId === rival;
      const occupation = own && r.occupiedValuePermille != null;
      if (!lost && !threat && !occupation) return [];
      const label = !r.capture ? '旧报 · 复探' : lost ? '失地' : threat ? '对手控制' : `占领 · 计 ${units(r.occupiedValuePermille)} 区`;
      return [{ priority: lost ? 0 : threat ? 1 : 2, html:
        `<button type="button" data-region="${i}" title="定位到${esc(r.name)}">${esc(r.name)}<span>${label} ↗</span></button>` }];
    });
    return links.sort((a, b) => a.priority - b.priority).slice(0, 2).map(r => r.html).join('');
  }

  // A public clock is not a route trace. Pick one place to scout among
  // reported posts only. An old report of our occupation may no longer hold.
  function tradeLead(row, linked) {
    if (row.relation !== 'enemy' || row.route !== 'economy' || !state.hegemony.targets.routes) return '';
    let best;
    for (const [i, r] of (state.regions ?? []).entries()) {
      if (linked.has(r)) continue;
      const held = r.controllerPlayerId === row.playerId;
      if (!held && (r.capture || r.ownerPlayerId !== row.playerId)) continue;
      const market = r.values.some(v => v.kind === 'neutral_city');
      if (!market && !r.values.some(v => v.kind === 'trade_chokepoint')) continue;
      // Prefer a trading post, then a pass; within each, favour a current report.
      const rank = (market ? 0 : 3) + (r.capture ? 0 : held ? 1 : 2);
      if (!best || rank < best.rank) best = { i, rank, r, market };
    }
    if (!best) return '';
    const { i, r, market } = best;
    linked.add(r);
    const search = r.capture ? '查探' : '旧报 · 复探';
    return `<button type="button" data-region="${i}" title="查看旗位，寻找过往商车。不是已确认的商路。">${esc(r.name)}<span>${search}${market ? '商驿' : '关口'} ↗</span></button>`;
  }

  function renderLedger(s, rows) {
    if (ledger.hidden) return;
    const { t, gap } = s;
    const route = (key, body, hold, action = '连续维持') => `<div class="heg-route-head"><h3>${ROUTE[key]}</h3><span>${action} ${clockOf(hold)}</span></div>${body}`;
    const queued = s.routes < t.routes && rows.some(r => r.relation === 'own' && r.route === 'economy');
    const repair = gap ? `<button type="button" data-region="${state.regions.indexOf(gap)}">${esc(gap.name)}<span>${gap.controllerPlayerId === state.playerId ? '驻军守旗' : '控旗留兵'} ↗</span></button>` : '';
    const guidance = gap ? '商路缺守。派兵到旗下，按 D 坚守。'
      : queued ? '商车短停，计时暂停。超过一秒会重新计时。'
      : s.routes < t.routes ? '选商车，右键其他地区的商驿或盟友市场。沿途各区都要控旗并留兵。'
      : s.wealth < t.wealth ? `四项资源合计还差 ${fmt(t.wealth - s.wealth)}，留足库存。`
      : '保持通商，支出后库存也要达标。';
    const economy = s.noCaravan
      ? `<div class="heg-route-head"><h3>${ROUTE.economy}</h3><span>无商车</span></div>
         <p class="heg-guide">${t.regionPermille ? '夺旗控地，截击敌方商车。' : '截击敌方商车，打断通商。'}</p>`
      : t.routes || t.wealth ? route('economy',
      (t.routes ? meter('受护商路', s.routes, t.routes, ' 条') : '') + (t.wealth ? meter('库存合计', s.wealth, t.wealth) : '') +
      `<p class="heg-guide">${guidance}</p>`,
      t.economyHold) : '';
    const advice = state.regions?.some(r => r.occupiedValuePermille != null && r.occupiedValuePermille < 1000)
      ? '占领地折算，签约割让后计全额。'
      : '排除敌军，留兵在旗下。只经过不算占领。';
    const active = rows.some(r => r.route === 'diplomacy' && r.relation === 'own');
    const council = !t.councilTick ? '' : s.convened ? '会盟中 · 领先 1 秒计 2 秒'
      : clockOf(t.councilTick) + ' 会盟后，领先 1 秒计 2 秒';
    const claim = s.bank && !active && !state.outcome ? '进度回落中，夺旗重获领先。'
      : s.held >= s.needRegions && !active && !state.outcome ? '已达门槛，继续夺旗争取领先。'
      : `追平回退 ×1，落后或不足 ×${t.leadDecay}。`;
    const control = t.leadDecay ? `实控达 ${t.regionPermille / 10}% 且领先敌国。<br>${claim}`
      : `全图 ${s.total} 区，本国与藩属合计需达 ${t.regionPermille / 10}%。<br>${advice}`;
    const adviceFor = r => r.route === 'diplomacy' && t.leadDecay
      ? '夺旗追平，让对手进度回落。' : HINT.enemy[r.route];
    const linked = new Set(gap ? [gap] : []);
    const running = rows.length ? `<h3>倒计时</h3><ul>${rows.map(r => `<li data-tone="${r.relation}">
        <span>${esc(r.relation === 'own' ? WHO.own : r.civ)}<small>${ROUTE[r.route]}</small></span><time></time>
        <p>${r.relation === 'enemy' ? adviceFor(r) : HINT[r.relation]}</p>${tradeLead(r, linked)}</li>`).join('')}</ul>`
      : '<p class="heg-quiet">目前没有国家进入称霸倒计时。</p>';
    const diplomacy = t.regionPermille ? route('diplomacy', cells(s.held, s.total, s.needRegions) +
      `<p class="heg-guide">${control}${council ? '<br>' + council : ''}</p>` +
      frontier(rows, linked), t.diplomacyHold, t.leadDecay ? `进度 ${progress(s.diplomacy)}% · 目标` : '连续维持') : '';
    economyRoute.hidden = !economy;
    updateBudget(economy);
    // A deposit between mouse-down and mouse-up must not remove the map link.
    updateWatch(repair);
    updateDiplomacy(diplomacy);
    // A ticking clock must not replace the reconnaissance button mid-click.
    if (updateClocks(running)) timers = ledger.querySelectorAll('.heg-clocks time');
    timers.forEach((node, i) => {
      const value = clockOf(rows[i].left);
      if (node.textContent !== value) node.textContent = value;
    });
  }

  function toggle(open = ledger.hidden) {
    ledger.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) {
      render(state);
      // The alarm should open on the deadline, not below a scroll fold.
      // Don't move controls under a pressed pointer when new clocks start.
      const deadlines = ledger.querySelector('.heg-clocks');
      if (timers.length) ledger.querySelector('header').after(deadlines);
      else ledger.append(deadlines);
      ledger.scrollTop = 0;
    }
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  banner.addEventListener('click', () => toggle(true));
  ledger.addEventListener('click', e => {
    const button = e.target.closest('button[data-region]');
    if (!button) return;
    const r = state.regions[Number(button.dataset.region)];
    send({ type: 'jump', x: r.captureTile.x, y: r.captureTile.y });
    toggle(false);
  });
  document.addEventListener('pointerdown', e => {
    if (!ledger.hidden && !e.target.closest('#hegemony-ledger, #hegemony-chip, #victory-countdown, #hud-alert-stack')) toggle(false);
  });

  function render(next) {
    state = next;
    const on = !!state?.hegemony?.targets;
    chip.hidden = !on;
    if (!on) { banner.hidden = true; if (!ledger.hidden) toggle(false); return; }
    const s = standing(), rows = clocks();
    renderChip(s, rows);
    renderBanner(rows, s);
    renderLedger(s, rows);
  }

  return { render, close: () => { if (!ledger.hidden) toggle(false); }, isOpen: () => !ledger.hidden };
}
