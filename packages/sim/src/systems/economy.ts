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
import { entityFootprint, type SimEntity, type SimPlayerState } from '../types.js';
import { edictEffects } from './abilities-edicts.js';
import type { BuildingAuraBonus } from './building-auras.js';
import { ENDGAME_RULES } from '../endgame-rules.js';
import { creditHarvest } from './war-weariness.js';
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

function foodOrigin(ctx: EconomyContext, worker: SimEntity): SimEntity | undefined {
  const id = ctx.carriedFarmIds.get(worker.id);
  return id === undefined ? undefined : ctx.entities.get(id);
}

function acceptsCargo(ctx: EconomyContext, worker: SimEntity, def: EntityDef, drop: EntityDef, resource: ResourceType): boolean {
  if (!canDeliverResource(def, drop, resource)) return false;
  if (resource !== 'food' || !drop.tags.includes('dock') || def.tags.includes('fishing_boat')) return true;
  const origin = foodOrigin(ctx, worker);
  return !!origin && ctx.getDef(origin).tags.includes('fish');
}

interface DropChoice { drop: SimEntity; def: EntityDef; distance: number }
const dropChoices = new WeakMap<EconomyContext, DropChoice[]>();

function findNearestDropOff(
  ctx: EconomyContext,
  worker: SimEntity,
  resType: ResourceType,
): SimEntity | undefined {
  const workerDef = ctx.getDef(worker);
  let choices = dropChoices.get(ctx);
  if (!choices) dropChoices.set(ctx, choices = []);
  let count = 0;
  for (const e of ctx.entities.roster?.liveDropOffs ?? ctx.entities.values()) {
    if (e.ownerId !== worker.ownerId || !e.isComplete || e.action === 'dead') continue;
    const def = ctx.getDef(e);
    if (!acceptsCargo(ctx, worker, workerDef, def, resType)) continue;
    const choice = choices[count] ??= { drop: e, def, distance: 0 };
    choice.drop = e;
    choice.def = def;
    choice.distance = distMilli(worker.x, worker.y, e.x, e.y);
    count++;
  }
  // Preserve the integer-distance tie break while avoiding A* for farther depots.
  choices.length = count;
  choices.sort((a, b) => a.distance - b.distance || a.drop.id - b.drop.id);
  const profile = { mask: workerDef.footprint.passabilityMask, team: ctx.players.get(worker.ownerId)?.team,
    radius: workerDef.footprint.radiusMilli ?? 300 };
  for (const { drop, def } of choices) {
    if (isWithinInteractReach(worker, workerDef, drop, def) ||
        buildingAttackPath(ctx.nav, worker, drop, entityFootprint(drop, def), profile).length) return drop;
  }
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
  counts: ReadonlyMap<EntityId, number> | undefined, worker: SimEntity, origin: Vec2i, type: ResourceType,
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
        (entities.roster?.gatherAssignments.countAt(node.id, worker.id) ?? counts?.get(node.id) ?? 0) >= res.maxGatherers) continue;
    bestSq = d2;
    best = node;
  }
  return best;
}

function findNearestSimilarResource(ctx: EconomyContext, worker: SimEntity, origin: Vec2i, type: ResourceType,
  radius = 12 * MILLI_TILE): SimEntity | undefined {
  const counts = ctx.entities.roster ? undefined : countGatherers(ctx.entities.values(), worker.id);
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

  const { tilesX, tilesY } = entityFootprint(target, targetDef);
  dx = Math.max(0, dx - tilesX * MILLI_TILE / 2);
  dy = Math.max(0, dy - tilesY * MILLI_TILE / 2);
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
      const counts = entities.roster ? undefined : countGatherers(entities.values(), worker.id);
      if ((entities.roster?.gatherAssignments.countAt(requested.id, worker.id) ?? counts?.get(requested.id) ?? 0) < resource.maxGatherers) target = requested;
      else if (resource.isFarm) {
        target = nearestResource(entities, getDef, counts, worker, requested, resource.resourceType, 8 * MILLI_TILE, true);
      }
    }
  }
  if (target && target.id !== worker.gatherTargetId) {
    const previous = worker.gatherTargetId === undefined ? undefined : entities.get(worker.gatherTargetId);
    // With a load and an interrupted order, the fractional work can belong to a
    // different node than the cargo. After an actual deposit, its type is known.
    const previousType = previous ? getDef(previous).resourceNode?.resourceType
      : worker.carryAmount === 0 ? worker.carryType : undefined;
    if (getDef(target).resourceNode?.resourceType !== previousType) worker.gatherAccumMilli = 0;
  }
  gatherOrIdle(getDef, worker, target);
}

