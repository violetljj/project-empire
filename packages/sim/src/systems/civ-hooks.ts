import { MILLI_TILE, PassabilityDomain, type CivilizationDef, type EffectHook, type EntityDef, type ResourceBundle, type SimEvent, type Vec2i } from '@empire/contracts';
import { milliToTile, type SpatialHashGrid } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { lastCombatTick } from './combat.js';
import { isHostile } from './diplomacy.js';
import { unitArea } from './area-index.js';

const resources = ['food', 'wood', 'gold', 'stone'] as const;
const names = { food: '食物', wood: '木材', gold: '黄金', stone: '石料' };
type Params = EffectHook['params'];
const zero = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const amount = (params: Params, key: string): number =>
  typeof params[key] === 'number' ? Math.trunc(params[key]) : 0;
const matches = (def: EntityDef, p: Params): boolean =>
  (p.tagFilter === undefined || (typeof p.tagFilter === 'string' && def.tags.includes(p.tagFilter))) &&
  (!Array.isArray(p.excludeTags) || !p.excludeTags.some(tag => typeof tag === 'string' && def.tags.includes(tag)));

// Index the immutable content pack once. Event dispatch never scans the player's research tree.
type ResearchHook = { techId: string; hook: EffectHook };
const researchEvents = new WeakMap<SimEngine['registry'], Map<EffectHook['event'], ResearchHook[]>>();
const noResearchHooks: readonly ResearchHook[] = [];

function researchHooks(engine: SimEngine, event: EffectHook['event']): readonly ResearchHook[] {
  let index = researchEvents.get(engine.registry);
  if (!index) {
    index = new Map();
    for (const tech of engine.registry.techs.values()) {
      for (const hook of tech.hooks) {
        const bucket = index.get(hook.event) ?? [];
        bucket.push({ techId: tech.id, hook });
        index.set(hook.event, bucket);
      }
    }
    researchEvents.set(engine.registry, index);
  }
  return index.get(event) ?? noResearchHooks;
}

const civEvents = new WeakMap<CivilizationDef, Map<EffectHook['event'], EffectHook[]>>();
const noHooks: readonly EffectHook[] = [];
function civRules(civ: CivilizationDef, event: EffectHook['event']): readonly EffectHook[] {
  let byEvent = civEvents.get(civ);
  if (!byEvent) {
    civEvents.set(civ, byEvent = new Map());
    for (const hook of civ.hooks) {
      let group = byEvent.get(hook.event);
      if (!group) byEvent.set(hook.event, group = []);
      group.push(hook);
    }
  }
  return byEvent.get(event) ?? noHooks;
}

interface HookSelection { base: readonly EffectHook[]; enabled: boolean[]; rules: EffectHook[] }
const selections = new WeakMap<SimPlayerState, Map<EffectHook['event'], HookSelection>>();

function hooks(engine: SimEngine, player: SimPlayerState, event: EffectHook['event']): readonly EffectHook[] {
  const base = civRules(engine.registry.getCivilization(player.civId), event);
  if (!player.researchedTechIds.size) return base;
  const research = researchHooks(engine, event);
  if (!research.length) return base;
  let byEvent = selections.get(player);
  if (!byEvent) selections.set(player, byEvent = new Map());
  let selected = byEvent.get(event);
  if (!selected || selected.base !== base) {
    byEvent.set(event, selected = { base, enabled: [], rules: [] });
  }
  let changed = false;
  for (let i = 0; i < research.length; i++) {
    const enabled = player.researchedTechIds.has(research[i]!.techId);
    if (selected.enabled[i] !== enabled) { changed = true; selected.enabled[i] = enabled; }
  }
  if (changed) {
    selected.rules = [...base];
    for (let i = 0; i < research.length; i++) if (selected.enabled[i]) selected.rules.push(research[i]!.hook);
  }
  return selected.rules;
}

export function playerHasBallistics(engine: SimEngine, player: SimPlayerState): boolean {
  return hooks(engine, player, 'onUnitSpawn').some(rule => rule.params.enableBallistics === true);
}

