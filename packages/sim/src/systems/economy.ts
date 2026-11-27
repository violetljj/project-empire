import {
  MILLI_TILE,
  type EntityDef,
  type EntityId,
  type PlayerId,
  type ResourceType,
  type SimEvent,
  type Vec2i,
  type VillagerRole,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { atan2MilliDeg, distMilli } from '@empire/math';
import type { EntityStore } from '../engine/entity-store.js';
import { buildingAttackPath } from '../nav/building-approach.js';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { edictEffects } from './abilities-edicts.js';
import type { BuildingAuraBonus } from './building-auras.js';
import { constructionPower } from './civ-hooks.js';
import { isMutualAlly } from './diplomacy.js';

type EconomyEntities = ReadonlyMap<EntityId, SimEntity> & {
  readonly roster?: EntityStore['roster'];
  markStaticResourceChanged?(entity: SimEntity): void;
};

export interface EconomyContext {
  candidates?: readonly SimEntity[];
  tick: number;
  entities: Map<EntityId, SimEntity> & EconomyEntities;
  players: Map<PlayerId, SimPlayerState>;
  registry: ContentRegistry;
  nav: NavGrid;
  events: SimEvent[];
  getDef: (entity: SimEntity) => EntityDef;
  influenceBonusPct: (entity: SimEntity) => number;
  seasonalFarmBonusPct?: () => number;
  onResourceDeposited?: (playerId: PlayerId, resource: ResourceType, amount: number) => void;
  auraBonus: BuildingAuraBonus;
  carriedFarmIds: Map<EntityId, EntityId>;
  onBuildingCompleted: (building: SimEntity) => void;
  onResourceDepleted: (resource: SimEntity) => void;
}

export function canGatherResource(worker: EntityDef, node: EntityDef): boolean {
  if (!worker.gatherer || !node.resourceNode) return false;
  if (worker.tags.includes('fishing_boat')) return node.tags.includes('fish');
  return !node.tags.includes('fish') || node.tags.includes('shore_fish');
}

export function canDeliverResource(worker: EntityDef, drop: EntityDef, resource: ResourceType): boolean {
  return !!drop.dropOffResources?.includes(resource) &&
    (!worker.tags.includes('fishing_boat') || drop.tags.includes('dock'));
}

function findNearestDropOff(
  ctx: EconomyContext,
  worker: SimEntity,
  resType: ResourceType,
): SimEntity | undefined {
  const workerDef = ctx.getDef(worker);
  const boat = workerDef.tags.includes('fishing_boat');
  let best: SimEntity | undefined;
  let bestDist = Number.MAX_SAFE_INTEGER;
  for (const e of ctx.entities.roster?.liveDropOffs ?? ctx.entities.values()) {
    if (e.ownerId !== worker.ownerId || !e.isComplete || e.action === 'dead') continue;
    const def = ctx.getDef(e);
    if (!canDeliverResource(workerDef, def, resType)) continue;
    const d = distMilli(worker.x, worker.y, e.x, e.y);
    if (d < bestDist || (d === bestDist && best && e.id < best.id)) {
      if (boat && !isWithinInteractReach(worker, workerDef, e, def) &&
          !buildingAttackPath(ctx.nav, worker, e, def.footprint, {
            mask: workerDef.footprint.passabilityMask, team: ctx.players.get(worker.ownerId)?.team,
            radius: workerDef.footprint.radiusMilli ?? 300,
          }).length) continue;
      bestDist = d;
      best = e;
    }
  }
  return best;
}

/** A worker keeps its slot while delivering a load. Reassignments exclude the worker's old slot. */
export function countGatherers(entities: Iterable<SimEntity>, excludeId?: EntityId): Map<EntityId, number> {
  const counts = new Map<EntityId, number>();
  for (const e of entities) {
    if (e.gatherTargetId === undefined || e.id === excludeId || e.garrisonedInId !== undefined ||
        (e.action !== 'gathering' && e.action !== 'returning')) continue;
    counts.set(e.gatherTargetId, (counts.get(e.gatherTargetId) ?? 0) + 1);
  }
  return counts;
}

function nearestResource(entities: EconomyEntities, getDef: EconomyContext['getDef'],
  counts: ReadonlyMap<EntityId, number>, worker: SimEntity, origin: Vec2i, type: ResourceType,
  radius: number, farmsOnly = false): SimEntity | undefined {
  const workerDef = getDef(worker);
  let best: SimEntity | undefined;
  let bestSq = radius * radius;
  for (const node of entities.roster?.liveResourcesByType(type) ?? entities.values()) {
    if (!node.isComplete || node.action === 'dead' || (node.resourceRemaining ?? 0) <= 0) continue;
    const d2 = (origin.x - node.x) ** 2 + (origin.y - node.y) ** 2;
    if (d2 > bestSq || (d2 === bestSq && best && node.id >= best.id)) continue;
    const def = getDef(node);
    const res = def.resourceNode;
    if (res?.resourceType !== type || !canGatherResource(workerDef, def) ||
        (res.isFarm && node.ownerId !== worker.ownerId) || (farmsOnly && !res.isFarm) ||
        (counts.get(node.id) ?? 0) >= res.maxGatherers) continue;
    bestSq = d2;
    best = node;
  }
  return best;
}

function findNearestSimilarResource(ctx: EconomyContext, worker: SimEntity, origin: Vec2i, type: ResourceType,
  radius = 12 * MILLI_TILE): SimEntity | undefined {
  const counts = countGatherers(ctx.entities.roster?.liveGatherers ?? ctx.entities.values(), worker.id);
  return nearestResource(ctx.entities, ctx.getDef, counts, worker, origin, type, radius);
}

// Monk transfers and garrison orders use a centre-distance check plus a walkable line to the face.
export function computeInteractReach(targetDef: EntityDef, actorRadius = 280): number {
  const fp = targetDef.footprint;
  if (fp.shape === 'grid') return Math.max(fp.tilesX ?? 1, fp.tilesY ?? 1) * MILLI_TILE / 2 + 1250;
  return (fp.radiusMilli ?? 300) + actorRadius + 240;
}

export function isWithinInteractReach(actor: SimEntity, actorDef: EntityDef, target: SimEntity, targetDef: EntityDef): boolean {
  const fp = targetDef.footprint;
  let dx = Math.abs(actor.x - target.x);
  let dy = Math.abs(actor.y - target.y);
  const radius = actorDef.footprint.radiusMilli ?? 300;
  if (targetDef.resourceNode?.isFarm && actor.action !== 'repairing') return dx * dx + dy * dy <= 1100 ** 2;
  if (fp.shape === 'circle') return dx * dx + dy * dy <= computeInteractReach(targetDef, radius) ** 2;

  dx = Math.max(0, dx - (fp.tilesX ?? 1) * MILLI_TILE / 2);
  dy = Math.max(0, dy - (fp.tilesY ?? 1) * MILLI_TILE / 2);
  // Repair routes dock at perimeter tile centres. At a corner that leaves 708 milli
  // to the footprint, plus the movement system's 24-milli waypoint arrival tolerance.
  const reach = actor.action === 'repairing' ? Math.max(radius + 420, 708) + 24
    : radius + (targetDef.kind === 'building' ? 420 : 380);
  return dx * dx + dy * dy <= reach * reach;
}

const carryRoles: Record<ResourceType, VillagerRole> = {
  wood: 'lumberjack', food: 'forager', gold: 'gold_miner', stone: 'stone_miner',
};

function gatherRole(def: EntityDef): VillagerRole {
  if (def.resourceNode?.isFarm) return 'farmer';
  if (def.tags.includes('tree')) return 'lumberjack';
  if (def.tags.includes('herdable')) return 'shepherd';
  if (def.tags.includes('huntable')) return 'hunter';
  if (def.tags.includes('berries')) return 'forager';
  return def.resourceNode ? carryRoles[def.resourceNode.resourceType] : 'idle';
}

function gatherOrIdle(getDef: EconomyContext['getDef'], e: SimEntity, node?: SimEntity): void {
  e.action = node ? 'gathering' : 'idle';
  e.gatherTargetId = node?.id;
  e.targetEntityId = undefined;
  e.dropOffTargetId = undefined;
  e.waypoints = [];
  if (node) e.villagerRole = gatherRole(getDef(node));
  else if (e.carryAmount === 0) e.villagerRole = 'idle';
}

/** Assign a job immediately so later commands and builders in this tick see the new reservation. */
export function assignGatherTarget(entities: EconomyEntities, getDef: EconomyContext['getDef'],
  worker: SimEntity, requested?: SimEntity): void {
  let target: SimEntity | undefined;
  if (requested?.isComplete && requested.action !== 'dead' && (requested.resourceRemaining ?? 0) > 0) {
    const def = getDef(requested);
    const resource = def.resourceNode;
    if (resource && canGatherResource(getDef(worker), def) && (!resource.isFarm || requested.ownerId === worker.ownerId)) {
      const counts = countGatherers(entities.roster?.liveGatherers ?? entities.values(), worker.id);
      if ((counts.get(requested.id) ?? 0) < resource.maxGatherers) target = requested;
      else if (resource.isFarm) {
        target = nearestResource(entities, getDef, counts, worker, requested, resource.resourceType, 8 * MILLI_TILE, true);
      }
    }
  }
  gatherOrIdle(getDef, worker, target);
}

// Distribute fractional work across ticks, including builders whose base rate is just one.
function workThisTick(numerator: number, denominator: number, tick: number): number {
  const whole = Math.floor(numerator / denominator);
  const remainder = numerator % denominator;
  if (!remainder) return whole;
  // Center the residue so even four stacked percent modifiers stay within exact integer precision.
  const phase = (tick + Math.floor(denominator / 2)) % denominator - Math.floor(denominator / 2);
  return whole + Math.floor((phase + 1) * remainder / denominator) - Math.floor(phase * remainder / denominator);
}

function foodSourcePercent(def: EntityDef): number {
  return def.resourceNode?.isFarm ? 90 : def.tags.includes('huntable') ? 125
    : def.tags.includes('herdable') ? 105 : def.tags.includes('berries') ? 95 : 100;
}

function stepBuilder(ctx: EconomyContext, e: SimEntity, def: EntityDef, owner: SimPlayerState, candidates: readonly SimEntity[]): void {
  const site = e.targetEntityId === undefined ? undefined : ctx.entities.get(e.targetEntityId);
  if (!site || site.action === 'dead' || site.ownerId !== e.ownerId || site.isComplete) {
    const farm = !e.commandQueue.length && def.gatherer && site?.ownerId === e.ownerId ? site : undefined;
    assignGatherTarget(ctx.entities, ctx.getDef, e, farm);
    return;
  }
  const siteDef = ctx.getDef(site);
  const power = constructionPower(ctx.registry.getCivilization(owner.civId), def, siteDef);
  if (!power) {
    gatherOrIdle(ctx.getDef, e);
    return;
  }
  if (def.gatherer) e.villagerRole = 'builder';
  if (e.waypoints.length || !isWithinInteractReach(e, def, site, siteDef)) return;

  e.facingMilliDeg = atan2MilliDeg(site.y - e.y, site.x - e.x);
  const buildPct = Math.max(0, 100 + (edictEffects(ctx.registry, owner)?.buildSpeedPct ?? 0) +
    ctx.auraBonus(site, 'buildSpeedPct'));
  site.constructionWorkDone = Math.min(site.constructionWorkTotal,
    site.constructionWorkDone + workThisTick(power * buildPct, 100, ctx.tick));
  site.hp = Math.max(1, Math.floor(site.maxHp * site.constructionWorkDone / Math.max(1, site.constructionWorkTotal)));
  if (site.constructionWorkDone < site.constructionWorkTotal) return;
  site.isComplete = true;
  site.hp = site.maxHp;
  ctx.onBuildingCompleted(site);

  // Release the whole crew, including workers already processed earlier this tick.
  for (const builder of candidates) {
    if (builder.action !== 'building' || builder.targetEntityId !== site.id) continue;
    if (builder.commandQueue.length) {
      gatherOrIdle(ctx.getDef, builder);
    } else if (siteDef.resourceNode?.isFarm) {
      assignGatherTarget(ctx.entities, ctx.getDef, builder, ctx.getDef(builder).gatherer ? site : undefined);
    }
  }
  if (!siteDef.resourceNode?.isFarm && !e.commandQueue.length) {
    // Villagers can work the new camp. Field engineers return to their military role.
    let next: SimEntity | undefined;
    if (def.gatherer) {
      for (const resource of siteDef.dropOffResources ?? []) {
        next = findNearestSimilarResource(ctx, e, site, resource, 9 * MILLI_TILE);
        if (next) break;
      }
    }
    gatherOrIdle(ctx.getDef, e, next);
  }
}

export function stepEconomySystem(ctx: EconomyContext): void {
  const candidates = ctx.candidates ?? ctx.entities.roster?.liveBuildersAndGatherers ??
    [...ctx.entities.values()].sort((a, b) => a.id - b.id);
  for (const e of candidates) {
    if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
    const def = ctx.getDef(e);
    if (!def.gatherer && e.action !== 'building') continue;
    const owner = ctx.players.get(e.ownerId);
    if (!owner) continue;
    if (e.action === 'building') {
      stepBuilder(ctx, e, def, owner, candidates);
      continue;
    }
    if (!def.gatherer) continue;

    if (e.action === 'idle' && e.carryAmount === 0) e.villagerRole = 'idle';

    if (e.action === 'repairing') {
      const target = e.targetEntityId === undefined ? undefined : ctx.entities.get(e.targetEntityId);
      const targetOwner = target && ctx.players.get(target.ownerId);
      if (target && targetOwner && isMutualAlly(owner, targetOwner) && target.isComplete &&
          target.action !== 'dead' && target.garrisonedInId === undefined && target.hp < target.maxHp) {
        const targetDef = ctx.getDef(target);
        const masonry = targetDef.cost !== undefined && targetDef.cost.stone > targetDef.cost.wood;
        if (owner.resources.wood > 0 && (!masonry || owner.resources.stone > 0)) {
          e.villagerRole = 'builder';
          if (!isWithinInteractReach(e, def, target, targetDef)) continue;
          e.waypoints.length = 0;
          e.facingMilliDeg = atan2MilliDeg(target.y - e.y, target.x - e.x);
          const damage = target.maxHp - target.hp;
          // Charge once per 25 HP (plus one stone per 100 HP for masonry), including the final partial bundle.
          const wood = Math.ceil(damage / 25), stone = Math.ceil(damage / 100);
          const remaining = Math.max(0, damage - Math.floor(def.gatherer.buildPowerPerTick * 3 / 2),
            (wood - owner.resources.wood) * 25, masonry ? (stone - owner.resources.stone) * 100 : 0);
          owner.resources.wood -= wood - Math.ceil(remaining / 25);
          if (masonry) owner.resources.stone -= stone - Math.ceil(remaining / 100);
          target.hp = target.maxHp - remaining;
          if (remaining > 0 && owner.resources.wood > 0 && (!masonry || owner.resources.stone > 0)) continue;
        }
      }
      e.targetEntityId = undefined;
      gatherOrIdle(ctx.getDef, e);
      continue;
    }

    if (e.action === 'gathering') {
      const node = e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId);
      if (!node || node.action === 'dead' || (node.resourceRemaining ?? 0) <= 0) {
        if (e.commandQueue.length) {
          gatherOrIdle(ctx.getDef, e);
          continue;
        }
        const alt = e.carryType && findNearestSimilarResource(ctx, e, e, e.carryType);
        if (!alt && e.carryAmount > 0 && e.carryType) {
          e.action = 'returning';
          e.gatherTargetId = undefined;
          e.waypoints = [];
        } else {
          gatherOrIdle(ctx.getDef, e, alt);
        }
        continue;
      }

      const nodeDef = ctx.getDef(node);
      const resType = nodeDef.resourceNode?.resourceType;
      if (!resType || !canGatherResource(def, nodeDef)) {
        gatherOrIdle(ctx.getDef, e);
        continue;
      }
      e.villagerRole = gatherRole(nodeDef);
      if (e.carryType && e.carryType !== resType) {
        e.carryAmount = 0;
        ctx.carriedFarmIds.delete(e.id);
        e.gatherAccumMilli = 0;
      }
      e.carryType = resType;
      if (e.waypoints.length || !isWithinInteractReach(e, def, node, nodeDef)) continue;

      e.facingMilliDeg = atan2MilliDeg(node.y - e.y, node.x - e.x);
      if (nodeDef.wildlifeBehavior?.temperament === 'retaliatory' && !node.resourceFelled) {
        e.action = 'attacking';
        e.targetEntityId = node.id;
        continue;
      }
      if (nodeDef.tags.includes('tree') || nodeDef.tags.includes('herdable') || nodeDef.tags.includes('huntable')) {
        node.resourceFelled = true;
      }
      const baseRate = def.gatherer.gatherPerTickMilli[resType] ?? 20;
      const edictPct = Math.max(0, 100 + (edictEffects(ctx.registry, owner)?.gatherRatePct ?? 0));
      const farmPct = nodeDef.resourceNode?.isFarm ? 100 + ctx.influenceBonusPct(node) + (ctx.seasonalFarmBonusPct?.() ?? 0) : 100;
      const miningPct = resType === 'gold' || resType === 'stone' ? 100 + ctx.auraBonus(e, 'miningGatherPct') : 100;
      const sourcePct = nodeDef.gatherRateMultiplierPct ?? 100;
      const localBonus = resType === 'food' ? foodSourcePercent(nodeDef) * farmPct : miningPct * 100;
      e.gatherAccumMilli += workThisTick(baseRate * sourcePct * localBonus * edictPct, 100_000_000, ctx.tick);
      if (e.gatherAccumMilli >= MILLI_TILE) {
        const whole = Math.floor(e.gatherAccumMilli / MILLI_TILE);
        e.gatherAccumMilli -= whole * MILLI_TILE;
        const remaining = node.resourceRemaining ?? 0;
        const room = Math.max(0, def.gatherer.carryCapacity - e.carryAmount);
        const taken = Math.min(whole, remaining, room);
        // Preserve the harvest location even if a later order changes this worker's target.
        if (taken > 0 && nodeDef.resourceNode?.isFarm) ctx.carriedFarmIds.set(e.id, node.id);
        e.carryAmount += taken;
        node.resourceRemaining = remaining - taken;
        if (taken > 0) ctx.entities.markStaticResourceChanged?.(node);
        if (node.resourceRemaining === 0) {
          const resource = nodeDef.resourceNode;
          const farmOwner = ctx.players.get(node.ownerId);
          const reseedCost = nodeDef.cost?.wood ?? 0;
          if (resource?.isFarm && farmOwner?.autoReseedFarms && farmOwner.resources.wood >= reseedCost) {
            farmOwner.resources.wood -= reseedCost;
            node.resourceRemaining = resource.initialAmount;
          } else {
            ctx.onResourceDepleted(node);
          }
          // All workers finish this harvest, even if the farm immediately starts a new crop.
          for (const worker of candidates) {
            if (worker.gatherTargetId === node.id && worker.commandQueue.length &&
                (worker.action === 'gathering' || worker.action === 'returning' || worker.action === 'moving')) {
              gatherOrIdle(ctx.getDef, worker);
            }
          }
          if (e.commandQueue.length) continue;
        }
      }

      if (e.carryAmount >= def.gatherer.carryCapacity || (node.resourceRemaining ?? 0) <= 0) {
        const drop = findNearestDropOff(ctx, e, resType);
        if (drop) {
          e.action = 'returning';
          e.dropOffTargetId = drop.id;
        }
      }
      continue;
    }

    if (e.action === 'returning') {
      if (e.commandQueue.length && e.gatherTargetId !== undefined) {
        const source = ctx.entities.get(e.gatherTargetId);
        if (!source || source.action === 'dead' || (source.resourceRemaining ?? 0) <= 0) {
          gatherOrIdle(ctx.getDef, e);
          continue;
        }
      }
      if (!e.carryType || e.carryAmount <= 0) {
        assignGatherTarget(ctx.entities, ctx.getDef, e, e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId));
        continue;
      }
      if (!e.villagerRole || e.villagerRole === 'idle') e.villagerRole = carryRoles[e.carryType];
      let drop = e.dropOffTargetId === undefined ? undefined : ctx.entities.get(e.dropOffTargetId);
      if (!drop || drop.action === 'dead' || !drop.isComplete) {
        drop = findNearestDropOff(ctx, e, e.carryType);
        e.dropOffTargetId = drop?.id;
        e.waypoints = [];
      }
      if (!drop) {
        gatherOrIdle(ctx.getDef, e);
        continue;
      }
      if (e.waypoints.length || !isWithinInteractReach(e, def, drop, ctx.getDef(drop))) continue;

      e.facingMilliDeg = atan2MilliDeg(drop.y - e.y, drop.x - e.x);
      const farmId = ctx.carriedFarmIds.get(e.id);
      const farm = farmId === undefined ? undefined : ctx.entities.get(farmId);
      if (e.carryType === 'food' && farm?.ownerId === owner.playerId) {
        owner.resources.gold += ctx.auraBonus(farm, 'farmGoldPerDeposit');
      }
      ctx.carriedFarmIds.delete(e.id);
      owner.resources[e.carryType] += e.carryAmount;
      ctx.onResourceDeposited?.(owner.playerId, e.carryType, e.carryAmount);
      owner.score += e.carryAmount;
      e.carryAmount = 0;
      let next = e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId);
      if (!next || next.action === 'dead' || (next.resourceRemaining ?? 0) <= 0) {
        next = e.commandQueue.length ? undefined : findNearestSimilarResource(ctx, e, drop, e.carryType);
      }
      gatherOrIdle(ctx.getDef, e, next);
    }
  }
}
