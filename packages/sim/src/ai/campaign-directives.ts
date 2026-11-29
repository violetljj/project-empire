import { MILLI_TILE, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { cosDegMilli, distMilli, sinDegMilli } from '@empire/math';
import type { SimPlayerView } from '../types.js';
import type { FieldDirective } from './adaptive-campaign.js';
import type { AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';
import { away, center, ids, nearest, sq } from './unit-micro.js';

type Unit = VisibleEntityView;
type FieldOrder = { kind: 'move' | 'attack_move'; point: Vec2i; tolerance: number } |
  { kind: 'attack_target'; enemy: Unit };

function move(point: Vec2i, tolerance = 1600): FieldOrder {
  return { kind: 'move', point, tolerance };
}

/** A firing envelope can cover the destination or cut across the march. Pick a
 * reachable shoulder, preferring one from which the next leg also clears the fort. */
function detour(frame: AIFrame, memory: ScoutMemory, from: Vec2i, goal: Vec2i): Vec2i | undefined {
  const post = memory.observationPost(frame.view, from, goal);
  if (post && memory.safeLeg(post, post)) return post;
  let best: Vec2i | undefined, bestCost = Infinity;
  for (const fort of memory.fortifications) {
    const radius = fort.radius + 2500;
    for (let angle = 0; angle < 360; angle += 30) {
      const p = { x: fort.x + Math.trunc(cosDegMilli(angle) * radius / MILLI_TILE),
        y: fort.y + Math.trunc(sinDegMilli(angle) * radius / MILLI_TILE) };
      if (p.x < 500 || p.y < 500 || p.x >= frame.view.mapWidth * MILLI_TILE - 500 ||
          p.y >= frame.view.mapHeight * MILLI_TILE - 500 || !memory.safeLeg(from, p) || !memory.safeLeg(p, p)) continue;
      const cost = distMilli(from.x, from.y, p.x, p.y) + distMilli(p.x, p.y, goal.x, goal.y) +
        (memory.safeLeg(p, goal) ? 0 : (frame.view.mapWidth + frame.view.mapHeight) * MILLI_TILE);
      if (cost < bestCost) { best = p; bestCost = cost; }
    }
  }
  return best;
}

function fieldOrder(frame: AIFrame, order: FieldDirective, troops: readonly Unit[]): FieldOrder {
  const radius = order.radiusTiles * MILLI_TILE, from = center(troops);
  const local = frame.view.visibleEnemies.filter(e => e.ownerId >= 0 && e.hp > 0 && sq(e, order) <= radius ** 2);
  const guards = local.filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return def?.kind === 'unit' && !def.gatherer && !!def.combat?.weapons.length;
  });
  const threat = nearest(from, guards);
  if (threat && (order.kind === 'feint_pressure' || order.kind === 'raid_economy') &&
      guards.length >= Math.max(3, Math.ceil(troops.length / 2))) {
    // Aim for a picket outside weapons range. A distant demonstration may approach
    // this line; one already in contact marches back out without attack-moving.
    const reach = guards.reduce((range, g) => Math.max(range,
      ...(frame.enemyDefs.get(g.defId)?.combat?.weapons.map(w => w.maxRangeMilli) ?? [])), 6000);
    const bearing = sq(from, threat) > 0 ? from : frame.home ?? order;
    const separation = distMilli(bearing.x, bearing.y, threat.x, threat.y);
    const point = away(frame, bearing, threat, reach + 3500 - separation);
    return move(point);
  }
  if (order.kind === 'feint_pressure') return move(order, Math.min(radius, 3400));
  if (order.kind === 'raid_economy') {
    const targets = local.filter(e => {
      const def = frame.enemyDefs.get(e.defId);
      return def?.gatherer || def?.tags.includes('trade') || def?.resourceNode || def?.dropOffResources?.length;
    });
    const safe = targets.filter(e => !order.avoidCastles || frame.safeLeg(from, e));
    const target = safe.find(e => e.id === order.winterRaid?.targetId) ?? nearest(from, safe);
    if (target) return { kind: 'attack_target', enemy: target };
    // Occupy a working resource site to disrupt its users. Neutral deposits are never attack targets.
    const site = nearest(order, frame.view.visibleResources.filter(e => sq(order, e) <= radius ** 2 &&
      frame.defs.get(e.defId)?.resourceNode && (e.resourceRemaining ?? 0) > 0));
    return move(site ?? order, 2200);
  }
  const target = threat ?? (order.kind === 'seize_hold' ? nearest(from, local) : undefined);
  if (target) return { kind: 'attack_target', enemy: target };
  return { kind: order.kind === 'seize_hold' && !order.avoidCastles ? 'attack_move' : 'move',
    point: order, tolerance: Math.min(radius, 2800) };
}

