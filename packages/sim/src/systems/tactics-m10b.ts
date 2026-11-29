import {
  AGE_ORDER, PassabilityDomain, type EntityDef, type SimEvent, type TurretUpgradeId, type Vec2i,
} from '@empire/contracts';
import { distMilli, milliToTile, SpatialHashGrid, type StateHasher } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState, SimProjectile } from '../types.js';
import type { BuildingTiles } from './building-tiles.js';
import type { CombatContext } from './combat.js';
import type { CombatFrame } from './combat-spatial.js';
import { isMutualAlly } from './diplomacy.js';

export const STAKE_RADIUS = 900;
export const STEALTH_REVEAL_RADIUS = 3500;

interface TacticsMap {
  forestCoverGrid?: Uint8Array;
  gateFootprints?: BuildingTiles;
  readonly stakes: Set<SimEntity>;
  readonly stakedRiders: Set<SimEntity>;
  readonly upgrades: Set<SimEntity>;
}

const maps = new WeakMap<NavGrid, TacticsMap>();

function ensureMap(nav: NavGrid): TacticsMap {
  let state = maps.get(nav);
  if (!state) maps.set(nav, state = { stakes: new Set(), stakedRiders: new Set(), upgrades: new Set() });
  return state;
}

export function activeStakes(nav: NavGrid): ReadonlySet<SimEntity> | undefined { return maps.get(nav)?.stakes; }

export function slowWithStakes(nav: NavGrid, rider: SimEntity): void {
  rider.stakeSlowTicks = 40;
  rider.stakeCooldownTicks = 30;
  ensureMap(nav).stakedRiders.add(rider);
}

export function stepStakeTimers(nav: NavGrid): void {
  const riders = maps.get(nav)?.stakedRiders;
  if (!riders?.size) return;
  for (const rider of riders) {
    rider.stakeSlowTicks = (rider.stakeSlowTicks ?? 0) > 1 ? rider.stakeSlowTicks! - 1 : undefined;
    rider.stakeCooldownTicks = (rider.stakeCooldownTicks ?? 0) > 1 ? rider.stakeCooldownTicks! - 1 : undefined;
    if (!rider.stakeSlowTicks && !rider.stakeCooldownTicks) riders.delete(rider);
  }
}

function stampTree(nav: NavGrid, entity: Vec2i, delta: 1 | -1): void {
  const state = ensureMap(nav);
  const cover = state.forestCoverGrid ??= new Uint8Array(nav.width * nav.height);
  const tx = milliToTile(entity.x), ty = milliToTile(entity.y);
  for (let dy = -2; dy <= 2; dy++) {
    for (let dx = -2; dx <= 2; dx++) {
      const x = tx + dx, y = ty + dy;
      if (dx * dx + dy * dy > 4 || x < 0 || y < 0 || x >= nav.width || y >= nav.height) continue;
      const index = y * nav.width + x;
      cover[index] = Math.max(0, Math.min(255, cover[index]! + delta));
    }
  }
}

export function registerTacticsEntity(engine: SimEngine, entity: SimEntity): void {
  const { tags, footprint } = engine.registry.getEntity(entity.defId);
  if (footprint.isGate) ensureMap(engine.nav).gateFootprints = engine.entities.roster.buildingTiles;
  if (tags.includes('tree')) stampTree(engine.nav, entity, 1);
  if (entity.isComplete && tags.includes('stakes')) ensureMap(engine.nav).stakes.add(entity);
}

export function completeTacticsEntity(engine: SimEngine, entity: SimEntity): void {
  if (engine.registry.getEntity(entity.defId).tags.includes('stakes')) ensureMap(engine.nav).stakes.add(entity);
}

export function removeTacticsEntity(engine: SimEngine, entity: SimEntity): void {
  if (entity.action === 'dead') return;
  const state = maps.get(engine.nav);
  if (!state) return;
  if (state.forestCoverGrid && engine.registry.getEntity(entity.defId).tags.includes('tree')) stampTree(engine.nav, entity, -1);
  state.stakes.delete(entity);
  if (entity.stakeSlowTicks || entity.stakeCooldownTicks) state.stakedRiders.delete(entity);
  if (entity.pendingTurretUpgrade) state.upgrades.delete(entity);
}

export function forestGrid(nav: NavGrid): Uint8Array | undefined { return maps.get(nav)?.forestCoverGrid; }

