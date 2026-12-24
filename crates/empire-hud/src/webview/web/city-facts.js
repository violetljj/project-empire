// Read-only diagnostics shared by the inspector, the opening guide and the
// advisor. A reserved post isn't necessarily manned on this tick.
import { ticksPerSecond } from './race-reading.js';

export const postFor = (state, id) => state.settlement?.jobs?.find(post => post.id === id);
export const camera = ([x, y]) => [x / 1000, y / 1000];
const supplies = { food: '粮食', wood: '木材', gold: '黄金', stone: '石材' };
export const priorityName = { low: '靠后', normal: '普通', high: '优先' };

// Equal-priority jobs keep their incumbents. A reserved place isn't a
// transferable worker, and "idle" doesn't guarantee the person can reach us.
function vacancy(state, post) {
  const c = state?.residentCounts, jobs = state?.settlement?.jobs;
  if (!c || !jobs) return { text: '工位有空缺，先查待命居民。人手紧张时，可从其他工场调人。' };
  const hint = text => ({ text, risk: '' });
  if (c.idle >= post.slots - post.assigned) {
    return hint('有 ' + c.idle + ' 名居民待命。若仍无人上工，检查通路和临时指令。');
  }
  const free = j => j.assigned > ((j.crew?.sheltered ?? 0) + (j.crew?.away ?? 0) + (j.crew?.drafted ?? 0));
  const names = new Set();
  let busy = 0, tied = false;
  for (const j of jobs) {
    if (j.id === post.id) continue;
    busy += j.crew?.away ?? 0;
    if (!free(j)) continue;
    if (j.priority === 'high') tied = true;
    else names.add(j.name);
  }
  if (names.size && post.priority !== 'high') {
    const risk = '可能从' + [...names].slice(0, 2).join('、') + (names.size > 2 ? '等处' : '') + '调人';
    return { text: '设为优先，' + risk + '。', risk };
  }
  if (c.sheltered) return hint(c.sheltered + ' 名居民在避难。先守住街口，等居民复工。');
  if (c.drafted) return hint(c.drafted + ' 名居民应征。安全后解散征召队，再检查空位。');
  if (busy) return hint('别处有 ' + busy + ' 人暂时离岗。检查施工等临时任务，先别再加岗。');
  if (tied) return hint('同为「优先」不调人。可调低别处优先级，或减少那里的工位。');
  if (!c.idle && !c.working && !c.hauling) return hint('城内暂无居民。先查住宅的空床、存粮和人口名额。');
  return hint('人手不足。检查施工和临时指令，或从其他工场减少工位。');
}

export function postStatus(post, state) {
  if (!post) return;
  const { slots, assigned, crew = {}, stopReason } = post;
  const goods = supplies[post.resource] ?? '货物';
  if (!slots) return {
    key: 'closed', short: '工位关闭', title: '重新开放工位', text: '选中工场，点工位旁的「＋」开放岗位。',
  };
  if (stopReason === 'sheltered' || crew.sheltered) return {
    key: 'shelter', short: '居民避难', title: '守住街口',
    text: '敌军撤走后，居民要等街道安全才会复工。',
  };
  if (stopReason === 'blocked' || crew.blocked) return {
    key: 'blocked', short: '通路受阻', title: '检查送货路线',
    text: '检查居民到工场、工场到仓储两段路。开门或清障，再等工人重试。',
  };
  if (crew.drafted) return {
    key: 'draft', short: crew.drafted + ' 人应征', title: '让居民解除征召',
    text: '工位仍保留。安全后选中征召队解散，居民会回来。',
  };
  if (crew.away) return {
    key: 'away', short: crew.away + ' 人临时离岗', title: '等临时任务结束',
    text: '工位有人留岗，居民正忙于施工或其他任务。不必再开工位。',
  };
  if (assigned && stopReason === 'no_workers') return {
    key: 'reserved', short: '暂时离岗', title: '等待工人返岗',
    text: '岗位被保留，尚未复工。检查征召和施工任务。',
  };
  if (assigned < slots) return {
    key: 'vacant', short: (slots - assigned) + ' 个空位', title: '补充工场人手',
    ...vacancy(state, post),
  };
  if (crew.hauling) return {
    key: 'hauling', short: crew.hauling + ' 人运货', title: goods + '正在运回',
    text: '居民正把' + goods + '送入库。等送达即可，不必增开工位。', wait: true,
  };
  if (crew.walking) return {
    key: 'walking', short: crew.walking + ' 人赴岗', title: '工人正在赶路',
    text: '工人正走向岗位。到岗后开始生产，货送回来才算入库。', wait: true,
  };
  if (post.output === 'normal') return {
    key: 'normal', short: '生产正常', title: '等待下一批' + goods,
    text: '工位已满，工场正在生产。等货物送回后再试。', wait: true,
  };
}

export function laborRisk(state, post) {
  return post && post.assigned < post.slots ? vacancy(state, post).risk ?? '' : '';
}

