// Stock and behaviour come from the seat's current observation, not its
// history. A felled boar can still yield food but cannot counterattack.
const reactions = {
  timid: '受惊逃离', retaliatory: '受击反扑', aggressive: '主动袭击',
};

export function wildSubject(item, resources, tiles, regions, esc) {
  const { stock, ground, wildlife, wildlifeEnraged } = item;
  const label = wildlifeEnraged ? '已激怒'
    : reactions[wildlife?.temperament] ?? (ground?.blocksMovement ? '阻挡通行' : '');
  const danger = Boolean(wildlifeEnraged || wildlife?.temperament === 'aggressive');
  const district = ground?.regionId && regions?.find(r => r.id === ground.regionId);
  const where = district ? `<span>地区<strong class="node-place">${esc(district.name)}</strong></span>` : '';
  const range = (caption, milli) => `<span>${caption}<b>${tiles(milli)}<small> 格</small></b></span>`;
  let lines = '';
  if (stock && Object.hasOwn(resources, stock.resource)) {
    lines = `<span>剩余${resources[stock.resource]}<b>${stock.remaining}</b></span>`;
    if (stock.maxGatherers > 0) {
      lines += `<span>采集上限<strong>${stock.maxGatherers} ${ground ? '艘' : '人'}</strong></span>`;
    } else if (stock.depositRatePct > 100) {
      lines += `<span>邻矿产量<strong>+${stock.depositRatePct - 100}%</strong></span>`;
    } else {
      lines += where;
    }
  } else if (wildlife?.temperament === 'aggressive') {
    lines = range('警戒半径', wildlife.aggroRadiusMilli);
    if (wildlife.bountyGold > 0) lines += `<span>击杀赏金<strong>${wildlife.bountyGold} 金</strong></span>`;
  } else if (wildlife?.temperament === 'retaliatory') {
    lines = range('追击半径', wildlife.leashRadiusMilli) + where;
  } else if (district) {
    lines = (ground.flagDistanceMilli != null ? range('距本区旗', ground.flagDistanceMilli) : '') + where;
  }
  return { label, danger, readout: lines ? `<div class="node-stock">${lines}</div>` : '' };
}
