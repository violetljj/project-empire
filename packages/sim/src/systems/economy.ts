import {
  MILLI_TILE,
  type EntityDef,
  type EntityId,
  type PlayerId,
  type ResourceType,
  type SimEvent,
  type VillagerRole,
} from '@empire/contracts';
import { atan2MilliDeg, distMilli } from '@empire/math';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';

export interface EconomyContext {
  tick: number;
  entities: Map<EntityId, SimEntity>;
  players: Map<PlayerId, SimPlayerState>;
  nav: NavGrid;
  events: SimEvent[];
  getDef: (entity: SimEntity) => EntityDef;
  onBuildingCompleted: (building: SimEntity) => void;
  onResourceDepleted: (resource: SimEntity) => void;
}

function findNearestDropOff(
  ctx: EconomyContext,
  ownerId: PlayerId,
  x: number,
  y: number,
  resType: ResourceType,
): SimEntity | undefined {
  let best: SimEntity | undefined;
  let bestDist = Number.MAX_SAFE_INTEGER;
  for (const e of ctx.entities.values()) {
    if (e.ownerId !== ownerId || !e.isComplete || e.action === 'dead') continue;
    const def = ctx.getDef(e);
    if (!def.dropOffResources?.includes(resType)) continue;
    const d = distMilli(x, y, e.x, e.y);
    if (d < bestDist || (d === bestDist && best && e.id < best.id)) {
      bestDist = d;
      best = e;
    }
  }
  return best;
}