// A falling shelter count alone can mean redeployment or casualties. Follow
// the same posts back to work and never infer deposits from their output.
export function reopeningTracker() {
  const watched = new Map();
  return (state, reset) => {
    const jobs = state.settlement?.jobs, now = state.tick, rate = ticksPerSecond(state);
    const active = jobs && !state.observing && !state.matchEnded;
    if (reset || !active) watched.clear();
    if (!active || (!watched.size && !state.residentCounts?.sheltered)) return [];
    for (const [id, row] of watched) {
      const expired = row.back == null ? now - row.last >= 60 * rate : now - row.back >= 16 * rate;
      if (expired || !jobs.some(job => job.id === id)) watched.delete(id);
    }
    const reopened = [];
    for (const job of jobs) {
      if (job.crew?.sheltered || job.stopReason === 'sheltered') {
        watched.set(job.id, { last: now });
      } else {
        const row = watched.get(job.id);
        if (!row || job.output !== 'normal' || !job.assigned || job.stopReason) continue;
        const crew = job.crew ?? {};
        if (job.assigned <= (crew.away ?? 0) + (crew.walking ?? 0) + (crew.drafted ?? 0) + (crew.blocked ?? 0)) continue;
        row.back ??= now;
        reopened.push(job);
      }
    }
    return reopened;
  };
}

export function household(state, item) {
  const c = state.residentCounts;
  const people = c && c.working + c.hauling + c.idle + c.drafted + c.sheltered;
  const atTarget = state.workforceTarget != null && people != null && people >= state.workforceTarget;
  const full = state.populationCap > 0 && state.population >= state.populationCap;
  if (!item) return { people, atTarget, full };
  if (item.residents >= item.capacity) return { key: 'beds', short: '床位已满', text: '扩建或增设住宅，才能接收更多住户。' };
  // Low food is a household need, but the census only resets for no food.
  if (state.resources.food <= 0) return {
    key: 'food', short: '断粮暂停安置', text: '先恢复粮食入库，安置进度才会重新积累。',
  };
  if (full) return {
    key: 'full', short: '人口名额已满', text: '住宅有空床，但人口名额已用完。检查军队和训练队列。',
  };
  if (atTarget) return {
    key: 'target', short: '用工目标已达', text: '增开有效工位才能吸引新居民。原有工人仍可就近搬家。',
  };
  const ticks = state.settlement?.recovery;
  const seconds = ticks ? Math.floor(ticks / ticksPerSecond(state)) : 0;
  const [interval, issue] = state.settlement?.census ?? [];
  if (issue === 'arrival') return {
    key: 'arrival', short: '安置受阻', text: '上次普查未能安置居民。检查住宅周围空地和出入口，再等普查重试。',
  };
  if (issue === 'reserved') return {
    key: 'reserved', short: '等待人口名额', text: '上次普查没有可用名额。军队训练会预留人口，其他空屋也可能先安置。',
  };
  const progress = interval > 0 && ticks != null ? Math.min(100, Math.floor(ticks * 100 / interval)) : null;
  return {
    key: 'waiting', short: progress === 100 ? '等待下次普查' : progress != null ? '安置 ' + progress + '%'
      : seconds > 0 ? '已积累 ' + seconds + ' 秒' : '等待安置',
    text: '等待下一次住户普查。训练中的军队也会预留人口名额，空床不等于立即添人。',
  };
}

export function selectedRoute(state) {
  const person = state.settlement?.person;
  if (!person) return;
  const post = person.job && postFor(state, person.job[0]);
  if (post) {
    const item = state.selection[0];
    const work = person.blocked ? '送货路线受阻，检查工场两侧道路。'
      : person.away ? '居民在执行临时任务，原有工位还保留。'
      : item.residentState === 'hauling' ? '货物送到仓储后才会入库。' : '居民会自动上工，不用反复指派。';
    return { title: post.name + '的居民', text: work, point: camera(post.at), label: '定位工场' };
  }
  if (person.home) return {
    title: '查看这户居民', text: '居民暂时没有固定工位。检查附近工场是否需要人手。',
    point: camera(person.home.slice(1)), label: '定位住处',
  };
}

// Only a confirmed loss with neither a usable mill nor a new foundation can
// produce these quotes. A low opening stock alone never grants relief.
export function woodRelief(state) {
  const board = state.settlement;
  if (!board || state.observing || state.matchEnded) return;
  const market = board.marketWoodGold != null && board.markets?.length;
  const price = market ? board.marketWoodGold : board.reliefWoodGold;
  if (price == null) return;
  const chosen = state.selection?.length === 1 && state.selection[0];
  const id = chosen?.ownerId === state.playerId ? chosen.entityId : null;
  const site = market ? (board.markets.find(m => m[0] === id) ?? board.markets[0]) : board.center;
  if (!site) return;
  const name = market ? '市场' : '城镇中心';
  const short = price - state.resources.gold;
  const order = market ? 'exchange/' + id + '/buy/wood' : 'relief/wood';
  const selected = id === site[0] || (!market && id != null && state.actions?.some(a => a.id === order));
  const where = (selected ? '' : '选中' + name + '，') + (market ? '在木材栏点「买入」' : '点「应急购木」');
  const text = short > 0
    ? '100 木需 ' + price + ' 金，还差 ' + short + ' 金。' + (market ? '可在市场卖出多余物资。' : '攒够再去城镇中心购买。')
    : where + '。' + price + ' 金换 100 木，' + (market ? '' : '仅此一次，') + '留给伐木场。';
  return {
    key: 'timber', rank: 3, resource: 'wood', id: site[0], title: market ? '重建伐木场 · 现货' : '重建伐木场 · 应急购木',
    text, tone: 'need', point: camera(site.slice(1)), label: '定位' + name,
    highlight: selected ? state.actions?.find(a => a.id === order) : undefined,
  };
}