// Distribute fractional gathering-rate modifiers across simulation ticks.
function workThisTick(numerator: number, denominator: number, tick: number): number {
  const whole = Math.floor(numerator / denominator);
  const remainder = numerator % denominator;
  if (!remainder) return whole;
  // Center the residue so even four stacked percent modifiers stay within exact integer precision.
  const phase = (tick + Math.floor(denominator / 2)) % denominator - Math.floor(denominator / 2);
  if ((Math.abs(phase) + 1) * remainder > Number.MAX_SAFE_INTEGER) {
    const unit = BigInt(denominator), residue = BigInt(remainder);
    return whole + Number(BigInt(tick % denominator) * residue % unit + residue >= unit);
  }
  return whole + Math.floor((phase + 1) * remainder / denominator) - Math.floor(phase * remainder / denominator);
}

function foodSourcePercent(def: EntityDef): number {
  return def.resourceNode?.isFarm ? 90 : def.tags.includes('huntable') ? 125
    : def.tags.includes('herdable') ? 105 : def.tags.includes('berries') ? 95 : 100;
}

function depositLoad(ctx: EconomyContext, worker: SimEntity, owner: SimPlayerState, resource: ResourceType): void {
  const farm = foodOrigin(ctx, worker);
  if (resource === 'food' && farm?.ownerId === owner.playerId && ctx.getDef(farm).resourceNode?.isFarm) {
    creditHarvest(ctx.players, owner, 'gold', ctx.auraBonus(farm, 'farmGoldPerDeposit'));
  }
  ctx.carriedFarmIds.delete(worker.id);
  creditHarvest(ctx.players, owner, resource, worker.carryAmount);
  owner.score += worker.carryAmount;
  ctx.onResourceDeposited?.(owner.playerId, resource, worker.carryAmount);
  worker.carryAmount = 0;
}

function startDelivery(ctx: EconomyContext, worker: SimEntity, resource: ResourceType): void {
  const drop = findNearestDropOff(ctx, worker, resource);
  if (!drop) {
    gatherOrIdle(ctx.getDef, worker);
    return;
  }
  worker.action = 'returning';
  worker.dropOffTargetId = drop.id;
  worker.waypoints = [];
}

interface ConstructionCrew {
  site: SimEntity;
  leadId: EntityId;
  leadPowerMilli: number;
  totalPowerMilli: number;
}

function joinConstruction(ctx: EconomyContext, e: SimEntity, def: EntityDef, owner: SimPlayerState,
  crews: Map<EntityId, ConstructionCrew>): void {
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
  const powerMilli = Math.round(power * 1000);
  const crew = crews.get(site.id);
  if (!crew) {
    crews.set(site.id, { site, leadId: e.id, leadPowerMilli: powerMilli, totalPowerMilli: powerMilli });
  } else {
    crew.totalPowerMilli += powerMilli;
    if (e.id < crew.leadId) {
      crew.leadId = e.id;
      crew.leadPowerMilli = powerMilli;
    }
  }
}

function nextCampResource(ctx: EconomyContext, worker: SimEntity, site: SimEntity, accepts: ResourceType[]): SimEntity | undefined {
  const counts = ctx.entities.roster ? undefined : countGatherers(ctx.entities.values(), worker.id);
  let closest: SimEntity | undefined;
  let distance = Infinity;
  for (const type of accepts) {
    const node = nearestResource(ctx.entities, ctx.getDef, counts, worker, site, type, 9 * MILLI_TILE);
    if (!node) continue;
    const d = (node.x - site.x) ** 2 + (node.y - site.y) ** 2;
    if (d < distance || (d === distance && closest && node.id < closest.id)) {
      closest = node;
      distance = d;
    }
  }
  return closest;
}

