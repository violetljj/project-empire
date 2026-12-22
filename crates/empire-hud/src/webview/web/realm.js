import { closeSheet, openSheet, rulesHeading, toggleRules } from './sheets.js';
// The civilisation ledger (main agent, after TASK-270/272/273): every civilisation's own engine in one
// sheet under the bar, opened from a chip named for that engine (坊市, 商路, 名望, 神殿, 权谋, 工坊).
// It reads only what the state carries: a section appears when its mechanic has data, so no
// civilisation id is consulted. The bar gains the figures a player watches between glances: fame,
// arms in stock, wards completed, the sun's phase. Rows that name a place jump the camera to it.
//
// In: state.mechanics (DesktopHudMechanics), state.civMechanics (the local civilisation's rules),
//     state.places ({ entityId: [x, y] } in tiles), state.names, state.civId.
// Out: {type:'jump', x, y} in tiles.
import { facade } from './facades.js';
import { createParts, fmt, clock, wardReadout } from './realm-parts.js';
import { firstGain } from './realm-start.js';

// The lead mechanic names the chip and sets the sheet's opening line; the first one present wins.
const LEADS = [
  ['wards', '坊市', '同坊集齐一组建筑，即可获得加成。'],
  ['chain', '工坊', '用木轨连接矿脉与炉坊，消耗木材和矿石炼制甲械。'],
  ['solarPhase', '神殿', '献祭俘虏以加高神殿、晋升时代。日相影响献祭速度。'],
  ['mercenary', '商路', '市场相连成网，雇佣契约每轮更新。'],
  ['fame', '名望', '袭掠、击杀和英雄事迹积累名望，可晋升时代或召唤英雄。'],
  ['subvert', '权谋', '用金币收买敌军或议和。军区就地征兵，城防随时代加固。'],
];
const ORDER = ['wards', 'networks', 'chain', 'workshop', 'solar', 'temples', 'captives', 'mercenary', 'fame', 'veterans', 'subvert', 'districts'];
const LEAD_PART = { wards: 'wards', chain: 'chain', solarPhase: 'solar', mercenary: 'mercenary', fame: 'fame', subvert: 'subvert' };
const PHASE_ZH = { dawn: '黎明', noon: '正午', dusk: '黄昏', night: '长夜' };

