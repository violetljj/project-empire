import { AGE_ORDER, GAIA_PLAYER_ID, type EntityDef, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { SpatialBuckets, spatialFor } from './ai-spatial.js';
import { resourceInterests, type AIFrame } from './ai-context.js';

function estimatedStrike(attack: Readonly<Record<string, number>>, armor: Readonly<Record<string, number>>): number {
  let raw = 0;
  for (const [cls, atk] of Object.entries(attack)) {
    const def = armor[cls];
    if (def === undefined && cls !== 'melee' && cls !== 'pierce' && cls !== 'fire') continue;
    raw += Math.max(0, atk - (def ?? 0));
  }
  return Math.max(1, raw);
}

const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
type Animal = VisibleEntityView;
interface Sighting { animal: Animal; def: EntityDef }
interface Survey {
  predators: Sighting[]; boars: Sighting[];
  guards: SpatialBuckets<Animal>; ranges: Map<number, number>; maxAggro: number;
}
const surveys = new WeakMap<AIFrame, Survey>();

/** A slain food animal remains in PlayerView with zero health and its meat. */
export function carcass(animal: Animal): boolean {
  return animal.hp === 0 && (animal.resourceRemaining ?? 0) > 0;
}

function survey(frame: AIFrame): Survey {
  const cached = surveys.get(frame);
  if (cached) return cached;
  const seen = new Set<number>(), predators: Sighting[] = [], boars: Sighting[] = [];
  for (const group of [resourceInterests(frame, 'animals'), frame.view.visibleEnemies, frame.view.visibleObjectives ?? []]) {
    for (const animal of group) {
      if (animal.ownerId !== GAIA_PLAYER_ID || animal.action === 'dead' || carcass(animal)) continue;
      const def = frame.defs.get(animal.defId);
      if (!def?.wildlifeBehavior || !def.health || !def.combat?.weapons.length || seen.has(animal.id)) continue;
      seen.add(animal.id);
      if (def.wildlifeBehavior.temperament === 'aggressive') predators.push({ animal, def });
      if (def.wildlifeBehavior.temperament === 'retaliatory' && def.resourceNode?.resourceType === 'food' &&
          (animal.resourceRemaining ?? 0) > 0) boars.push({ animal, def });
    }
  }
  const ranges = new Map<number, number>();
  let maxAggro = 0;
  for (const { animal, def } of predators) {
    const radius = def.wildlifeBehavior!.aggroRadiusMilli;
    ranges.set(animal.id, radius);
    maxAggro = Math.max(maxAggro, radius);
  }
  const result = { predators, boars, guards: new SpatialBuckets(predators.map(p => p.animal)), ranges, maxAggro };
  surveys.set(frame, result);
  return result;
}

export function hasPredators(frame: AIFrame): boolean {
  return survey(frame).predators.length > 0;
}

/** The full approach and loaded trip must clear visible aggro disks. A
 * villager already inside may take a leg leading straight out of danger. */
export function wildlifeLaneOpen(frame: AIFrame, from: Vec2i, to: Vec2i, clearance = 600): boolean {
  const { predators, guards, maxAggro, ranges } = survey(frame);
  if (!predators.length) return true;
  const dx = to.x - from.x, dy = to.y - from.y, len = Math.max(1, dx * dx + dy * dy);
  // The disc encloses the swept segment plus every observed aggression radius.
  const mid = { x: from.x + Math.trunc(dx / 2), y: from.y + Math.trunc(dy / 2) };
  return !guards.any(mid, Math.ceil((Math.abs(dx) + Math.abs(dy)) / 2) + maxAggro + clearance + 2, animal => {
    const range = ranges.get(animal.id)! + clearance;
    const dot = (animal.x - from.x) * dx + (animal.y - from.y) * dy;
    if (sq(from, animal) < range ** 2 && dot <= 0 && sq(to, animal) >= range ** 2) return false;
    const t = Math.max(0, Math.min(1000, Math.trunc(dot * 1000 / len)));
    const ox = animal.x - from.x - Math.trunc(dx * t / 1000), oy = animal.y - from.y - Math.trunc(dy * t / 1000);
    return ox * ox + oy * oy < range ** 2;
  });
}

function protectedHunter(frame: AIFrame, worker: Animal): boolean {
  const def = frame.defs.get(worker.defId)!;
  const armor = def.health?.armorByClass.melee ?? 0;
  if (armor <= (frame.enemyDefs.get(worker.defId)?.health?.armorByClass.melee ?? 0)) return false;
  const age = AGE_ORDER.indexOf(frame.view.age);
  return frame.techs.some(tech => frame.researched.has(tech.id) && tech.modifiers.some(mod => {
    const { condition, target } = mod;
    return mod.stat === 'health.armorByClass.melee' && mod.value > (mod.op === 'mul' ? 1 : 0) &&
      (!target.defIds?.length || target.defIds.includes(def.id)) &&
      (!target.tags || target.tags.every(t => def.tags.includes(t))) && !target.notTags?.some(t => def.tags.includes(t)) &&
      (!condition?.minAge || age >= AGE_ORDER.indexOf(condition.minAge)) &&
      (!condition?.maxAge || age <= AGE_ORDER.indexOf(condition.maxAge)) &&
      (!condition?.requiresTech || frame.researched.has(condition.requiresTech));
  }));
}

interface Hunt { target: number; party: number[]; workers: number[]; ordered: number }

/** Estimate whether an exposed lead unit survives long enough for its nearby
 * patrol to finish. Visible HP and declarative weapons suffice on level ground. */
function canClear(frame: AIFrame, { animal, def }: Sighting, patrol: Animal[]): boolean {
  const lead = patrol[0]!, bite = def.combat!.weapons[0]!, leadDef = frame.defs.get(lead.defId)!;
  const harm = estimatedStrike(bite.damageByClass, leadDef.health?.armorByClass ?? {});
  const safeTicks = (Math.ceil(lead.hp / harm) - 1) * bite.reloadTicks;
  let damage = 0;
  for (const u of patrol) {
    const fighter = frame.defs.get(u.defId)!, weapon = fighter.combat!.weapons[0]!;
    const arrival = Math.trunc(Math.max(0, Math.max(Math.abs(u.x - lead.x), Math.abs(u.y - lead.y)) -
      weapon.maxRangeMilli) / Math.max(1, fighter.locomotion?.speedMilliPerTick ?? 1));
    const hits = Math.max(0, 1 + Math.floor((safeTicks - arrival) / weapon.reloadTicks));
    damage += hits * estimatedStrike(weapon.damageByClass, def.health?.armorByClass ?? {});
  }
  return damage >= animal.hp;
}

export class WildlifeAI {
  private hunt?: Hunt;
  private shelter?: { target: number; host: number; crew: Set<number>; since: number };
  private fireSupport?: { host: number; target: number; tick: number };
  private flight?: { unit: number; tick: number };

  private protectHunters(frame: AIFrame, boars: Sighting[]): void {
    const sheltered = this.shelter;
    if (sheltered) {
      const host = frame.own.find(u => u.id === sheltered.host);
      if (!host) this.shelter = undefined;
      else if (!boars.some(s => s.animal.id === sheltered.target) || frame.view.tick - sheltered.since >= 420) {
        const enemyNearby = spatialFor(frame).any('enemies', host, 7000, u => u.ownerId !== GAIA_PLAYER_ID && sq(u, host) < 7000 ** 2);
        if (!enemyNearby && frame.budget.issue({ type: 'ungarrison', playerId: frame.view.playerId, buildingId: host.id })) {
          this.shelter = undefined;
        }
      } else frame.budget.hold([...sheltered.crew]);
    }
    const last = this.hunt;
    if (!last?.workers.length) return;
    const prey = boars.find(s => s.animal.id === last.target)?.animal;
    if (!prey || prey.hp >= prey.maxHp) return;
    const wounded = frame.workers.filter(u => last.workers.includes(u.id) && frame.budget.available(u.id) && u.hp < u.maxHp);
    if (!wounded.length) return;
    const host = spatialFor(frame).nearest('buildings', prey, u => {
      const def = frame.defs.get(u.defId);
      return !!def?.garrison && (u.constructionProgress ?? 1) >= 1 &&
        wounded.every(w => frame.defs.get(w.defId)?.tags.some(t => def.garrison!.allowedTags.includes(t))) &&
        (!this.shelter || this.shelter.host === u.id) && frame.safeLeg(prey, u);
    }, 10_000);
    if (!host) return;
    const ids = wounded.map(u => u.id);
    if (frame.budget.issue({ type: 'garrison', playerId: frame.view.playerId, entityIds: ids, buildingId: host.id })) {
      this.shelter ??= { target: prey.id, host: host.id, crew: new Set(), since: frame.view.tick };
      for (const id of ids) this.shelter.crew.add(id);
    }
  }

  run(frame: AIFrame): void {
    if (!frame.home || frame.crisis) { this.hunt = undefined; return; }
    const { predators, boars, guards, ranges, maxAggro } = survey(frame);
    this.protectHunters(frame, boars);
    const last = this.hunt;
    if (last) {
      const body = frame.view.visibleResources.find(e => e.id === last.target && carcass(e) && (e.resourceRemaining ?? 0) > 0);
      if (body && wildlifeLaneOpen(frame, frame.home, body)) {
        const seats = frame.defs.get(body.defId)?.resourceNode?.maxGatherers ?? 0;
        const harvesters = frame.workers.filter(w => last.workers.includes(w.id) && frame.budget.available(w.id) &&
          frame.safeLeg(w, body) && wildlifeLaneOpen(frame, w, body)).slice(0, seats);
        if (harvesters.length && !frame.budget.issue({ type: 'gather', playerId: frame.view.playerId,
          entityIds: harvesters.map(w => w.id), resourceEntityId: body.id })) return;
      }
    }
    if (this.flight && frame.view.tick - this.flight.tick < 180) {
      const runner = frame.army.find(u => u.id === this.flight!.unit);
      if (runner?.action === 'moving' && sq(runner, frame.home) > 4500 ** 2) frame.budget.hold([runner.id]);
    }
    if (!predators.length && !boars.length) { this.hunt = undefined; return; }
    const home = frame.home, spatial = spatialFor(frame);
    const valuable = (e: Animal) => {
      const d = frame.defs.get(e.defId);
      return !!d?.tags.includes('relic') || d?.resourceNode?.resourceType === 'gold' || d?.resourceNode?.resourceType === 'stone';
    };
    const threats = predators.map(s => {
      const ore = spatial.nearest('resources', s.animal, valuable);
      return { ...s, distance: Math.min(sq(home, s.animal), ore ? sq(ore, s.animal) : Infinity) };
    }).sort((a, b) => a.distance - b.distance || a.animal.id - b.animal.id);
    const soldier = (u: Animal) => frame.budget.available(u.id) && !!frame.defs.get(u.defId)?.combat?.weapons.length &&
      !frame.defs.get(u.defId)?.tags.includes('siege');
    const nearby = (group: 'army' | 'workers', target: Animal, radius: number, accept: (u: Animal) => boolean) =>
      spatial.near(group, target, radius).filter(u => accept(u) && frame.safeLeg(u, target))
        .sort((a, b) => sq(a, target) - sq(b, target) || a.id - b.id);
    for (const threat of threats) {
      const { animal, def } = threat;
      const patrol = nearby('army', animal, 13_000, soldier).slice(0, 4);
      if (!patrol.length) continue;
      const pack = guards.near(animal, maxAggro + 2000).filter(p => sq(animal, p) <= (ranges.get(p.id)! + 2000) ** 2);
      const local = sq(frame.home, animal) <= 10_000 ** 2 || spatial.any('workers', animal, 6500, w => sq(w, animal) < 6500 ** 2);
      if (threat.distance <= (def.wildlifeBehavior!.aggroRadiusMilli + 2400) ** 2 && (local || patrol.length >= 2) &&
          patrol.length >= pack.length && canClear(frame, threat, patrol)) { this.engage(frame, animal, patrol, []); return; }
      const lead = patrol[0]!;
      if (sq(lead, animal) > (def.wildlifeBehavior!.aggroRadiusMilli + 1500) ** 2) continue;
      // Keep the first scout alive when a remote find is guarded by a bear.
      if (lead.action === 'moving' && this.flight?.unit === lead.id && frame.view.tick - this.flight.tick < 60) {
        frame.budget.hold([lead.id]); return;
      }
      const goal = frame.home;
      if (frame.safeLeg(lead, goal) && frame.budget.issue({ type: 'move', playerId: frame.view.playerId, entityIds: [lead.id], target: goal })) {
        this.flight = { unit: lead.id, tick: frame.view.tick };
        return;
      }
    }
    const forts = frame.own.filter(u => {
      const d = frame.defs.get(u.defId);
      return d?.kind === 'building' && d.combat?.weapons[0]?.projectileSpeedMilliPerTick && (u.constructionProgress ?? 1) >= 1;
    });
    for (const { animal } of boars.sort((a, b) => Number(b.animal.id === last?.target) - Number(a.animal.id === last?.target) ||
      sq(a.animal, home) - sq(b.animal, home) || a.animal.id - b.animal.id)) {
      if (sq(animal, home) > 10_000 ** 2 || !frame.safeLeg(home, animal) || !wildlifeLaneOpen(frame, home, animal)) continue;
      const workers = nearby('workers', animal, 8000, w => frame.budget.available(w.id) && w.hp * 2 >= w.maxHp &&
        !!frame.defs.get(w.defId)?.combat?.weapons.length && (w.action === 'idle' || w.action === 'gathering' ||
        (last?.target === animal.id && last.workers.includes(w.id))) && wildlifeLaneOpen(frame, w, animal)).slice(0, 5);
      const continuing = last?.target === animal.id;
      if (!continuing && (!workers.length || (workers.length < 3 && !workers.every(w => protectedHunter(frame, w))))) continue;
      const escort = nearby('army', animal, 9000, soldier).slice(0, 2);
      // Forts may fire an explicit neutral-target order. A lure brings the
      // boar back under their arrows; wounded hunters can shoot from inside.
      let covered = false;
      for (const fort of forts) {
        const d = frame.defs.get(fort.defId), weapon = d?.combat?.weapons[0];
        const range = (weapon?.maxRangeMilli ?? 0) + (frame.defs.get(animal.defId)?.footprint.radiusMilli ?? 0);
        if (d?.kind !== 'building' || !weapon?.projectileSpeedMilliPerTick || (fort.constructionProgress ?? 1) < 1 ||
            sq(fort, animal) > (range + 900) ** 2) continue;
        covered = true;
        if (sq(fort, animal) > range ** 2) continue;
        const fire = this.fireSupport;
        if (frame.budget.available(fort.id) && !(fire?.host === fort.id && fire.target === animal.id &&
            frame.view.tick - fire.tick < weapon.reloadTicks * 2) && frame.budget.issue({
          type: 'attack_target', playerId: frame.view.playerId, entityIds: [fort.id], targetEntityId: animal.id,
        })) this.fireSupport = { host: fort.id, target: animal.id, tick: frame.view.tick };
        break;
      }
      if (workers.length < 3 && !continuing && !escort.length && !covered) continue;
      if (escort.length || workers.length) this.engage(frame, animal, [...escort, ...workers], workers);
      return;
    }
    this.hunt = undefined;
  }

  private engage(frame: AIFrame, target: Animal, units: Animal[], workers: Animal[]): void {
    const ids = units.map(u => u.id), last = this.hunt;
    if (last?.target === target.id && ids.length === last.party.length && ids.every(id => last.party.includes(id)) &&
        (units.every(u => u.action === 'attacking') || frame.view.tick - last.ordered < 60)) {
      frame.budget.hold(ids);
      return;
    }
    if (frame.budget.issue({ type: 'attack_target', playerId: frame.view.playerId, entityIds: ids, targetEntityId: target.id })) {
      const hunters = new Set(last?.target === target.id ? last.workers : []);
      for (const w of workers) hunters.add(w.id);
      this.hunt = { target: target.id, party: ids, workers: [...hunters], ordered: frame.view.tick };
    }
  }
}
