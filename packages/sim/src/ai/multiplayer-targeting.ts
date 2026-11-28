import { MILLI_TILE, type EntityDef, type PlayerView, type Vec2i, type VictoryCountdown, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { SpatialBuckets } from './ai-spatial.js';
import type { Sighting } from './scout-memory.js';

interface Front {
  ownerId: number;
  objective: Sighting;
  priority: number;
  cost: number;
}

// Octile marching distance, in milli-tiles. It remains monotone across the whole map.
function march(a: Vec2i, b: Vec2i): number {
  const dx = Math.abs(a.x - b.x), dy = Math.abs(a.y - b.y);
  return Math.max(dx, dy) + Math.trunc(414 * Math.min(dx, dy) / 1000);
}

export function hostileVictoryCountdown(view: PlayerView) {
  const clock = view.victoryCountdown;
  if (!clock || clock.ownerPlayerId === view.playerId || clock.ownerTeam === view.playerTeam) return;
  if (view.playerTeam !== undefined || view.visibleEnemies.some(e => e.ownerId === clock.ownerPlayerId)) return clock;
}

export function victoryBuilding(kind: VictoryCountdown['kind'], def?: EntityDef): boolean {
  return def?.kind === 'building' && (kind === 'wonder' ? def.tags.includes('wonder') :
    kind === 'relics' && def.tags.includes('religious'));
}

/** Taking any single site interrupts the coalition's countdown. Travel is measured from
 * an actual capturing unit when possible. Known defenders make a site slower to reclaim. */
export function sacredInterception(view: PlayerView, defs: ReadonlyMap<string, EntityDef>): VisibleEntityView | undefined {
  if (hostileVictoryCountdown(view)?.kind !== 'sacred_sites') return;
  const monks = view.ownEntities.filter(e => defs.get(e.defId)?.tags.includes('monk'));
  const origins = monks.length ? monks : view.ownEntities.filter(e => defs.get(e.defId)?.production?.canAdvanceAge);
  if (!origins.length && view.ownEntities[0]) origins.push(view.ownEntities[0]);
  let best: VisibleEntityView | undefined, bestCost = Infinity;
  for (const site of view.visibleObjectives ?? []) {
    if (site.sacredOwnerId === undefined || site.sacredOwnerId === view.playerId ||
        !defs.get(site.defId)?.tags.includes('sacred_site')) continue;
    const defenders = view.visibleEnemies.filter(e => {
      const d = defs.get(e.defId);
      return !d?.gatherer && (d?.combat || d?.tags.includes('monk')) && march(site, e) < 6000;
    }).length;
    const cost = Math.min(...origins.map(u => march(u, site))) + Math.min(20000, defenders * 6500);
    if (!best || cost < bestCost || (cost === bestCost && site.id < best.id)) { best = site; bestCost = cost; }
  }
  return best;
}

function better(candidate: Front, previous: Front | undefined): boolean {
  if (!previous || candidate.priority !== previous.priority) return !previous || candidate.priority > previous.priority;
  if (candidate.cost !== previous.cost) return candidate.cost < previous.cost;
  if (candidate.ownerId !== previous.ownerId) return candidate.ownerId < previous.ownerId;
  return candidate.objective.id < previous.objective.id;
}

/** A public clock can identify the leading seat before scouting its position. */
export function selectFront(view: PlayerView, defs: ReadonlyMap<string, EntityDef>, enemies: ReadonlyMap<string, EntityDef>,
  contacts: readonly Sighting[], incumbent?: number): {ownerId: number; objective?: Sighting} | undefined {
  const clock = hostileVictoryCountdown(view);
  const groups = new Map<number, Sighting[]>();
  let attacking = false;
  for (const e of contacts) {
    const def = enemies.get(e.defId);
    if (!def || e.vacated || e.hp <= 0 || e.ownerId === view.playerId ||
        (def.kind !== 'building' && view.tick - e.lastSeenTick > 360)) continue;
    if (e.lastSeenTick === view.tick && e.action === 'attacking' && def.kind === 'unit' &&
        def.combat?.weapons.length && !def.gatherer) attacking = true;
    const group = groups.get(e.ownerId);
    if (group) group.push(e);
    else groups.set(e.ownerId, [e]);
  }
  // Rescue can matter before a second opponent is scouted. Keep normal single-opponent
  // targeting unchanged unless an active attack was observed through shared sight.
  const reliefOnly = groups.size < 2 && !clock;
  if (reliefOnly && !attacking) return;
  const bases = view.ownEntities.filter(e => defs.get(e.defId)?.production?.canAdvanceAge && (e.constructionProgress ?? 1) >= 1);
  if (!bases.length && view.ownEntities[0]) bases.push(view.ownEntities[0]);
  if (!bases.length) return;
  const rescueRange = Math.max(48_000, Math.max(view.mapWidth, view.mapHeight) * 700);

  // Non-personal live sightings can come from mutual allies. Include captured waystations
  // among personal eyes, as they too grant vision without an owned unit on the tile.
  let eyes: SpatialBuckets<Vec2i & { radiusSq: number }> | undefined, maxRadius = 0;
  const personalSight = (e: Sighting) => {
    if (!eyes) {
      const points = [];
      for (const eye of [...view.ownEntities, ...(view.visibleObjectives ?? []).filter(o => o.waystationOwnerId === view.playerId)]) {
        const radius = ((defs.get(eye.defId)?.visionRadiusTiles ?? 0) + 1) * MILLI_TILE;
        maxRadius = Math.max(maxRadius, radius);
        points.push({ x: milliToTile(eye.x) * MILLI_TILE, y: milliToTile(eye.y) * MILLI_TILE, radiusSq: radius * radius });
      }
      eyes = new SpatialBuckets(points);
    }
    const x = milliToTile(e.x) * MILLI_TILE, y = milliToTile(e.y) * MILLI_TILE;
    return eyes.any({ x, y }, maxRadius, o => (o.x - x) ** 2 + (o.y - y) ** 2 <= o.radiusSq);
  };
  const sacred = (view.visibleObjectives ?? []).filter(e => enemies.get(e.defId)?.tags.includes('sacred_site'));
  let best: Front | undefined;
  const site = clock?.kind === 'sacred_sites' ? sacredInterception(view, defs) : undefined;
  if (site && clock) best = { ownerId: clock.ownerPlayerId, objective: { ...site, lastSeenTick: view.tick }, priority: 6, cost: 0 };
  for (const [ownerId, group] of groups) {
    let front: Front | undefined;
    const defenders: Sighting[] = [], assault = new Set<Sighting>();
    for (const e of group) {
      const def = enemies.get(e.defId)!;
      if (def.combat?.weapons.length && !def.gatherer) defenders.push(e);
      if (def.kind === 'unit' && def.combat?.weapons.length && !def.gatherer &&
          e.lastSeenTick === view.tick && bases.some(b => march(b, e) <= 11000)) assault.add(e);
    }
    for (const e of group) {
      const def = enemies.get(e.defId)!;
      const distance = Math.min(...bases.map(b => march(b, e)));
      const warUnit = def.kind === 'unit' && !!def.combat?.weapons.length && !def.gatherer;
      let cost = distance, priority = 0;
      if (assault.has(e) && (e.action === 'attacking' || assault.size >= 2 ||
          (def.tags.includes('siege') && distance <= 9000))) {
        priority = 7;
      } else if (def.tags.includes('wonder') && (e.constructionProgress ?? 1) >= 1) {
        priority = 3;
      } else if (warUnit && e.lastSeenTick === view.tick && e.action === 'attacking' &&
          distance <= rescueRange && !personalSight(e)) {
        priority = 2;
      } else if (def.kind === 'building' || def.gatherer || def.tags.includes('trade')) {
        priority = 1;
        // A nearby breakable settlement is preferable to a distant or intact fortress.
        if (def.production?.canAdvanceAge) cost -= 7000;
        if (def.tags.includes('wall')) cost += 14000;
        if (def.kind === 'building') cost -= Math.trunc(4500 * (e.maxHp - e.hp) / Math.max(1, e.maxHp));
      } else if (def.tags.includes('monk') && e.lastSeenTick === view.tick && (e.action === 'returning' ||
          e.action === 'gathering' || sacred.some(s => march(s, e) <= 3000))) {
        // Intercept a visible relic run or a monk contesting a site. Neither proves a monopoly.
        priority = 1;
        cost -= 6000;
      }
      if (ownerId === clock?.ownerPlayerId && priority < 7) {
        const breaksClock = victoryBuilding(clock.kind, def);
        if (breaksClock && (e.constructionProgress ?? 1) >= 1) priority = 6;
        else {
          // No hidden wonder/monastery coordinates: search near this seat's known town.
          cost += def.kind === 'building' ? 0 : def.gatherer ? 12000 : 30000;
          priority = 5;
        }
      }
      if (reliefOnly && priority !== 2) continue;
      const candidate = { ownerId, objective: e, priority, cost };
      if (better(candidate, front)) front = candidate;
    }
    if (!front) continue;
    if (front.priority <= 1) {
      let resistance = 0;
      for (const e of defenders) {
        if (march(e, front.objective) > 12000) continue;
        const def = enemies.get(e.defId)!;
        resistance += Math.trunc((def.kind === 'building' ? 4500 : 1300) * e.hp / Math.max(1, e.maxHp));
      }
      front.cost += Math.min(20000, resistance);
    }
    if (ownerId === incumbent) front.cost -= 1800;
    if (better(front, best)) best = front;
  }
  if (clock && (!best || best.priority < 5)) return { ownerId: clock.ownerPlayerId };
  return best;
}
