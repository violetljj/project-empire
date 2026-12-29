// One die per object. A broken outline is missing; a closed one already
// exists. The gold line is reserved for a live preview or a confirmed gain.
import { wardFit } from './city-streets.js';
import { COMBO, TAG } from './realm-parts.js';

const ink = {
  house:'M2 12L12 3L22 12M5 10V21H19V10M10 21V14H14V21',
  ward_workshop:'M2 9L7 5H17L22 9ZM5 9V21H19V9M8 12L16 18M16 12L8 18M15 5V2H18V6',
  market:'M4 4H20L23 11Q20 15 17 11Q12 15 7 11Q4 15 1 11ZM4 13V21H20V13M9 4L7 11M15 4L17 11M4 17H15',
  barracks:'M2 21L10 7L18 21ZM8 21L10 16L12 21M10 7V2L18 4L10 6M14 11L17 8L23 21H18',
  ward_drill:'M4 22L17 4L17 8L21 3L16 3M17 22L5 4V8L1 3H6M8 14L12 12L16 14V18L12 22L8 18Z',
  ward_arsenal:'M2 9L7 4H17L22 9ZM5 9V21H19V9M9 13H15V17L12 20L9 17Z',
  ward_drum:'M2 7Q7 7 9 3H15Q17 7 22 7H2M6 8V20M18 8V20M3 21H21M12 11A3 3 0 1 0 12.1 11',
  tools:'M4 21L15 10M12 4L15 2L22 9L18 13L11 6ZM3 6L6 3L10 9M14 15L20 21',
  sheaf:'M12 22V8M12 10Q6 5 12 1Q18 5 12 10ZM12 16Q4 15 3 8Q10 8 12 16Q14 8 21 8Q20 15 12 16ZM4 16L12 21L20 16',
  log:'M6 22A4 4 0 1 1 6 14A4 4 0 0 1 6 22ZM3 15L15 3Q19 0 22 6L21 9L9 21M11 10L15 6M6 17V19',
  ore:'M1 18L7 6L16 3L23 14L17 20L6 21ZM1 18L10 13L16 3M10 13L17 20M7 6L10 13',
  blaze:'M11 22C1 21 3 10 7 8L9 13Q14 7 11 1C19 4 25 20 15 22Q16 17 12 14Z',
  district:'M2 21V7H5V10H9V7H15V10H19V7H22V21H15V17Q12 12 9 17V21ZM12 7V1L19 3L12 5',
  spears:'M3 22L18 7L17 5L23 1L20 8L18 7M4 15L9 20M21 22L6 7L7 5L1 1L4 8L6 7M20 15L15 20',
  armor:'M4 4L9 2Q12 8 15 2L20 4L17 12L20 21H4L7 12ZM7 12H17M7 16H17',
  rank:'M3 18L12 12L21 18V22L12 16L3 22ZM3 9L12 3L21 9V13L12 7L3 13Z',
  guard:'M12 2L21 5V12Q20 18 12 22Q4 18 3 12V5ZM12 7V17M8 10H16',
  levy:'M4 22V2Q8 1 13 4T22 4L19 9L22 13Q17 15 12 12T4 11',
  pen:'M4 21V5L6 3L8 5V21M16 21V5L18 3L20 5V21M2 8H22M2 16H22',
  gold:'M8 10L10 5H15L17 10ZM2 18L4 13H10L11 18ZM13 18L15 13H20L22 18Z',
  temple:'M7 7V2H17V7ZM5 9H19V14H5ZM2 17H22V22H2ZM10 5H14',
  man:'M8 6A4 4 0 1 1 16 6A4 4 0 1 1 8 6ZM4 21L6 14Q12 10 18 14L20 21M7 15L17 19M17 15L7 19',
  arrow:'M1 12H22L16 7M22 12L16 17',
  plus:'M6 12H18M12 6V18',
};

function die(key, style='') {
  const d=Object.hasOwn(ink,key)?ink[key]:ink.house;
  return `<svg viewBox="0 0 24 24" class="ff-${style}" aria-hidden="true"><path d="${d}"/></svg>`;
}
const thread = die('arrow','thread');
const num = n => `<b>${Number(n)}</b>`;
const readout = (label, art, hint='') => ({label,art,hint});
const ratio = bps => Number(bps)/100+'%';

