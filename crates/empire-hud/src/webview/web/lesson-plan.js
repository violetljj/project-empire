// This is a route through one real skirmish, not a second rules engine.
// Each objective follows a living site in the latest frame. No click, timer,
// notice, population delta or wallet change is evidence that an order worked.
import { camera, postStatus, woodRelief } from './city-facts.js';
import { siteImpact } from './city-streets.js';
const SITES = [
  ['farm', '农田', '居民会自动上工。', '在城镇中心旁留一块平地。'],
  ['lumber_camp', '伐木场', '房屋和兵营都要木材。', '选城镇中心旁的空地，留路送木。'],
  ['house', '房屋', '供粮、防护都能提高繁荣。', '靠近城镇中心，留出人行通道。'],
  ['barracks', '兵营', '建在城边，给营门留条路。', '按 R 转向，给营门留条出路。'],
];
const COST = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' };
const SUPPLY = { food: ['farm', '农田'], wood: ['lumber_camp', '伐木场'], gold: ['mining_camp', '采矿营地'] };
const ISSUE = {
  blocked: '位置受阻，避开林木和建筑。',
  outside: '靠近城镇中心，把整块地基移到界内。',
  cliff: '地势太陡。换到坡下的平地。',
  funds: '库存不足，按 Esc 取消，等资源入库。',
};
const locate = (site, name) => ({ point: [site.x / 1000, site.y / 1000], label: '定位' + name });
const back = { open: 'home', label: '回城查看' };

function budget(state, action) {
  const amounts = Object.entries(COST).filter(([key]) => action.cost?.[key]);
  const short = amounts.filter(([key]) => action.cost[key] > state.resources[key]);
  const sum = (entries, have) => entries.map(([key, name]) =>
    (action.cost[key] - (have ? state.resources[key] : 0)) + ' ' + name).join(' · ');
  return { price: sum(amounts, false), gap: sum(short, true), need: short[0]?.[0] };
}

function placingHint(tool, name, where = '') {
  return { title: '放置' + name, building: tool.building, ...back,
    text: ISSUE[tool.issue] ?? (where || '把地基移到可建处。'),
    note: tool.issue === 'funds' ? '' : tool.issue ? 'Esc 取消' : '左键放置 · Esc 取消' };
}

export function blockedOrder(state, action, sites = {}) {
  const { gap, need } = budget(state, action);
  if (!need) return { title: '暂不可用', ...back,
    text: state.orderNotes?.[action.id] ?? '将鼠标移到指令上，查看还缺什么。' };
  // This opening only runs with managed residents. A direct gather order on
  // a resource node is rejected. A foundation, unlike a job, cannot deliver.
  const shortage = { title: '还差 ' + gap, target: need };
  const [id, name] = SUPPLY[need] ?? [];
  const source = sites[id];
  const jobs = state.settlement?.jobs;
  const post = jobs?.find(job => job.resource === need && job.output === 'normal')
    ?? jobs?.find(job => job.resource === need);
  if (post || source) {
    const w = post ?? source.workers;
    const hands = w ? '工位 ' + w.assigned + '/' + w.slots + '。' : '';
    const status = postStatus(post, state);
    const focus = post ? { point: camera(post.at), label: '定位' + post.name } : locate(source, name);
    if (status) return { ...shortage, ...focus, text: hands + status.text,
      note: status.short + (status.wait ? ' · 顶栏可加速' : ''),
    };
    return { ...shortage, ...focus, text: hands + (!post && source.built < 100
      ? name + '施工 ' + source.built + '%，完工后自动上工。'
      : w?.slots === 0 ? '选中工场，点工位旁的「＋」重新开工。'
      : !w ? '选中工场，查看工位和送货路线。'
      : w.assigned < w.slots ? '选中工场，把上工改为「优先」。'
      : '等' + COST[need] + '送回再试。若一直没有入库，选中工场检查道路。') };
  }
  const build = id && state.actions.find(a => a.id === 'build/' + id && a.enabled);
  if (build) return { ...shortage, ...back, action: build, building: id,
    text: '先建' + name + '，给居民留出送货通道。' };
  const relief = need === 'wood' && woodRelief(state);
  if (relief) return { ...relief, ...shortage };
  const market = state.settlement?.markets?.[0];
  if (market) return { ...shortage, point: camera(market.slice(1)), label: '定位市场',
    text: need === 'gold' ? '选中市场，查看卖出多余物资能换多少黄金。'
      : '选中市场，查看买入' + COST[need] + '的现货报价。' };
  return { ...shortage, ...back, text: need === 'wood'
    ? '先给伐木场留料。检查未完工的地基和队列，有无可退的木材。'
    : name ? '查看' + name + '的工位和建造条件。居民会上工送货。' : '查看市场的建造条件和石材报价。' };
}

