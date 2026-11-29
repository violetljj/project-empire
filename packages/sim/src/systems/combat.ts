import { GAIA_PLAYER_ID, MILLI_TILE, SIM_TPS, type EntityDef, type EntityId, type PlayerId, type SimEvent, type Vec2i, type WeaponDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { atan2MilliDeg, distMilli, lerpInt, milliToTile, type SpatialHashGrid, type StateHasher } from '@empire/math';
import { isTreatyProtected } from '../engine/match-setup.js';
import { buildingStrikeReach, inBuildingStrikeRange } from '../nav/building-approach.js';
import { hullSeparationRadius } from '../nav/clearance.js';
import { planRoute } from '../nav/march.js';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimPlayerState, SimProjectile, TacticalCallout } from '../types.js';
import { abilityEffects, edictEffects } from './abilities-edicts.js';
import { CombatFrame } from './combat-spatial.js';
import { getStance, isHostile } from './diplomacy.js';
import { commanderBonus, prosperityTierDef, tradeCargoValue } from './m10a-depth.js';
import { isInsideGarrison } from './wall-battlements.js';
import { readyToFire } from './siege-deployment.js';
import {
  STAKE_RADIUS, activeStakes, highGroundSight, inStealthRevealRange, revealOnAttack, slowWithStakes, stepStakeTimers, wading,
} from './tactics-m10b.js';

export interface CombatContext {
  candidates?: readonly SimEntity[];
  concealableUnits?: readonly SimEntity[];
  tick: number;
  registry: ContentRegistry;
  entities: Map<EntityId, SimEntity>;
  spatial?: SpatialHashGrid;
  players: Map<PlayerId, SimPlayerState>;
  projectiles: SimProjectile[];
  nextProjectileId: () => number;
  nav: NavGrid;
  elevation: readonly number[];
  mapWidth: number;
  events: SimEvent[] & { reportAttack(tick: number, target: SimEntity): void };
  tacticalCallout?: TacticalCallout;
  noteShelterHit?: (target: SimEntity, tick: number) => void;
  getDef: (entity: SimEntity) => EntityDef;
  isTileVisible: (playerId: PlayerId, tx: number, ty: number) => boolean;
  isStealthVisible?: (playerId: PlayerId, entity: SimEntity) => boolean;
  createStealthQuery?: () => (playerId: PlayerId, entity: SimEntity) => boolean;
  treatyRemainingTicks?: number;
  influenceBonusPct: (entity: SimEntity) => number;
  unitAttackBonusPct: (entity: SimEntity) => number;
  hasBallistics: (owner: SimPlayerState) => boolean;
  previousVelocity: (id: EntityId) => Readonly<{ vx: number; vy: number }> | undefined;
  chargeBonusPct: (player: SimPlayerState) => number;
  onKill: (ownerId: PlayerId, victim: SimEntity, frame?: CombatFrame) => void;
  onEntityDied: (entity: SimEntity) => void;
}

export function computeArmorClassDamage(
  attackByClass: Readonly<Record<string, number>>,
  armorByClass: Readonly<Record<string, number>>,
  attackerElev: number,
  targetElev: number,
  _targetDef?: EntityDef,
): number {
  return armorClassDamage(attackByClass, armorByClass, attackerElev, targetElev, 0, 0, 0).amount;
}

function armorClassDamage(attackByClass: Readonly<Record<string, number>>, armorByClass: Readonly<Record<string, number>>,
  attackerElev: number, targetElev: number, meleeArmor: number, pierceArmor: number, crewDamage: number) {
  let raw = 0, bonus = 0;
  for (const cls in attackByClass) {
    if (!Object.hasOwn(attackByClass, cls)) continue;
    // Zero marks membership in a bonus class. An absent class never takes that bonus.
    const armor = armorByClass[cls];
    const specialized = cls !== 'melee' && cls !== 'pierce' && cls !== 'fire';
    if (armor === undefined && specialized) continue;
    const extraArmor = cls === 'melee' ? meleeArmor : cls === 'pierce' ? pierceArmor : 0;
    const atk = attackByClass[cls]! + (cls === 'building' ? crewDamage : 0);
    const channel = Math.max(0, atk - ((armor ?? 0) + extraArmor));
    raw += channel;
    if (specialized) bonus += channel;
  }
  if (crewDamage && attackByClass.building === undefined && armorByClass.building !== undefined) {
    const crew = Math.max(0, crewDamage - armorByClass.building);
    raw += crew;
    bonus += crew;
  }
  const base = Math.max(1, raw);
  const amount = attackerElev === targetElev ? base : Math.max(1, Math.trunc(base * (attackerElev > targetElev ? 125 : 75) / 100));
  return { amount, bonus };
}

const unarmored = {};
function damageAtTarget(ctx: CombatContext, target: SimEntity, def: EntityDef,
  attack: Readonly<Record<string, number>>, sourceElevation: number, crewDamage = 0) {
  const armor = def.health?.armorByClass ?? unarmored;
  let melee = 0, pierce = 0;
  if (def.kind === 'unit') {
    const edictArmor = edictEffects(ctx.registry, ctx.players.get(target.ownerId))?.armorAdd ?? 0;
    const ability = abilityEffects(ctx.registry, target);
    const tacticalArmor = Number(target.tacticalFormation === 'box') - Number(wading(ctx.nav, target, def));
    melee = edictArmor + (ability?.meleeArmorAdd ?? 0) + tacticalArmor;
    pierce = edictArmor + (ability?.pierceArmorAdd ?? 0) + tacticalArmor + (target.mountedOnWallId !== undefined ? 3 : 0);
  }
  return armorClassDamage(attack, armor, sourceElevation, combatElevation(ctx, target), melee, pierce, crewDamage);
}

