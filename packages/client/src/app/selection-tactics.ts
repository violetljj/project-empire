import {
  FogState, MILLI_TILE, PassabilityDomain, type ArmorClass, type EntityDef, type EntityRenderState,
  type FormationType, type MapDocument, type PlayerHudState, type RenderSnapshot, type TurretUpgradeDef, type WeaponDef,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { computeArmorClassDamage } from '@empire/sim';
import type { HudIconKey } from '../ui/svg-icons.js';

const attackTypes = { melee: '近战', pierce: '穿刺', fire: '火焰' } as const;
const targetLabels: Record<Exclude<ArmorClass, keyof typeof attackTypes>, string> = {
  cavalry: '对骑', building: '拆城', siege: '对攻城器', archer: '对弓手', ship: '对舰',
  infantry: '对步兵', camel: '对骆驼', stone_defense: '对石防', wall: '对墙',
  monk: '对僧侣', villager: '对村民', hero: '对英雄',
};

const forces = {
  cavalry: ['骑兵', '克骑'], infantry: ['步兵', '克步'], archer: ['弓手', '克弓'],
  siege: ['攻城器械', '克械'], ship: ['战舰', '克舰'],
} as const;
export type ForceType = keyof typeof forces;

function forceType(def: EntityDef): ForceType | undefined {
  if (!def.tags.includes('military') || !def.combat?.weapons.length) return;
  if (def.tags.includes('ship')) return 'ship';
  if (def.tags.includes('siege')) return 'siege';
  if (def.tags.includes('cavalry') || def.tags.includes('camel')) return 'cavalry';
  if (def.tags.includes('archer') || def.tags.includes('ranged')) return 'archer';
  if (def.tags.includes('infantry')) return 'infantry';
  return def.combat.weapons[0]!.projectileSpeedMilliPerTick > 0 ? 'archer' : 'infantry';
}

type DefLookup = (unit: EntityRenderState) => EntityDef | undefined;
const roleLabels: Record<ForceType, string> = { infantry: '前排', archer: '远程', cavalry: '机动', siege: '攻城', ship: '舰船' };
function fightingUnit(unit: EntityRenderState, ownerId: number): boolean {
  return unit.ownerId === ownerId && unit.kind === 'unit' && unit.hp > 0 && unit.action !== 'dead';
}

export function armyComposition(units: readonly EntityRenderState[], ownerId: number, lookup: DefLookup): string {
  const counts = { infantry: 0, archer: 0, cavalry: 0, siege: 0, ship: 0 };
  let total = 0;
  for (const unit of units) {
    if (!fightingUnit(unit, ownerId)) continue;
    const def = lookup(unit), role = def && forceType(def);
    if (role) { counts[role]++; total++; }
  }
  if (total < 2) return '';
  return (Object.keys(counts) as ForceType[]).filter(role => counts[role])
    .map(role => roleLabels[role] + ' ' + counts[role]).join(' · ');
}

/** Compare the primary targeted strike with and without specialized armor classes on equal ground. */
export function enemyCountersSelection(enemy: EntityDef, units: readonly EntityRenderState[], ownerId: number, lookup: DefLookup): boolean {
  const weapon = enemy.combat?.weapons[0];
  if (!weapon || enemy.kind !== 'unit' || !enemy.tags.includes('military')) return false;
  const attack = weapon.damageByClass;
  let soldiers = 0, exposed = 0;
  for (const unit of units) {
    if (!fightingUnit(unit, ownerId)) continue;
    const def = lookup(unit), armor = def?.health?.armorByClass;
    if (!def?.tags.includes('military') || !def.combat?.weapons.length || !armor) continue;
    soldiers++;
    if (unit.mountedOnWallId !== undefined && !weapon.projectileSpeedMilliPerTick) continue;
    const physical = { melee: armor.melee ?? 0, pierce: armor.pierce ?? 0, fire: armor.fire ?? 0 };
    const base = computeArmorClassDamage(attack, physical, 0, 0);
    if (computeArmorClassDamage(attack, armor, 0, 0) * 2 >= base * 3) exposed++;
  }
  return exposed * 2 > soldiers;
}

export function shelterVacancy(entity: EntityRenderState, def: EntityDef, capacity = def.garrison?.capacity ?? 0) {
  if (entity.kind !== 'building' || entity.hp <= 0 || entity.action === 'dead' || (entity.constructionProgress ?? 1) < 1 ||
      !def.garrison?.allowedTags.includes('villager') || capacity <= 0) return;
  const available = Math.max(0, capacity - (entity.garrisonCount ?? 0));
  return { available, capacity, full: available === 0, label: `避难余量 ${available} / ${capacity}` };
}

interface PlayerDefinitions {
  packIds: readonly string[]; owner: PlayerHudState; defs: Map<string, EntityDef>;
}
const visibleDefinitions = new WeakMap<ContentRegistry, Map<number, PlayerDefinitions>>();

function sameModifiers(a: PlayerHudState, b: PlayerHudState): boolean {
  if (a.civId !== b.civId || a.age !== b.age || a.economicPolicyId !== b.economicPolicyId || a.doctrineId !== b.doctrineId ||
      a.researchedTechIds.length !== b.researchedTechIds.length) return false;
  for (let i = 0; i < a.researchedTechIds.length; i++) {
    if (a.researchedTechIds[i] !== b.researchedTechIds[i]) return false;
  }
  for (const age in a.chosenAgeBranches) if (a.chosenAgeBranches[age] !== b.chosenAgeBranches?.[age]) return false;
  for (const age in b.chosenAgeBranches) if (a.chosenAgeBranches?.[age] === undefined) return false;
  return true;
}

/** Selection and hover use the same visible age, policy, branch and research modifiers. */
export function resolvedTacticalDef(unit: EntityRenderState, snapshot: Pick<RenderSnapshot,'players'>, registry: ContentRegistry) {
  const owner = snapshot.players.find(p => p.playerId === unit.ownerId);
  if (!owner || !registry.entities.has(unit.defId)) return registry.entities.get(unit.defId);
  let players = visibleDefinitions.get(registry);
  if (!players) visibleDefinitions.set(registry, players = new Map());
  let view = players.get(owner.playerId);
  if (!view || view.packIds !== registry.packIds || !sameModifiers(view.owner, owner)) {
    view = { packIds: registry.packIds, owner: { ...owner, researchedTechIds: [...owner.researchedTechIds],
      chosenAgeBranches: { ...owner.chosenAgeBranches } }, defs: new Map() };
    players.set(owner.playerId, view);
  }
  const cached = view.defs.get(unit.defId);
  if (cached) return cached;
  const def = registry.resolveEntityDef(unit.defId, owner.civId, owner.age, new Set(owner.researchedTechIds),
    new Set(Object.values(owner.chosenAgeBranches ?? {})), owner.economicPolicyId, owner.doctrineId);
  view.defs.set(unit.defId, def);
  return def;
}

export function counterBadge(def: EntityDef, target: ForceType, armorClass: ArmorClass = target): string | undefined {
  const weapons = def.combat?.weapons;
  if (!def.tags.includes('military') || !weapons?.length) return;
  const role = forceType(def);
  const bonus = weapons.some(w => (w.damageByClass[armorClass] ?? 0) > 0);
  const flanker = role === 'cavalry' && !def.tags.includes('ranged') && (target === 'archer' || target === 'siege');
  const volley = target === 'infantry' && (role === 'archer' || role === 'siege') &&
    weapons.some(w => w.projectileSpeedMilliPerTick > 0 && (w.splashRadiusMilli > 0 || (role === 'archer' && !def.tags.includes('anti_archer'))));
  return bonus || flanker || volley ? forces[target][1] : undefined;
}

type RoleText = [headline: string, strongAgainst: string, watchFor: string, advice: string];
function roleText(def: EntityDef): RoleText {
  const tags = def.tags, weapons = def.combat?.weapons ?? [];
  if (tags.includes('monk')) return ['随军救护，也能夺取圣地', '消耗战', '突入后排的骑兵', '跟在前排身后，路过圣物时带回修道院。'];
  if (tags.includes('healer')) return ['跟随队伍救治伤员', '持久消耗战', '突入后排的骑兵', '把医官留在伤兵附近，让前排挡住追兵。'];
  if (tags.includes('trade')) return ['往返市场运送货物', '资源短缺', '沿途劫掠', '选一条有守军照看的长商路。'];
  if (tags.includes('transport')) return ['渡水运兵，开辟第二战线', '水道阻隔', '拦截的战舰', '先探清登陆点，再派战舰护送。'];
  if (def.gatherer) return tags.includes('ship')
    ? ['捕鱼供粮，满载回港', '陆上粮源不足', '封港的战舰', '选码头附近的鱼群，遇敌立即回港。']
    : ['采集资源，也能建造', '经济短缺', '突袭的骑兵', '靠近交货点开工，遇袭就近驻防。'];
  if (tags.includes('king')) return ['守住国王，保住王旗', '需要固守的局面', '孤身遭伏', '跟随卫队，远离交战前沿。'];
  const role = forceType(def);
  if (weapons.some(w => w.selfDestructOnHit)) return ['贴近目标，一击爆破', '扎堆的目标', '接近前遭集火', '从侧面靠近，选择最密集处。'];
  if (role === 'ship') return ['控制水路，护住航线', '水面敌舰', '火船贴身', '拉开舰距，护住码头和运输船。'];
  if (role === 'siege') {
    if (tags.includes('anti_siege')) return ['从后排点杀敌方器械', '敌方攻城器械', '骑兵绕后', '藏在步兵后面，先打敌军炮阵。'];
    if (weapons.some(w => w.splashRadiusMilli > 0) && !weapons.some(w => (w.damageByClass.building ?? 0) > 100))
      return ['从后排轰击密集队形', '扎堆的步弓手', '骑兵绕后', '瞄准人群，将护卫留在两侧。'];
    return ['打穿城防，为大军开道', '城门和防御建筑', '骑兵绕后', '先让护卫到位，再推进器械。'];
  }
  if (role === 'cavalry' && tags.includes('ranged')) return ['骑射游击，边走边打', '落单的慢速部队', '弓手齐射', '保持射距，边打边转移。'];
  if (role === 'cavalry') return ['绕过前排，截击后军', '弓手和落单器械', '成排的反骑步兵', '从侧翼切入，别正冲枪阵。'];
  if (role === 'archer') return ['隔着前排，集中远射', '慢速近战部队', '骑兵贴身', '让步兵挡在前面，齐射同一目标。'];
  if (tags.includes('anti_building')) return ['贴近城墙，打开缺口', '工事与城门', '城头集火', '先让盾兵接敌，再靠近城门。'];
  if (weapons.some(w => (w.damageByClass.cavalry ?? 0) > 0))
    return ['列阵挡住骑兵冲锋', '骑兵', '弓手远射', '守住路口或列在弓手前方。'];
  if (weapons.some(w => (w.damageByClass.archer ?? 0) > 0))
    return ['迎着箭雨压近弓手', '弓手', '成群近战重兵', '贴近敌方射手，为后排挡箭。'];
  return ['近身稳住战线', '落单的轻装部队', '远程集火', '结队接战，为后排留出射击空间。'];
}

const matchupLabels = {
  cavalry: '骑兵', camel: '骆驼骑兵', archer: '弓手', infantry: '步兵', siege: '攻城器械',
  ship: '战舰', building: '建筑', wall: '城墙', stone_defense: '石砌工事', monk: '僧侣', villager: '村民', hero: '英雄',
} as const;
type UnitRole = { headline: string; strongAgainst: string; watchFor: string; advice: string };
const rolesByDef = new WeakMap<EntityDef, UnitRole>();
export function describeUnitRole(def: EntityDef): UnitRole {
  const known = rolesByDef.get(def);
  if (known) return known;
  const [headline, usualTargets, watchFor, advice] = roleText(def);
  const weapons = def.combat?.weapons ?? [];
  const strongest = (Object.keys(matchupLabels) as (keyof typeof matchupLabels)[])
    .map(type => ({ label: matchupLabels[type], damage: Math.max(0, ...weapons.map(w => w.damageByClass[type] ?? 0)) }))
    .filter(bonus => bonus.damage > 0).sort((a, b) => b.damage - a.damage).slice(0, 2);
  const role = { headline, strongAgainst: strongest.map(b => b.label).join('、') || usualTargets, watchFor, advice };
  rolesByDef.set(def, role);
  return role;
}

export function visibleEnemyForce(snapshot: RenderSnapshot, defs: ReadonlyMap<string, EntityDef>) {
  const viewer = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
  if (!viewer) return;
  const hostile = new Set(snapshot.players.filter(p => {
    if (p.playerId === viewer.playerId || p.defeated) return false;
    const defaultStance = p.team === viewer.team ? 'ally' : 'enemy';
    return (viewer.diplomacy?.[p.playerId] ?? defaultStance) === 'enemy';
  }).map(p => p.playerId));
  const counts = new Map<ForceType, number>();
  let camels = 0;
  for (const e of snapshot.entities) {
    if (e.kind !== 'unit' || e.action === 'dead' || !hostile.has(e.ownerId)) continue;
    const x = Math.floor(e.x / MILLI_TILE), y = Math.floor(e.y / MILLI_TILE);
    if (x < 0 || x >= snapshot.mapWidth || y < 0 || y >= snapshot.mapHeight ||
        snapshot.fogGrid[y * snapshot.mapWidth + x] !== FogState.VISIBLE) continue;
    const def = defs.get(e.defId), type = def && forceType(def);
    if (type) {
      counts.set(type, (counts.get(type) ?? 0) + 1);
      if (type === 'cavalry' && def?.tags.includes('camel')) camels++;
    }
  }
  let strongest: { type: ForceType; label: string; count: number; armorClass?: 'camel' } | undefined;
  for (const [type, count] of counts) {
    if (count >= 2 && count > (strongest?.count ?? 0)) strongest = { type, label: forces[type][0], count };
  }
  if (strongest?.type === 'cavalry' && camels * 2 > strongest.count) strongest.armorClass = 'camel';
  return strongest;
}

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
