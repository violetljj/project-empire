import {
  type ArmorClass,
  type EntityDef,
  type EntityId,
  type PlayerId,
  type SimEvent,
  type WeaponDef,
} from '@empire/contracts';
import { atan2MilliDeg, distMilli, lerpInt, milliToTile } from '@empire/math';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState, SimProjectile } from '../types.js';
import { getStance, isHostile } from './diplomacy.js';

export interface CombatContext {
  tick: number;
  entities: Map<EntityId, SimEntity>;
  players: Map<PlayerId, SimPlayerState>;
  projectiles: SimProjectile[];
  nextProjectileId: () => number;
  nav: NavGrid;
  elevation: readonly number[];
  mapWidth: number;
  events: SimEvent[];
  getDef: (entity: SimEntity) => EntityDef;
  isTileVisible: (playerId: PlayerId, tx: number, ty: number) => boolean;
  onEntityDied: (entity: SimEntity) => void;
}

export function computeArmorClassDamage(
  attackByClass: Readonly<Record<string, number>>,
  armorByClass: Readonly<Record<string, number>>,
  attackerElev: number,
  targetElev: number,
): number {
  let raw = 0;
  for (const [cls, atk] of Object.entries(attackByClass)) {
    const armor = armorByClass[cls as ArmorClass] ?? 0;
    if (atk > armor) raw += atk - armor;
  }
  const base = Math.max(1, raw);
  if (attackerElev > targetElev) return Math.max(1, Math.trunc((base * 125) / 100));
  if (attackerElev < targetElev) return Math.max(1, Math.trunc((base * 75) / 100));
  return base;
}

