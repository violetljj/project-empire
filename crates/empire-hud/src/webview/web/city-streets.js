import { COMBO, TAG } from './realm-parts.js';
import { woodRelief } from './city-facts.js';
import { ticksPerSecond } from './race-reading.js';

const nearby = (site, at) => Math.hypot(site[1] - at[0], site[2] - at[1]);
const tile = ([, x, y]) => [x / 1000, y / 1000];
const part = (x, y) => Math.abs(x) >= Math.abs(y) ? x > 0 ? '东' : '西' : y > 0 ? '南' : '北';

export function district(board, site) {
  if (!site || !board?.center) return '';
  const [, x, y] = board.center;
  const azimuth = loc => part(loc[1] - x, loc[2] - y);
  const street = (board.markets ?? []).filter(m => nearby(m, site.slice(1)) <= board.marketRadius)
    .sort((a, b) => nearby(a, site.slice(1)) - nearby(b, site.slice(1)))[0];
  if (street) {
    const label = azimuth(street);
    const same = board.markets.filter(m => azimuth(m) === label);
    const rank = same.length > 1 ? '·' + (same.findIndex(m => m[0] === street[0]) + 1) : '';
    return label + '市口' + rank;
  }
  return nearby(site, [x, y]) <= board.protectionRadius ? '城心街' : azimuth(site) + '郊';
}

export function movement(board) {
  const move = board?.moveIn;
  if (!move) return;
  const { origin, home, job } = move;
  const post = board.jobs.find(j => j.id === job[0]);
  if (!post || ![origin, home].every(site => board.homes.some(h => h[0] === site[0]))) return;
  const distance = site => (nearby(site, job.slice(1)) / 1000).toFixed(1);
  return {
    title: '工人搬到' + (district(board, home) || '新居'),
    text: post.name + '的工人换了住址，离工场直线距离 ' + distance(origin) + ' → ' + distance(home) + ' 格。人仍在原处。',
    point: tile(home), label: '定位新居',
    links: [['原住处', origin], ['新居', home], [post.name, job]],
  };
}

// Use the same value on the market and its households. At non-default
// tick rates a one-tick credit can be a recurring decimal.
export function creditTime(ticks, state) {
  const tps = ticksPerSecond(state);
  if ((ticks * 100) % tps === 0) return '+' + ticks / tps + ' 秒';
  if (ticks * 100 < tps) return '推进不足 0.01 秒';
  return '约 +' + Number((ticks / tps).toFixed(2)) + ' 秒';
}

export function homeBenefits(state, marketId) {
  const board = state.settlement;
  if (!board) return [];
  const seen = (board.receipts ?? []).filter(r => r.buildingId === marketId);
  if (!seen.length) return [];
  const tick = Math.max(...seen.map(r => r.tick));
  return seen.filter(r => r.tick === tick).flatMap(r => {
    const site = board.homes.find(h => h[0] === r.home);
    const stage = { recovery: '安置', upgrade: '扩建', tax: '收税' }[r.benefit];
    if (!site || !stage) return [];
    const distance = r.steps == null ? '' : '沿街 ' + r.steps + ' 格 · ';
    const time = creditTime(r.advancedTicks, state);
    return [{ ...r, site, point: tile(site), summary: distance + stage + ' ' + time }];
  });
}

function selectedCaravan(state) {
  const { caravan, carts } = state.settlement ?? {};
  if (!caravan || state.observing || state.defeated || state.matchEnded) return;
  const item = state.selection?.length === 1 && state.selection[0];
  if (!item || item.ownerId !== state.playerId || item.entityId !== caravan.id) return;
  const site = carts?.find(c => c[0] === caravan.id);
  if (site) return { ...caravan, site };
}

// Observe displacement, not a pathfinding failure: near a bottleneck a cart
// can keep circling without ever reporting zero speed. Count only game time
// continuously observed with this cart selected and the same load aboard.
export function cartWatch() {
  let trail;
  return (state, reset = false) => {
    const cart = selectedCaravan(state);
    if (!cart) { trail = undefined; return 0; }
    const tps = ticksPerSecond(state), { tick, playerId } = state;
    const { id, site, loaded } = cart;
    if (reset || !trail || trail.id !== id || trail.loaded !== loaded || trail.playerId !== playerId ||
      tps !== trail.tps || tick < trail.last || tick - trail.last > 2 * tps || nearby(site, trail.at) > 2000) {
      trail = { playerId, id, loaded, tps, at: site.slice(1), since: tick };
    }
    trail.last = tick;
    return Math.floor((tick - trail.since) / tps);
  };
}

