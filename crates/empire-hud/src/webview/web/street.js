import { facade } from './facades.js';

// Preserve the host's bindings, prices and order. The street is a row of
// native actions, not a second list of definitions or a build queue.
export function street(sites, state, esc, caption = '') {
  if (!sites.length) return '';
  const lot = action => {
    const disabled = !action.enabled ? ' aria-disabled="true"' : '';
    const key = action.enabled && action.hotkey ? ` aria-keyshortcuts="${esc(action.hotkey)}"` : '';
    return `<button type="button" class="build-site" data-id="${esc(action.id)}" aria-label="${esc(action.label)}"${key}${disabled}>` +
      (facade(action.id.slice(6), state.civId, state.age) ?? facade('house', state.civId, state.age)) + (caption ? `<span class="cmd-btn-title">${esc(caption)}</span>` : '') + '</button>';
  };
  if (caption) return `<div class="order-band fieldwork">${sites.map(lot).join('')}</div>`;
  return `<div class="cityline" data-age="${esc(state.age)}" style="--sites:${sites.length}">${sites.map(lot).join('')}</div>`;
}

// Quote against the same four stores and the same public threshold as
// the ledger. An ally's race, a disabled action or a price we can't pay
// must not make a harmless hover look like an imminent loss of progress.
export function reserveWarning(action, state, count = 1) {
  const goal = state.hegemony?.targets?.wealth;
  if (!goal || !action.enabled || !action.cost || state.matchEnded ||
      !state.hegemony.clocks?.some(c => c.relation === 'own' && c.economy > 0)) return '';
  let after = 0;
  for (const key of ['food', 'wood', 'gold', 'stone']) {
    const have = Math.max(0, state.resources[key]);
    const price = (action.cost[key] ?? 0) * count;
    if (price > have) return '';
    after += have - price;
  }
  if (after >= goal) return '';
  return `<span class="reserve-risk">余 ${after}/${goal} · 经济计时归零</span>`;
}

const siting = {
  manor_grange: '给谷院留一个岗位，靠庄园布置能多收粮。可练钩镰卫。',
  remount_corral: '派人值守育马，再用马训练游骑。可随营迁移。',
  ward_drum: '与民居、坊区作坊同坊可提速生产；串联鼓楼扩大警戒。可练短弓手。',
  caravan_court: '临水或靠井落脚，串联市场延伸商路，不代替市场。可练护商卫。',
  fjord_beacon: '可离城前置，向外扩展建造范围。可就地训练投斧手。',
  cistern_gate: '接入蓄水网，照应周边修缮和训练开销。可练长盾卫。',
  snare_lodge: '与金字塔连成共视网；俘虏仍需押回金字塔。可练缚手。',
  rail_hammer: '贴炉坊共边加快锻造；不能代替军械坊。可练锤卫。',
};

// Read the same per-civilization plan as placement. Do not offer a
// second entrance on a classic map or a compact-only scenario.
export function planHint(action, state) {
  const tip = action.id.startsWith('build/') && siting[action.id.slice(6)];
  if (tip) return tip;
  const site = state.civMechanics?.buildingPlots?.find(p => action.id === 'build/' + p.buildingDefId);
  if (!site) return '';
  if (site.arcadeWidth) return `R 切换跨街式 · 中间 ${site.arcadeWidth-2} 格敌我通行`;
  return site.tilesX !== site.tilesY ? `${site.tilesX}×${site.tilesY} · R 转向` : '';
}

// A wheel gesture quotes multiple placements. Never change the dispatched
// action or write projected balances into the host's live stock figures.
export function createEstimate({ card, hudIcon, esc, refresh }) {
  const stores = [...document.querySelectorAll('#top-bar .resources-group > [data-res-cell]')];
  let count = 1, step = 0;
  function clear() {
    count = 1;
    step = 0;
    for (const cell of stores) {
      delete cell.dataset.after;
      cell.classList.remove('deficit');
    }
  }
  function quote(action, state) {
    const { resources } = state;
    const costs = [];
    let short = false;
    for (const cell of stores) {
      const key = cell.dataset.resCell;
      const unit = action.cost?.[key];
      if (!unit) {
        delete cell.dataset.after;
        cell.classList.remove('deficit');
        continue;
      }
      const total = unit * count;
      costs.push({ total, icon: hudIcon(key, 'hud-svg cost-glyph'), label: cell.getAttribute('aria-label') });
      const remaining = resources[key] - total;
      // A single preview only calls out a shortfall. Show projected
      // balances when the player deliberately rolls up a larger order.
      const label = remaining < 0 ? '差 ' + -remaining : count > 1 ? '余 ' + remaining : '';
      short ||= unit > resources[key];
      if (!label) delete cell.dataset.after;
      else if (cell.dataset.after !== label) cell.dataset.after = label;
      cell.classList.toggle('deficit', remaining < 0);
    }
    // Equal prices share one number, e.g. the three resources for a wonder.
    // Project deficits by the corresponding stores, not across the skyline.
    const equal = costs.length > 1 && costs.every(c => c.total === costs[0].total);
    const price = equal
      ? `<span>${costs.map(c => c.icon).join('')} 各 ${costs[0].total}</span>`
      : costs.map(c => `<span>${c.icon}${c.total}</span>`).join('');
    const spoken = costs.map(c => c.label + ' ' + c.total).join('，');
    const key = action.hotkey && action.enabled ? `<kbd>${esc(action.hotkey)}</kbd>` : '';
    const status = !action.enabled && !short ? '暂不可建' : count > 1 ? '试算 × ' + count : key;
    const plan = planHint(action, state);
    // The radius refers to construction rights, not sight, harvest or military control.
    const grant = state.mechanics && state.civMechanics?.influence?.anchors.find(a => action.id === 'build/' + a.buildingDefId);
    const reach = grant ? `<span class="build-reach">完工后周围 ${grant.radiusTiles} 格可建</span>` : '';
    return `<strong>${esc(action.label.replace(/^建造/, ''))}${reach}</strong>` +
      `<div class="quote-cost" aria-label="${esc(spoken)}">${price}${status}</div>` +
      (plan ? `<div class="tip-desc">${esc(plan)}</div>` : '') +
      reserveWarning(action, state, count);
  }
  card.addEventListener('wheel', e => {
    const site = e.target.closest('.build-site');
    if (!site || !e.deltaY || e.ctrlKey) return;
    e.preventDefault();
    // A wheel can be the first event after a click or a replaced card.
    if (!site.hasAttribute('aria-describedby')) refresh(site);
    if (step * e.deltaY < 0) step = 0;
    step += e.deltaY;
    if (!e.deltaMode && Math.abs(step) < 36) return;
    count = Math.max(1, Math.min(20, count - Math.sign(step)));
    step = 0;
    refresh(site);
  }, { passive: false });
  return { clear, quote };
}
