// The civilisation's own line in the advisor (main agent): what the seat's engine needs next, said
// as the thing to do, in the words the command card uses. Like the ledger (realm.js) it reads only
// what the state carries, so no civilisation id is consulted; a seat without mechanics gets nothing.
//
// In: state.mechanics, state.civMechanics, state.names. Out: [{ tone?, text }], most pressing first.
import { TAG, COMBO, clock } from './realm-parts.js';

const nameOf = (state, id) => state.names?.[id] ?? id;

export function realmAdvice(state) {
  const m = state.mechanics, r = state.civMechanics ?? {};
  if (!m) return [];
  const out = [];
  const say = (text, tone) => out.push(tone ? { tone, text } : { text });

  // 赤铁: a stopped line first, it costs every second.
  const waiting = (m.chain?.foundries ?? []).filter(f => f.status === 'waiting_ore' || f.status === 'waiting_charcoal');
  const rails = m.rails ?? [];
  const noTrack = rails.filter(x => x.status === 'no_track').length, noCart = rails.filter(x => x.status === 'no_cart').length;
  const dry = rails.filter(x => x.status === 'depleted').length;
  if (noTrack) say(`${noTrack} 座木轨站还没接上轨道。从站点铺轨到矿场。`, 'alarm');
  if (noCart) say(`${noCart} 座木轨站没有矿车，在站里造一辆。`, 'alarm');
  if (dry) say(`${dry} 座木轨站连着的矿已经挖空。把轨道改接到新矿。`, 'alarm');
  if (waiting.length && !noTrack && !noCart) say(`${waiting.length} 座高炉在等矿石或木炭。加一辆矿车，或者多派人伐木。`, 'alarm');
  if (m.chain && !m.chain.foundries.length) say('先建一座高炉。矿石炼成甲械，造兵、研发和换装都用得上。');
  if ((m.chain?.arms ?? 0) >= 4 && r.refit?.recipes?.length && !(m.refits ?? []).length) {
    const recipe = r.refit.recipes[0];
    say(`库存 ${m.chain.arms} 件甲械。到军械坊把${nameOf(state, recipe.fromDefId)}换装成${nameOf(state, recipe.toDefId)}。`);
  }

  // 曦阳: captives waiting in the temple, then how to take more.
  const held = (m.captives ?? []).filter(c => c.status === 'held').length;
  const noon = m.solarPhase?.id === 'noon';
  if (held) say(`神殿里有 ${held} 名俘虏。选中神殿加建一层${noon ? '，正午献祭最快' : ''}；也可以编入劳役或换取物资。`, 'need');
  else if (m.temples && !(m.captureTotals?.captured)) {
    const bps = r.capture?.hpThresholdBps;
    say(`敌兵生命降到 ${bps ? Math.round(bps / 100) : 20}% 以下时会被俘获，押回神殿用来加建。`);
  }
  if (m.solarPhase && !m.temples?.length && r.stagedBuilding) say(`建一座${nameOf(state, r.stagedBuilding.buildingDefId)}，献上俘虏一层层加高，晋升时代要靠它。`);

  // 霜狼: fame to spend, or how to earn it.
  const fame = m.fame, heroCost = r.fame?.heroFameCost;
  if (fame && heroCost && fame.balance >= heroCost) say(`名望 ${fame.balance}，够召唤英雄${nameOf(state, r.fame.heroDefId)}了。`, 'need');
  else if (fame && !fame.raidCount) say('袭掠敌方的采集点和商队能攒名望，名望用来晋升时代和召唤英雄。');

  // 玄曜: the ward closest to complete, and idle officials.
  const ward = (m.wards ?? []).flatMap(w => w.combinations.map(c => ({ c, missing: c.requiredTags.filter(t => !c.matchedTags.includes(t)) })))
    .filter(x => x.missing.length && x.c.matchedTags.length).sort((a, b) => a.missing.length - b.missing.length)[0];
  if (ward) say(`再建${ward.missing.map(t => TAG[t] ?? t).join('、')}，就能凑成${COMBO[ward.c.id] ?? ward.c.id}。要建在同一坊里。`);
  const idle = (m.officials ?? []).filter(o => o.targetEntityId == null).length;
  if (idle) say(`${idle} 名官吏没有巡坊。让官吏进驻建筑多的坊，按坊收税。`);

  // 新月: contracts on the market board.
  const offers = m.mercenary?.offers?.length ?? 0;
  if (offers) say(`雇佣市场挂着 ${offers} 份契约，${clock(m.mercenary.ticksUntilRefresh)} 后换一批。选中市场即可雇佣。`);

  // 紫宸: the district levy and the purse.
  const empty = (m.districts ?? []).filter(d => !d.entityIds.length).length;
  if (empty) say(`${empty} 座军区驻所附近没有民兵。敌军来时选中驻所，征召本地兵。`);
  if (m.subvert && !m.subvert.uses) say('选中敌军单位或建筑可以花金币策反或招降；对一国出价能换来停战。');

  return out;
}
