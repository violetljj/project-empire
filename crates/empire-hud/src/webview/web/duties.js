import { engraving } from './engraving.js';

// Organise only what the host offers. The same action id, queue, hotkey and
// eligibility are used whether a command sits on a page or beside its tabs.
export function workbench(actions, requested, canBuild) {
  const trade = [], recruit = [], study = [], special = [], direct = [];
  for (const a of actions) {
    if (a.id.startsWith('exchange/')) trade.push(a);
    else if (a.kind === 'train' || a.kind === 'draft') recruit.push(a);
    else if (a.kind === 'research') study.push(a);
    else if (a.age || a.id === 'target/rally' || a.id === 'relief/wood') direct.push(a);
    else special.push(a);
  }
  // Pair the two sides of each lot. Never identify a price by parsing a label.
  const offers = new Map();
  for (const a of trade) {
    const [, , side, resource] = a.id.split('/');
    if (!offers.has(resource)) offers.set(resource, { resource });
    offers.get(resource)[side] = a;
  }
  const lots = [...offers.values()];
  const pages = [];
  function page(id, title, entries) {
    if (entries.length) pages.push({ id, title, entries });
  }
  page('trade', '交易', lots.flatMap(lot => [lot.buy, lot.sell].filter(Boolean)));
  // A single cart beside the market or a lone banner does not merit a page.
  if (trade.length && recruit.length === 1) direct.unshift(...recruit);
  else page('recruit', '征募', recruit);
  page('study', recruit.length || trade.length ? '研究' : '发展', study);
  if (pages.length && special.length && special.length + direct.length <= 2) {
    direct.unshift(...special);
  } else {
    page('local', '指令', special);
  }
  if (!pages.length && direct.length) page('local', '指令', direct.splice(0));
  const current = pages.find(p => p.id === requested) ?? pages[0];
  const key = current?.id ?? 'site';
  const primary = current?.entries ?? [];
  const nav = pages.map(p => p.id).join('/');
  return {
    key, primary, direct, pages, lots, canBuild, items: primary.concat(direct),
    layout: [key, nav, canBuild, primary.length].join(':'),
  };
}

// Local quotes update while the pointer is down. Only replace the text node;
// rebuilding the button would eat the up-event or silently move it to a new lot.
export function paintQuote(button, action, bids, pulse) {
  const [, , side, resource] = action.id.split('/');
  const gold = side === 'buy' ? action.cost?.gold : bids?.[resource];
  const price = button.querySelector('.quote-gold');
  const next = gold == null ? '—' : String(gold);
  if (price.textContent !== next) {
    const changed = price.textContent && gold != null;
    price.textContent = next;
    if (changed) pulse(price, [
      { color: 'var(--bright)', transform: 'translateY(-1.5px)' },
      { color: 'var(--gold)', transform: 'translateY(0)' },
    ], 240);
  }
  const label = side === 'buy' && gold != null ? `${action.label}，支付 ${gold} 金` : action.label;
  if (button.getAttribute('aria-label') !== label) button.setAttribute('aria-label', label);
}

// Estimate one lot, using the same ask, bid and quantity as the displayed pair.
// The host still decides eligibility and settles at the price when executed.
export function tradeReceipt(action, state, names, shortfall) {
  const [, market, side, resource] = action.id.split('/');
  const buying = side === 'buy';
  const source = buying ? 'gold' : resource;
  const target = buying ? resource : 'gold';
  const take = action.cost?.[source];
  const get = buying
    ? state.actions.find(a => a.id === `exchange/${market}/sell/${resource}`)?.cost?.[resource]
    : state.marketBid?.[resource];
  if (take == null || get == null) return '';
  const available = state.resources?.[source], saved = state.resources?.[target];
  if (available == null || saved == null) return '';
  const cost = engraving('controls', source), goods = engraving('controls', target);
  if (!cost || !goods || !names[source] || !names[target]) return '';
  const receipt = `${take} ${names[source]} 换 ${get} ${names[target]}`;
  const blocked = !action.enabled || available < take;
  const quote = `<div class="barter${blocked ? ' on-hold' : ''}" role="img" aria-label="${receipt}">
    <span>${cost}${take}</span><svg viewBox="0 0 66 18" aria-hidden="true">
      <path d="M0 9H51" stroke="currentColor" stroke-width="2"/>
      <path d="M51 9L48 2L66 9L48 16Z" fill="currentColor"/></svg>
    <span>${goods}${get}</span></div>`;
  if (blocked) {
    return quote + `<div class="tip-desc">${shortfall(action.cost) || '暂不可用'}</div>`;
  }
  const left = available - take, total = saved + get;
  return quote + `<div class="barter-after" role="img" aria-label="预计库存　${names[source]} ${left}　${names[target]} ${total}">
    <span>${cost}${left}</span><small>成交后</small><span>${goods}${total}</span></div>`;
}

function exchange(lots, icon, resources, esc) {
  function quote(a, verb) {
    if (!a) return '';
    return `<button type="button" class="cmd-btn quote" data-id="${esc(a.id)}">
      <span>${verb}</span><strong class="quote-gold"></strong>${icon('gold')}</button>`;
  }
  return `<div class="market-counter">${lots.map(({ resource, buy, sell }) => {
    const name = esc(resources[resource] ?? resource);
    const amount = sell?.cost?.[resource];
    return `<div class="market-lot" role="group" aria-label="${name}">
      <div class="commodity">${icon(resource)}${name}${amount ? `<small>× ${amount}</small>` : ''}</div>
      ${quote(buy, '买入')}${quote(sell, '卖出')}
    </div>`;
  }).join('')}</div>`;
}

export function productionDesk(plan, { tile, hudIcon, resources, esc }) {
  const { primary, direct, pages, key, lots, canBuild } = plan;
  const tabs = pages.length < 2 ? '' : pages.map(p =>
    `<button type="button" data-duty="${p.id}" class="cmd-seg-btn" aria-pressed="${p.id === key}">${p.title}</button>`
  ).join('');
  const sites = canBuild ? `<button type="button" class="open-street" data-duty="build"
    aria-keyshortcuts="B">${hudIcon('home')}建造<kbd>B</kbd></button>` : '';
  const main = key === 'trade' ? exchange(lots, hudIcon, resources, esc)
    : primary.length ? `<div class="shop-orders">${primary.map(tile).join('')}</div>` : '';
  const row = tabs || direct.length || sites
    ? `<div class="duty-strip" role="group" aria-label="建筑操作">
        ${tabs ? `<div class="work-pages">${tabs}</div>` : ''}
        ${direct.length ? `<div class="work-direct">${direct.map(tile).join('')}</div>` : ''}${sites}
      </div>` : '';
  return `<div class="workbench" data-current="${key}">${main}${row}</div>`;
}