function findNearestSimilarResource(
  ctx: EconomyContext,
  x: number,
  y: number,
  resType: ResourceType,
  maxDist = 12 * MILLI_TILE,
): SimEntity | undefined {
  let best: SimEntity | undefined;
  let bestDist = maxDist;
  for (const e of ctx.entities.values()) {
    if (e.action === 'dead' || (e.resourceRemaining ?? 0) <= 0) continue;
    const def = ctx.getDef(e);
    if (def.resourceNode?.resourceType !== resType) continue;
    const d = distMilli(x, y, e.x, e.y);
    if (d < bestDist || (d === bestDist && best && e.id < best.id)) {
      bestDist = d;
      best = e;
    }
  }
  return best;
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

function gatherOrIdle(ctx: EconomyContext, e: SimEntity, node?: SimEntity): void {
  e.action = node ? 'gathering' : 'idle';
  e.gatherTargetId = node?.id;
  e.waypoints = [];
  if (node) e.villagerRole = gatherRole(ctx.getDef(node));
  else if (e.carryAmount === 0) e.villagerRole = 'idle';
}

export function stepEconomySystem(ctx: EconomyContext): void {
  const orderedIds = Array.from(ctx.entities.keys()).sort((a, b) => a - b);

  for (const id of orderedIds) {
    const e = ctx.entities.get(id);
    if (!e || e.action === 'dead' || e.garrisonedInId !== undefined) continue;
    const def = ctx.getDef(e);
    if (!def.gatherer) continue;
    const owner = ctx.players.get(e.ownerId);
    if (!owner) continue;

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
      gatherOrIdle(ctx, e);
      continue;
    }

    if (e.action === 'building') {
      const site = e.targetEntityId === undefined ? undefined : ctx.entities.get(e.targetEntityId);
      if (!site || site.action === 'dead' || site.isComplete) {
        e.targetEntityId = undefined;
        gatherOrIdle(ctx, e);
        continue;
      }
      e.villagerRole = 'builder';
      const siteDef = ctx.getDef(site);
      if (e.waypoints.length || !isWithinInteractReach(e, def, site, siteDef)) continue;

      e.facingMilliDeg = atan2MilliDeg(site.y - e.y, site.x - e.x);
      site.constructionWorkDone = Math.min(site.constructionWorkTotal,
        site.constructionWorkDone + def.gatherer.buildPowerPerTick);
      site.hp = Math.max(1, Math.min(site.maxHp,
        Math.floor(site.maxHp * site.constructionWorkDone / Math.max(1, site.constructionWorkTotal))));
      if (site.constructionWorkDone < site.constructionWorkTotal) continue;

      site.isComplete = true;
      site.hp = site.maxHp;
      ctx.onBuildingCompleted(site);
      e.targetEntityId = undefined;
      // Start working the finished farm, or gather a resource accepted by the new camp.
      let next = siteDef.resourceNode?.isFarm ? site : undefined;
      for (const resource of siteDef.dropOffResources ?? []) {
        if (next) break;
        next = findNearestSimilarResource(ctx, site.x, site.y, resource, 9 * MILLI_TILE);
      }
      gatherOrIdle(ctx, e, next);
      continue;
    }

    if (e.action === 'gathering') {
      const node = e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId);
      if (!node || node.action === 'dead' || (node.resourceRemaining ?? 0) <= 0) {
        const alt = e.carryType && findNearestSimilarResource(ctx, e.x, e.y, e.carryType);
        if (!alt && e.carryAmount > 0 && e.carryType) {
          e.action = 'returning';
          e.waypoints = [];
        } else {
          gatherOrIdle(ctx, e, alt);
        }
        continue;
      }

      const nodeDef = ctx.getDef(node);
      const resType = nodeDef.resourceNode?.resourceType;
      if (!resType) {
        gatherOrIdle(ctx, e);
        continue;
      }
      e.villagerRole = gatherRole(nodeDef);
      if (e.carryType && e.carryType !== resType) {
        e.carryAmount = 0;
        e.gatherAccumMilli = 0;
      }
      e.carryType = resType;
      if (e.waypoints.length || !isWithinInteractReach(e, def, node, nodeDef)) continue;

      e.facingMilliDeg = atan2MilliDeg(node.y - e.y, node.x - e.x);
      if (nodeDef.tags.includes('tree') || nodeDef.tags.includes('herdable') || nodeDef.tags.includes('huntable')) {
        node.resourceFelled = true;
      }
      e.gatherAccumMilli += def.gatherer.gatherPerTickMilli[resType] ?? 20;
      if (e.gatherAccumMilli >= MILLI_TILE) {
        const whole = Math.floor(e.gatherAccumMilli / MILLI_TILE);
        e.gatherAccumMilli -= whole * MILLI_TILE;
        const remaining = node.resourceRemaining ?? 0;
        const room = Math.max(0, def.gatherer.carryCapacity - e.carryAmount);
        const taken = Math.min(whole, remaining, room);
        e.carryAmount += taken;
        node.resourceRemaining = remaining - taken;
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
        }
      }

      if (e.carryAmount >= def.gatherer.carryCapacity || (node.resourceRemaining ?? 0) <= 0) {
        const drop = findNearestDropOff(ctx, e.ownerId, e.x, e.y, resType);
        if (drop) {
          e.action = 'returning';
          e.dropOffTargetId = drop.id;
        }
      }
      continue;
    }

    if (e.action === 'returning') {
      if (!e.carryType || e.carryAmount <= 0) {
        gatherOrIdle(ctx, e, e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId));
        continue;
      }
      if (!e.villagerRole || e.villagerRole === 'idle') e.villagerRole = carryRoles[e.carryType];
      let drop = e.dropOffTargetId === undefined ? undefined : ctx.entities.get(e.dropOffTargetId);
      if (!drop || drop.action === 'dead' || !drop.isComplete) {
        drop = findNearestDropOff(ctx, e.ownerId, e.x, e.y, e.carryType);
        e.dropOffTargetId = drop?.id;
        e.waypoints = [];
      }
      if (!drop) {
        gatherOrIdle(ctx, e);
        continue;
      }
      if (e.waypoints.length || !isWithinInteractReach(e, def, drop, ctx.getDef(drop))) continue;

      e.facingMilliDeg = atan2MilliDeg(drop.y - e.y, drop.x - e.x);
      owner.resources[e.carryType] += e.carryAmount;
      owner.score += e.carryAmount;
      e.carryAmount = 0;
      let next = e.gatherTargetId === undefined ? undefined : ctx.entities.get(e.gatherTargetId);
      if (!next || next.action === 'dead' || (next.resourceRemaining ?? 0) <= 0) {
        next = findNearestSimilarResource(ctx, drop.x, drop.y, e.carryType);
      }
      gatherOrIdle(ctx, e, next);
    }
  }
}
