// Hegemony (TASK-256/259 HUD, main agent): the race to an economic or a diplomatic hegemony, made visible.
// A chip beside the crown fills two hairlines with this seat's standing; a banner under the bar names the
// clock closest to running out (the browser client's #victory-countdown, ported); the chip or the banner
// opens a ledger with the targets, the seat's standing and every running clock.
//
// In: state.hegemonyProgress = { economy: { guardedTradeRoutes, wealth, heldTicks }, diplomacy:
//       { controlledRegions, totalRegions } } and state.hegemony = { targets: { routes, wealth,
//       economyHold, regionPermille, diplomacyHold }, clocks: [{ playerId, civ, relation: own|ally|enemy,
//       economy?, diplomacy? }] }, clocks in ticks left. A map without hegemony sends neither.

const TPS = 20;
const ROUTE = { economy: '经济称霸', diplomacy: '外交称霸' };
const WHO = { own: '我方', ally: '盟友', enemy: '敌方' };
const HINT = {
  own: '守住到期即胜。',
  ally: '盟友到期，我方同胜。',
  enemy: { economy: '袭扰其商路或压低其库存可以打断。', diplomacy: '夺回其控制的地区可以打断。' },
};
const TONE_RANK = { enemy: 0, own: 1, ally: 2 };

const clockOf = ticks => {
  const s = Math.max(0, Math.ceil(ticks / TPS));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
};
const share = (have, need) => (need > 0 ? Math.min(1, Math.max(0, have / need)) : 0);

export function createHegemony({ esc, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('hegemony-chip'), banner = $('victory-countdown'), ledger = $('hegemony-ledger');
  let state = null;

  // Every running clock, one row per seat and route, the nearest deadline first; enemies win ties.
  function clocks() {
    const rows = [];
    if (state?.outcome) return rows;   // the match is decided; the clocks stopped meaning anything
    for (const c of state?.hegemony?.clocks ?? []) {
      for (const route of ['economy', 'diplomacy']) {
        if (Number.isFinite(c[route])) rows.push({ ...c, route, left: c[route] });
      }
    }
    return rows.sort((a, b) => a.left - b.left || TONE_RANK[a.relation] - TONE_RANK[b.relation]);
  }

  function standing() {
    const t = state.hegemony.targets ?? {}, p = state.hegemonyProgress;
    const routes = p?.economy.guardedTradeRoutes ?? 0, wealth = p?.economy.wealth ?? 0;
    const held = p?.diplomacy.controlledRegions ?? 0, total = p?.diplomacy.totalRegions ?? 0;
    const needRegions = t.regionPermille ? Math.ceil(total * t.regionPermille / 1000) : 0;
    return {
      t, routes, wealth, held, total, needRegions,
      economy: Math.min(share(routes, t.routes), share(wealth, t.wealth)),
      diplomacy: share(held, needRegions),
    };
  }

  function renderChip(s, rows) {
    chip.style.setProperty('--economy', s.economy.toFixed(3));
    chip.style.setProperty('--diplomacy', s.diplomacy.toFixed(3));
    chip.dataset.tone = rows[0]?.relation ?? '';
    chip.title = `霸业 · 经济 ${Math.round(s.economy * 100)}% · 外交 ${Math.round(s.diplomacy * 100)}%`;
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
  // Regions are few and whole: one cell each, the cells we hold filled, the target cell marked.
  const cells = (held, total, need) => `<div class="heg-line">
      <span>实控地区<i>（共 ${total} 个）</i></span><b>${held}<i> / ${need}</i></b>
      <span class="heg-cells">${Array.from({ length: total }, (_, i) =>
        `<i class="${i < held ? 'on' : ''}${i === need - 1 ? ' goal' : ''}"></i>`).join('')}</span></div>`;

  function renderLedger(s, rows) {
    if (ledger.hidden) return;
    const { t } = s;
    const route = (key, body, hold) => `<section class="heg-route" data-route="${key}">
        <div class="heg-route-head"><h3>${ROUTE[key]}</h3><span>达成后守住 ${clockOf(hold ?? 0)}</span></div>${body}</section>`;
    const economy = t.routes || t.wealth ? route('economy',
      (t.routes ? meter('受护商路', s.routes, t.routes, ' 条') : '') + (t.wealth ? meter('库存合计', s.wealth, t.wealth) : ''),
      t.economyHold) : '';
    const diplomacy = t.regionPermille ? route('diplomacy', cells(s.held, s.total, s.needRegions), t.diplomacyHold) : '';
    const running = rows.length ? `<section class="heg-clocks"><h3>倒计时</h3><ul>${rows.map(r => `<li data-tone="${r.relation}">
        <span>${esc(r.relation === 'own' ? WHO.own : r.civ)}<small>${ROUTE[r.route]}</small></span><time>${clockOf(r.left)}</time>
        <p>${r.relation === 'enemy' ? HINT.enemy[r.route] : HINT[r.relation]}</p></li>`).join('')}</ul></section>`
      : '<p class="heg-quiet">目前没有国家进入称霸倒计时。</p>';
    const html = `<header><h2>霸业</h2><p>任一条路达成并守住到期，即以称霸取胜。</p></header>${economy}${diplomacy}${running}`;
    if (ledger.dataset.html !== html) { ledger.dataset.html = html; ledger.innerHTML = html; }
  }

  function toggle(open = ledger.hidden) {
    ledger.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) render(state);
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  banner.addEventListener('click', () => toggle(true));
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
