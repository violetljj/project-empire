// Short editorial descriptions, not mechanics. Only use live rules for a
// threshold, recipe, price, progress, branch or a place on the battlefield.
import { camera, postStatus } from './city-facts.js';
import { unlockNames } from './court.js';
import { ticksPerSecond } from './race-reading.js';

export const playstyles = {
  aegis_kingdom: ['繁荣', '轻 · 经营住宅', '重骑绕后，或用长弓据守隘口'],
  steppe_khanate: ['劫掠与粮食', '高 · 游猎迁营', '打完一处换一处，别忘了牧群'],
  xuanyao_dynasty: ['繁荣', '中 · 连坊巡税', '房屋、作坊与市场同坊增产'],
  crescent_sultanate: ['黄金', '中 · 调度商队', '急雇佣兵，还是留金晋升？'],
  frostwolf_jarldom: ['累计名望', '高 · 分兵侵扰', '不靠常规商车，袭工场、争旗位'],
  solaris_dominion: ['俘虏与贡品', '高 · 护送控场', '鹰羽斥候猎敌，留人守住归路'],
  aurelian_empire: ['时代资源与建筑', '中 · 守城控线', '城防随时代加固，城外仍要驻军'],
  ironforge_guild: ['专利', '高 · 兼顾研发与冶炼', '研究先行，炉坊靠矿、军械坊靠炉'],
};

const branchStyle = {
  knightly_order: '重骑绕后，避开枪阵',
  monastic_order: '长弓守隘，留兵防绕后',
  civil_court: '先经营城内',
  frontier_court: '前出夺旗',
  lantern_court: '铺开视野，远程接战',
  fortress_court: '倚塔扼守路口',
  maritime_court: '水面有路可走再选',
  arsenal_court: '迎击骑兵，稳住陆路',
};

export function branchCost(state, age, id, landmark) {
  const stage = state.civMechanics?.ageBranch?.transitions.find(t => t.targetAge === age);
  const other = stage?.choices.find(c => c.id !== id);
  if (other) {
    const lost = unlockNames(state, age, other.id)[0] ?? other.displayName;
    return [branchStyle[id], '放弃' + lost].filter(Boolean).join('。\n') + '。';
  }
  const alternative = state.settlement?.landmarks;
  if (!alternative) return '';
  const focus = alternative.branches[id];
  const text = !landmark ? '就地晋升，不用外派工人。'
    : alternative.prior < alternative.required ? '地标还需 ' + (alternative.required - alternative.prior) + ' 座本时代建筑。'
    : !landmark.enabled ? '检查费用与待命工人。'
    : '前置地标要派工、护住工地。';
  return [focus, text].filter(Boolean).join('　');
}

const resources = { food: '粮', gold: '金', wood: '木', stone: '石' };
// The host sends names for the current selection and queue, not for
// unselected or undiscovered buildings. These are labels, not targets:
// the applicable ids and rewards must still come from the seat's rule.
const siteName = { farm: '农田', lumber_camp: '伐木场' };
const bill = cost => Object.entries(cost ?? {}).filter(([, n]) => n > 0).map(([id, n]) => n + resources[id]).join('、');
const at = (site, label) => site ? { point: camera(site.slice(1)), label } : {};

export function redemptionTip(state, id) {
  if (!id.startsWith('redeem/')) return;
  const rule = state.civMechanics?.capture;
  if (!rule) return;
  const choice = '此人不能再献贡。';
  if (id.endsWith('/resources')) {
    const reward = bill(rule.resourceReward);
    return reward ? '立即获得 ' + reward + '。' + choice : choice;
  }
  if (id.endsWith('/labor')) return '需人口名额和出殿空地。劳役采石，运回才入库。' + choice;
}

// The command card, rather than the full roster, tells us which hunters
// the selected building can actually field at the current age.
export function hunterRecruitment(state) {
  const capture = state.civMechanics?.capture;
  if (!capture || state.age !== 'dark' || state.mechanics?.captives?.length
    || state.mechanics?.temples?.some(t => t.targetAge)) return;
  const options = state.actions.filter(a => a.kind === 'train'
    && capture.captorDefIds?.includes(a.id.split('/').at(-1)));
  const train = options.find(a => a.enabled) ?? options[0];
  if (!train) return;
  const name = state.names?.[train.id.split('/').at(-1)] ?? train.label;
  const health = Math.round(capture.hpThresholdBps / 100);
  return { title: '先用' + name + '俘敌', firstGain: true, highlight: train,
    text: '让' + name + '把敌步兵打到生命不足 ' + health + '%。押回金字塔后，选神殿「献贡加层」升代。',
    note: train.enabled ? '民兵能掩护，不能代替猎手俘敌。' : '悬停查看征募条件。' };
}