function underCover(nav: NavGrid, entity: SimEntity, cover: Uint8Array): boolean {
  return (cover[milliToTile(entity.y) * nav.width + milliToTile(entity.x)] ?? 0) >= 2;
}

const eligible = new WeakMap<EntityDef, boolean>();
export function canHideInForest(def: EntityDef): boolean {
  const prior = eligible.get(def);
  if (prior !== undefined) return prior;
  const tags = def.tags;
  const hide = def.kind === 'unit' && (tags.includes('infantry') || tags.includes('archer')) &&
    !tags.includes('cavalry') && !tags.includes('camel') && !tags.includes('siege') && !tags.includes('ship');
  eligible.set(def, hide);
  return hide;
}

export function updateConcealment(nav: NavGrid, cover: Uint8Array, entity: SimEntity, tick: number): void {
  const hidden = entity.garrisonedInId === undefined && underCover(nav, entity, cover) &&
    tick - (entity.lastTacticalAttackTick ?? -50) >= 50;
  if (hidden === (entity.stealthed === true)) return;
  entity.stealthed = entity.ambushReady = hidden || undefined;
}

export function initializeForestConcealment(engine: SimEngine): void {
  const cover = forestGrid(engine.nav);
  if (!cover) return;
  for (const unit of engine.entities.roster.concealableUnits) {
    updateConcealment(engine.nav, cover, unit, engine.tick);
  }
}

export function revealOnAttack(entity: SimEntity, def: EntityDef, tick: number, concealmentEnabled: boolean): boolean {
  if (concealmentEnabled && canHideInForest(def)) entity.lastTacticalAttackTick = tick;
  const ambush = entity.ambushReady === true;
  if (ambush) entity.stealthed = entity.ambushReady = undefined;
  return ambush;
}

export function inStealthRevealRange(observer: Vec2i, target: Vec2i): boolean {
  return (observer.x - target.x) ** 2 + (observer.y - target.y) ** 2 <= STEALTH_REVEAL_RADIUS ** 2;
}

type VisibilityWorld = Pick<SimEngine, 'nav' | 'players' | 'entities'>;
type StealthQuery = (viewer: SimPlayerState, target: SimEntity) => boolean;
interface DetectorIndex { grid: SpatialHashGrid; ids: number[]; batch?: StealthQuery }
const detectors = new WeakMap<VisibilityWorld['entities'], DetectorIndex>();

function visibleWithoutDetectors(engine: VisibilityWorld, viewer: SimPlayerState, target: SimEntity): boolean {
  if (!target.stealthed || target.ownerId === viewer.playerId) return true;
  const cover = forestGrid(engine.nav);
  if (!cover || !underCover(engine.nav, target, cover)) return true;
  const owner = engine.players.get(target.ownerId);
  return !!owner && isMutualAlly(viewer, owner);
}

/** Use for one observation pass. The next pass sees same-tick movement, garrisons and new observers. */
export function createStealthQuery(engine: VisibilityWorld): StealthQuery {
  const visible: StealthQuery = (viewer, target) => {
    if (visibleWithoutDetectors(engine, viewer, target)) return true;
    let index = detectors.get(engine.entities);
    if (!index) detectors.set(engine.entities, index = { grid: new SpatialHashGrid(STEALTH_REVEAL_RADIUS), ids: [] });
    if (index.batch !== visible) {
      index.grid.clear();
      for (const eye of engine.entities.roster.sightSources) index.grid.insertOrUpdate(eye.id, eye.x, eye.y);
      index.batch = visible;
    }
    for (const id of index.grid.queryRadiusInto(target.x, target.y, STEALTH_REVEAL_RADIUS, index.ids)) {
      const observer = engine.entities.get(id)!;
      if (!inStealthRevealRange(observer, target)) continue;
      const eye = engine.players.get(observer.waystationOwnerId ?? observer.ownerId);
      if (eye && isMutualAlly(viewer, eye)) return true;
    }
    return false;
  };
  return visible;
}

/** A single command can run between arbitrary mutations to the public entities. */
export function isEntityVisible(engine: VisibilityWorld, viewer: SimPlayerState, target: SimEntity): boolean {
  if (visibleWithoutDetectors(engine, viewer, target)) return true;
  for (const observer of engine.entities.roster.sightSources) {
    if (inStealthRevealRange(observer, target)) {
      const eye = engine.players.get(observer.waystationOwnerId ?? observer.ownerId);
      if (eye && isMutualAlly(viewer, eye)) return true;
    }
  }
  return false;
}