function advanceConstruction(ctx: EconomyContext, crew: ConstructionCrew, candidates: readonly SimEntity[]): void {
  const { site, totalPowerMilli, leadPowerMilli } = crew;
  const owner = ctx.players.get(site.ownerId)!;
  const buildPct = Math.max(0, 100 + (edictEffects(ctx.registry, owner)?.buildSpeedPct ?? 0) +
    ctx.auraBonus(site, 'buildSpeedPct'));
  // A foundation cannot gather. Its hashed work accumulator stores construction
  // remainder until completion, so joining/leaving a crew never discards a third.
  // Units of work are scaled by 1000 (power), 100 (percent) and 3 (assistants).
  const denominator = 300_000;
  const credit = site.gatherAccumMilli + (totalPowerMilli + 2 * leadPowerMilli) * buildPct;
  const work = Math.floor(credit / denominator);
  site.gatherAccumMilli = credit % denominator;
  site.constructionWorkDone = Math.min(site.constructionWorkTotal, site.constructionWorkDone + work);
  site.hp = Math.max(1, Math.floor(site.maxHp * site.constructionWorkDone / site.constructionWorkTotal));
  if (site.constructionWorkDone < site.constructionWorkTotal) return;
  site.gatherAccumMilli = 0;
  site.isComplete = true;
  ctx.onBuildingCompleted(site);
  const siteDef = ctx.getDef(site);
  for (const builder of candidates) {
    if (builder.action !== 'building' || builder.targetEntityId !== site.id ||
        builder.ownerId !== site.ownerId || builder.garrisonedInId !== undefined) continue;
    const def = ctx.getDef(builder);
    const load = builder.carryType;
    const acceptsLoad = load && builder.carryAmount > 0 && acceptsCargo(ctx, builder, def, siteDef, load);
    const atSite = isWithinInteractReach(builder, def, site, siteDef);
    if (acceptsLoad && atSite) depositLoad(ctx, builder, owner, load);
    let next: SimEntity | undefined;
    if (def.gatherer && !builder.commandQueue.length) {
      if (siteDef.resourceNode?.isFarm) next = site;
      else if (siteDef.dropOffResources) next = nextCampResource(ctx, builder, site, siteDef.dropOffResources);
    }
    assignGatherTarget(ctx.entities, ctx.getDef, builder, next);
    if (acceptsLoad && !atSite && !builder.commandQueue.length) {
      builder.action = 'returning';
      builder.dropOffTargetId = site.id;
    }
  }
}