// Announce the first escort and first return once. A save may open with
// prisoners already in transit or in a temple; that isn't a new success.
export function firstReturnTracker() {
  let ready = false, captured = false, delivered = false;
  return (state, reset) => {
    const active = state.civMechanics?.capture && state.mechanics && state.age === 'dark' && !state.observing && !state.matchEnded;
    if (reset || !active) ready = captured = delivered = false;
    if (!active || delivered) return;
    const group = state.mechanics?.captives ?? [];
    const held = group.some(c => c.status === 'held');
    const moving = group.some(c => c.status === 'escorting');
    const message = held ? '俘虏已押回 · 选中神殿查看「献贡加层」'
      : moving && !captured ? '猎手已俘敌 · 护住归路' : undefined;
    captured ||= moving;
    delivered = held;
    if (ready) return message;
    ready = true;
  };
}

export function altarQueue(state, id = state.selection?.[0]?.entityId) {
  if (id == null) return '';
  const waiting = state.productionQueue?.filter(q => q.buildingId === id).length;
  return waiting ? `神殿生产中 · 等队列清空后献贡（剩 ${waiting} 项）` : '';
}

function firstCaptive(state, m, rule) {
  const board = state.settlement;
  const stages = rule.stagedBuilding?.stages ?? [];
  const due = ['dark', 'feudal', 'castle', 'imperial'].indexOf(state.age);
  const candidates = (m.temples ?? []).filter(t => stages[t.level] && t.level <= due);
  const stock = t => (m.captives ?? []).filter(c => c.status === 'held' && c.buildingId === t.entityId).length;
  const picked = state.selection?.length === 1 && state.selection[0];
  const temple = m.temples?.find(t => t.targetAge)
    ?? candidates.find(t => t.entityId === picked?.entityId && stock(t) >= stages[t.level].captives)
    ?? candidates.find(t => t.level === due && stock(t) >= stages[t.level].captives)
    ?? candidates.find(t => t.level === due) ?? candidates[0];
  const site = temple && state.places?.[temple.entityId];
  const held = temple ? stock(temple) : 0;
  const moving = m.captives?.find(c => c.status === 'escorting');
  const place = moving && state.places?.[moving.targetEntityId];
  const when = stages[temple?.level ?? 0];
  const hunter = (rule.capture.captorDefIds ?? []).map(id => state.names?.[id]).filter(Boolean).join('或') || '猎手';
  if (temple?.targetAge) return {
    templeId: temple.entityId, title: '神殿正在加层', text: '保护工地。已经献贡，不必再交一次。',
    point: site, label: '定位神殿',
  };
  if (held && when && held >= when.captives) {
    const price = [when.captives + ' 名俘虏', bill(when.resources)].filter(Boolean).join('、');
    const choice = held === when.captives ? '本殿正好 ' + held + ' 人，换物资就不够了。' : '本殿已押回 ' + held + ' 人。';
    const waiting = altarQueue(state, temple.entityId);
    return { templeId: temple.entityId, tribute: true, title: waiting || '已押回 · 献贡加层',
      text: '选中神殿，点「献贡加层」。需 ' + price + '。\n' + choice,
      point: site, label: '定位神殿' };
  }
  if (moving) return {
    escort: true, title: temple ? '已俘敌 · 护住归路' : '已俘敌 · 先建神殿', point: place, label: '定位押送队',
    text: temple ? '猎手正押俘回殿。派人护住归路，别让敌方增援围住押送者。'
      : '已有俘虏在途。先建太阳神金字塔，猎手才能把俘虏交回来。',
  };
  if (!board?.hunter) return {
    title: '升代先征募猎手', text: '用' + hunter + '击伤敌步兵，俘获后押回金字塔。骑兵、器械和商车不算。',
  };
  const health = Math.round(rule.capture.hpThresholdBps / 100);
  const text = '用' + hunter + '把敌步兵打到生命不足 ' + health + '%，押回金字塔再献贡。';
  if (!board.quarry) return {
    title: '升代靠' + (state.names?.[rule.capture.captorDefIds?.[0]] ?? '猎手') + '俘敌步兵',
    text: text + '先侦察，骑兵和商车抓不了。',
    ...at(board.hunter, '定位猎手'),
  };
  return {
    title: held ? '补足俘虏' : '猎手接战',
    text: text + '已见可尝试的目标，别让其他兵先击杀。', ...at(board.quarry, '查看敌兵'),
  };
}

