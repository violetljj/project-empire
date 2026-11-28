import { MILLI_TILE, type EntityId, type SimCommand, type Vec2i } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import { FormationPlanner } from '../nav/formation.js';
import { lineFacing, planDrawnLine } from '../nav/line-deploy.js';
import { isInsideGarrison } from '../systems/wall-battlements.js';
import type { QueuedOrder, SimEntity } from '../types.js';
import type { EngineState } from './engine-state.js';
import { cancelMarch } from './unit-orders.js';

type Issue = (engine: SimEngine, state: EngineState, cmd: SimCommand, queuedFacing?: number) => void;
type UnitOrder = Extract<SimCommand, { type: 'move' | 'attack_move' | 'gather' | 'attack_target' | 'repair' }>;

/** Clamp before any int32 conversion so large positive coordinates stay on the far edge. */
export function boundedOrderPoint(engine: SimEngine, point: Vec2i): Vec2i | undefined {
  if (!Number.isFinite(point.x) || !Number.isFinite(point.y)) return;
  const x = Math.max(0, Math.min(engine.map.width * MILLI_TILE - 1, Math.trunc(point.x)));
  const y = Math.max(0, Math.min(engine.map.height * MILLI_TILE - 1, Math.trunc(point.y)));
  return { x, y };
}

export function resolveQueuedWaypoint(order: QueuedOrder, targets: ReadonlyMap<EntityId, Vec2i>): Vec2i | undefined {
  const point = 'targetId' in order ? targets.get(order.targetId)
    : order.facingMilliDeg !== undefined && order.slot ? order.slot : order;
  return point && { x: point.x, y: point.y };
}

function activeOrder(engine: SimEngine, state: EngineState, unit: SimEntity): boolean {
  const live = (id?: EntityId) => {
    const target = id === undefined ? undefined : engine.entities.get(id);
    return target && target.action !== 'dead' && !isInsideGarrison(target) ? target : undefined;
  };
  switch (unit.action) {
    case 'idle':
      return !!(unit.waypoints.length || live(unit.targetEntityId) || live(unit.gatherTargetId) ||
        state.garrisonOrders.has(unit.id) || unit.transportLanding);
    case 'moving':
      return !!(unit.waypoints.length || unit.targetEntityId || state.garrisonOrders.has(unit.id) || unit.transportLanding);
    case 'building': {
      const site = live(unit.targetEntityId);
      return !!site && !site.isComplete && site.ownerId === unit.ownerId;
    }
    case 'repairing': {
      const target = live(unit.targetEntityId);
      return !!target && target.hp < target.maxHp;
    }
    case 'attacking':
      return !!(unit.attackGroundTarget || unit.attackMoveTarget || (live(unit.targetEntityId)?.hp ?? 0) > 0);
    case 'gathering':
      return !!live(unit.gatherTargetId);
    default:
      return true;
  }
}

function advanceCommandQueue(engine: SimEngine, state: EngineState, unit: SimEntity, issue: Issue): boolean {
  if (!unit.commandQueue.length || unit.action === 'dead') return false;
  if (isInsideGarrison(unit) || (unit.mountedOnWallId !== undefined && unit.commandQueue[0]!.kind !== 'attack') ||
      activeOrder(engine, state, unit)) return true;

  cancelMarch(state, unit);
  unit.waypoints = [];
  unit.targetEntityId = unit.explicitAttackTargetId = unit.gatherTargetId = unit.dropOffTargetId = undefined;
  unit.action = 'idle';
  // Validation and side effects use the same command handlers as a direct order.
  // A queued build resumes its paid foundation through the existing right-click handler.
  const playerId = unit.ownerId, entityIds = [unit.id];
  while (unit.commandQueue.length) {
    const order = unit.commandQueue.shift()!;
    if ('targetId' in order) {
      const target = engine.entities.get(order.targetId);
      if (!target || target.action === 'dead' || isInsideGarrison(target)) continue;
      if (order.kind === 'build' && (target.ownerId !== playerId || target.isComplete)) continue;
      if (order.kind === 'gather' || order.kind === 'build') {
        issue(engine, state, { type: 'gather', playerId, entityIds, resourceEntityId: target.id });
      } else {
        issue(engine, state, { type: order.kind === 'attack' ? 'attack_target' : 'repair', playerId,
          entityIds, targetEntityId: target.id });
      }
    } else {
      issue(engine, state, { type: order.kind, playerId, entityIds, target: order.slot ?? { x: order.x, y: order.y },
        formation: order.formation }, order.facingMilliDeg);
    }
    if (activeOrder(engine, state, unit)) break;
  }
  return unit.commandQueue.length > 0;
}

