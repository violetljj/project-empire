import { AGE_ORDER, GAIA_PLAYER_ID, type Vec2i, type VisibleEntityView as Unit } from '@empire/contracts';
import { distMilli } from '@empire/math';
import { resourceInterests, type AIFrame } from './ai-context.js';
import type { ScoutMemory, Sighting } from './scout-memory.js';

const distance = (a: Vec2i, b: Vec2i) => distMilli(a.x, a.y, b.x, b.y);
const point = ({ x, y }: Vec2i): Vec2i => ({ x, y });
const nearest = (origin: Vec2i) => (a: Unit, b: Unit) => distance(origin, a) - distance(origin, b) || a.id - b.id;
const MIN_PARTY = 4;
const hiddenPopulation = (frame: AIFrame) => frame.view.population - frame.own.reduce((n, u) =>
  n + (frame.defs.get(u.defId)?.populationCost ?? 0), 0);

/** A fish or a ship gives positive evidence of water. It only counts as a channel
 * if the dock and a known enemy on land are on opposite sides of that observation. */
function separates(dock: Unit, enemy: Unit, mark: Vec2i): boolean {
  const dx = enemy.x - dock.x, dy = enemy.y - dock.y, length = distance(dock, enemy);
  if (length < 7500) return false;
  const wx = mark.x - dock.x, wy = mark.y - dock.y;
  const along = Math.trunc((wx * dx + wy * dy) / length);
  const off = Math.abs(Math.trunc((wx * dy - wy * dx) / length));
  return along >= 2500 && along <= length - 1200 && off <= Math.min(4500, Math.trunc(length / 4));
}

function destination(frame: AIFrame, memory: ScoutMemory, docks: readonly Unit[], ships: readonly Unit[],
    reachedOnFoot: (site: Unit) => boolean) {
  const water: Vec2i[] = [...ships, ...resourceInterests(frame, 'fish').filter(r =>
    frame.defs.get(r.defId)?.tags.includes('fish'))];
  const marks = memory.contacts.filter(e => {
    const d = frame.enemyDefs.get(e.defId);
    return d && !e.vacated && e.ownerId !== GAIA_PLAYER_ID && !d.tags.includes('ship') && !reachedOnFoot(e) && (d.kind === 'building' ||
      (d.kind === 'unit' && frame.view.tick - e.lastSeenTick <= 360));
  });
  let result: { port: Unit; target: Sighting } | undefined, best = -Infinity;
  for (const port of docks) for (const target of marks) {
    if (!water.some(s => separates(port, target, s))) continue;
    const d = frame.enemyDefs.get(target.defId)!;
    const priority = d.gatherer || d.tags.includes('trade') ? 4 : d.production?.canAdvanceAge ? 3 : d.kind === 'building' ? 2 : 1;
    const score = priority * 8000 - distance(port, target);
    if (score > best || (score === best && result && (target.id < result.target.id ||
        (target.id === result.target.id && port.id < result.port.id)))) {
      best = score; result = { port, target };
    }
  }
  return result;
}

interface Expedition {
  shipId: number;
  launch: Vec2i;
  target: Vec2i;
  phase: 'board' | 'cross' | 'land' | 'abort';
  chosen: number[];
  startingGarrisonPop: number;
  seatCosts: Map<number, number>;
  ordered: Set<number>;
  atHatch: Set<number>;
  lastOrder: number;
  bestGap: number;
  progressTick: number;
  landed: Set<number>;
}

export class AmphibiousAI {
  private mission?: Expedition;
  private retryAt = 0;
  private beachhead?: { ids: number[]; goal: Vec2i; until: number; lastOrder: number; aim?: number; gap: number; targetHp?: number };
  private walkers = new Map<number, Vec2i>();
  private walkedAt = new Map<number, number>();
  private lastSurvey = -1;
  private readonly iceProbes = new Map<number, number>();
  private frozen = false;

