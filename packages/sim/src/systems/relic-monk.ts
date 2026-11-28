import { GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type SimEvent, type Vec2i } from '@empire/contracts';
import { SpatialHashGrid, atan2MilliDeg, milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep } from '../nav/clearance.js';
import { planRoute } from '../nav/march.js';
import type { SimEntity } from '../types.js';
import { computeInteractReach } from './economy.js';
import { isHostile } from './diplomacy.js';
import { createStealthQuery, isEntityVisible } from './tactics-m10b.js';

type MonkContext = Pick<SimEngine, 'tick' | 'entities' | 'players' | 'nav' | 'map' | 'fog' | 'registry' |
  'getDefForEntity' | 'spawnEntityAtTile'> & { readonly treatyRemainingTicks?: number };

const HEAL_RANGE = 4 * MILLI_TILE;
const CONVERT_RANGE = 7 * MILLI_TILE;
const distanceSq = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const byId = (a: SimEntity, b: SimEntity): number => a.id - b.id;
const active = (e: SimEntity): boolean => e.action !== 'dead' && e.garrisonedInId === undefined && e.isComplete;
const healer = (def: EntityDef): boolean => def.tags.includes('monk') || def.tags.includes('healer');
const monastery = (def: EntityDef): boolean => def.kind === 'building' && def.tags.includes('religious');
const relicDef = (def: EntityDef): boolean => def.tags.includes('relic');

function patient(ctx: MonkContext, monk: SimEntity, unit: SimEntity): boolean {
  if (unit.id === monk.id || unit.ownerId !== monk.ownerId || !active(unit) || unit.hp >= unit.maxHp) return false;
  const def = ctx.getDefForEntity(unit);
  return def.kind === 'unit' && !!def.health && !def.tags.includes('siege') && !def.tags.includes('ship');
}

function profile(ctx: MonkContext, actor: SimEntity) {
  const footprint = ctx.getDefForEntity(actor).footprint;
  return { mask: footprint.passabilityMask, radius: footprint.radiusMilli ?? 300, team: ctx.players.get(actor.ownerId)?.team };
}

function interactionFace(def: EntityDef, target: SimEntity, from: Vec2i): Vec2i {
  if (target.tileX === undefined || target.tileY === undefined) return target;
  const left = target.tileX * MILLI_TILE;
  const top = target.tileY * MILLI_TILE;
  // End immediately outside the solid rectangle. A separate wall between the
  // actor and this face must block the transfer, even inside interaction range.
  return {
    x: Math.max(left - 1, Math.min(left + (def.footprint.tilesX ?? 1) * MILLI_TILE, from.x)),
    y: Math.max(top - 1, Math.min(top + (def.footprint.tilesY ?? 1) * MILLI_TILE, from.y)),
  };
}

export function canInteract(ctx: MonkContext, actor: SimEntity, target: SimEntity): boolean {
  const def = ctx.getDefForEntity(target);
  if (distanceSq(actor, target) > computeInteractReach(def) ** 2) return false;
  const p = profile(ctx, actor);
  return ctx.nav.canTravel(actor, interactionFace(def, target, actor), p.mask, p.team);
}

/** Find a reachable face even when the near side of a building is walled off. */
export function interactionPath(ctx: MonkContext, actor: SimEntity, target: SimEntity): Vec2i[] {
  const def = ctx.getDefForEntity(target);
  const p = profile(ctx, actor);
  if (target.tileX === undefined || target.tileY === undefined) {
    return planRoute(ctx.nav, actor, { x: target.x, y: target.y }, p);
  }
  const reachSq = computeInteractReach(def) ** 2;
  const left = target.tileX - 1;
  const top = target.tileY - 1;
  const right = target.tileX + (def.footprint.tilesX ?? 1);
  const bottom = target.tileY + (def.footprint.tilesY ?? 1);
  const faces: Vec2i[] = [];
  for (let y = top; y <= bottom; y++) {
    for (let x = left; x <= right; x++) {
      if (x !== left && x !== right && y !== top && y !== bottom) continue;
      if (!ctx.nav.isWalkable(x, y, p.mask, p.team)) continue;
      const face = { x: tileToMilliCenter(x), y: tileToMilliCenter(y) };
      if (distanceSq(face, target) <= reachSq &&
          ctx.nav.canTravel(face, interactionFace(def, target, face), p.mask, p.team)) faces.push(face);
    }
  }
  faces.sort((a, b) => distanceSq(actor, a) - distanceSq(actor, b) || a.y - b.y || a.x - b.x);
  for (const face of faces) {
    const route = planRoute(ctx.nav, actor, face, p);
    if (route.length) return route;
  }
  return [];
}