export function stepCombatSystem(ctx: CombatContext): void {
  const orderedIds = Array.from(ctx.entities.keys()).sort((a, b) => a - b);

  // 1. Advance projectiles
  for (let i = ctx.projectiles.length - 1; i >= 0; i--) {
    const p = ctx.projectiles[i]!;
    p.elapsedTicks++;
    if (p.elapsedTicks >= p.totalTicks) {
      applyProjectileImpact(ctx, p, orderedIds);
      ctx.projectiles.splice(i, 1);
    } else {
      const num = p.elapsedTicks;
      const den = Math.max(1, p.totalTicks);
      p.x = lerpInt(p.startX, p.targetX, num, den);
      p.y = lerpInt(p.startY, p.targetY, num, den);
      const baseZ = lerpInt(p.startZ, p.targetZ, num, den);
      // Parabolic integer arc: 4 * t * (1 - t) * arcHeight
      const arc = Math.trunc((4 * num * (den - num) * p.arcHeightMilli) / (den * den));
      p.z = baseZ + arc;
    }
  }

  // 2. Unit / defensive building combat
  for (const id of orderedIds) {
    const attacker = ctx.entities.get(id);
    if (!attacker) continue;
    const order = attacker.commandQueue[0];
    if (order?.kind === 'attack' && (attacker.action !== 'attacking' || order.targetId !== attacker.targetEntityId)) {
      attacker.commandQueue.shift();
    }
    if (
      attacker.action === 'dead' ||
      !attacker.isComplete ||
      attacker.garrisonedInId !== undefined ||
      attacker.action === 'building' ||
      attacker.action === 'repairing' ||
      attacker.action === 'gathering' ||
      attacker.action === 'returning'
    ) {
      continue;
    }
    const aDef = ctx.getDef(attacker);
    if (!aDef.combat || aDef.combat.weapons.length === 0) continue;
    if (attacker.attackCooldownTicks > 0) attacker.attackCooldownTicks--;

    const owner = ctx.players.get(attacker.ownerId);
    if (!owner) continue;

    const weapon = aDef.combat.weapons[0]!;
    const canChase = Boolean(aDef.locomotion) && attacker.stance !== 'stand_ground';
    let target =
      attacker.targetEntityId !== undefined ? ctx.entities.get(attacker.targetEntityId) : undefined;

    const forceNeutral = attacker.commandQueue[0]?.kind === 'attack';
    if (attacker.targetEntityId !== undefined &&
        (!target || !canTarget(ctx, attacker, target, aDef, owner, weapon, canChase, forceNeutral))) {
      if (forceNeutral) attacker.commandQueue.shift();
      attacker.targetEntityId = undefined;
      target = undefined;
      if (attacker.action === 'idle' || attacker.action === 'attacking') {
        attacker.waypoints = [];
        attacker.action = attacker.attackMoveTarget ? 'moving' : 'idle';
      }
    }

    // Auto-acquire enemy within aggro range if idle or attack-moving
    if (!target && attacker.stance !== 'no_attack' && (attacker.action === 'idle' || attacker.attackMoveTarget)) {
      target = findNearestEnemy(ctx, orderedIds, attacker, aDef, owner, weapon, canChase);
      if (target) attacker.targetEntityId = target.id;
    }

    if (!target) continue;

    const tDef = ctx.getDef(target);
    if (distanceSquared(attacker, target) > strikeRange(weapon, tDef) ** 2) {
      if (canChase && attacker.waypoints.length === 0) {
        attacker.waypoints = ctx.nav.findPath(
          { x: attacker.x, y: attacker.y },
          { x: target.x, y: target.y },
          aDef.footprint.passabilityMask, undefined, owner.team,
        );
      }
      continue;
    }

    // In range: stop moving and strike when off cooldown
    if (aDef.locomotion) attacker.waypoints = [];
    attacker.action = 'attacking';
    attacker.facingMilliDeg = atan2MilliDeg(target.y - attacker.y, target.x - attacker.x);

    if (attacker.attackCooldownTicks > 0) continue;
    attacker.attackCooldownTicks = weapon.reloadTicks;

    const aElev = ctx.elevation[milliToTile(attacker.y) * ctx.mapWidth + milliToTile(attacker.x)] ?? 1;
    const tElev = ctx.elevation[milliToTile(target.y) * ctx.mapWidth + milliToTile(target.x)] ?? 1;

    if (weapon.projectileSpeedMilliPerTick <= 0) {
      const dmg = computeArmorClassDamage(
        weapon.damageByClass,
        tDef.health?.armorByClass ?? {},
        aElev,
        tElev,
      );
      dealDamage(ctx, target, dmg);
    } else {
      const dist = distMilli(attacker.x, attacker.y, target.x, target.y);
      const travelTicks = Math.max(1, Math.ceil(dist / weapon.projectileSpeedMilliPerTick));
      const arrowsPerUnitMilli = Math.round((aDef.garrison?.extraArrowsPerUnit ?? 0) * 1000);
      const shots = weapon.burstCount + Math.trunc(attacker.garrisonedIds.length * arrowsPerUnitMilli / 1000);
      for (let s = 0; s < shots; s++) {
        ctx.projectiles.push({
          id: ctx.nextProjectileId(),
          ownerId: attacker.ownerId,
          sourceEntityId: attacker.id,
          targetEntityId: target.id,
          kind: weapon.splashRadiusMilli > 0 ? 'boulder' : 'arrow',
          x: attacker.x,
          y: attacker.y,
          z: attacker.z + 900,
          startX: attacker.x,
          startY: attacker.y,
          startZ: attacker.z + 900,
          targetX: target.x,
          targetY: target.y,
          targetZ: target.z + 400,
          arcHeightMilli: weapon.projectileArcHeightMilli,
          elapsedTicks: 0,
          totalTicks: travelTicks + s,
          splashRadiusMilli: weapon.splashRadiusMilli,
          friendlyFire: weapon.friendlyFire,
          damageByClass: { ...weapon.damageByClass },
          sourceElevation: aElev,
        });
      }
    }
  }
}