const goods = { food: '粮', wood: '木', gold: '金', stone: '石' };

export function delivered(paid) {
  const extra = paid.bonusFood ?? 0;
  if (paid.resource === 'food') return (paid.amount + extra) + '粮';
  const cargo = paid.amount ? paid.amount + (goods[paid.resource] ?? '货物') : '';
  return extra ? cargo + (cargo ? '、' : '') + extra + '粮' : cargo;
}

export function caravanPlan(state, stay = 0) {
  const cart = selectedCaravan(state);
  if (!cart) return;
  const aim = { point: tile(cart.site), label: '定位商车' };
  if (stay >= 6) return {
    ...aim, title: cart.loaded ? '载货商车滞留' : '商车滞留',
    text: '检查前方路口，调开挡路的己方部队。' +
      (cart.loaded ? '撤车后重派，旧货不入账。' : '不用重复派车。'),
    note: '在两格内停留 ' + stay + ' 秒', delayed: true,
  };
  if (cart.loaded) return {
    ...aim, title: '载货返程',
    text: '给商车留出归路。遇袭可先撤车，重派时旧货不入账。', note: '回到市场才计回款',
  };
  const paid = state.harvest?.lastTrip;
  if (state.regions?.length && paid?.cart === cart.id && paid.tick <= state.tick &&
      state.tick - paid.tick <= 60 * ticksPerSecond(state)) {
    return {
      ...aim, title: '商车在途',
      text: paid.crossed ? '回款已入库。争经济胜还要守住沿线旗位，留足库存。'
        : '短线能补库存。要争经济胜，商车得跑过多区，沿线也要守旗。',
      note: '上笔实收 ' + delivered(paid) + ' · ' + (paid.crossed ? '两端异区' : '两端同区'),
    };
  }
  return {
    ...aim, title: '商车在途',
    text: '已在跑商，无需重复派车。可以让军队护送，沿线旗位也要留兵。', note: '回到市场才计回款',
  };
}

export function marketPlan(state, stay = 0) {
  const board = state.settlement;
  const order = state.actions.some(a => a.id.startsWith('exchange/'));
  const item = state.selection.length === 1 && state.selection[0];
  if (!board || item?.ownerId !== state.playerId) return;
  const relief = woodRelief(state);
  if (relief?.highlight || relief?.id === item.entityId) return relief;
  if (!order && !board.carts?.some(c => c[0] === item.entityId)) return;
  const moving = caravanPlan(state, stay);
  if (moving) return moving;
  const benefits = order ? homeBenefits(state, item.entityId) : [];
  if (benefits.length) return {
    title: '沿街回款 · ' + benefits.length + ' 户',
    text: '上次记录的商车回款推进了住户计时。现货买卖不推进这条商路。',
    note: benefits[0].summary, label: '定位受惠户', point: benefits[0].point,
  };
  if (board.destination && !order) return {
    title: '把货送回市场', point: tile(board.destination), label: '定位商驿',
    text: '右键点商驿派车。回款只是第一步，跨区商路沿线的旗位还要留兵。',
  };
  if (!order) return {
    title: '寻找商驿', text: '派小队侦察，寻找离市场足够远的商驿。等看清道路再派车出城。',
  };
  const receipt = board.destination ? { point: tile(board.destination), label: '定位商驿' }
    : { open: 'victory', label: '查看霸业' };
  return {
    title: '现货补库存', text: '现货不算跑商。征募商车，右键点商驿往返。跨区并有人守旗的商路才有助于经济胜。',
    note: '悬停库存，查近期成交与净变', ...receipt,
  };
}

