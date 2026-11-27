import { SIM_TPS, type PlayerView, type Vec2i, type VictoryCountdown, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { hostileVictoryCountdown, sacredInterception, victoryBuilding } from './multiplayer-targeting.js';
import type { ScoutMemory } from './scout-memory.js';

const WARNING = 180 * SIM_TPS;
const ASSAULT = 75 * SIM_TPS;
const HOLD = 150 * SIM_TPS;

export interface CountdownPlan {
  mode: 'prepare' | 'assault' | 'hold';
  kind: VictoryCountdown['kind'];
  target?: Vec2i;
  /** A public site or friendly structure to occupy or protect. */
  anchor?: VisibleEntityView;
  /** Only a building present in the current enemy view can be directly targeted. */
  visibleTarget?: VisibleEntityView;
}

function friendly(view: PlayerView, clock: VictoryCountdown): boolean {
  return view.playerId === clock.ownerPlayerId || view.playerTeam === clock.ownerTeam;
}

export function countdownMode(view: PlayerView): CountdownPlan['mode'] | undefined {
  const clock = view.victoryCountdown;
  if (!clock || clock.remainingTicks <= 0) return;
  if (friendly(view, clock)) return clock.remainingTicks <= HOLD ? 'hold' : undefined;
  if (!hostileVictoryCountdown(view) || clock.remainingTicks > WARNING) return;
  return clock.remainingTicks <= ASSAULT ? 'assault' : 'prepare';
}

/** Wake on the next public deadline, even if this seat normally acts several ticks later. */
export function nextCountdownDecision(view: PlayerView): number | undefined {
  const clock = view.victoryCountdown;
  if (!clock) return;
  const next = friendly(view, clock) ? HOLD : hostileVictoryCountdown(view) ?
    (clock.remainingTicks > WARNING ? WARNING : ASSAULT) : undefined;
  if (next !== undefined && clock.remainingTicks > next) return view.tick + clock.remainingTicks - next;
}

const distance2 = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const byDistance = (from: Vec2i) => (a: VisibleEntityView, b: VisibleEntityView) =>
  distance2(from, a) - distance2(from, b) || a.id - b.id;

function defenseAnchor(f: AIFrame, kind: VictoryCountdown['kind']): VisibleEntityView | undefined {
  const clock = f.view.victoryCountdown!;
  const sites = kind === 'sacred_sites' ? (f.view.visibleObjectives ?? []).filter(e =>
    e.sacredOwnerId !== undefined && f.defs.get(e.defId)?.tags.includes('sacred_site')) : [];
  // The engine announces a sacred clock only when one coalition controls every site.
  const candidates = kind === 'sacred_sites' ? sites : f.own.filter(e =>
    (e.constructionProgress ?? 1) >= 1 && victoryBuilding(kind, f.defs.get(e.defId)) &&
    (kind !== 'wonder' || clock.ownerPlayerId === f.view.playerId));
  if (!candidates.length) return f.home;
  const threats = f.view.visibleEnemies.filter(e => {
    const d = f.enemyDefs.get(e.defId);
    return d?.kind === 'unit' && !d.gatherer && (d.combat || d.tags.includes('monk'));
  });
  const strength = (site: VisibleEntityView) => threats.filter(e => distance2(e, site) <= 12_000 ** 2).length;
  // Friendly sites at rest report full control. A fractional public meter means
  // the enemy has already begun the hundred-tick capture, even beyond our sight.
  const capture = (site: VisibleEntityView) => {
    const p = site.sacredCaptureProgress ?? 1;
    return kind === 'sacred_sites' && p > 0 && p < 1 ? Math.round(p * 100) : 0;
  };
  const from = f.home ?? f.army[0] ?? candidates[0]!;
  return candidates.sort((a, b) => capture(b) - capture(a) || strength(b) - strength(a) ||
    a.hp * b.maxHp - b.hp * a.maxHp || byDistance(from)(a, b))[0];
}

/** A public clock reveals the race and its owner. Positions come from public sites,
 * our own buildings, or scout sightings. An unknown wonder requires exploration. */
export class CountdownStrategy {
  private search?: { owner: number; kind: VictoryCountdown['kind']; point: Vec2i; until: number };

  plan(f: AIFrame, memory: ScoutMemory): CountdownPlan | undefined {
    const clock = f.view.victoryCountdown;
    const mode = countdownMode(f.view);
    if (!clock || !mode) { this.search = undefined; return; }
    const kind = clock.kind;
    if (mode === 'hold') {
      this.search = undefined;
      const anchor = defenseAnchor(f, kind);
      return { mode, kind, anchor, target: anchor };
    }
    if (kind === 'sacred_sites') {
      const anchor = sacredInterception(f.view, f.defs);
      if (anchor) { this.search = undefined; return { mode, kind, anchor, target: anchor }; }
    }
    const origin = f.home ?? f.army[0] ?? f.own[0];
    const buildings = memory.contacts.filter(e => e.ownerId === clock.ownerPlayerId && !e.vacated &&
      f.enemyDefs.get(e.defId)?.kind === 'building');
    const priority = (e: VisibleEntityView) => {
      const d = f.enemyDefs.get(e.defId);
      if (victoryBuilding(kind, d) && (e.constructionProgress ?? 1) >= 1) return 3;
      return d?.production?.canAdvanceAge ? 2 : 1;
    };
    const seen = buildings.sort((a, b) => priority(b) - priority(a) ||
      (origin ? byDistance(origin)(a, b) : a.id - b.id))[0];
    if (seen) {
      this.search = undefined;
      return { mode, kind, target: { x: seen.x, y: seen.y },
        visibleTarget: f.view.visibleEnemies.find(e => e.id === seen.id) };
    }
    if (!origin) return { mode, kind };
    const lead = [...f.army].sort((a, b) => (f.defs.get(b.defId)?.visionRadiusTiles ?? 0) -
      (f.defs.get(a.defId)?.visionRadiusTiles ?? 0) || a.id - b.id)[0] ?? origin;
    if (this.search?.owner !== clock.ownerPlayerId || this.search.kind !== kind ||
        f.view.tick >= this.search.until || distance2(this.search.point, lead) <= 3000 ** 2) {
      const sector = memory.frontier(f.view, lead, origin);
      this.search = sector && { owner: clock.ownerPlayerId, kind, point: sector.point, until: f.view.tick + 360 };
      if (sector) memory.recordDestination(sector.sector, f.view.tick);
    }
    return { mode, kind, target: this.search?.point };
  }
}
