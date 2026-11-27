import { AGE_ORDER, MILLI_TILE, PassabilityDomain, SIM_TPS, type ContentPack, type EntityDef, type WeaponDef } from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { computeArmorClassDamage } from '../../../packages/sim/src/systems/combat.js';

// Fixed reference opponents keep results comparable between balance passes.
const referenceIds: Readonly<Record<string, string>> = {
  infantry: 'militia', archer: 'archer', cavalry: 'knight', heavy: 'knight', camel: 'camel_rider',
  building: 'town_center', stone_defense: 'castle', wall: 'stone_wall', siege: 'battering_ram',
  villager: 'villager', monk: 'monk', hero: 'king',
};
const fmt = (x: number) => String(Number(x.toFixed(2)));

function counterTarget(unit: EntityDef, weapon: WeaponDef, byId: ReadonlyMap<string, EntityDef>) {
  const declaredClasses = unit.tags.filter(tag => tag.startsWith('anti_')).map(tag => tag.slice(5));
  const bonuses = Object.entries(weapon.damageByClass)
    .filter(([cls, damage]) => cls !== 'melee' && cls !== 'pierce' && damage > 0)
    .sort((a, b) => b[1] - a[1]);
  for (const cls of [...declaredClasses, ...bonuses.map(([cls]) => cls)]) {
    const target = byId.get(referenceIds[cls] ?? '') ?? [...byId.values()].find(e => e.tags.includes(cls) && e.health);
    if (target?.health) return { target, role: cls };
  }
  const target = byId.get(referenceIds.infantry!);
  return target?.health ? { target, role: '基准靶' } : undefined;
}

function family(unit: EntityDef): string {
  const tags = unit.tags;
  const mounted = tags.includes('cavalry') || tags.includes('camel');
  if (tags.includes('siege')) return tags.includes('ranged') ? '远程器械' : '近战攻城';
  if (mounted) return tags.includes('ranged') ? '弓骑' : '近战骑兵';
  return tags.includes('ranged') ? '步射' : '步战';
}

function unitLine(unit: EntityDef, byId: ReadonlyMap<string, EntityDef>) {
  const weapon = unit.combat?.weapons[0];
  const { maxHp, armorByClass: armor } = unit.health!;
  const price = unit.cost!;
  const cost = price.food + price.wood + price.gold + price.stone;
  const hpPer100 = cost > 0 ? maxHp * 100 / cost : undefined;
  const physicalHit = weapon ? computeArmorClassDamage({
    melee: weapon.damageByClass.melee ?? 0, pierce: weapon.damageByClass.pierce ?? 0,
  }, {}, 0, 0) : 0;
  const attacksPerSecond = weapon
    ? (weapon.projectileSpeedMilliPerTick > 0 ? weapon.burstCount : 1) * SIM_TPS / weapon.reloadTicks : 0;
  const baseDps = weapon?.selfDestructOnHit ? undefined : physicalHit * attacksPerSecond;
  const dpsPer100 = baseDps !== undefined && cost > 0 ? baseDps * 100 / cost : undefined;
  const target = weapon && counterTarget(unit, weapon, byId);
  let targetDps = '—';
  if (weapon && target) {
    const hit = computeArmorClassDamage(weapon.damageByClass, target.target.health!.armorByClass, 0, 0, target.target);
    const value = weapon.selfDestructOnHit ? `${hit}/次` : fmt(hit * attacksPerSecond);
    targetDps = `${target.target.displayName}（${target.role}） ${value}`;
  }
  const mixedHit = (computeArmorClassDamage({ melee: 10 }, armor, 0, 0, unit)
    + computeArmorClassDamage({ pierce: 10 }, armor, 0, 0, unit)) / 2;
  const cells = [
    `${unit.displayName} (${unit.id})`, `${cost} / ${cost > 0 ? fmt(100 * price.gold / cost) + '%' : '—'}`,
    fmt(unit.trainTicks / SIM_TPS), maxHp, `${armor.melee ?? 0}/${armor.pierce ?? 0}`,
    fmt(unit.locomotion!.speedMilliPerTick * SIM_TPS / MILLI_TILE),
    weapon ? `${fmt(weapon.minRangeMilli / MILLI_TILE)}–${fmt(weapon.maxRangeMilli / MILLI_TILE)}` : '—',
    baseDps === undefined ? `—（${physicalHit}/次）` : fmt(baseDps),
    targetDps, hpPer100 === undefined ? '—' : fmt(hpPer100),
    hpPer100 === undefined ? '—' : fmt(hpPer100 * 10 / mixedHit), dpsPer100 === undefined ? '—' : fmt(dpsPer100),
  ];
  return { unit, baseDps, hpPer100, dpsPer100, line: `| ${cells.join(' | ')} |` };
}

type UnitLine = ReturnType<typeof unitLine>;