function lostTitle(site) {
  if (site.resource === 'food') return '恢复供粮';
  if (site.resource === 'wood') return '补回伐木产能';
  return '查看受损工场';
}

function timberSite(state) {
  const board = state.settlement;
  const center = board.center ?? board.markets?.[0];
  if (!center) return;
  const action = state.actions.find(a => a.id === 'build/lumber_camp');
  const cost = action?.cost?.wood;
  const first = cost && cost > state.resources.wood ? '木材又不足了，检查可撤销的工地。'
    : cost ? '给伐木场留 ' + cost + ' 木。' : '先保留木材，回到建造栏选伐木场。';
  return {
    key: 'rebuild', rank: 3, resource: 'wood', id: center[0], title: '先重建伐木场',
    text: first + (board.center ? '选城镇中心旁的空地，留路送木。' : '选市场旁的空地，留路送木。'), tone: 'need',
    point: camera(center.slice(1)), label: board.center ? '定位城镇中心' : '定位市场',
    highlight: action?.enabled ? action : undefined,
  };
}

// A damaged site must be backed by an observed destruction, not a missing
// card or an empty set of workers. Losses expire and never auto-rebuild.
export function recoveryTracker() {
  let previous, threatAt, quoteAt, paidAt, damage = [];
  return function update(state, reset) {
    const now = state.tick, board = state.settlement;
    if (reset) { previous = undefined; threatAt = quoteAt = paidAt = undefined; damage = []; }
    if (!board || state.observing || state.matchEnded) return [];
    const losses = new Set(board.lost);
    for (const job of previous?.jobs ?? []) {
      if (losses.has(job.id) && !damage.some(row => row.job.id === job.id)) {
        damage.push({ job, tick: now });
      }
    }
    if (state.residentCounts?.sheltered || damage.some(row => row.tick === now)) threatAt = now;
    previous = board;
    const tps = ticksPerSecond(state);
    damage = damage.filter(row => now - row.tick < 90 * tps &&
      !board.jobs.some(p => p.resource === row.job.resource && Math.hypot(
        row.job.at[0] - p.at[0], row.job.at[1] - p.at[1]) < 1500));
    const recovering = threatAt != null && now - threatAt < 60 * tps;
    const pending = [];
    for (const post of board.jobs) {
      const status = postStatus(post, state);
      if (!status || status.wait || status.key === 'closed') continue;
      const rank = { shelter: 1, blocked: 2, draft: 4, vacant: 5, away: 6, reserved: 6 }[status.key];
      if (rank > 2 && (!recovering || post.output === 'normal')) continue;
      pending.push({
        ...status, title: post.name + ' · ' + status.short, point: camera(post.at),
        rank, resource: post.resource, label: '定位工场', id: post.id, tone: rank <= 2 ? 'alarm' : 'need',
      });
    }
    // A paid rescue is still missing a mill. Don't suggest spending the
    // newly bought timber on a farm, or order a duplicate while it is built.
    const relief = woodRelief(state);
    if (quoteAt != null && state.harvest?.sales?.some(r =>
      r.tick >= quoteAt && r.resource === 'wood' && r.action === 'buy' && r.units > 0)) paidAt = now;
    quoteAt = relief ? now : undefined;
    if (paidAt != null && (state.harvest?.woodFoundation || board.jobs.some(p => p.resource === 'wood') ||
      now - paidAt >= 60 * tps)) paidAt = undefined;
    const timber = relief ?? (paidAt != null ? timberSite(state) : undefined);
    if (timber) pending.push(timber);
    for (const { job } of damage) {
      if ((timber || state.harvest?.woodFoundation) && job.resource === 'wood') continue;
      pending.push({
        id: job.id, rank: 3, resource: job.resource, title: lostTitle(job),
        text: job.name + '已被摧毁。先看别处能否补产，再决定是否重建。', tone: 'need',
        point: camera(job.at), label: '查看原址', short: job.name + '被毁',
      });
    }
    const order = { food: 0, wood: 1, gold: 2, stone: 3 };
    return pending.sort((a, b) => a.rank - b.rank || order[a.resource] - order[b.resource] || a.id - b.id);
  };
}
