import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';

type Unit = VisibleEntityView;
const squared = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const distance = (a: Vec2i, b: Vec2i) => distMilli(a.x, a.y, b.x, b.y);

function crewedRam(def: EntityDef | undefined): boolean {
  return !!(def?.locomotion && def.garrison?.capacity && def.tags.includes('siege') &&
    def.combat?.weapons.some(w => w.projectileSpeedMilliPerTick === 0 && (w.damageByClass.building ?? 0) > 0));
}

interface Crew {
  boarding: Set<number>;
  aboard: Set<number>;
  boardUntil: number;
  objectiveId: number;
  bestDistance: number;
  lastProgress: number;
  unloading: boolean;
  lastExit?: { tick: number; point: Vec2i };
  relocated: boolean;
}

export class RamCrews {
  private readonly missions = new Map<number, Crew>();
  private readonly resting = new Map<number, number>();
  private readonly approaching = new Set<number>();

  boarding(id: number): boolean { return this.approaching.has(id); }
  crewSize(ramId: number): number {
    const mission = this.missions.get(ramId);
    return mission ? mission.aboard.size + mission.boarding.size : 0;
  }

  update(frame: AIFrame, memory: ScoutMemory, scoutId?: number): void {
    if (frame.rules.microDepth < 1) return;
    const rams = frame.army.filter(r => crewedRam(frame.defs.get(r.defId)));
    this.approaching.clear();
    if (!rams.length && !this.missions.size && !this.resting.size) return;
    const { tick, visibleEnemies } = frame.view;
    const own = new Map(frame.own.map(e => [e.id, e]));
    for (const id of this.missions.keys()) if (!own.has(id)) this.missions.delete(id);
    for (const crew of this.missions.values()) {
      for (const id of crew.boarding) if (own.has(id)) this.approaching.add(id);
    }
    for (const [id, until] of this.resting) if (!own.has(id) || tick >= until) this.resting.delete(id);
    if (!rams.length) return;
    const structures = memory.campaignContacts.filter(e => !e.vacated && frame.enemyDefs.get(e.defId)?.kind === 'building');
    for (const ram of rams) {
      const objective = structures.reduce<Unit | undefined>((nearest, e) =>
        !nearest || squared(e, ram) < squared(nearest, ram) ? e : nearest, undefined);
      const threatened = visibleEnemies.some(e => {
        const d = frame.enemyDefs.get(e.defId);
        const melee = d?.kind === 'unit' && d.combat?.weapons.some(w => w.projectileSpeedMilliPerTick === 0);
        return melee && (!d.gatherer || e.action === 'attacking') && squared(e, ram) <= 3400 ** 2;
      });
      let crew = this.missions.get(ram.id);
      if (!crew) {
        if (!objective || threatened || ram.hp * 2 <= ram.maxHp || this.resting.has(ram.id)) continue;
        const nearby = frame.army.filter(u => u.id !== scoutId && !frame.defs.get(u.defId)?.tags.includes('siege') &&
          !this.approaching.has(u.id) && squared(u, ram) <= 5200 ** 2);
        const garrison = frame.defs.get(ram.defId)!.garrison!;
        const eligible = nearby.filter(u => {
          const d = frame.defs.get(u.defId)!;
          return d.locomotion && !d.gatherer && !d.garrison && u.action !== 'attacking' &&
            d.tags.some(tag => garrison.allowedTags.includes(tag)) && frame.budget.available(u.id) &&
            squared(u, ram) <= 3800 ** 2 && (squared(u, ram) <= 1100 ** 2 || frame.safeLeg(u, ram));
        }).sort((a, b) => squared(a, ram) - squared(b, ram) || a.id - b.id);
        // Keep two exterior escorts per nearby engine. The siege column still
        // needs them to screen approaching melee and to clear its forward path.
        const seats = Math.min(3, garrison.capacity, nearby.length - 2 * rams.filter(r => squared(r, ram) <= 5200 ** 2).length);
        const ids = eligible.slice(0, Math.max(0, seats)).map(u => u.id);
        if (!ids.length || !frame.budget.issue({ type: 'garrison', playerId: frame.view.playerId,
          buildingId: ram.id, entityIds: ids })) continue;
        crew = { boarding: new Set(ids), aboard: new Set(), boardUntil: tick + 120, objectiveId: objective.id,
          bestDistance: distance(ram, objective), lastProgress: tick, unloading: false, relocated: false };
        this.missions.set(ram.id, crew);
      }

      // The public view omits both passengers and dead soldiers. Track only
      // issued boarding orders; an absent ID is a possible rider, never proof.
      for (const id of crew.boarding) {
        if (!own.has(id)) { crew.boarding.delete(id); crew.aboard.add(id); }
      }
      for (const id of crew.aboard) if (own.has(id)) crew.aboard.delete(id);
      if (objective) {
        const gap = distance(ram, objective);
        if (objective.id !== crew.objectiveId || gap + 700 < crew.bestDistance ||
          (ram.action === 'attacking' && gap < 5500)) {
          crew.objectiveId = objective.id;
          crew.bestDistance = gap;
          crew.lastProgress = tick;
        }
      }
      if (threatened || ram.hp * 2 <= ram.maxHp || !objective || tick - crew.lastProgress >= 300) crew.unloading = true;
      if (crew.boarding.size && (crew.unloading || tick >= crew.boardUntil)) {
        // Ungarrison only releases riders already inside. Cancel outstanding
        // boarding orders too, or a late soldier can enter after the doors open.
        const ids = [...crew.boarding].filter(id => frame.budget.available(id));
        if (ids.length && frame.budget.issue({ type: 'stop', playerId: frame.view.playerId, entityIds: ids })) {
          for (const id of ids) { crew.boarding.delete(id); this.approaching.delete(id); }
        }
      }
      for (const id of crew.boarding) this.approaching.add(id);
      frame.budget.hold([...crew.boarding]);
      if (crew.unloading && crew.aboard.size) this.unload(frame, ram, crew);
      if (!crew.boarding.size && !crew.aboard.size) {
        this.missions.delete(ram.id);
        this.resting.set(ram.id, tick + 120);
      }
    }
  }

  private unload(frame: AIFrame, ram: Unit, crew: Crew): void {
    const { tick, playerId } = frame.view;
    const previous = crew.lastExit;
    if (previous && tick - previous.tick < 48) return;
    if (previous && !crew.relocated && frame.home && squared(previous.point, ram) < 1400 ** 2) {
      // A crowded hatch can retain riders. Opening another side of the road
      // gives the simulator a new set of legal exit tiles on the next attempt.
      const dir = normalizeMilli(frame.home.x - ram.x, frame.home.y - ram.y);
      const target = {
        x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, ram.x + 2 * dir.x)),
        y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, ram.y + 2 * dir.y)),
      };
      if (frame.safeLeg(ram, target) && frame.budget.issue({ type: 'move', playerId,
        entityIds: [ram.id], target, formation: 'box' })) {
        crew.relocated = true;
        return;
      }
    }
    const moved = previous && squared(previous.point, ram) >= 1400 ** 2;
    if (previous && !moved && tick - previous.tick < 240) return;
    if (frame.budget.issue({ type: 'ungarrison', playerId, buildingId: ram.id })) {
      crew.lastExit = { tick, point: { x: ram.x, y: ram.y } };
    }
  }
}
