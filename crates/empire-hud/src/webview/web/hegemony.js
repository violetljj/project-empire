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

const clockOf = ticks => {
  const s = Math.max(0, Math.ceil(ticks / TPS));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
};
const share = (have, need) => (need > 0 ? Math.min(1, Math.max(0, have / need)) : 0);

// A near miss (e.g. 13,999 / 14,000) must never be labelled 100%.
const progress = ratio => ratio >= 1 ? 100 : Math.min(99, Math.round(ratio * 100));
const units = milli => String(milli / 1000);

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
    };
  };
  const updateEconomy = section('[data-route="economy"]');
  const updateDiplomacy = section('[data-route="diplomacy"]');
  const updateClocks = section('.heg-clocks');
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
    return {
      t, routes, wealth, held, total, needRegions, bank, convened, noCaravan,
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

  function renderBanner(rows) {
    const first = rows[0];
    banner.hidden = !first;
    if (!first) return;
    banner.dataset.tone = first.relation;
    const who = first.relation === 'own' ? WHO.own : `${first.civ}`;
    const more = rows.length > 1 ? `<small>另有 ${rows.length - 1} 项</small>` : '';
    const html = `<span id="victory-objective">${esc(who)} · ${ROUTE[first.route]}</span>${more}<time id="victory-clock">${clockOf(first.left)}</time>`;
    if (banner.dataset.html !== html) { banner.dataset.html = html; banner.innerHTML = html; }
  }

  // One line of the ledger: a label, a figure against its target, and a hairline meter.
  const meter = (label, have, need, unit = '') => `<div class="heg-line">
      <span>${label}</span><b>${have.toLocaleString('zh-CN')}<i> / ${need.toLocaleString('zh-CN')}${unit}</i></b>
      <span class="heg-meter" style="--fill:${share(have, need).toFixed(3)}"></span></div>`;
  // Each segment is one region. The tick can lie *inside* a segment.
  const cells = (held, total, need) => `<div class="heg-line">
      <span>实控折算 <strong>${units(held)} 区</strong></span><b><i>目标</i> ${units(need)} 区</b>
      <span class="heg-cells">${Array.from({ length: total }, (_, i) =>
        `<i style="--fill:${share(held - i * 1000, 1000)}">${need > i * 1000 && need <= (i + 1) * 1000
          ? `<em style="left:${(need - i * 1000) / 10}%"></em>` : ''}</i>`).join('')}</span></div>`;

  function frontier(rows) {
    const me = state.playerId;
    const rival = rows.find(r => r.relation === 'enemy' && r.route === 'diplomacy')?.playerId;
    const links = (state.regions ?? []).flatMap((r, i) => {
      if (r.controllerPlayerId == null || me == null) return [];
      const own = r.controllerPlayerId === me;
      const lost = !own && r.ownerPlayerId === me;
      const threat = r.controllerPlayerId === rival;
      const occupation = own && r.occupiedValuePermille != null;
      if (!lost && !threat && !occupation) return [];
      const label = lost ? '失地' : threat ? '对手控制' : `占领 · 计 ${units(r.occupiedValuePermille)} 区`;
      return [{ priority: lost ? 0 : threat ? 1 : 2, html:
        `<button type="button" data-region="${i}" title="定位到${esc(r.name)}">${esc(r.name)}<span>${label} ↗</span></button>` }];
    });
    return links.sort((a, b) => a.priority - b.priority).slice(0, 2).map(r => r.html).join('');
  }

  function renderLedger(s, rows) {
    if (ledger.hidden) return;
    const { t } = s;
    const route = (key, body, hold, action = '连续维持') => `<div class="heg-route-head"><h3>${ROUTE[key]}</h3><span>${action} ${clockOf(hold)}</span></div>${body}`;
    const guidance = s.routes < t.routes ? '商车跨区通商，沿途各区都要控旗留兵。'
      : s.wealth < t.wealth ? `四项资源合计还差 ${(t.wealth - s.wealth).toLocaleString('zh-CN')}，留足库存。`
      : '保持通商，支出后库存也要达标。';
    const economy = s.noCaravan
      ? `<div class="heg-route-head"><h3>${ROUTE.economy}</h3><span>无商车</span></div>
         <p class="heg-guide">${t.regionPermille ? '夺旗控地，截击敌方商车。' : '截击敌方商车，打断通商。'}</p>`
      : t.routes || t.wealth ? route('economy',
      (t.routes ? meter('受护商路', s.routes, t.routes, ' 条') : '') + (t.wealth ? meter('库存合计', s.wealth, t.wealth) : '') +
      `<p class="heg-guide">${guidance}</p>`,
      t.economyHold) : '';
    const active = rows.some(r => r.route === 'diplomacy' && r.relation === 'own');
    const council = !t.councilTick ? '' : s.convened ? '会盟中 · 领先 1 秒计 2 秒'
      : clockOf(t.councilTick) + ' 会盟后，领先 1 秒计 2 秒';
    const claim = s.bank && !active && !state.outcome ? '进度回落中，夺旗重获领先。'
      : s.held >= s.needRegions && !active && !state.outcome ? '已达门槛，继续夺旗争取领先。'
      : `追平回退 ×1，落后或不足 ×${t.leadDecay}。`;
    const control = t.leadDecay ? `实控达 ${t.regionPermille / 10}% 且领先敌国。<br>${claim}`
      : `全图 ${s.total} 区，本国与藩属合计需达 ${t.regionPermille / 10}%。<br>占领地折算，签约割让后计全额。`;
    const adviceFor = r => r.route === 'diplomacy' && t.leadDecay
      ? '夺旗追平，让对手进度回落。' : HINT.enemy[r.route];
    const diplomacy = t.regionPermille ? route('diplomacy', cells(s.held, s.total, s.needRegions) +
      `<p class="heg-guide">${control}${council ? '<br>' + council : ''}</p>` +
      frontier(rows), t.diplomacyHold, t.leadDecay ? `进度 ${progress(s.diplomacy)}% · 目标` : '连续维持') : '';
    const running = rows.length ? `<h3>倒计时</h3><ul>${rows.map(r => `<li data-tone="${r.relation}">
        <span>${esc(r.relation === 'own' ? WHO.own : r.civ)}<small>${ROUTE[r.route]}</small></span><time>${clockOf(r.left)}</time>
        <p>${r.relation === 'enemy' ? adviceFor(r) : HINT[r.relation]}</p></li>`).join('')}</ul>`
      : '<p class="heg-quiet">目前没有国家进入称霸倒计时。</p>';
    updateEconomy(economy);
    updateDiplomacy(diplomacy);
    updateClocks(running);
  }

  function toggle(open = ledger.hidden) {
    ledger.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) render(state);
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
    if (!ledger.hidden && !e.target.closest('#hegemony-ledger, #hegemony-chip, #victory-countdown')) toggle(false);
  });

  function render(next) {
    state = next;
    const on = !!state?.hegemony?.targets;
    chip.hidden = !on;
    if (!on) { banner.hidden = true; if (!ledger.hidden) toggle(false); return; }
    const s = standing(), rows = clocks();
    renderChip(s, rows);
    renderBanner(rows);
    renderLedger(s, rows);
  }

  return { render, close: () => { if (!ledger.hidden) toggle(false); }, isOpen: () => !ledger.hidden };
}