export function stepEconomySystem(ctx: EconomyContext): void {
  const candidates = ctx.candidates ?? ctx.entities.roster?.liveBuildersAndGatherers ??
    [...ctx.entities.values()].sort((a, b) => a.id - b.id);
  let crews: Map<EntityId, ConstructionCrew> | undefined;
  let buildersBySite: Map<EntityId, SimEntity[]> | undefined;
  for (const e of candidates) {
    if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
    const def = ctx.getDef(e);
    if (!def.gatherer && e.action !== 'building') continue;
    const owner = ctx.players.get(e.ownerId);
    if (!owner) continue;
    if (e.action === 'building') {
      if (e.targetEntityId !== undefined) {
        buildersBySite ??= new Map();
        const builders = buildersBySite.get(e.targetEntityId);
        if (builders) builders.push(e);
        else buildersBySite.set(e.targetEntityId, [e]);
      }
      joinConstruction(ctx, e, def, owner, crews ??= new Map());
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
        const timber = (targetDef.cost?.wood ?? 0) > 0;
        const masonry = (targetDef.cost?.stone ?? 0) > 0;
        if ((!timber || owner.resources.wood > 0) && (!masonry || owner.resources.stone > 0)) {
          e.villagerRole = 'builder';
          if (!isWithinInteractReach(e, def, target, targetDef)) continue;
          e.waypoints.length = 0;
          e.facingMilliDeg = atan2MilliDeg(target.y - e.y, target.x - e.x);
          const damage = target.maxHp - target.hp;
          // Charge only the materials used in the structure, including the final partial bundle.
          const wood = Math.ceil(damage / 25), stone = Math.ceil(damage / 100);
          const remaining = Math.max(0, damage - Math.floor(def.gatherer.buildPowerPerTick * 3 / 2),
            timber ? (wood - owner.resources.wood) * 25 : 0, masonry ? (stone - owner.resources.stone) * 100 : 0);
          if (timber) owner.resources.wood -= wood - Math.ceil(remaining / 25);
          if (masonry) owner.resources.stone -= stone - Math.ceil(remaining / 100);
          target.hp = target.maxHp - remaining;
          if (remaining > 0 && (!timber || owner.resources.wood > 0) && (!masonry || owner.resources.stone > 0)) continue;
        }
      }
      e.targetEntityId = undefined;
      gatherOrIdle(ctx.getDef, e);
      continue;
    }

    if (e.action === 'gathering') {
      const node = e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId);
      if (!node || node.action === 'dead' || (node.resourceRemaining ?? 0) <= 0) {
        if (e.carryType && e.carryAmount > 0) {
          startDelivery(ctx, e, e.carryType);
        } else {
          const type = node ? ctx.getDef(node).resourceNode?.resourceType : e.carryType;
          gatherOrIdle(ctx.getDef, e, type && !e.commandQueue.length ? findNearestSimilarResource(ctx, e, e, type) : undefined);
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
      if (e.carryType === resType && e.carryAmount >= def.gatherer.carryCapacity) {
        startDelivery(ctx, e, resType);
        continue;
      }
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
      const rate = baseRate * sourcePct * localBonus * edictPct;
      e.gatherAccumMilli += (owner.warWeariness ?? 0) > ENDGAME_RULES.gatherPenaltyThreshold
        ? workThisTick(rate * ENDGAME_RULES.wearyGatherPct, 10_000_000_000, ctx.tick)
        : workThisTick(rate, 100_000_000, ctx.tick);
      if (e.gatherAccumMilli >= MILLI_TILE) {
        const whole = Math.floor(e.gatherAccumMilli / MILLI_TILE);
        e.gatherAccumMilli -= whole * MILLI_TILE;
        const remaining = node.resourceRemaining ?? 0;
        // A new order or swing does not replace the old load. The first harvested
        // unit of a different resource does, unless the worker delivered it first.
        if (e.carryType !== resType) {
          ctx.carriedFarmIds.delete(e.id);
          e.carryAmount = 0;
          e.carryType = resType;
        }
        const room = Math.max(0, def.gatherer.carryCapacity - e.carryAmount);
        const taken = Math.min(whole, remaining, room);
        // Farms and shore fish need their origin after the worker changes jobs:
        // farm income depends on the plot, and docks accept a land worker's fish-only load.
        if (taken > 0 && resType === 'food' && !def.tags.includes('fishing_boat')) {
          if (nodeDef.resourceNode?.isFarm || (!e.carryAmount && nodeDef.tags.includes('shore_fish'))) {
            ctx.carriedFarmIds.set(e.id, node.id);
          } else if (!nodeDef.tags.includes('fish')) {
            const origin = foodOrigin(ctx, e);
            if (origin && ctx.getDef(origin).tags.includes('fish')) ctx.carriedFarmIds.delete(e.id);
          }
        }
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
          // The last partial load is a delivery too, including immediately reseeded farms.
          // Queued orders can release their reservation inside the loop.
          const roster = ctx.entities.roster;
          const workers = roster?.isWorkerFrame(candidates) ? roster.gatherAssignments.workersAt(node.id).slice() : candidates;
          for (const worker of workers) {
            if (worker.gatherTargetId !== node.id) continue;
            if (worker.action === 'gathering' && worker.carryType && worker.carryAmount > 0) {
              startDelivery(ctx, worker, worker.carryType);
            }
            if (worker.commandQueue.length) {
              if (worker.action === 'returning') worker.gatherTargetId = undefined;
              else if (worker.action === 'gathering' || worker.action === 'moving') gatherOrIdle(ctx.getDef, worker);
            }
          }
          continue;
        }
      }

      if (e.carryType === resType && e.carryAmount >= def.gatherer.carryCapacity) startDelivery(ctx, e, resType);
      continue;
    }

    if (e.action === 'returning') {
      if (!e.carryType || e.carryAmount <= 0) {
        assignGatherTarget(ctx.entities, ctx.getDef, e, e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId));
        continue;
      }
      if (!e.villagerRole || e.villagerRole === 'idle') e.villagerRole = carryRoles[e.carryType];
      let drop = e.dropOffTargetId === undefined ? undefined : ctx.entities.get(e.dropOffTargetId);
      if (!drop || drop.action === 'dead' || !drop.isComplete || drop.ownerId !== e.ownerId ||
          !acceptsCargo(ctx, e, def, ctx.getDef(drop), e.carryType)) {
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
      depositLoad(ctx, e, owner, e.carryType);
      let next = e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId);
      if (!next || next.action === 'dead' || (next.resourceRemaining ?? 0) <= 0) {
        next = e.commandQueue.length ? undefined : findNearestSimilarResource(ctx, e, drop, e.carryType);
      }
      gatherOrIdle(ctx.getDef, e, next);
    }
  }
  if (crews) for (const crew of crews.values()) advanceConstruction(ctx, crew, buildersBySite!.get(crew.site.id)!);
}
