import { GAIA_PLAYER_ID, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { entitiesById, type AIFrame } from './ai-context.js';
import { homeIncursion, type Posture } from './strategic-posture.js';

const COOLDOWN = 90;
const squared = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
type Unit = VisibleEntityView & { mountedOnWallId?: number; garrisonCount?: number };
type Rampart = { wall: Unit; occupants: number[]; pending: number[]; capacity: number };

export class WallArchers {
  private readonly approaching = new Map<number, { wallId: number; until: number }>();
  private readonly restUntil = new Map<number, number>();
  private readonly quiet: Rampart[] = [];
  private observedTick = -1;

  defend(frame: AIFrame, visibleThreats: readonly Unit[]): void {
    const { tick, playerId, mapWidth } = frame.view;
    this.observedTick = tick;
    this.quiet.length = 0;
    for (const [id, until] of this.restUntil) if (tick >= until) this.restUntil.delete(id);
    for (const [id, order] of this.approaching) if (tick >= order.until) this.approaching.delete(id);
    const archers: readonly Unit[] = entitiesById(frame.army.filter(unit => {
      const tags = frame.defs.get(unit.defId)!.tags;
      return tags.includes('archer') && !tags.some(t => t === 'cavalry' || t === 'mounted' || t === 'camel' || t === 'siege');
    }));
    if (!archers.length) { this.approaching.clear(); return; }

    const tileKey = (p: Vec2i) => milliToTile(p.y) * mapWidth + milliToTile(p.x);
    const walls = new Map<number, Rampart>();
    const byTile = new Map<number, Rampart>();
    for (const wall of entitiesById(frame.own)) {
      const def = frame.defs.get(wall.defId);
      if (!def?.garrison?.allowedTags.includes('archer') || !def.tags.includes('wall') ||
          (wall.constructionProgress ?? 1) < 1 || wall.hp <= 0) continue;
      const rampart: Rampart = { wall, capacity: Math.min(2, def.garrison.capacity), occupants: [], pending: [] };
      walls.set(wall.id, rampart);
      byTile.set(tileKey(wall), rampart);
    }
    if (!walls.size) { this.approaching.clear(); return; }

    const free: Unit[] = [];
    for (const unit of archers) {
      // PlayerView exposes wall archers at the exact centre of an impassable wall.
      // This also recognises garrisons ordered by a human before AI takeover.
      const here = unit.mountedOnWallId !== undefined ? walls.get(unit.mountedOnWallId) : byTile.get(tileKey(unit));
      if (unit.mountedOnWallId !== undefined || (here?.wall.x === unit.x && here.wall.y === unit.y)) {
        here?.occupants.push(unit.id);
        this.approaching.delete(unit.id);
        frame.budget.hold([unit.id]);
        continue;
      }
      const order = this.approaching.get(unit.id);
      const dest = order && walls.get(order.wallId);
      if (dest) {
        dest.pending.push(unit.id);
      } else if (unit.hp * 100 > unit.maxHp * 35 && (unit.action === 'idle' || unit.action === 'attacking') &&
          !this.restUntil.has(unit.id) && frame.budget.available(unit.id)) free.push(unit);
    }
    const enemies = visibleThreats.filter(e => e.ownerId !== GAIA_PLAYER_ID);
    const alarm = enemies.length > 0 && !!homeIncursion(frame);
    let remaining = 2;
    for (const rampart of walls.values()) {
      const { wall, occupants, pending, capacity } = rampart;
      const occupied = wall.garrisonCount ?? occupants.length;
      if (wall.hp * 4 <= wall.maxHp) {
        if (occupied) this.unload(frame, rampart);
        if (pending.length && frame.budget.issue({ type: 'stop', playerId, entityIds: pending })) {
          for (const id of pending) this.approaching.delete(id);
        }
        continue;
      }
      frame.budget.hold(pending);
      const near = enemies.some(e => squared(wall, e) <= 16_000 ** 2);
      if (!near && occupied) this.quiet.push(rampart);
      const seats = Math.min(remaining, capacity - occupied - pending.length);
      if (!near || seats <= 0 || wall.hp * 100 <= wall.maxHp * 35 || this.restUntil.has(wall.id)) continue;
      const front = enemies.some(e => squared(wall, e) <= 12_000 ** 2 || (alarm && frame.home &&
        squared(wall, e) <= 16_000 ** 2 && squared(wall, e) < squared(frame.home, e)));
      if (!front) continue;
      const ids = free.filter(u => frame.budget.available(u.id) && squared(u, wall) <= 10_000 ** 2)
        .sort((a, b) => squared(a, wall) - squared(b, wall) || a.id - b.id)
        .slice(0, seats).map(u => u.id);
      if (ids.length && frame.budget.issue({ type: 'garrison', playerId, entityIds: ids, buildingId: wall.id })) {
        for (const id of ids) this.approaching.set(id, { wallId: wall.id, until: tick + COOLDOWN });
        this.restUntil.set(wall.id, tick + COOLDOWN);
        remaining -= ids.length;
      }
    }
  }

  recallForAssault(frame: AIFrame, posture: Posture): void {
    if (this.observedTick !== frame.view.tick || (posture !== 'pressure' && posture !== 'raid' && posture !== 'siege')) return;
    for (const rampart of this.quiet) this.unload(frame, rampart);
  }

  private unload(frame: AIFrame, { wall, occupants }: Rampart): void {
    if (frame.budget.issue({ type: 'ungarrison', playerId: frame.view.playerId, buildingId: wall.id })) {
      const until = frame.view.tick + COOLDOWN;
      this.restUntil.set(wall.id, until);
      for (const id of occupants) this.restUntil.set(id, until);
    }
  }
}