// Burning a batch spends wood, not a stockpile of a second resource.
// If any mill is already shipping, a closed mill is not the bottleneck.
export function furnaceFuel(state) {
  const foundry = state.mechanics?.chain?.foundries.find(f => f.status === 'waiting_charcoal');
  const rule = state.civMechanics?.chain;
  if (!foundry || !rule) return;
  const board = state.settlement;
  const jobs = board?.jobs?.filter(j => j.resource === 'wood') ?? [];
  const mill = jobs.find(j => postStatus(j, state)?.wait) ?? jobs[0];
  const status = postStatus(mill, state);
  const text = status?.key === 'closed' ? '在伐木场点「＋」开放岗位。'
    : status ? '伐木场：' + status.text
    : board?.markets?.length ? '可在市场买木，或建伐木场。' : '检查伐木场，缺少时先补建。';
  return {
    title: '炉坊缺木材',
    text: '每批烧炭用 ' + rule.woodPerBatch + ' 木材。' + text,
    point: mill ? camera(mill.at) : state.places?.[foundry.entityId],
    label: mill ? '定位伐木场' : '定位炉坊',
  };
}

// The treasury balance is spendable. Neither historical awards nor an
// uncapped food surplus can cover missing plunder. Only the sim announces
// the current transition; it disappears while an age is in the queue.
export function raidAdvice(state) {
  const m = state.mechanics, rules = state.civMechanics?.plunder;
  const stage = m?.ageProgress;
  if (!stage || !rules) return;
  const price = rules.ageCosts?.find(c => c.targetAge === stage.targetAge);
  if (!price || !Number.isFinite(m.plunderBalance)) return;
  const missing = price.plunder - m.plunderBalance;
  if (missing > 0) {
    const raid = rules.rewards?.find(a => a.trigger === 'raid_resource');
    const seconds = raid?.perTargetCooldownTicks / ticksPerSecond(state);
    const repeat = seconds > 0 && Number.isInteger(seconds) ? '同一处冷却 ' + seconds + ' 秒。' : '';
    const names = raid?.targetDefIds?.map(id => state.names?.[id] ?? siteName[id]).filter(Boolean).slice(0, 2);
    const target = names?.[0] || '采集点';
    const example = names?.join('、') || '采集点';
    const hit = raid ? '命中敌方' + example + '可得 ' + raid.amount + ' 劫掠。' : '找守军薄弱的工场。';
    const gain = raid && raid.amount >= missing ? '换一处' + target + '袭击，拿到劫掠就撤。'
      : '侦察敌方' + example + '，优先袭击无人防守的。';
    return {
      title: '出城袭掠',
      text: (raid ? '打中敌方' + target + '得 ' + raid.amount + ' 劫掠。' : hit) + '\n留兵守自家伐木场。',
      advice: '还差 ' + missing + ' 劫掠。' + gain,
      ledger: '还差 ' + missing + ' 劫掠。' + hit + repeat,
    };
  }
  const food = (price.resources?.food ?? 0) - state.resources?.food;
  if (food > 0) {
    const order = state.actions?.find(a => a.id === 'target/slaughter_1');
    const step = order?.enabled ? '可点「宰杀一头」补粮。'
      : !m.pastures?.length ? '先建牧场繁育牲畜。'
      : m.pastures.some(p => p.livestockCount) ? '选中牧场旁的宰杀点补粮。' : '等牧场繁育牲畜，再到宰杀点补粮。';
    return { title: '还差 ' + food + ' 粮', text: '劫掠已够。' + step,
      ledger: '劫掠已够，还差 ' + food + ' 粮。' + step };
  }
  if (stage.current >= stage.threshold) {
    const expense = [price.plunder + ' 劫掠', bill(price.resources)].filter(Boolean).join('、');
    const payment = '晋升要花 ' + expense + '。';
    const selected = state.actions?.some(a => a.kind === 'advance_age' && a.enabled);
    const text = payment + (selected ? '点下方的时代按钮选择晋升路线。' : '选中城镇中心查看晋升。');
    return { title: '晋升费用已齐', text, ledger: text, payment };
  }
}

