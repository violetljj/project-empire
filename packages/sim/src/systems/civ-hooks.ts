import { PassabilityDomain, type CivilizationDef, type EffectHook, type EntityDef, type ResourceBundle, type SimEvent, type Vec2i } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { lastCombatTick } from './combat.js';
import { isHostile } from './diplomacy.js';

const resources = ['food', 'wood', 'gold', 'stone'] as const;
const names = { food: '食物', wood: '木材', gold: '黄金', stone: '石料' };
type Params = EffectHook['params'];
const zero = (): ResourceBundle => ({ food: 0, wood: 0, gold: 0, stone: 0 });
const amount = (params: Params, key: string): number =>
  typeof params[key] === 'number' ? Math.trunc(params[key]) : 0;
const matches = (def: EntityDef, p: Params): boolean =>
  p.tagFilter === undefined || (typeof p.tagFilter === 'string' && def.tags.includes(p.tagFilter));

function hooks(engine: SimEngine, player: SimPlayerState, event: EffectHook['event']): EffectHook[] {
  return engine.registry.getCivilization(player.civId).hooks.filter(h => h.event === event);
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
  for (const h of engine.registry.getCivilization(player.civId).hooks) {
    if (h.event === 'onMatchStart' && typeof h.params[key] === 'number') return h.params[key];
  }
  return fallback;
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
    award(engine, events, player, '时代赏赐', reward);
  }
}

const constructionCosts = new WeakMap<SimEntity, ResourceBundle>();
export function rememberBuildPayment(site: SimEntity, cost: ResourceBundle): void {
  constructionCosts.set(site, { ...cost });
}
export function paidBuildCost(site: SimEntity): ResourceBundle | undefined { return constructionCosts.get(site); }

export function onCivBuildingComplete(engine: SimEngine, events: SimEvent[], player: SimPlayerState, site: SimEntity): void {
  const cost = constructionCosts.get(site);
  constructionCosts.delete(site);
  if (!cost) return;
  const def = engine.getDefForEntity(site);
  for (const { params } of hooks(engine, player, 'onBuildingComplete')) {
    if (!matches(def, params)) continue;
    const reward = zero();
    for (const key of resources) reward[key] = Math.floor(cost[key] * amount(params, 'refundPercent') / 100);
    reward.wood += amount(params, 'flatWoodRefund');
    award(engine, events, player, '营建返还', reward, site);
  }
}

export function onCivUnitSpawn(engine: SimEngine, events: SimEvent[], player: SimPlayerState, unit: SimEntity): void {
  const def = engine.getDefForEntity(unit);
  for (const { params } of hooks(engine, player, 'onUnitSpawn')) {
    if (!matches(def, params)) continue;
    const reward = zero();
    reward.wood = amount(params, 'woodRefund');
    reward.gold = amount(params, 'goldRefund');
    award(engine, events, player, '训练返还', reward, unit);
  }
}

export function onCivKill(engine: SimEngine, events: SimEvent[], killerOwnerId: number, victim: SimEntity): void {
  const player = engine.players.get(killerOwnerId), enemy = engine.players.get(victim.ownerId);
  if (!player || !enemy || !isHostile(player, enemy)) return;
  const kind = engine.getDefForEntity(victim).kind;
  if (kind !== 'building' && kind !== 'unit') return;
  const rules = hooks(engine, player, 'onKill');
  if (!rules.length) return;
  player.civKillCounter = (player.civKillCounter ?? 0) + 1;
  for (const { params } of rules) {
    if (params.victimKind !== undefined && params.victimKind !== kind) continue;
    const every = amount(params, 'everyNKills');
    if (every > 0 && player.civKillCounter % every !== 0) continue;
    const reward = zero();
    for (const key of resources) reward[key] = amount(params, key);
    const ticks = amount(params, 'buffTicks'), pct = amount(params, 'attackBuffPct');
    let detail = '';
    if (ticks > 0 && pct > 0) {
      player.civAttackBuffTicks = ticks;
      player.civAttackBuffPct = pct;
      player.civBuffLabel = typeof params.buffLabel === 'string' ? params.buffLabel : '全军振奋';
      detail = `全军攻击 +${pct}%`;
    }
    award(engine, events, player, detail ? player.civBuffLabel! : '战利品', reward, victim, detail);
  }
}

export function stepCivHooks(engine: SimEngine): void {
  for (const player of engine.players.values()) {
    if (player.civAttackBuffTicks && --player.civAttackBuffTicks === 0) {
      player.civAttackBuffPct = undefined;
      player.civBuffLabel = undefined;
    }
    if (player.defeated) continue;
    for (const { params } of hooks(engine, player, 'periodicAura')) {
      const interval = amount(params, 'intervalTicks'), heal = amount(params, 'healAmount');
      if (!interval || heal <= 0 || (engine.tick + 1) % interval !== 0) continue;
      for (const e of engine.entities.values()) {
        if (e.ownerId !== player.playerId || !e.isComplete || e.action === 'dead' || e.hp >= e.maxHp) continue;
        const def = engine.getDefForEntity(e);
        if (def.kind !== params.targetKind || !matches(def, params)) continue;
        if (params.outOfCombatOnly && (e.action === 'attacking' || engine.tick - (lastCombatTick(e) ?? -interval) < interval)) continue;
        e.hp = Math.min(e.maxHp, e.hp + heal);
      }
    }
  }
}