const costKeys = ['food', 'wood', 'gold', 'stone'] as const;

export function assignTurretUpgrade(engine: SimEngine, player: SimPlayerState, buildingId: number, turretId: TurretUpgradeId): void {
  const building = engine.entities.get(buildingId);
  if (!building || building.ownerId !== player.playerId || building.action === 'dead' || !building.isComplete ||
      building.turretUpgrade || building.pendingTurretUpgrade) return;
  const upgrade = engine.registry.turretUpgrades.get(turretId);
  if (!upgrade || AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(upgrade.minAge) ||
      costKeys.some(key => player.resources[key] < upgrade.cost[key])) return;
  const def = engine.getDefForEntity(building);
  if (def.kind !== 'building' || !upgrade.applicableTags.some(tag => def.tags.includes(tag))) return;
  for (const key of costKeys) player.resources[key] -= upgrade.cost[key];
  building.pendingTurretUpgrade = turretId;
  building.turretUpgradeTicks = 0;
  building.turretUpgradeTotalTicks = upgrade.researchTicks;
  ensureMap(engine.nav).upgrades.add(building);
}

export function stepTurretUpgrades(engine: SimEngine, events: SimEvent[]): void {
  const active = maps.get(engine.nav)?.upgrades;
  if (!active?.size) return;
  for (const building of active) {
    const turretId = building.pendingTurretUpgrade;
    if (!turretId || building.action === 'dead' || engine.entities.get(building.id) !== building) {
      active.delete(building);
      continue;
    }
    if (!engine.debugFlags.instantBuild) {
      building.turretUpgradeTicks = (building.turretUpgradeTicks ?? 0) + 1;
      if (building.turretUpgradeTicks < (building.turretUpgradeTotalTicks ?? 0)) continue;
    }
    active.delete(building);
    building.turretUpgrade = turretId;
    building.pendingTurretUpgrade = undefined;
    building.turretUpgradeTicks = building.turretUpgradeTotalTicks = undefined;
    events.push({ type: 'turret_upgraded', tick: engine.tick, ownerId: building.ownerId, entityId: building.id, turretId });
  }
}

const noTacticsObservation = Object.freeze({});

export function tacticsObservation(entity: SimEntity) {
  if (!entity.turretUpgrade && !entity.pendingTurretUpgrade && !entity.stealthed) return noTacticsObservation;
  return {
    ...(entity.turretUpgrade && { turretUpgrade: entity.turretUpgrade }),
    ...(entity.pendingTurretUpgrade && { pendingTurretUpgrade: entity.pendingTurretUpgrade,
      turretUpgradeProgress: (entity.turretUpgradeTicks ?? 0) / Math.max(1, entity.turretUpgradeTotalTicks ?? 1) }),
    ...(entity.stealthed && { stealthed: true }),
  };
}

export function hashTacticsEntity(h: StateHasher, e: SimEntity): void {
  if (!e.turretUpgrade && !e.pendingTurretUpgrade && !e.stealthed && !e.ambushReady &&
      e.stakeSlowTicks === undefined && e.stakeCooldownTicks === undefined &&
      e.lastTacticalAttackTick === undefined && e.tacticalFormation === undefined) return;
  h.writeString('m10b');
  h.writeString(e.turretUpgrade ?? '');
  h.writeString(e.pendingTurretUpgrade ?? '');
  h.writeInt(e.turretUpgradeTicks ?? 0);
  h.writeInt(e.turretUpgradeTotalTicks ?? 0);
  h.writeInt(e.turretCooldownTicks ?? 0);
  h.writeInt(e.stealthed ? 1 : 0);
  h.writeInt(e.ambushReady ? 1 : 0);
  h.writeInt(e.lastTacticalAttackTick ?? -1);
  h.writeInt(e.stakeSlowTicks ?? 0);
  h.writeInt(e.stakeCooldownTicks ?? 0);
  h.writeString(e.tacticalFormation ?? '');
}

export function highGroundSight(elevation: number): number { return elevation >= 3 ? 2 : elevation >= 2 ? 1 : 0; }

export function wading(nav: NavGrid, entity: SimEntity, def: EntityDef): boolean {
  if (!nav.hasShallows || def.kind !== 'unit' || !(def.footprint.passabilityMask & PassabilityDomain.LAND)) return false;
  const tile = nav.index(milliToTile(entity.x), milliToTile(entity.y));
  return !nav.isBridgeTile(tile) && nav.isUnfrozenShallows(tile);
}

