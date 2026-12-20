// The civilisation's own line in the advisor (main agent): what the seat's engine needs next, said
// as the thing to do, in the words the command card uses. Like the ledger (realm.js) it reads only
// what the state carries, so no civilisation id is consulted; a seat without mechanics gets nothing.
//
// Camera links use the same local-seat tile coordinates as the realm ledger.
import { TAG, COMBO } from './realm-parts.js';

const nameOf = (state, id) => state.names?.[id] ?? id;

export function realmAdvice(state) {
  const m = state.mechanics, r = state.civMechanics ?? {};
  if (!m) return [];
  const out = [];
  const say = (title, text, tone, place) => {
    const point = state.places?.[place];
    out.push({ title, text, tone, ...(point ? { point, label: '前往查看' } : { open: 'realm', label: '查看详情' }) });
  };

  // 赤铁: a stopped line first, it costs every second.
  const furnaces = m.chain?.foundries ?? [];
  const rails = m.rails ?? [];
  // The foundry owns the line; a connected line gets a cart automatically (mechanics/rail.rs).
  const cut = rails.find(x => x.status === 'no_track' || x.status === 'depleted');
  const wood = furnaces.find(f => f.status === 'waiting_charcoal');
  const stored = furnaces.find(f => !f.connectedArmory && f.arms > 0);
  if (cut) say(cut.status === 'depleted' ? '改接新矿脉' : '铺木轨接通矿场', cut.status === 'depleted' ? '矿脉已尽。把炉坊的木轨接到另一处金矿或石矿。'
    : '炉坊还没通车。用木轨连到金矿或石矿，矿车会自动出发。', 'alarm', cut.buildingId);
  if (wood) say('为炉坊补足木材', '炉坊缺木材，无法烧炭。到伐木场增加工位或调高优先级。', 'alarm', wood.entityId);
  if (stored) say('紧邻炉坊建军械坊', `炉坊积压 ${stored.arms} 件甲械。紧挨炉坊建行会军械坊，甲械才能入库。`, 'need', stored.entityId);
  if (m.chain && !furnaces.length) say('在矿区建风箱炉坊', '在矿区附近建风箱炉坊，用木轨接矿；再紧挨炉坊建行会军械坊。');
  const recipe = r.refit?.recipes.find(x => x.arms <= m.chain?.arms);
  if (recipe && !(m.refits ?? []).length) {
    say('前往军械坊换装', `库存 ${m.chain.arms} 件甲械。到军械坊把${nameOf(state, recipe.fromDefId)}换装成${nameOf(state, recipe.toDefId)}。`);
  }

  // 曦阳: captives waiting in the temple, then how to take more.
  const held = (m.captives ?? []).filter(c => c.status === 'held');
  const noon = m.solarPhase?.id === 'noon';
  if (held.length) {
    const rising = m.temples?.some(t => t.targetAge);
    const next = rising ? '神殿正在加层。可留作下次加层，或编入劳役。'
      : `选中神殿${noon ? '趁正午' : ''}加层，或编入劳役、换取物资。`;
    say('安置神殿俘虏', `神殿中有 ${held.length} 名俘虏。${next}`, 'need', held[0].buildingId);
  } else if (m.temples && !(m.captureTotals?.captured)) {
    const bps = r.capture?.hpThresholdBps;
    if (bps) say('俘获受伤的敌兵', `让擅长俘获的部队对付生命低于 ${Math.round(bps / 100)}% 的敌兵。俘虏可用于神殿加层。`);
  }
  if (m.solarPhase && !m.temples?.length && r.stagedBuilding) {
    const site = r.stagedBuilding.buildingDefId;
    out.push({ title: '建太阳神金字塔', text: '神殿建好后，献上俘虏加高神殿就能晋升时代。',
      tone: 'need', open: 'realm', label: '查看详情', site });
  }

  // 霜狼: fame to spend, or how to earn it.
  const fame = m.fame, heroCost = r.fame?.heroFameCost;
  if (fame && heroCost && fame.balance >= heroCost) say('用名望召唤英雄', `名望 ${fame.balance}，够召唤英雄${nameOf(state, r.fame.heroDefId)}了。`, 'need');
  else if (fame && !fame.raidCount) say('袭击商队积累名望', '袭掠敌方的采集点和商队能攒名望，名望用来晋升时代和召唤英雄。');

  // 玄曜: the ward closest to complete, and idle officials.
  const ward = (m.wards ?? []).flatMap(w => w.combinations.map(c => ({ w, c, missing: c.requiredTags.filter(t => !c.matchedTags.includes(t)) })))
    .filter(x => x.missing.length && x.c.matchedTags.length).sort((a, b) => a.missing.length - b.missing.length)[0];
  if (ward && r.ward) {
    const half = r.ward.gridSizeTiles / 2;
    const text = `在同一坊内补建${ward.missing.map(t => TAG[t] ?? t).join('、')}，就能凑成${COMBO[ward.c.id] ?? ward.c.id}。`;
    out.push({ title: '在坊内补建' + (TAG[ward.missing[0]] ?? '建筑'), text, label: '前往坊区', point: [ward.w.tileX + half, ward.w.tileY + half] });
  }
  const idle = (m.officials ?? []).filter(o => o.targetEntityId == null);
  if (idle.length) say('派官吏巡坊收税', `${idle.length} 名官吏没有巡坊。派往建筑密集的坊区收税。`, 'need', idle[0].entityId);

  // 新月: contracts on the market board.
  const offers = m.mercenary?.offers?.length ?? 0;
  if (offers) say('到市场招募佣兵', `市场有 ${offers} 份雇佣契约。选中市场即可招募，点「商路」查看报价。`, undefined, m.networks?.[0]?.entityIds[0]);

  // 紫宸: the district levy and the purse.
  const empty = (m.districts ?? []).filter(d => !d.entityIds.length);
  if (empty.length) say('在军区征召民兵', `${empty.length} 座军区驻所附近没有民兵。敌军来时选中驻所，征召本地兵。`, undefined, empty[0].entityId);
  if (m.subvert && !m.subvert.uses) say('用黄金策反敌军', '选中敌军单位或建筑可以花金币策反或招降；对一国出价能换来停战。');

  return out;
}