export function createRealm({ esc, send, icon, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('realm-chip'), sheet = $('realm-sheet');
  const cells = { fame: $('res-fame'), arms: $('res-arms'), wards: $('res-wards'), sun: $('res-sun') };
  let state = null;
  const parts = createParts({
    esc, icon, names: () => state?.names ?? {}, context: () => state,
    frontage: tag => facade(tag, state.civId, state.age, 'hud-svg') ?? icon('buildings', tag),
  });

  const lead = () => {
    const m = state?.mechanics;
    return m && LEADS.find(([key]) => m[key] != null ||
      (key === 'mercenary' && state.civMechanics?.mercenary));
  };

  function renderChip() {
    const found = lead();
    chip.toggleAttribute('hidden', !found);
    if (!found) { if (!sheet.hidden) toggle(false); return; }
    const title = chip.querySelector('.realm-title');
    if (title.textContent !== found[1]) title.textContent = found[1];
    const measure = chip.querySelector('.measure:not([hidden])')?.dataset.tip ?? '';
    const label = [found[1], measure].filter(Boolean).join('，');
    if (chip.getAttribute('aria-label') !== label) chip.setAttribute('aria-label', label);
    if (!chip.hasAttribute('aria-describedby')) chip.setAttribute('aria-describedby', 'realm-note');
    const note = $('realm-note');
    const html = (measure ? `<strong>${esc(measure)}</strong>` : '') + `<span>${esc(found[2])}</span>`;
    if (note.innerHTML !== html) note.innerHTML = html;
    const alert = String(alerts() > 0);
    if (chip.dataset.alert !== alert) chip.dataset.alert = alert;
    if (!sheet.hidden) renderSheet();
  }

  // Distinguish a broken line (needs the player) from automatic cart replacement.
  function alerts() {
    const m = state.mechanics;
    const stalled = (m.chain?.foundries ?? []).filter(f => f.status === 'waiting_charcoal' || (!f.connectedArmory && f.arms > 0)).length
      + (m.rails ?? []).filter(r => ['no_track', 'depleted'].includes(r.status)).length;
    const held = (m.captives ?? []).filter(c => c.status === 'held').length;
    return stalled + held;
  }

  // Read the selected block against the recipes in place. Only the icons
  // and their existing captions change, so the target cannot slip away.
  function inspectWard(button) {
    const list = state?.mechanics?.wards;
    const ward = list?.[button?.dataset.ward];
    const tally = sheet.querySelector('[data-ward-tally]');
    if (tally) tally.textContent = wardReadout(ward ?? (list?.length === 1 ? list[0] : null), state?.settlement?.wardLimit);
    for (const tile of sheet.querySelectorAll('[data-piece]')) {
      if (!ward) { delete tile.dataset.stock; continue; }
      const present = ward.combinations.some(c => c.matchedTags.includes(tile.dataset.tag));
      tile.dataset.stock = present ? 'built' : 'missing';
    }
  }
  for (const event of ['pointerover', 'focusin']) sheet.addEventListener(event, e => {
    const button = e.target.closest('[data-ward]');
    if (button && !button.contains(e.relatedTarget)) inspectWard(button);
  });
  for (const event of ['pointerout', 'focusout']) sheet.addEventListener(event, e => {
    const button = e.target.closest('[data-ward]');
    if (button && !button.contains(e.relatedTarget)) inspectWard(sheet.querySelector(
      event === 'pointerout' ? '[data-ward]:focus-visible' : '[data-ward]:hover'));
  });

  function renderSheet() {
    const m = state.mechanics, r = state.civMechanics, places = state.places ?? {};
    const [key, title] = lead();
    const first = LEAD_PART[key];
    const advice = firstGain(state);
    const guide = advice && state.age !== 'imperial'
      ? `<p class="rl-brief sheet-rule"><strong>${esc(advice.title)}</strong>　${esc(advice.text)}</p>` : '';
    const body = guide + [first, ...ORDER.filter(k => k !== first)]
      .map(k => parts[k](m, r, places, k === first)).join('');
    if (sheet.dataset.title !== title) {
      sheet.dataset.title = title;
      sheet.innerHTML = `${rulesHeading(title)}
        <div class="sheet-scroll"></div>`;
    }
    const scroll = sheet.querySelector('.sheet-scroll');
    if (scroll.dataset.html === body || scroll.querySelector('button:active')) return;
    const focus = scroll.querySelector(':focus');
    const target = focus?.dataset.jump;
    const ward = scroll.querySelector('.rl-wardmap');
    const corner = ward && [ward.scrollLeft, ward.scrollTop];
    const piece = focus?.dataset.piece;
    const offset = scroll.scrollTop;
    scroll.dataset.html = body;
    scroll.innerHTML = body;
    scroll.scrollTop = offset;
    if (corner) scroll.querySelector('.rl-wardmap')?.scrollTo(...corner);
    if (target) scroll.querySelector(`[data-jump="${target}"]`)?.focus({ preventScroll: true });
    if (ward || scroll.querySelector('[data-ward]')) inspectWard(scroll.querySelector('[data-ward]:is(:hover,:focus-visible)'));
    if (piece) scroll.querySelector(`[data-piece="${piece}"]`)?.focus({ preventScroll: true });
  }

  function toggle(open = sheet.hidden) {
    sheet.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) { renderSheet(); openSheet(sheet, chip); sheet.querySelector('.sheet-scroll').scrollTop = 0; }
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  sheet.addEventListener('click', e => {
    if (e.target.closest('[data-disclose]')) return toggleRules(sheet, onLayout);
    if (e.target.closest('[data-close]')) return closeSheet(sheet, chip, toggle);
    const to = e.target.closest('[data-jump]');
    if (!to) return;
    const [x, y] = to.dataset.jump.split(',').map(Number);
    send({ type: 'jump', x, y });
  });
  document.addEventListener('pointerdown', e => {
    if (!sheet.hidden && !e.target.closest('#realm-sheet, #realm-chip, #hud-alert-stack, #terms-card')) toggle(false);
  });

  // ── The bar's figures ─────────────────────────────────────────────────────────────────────────────
  function renderMeasures() {
    const m = state?.mechanics;
    show(cells.fame, m?.fame, f => [fmt(f.balance), `名望：可用 ${fmt(f.balance)}，累计 ${fmt(f.earned)}`]);
    show(cells.arms, m?.chain, c => [fmt(c.arms), `甲械：库存 ${fmt(c.arms)}，已出炉 ${fmt(c.produced)}`]);
    show(cells.wards, m?.wards, w => {
      const done = w.filter(x => x.combinations.some(c => c.matchedTags.length === c.requiredTags.length)).length;
      return [`${done}<small>/${w.length}</small>`, `成坊 ${done} 个，共 ${w.length} 坊`];
    });
    show(cells.sun, m?.solarPhase, p => [`${PHASE_ZH[p.id] ?? esc(p.id)}<small> ${clock(p.remainingTicks, state)}</small>`, `日相：${PHASE_ZH[p.id] ?? p.id}，${clock(p.remainingTicks, state)} 后转相`]);
  }
  function show(el, data, view) {
    const cell = el.closest('.resource');
    cell.toggleAttribute('hidden', data == null);
    if (data == null) return;
    const [html, title] = view(data);
    if (el.innerHTML !== html) el.innerHTML = html;
    if (cell.dataset.tip !== title) cell.dataset.tip = title;
  }

  return {
    render(next) {
      state = next;
      renderMeasures();
      renderChip();
      const bar = $('mechanic-measures');
      bar.toggleAttribute('hidden', !bar.querySelector(':scope > :not([hidden])'));
    },
    open: () => toggle(true),
  };
}