function finishOrder(monk: SimEntity): void {
  monk.action = 'idle';
  monk.gatherTargetId = undefined;
  monk.dropOffTargetId = undefined;
  monk.targetEntityId = undefined;
  monk.convertTargetId = undefined;
  monk.convertProgressTicks = undefined;
  monk.waypoints = [];
}

function canConvert(ctx: MonkContext, monk: SimEntity, target: SimEntity, frame?: MonkFrame): boolean {
  if (ctx.treatyRemainingTicks || !active(target) || target.hp <= 0) return false;
  const from = ctx.players.get(monk.ownerId);
  const to = ctx.players.get(target.ownerId);
  if (!from || !to || !isHostile(from, to)) return false;
  if (target.stealthed && !(frame ? (frame.visible ??= createStealthQuery(ctx))(from, target) : isEntityVisible(ctx, from, target))) return false;
  const def = ctx.getDefForEntity(target);
  if (def.kind !== 'unit' || def.tags.includes('king') || def.tags.includes('siege') ||
      def.tags.includes('ship') || def.tags.includes('transport')) return false;
  const tx = milliToTile(target.x), ty = milliToTile(target.y);
  const ownSight = ctx.getDefForEntity(monk).visionRadiusTiles;
  return (ownSight > 0 && (tx - milliToTile(monk.x)) ** 2 + (ty - milliToTile(monk.y)) ** 2 <= ownSight ** 2) ||
    ctx.fog.isTileVisibleForPlayer(monk.ownerId, tx, ty);
}

function beginConversion(monk: SimEntity, target: SimEntity): void {
  if (monk.action === 'attacking' && monk.convertTargetId === target.id) return;
  finishOrder(monk);
  monk.action = 'attacking';
  monk.convertTargetId = target.id;
  monk.convertProgressTicks = 0;
}

/** Interpret existing context/target commands without extending the replay protocol. */
export function assignMonkOrder(ctx: MonkContext, monk: SimEntity, target: SimEntity, kind: 'gather' | 'attack_target'): boolean {
  if (!active(monk) || !active(target)) return false;
  const def = ctx.getDefForEntity(monk);
  if (!healer(def)) return false;
  if (monk.carryingRelicId === undefined && patient(ctx, monk, target)) {
    finishOrder(monk);
    monk.targetEntityId = target.id;
    return true;
  }
  if (kind === 'attack_target' && def.tags.includes('monk') && monk.carryingRelicId === undefined &&
      !monk.convertCooldownTicks && canConvert(ctx, monk, target)) {
    beginConversion(monk, target);
    return true;
  }
  if (kind !== 'gather' || !def.tags.includes('monk')) return false;
  const targetDef = ctx.getDefForEntity(target);
  if (monk.carryingRelicId === undefined && target.ownerId === GAIA_PLAYER_ID && relicDef(targetDef)) {
    finishOrder(monk);
    monk.action = 'gathering';
    monk.gatherTargetId = target.id;
    return true;
  }
  if (monk.carryingRelicId !== undefined && target.ownerId === monk.ownerId && monastery(targetDef)) {
    finishOrder(monk);
    monk.action = 'returning';
    monk.dropOffTargetId = target.id;
    return true;
  }
  return false;
}

function deposit(monk: SimEntity, relic: SimEntity, home: SimEntity): void {
  relic.garrisonedInId = home.id;
  home.relicCount = (home.relicCount ?? 0) + 1;
  monk.carryingRelicId = undefined;
  finishOrder(monk);
}

