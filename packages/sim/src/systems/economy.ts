import {
  MILLI_TILE,
  type EntityDef,
  type EntityId,
  type PlayerId,
  type ResourceType,
  type SimEvent,
} from '@empire/contracts';
import { atan2MilliDeg, distMilli } from '@empire/math';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState } from '../types.js';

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

export function computeInteractReach(targetDef: EntityDef): number {
  if (targetDef.footprint.shape === 'grid') {
    const halfSpan = (Math.max(targetDef.footprint.tilesX ?? 1, targetDef.footprint.tilesY ?? 1) * MILLI_TILE) / 2;
    return halfSpan + 1250;
  }
  return (targetDef.footprint.radiusMilli ?? 300) + 1350;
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

    // 1. Building construction
    if (e.action === 'building' && e.targetEntityId !== undefined) {
      const site = ctx.entities.get(e.targetEntityId);
      if (!site || site.action === 'dead' || site.isComplete) {
        e.action = 'idle';
        e.targetEntityId = undefined;
        continue;
      }
      const siteDef = ctx.getDef(site);
      const reach = computeInteractReach(siteDef);
      const dist = distMilli(e.x, e.y, site.x, site.y);
      if (dist > reach) {
        if (e.waypoints.length === 0) {
          e.waypoints = ctx.nav.findPath(
            { x: e.x, y: e.y },
            { x: site.x, y: site.y },
            def.footprint.passabilityMask,
          );
        }
      } else {
        e.waypoints = [];
        e.facingMilliDeg = atan2MilliDeg(site.y - e.y, site.x - e.x);
        site.constructionWorkDone = Math.min(
          site.constructionWorkTotal,
          site.constructionWorkDone + def.gatherer.buildPowerPerTick,
        );
        site.hp = Math.max(
          1,
          Math.min(
            site.maxHp,
            Math.floor((site.maxHp * site.constructionWorkDone) / Math.max(1, site.constructionWorkTotal)),
          ),
        );
        if (site.constructionWorkDone >= site.constructionWorkTotal) {
          site.isComplete = true;
          site.hp = site.maxHp;
          ctx.onBuildingCompleted(site);
          e.targetEntityId = undefined;

          // Classic AoE QoL: auto-work after finishing a farm or resource drop-off camp
          if (siteDef.resourceNode?.isFarm) {
            e.gatherTargetId = site.id;
            e.action = 'gathering';
          } else if (siteDef.dropOffResources && siteDef.dropOffResources.length > 0) {
            let autoNode: SimEntity | undefined;
            for (const rt of siteDef.dropOffResources) {
              autoNode = findNearestSimilarResource(ctx, site.x, site.y, rt, 9 * MILLI_TILE);
              if (autoNode) break;
            }
            if (autoNode) {
              e.gatherTargetId = autoNode.id;
              e.action = 'gathering';
              e.waypoints = ctx.nav.findPath(
                { x: e.x, y: e.y },
                { x: autoNode.x, y: autoNode.y },
                def.footprint.passabilityMask,
              );
            } else {
              e.action = 'idle';
            }
          } else {
            e.action = 'idle';
          }
        }
      }
      continue;
    }

    // 2. Gathering from resource node (trees, mines, berries, animals, or completed farms)
    if (e.action === 'gathering') {
      const node = e.gatherTargetId !== undefined ? ctx.entities.get(e.gatherTargetId) : undefined;
      if (!node || node.action === 'dead' || (node.resourceRemaining ?? 0) <= 0) {
        const nextType = e.carryType;
        const alt = nextType ? findNearestSimilarResource(ctx, e.x, e.y, nextType) : undefined;
        if (alt) {
          e.gatherTargetId = alt.id;
          e.waypoints = ctx.nav.findPath(
            { x: e.x, y: e.y },
            { x: alt.x, y: alt.y },
            def.footprint.passabilityMask,
          );
        } else if (e.carryAmount > 0 && e.carryType) {
          e.action = 'returning';
        } else {
          e.action = 'idle';
          e.gatherTargetId = undefined;
        }
        continue;
      }

      const nodeDef = ctx.getDef(node);
      const resType = nodeDef.resourceNode?.resourceType;
      if (!resType) {
        e.action = 'idle';
        continue;
      }

      if (e.carryType && e.carryType !== resType) {
        e.carryAmount = 0;
        e.gatherAccumMilli = 0;
      }
      e.carryType = resType;

      const reach = computeInteractReach(nodeDef);
      const dist = distMilli(e.x, e.y, node.x, node.y);
      if (dist > reach) {
        if (e.waypoints.length === 0) {
          e.waypoints = ctx.nav.findPath(
            { x: e.x, y: e.y },
            { x: node.x, y: node.y },
            def.footprint.passabilityMask,
          );
        }
      } else {
        e.waypoints = [];
        e.facingMilliDeg = atan2MilliDeg(node.y - e.y, node.x - e.x);
        const rateMilli = def.gatherer.gatherPerTickMilli[resType] ?? 20;
        e.gatherAccumMilli += rateMilli;
        if (e.gatherAccumMilli >= MILLI_TILE) {
          const whole = Math.floor(e.gatherAccumMilli / MILLI_TILE);
          e.gatherAccumMilli -= whole * MILLI_TILE;
          const remaining = node.resourceRemaining ?? 0;
          const room = Math.max(0, def.gatherer.carryCapacity - e.carryAmount);
          const taken = Math.min(whole, remaining, room);
          e.carryAmount += taken;
          node.resourceRemaining = remaining - taken;

          if (node.resourceRemaining <= 0) {
            ctx.onResourceDepleted(node);
          }
        }

        if (e.carryAmount >= def.gatherer.carryCapacity || (node.resourceRemaining ?? 0) <= 0) {
          const drop = findNearestDropOff(ctx, e.ownerId, e.x, e.y, resType);
          if (drop) {
            e.action = 'returning';
            e.dropOffTargetId = drop.id;
            e.waypoints = ctx.nav.findPath(
              { x: e.x, y: e.y },
              { x: drop.x, y: drop.y },
              def.footprint.passabilityMask,
            );
          }
        }
      }
      continue;
    }

    // 3. Returning resources to drop-off building
    if (e.action === 'returning') {
      if (!e.carryType || e.carryAmount <= 0) {
        e.action = e.gatherTargetId !== undefined ? 'gathering' : 'idle';
        continue;
      }
      let drop = e.dropOffTargetId !== undefined ? ctx.entities.get(e.dropOffTargetId) : undefined;
      if (!drop || drop.action === 'dead' || !drop.isComplete) {
        drop = findNearestDropOff(ctx, e.ownerId, e.x, e.y, e.carryType);
        e.dropOffTargetId = drop?.id;
      }
      if (!drop) {
        e.action = 'idle';
        continue;
      }

      const dropDef = ctx.getDef(drop);
      const reach = computeInteractReach(dropDef);
      const dist = distMilli(e.x, e.y, drop.x, drop.y);
      if (dist > reach) {
        if (e.waypoints.length === 0) {
          e.waypoints = ctx.nav.findPath(
            { x: e.x, y: e.y },
            { x: drop.x, y: drop.y },
            def.footprint.passabilityMask,
          );
        }
      } else {
        e.waypoints = [];
        e.facingMilliDeg = atan2MilliDeg(drop.y - e.y, drop.x - e.x);
        owner.resources[e.carryType] += e.carryAmount;
        owner.score += e.carryAmount;
        e.carryAmount = 0;

        const targetRes =
          e.gatherTargetId !== undefined ? ctx.entities.get(e.gatherTargetId) : undefined;
        if (targetRes && targetRes.action !== 'dead' && (targetRes.resourceRemaining ?? 0) > 0) {
          e.action = 'gathering';
          e.waypoints = ctx.nav.findPath(
            { x: e.x, y: e.y },
            { x: targetRes.x, y: targetRes.y },
            def.footprint.passabilityMask,
          );
        } else {
          const alt = findNearestSimilarResource(ctx, drop.x, drop.y, e.carryType);
          if (alt) {
            e.gatherTargetId = alt.id;
            e.action = 'gathering';
            e.waypoints = ctx.nav.findPath(
              { x: e.x, y: e.y },
              { x: alt.x, y: alt.y },
              def.footprint.passabilityMask,
            );
          } else {
            e.action = 'idle';
            e.gatherTargetId = undefined;
          }
        }
      }
    }
  }
}