function applyProjectileImpact(ctx: CombatContext, proj: SimProjectile, orderedIds: readonly EntityId[]): void {
  const owner = ctx.players.get(proj.ownerId);
  if (proj.splashRadiusMilli > 0) {
    const radiusSq = proj.splashRadiusMilli ** 2;
    for (const id of orderedIds) {
      const entity = ctx.entities.get(id);
      if (!entity || entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
      // Only a weapon with splash friendly fire can hit an ally incidentally.
      if (owner && (!proj.friendlyFire || id === proj.targetEntityId) &&
          getStance(owner, entity.ownerId) === 'ally') continue;
      const hitDistSq = (entity.x - proj.targetX) ** 2 + (entity.y - proj.targetY) ** 2;
      if (hitDistSq <= radiusSq) {
        const def = ctx.getDef(entity);
        if (!def.health) continue;
        const tElev = ctx.elevation[milliToTile(entity.y) * ctx.mapWidth + milliToTile(entity.x)] ?? 1;
        const dmg = computeArmorClassDamage(
          proj.damageByClass,
          def.health.armorByClass,
          proj.sourceElevation,
          tElev,
        );
        dealDamage(ctx, entity, 4 * hitDistSq > radiusSq ? Math.max(1, Math.trunc(dmg * 60 / 100)) : dmg);
      }
    }
  } else if (proj.targetEntityId !== undefined) {
    const target = ctx.entities.get(proj.targetEntityId);
    if (!target || target.action === 'dead' || target.garrisonedInId !== undefined) return;
    if (owner && getStance(owner, target.ownerId) === 'ally') return;
    const def = ctx.getDef(target);
    if (!def.health) return;
    const tElev = ctx.elevation[milliToTile(target.y) * ctx.mapWidth + milliToTile(target.x)] ?? 1;
    const dmg = computeArmorClassDamage(
      proj.damageByClass,
      def.health.armorByClass,
      proj.sourceElevation,
      tElev,
    );
    dealDamage(ctx, target, dmg);
  }
}

function dealDamage(ctx: CombatContext, target: SimEntity, dmg: number): void {
  target.hp -= dmg;
  if (target.hp <= 0) {
    target.hp = 0;
    ctx.onEntityDied(target);
  }
}

// Squared milli-tile distances on the 256-tile map fit exactly in a JS integer.
function distanceSquared(a: SimEntity, b: SimEntity): number {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

function strikeRange(weapon: WeaponDef, target: EntityDef): number {
  const fp = target.footprint;
  const half = fp.shape === 'grid' ? Math.max(fp.tilesX ?? 1, fp.tilesY ?? 1) * 500 : fp.radiusMilli ?? 300;
  return weapon.maxRangeMilli + half;
}

function canTarget(
  ctx: CombatContext, attacker: SimEntity, target: SimEntity, aDef: EntityDef, owner: SimPlayerState,
  weapon: WeaponDef, canChase: boolean, forceNeutral = false,
): boolean {
  if (target.action === 'dead' || target.garrisonedInId !== undefined) return false;
  const other = ctx.players.get(target.ownerId);
  if (other && !isHostile(owner, other) && !(forceNeutral && getStance(owner, other.playerId) === 'neutral')) return false;
  const targetDef = ctx.getDef(target);
  if (!targetDef.health) return false;
  const d2 = distanceSquared(attacker, target);
  if (d2 < weapon.minRangeMilli ** 2 || (!canChase && d2 > strikeRange(weapon, targetDef) ** 2)) return false;
  // A newly spawned observer already sees its own sight disk between shared fog refreshes.
  const tx = milliToTile(target.x);
  const ty = milliToTile(target.y);
  const sightDistance = (tx - milliToTile(attacker.x)) ** 2 + (ty - milliToTile(attacker.y)) ** 2;
  return (aDef.visionRadiusTiles > 0 && sightDistance <= aDef.visionRadiusTiles ** 2) ||
    ctx.isTileVisible(owner.playerId, tx, ty);
}

function findNearestEnemy(
  ctx: CombatContext, orderedIds: readonly EntityId[], attacker: SimEntity, aDef: EntityDef,
  owner: SimPlayerState, weapon: WeaponDef, canChase: boolean,
): SimEntity | undefined {
  let best: SimEntity | undefined;
  let bestSq = aDef.combat!.aggroRangeMilli ** 2;
  for (const id of orderedIds) {
    const candidate = ctx.entities.get(id);
    if (!candidate || !ctx.players.has(candidate.ownerId)) continue;
    const d2 = distanceSquared(attacker, candidate);
    // IDs ascend, so the first candidate wins ties (including at the aggro limit).
    if (d2 > bestSq || (best && d2 === bestSq)) continue;
    if (!canTarget(ctx, attacker, candidate, aDef, owner, weapon, canChase)) continue;
    bestSq = d2;
    best = candidate;
  }
  return best;
}
