import { type EntityId, type SimEvent, type Vec2i } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity } from '../types.js';
import { addPrestige, edictGoldIncome } from './abilities-edicts.js';
import { computeBuildingAuraBonus } from './building-auras.js';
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
      if (countFriendly(building, roster.foodDrops, 4500, 1)) base = 15;
      effect = 'farmBonusPct';
    } else if (def.tags.includes('military') && def.production?.trainableIds.length) {
      if (countFriendly(building, roster.techNeighbors, 4500, 1)) base = Math.round(20 * pct / 100);
      effect = 'militaryTrainPct';
    } else if (def.tags.includes('market')) {
      base = 4 * countFriendly(building, roster.houses, 5000, 6);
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

/** The movement grid contains pre-motion positions and is also used by routing.
 * This grid tracks current military cells without letting snapshot reads change routing. */
class DefenseGrid {
  private readonly grid = new SpatialHashGrid(guardRadius);
  private readonly cells: { unit: SimEntity; x: number; y: number }[] = [];
  private readonly nearby = new Map<EntityId, SimEntity[]>();
  private topology?: Topology;

  sync(units: readonly SimEntity[], topology: Topology): void {
    if (topology !== this.topology) this.nearby.clear();
    this.topology = topology;
    if (units.length === this.cells.length) {
      let i = 0;
      for (; i < units.length; i++) {
        const unit = units[i]!, cell = this.cells[i]!;
        if (cell.unit !== unit) break;
        const x = Math.floor(unit.x / guardRadius), y = Math.floor(unit.y / guardRadius);
        if (cell.x === x && cell.y === y) continue;
        cell.x = x;
        cell.y = y;
        this.grid.insertOrUpdate(unit.id, unit.x, unit.y);
        this.nearby.clear();
      }
      if (i === units.length) return;
    }
    this.grid.clear();
    this.nearby.clear();
    this.cells.length = 0;
    for (const unit of units) {
      this.grid.insertOrUpdate(unit.id, unit.x, unit.y);
      this.cells.push({ unit, x: Math.floor(unit.x / guardRadius), y: Math.floor(unit.y / guardRadius) });
    }
  }

  around(engine: SimEngine, building: SimEntity): SimEntity[] {
    let units = this.nearby.get(building.id);
    if (!units) {
      units = this.grid.queryRadius(building.x, building.y, guardRadius).map(id => engine.entities.get(id)!);
      this.nearby.set(building.id, units);
    }
    return units;
  }
}

const militaryGrids = new WeakMap<SimEngine, DefenseGrid>();

export function computeInfluenceBonuses(engine: SimEngine, auraBonus = computeBuildingAuraBonus(engine)): Map<EntityId, number> {
  const bonuses = new Map<EntityId, number>();
  const topology = districts(engine);
  const units = engine.entities.roster.militaryUnits;
  // With only a scout or a single fort, a short scan costs less than building the grid.
  let grid: DefenseGrid | undefined;
  if (topology.forts > 1 && units.length >= 24) {
    grid = militaryGrids.get(engine);
    if (!grid) militaryGrids.set(engine, grid = new DefenseGrid());
    grid.sync(units, topology);
  } else militaryGrids.delete(engine);
  for (const { building, base, effect, defender } of topology.districts) {
    const bonus = effect ? Math.max(base, auraBonus(building, effect)) : base;
    if (bonus) bonuses.set(building.id, bonus);
    if (defender === undefined) continue;
    const owner = engine.players.get(building.ownerId)!;
    const local = grid ? grid.around(engine, building) : units;
    if (!local.some(unit => {
      if (unit.ownerId === owner.playerId || !active(unit) || !inRange(building, unit, guardRadius)) return false;
      const opponent = engine.players.get(unit.ownerId);
      return opponent && isHostile(owner, opponent);
    })) continue;
    for (const unit of local) {
      if (unit.ownerId === owner.playerId && active(unit) && inRange(building, unit, guardRadius)) bonuses.set(unit.id, defender);
    }
  }
  return bonuses;
}

/** Progress is an integer percent. One uncontested tick advances one percent. */
export function stepSacredSites(engine: SimEngine, sites: readonly SimEntity[], events: SimEvent[]): void {
  if (!sites.length) return;
  const monks: SimEntity[] = [];
  for (const e of engine.entities.roster.healers) {
    const owner = engine.players.get(e.ownerId);
    if (!owner || owner.defeated || !active(e)) continue;
    const def = engine.getDefForEntity(e);
    if (def.kind === 'unit' && def.tags.includes('monk')) monks.push(e);
  }
  for (const site of sites) {
    let owner = site.sacredOwnerId === undefined ? undefined : engine.players.get(site.sacredOwnerId);
    if (owner?.defeated) {
      site.sacredOwnerId = undefined;
      owner = undefined;
    }
    const nearby = new Set(monks.filter(e => inRange(e, site, 3000)).map(e => e.ownerId));
    const claimants = [...nearby].sort((a, b) => a - b).map(id => engine.players.get(id)!);
    if (!claimants.length || (owner && claimants.every(p => isMutualAlly(owner!, p)))) {
      site.sacredCapturingPlayerId = undefined;
      site.sacredCaptureProgress = owner ? 100 : 0;
    } else if (claimants.every((p, i) => claimants.slice(i + 1).every(q => isMutualAlly(p, q)))) {
      const contested = engine.entities.roster.units.some(e => {
        if (!active(e) || !inRange(e, site, 3000) || !engine.getDefForEntity(e).tags.includes('military')) return false;
        const guard = engine.players.get(e.ownerId);
        return guard && !guard.defeated && claimants.some(p => isHostile(p, guard) || isHostile(guard, p));
      });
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