/** Work per tick at this site, shared by order validation and active construction. */
export function constructionPower(civ: CivilizationDef, builder: EntityDef, site: EntityDef): number {
  if (builder.kind !== 'unit' || site.kind !== 'building') return 0;
  if (builder.gatherer) return builder.gatherer.buildPowerPerTick;
  if (site.tags.includes('stakes') && builder.tags.includes('infantry')) return 8;
  if (builder.canBuildTags?.some(tag => site.tags.includes(tag))) return 8;
  const fieldEngineer = civ.hooks.some(({ event, params }) =>
    event === 'onMatchStart' && typeof params.fieldBuilderTag === 'string' && builder.tags.includes(params.fieldBuilderTag) &&
    Array.isArray(params.fieldBuildableTags) && params.fieldBuildableTags.some(tag => site.tags.includes(tag)));
  return fieldEngineer ? 8 : 0;
}

export function matchParam(engine: SimEngine, player: SimPlayerState, key: string, fallback = 0): number {
  let value = fallback;
  for (const h of civRules(engine.registry.getCivilization(player.civId), 'onMatchStart')) {
    if (typeof h.params[key] === 'number') {
      value = h.params[key];
      break;
    }
  }
  if (player.researchedTechIds.size) {
    for (const { techId, hook } of researchHooks(engine, 'onMatchStart')) {
      if (player.researchedTechIds.has(techId)) value += amount(hook.params, key + 'Add');
    }
  }
  return value;
}

function award(engine: SimEngine, events: SimEvent[], player: SimPlayerState, title: string,
               reward: ResourceBundle, point?: Vec2i, effect = ''): void {
  const details: string[] = [];
  for (const key of resources) {
    if (!reward[key]) continue;
    player.resources[key] += reward[key];
    details.push(`${names[key]} +${reward[key]}`);
  }
  if (effect) details.push(effect);
  if (details.length) events.push({ type: 'civ_bonus_triggered', tick: engine.tick, playerId: player.playerId,
    title, detail: details.join('，'), x: point?.x, y: point?.y });
}

export function startCivHooks(engine: SimEngine, player: SimPlayerState, tc: SimEntity): void {
  player.marketFeePercent = matchParam(engine, player, 'marketFeePercent', 20);
  let count = Math.trunc(matchParam(engine, player, 'bonusSheep'));
  if (count <= 0) return;
  const sheep = [...player.resolvedDefs.values()].find(d => d.tags.includes('herdable') && d.resourceNode?.resourceType === 'food');
  if (!sheep) return;
  const cx = milliToTile(tc.x), cy = milliToTile(tc.y);
  const occupied = new Set([...engine.entities.values()].map(e => engine.nav.index(milliToTile(e.x), milliToTile(e.y))));
  for (let r = 1; r <= Math.max(engine.map.width, engine.map.height) && count > 0; r++) {
    for (let y = cy - r; y <= cy + r && count > 0; y++) {
      for (let x = cx - r; x <= cx + r && count > 0; x++) {
        if (Math.max(Math.abs(x - cx), Math.abs(y - cy)) !== r || occupied.has(engine.nav.index(x, y))) continue;
        if (!engine.nav.isWalkable(x, y, PassabilityDomain.LAND, player.team)) continue;
        engine.spawnEntityAtTile(sheep.id, player.playerId, x, y, true);
        count--;
      }
    }
  }
}

export function researchCost(engine: SimEngine, player: SimPlayerState, base: ResourceBundle): ResourceBundle {
  let costMilli = 1000;
  for (const { params } of hooks(engine, player, 'onAgeUp')) {
    const factor = params[player.age];
    if (typeof factor === 'number') costMilli = Math.trunc(costMilli * Math.round(factor * 1000) / 1000);
  }
  if (costMilli === 1000) return base;
  const cost = { ...base };
  for (const key of resources) cost[key] = Math.floor(base[key] * costMilli / 1000);
  return cost;
}

export function onCivAgeUp(engine: SimEngine, events: SimEvent[], player: SimPlayerState): void {
  for (const { params } of hooks(engine, player, 'onAgeUp')) {
    const reward = zero();
    reward.gold = amount(params, 'ageUpGoldBonus');
    reward.wood = amount(params, 'ageUpWoodBonus');
    award(engine, events, player, '时代赏赐', reward);
  }
}