function clearRoute(ctx: MonkContext, monk: SimEntity): boolean {
  let from: Vec2i = monk;
  const p = profile(ctx, monk);
  for (const next of monk.waypoints) {
    if (!clearSweep(ctx.nav, from, next, p)) return false;
    from = next;
  }
  return true;
}

function stepDelivery(ctx: MonkContext, monk: SimEntity, homes: readonly SimEntity[]): void {
  const relic = ctx.entities.get(monk.carryingRelicId!);
  if (!relic) return;
  const previous = monk.dropOffTargetId === undefined ? undefined : ctx.entities.get(monk.dropOffTargetId);
  if (previous && active(previous) && previous.ownerId === monk.ownerId && monastery(ctx.getDefForEntity(previous))) {
    if (canInteract(ctx, monk, previous)) {
      deposit(monk, relic, previous);
      return;
    }
    // A wall can invalidate an already assigned approach, including the last
    // few steps inside the interaction radius. Try another reachable monastery.
    if (monk.waypoints.length && ((ctx.tick + monk.id) % 10 !== 0 || clearRoute(ctx, monk))) return;
  }
  const candidates = homes.filter(h => h.ownerId === monk.ownerId).sort((a, b) =>
    Number(b === previous) - Number(a === previous) || distanceSq(monk, a) - distanceSq(monk, b) || byId(a, b));
  for (const home of candidates) {
    if (canInteract(ctx, monk, home)) {
      deposit(monk, relic, home);
      return;
    }
    const path = interactionPath(ctx, monk, home);
    if (!path.length) continue;
    monk.action = 'returning';
    monk.dropOffTargetId = home.id;
    monk.waypoints = path;
    return;
  }
  // Keep the relic and watch for a newly completed/reachable monastery.
  if (monk.action !== 'idle') finishOrder(monk);
}

class MonkFrame {
  readonly monks: SimEntity[] = [];
  readonly homes: SimEntity[] = [];
  readonly converted = new Set<number>();
  readonly injured = new SpatialHashGrid(HEAL_RANGE);
  readonly ids: number[] = [];
  hasPatients = false;
  visible?: ReturnType<typeof createStealthQuery>;
}
const monkFrames = new WeakMap<MonkContext['entities'], MonkFrame>();

function stepHealing(ctx: MonkContext, monk: SimEntity, frame: MonkFrame, pulse: boolean): void {
  let target = monk.targetEntityId === undefined ? undefined : ctx.entities.get(monk.targetEntityId);
  if (monk.targetEntityId !== undefined && (!target || !patient(ctx, monk, target))) {
    finishOrder(monk);
    target = undefined;
  }
  if (target && distanceSq(monk, target) > HEAL_RANGE ** 2) {
    const destination = monk.waypoints.at(-1);
    if (!destination || (pulse && distanceSq(destination, target) > MILLI_TILE ** 2)) {
      monk.waypoints = planRoute(ctx.nav, monk, { x: target.x, y: target.y }, profile(ctx, monk));
    }
    return;
  }
  if (target && monk.waypoints.length) monk.waypoints = [];
  if (!target && pulse && frame.hasPatients) {
    let best = HEAL_RANGE ** 2 + 1;
    for (const id of frame.injured.queryRadiusInto(monk.x, monk.y, HEAL_RANGE, frame.ids)) {
      const unit = ctx.entities.get(id)!;
      const d = distanceSq(monk, unit);
      if (d < best && patient(ctx, monk, unit)) { best = d; target = unit; }
    }
  }
  if (target && pulse) {
    monk.facingMilliDeg = atan2MilliDeg(target.y - monk.y, target.x - monk.x);
    target.hp = Math.min(target.maxHp, target.hp + 3);
    if (target.hp === target.maxHp && monk.targetEntityId === target.id) finishOrder(monk);
  }
}