/** Busy actors append, including deterministic overflow. Idle actors take the normal immediate path. */
export function deferOrder(engine: SimEngine, state: EngineState, unit: SimEntity, order: QueuedOrder, issue: Issue): boolean {
  if (!unit.commandQueue.length && unit.action === 'idle' && !activeOrder(engine, state, unit)) return false;
  if (unit.commandQueue.length < 16) {
    if (!unit.commandQueue.length) state.motion.watchQueue(unit.id, () => advanceCommandQueue(engine, state, unit, issue));
    unit.commandQueue.push(order);
  }
  return true;
}

function queuedOrder(cmd: UnitOrder): QueuedOrder {
  switch (cmd.type) {
    case 'move': case 'attack_move': return { kind: cmd.type, ...cmd.target, formation: cmd.formation };
    case 'gather': return { kind: 'gather', targetId: cmd.resourceEntityId };
    case 'attack_target': return { kind: 'attack', targetId: cmd.targetEntityId };
    case 'repair': return { kind: 'repair', targetId: cmd.targetEntityId };
  }
}

/** Units may finish the previous leg on different ticks. Reserve their formation slots together. */
export function issueQueuedSelection(engine: SimEngine, state: EngineState, cmd: UnitOrder, issue: Issue): void {
  const selected: SimEntity[] = [];
  for (const id of [...new Set(cmd.entityIds)].sort((a, b) => a - b)) {
    const unit = engine.entities.get(id);
    if (!unit || unit.ownerId !== cmd.playerId || unit.action === 'dead') continue;
    if (unit.garrisonedInId !== undefined && (cmd.type !== 'attack_target' || isInsideGarrison(unit))) continue;
    selected.push(unit);
  }
  const now: EntityId[] = [], order = queuedOrder(cmd);
  const move = cmd.type === 'move' || cmd.type === 'attack_move';
  const facingMilliDeg = move ? lineFacing(cmd.target, cmd.lineEnd, cmd.facingMilliDeg) : undefined;
  if (move && (selected.length > 1 || facingMilliDeg !== undefined) &&
      selected.some(u => u.commandQueue.length || activeOrder(engine, state, u))) {
    const members = selected.filter(u => engine.getDefForEntity(u).locomotion).map(u => {
      const def = engine.getDefForEntity(u);
      const last = u.commandQueue.at(-1);
      const origin = last && 'x' in last ? last.slot ?? last : state.march.orders.get(u.id)?.goal ?? u;
      return { id: u.id, x: origin.x, y: origin.y, rank: def.formationRank, radius: def.footprint.radiusMilli ?? 300 };
    });
    const formation = cmd.formation ?? (facingMilliDeg !== undefined ? 'line' : selected[0]!.formation);
    const slots = facingMilliDeg !== undefined && cmd.lineEnd ? planDrawnLine(members, cmd.target, cmd.lineEnd, facingMilliDeg)
      : FormationPlanner.plan(members, cmd.target, formation);
    for (const unit of selected) {
      const planned = slots.get(unit.id);
      const slot = planned && boundedOrderPoint(engine, planned);
      if (!deferOrder(engine, state, unit, { kind: cmd.type, ...cmd.target, formation, slot, facingMilliDeg }, issue)) {
        issue(engine, state, { ...cmd, entityIds: [unit.id], target: slot ?? cmd.target, formation, lineEnd: undefined }, facingMilliDeg);
      }
    }
    return;
  }
  for (const unit of selected) if (!deferOrder(engine, state, unit, order, issue)) now.push(unit.id);
  if (now.length) issue(engine, state, { ...cmd, entityIds: now });
}