export function siteMark(s,t) {
  const r=s?.civMechanics;
  if (!r || !t?.building || !t.point || t.issue) return;
  const hit=wardFit(s,t);
  if (hit?.recipe) {
    const {recipe,known,next} = hit;
    const name = COMBO[recipe.id] ?? '坊区';
    const chips=recipe.requiredTags.map(k => die(k,
      known.includes(k) ? 'built' : t.tags.includes(k)?'new':'missing')).join(die('plus','thread'));
    const gain=recipe.gatherBonusBps || recipe.productionBonusBps;
    if (next.length) return readout(name,chips,'缺'+next.map(k=>TAG[k]??'配套').join('、'));
    const output=recipe.gatherBonusBps?'sheaf':'tools';
    return readout(name,chips+thread+die(output,'gain'),gain?'+'+ratio(gain):'成坊');
  }
  const estate=r.estate;
  if (estate?.manorDefId===t.building) {
    return readout('庄园',die('district')+die('sheaf','new'),estate.radiusTiles+' 格内 +'+ratio(estate.gatherBonusBps));
  }
  const chain=r.chain;
  if (chain && [chain.foundryDefId,chain.armoryDefId].includes(t.building)) {
    const furnace=chain.foundryDefId===t.building;
    // The placement message has no neighbour footprints. Point out the
    // needed connection; never claim this tile already earns a bonus.
    return readout('共边入库',die('blaze',furnace?'new':'')+thread+die('armor',furnace?'':'new'),
      furnace?'紧邻军械坊':'紧邻炉坊');
  }
  if (r.district?.buildingDefIds?.includes(t.building)) {
    return readout('军区',die('levy')+thread+die('spears'),r.district.radiusTiles+' 格外 '+ratio(r.district.outsideAttackBps));
  }
}

// Never infer a district unit's position, resources in a passing cart or
// an unobserved target. Only mark the object the seat actually selected.
export function subjectMark(s) {
  const m=s?.mechanics, r=s?.civMechanics;
  const item=s?.selection?.length===1 && s.selection[0];
  if (!m || !r || !item || item.ownerId!==s.playerId || (item.buildPermille??1000)<1000) return;
  const id=item.entityId;
  const mine=o=>o.entityId===id;
  const foundry=m.chain?.foundries?.find(mine);
  if (foundry) {
    if (foundry.arms>0 && !foundry.connectedArmory)
      return readout('甲械未入库，紧邻炉坊建军械坊',die('armor')+num(foundry.arms)+thread+die('tools','need'),'缺军械坊');
    switch(foundry.status) {
      case 'waiting_charcoal': return readout('缺木材',die('log','need')+thread+die('blaze','missing'),'缺木');
      case 'waiting_ore': return readout('缺矿石',die('ore','need')+thread+die('blaze','missing'),'缺矿');
      case 'ready': return readout('原料备齐',die('ore')+die('log')+thread+die('blaze','new'));
      case 'smelting': return readout('冶炼中',die('blaze','new')+thread+die('armor'));
    }
  }
  const pasture=m.pastures?.find(x=>x.pastureId===id);
  if (pasture) {
    // The host aggregates sheep and horses in one pasture count.
    const slots=Array.from({length:pasture.capacity<=16?pasture.capacity:0},(_,i)=>
      `<i class="${i<pasture.livestockCount?'filled':''}"></i>`).join('');
    return readout('牧场存栏',die('pen')+'<span class="ff-herd">'+slots+'</span>',
      pasture.livestockCount+'/'+pasture.capacity);
  }
  const official=m.officials?.find(mine);
  if (official) return readout('累计巡税',die('house')+thread+die('gold','new')+num(official.taxCollected));
  const temple=m.temples?.find(mine);
  if (temple) {
    const held=m.captives?.filter(c=>c.status==='held'&&c.buildingId===id).length??0;
    const inbound=m.captives?.filter(c=>c.status==='escorting'&&c.targetEntityId===id).length??0;
    return readout('押送途中 / 已抵达',die('man')+num(inbound)+thread+die('temple','new')+num(held));
  }
  const district=m.districts?.find(mine);
  if (district && r.district) {
    return readout('本军区征召',die('levy')+num(district.entityIds.length)+'/'+r.district.unitCount);
  }
  if (r.district && m.districts?.some(d=>d.entityIds?.includes(id))) {
    return readout('离开军区后的攻击力',die('levy')+thread+die('spears','need'),'区外 '+ratio(r.district.outsideAttackBps));
  }
  const veteran=m.veterans?.find(mine);
  if (veteran?.rank) return readout('老兵军衔',die('rank','new')+num(veteran.rank));
  if (r.mercenary && item.defId===r.mercenary.marketDefId && m.mercenary?.offers?.length) {
    const cost=Math.min(...m.mercenary.offers.map(o=>o.goldCost));
    return readout('现有佣兵最低开价',die('spears')+thread+die('gold',s.resources?.gold<cost?'need':'new')+num(cost),'起');
  }
}

export function setMark(node,mark) {
  if (!mark) {
    if (!node.hidden) node.hidden=true;
    return;
  }
  const content=mark.art + (mark.hint ? `<small>${mark.hint}</small>` : '');
  if (node._inscription!==content) {
    node.innerHTML=content;
    node._inscription=content;
  }
  if (node.title!==mark.label) {
    node.title=mark.label;
    node.setAttribute('aria-label',mark.label);
  }
  if (node.hidden) node.hidden=false;
}
