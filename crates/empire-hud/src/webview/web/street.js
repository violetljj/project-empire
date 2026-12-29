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

const goods = ['food', 'wood', 'gold', 'stone'];

// One small mark below a missing roof. Leave other locks (e.g. builders)
// unmarked. None of these hints can enable or dispatch the host's action.
export function shortages(action, resources) {
  if (action.enabled || !action.cost || !resources) return [];
  return goods.filter(key => action.cost[key] > resources[key])
    .map(key => [key, action.cost[key] - resources[key]]);
}

export function markShortage(button, action, resources, hudIcon) {
  if (!button.parentElement.classList.contains('cityline')) return;
  const missing = shortages(action, resources);
  const key = missing.map(([k, n]) => k + n).join('/');
  if ((button.dataset.shortage ?? '') === key) return;
  const before = button.querySelector('.site-short');
  if (!key) {
    delete button.dataset.shortage;
    before?.remove();
    return;
  }
  button.dataset.shortage = key;
  const mark = before ?? document.createElement('span');
  mark.className = 'site-short';
  mark.setAttribute('aria-hidden', 'true');
  const [first, amount] = missing[0];
  mark.innerHTML = missing.length > 1
    ? missing.map(([k]) => hudIcon(k)).join('')
    : hudIcon(first) + (amount < 1000 ? '差' + amount : '不足');
  if (!before) button.append(mark);
}

// Quote against the same four stores and the same public threshold as
// the ledger. An ally's race, a disabled action or a price we can't pay
// must not make a harmless hover look like an imminent loss of progress.
export function reserveWarning(action, state, count = 1) {
  const goal = state.hegemony?.targets?.wealth;
  if (!goal || !action.enabled || !action.cost || state.matchEnded ||
      !state.hegemony.clocks?.some(c => c.relation === 'own' && c.economy > 0)) return '';
  let after = 0;
  for (const key of goods) {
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

// Top-down impressions of the host's R cycle. In an arcade, only the
// outer two rows of stalls are solid. The open road also admits enemies.
function footprint(w, h, scale, turn, arcade) {
  let tiles = '';
  for (let x = 0; x < w; x++) {
    if (arcade && x && x < w - 1) continue;
    for (let y = 0; y < h; y++) tiles += `M${x*10+1} ${y*10+1}h8v8h-8Z`;
  }
  const lane = arcade ? `<path fill="var(--gold)" d="M-5 18V-10H-8L-4 -18L0 -10H-3V18Z"/>
    <path fill="var(--danger)" d="M5 -18V10H8L4 18L0 10H3V-18Z"/>` : '';
  return `<svg viewBox="0 0 ${scale} ${scale}" aria-hidden="true">
    <g transform="translate(${scale/2} ${scale/2}) rotate(${turn})">
      <path fill="currentColor" transform="translate(${-5*w} ${-5*h})" d="${tiles}"/>${lane}
    </g></svg>`;
}

// No alternative plans on a classic map or a compact-only scenario.
export function sitePlan(action, state, esc) {
  const tip = action.id.startsWith('build/') && siting[action.id.slice(6)];
  if (tip) return `<div class="tip-desc">${esc(tip)}</div>`;
  const site = state.civMechanics?.buildingPlots?.find(p => action.id === 'build/' + p.buildingDefId);
  if (!site) return '';
  const { tilesX, tilesY, arcadeWidth } = site;
  if (!arcadeWidth && tilesX === tilesY) return '';
  const scale = Math.max(tilesX, tilesY, arcadeWidth ?? 0) * 10;
  const original = footprint(tilesX, tilesY, scale, 0, false);
  const next = angle => footprint(arcadeWidth ?? tilesX, tilesY, scale, angle, !!arcadeWidth);
  const choices = [original, ...(arcadeWidth ? [next(0)] : []), next(90)];
  const hint = arcadeWidth ? `跨街式 · 中间 ${arcadeWidth-2} 格敌我通行` : `${tilesX}×${tilesY} · 转向`;
  return `<div class="site-plan">${choices.join('<kbd>R</kbd>')}</div><span class="tip-desc">${hint}</span>`;
}

const wheel = `<span class="site-wheel" role="img" aria-label="滚轮试算多座建筑的开销">
  <svg viewBox="0 0 30 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7">
    <rect x="1" y="1" width="16" height="22" rx="8"/>
    <path d="M1 11H17M9 1V11M21 8L25 4L29 8M21 16L25 20L29 16"/>
    <rect x="7" y="4" width="4" height="5" rx="2" fill="currentColor" stroke="none"/>
  </svg>试算</span>`;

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
      costs.push({ total, have: resources[key], icon: hudIcon(key, 'hud-svg cost-glyph'), label: cell.getAttribute('aria-label') });
      const remaining = resources[key] - total;
      // A single preview only calls out a shortfall. Show projected
      // balances when the player deliberately rolls up a larger order.
      const label = remaining < 0 ? '差 ' + -remaining : count > 1 ? '余 ' + remaining : '';
      short ||= unit > resources[key];
      if (!label) delete cell.dataset.after;
      else if (cell.dataset.after !== label) cell.dataset.after = label;
      cell.classList.toggle('deficit', remaining < 0);
    }
    const price = costs.map(({ icon, label, total, have }) => {
      const missing = Math.max(0, total - have);
      const fill = Math.min(100, Math.max(0, Math.floor(100 * have / total)));
      const enough = missing ? '差 ' + missing : '✓';
      const spoken = label + ' ' + total + (missing ? '，还差 ' + missing : '，充足');
      return `<div class="site-meter${missing ? ' insufficient' : ''}" role="img" aria-label="${esc(spoken)}">
        ${icon}<b>${total}</b><i style="--paid:${fill}%"></i><span>${enough}</span></div>`;
    }).join('');
    const key = action.hotkey && action.enabled ? `<kbd>${esc(action.hotkey)}</kbd>` : '';
    const lock = !action.enabled && !short ? '暂不可建' : '';
    const status = count > 1 ? (lock && lock + ' · ') + '试算 × ' + count : lock || key + (price ? wheel : '');
    // The radius refers to construction rights, not sight, harvest or military control.
    const grant = state.mechanics && state.civMechanics?.influence?.anchors.find(a => action.id === 'build/' + a.buildingDefId);
    const reach = grant ? `<span class="build-reach">完工后周围 ${grant.radiusTiles} 格可建</span>` : '';
    return `<strong>${esc(action.label.replace(/^建造/, ''))}</strong>` +
      (status ? `<span class="site-key">${status}</span>` : '') + price + reach +
      sitePlan(action, state, esc) +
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