export function firstGain(state) {
  const m = state.mechanics, r = state.civMechanics;
  if (!m || !r) return;
  const age = m.ageProgress;
  const board = state.settlement;
  const stage = r.ageProgress?.transitions.find(t => t.targetAge === age?.targetAge);
  if (r.capture) return firstCaptive(state, m, r);
  if (r.plunder) {
    if (!age && r.ageProgress) return;
    return raidAdvice(state) ?? { title: '出城袭掠', text: '侦察敌方农田、伐木场，别让自家伐木场失守。' };
  }
  if (r.fame) {
    const rule = r.fame, tags = rule.raidTargetTags ?? [];
    const sites = [tags.includes('economic') && '工场', tags.includes('house') && '住宅',
      tags.includes('barracks') && '兵营'].filter(Boolean);
    const site = sites.length > 1 ? sites.slice(0, -1).join('、') + '或' + sites.at(-1) : sites[0];
    const raid = site && rule.raidPoints > 0
      ? '打伤敌方' + site + ' +' + rule.raidPoints + ' 名望。' : '击杀敌军积累名望。';
    return { title: '不造常规市场', text: raid + '\n晋升看累计名望，召英雄花余额。' };
  }
  if (r.chain && r.patent) {
    const shortage = furnaceFuel(state);
    const increment = r.patent.pointsPerTech + (m.patents?.researched ?? 0) * r.patent.bonusPerPriorTech;
    if (shortage) return { ...shortage, text: shortage.text + '不用甲械的研究仍能赚专利。' };
    return {
      title: m.patents?.researched ? '下一项研究' : '先研一项科技',
      text: '完成新研究得 ' + increment + ' 专利。缺甲械就先选不用甲械的科技；木轨连矿，炉坊紧靠军械坊。',
    };
  }
  if (r.ward) return m.wards?.some(w => w.combinations.some(c => c.matchedTags.length === c.requiredTags.length)) ? {
    title: '成坊后的巡税', text: '官吏自动巡坊。堵路会耽误收税，不会取消组合。',
  } : {
    title: '先成一坊', text: '同一坊内凑齐房屋、坊区作坊和市场，训练官吏巡税。重复建房不能替代作坊，升代还看繁荣。',
  };
  if (r.mercenary) return {
    title: '先存晋升金', text: '内陆先建水井，再建采矿营地。'
      + (stage?.goldCost ? '晋升要花 ' + stage.goldCost + ' 金。' : '') + '雇兵和买货会用掉这笔钱。',
  };
  if (r.fortification) {
    const offer = board?.landmarks;
    return {
      title: '守城也要争外线',
      text: (offer ? '地标需' + bill(offer.cost) + '，当代建筑 ' + offer.prior + '/' + offer.required + ' 座。' : '')
        + '城防随时代加固，工地和旗位仍要留兵。',
    };
  }
  if (r.estate) return {
    title: '住宅与繁荣', text: '在城镇中心旁建房，备足口粮。\n繁荣度能加快晋升。',
  };
}

export function encounterHint(tags) {
  const is = tag => tags.includes(tag);
  if (is('siege')) return '器械怕被近身。队伍散开，从侧翼切入。';
  if (is('naval')) return '别在岸边列长队。先退入内陆，再守登陆口。';
  if (is('anti_cavalry')) return '专克骑兵。别正面冲，步兵在前、远程在后。';
  if (is('cavalry') && is('ranged')) return '弓骑能边走边拉开距离。守住窄口，别让步兵追散。';
  if (is('cavalry')) return '重骑怕长枪。守紧路口，别让远程单独留在外侧。';
  if (is('ranged')) return '远程怕被近身。绕开正面箭线，从侧后包抄。';
  return '近战兵要贴身才有威胁。让前排拦住，远程退后集火。';
}