function build(state, sites, [id, name, why]) {
  const action = state.actions.find(a => a.id === 'build/' + id);
  if (!action) return { title: '建造' + name, text: '左键点空地，回到建造栏。', ...back };
  if (!action.enabled) {
    const need = blockedOrder(state, action, sites);
    return { building: id, ...need, title: name + ' · ' + need.title };
  }
  return { title: '建造' + name, text: why, building: id, action, note: budget(state, action).price, ...back };
}

function train(state, sites) {
  const camp = sites.barracks;
  const focus = locate(camp, '兵营');
  if (camp.training != null) return { title: '新兵训练中', text: '留出营门，新兵会从这里出营。',
    note: '训练 ' + camp.training + '%', progress: camp.training, ...focus };
  const actions = state.actions.filter(a => a.kind === 'train' && a.id.startsWith('train/' + camp.id + '/'));
  if (!actions.length) return { title: '选中兵营', text: '左键点兵营，调出征募指令。', ...focus };
  if (state.population >= state.populationCap) return { title: '人口已满', text: '居民和士兵共用名额。查看人口上限，先腾出空位。', ...back };
  const action = actions.find(a => a.enabled) ?? actions[0];
  if (!action.enabled) return blockedOrder(state, action, sites);
  return { title: '征募' + action.label, text: '点下方「' + action.label + '」开始训练。', action, note: budget(state, action).price, ...focus };
}

export function openingPlan(state, lesson, marched) {
  const { sites, soldier } = lesson;
  // Allow pipelining: the next job can be placed while the previous one is being built.
  const missing = SITES.findIndex(([id]) => !sites[id]);
  if (missing >= 0) {
    const prior = SITES.slice(0, missing).reverse().find(([id]) => sites[id].built < 100);
    const plan = build(state, sites, SITES[missing]);
    if (prior && plan.action) plan.receipt = prior[1] + '施工 ' + sites[prior[0]].built + '%';
    return { step: missing + 1, ...plan };
  }
  const waiting = SITES.findIndex(([id]) => sites[id].built < 100);
  if (waiting >= 0) {
    const [id, name] = SITES[waiting], site = sites[id];
    return { step: 4, title: name + '施工中', building: id, progress: site.built,
      text: site.building ? '点时钟旁的 2× 或 4× 加速。'
        : '工人还没到。若进度不动，检查道路和待命居民。',
      note: '施工 ' + site.built + '%', ...locate(site, name) };
  }
  if (!soldier && !marched) return { step: 5, ...train(state, sites) };
  if (!marched) {
    const chosen = state.selection.some(s => s.ownerId === state.playerId && s.entityId === soldier.id);
    const name = soldier.name ?? '新兵';
    return { step: 6, title: chosen ? '下达移动令' : '找到新兵', ...locate(soldier, name),
      text: chosen ? '右键点远处空地，再点一次可改道。'
        : '定位后，按住左键框选画面中央的新兵。' };
  }
  return { step: 7, title: '选择你的胜路', target: 'hegemony-chip', label: '查看霸业', open: 'victory',
    text: '守军已出发。点王冠，查看争旗和通商的获胜条件。' };
}

// A move echo acknowledges submission only. Wait for the actual recipient
// to travel; never count a scout, a rally, or the act of selecting a soldier.
export function marchTracker() {
  let previous, start, marched = false;
  return (soldier, reset) => {
    if (reset) { previous = start = undefined; marched = false; }
    if (soldier?.move != null && !marched) {
      if (start?.id !== soldier.id || start.move !== soldier.move) {
        start = { ...(previous?.id === soldier.id ? previous : soldier), move: soldier.move };
      }
      marched = Math.hypot(start.x - soldier.x, start.y - soldier.y) >= 250;
    }
    previous = soldier;
    return marched;
  };
}

export function placementPlan(state, tool, lesson) {
  const id = tool.building;
  const site = SITES.find(([key]) => key === id);
  const order = state.actions.find(a => a.id === 'build/' + id);
  const name = order?.label.replace(/^建造/, '')
    ?? state.names?.[id] ?? site?.[1] ?? '建筑';
  const plan = placingHint(tool, name, site?.[3]);
  const impact = siteImpact(state, tool);
  if (impact && !tool.issue) {
    plan.text = site?.[3] || '看好朝向，给居民和队伍留出通路。';
    plan.note = impact + ' · 左键放置';
  }
  // A single opening site can spend the last timber. Quote this seat's
  // current prices; a mill foundation already reserves a source of timber.
  if (lesson && site && id !== 'lumber_camp' && !lesson.sites.lumber_camp &&
      order?.enabled && tool.point && !tool.issue) {
    const mill = state.actions.find(a => a.id === 'build/lumber_camp' && a.enabled);
    const left = state.resources.wood - (order.cost?.wood ?? 0);
    const gap = (mill?.cost?.wood ?? 0) - left;
    if (left >= 0 && gap > 0) plan.text = '建后剩 ' + left + ' 木，伐木场还差 ' + gap + '。按 Esc 可先留料。';
  }
  return plan;
}