function projectileKind(weapon: WeaponDef, attacker: EntityDef): SimProjectile['kind'] {
  if (attacker.tags.includes('naval') && (weapon.damageByClass.fire ?? 0) > 0) return 'fire_stream';
  if (weapon.id.includes('cannonball') || attacker.tags.includes('gunpowder')) return 'cannonball';
  if (weapon.id.includes('bolt') || attacker.tags.includes('anti_siege')) return 'bolt';
  return weapon.splashRadiusMilli > 0 ? 'boulder' : 'arrow';
}

export function stepCombatSystem(ctx: CombatContext): void {
  const frame = CombatFrame.forTick(ctx, updateMomentum);
  stepStakeTimers(ctx.nav);
  const stakes = activeStakes(ctx.nav);
  if (stakes?.size) stepStakes(ctx, frame, stakes);

  // 1. Advance projectiles
  for (let i = ctx.projectiles.length - 1; i >= 0; i--) {
    const p = ctx.projectiles[i]!;
    p.elapsedTicks++;
    if (p.elapsedTicks >= p.totalTicks) {
      applyProjectileImpact(ctx, p, frame);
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
  for (let actorIndex = 0; actorIndex < frame.actors.length; actorIndex++) {
    const attacker = frame.actors[actorIndex]!;
    const aDef = frame.actorDefs[actorIndex]!;
    const regen = aDef.health?.regenPerMinute;
    if (regen && attacker.hp > 0 && attacker.hp < attacker.maxHp && attacker.isComplete && attacker.garrisonedInId === undefined) {
      const minute = 60 * SIM_TPS, phase = ctx.tick % minute;
      const heal = Math.trunc((phase + 1) * regen / minute) - Math.trunc(phase * regen / minute);
      attacker.hp = Math.min(attacker.maxHp, attacker.hp + heal);
    }
    if (attacker.explicitAttackTargetId !== undefined && (attacker.action !== 'attacking' ||
        attacker.targetEntityId !== attacker.explicitAttackTargetId)) {
      attacker.explicitAttackTargetId = undefined;
    }
    if (
      attacker.action === 'dead' ||
      !attacker.isComplete ||
      isInsideGarrison(attacker) ||
      attacker.action === 'building' ||
      attacker.action === 'repairing' ||
      attacker.action === 'gathering' ||
      attacker.action === 'returning'
    ) {
      continue;
    }
    if (attacker.turretUpgrade && attacker.stance !== 'no_attack') stepTurret(ctx, frame, attacker, aDef);
    if (!aDef.combat || aDef.combat.weapons.length === 0) continue;
    if (attacker.attackCooldownTicks > 0) attacker.attackCooldownTicks--;
    // A wounded unit completing a plain march gets a short window to take
    // the player's next order before its idle stance pulls it back into melee.
    if (attacker.ownerId >= 0 && aDef.locomotion && attacker.hp * 3 <= attacker.maxHp &&
        attacker.action === 'moving' && attacker.waypoints.length && !attacker.attackMoveTarget &&
        attacker.targetEntityId === undefined) {
      disengagingUntil.set(attacker, ctx.tick + SIM_TPS);
    }
    const withdrawingUntil = disengagingUntil.get(attacker);
    if (withdrawingUntil !== undefined && (ctx.tick >= withdrawingUntil || attacker.attackMoveTarget ||
        attacker.action === 'attacking' || attacker.hp * 3 > attacker.maxHp)) disengagingUntil.delete(attacker);

    const owner = ctx.players.get(attacker.ownerId);
    if (!owner) {
      if (attacker.wildlifeEnraged && attacker.hp > 0) {
        const prey = attacker.targetEntityId === undefined ? undefined : ctx.entities.get(attacker.targetEntityId);
        const weapon = aDef.combat.weapons[0]!;
        if (prey && prey.hp > 0 && prey.garrisonedInId === undefined && !attacker.attackCooldownTicks &&
            (!attacker.wildlifeHome || distanceSquared(prey, attacker.wildlifeHome) <= aDef.wildlifeBehavior!.leashRadiusMilli ** 2) &&
            inStrikeRange(ctx, attacker, aDef, prey, ctx.getDef(prey), weapon)) {
          const elev = ctx.elevation[milliToTile(attacker.y) * ctx.mapWidth + milliToTile(attacker.x)] ?? 1;
          attacker.attackCooldownTicks = weapon.reloadTicks;
          recentCombat.set(attacker, ctx.tick);
          dealDamage(ctx, frame, prey, damageAtTarget(ctx, prey, ctx.getDef(prey), weapon.damageByClass, elev).amount, attacker, attacker.ownerId);
        }
      }
      continue;
    }

    if (attacker.action !== 'attacking' || attacker.targetEntityId !== undefined) attacker.attackGroundTarget = undefined;
    const ground = attacker.attackGroundTarget;
    const weapon = ground ? aDef.combat.weapons.find(w => w.splashRadiusMilli > 0 && w.projectileSpeedMilliPerTick > 0) : aDef.combat.weapons[0];
    if (!weapon) continue;
    const canChase = Boolean(aDef.locomotion) && attacker.stance !== 'stand_ground' && attacker.mountedOnWallId === undefined;
    let target =
      attacker.targetEntityId !== undefined ? ctx.entities.get(attacker.targetEntityId) : undefined;

    const forceNeutral = target !== undefined && attacker.explicitAttackTargetId === target.id;
    if (attacker.targetEntityId !== undefined &&
        (!target || !canTarget(ctx, frame, attacker, target, aDef, owner, weapon, canChase, forceNeutral))) {
      attacker.explicitAttackTargetId = undefined;
      attacker.targetEntityId = undefined;
      target = undefined;
      if (attacker.action === 'idle' || attacker.action === 'attacking') {
        attacker.waypoints = [];
        attacker.action = attacker.gatherTargetId !== undefined ? 'gathering' : attacker.attackMoveTarget ? 'moving' : 'idle';
      }
    }

    // Auto-acquire enemy within aggro range if idle or attack-moving
    if (!ground && !target && attacker.stance !== 'no_attack' &&
        ((attacker.action === 'idle' && !attacker.commandQueue.length && !disengagingUntil.has(attacker)) || attacker.attackMoveTarget)) {
      target = findNearestEnemy(ctx, frame, attacker, aDef, owner, weapon, canChase);
      if (target) attacker.targetEntityId = target.id;
    }

    const aim = ground ?? target;
    if (!aim) continue;
    const rangeSq = distanceSquared(attacker, aim);
    if (ground && (rangeSq > (weapon.maxRangeMilli + rangedHighGround(ctx, attacker, ground, weapon)) ** 2 ||
        rangeSq < weapon.minRangeMilli ** 2)) {
      if (aDef.locomotion && !attacker.waypoints.length) approachGround(ctx, attacker, aDef, owner, ground, weapon);
      continue;
    }
    const targetDef = target && ctx.getDef(target);
    if (target && targetDef && !inStrikeRange(ctx, attacker, aDef, target, targetDef, weapon)) {
      // Movement routes grid attacks to exposed faces; never seed that chase with a centre waypoint.
      if (canChase && attacker.waypoints.length === 0 && targetDef.footprint.shape !== 'grid') {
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
    attacker.facingMilliDeg = atan2MilliDeg(aim.y - attacker.y, aim.x - attacker.x);

    if (weapon.requiresUnpacked && !readyToFire(attacker, ctx.tick)) continue;
    if (attacker.attackCooldownTicks > 0) continue;
    const cooldownPct = aDef.kind === 'unit' ? ctx.influenceBonusPct(attacker) + commanderBonus(ctx, attacker, owner, frame.commanders) +
      (edictEffects(ctx.registry, owner)?.attackCooldownPct ?? 0) +
      (abilityEffects(ctx.registry, attacker)?.attackCooldownPct ?? 0) : 0;
    attacker.attackCooldownTicks = Math.max(1, Math.round(weapon.reloadTicks * (100 - cooldownPct) / 100));
    recentCombat.set(attacker, ctx.tick);
    const ambush = revealOnAttack(attacker, aDef, ctx.tick, frame.forest !== undefined);
    if (ambush) ctx.tacticalCallout?.(ctx.tick, 'ambush', attacker.x, attacker.y);
    const flank = attacker.tacticalFormation === 'flank';

    const aElev = combatElevation(ctx, attacker);
    const buff = aDef.kind === 'unit' && owner.civAttackBuffTicks ? owner.civAttackBuffPct ?? 0 : 0;
    const aura = aDef.kind === 'unit' && aDef.tags.includes('military') ? ctx.unitAttackBonusPct(attacker) : 0;
    const townBonus = aDef.tags.includes('town_center') ? prosperityTierDef(ctx, owner)?.tcAttackBonusPct ?? 0 : 0;
    const rank = attacker.veteranRank ?? 0;
    const damage = attackDamage(weapon.damageByClass, Math.min(rank, 2), buff + aura + townBonus + (rank === 3 ? 15 : 0));
    const chargeBonus = attacker.chargeReady
      ? Math.max(1, Math.trunc((damage.melee ?? damage.pierce ?? 0) * (40 + ctx.chargeBonusPct(owner)) / 100)) : 0;
    if (chargeBonus) {
      attacker.chargeReady = false;
      attacker.chargeDistMilli = 0;
    }

    if (weapon.projectileSpeedMilliPerTick <= 0) {
      if (!target) continue;
      if (weapon.selfDestructOnHit) {
        // Select the whole blast before deaths can eject a building's garrison.
        const victims = frame.blastVictims;
        victims.length = 0;
        if (weapon.splashRadiusMilli > 0) {
          for (const id of frame.queryIds(target.x, target.y, weapon.splashRadiusMilli)) {
            const victim = ctx.entities.get(id)!;
            if (victim.action === 'dead' || getStance(owner, victim.ownerId) === 'ally' ||
                distanceSquared(victim, target) > weapon.splashRadiusMilli ** 2) continue;
            const kind = ctx.getDef(victim).kind;
            if (kind === 'unit' || kind === 'building') victims.push(victim);
          }
        } else victims.push(target);
        for (const victim of victims) {
          const dmg = damageAtTarget(ctx, victim, ctx.getDef(victim), damage, aElev);
          dealDamage(ctx, frame, victim, impactModifier(dmg.amount, victim, weapon.splashRadiusMilli, ambush), attacker, owner.playerId, dmg.bonus);
        }
        attacker.hp = 0;
        frame.died(attacker);
        continue;
      }
      const tDef = targetDef!;
      const angle = incomingAngle(target, attacker);
      const braced = chargeBonus > 0 && target.bracing && angle < 60_000;
      const crew = tDef.kind === 'building' && aDef.locomotion && aDef.garrison && aDef.tags.includes('siege')
        ? attacker.garrisonedIds.length : 0;
      const dmg = damageAtTarget(ctx, target, tDef, damage, aElev, crew * 20);
      dealDamage(ctx, frame, target,
        impactModifier(flankingDamage(ctx, dmg.amount, target, tDef, angle, attacker.id, flank) + (braced ? 0 : chargeBonus), target, 0, ambush),
        attacker, attacker.ownerId, dmg.bonus, chargeBonus && !braced ? 'charge' : undefined);
      if (braced) dealDamage(ctx, frame, attacker, 12, target, target.ownerId, 0, 'brace');
    } else {
      const arrowsPerUnitMilli = Math.round((aDef.garrison?.extraArrowsPerUnit ?? 0) * 1000);
      const shots = weapon.burstCount + Math.trunc(attacker.garrisonedIds.length * arrowsPerUnitMilli / 1000);
      launchProjectiles(ctx, attacker, aim, target, weapon, projectileKind(weapon, aDef), damage, aElev, shots, chargeBonus, ambush, flank);
    }
  }
}

function launchProjectiles(ctx: CombatContext, attacker: SimEntity, aim: Vec2i, target: SimEntity | undefined,
  weapon: WeaponDef, kind: SimProjectile['kind'], damage: Readonly<Record<string, number>>, sourceElevation: number,
  shots: number, chargeBonus = 0, ambush = false, flank = false): void {
  const dist = distMilli(attacker.x, attacker.y, aim.x, aim.y);
  const travelTicks = Math.max(1, Math.ceil(dist / weapon.projectileSpeedMilliPerTick));
  const owner = ctx.players.get(attacker.ownerId);
  const velocity = target && !weapon.splashRadiusMilli && (weapon.usesBallistics || (owner && ctx.hasBallistics(owner)))
    ? ctx.previousVelocity(target.id) : undefined;
  for (let i = 0; i < shots; i++) {
    const totalTicks = travelTicks + i;
    const targetX = velocity ? Math.max(0, Math.min(ctx.nav.width * MILLI_TILE - 1, aim.x + velocity.vx * totalTicks)) : aim.x;
    const targetY = velocity ? Math.max(0, Math.min(ctx.nav.height * MILLI_TILE - 1, aim.y + velocity.vy * totalTicks)) : aim.y;
    const shot: CombatProjectile = {
      id: ctx.nextProjectileId(), ownerId: attacker.ownerId, sourceEntityId: attacker.id, targetEntityId: target?.id, kind,
      x: attacker.x, y: attacker.y, z: attacker.z + 900, startX: attacker.x, startY: attacker.y, startZ: attacker.z + 900,
      targetX, targetY, targetZ: target ? target.z + 400 : elevationAt(ctx, aim) * 750,
      arcHeightMilli: weapon.projectileArcHeightMilli, elapsedTicks: 0, totalTicks,
      splashRadiusMilli: weapon.splashRadiusMilli, friendlyFire: weapon.friendlyFire, damageByClass: { ...damage }, sourceElevation,
      chargeBonus: i === 0 ? chargeBonus : 0,
    };
    if (ambush && i === 0) shot.ambush = true;
    if (flank) shot.flankBonus = true;
    ctx.projectiles.push(shot);
  }
}

function stepStakes(ctx: CombatContext, frame: CombatFrame, stakes: ReadonlySet<SimEntity>): void {
  if (ctx.treatyRemainingTicks) return;
  for (const stake of stakes) {
    const owner = ctx.players.get(stake.ownerId);
    if (!owner || stake.hp <= 0 || stake.action === 'dead') continue;
    for (const id of frame.queryIds(stake.x, stake.y, STAKE_RADIUS)) {
      const rider = ctx.entities.get(id)!;
      if (rider.hp <= 0 || rider.action === 'dead' || rider.garrisonedInId !== undefined ||
          rider.stakeCooldownTicks || distanceSquared(stake, rider) > STAKE_RADIUS ** 2) continue;
      const player = ctx.players.get(rider.ownerId);
      if (!player || !isHostile(owner, player)) continue;
      const def = ctx.getDef(rider);
      if (def.kind !== 'unit' || (!def.tags.includes('cavalry') && !def.tags.includes('camel'))) continue;
      const charging = rider.chargeReady === true;
      if (charging) {
        rider.chargeReady = false;
        rider.chargeDistMilli = 0;
      }
      slowWithStakes(ctx.nav, rider);
      dealDamage(ctx, frame, rider, charging ? 38 : 18, stake, stake.ownerId, 0, 'stakes');
      stake.hp = Math.max(0, stake.hp - 45);
      if (!stake.hp) {
        frame.died(stake);
        break;
      }
    }
  }
}

function stepTurret(ctx: CombatContext, frame: CombatFrame, building: SimEntity, def: EntityDef): void {
  if (building.turretCooldownTicks) {
    building.turretCooldownTicks--;
    if (building.turretCooldownTicks > 0) return;
  }
  const owner = ctx.players.get(building.ownerId);
  const id = building.turretUpgrade!;
  const upgrade = ctx.registry.turretUpgrades.get(id);
  if (!owner || !upgrade || ctx.treatyRemainingTicks) return;
  const weapon = upgrade.weapon;
  const target = nearestTurretTarget(ctx, frame, building, def, owner, weapon);
  if (!target) return;
  building.turretCooldownTicks = weapon.reloadTicks;
  const sourceElevation = elevationAt(ctx, building);
  if (weapon.projectileSpeedMilliPerTick > 0) {
    const type = id === 'cannon' ? 'cannonball' : id === 'boiling_oil' ? 'fire_stream' : projectileKind(weapon, def);
    launchProjectiles(ctx, building, target, target, weapon, type, weapon.damageByClass, sourceElevation, weapon.burstCount);
  } else {
    const damage = damageAtTarget(ctx, target, ctx.getDef(target), weapon.damageByClass, sourceElevation);
    dealDamage(ctx, frame, target, damage.amount, building, building.ownerId, damage.bonus);
  }
}

type CombatProjectile = SimProjectile & { chargeBonus?: number };
export function projectileChargeBonus(proj: CombatProjectile): number {
  return proj.chargeBonus ?? 0;
}

function applyProjectileImpact(ctx: CombatContext, proj: CombatProjectile, frame: CombatFrame): void {
  const owner = ctx.players.get(proj.ownerId);
  const source = ctx.entities.get(proj.sourceEntityId);
  if (proj.splashRadiusMilli > 0) {
    const radiusSq = proj.splashRadiusMilli ** 2;
    for (const id of frame.impactCandidates(proj.targetX, proj.targetY, proj.splashRadiusMilli, frame.impactIds)) {
      const entity = ctx.entities.get(id);
      if (!entity || entity.action === 'dead' || isInsideGarrison(entity)) continue;
      // Only a weapon with splash friendly fire can hit an ally incidentally.
      if (owner && (!proj.friendlyFire || id === proj.targetEntityId) &&
          getStance(owner, entity.ownerId) === 'ally') continue;
      const hitDistSq = (entity.x - proj.targetX) ** 2 + (entity.y - proj.targetY) ** 2;
      if (hitDistSq <= radiusSq) {
        const def = ctx.getDef(entity);
        if (!def.health) continue;
        const hit = damageAtTarget(ctx, entity, def, proj.damageByClass, proj.sourceElevation);
        let dmg = hit.amount;
        if (4 * hitDistSq > radiusSq) dmg = Math.max(1, Math.trunc(dmg * 60 / 100));
        if (proj.flankBonus && def.kind === 'unit' && def.locomotion &&
            incomingAngle(entity, { x: proj.startX, y: proj.startY }) >= 60_000) {
          dmg = Math.trunc(dmg * 110 / 100);
        }
        dealDamage(ctx, frame, entity, impactModifier(dmg, entity, proj.splashRadiusMilli, proj.ambush), source, proj.ownerId, hit.bonus);
      }
    }
  } else if (proj.targetEntityId !== undefined) {
    const target = ctx.entities.get(proj.targetEntityId);
    if (!target || target.action === 'dead' || isInsideGarrison(target)) return;
    if (owner && getStance(owner, target.ownerId) === 'ally') return;
    const def = ctx.getDef(target);
    if (!def.health) return;
    if (def.locomotion && (target.x - proj.targetX) ** 2 + (target.y - proj.targetY) ** 2 >
        ((def.footprint.radiusMilli ?? 300) + 650) ** 2) return;
    const dmg = damageAtTarget(ctx, target, def, proj.damageByClass, proj.sourceElevation);
    const angle = incomingAngle(target, { x: proj.startX, y: proj.startY });
    dealDamage(ctx, frame, target,
      impactModifier(flankingDamage(ctx, dmg.amount, target, def, angle, proj.sourceEntityId, proj.flankBonus) +
        projectileChargeBonus(proj), target, 0, proj.ambush),
      source, proj.ownerId, dmg.bonus, projectileChargeBonus(proj) ? 'charge' : undefined);
  }
}

export function veteranHitPoints(hp: number, ranks: number): number {
  for (let rank = 0; rank < ranks; rank++) hp = Math.trunc(hp * 115 / 100);
  return hp;
}

const lastVisibleAttacks = new WeakMap<SimPlayerState, Map<PlayerId, number>>();
const GRUDGE_TICKS = 180 * SIM_TPS;

export function visibleAttackers(player: SimPlayerState, tick: number): readonly PlayerId[] {
  const observations = lastVisibleAttacks.get(player);
  return observations ? [...observations].filter(([, at]) => tick - at < GRUDGE_TICKS)
    .map(([id]) => id).sort((a, b) => a - b) : [];
}

function rememberVisibleAttack(ctx: CombatContext, frame: CombatFrame, target: SimEntity, source: SimEntity, ownerId: PlayerId): void {
  const defender = ctx.players.get(target.ownerId), attacker = ctx.players.get(ownerId);
  if (!defender || !attacker || defender === attacker || source.ownerId !== ownerId || source.action === 'dead' || isInsideGarrison(source) ||
      getStance(attacker, defender.playerId) === 'ally') return;
  let observations = lastVisibleAttacks.get(defender);
  if ((observations?.get(ownerId) ?? -SIM_TPS) + SIM_TPS > ctx.tick ||
      !ctx.isTileVisible(defender.playerId, milliToTile(source.x), milliToTile(source.y)) ||
      (source.stealthed && !frame.canSeeStealth(defender.playerId, source))) return;
  if (!observations) lastVisibleAttacks.set(defender, observations = new Map());
  observations.set(ownerId, ctx.tick);
}

const lastCounter = new WeakMap<SimEntity, number>();
function dealDamage(ctx: CombatContext, frame: CombatFrame, target: SimEntity, dmg: number,
  source: SimEntity | undefined, ownerId: PlayerId, bonus = 0, callout?: 'charge' | 'brace' | 'stakes'): void {
  if (target.hp <= 0 || dmg <= 0) return;
  if (ctx.treatyRemainingTicks && isTreatyProtected(ctx.players, ctx.treatyRemainingTicks, ownerId, target.ownerId)) return;
  recentCombat.set(target, ctx.tick);
  target.hp -= dmg;
  if (callout) ctx.tacticalCallout?.(ctx.tick, callout, target.x, target.y);
  if (target.ownerId >= 0) {
    ctx.events.reportAttack(ctx.tick, target);
    if (source && ctx.players.size >= 3) rememberVisibleAttack(ctx, frame, target, source, ownerId);
  }
  const def = ctx.getDef(target);
  if (def.gatherer && ctx.players.get(target.ownerId)?.autoShelterVillagers && def.tags.includes('villager')) ctx.noteShelterHit?.(target, ctx.tick);
  if (bonus >= 6 && ctx.tacticalCallout && (def.kind === 'unit' || def.kind === 'building') && target.ownerId >= 0) {
    const owner = ctx.players.get(ownerId), emitter = source ?? target;
    if (owner && getStance(owner, target.ownerId) === 'enemy' && ctx.tick - (lastCounter.get(emitter) ?? -3 * SIM_TPS) >= 3 * SIM_TPS) {
      lastCounter.set(emitter, ctx.tick);
      ctx.events.push({ type: 'tactical_callout', tick: ctx.tick, kind: 'counter', x: target.x, y: target.y, value: bonus });
    }
  }
  const behavior = def.wildlifeBehavior;
  if (target.hp > 0 && target.ownerId === GAIA_PLAYER_ID && behavior && !target.wildlifeReturning && !target.wildlifeEnraged &&
      (behavior.temperament === 'retaliatory' || behavior.temperament === 'aggressive') &&
      source && source.hp > 0 && ctx.players.has(ownerId)) {
    target.wildlifeEnraged = true;
    if (behavior.temperament === 'retaliatory' && (def.combat || target.commandQueue.length)) frame.wildlifeThreats.push(target);
    target.targetEntityId = source.id;
  }
  if (target.hp > 0 && source?.wildlifeEnraged && target.action === 'gathering' &&
      target.stance !== 'no_attack' && def.combat) {
    target.action = 'attacking';
    target.targetEntityId = source.id;
    target.waypoints = [];
  }
  if (target.hp <= 0) {
    target.hp = 0;
    const owner = ctx.players.get(ownerId);
    if (behavior) {
      target.wildlifeEnraged = false;
      target.wildlifeReturning = false;
      target.targetEntityId = undefined;
      target.waypoints.length = 0;
      if (target.ownerId === GAIA_PLAYER_ID && owner) owner.resources.gold += behavior.bountyGold;
      if (def.resourceNode) {
        target.resourceFelled = true;
        target.action = 'idle';
        return;
      }
    }
    const defender = ctx.players.get(target.ownerId);
    if (owner && (target.tradeGoldCarried ?? 0) > 0 && getStance(owner, target.ownerId) !== 'ally' && def.tags.includes('trade')) {
      const cargo = target.tradeCargoResource ?? 'gold';
      const loot = Math.floor(tradeCargoValue(target) / 2);
      owner.resources[cargo] += loot;
      target.tradeGoldCarried = 0;
      if (loot > 0 && defender && isHostile(owner, defender)) {
        const label = { gold: '金', food: '食物', wood: '木材', stone: '石料' }[cargo];
        ctx.events.push({ type: 'civ_bonus_triggered', tick: ctx.tick, playerId: ownerId, title: '截获敌方商队',
          detail: `掠得 ${loot} ${label}` });
      }
    }
    frame.died(target);
    ctx.onKill(ownerId, target, frame);
    if (!source || source.action === 'dead' || source.ownerId !== ownerId || !owner || !defender ||
        !isHostile(owner, defender) || ctx.getDef(source).kind !== 'unit' || ctx.getDef(target).kind !== 'unit') return;
    source.killCount = (source.killCount ?? 0) + 1;
    const rank = source.killCount >= 10 ? 3 : source.killCount >= 5 ? 2 : source.killCount >= 2 ? 1 : 0;
    const gained = rank - (source.veteranRank ?? 0);
    if (gained > 0) {
      source.veteranRank = rank;
      if (rank === 3) frame.promoted(source);
      source.maxHp = veteranHitPoints(source.maxHp, gained);
      source.hp = veteranHitPoints(source.hp, gained);
    }
  }
}

// Squared milli-tile distances on the 256-tile map fit exactly in a JS integer.
function distanceSquared(a: Vec2i, b: Vec2i): number {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

type Damage = Readonly<Record<string, number>>;
const attackProfiles = new WeakMap<Damage, { values: Record<string, number>; channel?: string }>();

function attackDamage(damage: Damage, rank: number, buffPct: number): Damage {
  if (!rank && !buffPct) return damage;
  let profile = attackProfiles.get(damage);
  if (!profile) {
    let channel: string | undefined;
    for (const cls in damage) if (channel === undefined || cls < channel) channel = cls;
    if (damage.melee !== undefined) channel = 'melee';
    else if (damage.pierce !== undefined) channel = 'pierce';
    attackProfiles.set(damage, profile = { values: {}, channel });
  }
  // Melee consumes this workspace immediately. Projectiles own their damage at launch.
  for (const cls in damage) {
    const adjusted = damage[cls]! + (cls === profile.channel ? rank : 0);
    profile.values[cls] = buffPct ? Math.round(adjusted * (100 + buffPct) / 100) : adjusted;
  }
  return profile.values;
}

function incomingAngle(target: SimEntity, source: Vec2i): number {
  const bearing = atan2MilliDeg(source.y - target.y, source.x - target.x);
  return Math.abs(((bearing - target.facingMilliDeg + 540_000) % 360_000) - 180_000);
}

function flankingDamage(ctx: CombatContext, base: number, target: SimEntity, def: EntityDef, angle: number,
  sourceId: number | undefined, flankBonus = false): number {
  if (def.kind !== 'unit' || !def.locomotion || angle < 60_000) return base;
  const rear = angle > 135_000;
  let multiplier = rear ? (flankBonus ? 150 : 130) : (flankBonus ? 130 : 115);
  if (target.action === 'attacking' && target.targetEntityId !== undefined && target.targetEntityId !== sourceId) {
    const opponent = ctx.entities.get(target.targetEntityId);
    if (opponent && opponent.hp > 0 && ctx.getDef(opponent).kind === 'unit' &&
        distanceSquared(target, opponent) <= 2200 ** 2 && incomingAngle(target, opponent) < 60_000) {
      multiplier += rear ? 15 : 10;
    }
  }
  return Math.trunc(base * multiplier / 100);
}

function impactModifier(damage: number, target: SimEntity, splashRadius: number, ambush = false): number {
  if (ambush) damage = Math.trunc(damage * 125 / 100);
  if (splashRadius > 0 && target.tacticalFormation === 'staggered') damage = Math.max(1, Math.trunc(damage * 65 / 100));
  return damage;
}

const motion = new WeakMap<SimEntity, { x: number; y: number; still: number }>();
const recentCombat = new WeakMap<SimEntity, number>();
const disengagingUntil = new WeakMap<SimEntity, number>();

export function lastCombatTick(entity: SimEntity): number | undefined {
  return recentCombat.get(entity);
}

export function hashCombatMotion(h: StateHasher, e: SimEntity): void {
  h.writeInt(lastCombatTick(e) ?? -1);
  const withdrawal = disengagingUntil.get(e);
  if (withdrawal !== undefined) { h.writeString('disengage'); h.writeInt(withdrawal); }
  if (e.siegeDeployment) {
    h.writeString(e.siegeDeployment);
    h.writeInt(e.siegeTransitionTick ?? -1);
  }
  const m = motion.get(e);
  if (!m) return;
  h.writeInt(m.x);
  h.writeInt(m.y);
  h.writeInt(m.still);
}

const enum MomentumRole { Cavalry = 1, Pike = 2 }
const momentumRoles = new WeakMap<EntityDef, number>();

function updateMomentum(e: SimEntity, def: EntityDef): void {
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
    e.chargeDistMilli = still > 10 || e.garrisonedInId !== undefined ? 0 : Math.min(2500, accumulated);
    e.chargeReady = e.chargeDistMilli >= 2500;
  }
}

// Try the near side of the firing annulus first, then alternatives around blocked terrain.
const FIRING_DIRECTIONS = [[1000, 0], [707, 707], [707, -707], [0, 1000], [0, -1000], [-707, 707], [-707, -707], [-1000, 0]] as const;

function approachGround(ctx: CombatContext, e: SimEntity, def: EntityDef, owner: SimPlayerState, aim: Vec2i, weapon: WeaponDef): void {
  const distance = distMilli(e.x, e.y, aim.x, aim.y);
  const r = Math.min(weapon.maxRangeMilli, Math.max(weapon.minRangeMilli,
    distance < weapon.minRangeMilli ? weapon.minRangeMilli + 500 : weapon.maxRangeMilli - 500));
  const dx = distance ? Math.trunc((e.x - aim.x) * r / distance) : r;
  const dy = distance ? Math.trunc((e.y - aim.y) * r / distance) : 0;
  const profile = { mask: def.footprint.passabilityMask, team: owner.team, radius: def.footprint.radiusMilli ?? 300 };
  for (const [cos, sin] of FIRING_DIRECTIONS) {
    const x = aim.x + Math.trunc((dx * cos - dy * sin) / 1000);
    const y = aim.y + Math.trunc((dx * sin + dy * cos) / 1000);
    const goal = ctx.nav.resolveGoal({ x, y }, profile.mask, profile.team);
    if (!goal) continue;
    const d2 = distanceSquared(goal, aim);
    if (d2 < weapon.minRangeMilli ** 2 || d2 > weapon.maxRangeMilli ** 2) continue;
    const route = planRoute(ctx.nav, e, goal, profile);
    if (route.length) {
      e.waypoints = route;
      return;
    }
  }
}

function elevationAt(ctx: CombatContext, entity: Vec2i): number {
  return ctx.elevation[milliToTile(entity.y) * ctx.mapWidth + milliToTile(entity.x)] ?? 1;
}

function combatElevation(ctx: CombatContext, entity: SimEntity): number {
  return elevationAt(ctx, entity) + Number(entity.mountedOnWallId !== undefined);
}

function rangedHighGround(ctx: CombatContext, attacker: SimEntity, target: Vec2i, weapon: WeaponDef): number {
  if (weapon.projectileSpeedMilliPerTick <= 0) return 0;
  const hill = elevationAt(ctx, attacker) > elevationAt(ctx, target) ? 1000 : 0;
  return hill + (attacker.mountedOnWallId !== undefined ? 1000 : 0);
}

function distanceFromStructureSq(attacker: Vec2i, footprint: EntityDef['footprint'], target: Vec2i,
                                 targetFootprint?: EntityDef['footprint']): number {
  const grid = targetFootprint?.shape === 'grid';
  const halfX = ((footprint.tilesX ?? 1) + (grid ? targetFootprint.tilesX ?? 1 : 0)) * (MILLI_TILE / 2);
  const halfY = ((footprint.tilesY ?? 1) + (grid ? targetFootprint.tilesY ?? 1 : 0)) * (MILLI_TILE / 2);
  return Math.max(0, Math.abs(attacker.x - target.x) - halfX) ** 2 + Math.max(0, Math.abs(attacker.y - target.y) - halfY) ** 2;
}

function inStrikeRange(ctx: CombatContext, attacker: SimEntity, aDef: EntityDef, target: Vec2i, def: EntityDef, weapon: WeaponDef): boolean {
  const highGround = rangedHighGround(ctx, attacker, target, weapon);
  if (aDef.footprint.shape === 'grid' && weapon.maxRangeMilli <= 4000) {
    const range = weapon.maxRangeMilli + highGround + (def.footprint.shape === 'grid' ? 0 : hullSeparationRadius(def));
    return distanceFromStructureSq(attacker, aDef.footprint, target, def.footprint) <= range ** 2;
  }
  if (def.footprint.shape === 'grid') {
    return inBuildingStrikeRange(attacker, target, def.footprint, weapon, aDef.footprint.radiusMilli ?? 300, highGround);
  }
  const hullExtra = hullSeparationRadius(aDef) - (aDef.footprint.radiusMilli ?? 300);
  return distanceSquared(attacker, target) <= (weapon.maxRangeMilli + highGround + hullExtra + hullSeparationRadius(def)) ** 2;
}

function canTarget(
  ctx: CombatContext, frame: CombatFrame, attacker: SimEntity, target: SimEntity, aDef: EntityDef, owner: SimPlayerState,
  weapon: WeaponDef, canChase: boolean, forceNeutral = false,
): boolean {
  if (target.action === 'dead' || target.hp <= 0 || isInsideGarrison(target)) return false;
  if (target.mountedOnWallId !== undefined && weapon.projectileSpeedMilliPerTick <= 0) return false;
  if (ctx.treatyRemainingTicks && isTreatyProtected(ctx.players, ctx.treatyRemainingTicks, attacker.ownerId, target.ownerId)) return false;
  const other = ctx.players.get(target.ownerId);
  if (other && !isHostile(owner, other) && !(forceNeutral && getStance(owner, other.playerId) === 'neutral')) return false;
  const targetDef = ctx.getDef(target);
  if (!targetDef.health) return false;
  const behavior = targetDef.wildlifeBehavior;
  if (behavior && target.ownerId === GAIA_PLAYER_ID && !forceNeutral && attacker.gatherTargetId !== target.id &&
      !target.wildlifeEnraged && behavior.temperament !== 'aggressive') return false;
  if ((weapon.minRangeMilli > 0 && distanceSquared(attacker, target) < weapon.minRangeMilli ** 2) ||
      (!canChase && !inStrikeRange(ctx, attacker, aDef, target, targetDef, weapon))) return false;
  if (target.stealthed && !inStealthRevealRange(attacker, target) && !frame.canSeeStealth(owner.playerId, target)) return false;
  // A newly spawned observer already sees its own sight disk between shared fog refreshes.
  const tx = milliToTile(target.x);
  const ty = milliToTile(target.y);
  const sightDistance = (tx - milliToTile(attacker.x)) ** 2 + (ty - milliToTile(attacker.y)) ** 2;
  return (aDef.visionRadiusTiles > 0 && sightDistance <= (aDef.visionRadiusTiles +
    highGroundSight(combatElevation(ctx, attacker))) ** 2) ||
    ctx.isTileVisible(owner.playerId, tx, ty);
}

/** Archers at a wall's centre would otherwise always be screened by its lower entity ID. */
function firstAtEqualDistance(candidate: SimEntity, best: SimEntity, weapon: WeaponDef): boolean {
  if (weapon.projectileSpeedMilliPerTick > 0 && !weapon.splashRadiusMilli) {
    const mounted = candidate.mountedOnWallId !== undefined;
    if (mounted !== (best.mountedOnWallId !== undefined)) return mounted;
  }
  return candidate.id < best.id;
}

function findNearestEnemy(
  ctx: CombatContext, frame: CombatFrame, attacker: SimEntity, aDef: EntityDef,
  owner: SimPlayerState, weapon: WeaponDef, canChase: boolean,
): SimEntity | undefined {
  let best: SimEntity | undefined;
  const aggro = Math.max(aDef.combat!.aggroRangeMilli, weapon.maxRangeMilli);
  const radius = aggro + (weapon.projectileSpeedMilliPerTick > 0 ?
    (Number(elevationAt(ctx, attacker) > 0) + Number(attacker.mountedOnWallId !== undefined)) * 1000 : 0);
  const grid = aDef.footprint.shape === 'grid';
  const sourceExtent = grid ? ((aDef.footprint.tilesX ?? 1) + (aDef.footprint.tilesY ?? 1)) * (MILLI_TILE / 2) : 0;
  let bestSq = radius ** 2;
  for (const candidate of frame.nearbyEnemies(owner, attacker.x, attacker.y, radius + sourceExtent)) {
    const d2 = grid ? distanceFromStructureSq(attacker, aDef.footprint, candidate) : distanceSquared(attacker, candidate);
    // Factions and newly ejected occupants may be visited out of entity-ID order.
    if (d2 > bestSq || (d2 === bestSq && best && !firstAtEqualDistance(candidate, best, weapon))) continue;
    if (d2 > aggro ** 2 && d2 > (aggro + rangedHighGround(ctx, attacker, candidate, weapon)) ** 2) continue;
    if (!canTarget(ctx, frame, attacker, candidate, aDef, owner, weapon, canChase)) continue;
    bestSq = d2;
    best = candidate;
  }
  for (const animal of frame.wildlifeThreats) {
    if (animal.hp <= 0) continue;
    const d2 = grid ? distanceFromStructureSq(attacker, aDef.footprint, animal) : distanceSquared(attacker, animal);
    if (d2 > bestSq || (d2 === bestSq && best && animal.id >= best.id)) continue;
    if (d2 > aggro ** 2 && d2 > (aggro + rangedHighGround(ctx, attacker, animal, weapon)) ** 2) continue;
    if (!canTarget(ctx, frame, attacker, animal, aDef, owner, weapon, canChase)) continue;
    best = animal;
    bestSq = d2;
  }
  return best;
}

function nearestTurretTarget(ctx: CombatContext, frame: CombatFrame, building: SimEntity,
  def: EntityDef, owner: SimPlayerState, weapon: WeaponDef): SimEntity | undefined {
  let best: SimEntity | undefined, bestPriority = -1, bestDistance = Infinity;
  const high = weapon.projectileSpeedMilliPerTick > 0 ? 1000 + Number(building.mountedOnWallId !== undefined) * 1000 : 0;
  const radius = def.footprint.radiusMilli ?? 300;
  const reach = Math.max(buildingStrikeReach(weapon, radius, high),
    weapon.maxRangeMilli + high + hullSeparationRadius(def) - radius);
  const sourceExtent = Math.max(def.footprint.tilesX ?? 1, def.footprint.tilesY ?? 1) * (MILLI_TILE / 2);
  const counters: Damage = weapon.damageByClass;
  for (const id of frame.turretCandidates(building.x, building.y, reach + sourceExtent)) {
    const candidate = ctx.entities.get(id)!;
    const defender = ctx.players.get(candidate.ownerId);
    if (!defender || !isHostile(owner, defender) || !canTarget(ctx, frame, building, candidate, def, owner, weapon, false)) continue;
    const targetDef = ctx.getDef(candidate);
    let priority = 0;
    for (const tag in counters) {
      if (tag !== 'melee' && tag !== 'pierce' && tag !== 'fire' && (targetDef.kind === tag || targetDef.tags.includes(tag))) {
        priority = Math.max(priority, counters[tag]!);
      }
    }
    // A bombardment turret counters siege and armed units before spending its shot on an undefended house.
    if (counters.building && targetDef.kind === 'building' && !targetDef.combat && !candidate.turretUpgrade) priority = -1;
    const distance = distanceSquared(building, candidate);
    if (priority < bestPriority || (priority === bestPriority &&
        (distance > bestDistance || (distance === bestDistance && best && candidate.id > best.id)))) continue;
    best = candidate;
    bestPriority = priority;
    bestDistance = distance;
  }
  return best;
}
