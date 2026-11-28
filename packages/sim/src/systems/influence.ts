import { type EntityId, type SimEvent, type Vec2i } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { addPrestige, edictGoldIncome } from './abilities-edicts.js';
import { computeBuildingAuraBonus, type BuildingAuraBonus } from './building-auras.js';
import { EntityAreaIndex, unitArea } from './area-index.js';
import { matchParam } from './civ-hooks.js';
import { isHostile, isMutualAlly } from './diplomacy.js';

function inRange(a: Vec2i, b: Vec2i, radius: number): boolean {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2 <= radius ** 2;
}

const active = (e: SimEntity) => e.isComplete && e.action !== 'dead' && e.hp > 0 && e.garrisonedInId === undefined;

function countFriendly(building: SimEntity, candidates: readonly SimEntity[], radius: number, limit: number): number {
  let count = 0;
  for (const other of candidates) {
    if (other !== building && other.ownerId === building.ownerId && active(other) && inRange(building, other, radius)) {
      if (++count === limit) break;
    }
  }
  return count;
}

interface District {
  building: SimEntity;
  base: number;
  effect?: 'farmBonusPct' | 'militaryTrainPct';
  defender?: number;
}

interface Location extends Vec2i {
  entity: SimEntity;
  ownerId: number;
  active: boolean;
}

interface Topology {
  version: number;
  locations: Location[];
  districts: District[];
  forts: number;
}

const topologies = new WeakMap<SimEngine, Topology>();
const districtGrids = new WeakMap<SimEngine, { food: EntityAreaIndex; tech: EntityAreaIndex; houses: EntityAreaIndex }>();
const unchanged = (s: Location) => s.entity.ownerId === s.ownerId && s.entity.x === s.x &&
  s.entity.y === s.y && active(s.entity) === s.active;

function districts(engine: SimEngine): Topology {
  const version = engine.entities.buildingTopologyVersion;
  const cached = topologies.get(engine);
  // SimEntity is public and mutable. Direct captures, relocation and completion have to
  // work between snapshots, even when clients did not go through an engine command.
  if (cached && cached.version === version && cached.locations.every(unchanged)) return cached;
  const result: Topology = { version, locations: [], districts: [], forts: 0 };
  const remember = (entity: SimEntity) => result.locations.push({
    entity, x: entity.x, y: entity.y, ownerId: entity.ownerId, active: active(entity),
  });
  const multipliers = new Map<number, number>();
  for (const p of engine.players.values()) multipliers.set(p.playerId, Math.round(100 * matchParam(engine, p, 'influenceMultiplier', 1)));
  const roster = engine.entities.roster;
  let grids = districtGrids.get(engine);
  if (!grids) districtGrids.set(engine, grids = { food: new EntityAreaIndex(), tech: new EntityAreaIndex(), houses: new EntityAreaIndex() });
  const food = grids.food.sync(roster.foodDrops), tech = grids.tech.sync(roster.techNeighbors), houses = grids.houses.sync(roster.houses);
  // A content pack may give a military unit a food drop or district role.
  for (const list of [roster.foodDrops, roster.techNeighbors, roster.houses]) {
    for (const e of list) if (engine.registry.getEntity(e.defId).kind !== 'building') remember(e);
  }
  for (const building of roster.buildings) {
    remember(building);
    const owner = engine.players.get(building.ownerId);
    if (!owner || !active(building)) continue;
    const def = engine.getDefForEntity(building);
    const pct = multipliers.get(owner.playerId)!;
    let base = 0, defender: number | undefined;
    let effect: District['effect'];
    if (def.resourceNode?.isFarm) {
      if (countFriendly(building, food.around(building, 4500), 4500, 1)) base = 15;
      effect = 'farmBonusPct';
    } else if (def.tags.includes('military') && def.production?.trainableIds.length) {
      if (countFriendly(building, tech.around(building, 4500), 4500, 1)) base = Math.round(20 * pct / 100);
      effect = 'militaryTrainPct';
    } else if (def.tags.includes('market')) {
      base = 4 * countFriendly(building, houses.around(building, 5000), 5000, 6);
    }
    if (def.tags.some(tag => tag === 'castle' || tag === 'tower' || tag === 'town_center')) {
      defender = Math.round(15 * pct / 100);
      result.forts++;
    }
    if (base || effect || defender !== undefined) result.districts.push({ building, base, effect, defender });
  }
  topologies.set(engine, result);
  return result;
}

const guardRadius = 7000;

class InfluenceFrame {
  private readonly military = new EntityAreaIndex();
  private readonly guards: Location[] = [];
  private readonly hostility: boolean[] = [];
  private topology?: Topology;
  private aura?: BuildingAuraBonus;
  private buildings = new Map<EntityId, number>();
  private result: ReadonlyMap<EntityId, number> = this.buildings;

