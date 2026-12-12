// The civilisation ledger (main agent, after TASK-270/272/273): every civilisation's own engine in one
// sheet under the bar, opened from a chip named for that engine (坊市, 商路, 名望, 神殿, 权谋, 工坊).
// It reads only what the state carries: a section appears when its mechanic has data, so no
// civilisation id is consulted. The bar gains the figures a player watches between glances: fame,
// arms in stock, wards completed, the sun's phase. Rows that name a place jump the camera to it.
//
// In: state.mechanics (DesktopHudMechanics), state.civMechanics (the local civilisation's rules),
//     state.places ({ entityId: [x, y] } in tiles), state.names, state.civId.
// Out: {type:'jump', x, y} in tiles.
import { createParts, fmt, clock } from './realm-parts.js';

// The lead mechanic names the chip and sets the sheet's opening line; the first one present wins.
const LEADS = [
  ['wards', '坊市', '同一坊内凑齐一组建筑即成坊，得到加成；官吏巡坊按坊收税。'],
  ['chain', '工坊', '用木轨把矿脉与风箱炉坊连起来。炉坊消耗木材和矿石，炼出甲械。'],
  ['solarPhase', '神殿', '擒获俘虏献上神殿，一层层加高晋升；日相决定献祭的快慢。'],
  ['mercenary', '商路', '市场连成商网，雇佣市场每轮挂出一批契约。'],
  ['fame', '名望', '袭掠、击杀和英雄事迹累积名望，用来晋升时代和召唤英雄。'],
  ['subvert', '权谋', '用金币收买敌军倒戈或换来停战；军区就地征兵，城防随时代加固。'],
];
const ORDER = ['wards', 'networks', 'chain', 'workshop', 'solar', 'temples', 'captives', 'mercenary', 'fame', 'veterans', 'subvert', 'districts'];
const LEAD_PART = { wards: 'wards', chain: 'chain', solarPhase: 'solar', mercenary: 'mercenary', fame: 'fame', subvert: 'subvert' };
const PHASE_ZH = { dawn: '黎明', noon: '正午', dusk: '黄昏', night: '长夜' };

export function createRealm({ esc, send, icon, crest, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('realm-chip'), sheet = $('realm-sheet');
  const cells = { fame: $('res-fame'), arms: $('res-arms'), wards: $('res-wards'), sun: $('res-sun') };
  $('ico-fame').innerHTML = icon('controls', 'prestige');
  $('ico-arms').innerHTML = icon('controls', 'shield');
  $('ico-wards').innerHTML = icon('buildings', 'house');
  let state = null;
  const parts = createParts({ esc, names: () => state?.names ?? {} });

  const lead = () => {
    const m = state?.mechanics;
    return m && LEADS.find(([key]) => m[key] != null);
  };

  function renderChip() {
    const found = lead();
    chip.hidden = !found;
    if (!found) { if (!sheet.hidden) toggle(false); return; }
    chip.querySelector('span').textContent = found[1];
    chip.title = `${found[1]}：${found[2]}`;
    chip.dataset.alert = String(alerts() > 0);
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

  function renderSheet() {
    const m = state.mechanics, r = state.civMechanics, places = state.places ?? {};
    const [key, title, line] = lead();
    const first = LEAD_PART[key];
    const body = [first, ...ORDER.filter(k => k !== first)].map(k => parts[k](m, r, places, k === first)).join('');
    const html = `<header><span class="realm-crest">${crest(state.civId)}</span><div><h2>${title}</h2><p>${line}</p></div></header>${body}`;
    if (sheet.dataset.html !== html) {
      const scroll = sheet.scrollTop;
      sheet.dataset.html = html;
      sheet.innerHTML = html;
      sheet.scrollTop = scroll;
    }
  }

  function toggle(open = sheet.hidden) {
    sheet.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) renderSheet();
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  for (const cell of Object.values(cells)) cell.closest('.resource').addEventListener('click', () => { if (lead()) toggle(true); });
  sheet.addEventListener('click', e => {
    const to = e.target.closest('[data-jump]');
    if (!to) return;
    const [x, y] = to.dataset.jump.split(',').map(Number);
    send({ type: 'jump', x, y });
  });
  document.addEventListener('pointerdown', e => {
    if (!sheet.hidden && !e.target.closest('#realm-sheet, #realm-chip, .measure.realm')) toggle(false);
  });

  // ── The bar's figures ─────────────────────────────────────────────────────────────────────────────
  function renderMeasures() {
    const m = state?.mechanics;
    show(cells.fame, m?.fame, f => [fmt(f.balance), `名望：可用 ${fmt(f.balance)}，累计 ${fmt(f.earned)}`]);
    show(cells.arms, m?.chain, c => [fmt(c.arms), `甲械：库存 ${fmt(c.arms)}，已出炉 ${fmt(c.produced)}`]);
    show(cells.wards, m?.wards, w => {
      const done = w.filter(x => x.combinations.some(c => c.matchedTags.length === c.requiredTags.length)).length;
      return [`${done}<small> / ${w.length}</small>`, `成坊 ${done} 个，共 ${w.length} 坊`];
    });
    show(cells.sun, m?.solarPhase, p => [`${PHASE_ZH[p.id] ?? esc(p.id)}<small> ${clock(p.remainingTicks)}</small>`, `日相：${PHASE_ZH[p.id] ?? p.id}，${clock(p.remainingTicks)} 后转相`]);
    if (m?.solarPhase) cells.sun.closest('.resource').dataset.phase = m.solarPhase.id;
    const bar = $('mechanic-measures');
    bar.hidden = [...bar.querySelectorAll('.measure')].every(c => c.hidden);
  }
  function show(el, data, view) {
    const cell = el.closest('.resource');
    cell.hidden = data == null;
    if (data == null) return;
    const [html, title] = view(data);
    if (el.innerHTML !== html) el.innerHTML = html;
    cell.title = title;
  }

  return {
    render(next) {
      state = next;
      renderMeasures();
      renderChip();
    },
    open: () => toggle(true),
  };
}