  /** A scout that walked continuously from home round a bay disproves the island
   * hypothesis at its observed destination. Boarding breaks that chain of sightings. */
  private chartLand(frame: AIFrame): void {
    const now = frame.view.tick, previous = this.walkers;
    this.walkers = new Map();
    for (const u of frame.army) {
      const d = frame.defs.get(u.defId);
      if (!d?.locomotion || d.tags.includes('ship')) continue;
      const last = previous.get(u.id);
      if ((!last || distance(last, u) > 800 + d.locomotion.speedMilliPerTick * (now - this.lastSurvey) * 2) &&
          (!frame.home || distance(u, frame.home) > 6500)) continue;
      this.walkers.set(u.id, point(u));
      this.walkedAt.set(Math.floor(u.x / 1000) + Math.floor(u.y / 1000) * frame.view.mapWidth, now);
    }
    this.lastSurvey = now;
  }

  private reachedOnFoot(frame: AIFrame, site: Unit): boolean {
    const x = Math.floor(site.x / 1000), y = Math.floor(site.y / 1000), width = frame.view.mapWidth;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      if (x + dx < 0 || x + dx >= width) continue;
      const tick = this.walkedAt.get((y + dy) * width + x + dx);
      if (tick !== undefined && frame.view.tick - tick < 2400) return true;
    }
    return false;
  }

  /** True asks the naval production planner to acquire a transport. A rejected
   * order never advances a mission. Conventional home defense keeps priority. */
  run(frame: AIFrame, memory: ScoutMemory, docks: readonly Unit[], transports: readonly Unit[], escorts: readonly Unit[]): boolean {
    const { view, budget } = frame, tick = view.tick;
    if (this.frozen && !view.waterFrozen) {
      // Armies seen on the opposite bank may have walked over ice. These trips
      // are no longer evidence of a permanent overland route after the thaw.
      this.walkers.clear();
      this.walkedAt.clear();
      this.iceProbes.clear();
    }
    this.frozen = !!view.waterFrozen;
    this.chartLand(frame);
    this.pressLanding(frame);
    let m = this.mission;
    const knownShip = m?.shipId;
    const observed = transports.find(s => s.id === knownShip);
    if (m && !observed) { this.mission = undefined; this.retryAt = tick + 180; return false; }
    if (!m) {
      if (!docks.length || tick < this.retryAt) return false;
      const site = destination(frame, memory, docks, [...escorts, ...transports, ...frame.own.filter(e =>
        frame.defs.get(e.defId)?.tags.includes('fishing_boat'))], site => this.reachedOnFoot(frame, site));
      if (!site || view.visibleEnemies.some(e => {
        const d = frame.enemyDefs.get(e.defId);
        return e.ownerId !== GAIA_PLAYER_ID && d?.kind === 'unit' && !d.gatherer && !d.tags.includes('ship') && d.combat?.weapons.length &&
          distance(site.port, e) < 6500;
      })) return false;
      const { port, target } = site;
      if (this.frozen && distance(port, target) <= 17_000) {
        const crossing = { x: Math.trunc((port.x + target.x) / 2), y: Math.trunc((port.y + target.y) / 2) };
        if (frame.safeLeg(port, crossing) && frame.army.filter(u => distance(port, u) <= 8500).length >= MIN_PARTY) {
          // Favor overland movement across a nearby channel while it may be
          // iced. Give each observed target one probe before restoring ferries.
          const until = this.iceProbes.get(target.id) ?? tick + 320;
          this.iceProbes.set(target.id, until);
          if (tick < until) return false;
        }
      }
      const ship = [...transports].sort(nearest(port))[0];
      const vessel = ship ? frame.defs.get(ship.defId) : frame.defs.get(port.defId)?.production?.trainableIds
        .map(id => frame.defs.get(id)).find(d => d?.tags.includes('transport') && !frame.disabled.has(d.id) &&
          AGE_ORDER.indexOf(d.age) <= AGE_ORDER.indexOf(view.age));
      const garrison = vessel?.garrison;
      if (!garrison || garrison.capacity < MIN_PARTY) return false;
      const troops = frame.army.filter(u => {
        const def = frame.defs.get(u.defId)!;
        return budget.available(u.id) && def.locomotion && !def.tags.includes('ship') &&
          u.hp * 2 >= u.maxHp && u.action !== 'building' && u.action !== 'attacking' &&
          def.tags.some(t => garrison.allowedTags.includes(t)) && distance(u, port) <= 10_000 &&
          distance(u, port) < distance(u, target);
      }).sort(nearest(port)).slice(0, garrison.capacity);
      if (troops.length < MIN_PARTY) return false;
      if (!ship) {
        const marching = troops.filter(u => u.action === 'moving');
        if (marching.length) budget.issue({ type: 'stop', playerId: view.playerId, entityIds: marching.map(u => u.id) });
        budget.hold(troops.map(u => u.id)); return true;
      }
      if (!budget.available(ship.id)) return false;
      m = this.mission = { shipId: ship.id, launch: point(troops[0]!), target: point(target), phase: 'board',
        chosen: troops.map(u => u.id), startingGarrisonPop: hiddenPopulation(frame),
        seatCosts: new Map(troops.map(u => [u.id, frame.defs.get(u.defId)!.populationCost])),
        ordered: new Set(), atHatch: new Set(), lastOrder: -10_000, bestGap: Infinity,
        progressTick: tick, landed: new Set() };
    }
    const ship = observed ?? transports.find(s => s.id === m.shipId)!;
    const onFoot = frame.own.filter(u => m.chosen.includes(u.id));
    if (m.phase === 'board') this.board(frame, m, ship, onFoot);
    if (m.phase === 'cross') this.cross(frame, m, ship);
    if (m.phase === 'land' || m.phase === 'abort') this.unload(frame, m, ship, onFoot);
    if (this.mission) {
      budget.hold([ship.id, ...onFoot.filter(u => !m.landed.has(u.id)).map(u => u.id)]);
    }
    return false;
  }

  private board(frame: AIFrame, m: Expedition, ship: Unit, troops: Unit[]): void {
    const { tick, playerId } = frame.view;
    // The view hides passengers and casualties alike. Count only an ordered
    // rider last seen close enough to board before the following observation.
    for (const u of troops) {
      const speed = frame.defs.get(u.defId)?.locomotion?.speedMilliPerTick ?? 0;
      const shipSpeed = frame.defs.get(ship.defId)?.locomotion?.speedMilliPerTick ?? 0;
      if (distance(u, ship) <= 2400 + frame.rules.cadence * (speed + shipSpeed)) m.atHatch.add(u.id);
      else m.atHatch.delete(u.id);
    }
    const aboard = m.chosen.filter(id => m.ordered.has(id) && m.atHatch.has(id) && !troops.some(u => u.id === id));
    const cost = aboard.map(id => m.seatCosts.get(id)!).sort((a, b) => a - b).slice(0, MIN_PARTY)
      .reduce((sum, n) => sum + n, 0);
    if (aboard.length >= MIN_PARTY && hiddenPopulation(frame) >= m.startingGarrisonPop + cost) {
      m.chosen = aboard;
      m.phase = 'cross'; m.lastOrder = -10_000; m.progressTick = tick; m.bestGap = Infinity;
      return;
    }
    if (tick - m.progressTick > 500) { m.phase = 'abort'; m.lastOrder = -10_000; m.progressTick = tick; return; }
    if (!troops.length) return;
    // Newly spawned ships can be offshore. Bring the ship to the home shore before sending passengers to it.
    if (!aboard.length && distance(ship, m.launch) > 2100 && tick - m.lastOrder >= 65 &&
        (ship.action !== 'moving' || m.lastOrder < 0)) {
      if (frame.budget.issue({ type: 'move', playerId, entityIds: [ship.id], target: m.launch })) m.lastOrder = tick;
    }
    if (tick - m.lastOrder < 25) return;
    const walkers = troops.filter(u => frame.budget.available(u.id) && (!m.ordered.has(u.id) || u.action !== 'moving'));
    if (walkers.length && frame.budget.issue({ type: 'garrison', playerId, entityIds: walkers.map(u => u.id),
      buildingId: ship.id })) {
      for (const u of walkers) m.ordered.add(u.id);
      m.lastOrder = tick;
    }
  }

  private cross(frame: AIFrame, m: Expedition, ship: Unit): void {
    const { tick, playerId } = frame.view, gap = distance(ship, m.target);
    if (gap + 450 < m.bestGap) { m.bestGap = gap; m.progressTick = tick; }
    if (gap * 2 < distance(m.launch, m.target) || tick - m.progressTick >= 140) {
      m.phase = 'land'; m.lastOrder = -10_000; m.progressTick = tick;
    } else if (tick - m.lastOrder >= 100 && (ship.action !== 'moving' || m.lastOrder < 0) &&
        frame.budget.issue({ type: 'move', playerId, entityIds: [ship.id], target: m.target })) m.lastOrder = tick;
  }

  private unload(frame: AIFrame, m: Expedition, ship: Unit, troops: Unit[]): void {
    const { tick, playerId } = frame.view;
    const abort = m.phase === 'abort';
    const landed = abort ? [] : troops.filter(u => !m.landed.has(u.id) && distance(u, m.target) < distance(u, m.launch));
    if (landed.length) {
      for (const u of landed) m.landed.add(u.id);
      this.beachhead = { ids: [...m.landed], goal: m.target, until: tick + 420, lastOrder: -10_000, gap: Infinity };
      this.pressLanding(frame);
    }
    if ((!abort && m.landed.size === m.chosen.length) || (abort && troops.length === m.chosen.length) ||
        tick - m.progressTick >= 750) {
      this.mission = undefined; this.retryAt = tick + 180; return;
    }
    // A directed unload delegates the choice of reachable shoreline to the
    // boat's navigation system. Never infer which hidden coast tile is walkable.
    if (tick - m.lastOrder >= 100 && (m.lastOrder < 0 || ship.action !== 'moving') &&
        frame.budget.issue({ type: 'ungarrison', playerId, buildingId: ship.id, target: abort ? m.launch : m.target })) {
      m.lastOrder = tick;
    }
  }

  private pressLanding(frame: AIFrame): void {
    const operation = this.beachhead;
    if (!operation) return;
    const { view, budget } = frame;
    const troops = frame.army.filter(u => operation.ids.includes(u.id));
    if (view.tick >= operation.until || !troops.length) { this.beachhead = undefined; return; }
    const lead = troops[0]!;
    const target = view.visibleEnemies.filter(e => {
      const d = frame.enemyDefs.get(e.defId);
      return e.ownerId !== GAIA_PLAYER_ID && d && !d.tags.includes('ship') && distance(e, lead) <= 11_000;
    }).sort((a, b) => Number(!!frame.enemyDefs.get(b.defId)?.gatherer) - Number(!!frame.enemyDefs.get(a.defId)?.gatherer) ||
      nearest(lead)(a, b))[0];
    if (target) {
      const gap = distance(target, lead);
      if (operation.aim !== target.id || gap + 600 < operation.gap || target.hp < (operation.targetHp ?? 0)) {
        operation.until = view.tick + 420;
        operation.gap = gap;
      }
      operation.targetHp = target.hp;
    }
    if (operation.aim !== target?.id || view.tick - operation.lastOrder >= 80) {
      const ids = troops.filter(u => budget.available(u.id)).map(u => u.id);
      const playerId = view.playerId;
      if (ids.length && budget.issue(target ? { type: 'attack_target', entityIds: ids, targetEntityId: target.id, playerId } :
          { type: 'attack_move', entityIds: ids, target: operation.goal, playerId })) {
        operation.aim = target?.id;
        operation.lastOrder = view.tick;
      }
    }
    budget.hold(troops.map(u => u.id));
  }
}
