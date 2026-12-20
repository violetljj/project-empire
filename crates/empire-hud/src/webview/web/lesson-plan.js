// This is a route through one real skirmish, not a second rules engine.
// Each objective follows a living site in the latest frame. No click, timer,
// notice, population delta or wallet change is evidence that an order worked.
const SITES = [
  ['farm', '农田', '居民会自己上工，不必先选人。', '在城镇中心旁留一块平地。'],
  ['lumber_camp', '伐木场', '接下来建房和造兵营都要用木材。', '放在林边空地，别压住树。'],
  ['house', '房屋', '有粮、有防护的住宅能提高繁荣度。', '靠近城镇中心，留出人行通道。'],
  ['barracks', '兵营', '把兵营放在城边，方便出兵。', '按 R 转向，给营门留条出路。'],
];
const COST = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' };
const ISSUE = {
  blocked: '位置受阻。挪开地基，避开树木、建筑和道路上的障碍。',
  outside: '超出疆界。向城镇中心靠近，让整块地基都在界内。',
  cliff: '地势太陡。换到坡下的平地。',
  funds: '库存不足。按 Esc 取消选址，等资源入库再试。',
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
    text: ISSUE[tool.issue] ?? (where + '把地基移到可建处。'),
    note: tool.issue === 'funds' ? '' : tool.issue ? '换个位置 · Esc 取消' : '左键放置 · Esc 取消' };
}

function blocked(state, action, sites) {
  const { gap, need } = budget(state, action);
  const reason = state.orderNotes?.[action.id];
  if (need === 'wood' && sites.lumber_camp) {
    const mill = sites.lumber_camp, w = mill.workers;
    const hands = w ? '工位 ' + w.assigned + '/' + w.slots + '。' : '';
    return { title: '还差 ' + gap, text: hands + (mill.built < 100 ? '伐木场施工 ' + mill.built + '%。完工后居民会自动上工。'
      : w?.slots === 0 ? '选中伐木场，点工位旁的「＋」重新开工。'
      : !w ? '选中伐木场，查看工位和送货路线。'
      : w.assigned < w.slots ? '选中伐木场，把上工改为「优先」。'
      : '等木材送回再建。若一直没有入库，选中伐木场检查道路。'),
      target: 'wood', ...locate(mill, '伐木场') };
  }
  const source = { wood: '树木', food: '浆果丛', gold: '金矿', stone: '石矿' }[need];
  return { title: gap ? '还差 ' + gap : '暂不可用', target: need,
    text: source ? '左键选中居民，右键点' + source + '。送回资源后再试。'
      : reason ?? '将鼠标移到指令上，查看还缺什么。', ...back };
}

function build(state, sites, [id, name, why]) {
  const action = state.actions.find(a => a.id === 'build/' + id);
  if (!action) return { title: '建造' + name, text: '先左键点空地取消选择，回到建造栏。' + why, ...back };
  if (!action.enabled) return { building: id, note: '建造' + name + ' · ] 加速　[ 减速', ...blocked(state, action, sites) };
  return { title: '建造' + name, text: why, building: id, action, note: budget(state, action).price, ...back };
}

function train(state, sites) {
  const camp = sites.barracks;
  const focus = locate(camp, '兵营');
  if (camp.training != null) return { title: '新兵训练中', text: '招募已经入队，不必再点。训练完成后，士兵会走出兵营。',
    note: '训练 ' + camp.training + '%', progress: camp.training, ...focus };
  const actions = state.actions.filter(a => a.kind === 'train' && a.id.startsWith('train/' + camp.id + '/'));
  if (!actions.length) return { title: '选中兵营', text: '左键点已完工的兵营，查看下方的征募指令。找不到时，先定位兵营。', ...focus };
  if (state.population >= state.populationCap) return { title: '人口已满', text: '居民和军队共用人口。检查房屋提供的名额和本局人口上限，腾出位置再征募。', ...back };
  const action = actions.find(a => a.enabled) ?? actions[0];
  if (!action.enabled) return blocked(state, action, sites);
  return { title: '征募' + action.label, text: '点击下方「' + action.label + '」，花费资源开始训练。', action, note: budget(state, action).price, ...focus };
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
      text: '居民会自动施工。可以选中地基查看进度，或按 ] 加速、[ 减速。',
      note: '施工 ' + site.built + '%', ...locate(site, name) };
  }
  if (!soldier && !marched) return { step: 5, ...train(state, sites) };
  if (!marched) {
    const chosen = state.selection.some(s => s.ownerId === state.playerId && s.entityId === soldier.id);
    const name = soldier.name ?? '新兵';
    return { step: 6, title: chosen ? '下达移动令' : '找到新兵', ...locate(soldier, name),
      text: chosen ? '右键点远一点的空地，让' + name + '沿路前进。途中再点右键就能改道。'
        : '点「定位' + name + '」，再用左键拖框圈住画面正中。新兵被屋顶挡住也能选中。' };
  }
  return { step: 7, title: '选择你的胜路', target: 'hegemony-chip', label: '查看霸业', open: 'victory',
    text: '守军已经出发。你可以进攻敌城，也可以保护商路、争夺地区。点右上角王冠查看称霸条件。' };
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

export function placementPlan(state, tool) {
  const id = tool.building;
  const site = SITES.find(([key]) => key === id);
  const name = state.actions.find(a => a.id === 'build/' + id)?.label.replace(/^建造/, '')
    ?? state.names?.[id] ?? site?.[1] ?? '建筑';
  return placingHint(tool, name, site?.[3]);
}