const constructionCosts = new WeakMap<SimEntity, ResourceBundle>();
const completedWallCosts = new WeakMap<SimEntity, ResourceBundle>();
export function rememberBuildPayment(site: SimEntity, cost: ResourceBundle): void {
  constructionCosts.set(site, { ...cost });
}
export function paidBuildCost(site: SimEntity): ResourceBundle | undefined {
  return constructionCosts.get(site) ?? completedWallCosts.get(site);
}

/** Recover nearby survivors, excluding transported/garrisoned units and other players' armies. */
type CombatArea = { readonly spatial: SpatialHashGrid };
const healIds = new WeakMap<SimEngine, number[]>();
const nonCombatUnitTags = new WeakMap<SimEngine['registry'], Set<string>>();
function combatCoversTag(engine: SimEngine, tag: string): boolean {
  let excluded = nonCombatUnitTags.get(engine.registry);
  if (!excluded) {
    nonCombatUnitTags.set(engine.registry, excluded = new Set());
    for (const def of engine.registry.entities.values()) {
      if (def.kind === 'unit' && !def.health) for (const t of def.tags) excluded.add(t);
    }
  }
  return !excluded.has(tag);
}
function healNearby(engine: SimEngine, player: SimPlayerState, params: Params, point: Vec2i, frame?: CombatArea): string {
  const heal = amount(params, 'healNearby'), radius = MILLI_TILE * amount(params, 'healRadiusTiles');
  const tag = params.healAllyTag;
  if (!(heal > 0 && radius > 0 && typeof tag === 'string')) return '';
  let count = 0;
  const healAlly = (ally: SimEntity): void => {
    if (ally.ownerId !== player.playerId || !ally.isComplete || ally.garrisonedInId !== undefined ||
        ally.hp <= 0 || ally.hp >= ally.maxHp || (ally.x - point.x) ** 2 + (ally.y - point.y) ** 2 > radius ** 2) return;
    const def = engine.getDefForEntity(ally);
    if (def.kind !== 'unit' || !def.tags.includes(tag)) return;
    ally.hp = Math.min(ally.maxHp, ally.hp + heal);
    count++;
  };
  if (frame && combatCoversTag(engine, tag)) {
    let ids = healIds.get(engine);
    if (!ids) healIds.set(engine, ids = []);
    for (const id of frame.spatial.queryRadiusInto(point.x, point.y, radius, ids)) healAlly(engine.entities.get(id)!);
  } else for (const ally of unitArea(engine).around(point, radius)) healAlly(ally);
  return count ? count + ' 名友军恢复生命' : '';
}

export function onCivBuildingComplete(engine: SimEngine, events: SimEvent[], player: SimPlayerState, site: SimEntity): void {
  const cost = constructionCosts.get(site);
  constructionCosts.delete(site);
  if (!cost) return;
  const def = engine.getDefForEntity(site);
  if (def.footprint.isGate || def.tags.includes('wall')) completedWallCosts.set(site, cost);
  for (const { params } of hooks(engine, player, 'onBuildingComplete')) {
    if (!matches(def, params)) continue;
    const reward = zero();
    for (const key of resources) reward[key] = Math.floor(cost[key] * amount(params, 'refundPercent') / 100);
    reward.wood += amount(params, 'flatWoodRefund');
    const recovery = healNearby(engine, player, params, site);
    award(engine, events, player, recovery ? '营建补给' : '营建返还', reward, site, recovery);
  }
}

export function onCivUnitSpawn(engine: SimEngine, events: SimEvent[], player: SimPlayerState, unit: SimEntity): void {
  const def = engine.getDefForEntity(unit);
  for (const { params } of hooks(engine, player, 'onUnitSpawn')) {
    if (!matches(def, params)) continue;
    if (typeof params.withinAuraOf === 'string' && !engine.entities.roster.auraBuildings.some(source => {
      if (source.defId !== params.withinAuraOf || source.ownerId !== unit.ownerId || !source.isComplete || source.hp <= 0) return false;
      const radius = (engine.getDefForEntity(source).buildingAura?.radiusTiles ?? 0) * MILLI_TILE;
      return (source.x - unit.x) ** 2 + (source.y - unit.y) ** 2 <= radius ** 2;
    })) continue;
    const reward = zero();
    reward.food = amount(params, 'foodRefund');
    reward.wood = amount(params, 'woodRefund');
    reward.gold = amount(params, 'goldRefund');
    award(engine, events, player, '训练返还', reward, unit);
  }
}

