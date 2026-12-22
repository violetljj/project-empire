import { ageName, oathName } from './court.js';

const GOODS = { food: '粮', wood: '木', gold: '金', stone: '石' };

// Follow one real unsatisfied path, preserving the prerequisites' content order.
// A cost read from an encyclopedia entry is not the price this seat will pay.
export function nextResearch(tech, { data, records, pending, completed, state, ages }) {
  const path = [];
  let step = tech;
  const result = (text, site) => ({
    text, path, targetId: step.id,
    point: site?.at?.map(n => n / 1000), label: site && '定位' + site.name,
  });
  while (step) {
    if (path.includes(step.id)) return result('前置条件互相依赖，暂时无法研究。');
    path.push(step.id);
    if (completed.has(step.id)) return result('已经掌握。');
    if (pending.has(step.id)) return result('已经排进研究队列，等它完成。');
    const conflict = step.exclusiveGroup && data.techs.find(o => o !== step && o.exclusiveGroup === step.exclusiveGroup &&
      (pending.has(o.id) || completed.has(o.id)));
    if (conflict) return result('与' + (completed.has(conflict.id) ? '已掌握' : '排队中') + '的「' + conflict.displayName + '」互斥。');
    if (step.blocked) {
      const choice = state.civMechanics?.ageBranch?.transitions.flatMap(t => t.choices)
        .find(c => c.unlockTechIds?.includes(step.id));
      return result(choice ? '这项研究限「' + oathName(state, choice.id, choice.displayName) + '」。另一条路线不解锁。'
        : '本国当前发展路线未开放这项研究。');
    }
    const before = step.requiresTechIds.find(id => !completed.has(id));
    if (!before) break;
    if (!records.has(before)) return result('缺少本国未收录的前置科技。');
    step = records.get(before);
  }
  if (ages.indexOf(step.age) > ages.indexOf(state.age)) return result('先晋升至' + ageName(state, step.age) + '。');
  const sites = (step.siteIds ?? []).map(id => data.facilities?.[id]).filter(Boolean);
  const site = sites.find(s => s.complete && s.at);
  if (sites.length && !site) {
    const building = sites.find(s => s.at);
    if (building) return result(building.name + '还在施工。完工后再选中它研究。', building);
    const first = sites.find(s => ages.indexOf(s.age) <= ages.indexOf(state.age)) ?? sites[0];
    if (ages.indexOf(first.age) > ages.indexOf(state.age))
      return result('先晋升至' + ageName(state, first.age) + '，再建' + first.name + '。');
    return result('先建' + first.name + '。' + (sites.length > 1 ? '也可选上面列出的其他场所。' : ''));
  }
  const action = state.actions?.find(a => a.kind === 'research' && a.id.split('/')[2] === step.id);
  if (action?.enabled) return result('下方指令已可研究，关闭图志后确认。');
  const note = state.orderNotes?.[action?.id];
  if (note) return result(note + '。', site);
  if (action?.cost) {
    const short = Object.entries(GOODS).filter(([k]) => action.cost[k] > state.resources[k])
      .map(([k, name]) => (action.cost[k] - state.resources[k]) + name);
    if (short.length) return result('按当前指令价，还差 ' + short.join('、') + '。', site);
  }
  return result(site ? '选中' + site.name + '，查看当前费用与研究条件。' : '在研发建筑查看下令条件。', site);
}