function tierWarnings(rows: UnitLine[], pack: ContentPack): string[] {
  const military = rows.filter(row => row.unit.tags.includes('military'));
  const warnings: string[] = [];
  for (const lower of military) {
    if (lower.baseDps === undefined) continue;
    const comparable = military.filter(higher => AGE_ORDER.indexOf(higher.unit.age) > AGE_ORDER.indexOf(lower.unit.age)
      && higher.unit.cost!.gold > 0 && higher.baseDps !== undefined && higher.baseDps > 0
      && family(higher.unit) === family(lower.unit) && lower.baseDps! >= 0.9 * higher.baseDps);
    if (comparable.length) {
      const opponents = comparable.map(row => `${row.unit.displayName} ${fmt(row.baseDps!)}`);
      warnings.push(`- 跨时代 ${family(lower.unit)} · ${lower.unit.displayName} ${fmt(lower.baseDps)} DPS，对照 ${opponents.join('、')}。`);
    }
  }
  for (const age of pack.ages) {
    const tier = military.filter(row => row.unit.age === age.id);
    for (const [key, label] of [['hpPer100', 'HP/100'], ['dpsPer100', 'DPS/100']] as const) {
      const values = tier.flatMap(row => row[key] ?? []);
      if (values.length < 2) continue;
      const mean = values.reduce((a, b) => a + b, 0) / values.length;
      if (mean === 0) continue;
      const outliers: string[] = [];
      for (const row of tier) {
        const value = row[key];
        if (value === undefined) continue;
        const delta = (value / mean - 1) * 100;
        if (Math.abs(delta) > 45) outliers.push(`${row.unit.displayName} ${delta > 0 ? '+' : ''}${fmt(delta)}%`);
      }
      if (outliers.length) warnings.push(`- ${age.displayName} ${label} 均值 ${fmt(mean)}（${values.length} 种），${outliers.join('、')}。`);
    }
  }
  return warnings;
}

export function auditRoster(pack: ContentPack = BASE_CONTENT_PACK): string {
  const byId = new Map(pack.entities.map(unit => [unit.id, unit]));
  const trainable = new Set(pack.entities.flatMap(e => e.production?.trainableIds ?? []));
  // Civ primary units have a castle command even without a trainableIds entry.
  if (pack.entities.some(e => e.tags.includes('castle'))) {
    for (const civ of pack.civilizations) trainable.add(civ.uniqueUnitId);
  }
  const rows = pack.entities.filter(e => e.kind === 'unit' && trainable.has(e.id) && e.cost && e.health && e.locomotion
    && (e.footprint.passabilityMask & PassabilityDomain.LAND)).map(unit => unitLine(unit, byId));
  const report = [
    '## 2. 全兵种基础面板与性价比', '',
    `共 ${rows.length} 种可训练陆地单位（${rows.filter(r => r.unit.tags.includes('military')).length} 种军事单位，含各文明城堡专属兵）。按单位定义时代分组，村民、僧侣与贸易单位也列出以便对照。`,
    '食木金石等权。基础 DPS 取主武器对零甲的物理通道，主克 DPS 使用反制标签或最高的特攻通道选择固定靶，带入该实体实际护甲与完整伤害公式。无特攻用民兵作基准靶。',
    '均按平地正面单靶、静止满命中、空载且无升级计算，计入远程连发。爆破手列单次伤害，持续 DPS 留空。HP/100 是每百资源生命，EHP/100 另按单发 10 点、等量近远物理来袭折算。',
  ];
  const exceptional: string[] = [];
  for (const civ of pack.civilizations) {
    const uniqueBuildingIds = [
      ...(civ.uniqueBuildingId ? [civ.uniqueBuildingId] : []),
      ...(civ.extraUniqueBuildingIds ?? []),
    ];
    for (const bId of uniqueBuildingIds) {
      const producer = byId.get(bId);
      if (!producer || !producer.tags.includes('unique_building') || AGE_ORDER.indexOf(producer.age) > AGE_ORDER.indexOf('castle')) continue;
      for (const id of producer.production?.trainableIds ?? []) {
        const unit = byId.get(id);
        if (unit?.age === 'imperial' && !civ.disabledEntityIds.includes(id)) exceptional.push(`${civ.displayName}可在城堡时代通过${producer.displayName}提前训练${unit.displayName}`);
      }
    }
  }
  if (exceptional.length) report.push(...exceptional.map(rule => rule + '。'));
  for (const age of [...pack.ages].sort((a, b) => a.order - b.order)) {
    report.push('', `### ${age.displayName}`, '',
      '| 兵种 (ID) | 造价 / 金占比 | 训练秒 | HP | 近/远甲 | 格/秒 | 射程（格） | 基础 DPS | 主克或基准靶 DPS | HP/100 | EHP/100 | DPS/100 |',
      '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |',
      ...rows.filter(r => r.unit.age === age.id).map(r => r.line));
  }
  const warnings = tierWarnings(rows, pack);
  report.push('', '### 兵种面板告警', '',
    '按军事单位筛查。跨时代比较同作战类别，低时代基础 DPS ≥ 高时代同类金兵的 90% 即列出。同一时代内，HP/100 或 DPS/100 偏离该项算术均值超过 45% 即列出。', '',
    ...(warnings.length ? warnings : ['当前数据未触发兵种面板告警。']));
  return report.join('\n');
}
