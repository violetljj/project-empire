// One immediate decision and, at most, one other problem to watch. Only offer a
// command present on this seat's current card; selecting a soldier, watching a
// replay, or playing a different civilisation can change the catalogue entirely.
import { realmAdvice } from './realm-advice.js';
import { raidAdvice } from './realm-start.js';
import { ageName } from './court.js';
import { camera, household, postFor, postStatus } from './city-facts.js';

const GOODS = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' };

// The HUD knows today's capacity, not the match ceiling. A free bed and
// room for another resident in the workforce are separate decisions.
export const housingStatus = state => household(state);

function quote(action, stock) {
  const amount = resource => (action.cost?.[resource] ?? 0) - (action.enabled ? 0 : stock[resource]);
  return Object.keys(GOODS).filter(k => amount(k) > 0).map(k => `${amount(k)} ${GOODS[k]}`).join(' · ');
}

function jobAdvice(state, item, idle) {
  const w = item.workers;
  const name = state.names[item.defId];
  const post = postFor(state, item.entityId);
  const status = postStatus(post, state);
  if (status && !['closed', 'vacant'].includes(status.key) && !status.wait) {
    return { ...status, short: undefined, title: name + ' · ' + status.short,
      tone: status.key === 'blocked' ? 'alarm' : undefined, point: camera(post.at), label: '定位工场' };
  }
  if (item.stopReason === 'blocked') {
    return { title: '疏通送货路线', tone: 'alarm', text: `${name}的货物送不出去。检查通往城镇中心或市场的路。` };
  }
  if (item.stopReason === 'sheltered') return;
  if (w.assigned > 0 && item.output === 'stopped' && item.stopReason === 'no_workers')
    return { title: '等待工人返岗', text: `${name}有人留岗但暂未生产。征召或建造结束后，居民会自行返回。` };
  const job = suffix => state.actions.find(a => a.enabled && a.id === `workers/${item.entityId}/${suffix}`);
  if (!w.slots || (idle && w.assigned >= w.slots)) {
    const action = job(`slots/${w.slots + 1}`);
    if (action) return {
      title: w.slots ? '增派人手' : '重新开放工位',
      text: w.slots ? `${name}已满员。再开一个工位，待命居民会自动上工。` : `${name}没有开放工位。重新开放后，居民才能上工。`,
      action, label: '增加工位', note: `${w.slots} → ${w.slots + 1}`,
    };
  }
  if (w.assigned < w.slots) {
    const canDraw = !post || status?.risk;
    const action = canDraw && w.priority !== 'high' ? job('priority/high') : undefined;
    const text = `${name}有 ${w.slots - w.assigned} 个空位。` + (status?.text ??
      (idle ? '居民会自行入岗，不必逐个指派。' : '先从其他工场调减工位，腾出人手。'));
    return { title: '补充工场人手', text, action, label: '优先上工' };
  }
  if (status?.wait) return { title: status.title, text: status.text };
}

function ageAdvice(state, p) {
  const title = `迈向${ageName(state, p.targetAge)}`;
  if (p.current >= p.threshold) {
    const canOpen = state.actions.some(a => a.kind === 'advance_age' && a.enabled);
    const raid = raidAdvice(state);
    if (canOpen) return { title, text: raid?.payment ?? '晋升条件已满足。查看可选路线，再决定如何晋升。',
      open: 'chooser', label: '选择晋升路线' };
    // Only jump to a living, completed, own center. The ledger next to
    // this action already shows the price; a jump never selects or buys.
    const center = state.settlement?.center;
    if (center && !state.selection.some(s => s.entityId === center[0])) return {
      title, ageGoal: true, text: '回城后左键选中城镇中心，查看晋升选项。',
      point: camera(center.slice(1)), label: '定位城镇中心',
    };
    const text = center ? '检查下方晋升选项的条件。' : '晋升进度已满，需在完工的城镇中心选择路线。';
    return { title, ageGoal: true, text, open: 'ledger', label: '查看晋升条件' };
  }
  const sources = p.sources;
  const has = kind => sources.some(s => s.kind === kind);
  let text;
  if (has('plunder')) {
    const raid = raidAdvice(state);
    text = raid?.advice ?? raid?.ledger ?? '劫掠和食物分别计分。查看晋升条件，缺哪项就补哪项。';
  } else if (has('prosperity')) text = state.firstHome
    ? '房屋有粮、有防护，就能提高繁荣度。'
    : '住宅升级能提高繁荣度。选中住宅查看还缺什么。';
  else if (has('gold')) text = '晋升要花黄金。可在采矿营地增加工位，优先攒足金库。';
  else if (has('patent')) text = '完成科技研究可积累专利。选中能研发的建筑，查看可选科技。';
  else if (has('fame')) text = sources.length === 1 && state.civMechanics?.fame?.raidPoints > 0
    ? '还差 ' + (p.threshold - p.current) + ' 名望。同一处袭掠有冷却，换个目标再出击。'
    : '袭掠或赢得战斗积累名望。晋升看累计值，召唤英雄不扣进度。';
  else text = '查看各项进度，补齐晋升条件。';
  return { title, ageGoal: true, text, open: 'ledger', label: '查看晋升条件', note: `${p.current}/${p.threshold}`, progress: p };
}