  read(engine: SimEngine, aura: BuildingAuraBonus): ReadonlyMap<EntityId, number> {
    const topology = districts(engine);
    let changed = this.topology !== topology || this.aura !== aura;
    if (changed) {
      this.topology = topology;
      this.aura = aura;
      this.buildings = new Map();
      for (const { building, base, effect } of topology.districts) {
        const bonus = effect ? Math.max(base, aura(building, effect)) : base;
        if (bonus) this.buildings.set(building.id, bonus);
      }
    }
    if (!topology.forts) return this.buildings;
    const units = engine.entities.roster.militaryUnits;
    if (units.length !== this.guards.length) changed = true;
    for (let i = 0; i < units.length; i++) {
      const e = units[i]!, mark = this.guards[i];
      if (mark?.entity === e && unchanged(mark)) continue;
      changed = true;
      if (mark) {
        mark.entity = e; mark.x = e.x; mark.y = e.y; mark.active = active(e); mark.ownerId = e.ownerId;
      } else this.guards.push({ entity: e, x: e.x, y: e.y, active: active(e), ownerId: e.ownerId });
    }
    this.guards.length = units.length;
    let i = 0;
    for (const a of engine.players.values()) for (const b of engine.players.values()) {
      const hostile = isHostile(a, b);
      if (this.hostility[i] !== hostile) { this.hostility[i] = hostile; changed = true; }
      i++;
    }
    if (!changed) return this.result;
    const indexed = topology.forts > 1 && units.length >= 24;
    if (indexed) this.military.sync(units);
    let result = this.buildings;
    for (const { building, defender } of topology.districts) {
      if (defender === undefined) continue;
      const owner = engine.players.get(building.ownerId)!;
      const local = indexed ? this.military.around(building, guardRadius) : units;
      if (!local.some(unit => {
        if (unit.ownerId === owner.playerId || !active(unit) || !inRange(building, unit, guardRadius)) return false;
        const opponent = engine.players.get(unit.ownerId);
        return opponent && isHostile(owner, opponent);
      })) continue;
      for (const unit of local) {
        if (unit.ownerId !== owner.playerId || !active(unit) || !inRange(building, unit, guardRadius)) continue;
        if (result === this.buildings) result = new Map(this.buildings);
        result.set(unit.id, defender);
      }
    }
    return this.result = result;
  }
}

const influenceFrames = new WeakMap<SimEngine, InfluenceFrame>();

/** Snapshots may run after movement, capture or garrison changes in this same tick. */
export function currentInfluenceBonuses(engine: SimEngine, aura = computeBuildingAuraBonus(engine)): ReadonlyMap<EntityId, number> {
  let frame = influenceFrames.get(engine);
  if (!frame) influenceFrames.set(engine, frame = new InfluenceFrame());
  return frame.read(engine, aura);
}

export function computeInfluenceBonuses(engine: SimEngine, aura = computeBuildingAuraBonus(engine)): Map<EntityId, number> {
  return new Map(currentInfluenceBonuses(engine, aura));
}

/** Progress is an integer percent. One uncontested tick advances one percent. */
export function stepSacredSites(engine: SimEngine, sites: readonly SimEntity[], events: SimEvent[]): void {
  if (!sites.length) return;
  const units = engine.entities.roster.healers.length ? unitArea(engine) : undefined;
  const claimants: SimPlayerState[] = [];
  const guards: SimPlayerState[] = [];
  for (const site of sites) {
    let owner = site.sacredOwnerId === undefined ? undefined : engine.players.get(site.sacredOwnerId);
    if (owner?.defeated) {
      site.sacredOwnerId = undefined;
      owner = undefined;
    }
    claimants.length = guards.length = 0;
    if (units) for (const unit of units.around(site, 3000)) {
      if (!active(unit) || !inRange(unit, site, 3000)) continue;
      const player = engine.players.get(unit.ownerId);
      if (!player || player.defeated) continue;
      const tags = engine.getDefForEntity(unit).tags;
      if (tags.includes('monk') && !claimants.includes(player)) claimants.push(player);
      if (tags.includes('military') && !guards.includes(player)) guards.push(player);
    }
    claimants.sort((a, b) => a.playerId - b.playerId);
    if (!claimants.length || (owner && claimants.every(p => isMutualAlly(owner!, p)))) {
      site.sacredCapturingPlayerId = undefined;
      site.sacredCaptureProgress = owner ? 100 : 0;
    } else if (claimants.every((p, i) => claimants.every((q, j) => j <= i || isMutualAlly(p, q)))) {
      const contested = guards.some(guard => claimants.some(p => isHostile(p, guard) || isHostile(guard, p)));
      if (!contested) {
        // Allied monks cooperate at the normal rate. Keep the initiator while present.
        const claimant = claimants.find(p => p.playerId === site.sacredCapturingPlayerId) ?? claimants[0]!;
        const previous = site.sacredCapturingPlayerId === undefined ? undefined : engine.players.get(site.sacredCapturingPlayerId);
        const progress = previous && isMutualAlly(previous, claimant) ? site.sacredCaptureProgress ?? 0 : 0;
        site.sacredCapturingPlayerId = claimant.playerId;
        site.sacredCaptureProgress = progress + 1;
        if (site.sacredCaptureProgress === 100) {
          site.sacredOwnerId = claimant.playerId;
          site.sacredCapturingPlayerId = undefined;
          owner = claimant;
          addPrestige(claimant, 10);
          events.push({ type: 'sacred_site_captured', tick: engine.tick, entityId: site.id,
            ownerId: claimant.playerId, x: site.x, y: site.y });
        }
      }
    }
    if (owner && (engine.tick + 1) % 40 === 0) owner.resources.gold += edictGoldIncome(engine.registry, owner, 2);
  }
}