function stepConversion(ctx: MonkContext, monk: SimEntity, target: SimEntity, events: SimEvent[],
                        onConverted: (unit: SimEntity) => void): void {
  if (distanceSq(monk, target) > CONVERT_RANGE ** 2) {
    monk.convertProgressTicks = 0;
    const goal = monk.waypoints.at(-1);
    if (!goal || distanceSq(goal, target) > MILLI_TILE ** 2) {
      monk.waypoints = planRoute(ctx.nav, monk, { x: target.x, y: target.y }, profile(ctx, monk));
    }
    return;
  }
  if (monk.waypoints.length) monk.waypoints = [];
  monk.facingMilliDeg = atan2MilliDeg(target.y - monk.y, target.x - monk.x);
  monk.convertProgressTicks = (monk.convertProgressTicks ?? 0) + 1;
  if (monk.convertProgressTicks < 90) return;

  const oldOwnerId = target.ownerId;
  target.ownerId = monk.ownerId;
  finishOrder(target);
  target.commandQueue = [];
  target.attackGroundTarget = undefined;
  target.attackMoveTarget = undefined;
  target.savedJob = undefined;
  target.tradeHomeMarketId = undefined;
  target.tradeRemoteMarketId = undefined;
  target.tradeLeg = undefined;
  target.tradeGoldCarried = undefined;
  onConverted(target);
  events.push({ type: 'unit_converted', tick: ctx.tick, entityId: target.id, defId: target.defId,
    oldOwnerId, newOwnerId: target.ownerId, x: target.x, y: target.y });
  finishOrder(monk);
  monk.convertCooldownTicks = 240;
}

export function stepRelicMonkSystem(ctx: MonkContext, events: SimEvent[], onConverted: (unit: SimEntity) => void): void {
  const roster = ctx.entities.roster;
  const incomePulse = (ctx.tick + 1) % 40 === 0;
  if (!roster.healers.length && (!incomePulse || !roster.monasteries.length)) return;
  const healPulse = (ctx.tick + 1) % 10 === 0;
  let frame = monkFrames.get(ctx.entities);
  if (!frame) monkFrames.set(ctx.entities, frame = new MonkFrame());
  const { monks, homes, converted } = frame;
  monks.length = homes.length = 0;
  converted.clear();
  frame.visible = undefined;
  for (const entity of roster.healers) {
    if (entity.convertCooldownTicks && entity.action !== 'dead') entity.convertCooldownTicks--;
    if (entity.convertTargetId !== undefined && !active(entity)) {
      entity.convertTargetId = undefined;
      entity.convertProgressTicks = undefined;
    }
    if (entity.ownerId !== GAIA_PLAYER_ID && active(entity)) monks.push(entity);
  }
  if (!monks.length && !incomePulse) return;
  for (const home of roster.monasteries) if (home.ownerId !== GAIA_PLAYER_ID && active(home)) homes.push(home);
  // Automatic healing only has a side effect on a pulse. Explicit heal orders
  // still validate and follow the chosen patient on every intervening tick.
  if (healPulse && monks.length) {
    frame.injured.clear();
    frame.hasPatients = false;
    for (const unit of roster.units) {
      if (unit.hp < unit.maxHp && unit.ownerId !== GAIA_PLAYER_ID && active(unit)) {
        frame.injured.insertOrUpdate(unit.id, unit.x, unit.y);
        frame.hasPatients = true;
      }
    }
  }
  const transfer = (unit: SimEntity) => {
    converted.add(unit.id);
    frame.visible = undefined;
    onConverted(unit);
  };
  for (const monk of monks) {
    // Simultaneous chants resolve by monk ID; the new owner acts from the next tick.
    if (converted.has(monk.id)) continue;
    if (monk.convertTargetId !== undefined && monk.action !== 'attacking') {
      // A fresh move, stop or garrison order owns this tick and its new route.
      monk.convertTargetId = undefined;
      monk.convertProgressTicks = undefined;
      continue;
    }
    if (monk.action === 'gathering') {
      const target = monk.gatherTargetId === undefined ? undefined : ctx.entities.get(monk.gatherTargetId);
      if (!target || !active(target) || target.ownerId !== GAIA_PLAYER_ID || !relicDef(ctx.getDefForEntity(target))) {
        finishOrder(monk);
        continue;
      }
      if (!canInteract(ctx, monk, target)) {
        if (!monk.waypoints.length) monk.waypoints = interactionPath(ctx, monk, target);
        continue;
      }
      finishOrder(monk);
      target.garrisonedInId = monk.id;
      frame.visible = undefined;
      monk.carryingRelicId = target.id;
      monk.action = 'returning';
    }
    if (monk.carryingRelicId !== undefined && (monk.action === 'idle' || monk.action === 'returning')) {
      // A waiting carrier retries after construction, without searching a sealed
      // monastery every frame. A fresh pickup or active delivery acts immediately.
      if (monk.action === 'returning' || (ctx.tick + monk.id) % 10 === 0) stepDelivery(ctx, monk, homes);
    }
    if (monk.convertTargetId !== undefined) {
      const target = ctx.entities.get(monk.convertTargetId);
      if (target && !converted.has(target.id) && canConvert(ctx, monk, target, frame)) stepConversion(ctx, monk, target, events, transfer);
      else finishOrder(monk);
      continue;
    }
    if (monk.action === 'idle' && (monk.targetEntityId !== undefined || healPulse)) stepHealing(ctx, monk, frame, healPulse);
  }
  if (incomePulse) {
    for (const home of homes) {
      const owner = ctx.players.get(home.ownerId);
      if (owner && home.relicCount) owner.resources.gold += home.relicCount;
    }
  }
}