export function cityAdvice(state, opening) {
  const c = state.residentCounts;
  if (c.sheltered) return [{ key: 'shelter', title: `${c.sheltered} 人避难`, tone: 'alarm',
    text: '守住街口，等敌军撤走。安全后居民会自行复工。' }];
  const realm = realmAdvice(state);
  if (state.delegation?.economy) return [
    { title: '查看副官分工', text: '副官正安排建造和生产。', open: 'deputy', label: '调整分工' },
    ...realm.filter(a => a.tone === 'alarm').slice(0, 1),
  ];

  const list = [];
  const gap = key => state.needGaps.find(g => g.need === key)?.houses;
  const build = id => state.actions.find(a => a.id === 'build/' + id);
  function plan(title, text, action) {
    const item = { title, text };
    if (action) {
      const price = quote(action, state.resources);
      if (action.enabled) Object.assign(item, { action, label: action.label.replace(/^建造/, '') + '选址', note: price });
      else if (price) item.short = `${action.label}还差 ${price}`;
    }
    list.push(item);
    return item;
  }

  const item = state.selection.length === 1 && state.selection[0];
  const work = item?.workers && item.ownerId === state.playerId && jobAdvice(state, item, c.idle);
  const selectedFood = work && ['farm', 'terraced_vineyard'].includes(item.defId);
  if (work?.tone === 'alarm' || selectedFood) list.push(work);
  const food = gap('food'), market = gap('market'), protection = gap('protection');
  const { full, atTarget } = housingStatus(state);
  const farm = build('farm') ?? build('terraced_vineyard');
  const forage = state.civMechanics?.herd?.pastures[0];
  const pasture = forage && build(forage.pastureDefId);
  const p = state.mechanics?.ageProgress;
  // An exempt anchor can open an inland site. Do not send workers straight
  // to a farm that still requires coverage, or order a second well mid-build.
  const reach = state.civMechanics?.influence;
  const anchor = reach?.anchors.find(a => reach.exemptBuildingDefIds.includes(a.buildingDefId) && build(a.buildingDefId));
  const water = reach?.terrainAnchors?.length ? '靠近水域也能建。' : '';
  const source = farm ?? pasture;
  const needsReach = anchor && source && !reach.exemptBuildingDefIds.includes(source.id.slice('build/'.length));
  // Builders count as working even before the first anchor is usable.
  const openingSite = state.influenceAnchorState === 'missing' && !c.working && !c.hauling;
  if (needsReach && (openingSite || state.influenceAnchorState === 'building')) {
    const order = build(anchor.buildingDefId);
    const name = order.label.replace(/^建造/, '');
    const crop = source.label.replace(/^建造/, '');
    if (state.influenceAnchorState === 'building') {
      plan(`等待${name}落成`, `等它完工，再在周围 ${anchor.radiusTiles} 格内建${crop}。`);
    } else {
      plan(`先建${name}`, `内陆先建${name}，再在周围 ${anchor.radiusTiles} 格内建${crop}。${water}`, order).opening = name;
    }
    if (p) list.push(ageAdvice(state, p));
    return list.slice(0, 2);
  }

  if (food) {
    if (forage) {
      const slaughter = state.actions.find(a => a.id === 'target/slaughter_1');
      if (slaughter) plan('为住宅补粮', slaughter.enabled
        ? `${food} 座住宅缺粮。点击下方「宰杀一头」补充食物。`
        : '宰杀点暂不可用。检查附近有无牲畜，并等待当前任务结束。');
      else if (state.mechanics?.pastures.some(x => x.livestockCount > 0))
        plan('为住宅补粮', `${food} 座住宅缺粮。选中牧场旁的宰杀点，宰杀附近牲畜。没有就先建一个。`, build(forage.slaughterSiteDefIds[0]));
      else plan('为住宅补粮', `${food} 座住宅缺粮。让牧场繁育牲畜，留出补给。`, pasture);
    } else plan('为住宅补粮', `${food} 座住宅缺粮。先把产粮工场调为优先，有人手再扩建。`, farm);
  }
  if (work && !work.tone && !selectedFood) list.push(work);
  list.push(...realm.filter(a => a.tone === 'alarm'));
  const tribute = realm.find(a => a.templeId != null && (!state.selection.length || a.templeId === item?.entityId));
  if (tribute) list.push(tribute);
  if (full) plan('检查人口上限', '居民和军队共用名额。达到本局上限后，建房也不能扩容。');
  else if (atTarget && item?.ownerId === state.playerId && item.houseTier != null && item.residents === 0)
    plan('增开工位', '近处的工人可能搬来。要新增居民，先增开有效工位。');
  // Construction workers already count as working. Show the next site
  // rather than a second farm, or a home that cannot yet be selected.
  const home = build('house');
  if (state.firstHome === 'house_building') {
    plan('等待首户落成', '房屋落成后，供应食物、保障防护就能提高繁荣度。');
  } else if (state.firstHome === 'farm_building' || state.firstHome === 'farm_ready') {
    plan('在城镇中心旁建房', home
      ? '把房屋建在城镇中心的保护范围内。供粮和防护都能提高繁荣度。'
      : '取消选择，回到建造盘。在城镇中心旁建一座房屋。', home);
  } else if (!food && c.idle > 0 && !c.working && !c.hauling && source) {
    const place = needsReach && state.influenceAnchorState === 'ready'
      ? `${build(anchor.buildingDefId).label.replace(/^建造/, '')}附近` : '城边';
    const crop = source.label.replace(/^建造/, '');
    plan(`先建${crop}`, `${c.idle} 名居民待命。在${place}建好${crop}后，居民会自动上工。`, source).opening = crop;
  } else if (opening && !source && state.selection.length && !food && c.idle && !c.working && !c.hauling) {
    // Preserve the goal, never a stale build command from another selection.
    plan(`先建${opening}`, `取消当前选择，回到建造栏，选择${opening}并放置。`).opening = opening;
  }
  if (p && p.current >= p.threshold) list.push(ageAdvice(state, p));
  if (protection) {
    const defence = build('outpost') ?? build('watch_tower');
    const site = defence?.label.replace(/^建造/, '') ?? state.names?.outpost ?? '哨站';
    plan('住宅待设防', `${protection} 座住宅缺少防护。可在附近建${site}或城墙。`, defence);
  }
  // Some seats never unlock markets. Do not offer one just because homes request it.
  if (market && build('market')) plan('住宅离市场太远', `${market} 座住宅在市场范围外。就近建市场，给商车留条路。`, build('market'));
  if (item?.ownerId === state.playerId && item.defId === 'market' && reach?.anchors.some(a => a.buildingDefId === item.defId))
    plan('在市场旁设工场', '在市场附近设工场，给住宅留条通路。食物和防护齐备，远住的工人就能搬来。');
  list.push(...realm.filter(a => a.tone === 'need' && a !== tribute));
  if (c.idle >= 3 && (c.working || c.hauling)) plan('居民待命', `${c.idle} 人尚未上工。选中工场增开工位，或在附近建伐木场。`, build('lumber_camp'));
  if (p && p.current < p.threshold) list.push(ageAdvice(state, p));
  list.push(...realm.filter(a => !a.tone));
  if (!list.length) {
    if (market) plan('查看住户需求', `${market} 座住宅缺市场覆盖。当前指令盘不能建市场，可先保障食物和防护。`);
    else if (!state.actions.some(a => a.kind === 'build') && state.selection.length) plan('查看建造选项', '取消当前选择，回到建造栏。选中工场可调整工位。');
    else plan('查看工场与住宅', '居民会自行上工。选中工场可调整工位，选中房屋可查看住户需求。');
    list[0].tone = 'calm';
  }
  return list.slice(0, 2);
}