/** Owns field orders for the lifetime of one mission, including its withdrawal. */
export class CampaignCommander {
  private mission = '';
  private withdrawing = false;
  private readonly last = new Map<number, { key: string; tick: number }>();

  reset(): void {
    this.mission = '';
    this.withdrawing = false;
    this.last.clear();
  }

  run(frame: AIFrame, memory: ScoutMemory, order: FieldDirective, explicit = true): void {
    // Occupying an autonomous objective changes seize to hold within the same
    // operation. Reinforcements during that transition must not cancel a recall.
    const mission = [order.issuedTick, explicit ? order.kind : 'expedition', order.x, order.y, order.radiusTiles,
      order.retreatLossPct, order.avoidCastles, order.initialArmyCount].join('/');
    if (this.mission !== mission) { this.reset(); this.mission = mission; }
    const raid = order.winterRaid;
    const field = raid ? frame.army.filter(u => raid.members.has(u.id)) : frame.army;
    const current = (explicit ? (frame.view as SimPlayerView).campaignArmyCount : undefined) ??
      (explicit ? frame.own.filter(e => e.hp > 0 && frame.defs.get(e.defId)?.kind === 'unit' &&
        frame.defs.get(e.defId)?.tags.includes('military')).length : field.length);
    if (raid?.returning || (order.initialArmyCount - current) * 100 > order.initialArmyCount * order.retreatLossPct) this.withdrawing = true;
    const troops = field.filter(u => u.hp > 0 && frame.budget.available(u.id) && frame.defs.get(u.defId)?.locomotion);
    if (!troops.length) return;
    const command = this.withdrawing ? move(raid?.rally ?? frame.home ?? center(troops), 2500) : fieldOrder(frame, order, troops);
    const goal = command.kind === 'attack_target' ? command.enemy : command.point;
    const defended = order.avoidCastles && !memory.safeLeg(goal, goal);
    const blocked: Unit[] = [], direct: Unit[] = [];
    for (const u of troops) {
      if (defended || order.avoidCastles && !memory.safeLeg(u, goal)) blocked.push(u);
      else direct.push(u);
    }
    if (raid?.returning) frame.budget.spendEmergencyReserve(true);
    this.send(frame, direct, command);
    if (blocked.length) {
      const post = detour(frame, memory, center(blocked), goal);
      const routed: Unit[] = [], stranded: Unit[] = [];
      for (const u of blocked) {
        if (post && memory.safeLeg(u, post)) routed.push(u);
        else stranded.push(u);
      }
      if (post) this.send(frame, routed, move(post, 850));
      this.halt(frame, stranded);
    }
    frame.budget.hold(ids(troops));
    if (raid?.returning) frame.budget.spendEmergencyReserve(false);
  }

  private send(frame: AIFrame, troops: readonly Unit[], order: FieldOrder): void {
    const playerId = frame.view.playerId;
    const key = order.kind === 'attack_target' ? 'target/' + order.enemy.id :
      [order.kind, order.point.x, order.point.y].join('/');
    const march: number[] = [], arrived: Unit[] = [];
    for (const u of troops) {
      const last = this.last.get(u.id);
      if (order.kind !== 'attack_target' && sq(u, order.point) <= order.tolerance ** 2) {
        if (u.action === 'attacking' || u.action === 'moving' && last?.key !== key) arrived.push(u);
        continue;
      }
      if (last?.key === key && (u.action === 'moving' || u.action === 'attacking' ||
          frame.view.tick - last.tick < 40)) continue;
      march.push(u.id);
    }
    if (march.length && frame.budget.issue(order.kind === 'attack_target' ?
      { type: 'attack_target', playerId, entityIds: march, targetEntityId: order.enemy.id } :
      { type: order.kind, playerId, entityIds: march, target: { x: order.point.x, y: order.point.y }, formation: 'box' })) {
      for (const id of march) this.last.set(id, { key, tick: frame.view.tick });
    }
    this.halt(frame, arrived);
  }

  private halt(frame: AIFrame, units: readonly Unit[]): void {
    const moving = units.filter(u => u.action === 'moving' || u.action === 'attacking');
    if (moving.length && frame.budget.issue({ type: 'stop', playerId: frame.view.playerId, entityIds: ids(moving) })) {
      for (const u of moving) this.last.delete(u.id);
    }
  }
}