export function onCivKill(engine: SimEngine, events: SimEvent[], killerOwnerId: number, victim: SimEntity, frame?: CombatArea): void {
  const player = engine.players.get(killerOwnerId), enemy = engine.players.get(victim.ownerId);
  if (!player || !enemy || !isHostile(player, enemy)) return;
  const def = engine.getDefForEntity(victim), kind = def.kind;
  if (kind !== 'building' && kind !== 'unit') return;
  const rules = hooks(engine, player, 'onKill');
  if (!rules.length) return;
  let counted = false;
  for (const { id, params } of rules) {
    if ((params.victimKind !== undefined && params.victimKind !== kind) || !matches(def, params)) continue;
    if (!counted) {
      player.civKillCounter = (player.civKillCounter ?? 0) + 1;
      counted = true;
    }
    const every = amount(params, 'everyNKills');
    if (every > 1) {
      const progress = player.civKillProgress ??= new Map();
      const count = (progress.get(id) ?? 0) + 1;
      if (count < every) { progress.set(id, count); continue; }
      progress.delete(id);
    }
    const reward = zero();
    for (const key of resources) reward[key] = amount(params, key);
    const ticks = amount(params, 'buffTicks'), pct = amount(params, 'attackBuffPct');
    let detail = '';
    const activePct = player.civAttackBuffTicks ? player.civAttackBuffPct ?? 0 : 0;
    if (ticks > 0 && pct > 0 && pct >= activePct) {
      player.civAttackBuffTicks = pct === activePct ? Math.max(ticks, player.civAttackBuffTicks ?? 0) : ticks;
      player.civAttackBuffPct = pct;
      player.civBuffLabel = typeof params.buffLabel === 'string' ? params.buffLabel : '全军振奋';
      detail = `全军攻击 +${pct}%`;
    }
    const recovery = healNearby(engine, player, params, victim, frame);
    award(engine, events, player, detail ? player.civBuffLabel! : '战利品', reward, victim, [detail, recovery].filter(Boolean).join('，'));
  }
}

export function stepCivHooks(engine: SimEngine): void {
  let due: Map<number, { params: Params; interval: number; heal: number }[]> | undefined;
  let units = false, buildings = false, other = false;
  for (const player of engine.players.values()) {
    if (player.civAttackBuffTicks && --player.civAttackBuffTicks === 0) {
      player.civAttackBuffPct = undefined;
      player.civBuffLabel = undefined;
    }
    if (player.defeated) continue;
    for (const { params } of hooks(engine, player, 'periodicAura')) {
      const interval = amount(params, 'intervalTicks'), heal = amount(params, 'healAmount');
      if (!interval || heal <= 0 || (engine.tick + 1) % interval !== 0) continue;
      due ??= new Map();
      let rules = due.get(player.playerId);
      if (!rules) due.set(player.playerId, rules = []);
      rules.push({ params, interval, heal });
      if (params.targetKind === 'unit') units = true;
      else if (params.targetKind === 'building') buildings = true;
      else other = true;
    }
  }
  if (!due) return;
  const apply = (list: readonly SimEntity[]) => {
    for (const e of list) {
      if (!e.isComplete || e.action === 'dead' || e.hp >= e.maxHp) continue;
      const rules = due.get(e.ownerId);
      if (!rules) continue;
      const def = engine.getDefForEntity(e);
      for (const { params, interval, heal } of rules) {
        if (def.kind !== params.targetKind || !matches(def, params)) continue;
        if (params.outOfCombatOnly && (e.action === 'attacking' || engine.tick - (lastCombatTick(e) ?? -interval) < interval)) continue;
        e.hp = Math.min(e.maxHp, e.hp + heal);
      }
    }
  };
  const { roster } = engine.entities;
  if (other) apply(roster.liveEntities);
  else {
    if (units) apply(roster.units);
    if (buildings) apply(roster.buildings);
  }
}