function obstructsCharge(ctx: CombatContext, rider: SimEntity, def: EntityDef): boolean {
  const terrain = maps.get(ctx.nav);
  if ((terrain?.forestCoverGrid && underCover(ctx.nav, rider, terrain.forestCoverGrid)) || wading(ctx.nav, rider, def)) return true;
  const buildings = terrain?.gateFootprints?.at(milliToTile(rider.x), milliToTile(rider.y));
  if (buildings) for (const building of buildings) if (ctx.getDef(building).footprint.isGate) return true;
  return false;
}

const motion = new WeakMap<SimEntity, { x: number; y: number; still: number }>();

export function hashMomentum(h: StateHasher, e: SimEntity): void {
  const m = motion.get(e);
  if (!m) return;
  h.writeInt(m.x);
  h.writeInt(m.y);
  h.writeInt(m.still);
}

const enum MomentumRole { Cavalry = 1, Pike = 2 }
const momentumRoles = new WeakMap<EntityDef, number>();

export function updateMomentum(ctx: CombatContext, e: SimEntity, def: EntityDef): void {
  let roles = momentumRoles.get(def);
  if (roles === undefined) {
    const pike = def.tags.includes('anti_cavalry') || (def.tags.includes('infantry') &&
      def.combat?.weapons.some(w => (w.damageByClass.cavalry ?? 0) > 0));
    roles = def.combat ? (def.tags.includes('cavalry') ? MomentumRole.Cavalry : 0) | (pike ? MomentumRole.Pike : 0) : 0;
    momentumRoles.set(def, roles);
  }
  if (!roles) return;
  const cavalry = (roles & MomentumRole.Cavalry) !== 0;
  const last = motion.get(e);
  const distance = last && (last.x !== e.x || last.y !== e.y) ? distMilli(last.x, last.y, e.x, e.y) : 0;
  // An ability grants readiness before this phase, without any travelled distance.
  const instantCharge = cavalry && e.chargeReady && e.chargeDistMilli === 0;
  const still = distance || instantCharge ? 0 : Math.min(11, (last?.still ?? 0) + 1);
  if (last) {
    last.x = e.x;
    last.y = e.y;
    last.still = still;
  } else {
    motion.set(e, { x: e.x, y: e.y, still });
  }
  if (roles & MomentumRole.Pike) e.bracing = distance === 0 && e.garrisonedInId === undefined && (e.action === 'idle' || e.action === 'attacking');
  if (cavalry) {
    const accumulated = instantCharge ? 2500 : (e.chargeDistMilli ?? 0) + distance;
    e.chargeDistMilli = still > 10 || e.garrisonedInId !== undefined || obstructsCharge(ctx, e, def) ? 0 : Math.min(2500, accumulated);
    e.chargeReady = e.chargeDistMilli >= 2500;
  }
}

export function shieldCover(ctx: CombatContext, frame: CombatFrame, target: SimEntity, shot: SimProjectile): SimEntity | undefined {
  const owner = ctx.players.get(target.ownerId);
  if (!owner) return;
  const ax = shot.startX - target.x, ay = shot.startY - target.y;
  for (const id of frame.queryIds(target.x, target.y, 2500)) {
    const shield = ctx.entities.get(id)!;
    if (shield === target || shield.hp <= 0 || shield.garrisonedInId !== undefined) continue;
    const ally = ctx.players.get(shield.ownerId);
    if (!ally || !isMutualAlly(owner, ally)) continue;
    const { kind, tags } = ctx.getDef(shield);
    if (kind !== 'unit' || !tags.includes('infantry') || tags.includes('ranged') || tags.includes('villager') || tags.includes('siege')) continue;
    const dx = shield.x - target.x, dy = shield.y - target.y;
    const rangeSq = dx * dx + dy * dy, dot = dx * ax + dy * ay;
    // 2 * dot > rangeSq means the shield is closer to the shooter than the victim.
    if (rangeSq > 2500 ** 2 || 2 * dot <= rangeSq) continue;
    // cos > 11/20 iff 279 * dot² > 121 * cross² with positive dot. Preserve the exact boundary.
    const dotInt = BigInt(dot), cross = BigInt(dx * ay - dy * ax);
    if (279n * dotInt * dotInt > 121n * cross * cross) return shield;
  }
}