function* dropTiles(ctx: MonkContext, origin: SimEntity, mask: number, occupied: Set<number>): Generator<Vec2i> {
  const cx = milliToTile(origin.x);
  const cy = milliToTile(origin.y);
  // Distribute multiple relics over distinct walkable tiles in stable ring order.
  for (let r = 0; r <= Math.max(ctx.nav.width, ctx.nav.height); r++) {
    for (let y = Math.max(0, cy - r); y <= Math.min(ctx.nav.height - 1, cy + r); y++) {
      for (let x = Math.max(0, cx - r); x <= Math.min(ctx.nav.width - 1, cx + r); x++) {
        if (Math.max(Math.abs(cx - x), Math.abs(cy - y)) !== r) continue;
        if (ctx.nav.isWalkable(x, y, mask) && !occupied.has(ctx.nav.index(x, y))) yield { x, y };
      }
    }
  }
}

/** Called after removing the destroyed building's obstacle. Relics retain their original IDs. */
export function dropHeldRelics(ctx: MonkContext, holder: SimEntity): void {
  const count = (holder.relicCount ?? 0) + Number(holder.carryingRelicId !== undefined);
  if (!count) return;
  const relics = ctx.entities.roster.relics.filter(e => e.ownerId === GAIA_PLAYER_ID && e.action !== 'dead');
  const held = relics.filter(e => e.garrisonedInId === holder.id);
  const occupied = new Set(relics.filter(e => e.garrisonedInId === undefined).map(e =>
    ctx.nav.index(milliToTile(e.x), milliToTile(e.y))));
  const def = held[0] ? ctx.getDefForEntity(held[0]) : [...ctx.registry.entities.values()].filter(relicDef)
    .sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0)[0];
  if (!def) return;
  const tiles = dropTiles(ctx, holder, def.footprint.passabilityMask, occupied);
  const shared = ctx.nav.findNearestWalkableTile(milliToTile(holder.x), milliToTile(holder.y),
    def.footprint.passabilityMask, Math.max(ctx.nav.width, ctx.nav.height));
  if (!shared) return;
  for (let i = 0; i < count; i++) {
    const next = tiles.next();
    const tile = next.done ? shared : next.value;
    const relic = held[i];
    if (relic) {
      relic.garrisonedInId = undefined;
      relic.x = tileToMilliCenter(tile.x);
      relic.y = tileToMilliCenter(tile.y);
      relic.z = (ctx.map.elevation[ctx.nav.index(tile.x, tile.y)] ?? 1) * 750;
    } else {
      ctx.spawnEntityAtTile(def.id, GAIA_PLAYER_ID, tile.x, tile.y, true);
    }
  }
  holder.carryingRelicId = undefined;
  holder.relicCount = 0;
}