// The field drawing and the spoken guidance must refer to the same recipe.
export function wardFit(state, tool) {
  const rule = state.civMechanics?.ward;
  if (!rule || !tool.size || !tool.tags || !tool.point || tool.issue) return;
  const size = rule.gridSizeTiles;
  if (!(size > 0)) return;
  // The simulation assigns a building by its origin tile, not its centre.
  const [x, y] = tool.point.map((c, i) => Math.floor((c - tool.size[i] / 2) / size) * size);
  const district = state.mechanics?.wards?.find(w => w.tileX === x && w.tileY === y);
  if (tool.tags.some(tag => ['wall', 'gate', 'farm'].includes(tag))) return {excluded:true};
  let result;
  for (const recipe of rule.combinations) {
    const known = district?.combinations.find(c => c.id === recipe.id)?.matchedTags ?? [];
    const missing = recipe.requiredTags.filter(t => !known.includes(t));
    if (!missing.some(t => tool.tags.includes(t))) continue;
    const next = missing.filter(t => !tool.tags.includes(t));
    if (!result || next.length < result.next.length) result = {recipe,known,next};
  }
  return result ?? {district};
}

function wardPreview(state, tool) {
  const hit = wardFit(state,tool);
  if (!hit) return;
  if (hit.excluded) return '墙、门和农田不计坊税';
  const {district, recipe, next} = hit;
  if (recipe) {
    const label = COMBO[recipe.id] ?? '组合';
    return next.length ? label + '还需' + next.map(t => TAG[t] ?? '配套建筑').join('、') : '落成可凑齐' + label;
  }
  if (district && tool.tags.includes('house')) {
    const limit = state.settlement?.wardLimit;
    return limit > 0 && district.buildingCount >= limit ? '本坊满额，增建房屋不加坊税' : '同类房屋不会重复凑坊';
  }
}

export function siteImpact(state, tool) {
  const board = state.settlement;
  if (!board || tool.issue || !tool.point || !tool.tags?.length || !board.tags) return '';
  const at = tool.point.map(v => Math.round(v * 1000));
  const { marketRadius, protectionRadius, homes, markets, defenses, tags } = board;
  const is = tag => tool.tags.includes(tag);
  const covered = (group, radius) => group.some(s => nearby(s, at) <= radius);
  const gain = (group, radius) => homes.filter(h => nearby(h, at) <= radius &&
    !group.some(old => nearby(old, h.slice(1)) <= radius)).length;
  const items = [wardPreview(state, tool)];
  if (is(tags.home)) {
    items.push(covered(defenses, protectionRadius) ? '有防护' : '防护外');
    if (state.hegemony?.canTrade !== false) items.push(covered(markets, marketRadius) ? '有市场' : '市场外');
    // The preview knows distances, not whether future occupants will work
    // here. Never promise a new assignment before the next census.
    const q = board.quarters;
    const near = (site, radius) => Math.hypot(site.at[0] - at[0], site.at[1] - at[1]) <= radius;
    const rebuilding = q?.scars.some(s => s.remaining > 0 && near(s, 8000));
    const open = q?.sites.filter(s => s.homes.length < 2 && near(s, 7000)).length;
    if (rebuilding || open) {
      items.push(rebuilding ? '近战损旧址' : '近 ' + open + ' 处未满产业');
      return items.filter(Boolean).join(' · ');
    }
  } else if (is(tags.market) || tags.defenses.some(is)) {
    if (is(tags.market)) items.push('新覆盖 ' + gain(markets, marketRadius) + ' 座住宅');
    if (tags.defenses.some(is)) items.push('新增防护 ' + gain(defenses, protectionRadius) + ' 座住宅');
  } else if (board.center && !tool.tags.some(t => ['gate', 'wall'].includes(t))) {
    const distance = Math.min(...[board.center, ...markets].map(s => nearby(s, at)));
    items.push('距最近城心或市场直线 ' + (distance / 1000).toFixed(1) + ' 格');
  }
  // A big barracks can touch a house but still miss its centre. Count
  // buildings only: occupancy and competing jobs can change before opening.
  if (board.quarters && !is(tags.home) && !tags.defenses.some(is)
      && [tags.market, 'military', 'farm', 'drop_off'].some(is)) {
    const count = homes.filter(h => nearby(h, at) <= 7000).length;
    items.splice(1, 0, '7 格内 ' + count + ' 座住宅');
  }
  return items.filter(Boolean).slice(0, 2).join(' · ');
}
