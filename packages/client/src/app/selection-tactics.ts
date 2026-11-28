import {
  FogState, MILLI_TILE, PassabilityDomain, type ArmorClass, type EntityDef, type EntityRenderState,
  type FormationType, type MapDocument, type RenderSnapshot, type TurretUpgradeDef, type WeaponDef,
} from '@empire/contracts';
import type { HudIconKey } from '../ui/svg-icons.js';

const attackTypes = { melee: '近战', pierce: '穿刺', fire: '火焰' } as const;
const targetLabels: Record<Exclude<ArmorClass, keyof typeof attackTypes>, string> = {
  cavalry: '对骑', building: '拆城', siege: '对攻城器', archer: '对弓手', ship: '对舰',
  infantry: '对步兵', camel: '对骆驼', stone_defense: '对石防', wall: '对墙',
  monk: '对僧侣', villager: '对村民', hero: '对英雄',
};

export function weaponStats(weapon: WeaponDef) {
  const physical = (Object.keys(attackTypes) as (keyof typeof attackTypes)[])
    .filter(type => (weapon.damageByClass[type] ?? 0) > 0);
  const base = physical.reduce((sum, type) => sum + weapon.damageByClass[type]!, 0);
  const bonusLabels = (Object.keys(targetLabels) as (keyof typeof targetLabels)[])
    .filter(type => (weapon.damageByClass[type] ?? 0) > 0)
    .sort((a, b) => weapon.damageByClass[b]! - weapon.damageByClass[a]!)
    .map(type => `+${weapon.damageByClass[type]} ${targetLabels[type]}`);
  const channels = physical.map(type => `${attackTypes[type]} ${weapon.damageByClass[type]}`);
  const description = [`基础攻击 ${base}`, ...channels, ...bonusLabels].join(' · ');
  const max = weapon.maxRangeMilli / MILLI_TILE;
  const range = weapon.projectileSpeedMilliPerTick > 0
    ? weapon.minRangeMilli ? `${weapon.minRangeMilli / MILLI_TILE}–${max}` : String(max)
    : undefined;
  return { base, bonusLabels, description, range };
}

type Tone = 'terrain' | 'cover' | 'water' | 'danger' | 'formation' | 'gold';
interface Chip { label: string; hint: string; tone: Tone; icon?: HudIconKey }
type TacticalMap = Pick<MapDocument, 'width' | 'terrain' | 'elevation' | 'placements'>;
const bridgesByMap = new WeakMap<TacticalMap, Set<number>>();
function isBridge(map: TacticalMap, tile: number): boolean {
  let bridges = bridgesByMap.get(map);
  if (!bridges) {
    bridges = new Set<number>();
    for (const prop of map.placements) {
      if (prop.defId === 'prop_bridge_wood' || prop.defId === 'prop_bridge_stone') bridges.add(prop.tileY * map.width + prop.tileX);
    }
    bridgesByMap.set(map, bridges);
  }
  return bridges.has(tile);
}
type TacticalSnapshot = Pick<RenderSnapshot, 'viewerPlayerId' | 'entities' | 'fogGrid' | 'season' | 'waterFrozen'> & {
  activeFormations?: ReadonlyMap<number, FormationType>;
};
const formations: Record<FormationType, Chip> = {
  box: { icon: 'formationBox', label: '方阵', hint: '方阵：近战与远程护甲 +1，移动速度 −8%。', tone: 'formation' },
  staggered: { icon: 'formationStaggered', label: '散阵', hint: '散阵：受到的溅射伤害 −35%。', tone: 'formation' },
  flank: { icon: 'formationFlank', label: '分翼阵', hint: '分翼阵：移动速度 +8%，侧击与背击伤害额外 +10%。', tone: 'formation' },
  line: { icon: 'formationLine', label: '横列阵', hint: '横列阵：展开作战正面，无额外攻防修正。', tone: 'formation' },
};

export function tacticalChips(entity: EntityRenderState, def: EntityDef, snapshot: TacticalSnapshot,
  map: TacticalMap | null, turret?: TurretUpgradeDef): Chip[] {
  const unit = entity.kind === 'unit';
  if (!unit && entity.kind !== 'building') return [];
  const tile = map ? Math.floor(entity.y / MILLI_TILE) * map.width + Math.floor(entity.x / MILLI_TILE) : -1;
  if (entity.ownerId !== snapshot.viewerPlayerId && snapshot.viewerPlayerId !== -1 && snapshot.fogGrid[tile] !== FogState.VISIBLE) return [];
  const chips: Chip[] = [];
  const elevation = map?.elevation[tile] ?? 0;
  if (elevation >= 2) chips.push({ icon: 'highGround', label: '高地', tone: 'terrain',
    hint: `海拔 ${elevation} 级。攻击更低处目标时伤害 +25%，远程武器射程 +1 格。` });
  if (entity.stealthed) chips.push({ icon: 'forestCover', label: '密林隐蔽', tone: 'cover', hint: '林中隐蔽，发动伏击的首击伤害 +25%。' });
  if (unit && (def.footprint.passabilityMask & PassabilityDomain.LAND) &&
      map?.terrain[tile] === 'shallow_water' && !snapshot.waterFrozen && !isBridge(map, tile)) {
    chips.push({ icon: 'ford', label: '涉水', tone: 'water', hint: '穿越未封冻浅滩：移动速度 −20%，近战与远程护甲 −1。' });
  }
  if (entity.stakeSlowed) chips.push({ icon: 'fieldStakes', label: '拒马减速', tone: 'danger', hint: '遭遇敌方拒马桩，移动速度 −35%。' });
  if (entity.frozenLocked) chips.push({ icon: 'icebound', label: '冰封困船', tone: 'water', hint: '船只被冰层困住，解冻后恢复航行。' });
  const formation = snapshot.activeFormations?.get(entity.id);
  if (unit && formation) chips.push(formations[formation]);
  if (snapshot.season === 'autumn' && def.resourceNode?.isFarm) {
    chips.push({ icon: 'food', label: '秋收 +20%', tone: 'gold', hint: '金秋丰收，从这块农田采集食物的速率 +20%。' });
  }
  if (snapshot.season === 'winter' && unit && entity.archStyle !== 'nordic_viking' && !entity.influenceBonusPct) {
    const sheltered = snapshot.entities.some(other => other.ownerId === entity.ownerId && other.kind === 'building' &&
      other.action !== 'dead' && (entity.x - other.x) ** 2 + (entity.y - other.y) ** 2 <= (10 * MILLI_TILE) ** 2);
    if (!sheltered) chips.push({ icon: 'frost', label: '严寒', tone: 'water', hint: '霜冬远征：离己方建筑超过 10 格且缺少影响力庇护，移动速度 −8%。' });
  }
  if (turret) {
    if (entity.pendingTurretUpgrade) {
      const pct = Math.floor((entity.turretUpgradeProgress ?? 0) * 100);
      chips.push({ label: `安装 ${pct}%`, tone: 'gold', hint: `${turret.displayName}安装进度 ${pct}%。完工后另行开火。` });
    } else {
      const { description, range } = weaponStats(turret.weapon);
      chips.push({ label: `已装·${turret.displayName}`, tone: 'gold', hint: `${turret.displayName}：${description} · 射程 ${range} 格。` });
    }
  }
  return chips;
}
