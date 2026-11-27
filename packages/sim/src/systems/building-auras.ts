import { MILLI_TILE, type BuildingAuraDef, type EntityDef, type Vec2i } from '@empire/contracts';
import { milliToTile, SpatialHashGrid } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { MatchAnalyticsTracker } from '../engine/match-analytics.js';
import { clearSweep } from '../nav/clearance.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { addPrestige } from './abilities-edicts.js';

type SpatialAuraEffect = 'farmBonusPct' | 'farmGoldPerDeposit' | 'militaryTrainPct' |
  'buildSpeedPct' | 'miningGatherPct' | 'unitAttackPct';
export type BuildingAuraBonus = (target: SimEntity, effect: SpatialAuraEffect) => number;

interface Source {
  entity: SimEntity;
  owner: SimPlayerState;
  aura: BuildingAuraDef;
  radiusSq: number;
  scale: number;
}

const present = (e: SimEntity) => e.hp > 0 && e.action !== 'dead' && e.garrisonedInId === undefined;
const distanceSq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const scaled = (source: Source, amount = 0) => Math.trunc(amount * source.scale / 100);
const noBonus: BuildingAuraBonus = () => 0;

function collectSources(engine: SimEngine): Source[] {
  const sources: Source[] = [];
  const copies = new Map<string, number>();
  for (const entity of engine.entities.roster.auraBuildings) {
    if (!entity.isComplete || !present(entity)) continue;
    const owner = engine.players.get(entity.ownerId);
    if (!owner || owner.defeated) continue;
    const def = engine.getDefForEntity(entity);
    if (def.kind !== 'building' || !def.buildingAura) continue;
    const aura = def.buildingAura;
    sources.push({ entity, owner, aura, radiusSq: (aura.radiusTiles * MILLI_TILE) ** 2, scale: 100 });
    if (aura.networkScalePerCopyPct) {
      const key = entity.ownerId + ':' + entity.defId;
      copies.set(key, Math.min(5, (copies.get(key) ?? 0) + 1));
    }
  }
  for (const source of sources) {
    if (!source.aura.networkScalePerCopyPct) continue;
    const count = copies.get(source.entity.ownerId + ':' + source.entity.defId)!;
    source.scale += (count - 1) * source.aura.networkScalePerCopyPct;
  }
  return sources;
}

function spatialBonus(sources: readonly Source[]): BuildingAuraBonus {
  return (target, effect) => {
    let best = 0;
    for (const source of sources) {
      const amount = source.aura[effect];
      if (amount && source.entity.ownerId === target.ownerId && distanceSq(source.entity, target) <= source.radiusSq) {
        best = Math.max(best, scaled(source, amount));
      }
    }
    return best;
  };
}

/** Snapshot queries must never pay income, heal units or generate a spawn. */
export function computeBuildingAuraBonus(engine: SimEngine): BuildingAuraBonus {
  if (!engine.entities.roster.auraBuildings.length) return noBonus;
  return spatialBonus(collectSources(engine));
}

interface Body extends Vec2i {
  halfX: number;
  halfY: number;
  radius: number;
}

function body(point: Vec2i, def: EntityDef): Body {
  const fp = def.footprint;
  if (fp.shape === 'grid') return { x: point.x, y: point.y, radius: 0,
    halfX: (fp.tilesX ?? 1) * MILLI_TILE / 2, halfY: (fp.tilesY ?? 1) * MILLI_TILE / 2 };
  const animal = def.tags.includes('herdable') || def.tags.includes('huntable');
  return { x: point.x, y: point.y, halfX: 0, halfY: 0, radius: Math.max(fp.radiusMilli ?? 300, animal ? 380 : 0) };
}

function overlaps(a: Body, b: Body): boolean {
  const dx = Math.abs(a.x - b.x) - a.halfX - b.halfX;
  const dy = Math.abs(a.y - b.y) - a.halfY - b.halfY;
  const gap = a.radius + b.radius;
  if (gap === 0) return dx < 0 && dy < 0;
  return Math.max(0, dx) ** 2 + Math.max(0, dy) ** 2 < gap ** 2;
}

// Some stationary resources (notably fish) never stamp the navigation grid.
// Index their centres for the rare spawn pulse, then apply the precise footprint test.
interface StaticBodies {
  version: number;
  grid: SpatialHashGrid;
  maxExtent: number;
}
const staticBodies = new WeakMap<SimEngine, StaticBodies>();

function resourceBodies(engine: SimEngine): StaticBodies {
  const version = engine.entities.staticResourceVersion;
  const cached = staticBodies.get(engine);
  if (cached && cached.version === version) return cached;
  const grid = new SpatialHashGrid();
  let maxExtent = 0;
  for (const node of engine.entities.roster.liveStaticResources) {
    const shape = body(node, engine.getDefForEntity(node));
    grid.insertOrUpdate(node.id, node.x, node.y);
    maxExtent = Math.max(maxExtent, shape.radius, shape.halfX, shape.halfY);
  }
  const result = { version, grid, maxExtent };
  staticBodies.set(engine, result);
  return result;
}

function spawnNearby(engine: SimEngine, source: Source, defId: string, maxPopCap: number,
  analytics?: MatchAnalyticsTracker): void {
  const def = source.owner.resolvedDefs.get(defId)!;
  const fp = def.footprint;
  const w = fp.tilesX ?? 1, h = fp.tilesY ?? 1;
  const offsetX = w * MILLI_TILE / 2, offsetY = h * MILLI_TILE / 2;
  const cx = milliToTile(source.entity.x - offsetX), cy = milliToTile(source.entity.y - offsetY);
  // Include farms, units and earlier spawns in this pulse; these do not stamp the navigation grid.
  const occupied = engine.entities.roster.liveActors.filter(present).map(e => body(e, engine.getDefForEntity(e)));
  const resources = resourceBodies(engine);
  let best: Vec2i | undefined;
  let bestSq = Infinity;
  const limit = Math.max(engine.nav.width, engine.nav.height);
  for (let ring = 0; ring <= limit; ring++) {
    for (let y = Math.max(0, cy - ring); y <= Math.min(engine.nav.height - h, cy + ring); y++) {
      for (let x = Math.max(0, cx - ring); x <= Math.min(engine.nav.width - w, cx + ring); x++) {
        if (Math.max(Math.abs(x - cx), Math.abs(y - cy)) !== ring) continue;
        const p = body({ x: x * MILLI_TILE + offsetX, y: y * MILLI_TILE + offsetY }, def);
        const sq = distanceSq(p, source.entity);
        if (sq >= bestSq) continue;
        if (fp.shape === 'grid') {
          if (!engine.nav.canPlaceBuilding(x, y, w, h, fp.placementRule)) continue;
        } else if (!clearSweep(engine.nav, p, p, { mask: fp.passabilityMask, team: source.owner.team, radius: p.radius })) continue;
        if (occupied.some(other => overlaps(p, other))) continue;
        const radius = Math.max(p.halfX, p.halfY, p.radius) + resources.maxExtent;
        if (resources.grid.queryRadius(p.x, p.y, radius).some(id => {
          const node = engine.entities.get(id)!;
          return present(node) && overlaps(p, body(node, engine.getDefForEntity(node)));
        })) continue;
        best = { x, y };
        bestSq = sq;
      }
    }
    // Every unvisited tile centre is at least this far away on one axis.
    if (bestSq <= (ring * MILLI_TILE) ** 2) break;
  }
  if (!best) return;
  engine.spawnEntityAtTile(defId, source.owner.playerId, best.x, best.y, true);
  source.owner.population += def.populationCost;
  source.owner.populationCap = Math.min(maxPopCap, source.owner.populationCap + def.populationProvided);
  analytics?.recordPopulation(source.owner.playerId, source.owner.population);
}

function pulseEconomy(engine: SimEngine, source: Source, healing: Map<SimEntity, number>): void {
  const { entity, owner, aura } = source;
  const passiveGold = scaled(source, aura.passiveGoldPer40Ticks);
  if (!aura.goldPerNearbyDistinctBuilding && !aura.goldPerNearbyHouse && !aura.shipRepairPerInterval &&
      !aura.buildingHealPerInterval && !aura.infantryHealPerInterval) {
    owner.resources.gold += passiveGold;
    return;
  }
  const distinct = new Set<string>();
  let houses = 0;
  for (const target of engine.entities.roster.liveActors) {
    if (target.ownerId !== entity.ownerId || !present(target) || distanceSq(target, entity) > source.radiusSq) continue;
    const def = engine.getDefForEntity(target);
    if (target !== entity && def.kind === 'building' && target.isComplete) {
      distinct.add(target.defId);
      if (def.tags.includes('house')) houses++;
    }
    if (target.hp >= target.maxHp) continue;
    const heal = def.kind === 'building' ? aura.buildingHealPerInterval :
      def.tags.includes('ship') ? aura.shipRepairPerInterval :
      def.kind === 'unit' && def.tags.includes('infantry') ? aura.infantryHealPerInterval : 0;
    if (heal) healing.set(target, Math.max(healing.get(target) ?? 0, scaled(source, heal)));
  }
  const gold = passiveGold +
    Math.min(10, scaled(source, distinct.size * (aura.goldPerNearbyDistinctBuilding ?? 0))) +
    Math.min(10, scaled(source, houses * (aura.goldPerNearbyHouse ?? 0)));
  owner.resources.gold += gold;
}

function belowSpawnCap(engine: SimEngine, source: Source, defId: string): boolean {
  const cap = source.aura.spawnMaxNearby;
  if (cap === undefined) return true;
  if (cap === 0) return false;
  let count = 0;
  const matches = (e: SimEntity) => e.defId === defId && !e.resourceFelled && present(e) &&
    distanceSq(e, source.entity) <= source.radiusSq;
  for (const e of engine.entities.roster.liveActors) {
    if (matches(e) && ++count >= cap) return false;
  }
  // Extension packs may spawn a stationary resource. Animals and buildings are already actors.
  const def = engine.registry.getEntity(defId);
  if (def.kind === 'resource' && !def.wildlifeBehavior) {
    const { x, y } = source.entity;
    for (const id of resourceBodies(engine).grid.queryRadius(x, y, source.aura.radiusTiles * MILLI_TILE)) {
      if (matches(engine.entities.get(id)!) && ++count >= cap) return false;
    }
  }
  return true;
}

/** Emitters are fixed for this phase. Entity-ID order resolves competing spawn sites and caps. */
export function stepBuildingAuras(engine: SimEngine, maxPopCap: number, analytics?: MatchAnalyticsTracker): BuildingAuraBonus {
  if (!engine.entities.roster.auraBuildings.length) return noBonus;
  const sources = collectSources(engine);
  const elapsed = engine.tick + 1;
  let healing: Map<SimEntity, number> | undefined;
  for (const source of sources) {
    const { aura, owner } = source;
    if (aura.prestigePer60Ticks && elapsed % 60 === 0) addPrestige(owner, scaled(source, aura.prestigePer60Ticks));
    const pulse = elapsed % 40 === 0 && (aura.infantryHealPerInterval || aura.buildingHealPerInterval || aura.shipRepairPerInterval ||
      aura.passiveGoldPer40Ticks || aura.goldPerNearbyDistinctBuilding || aura.goldPerNearbyHouse);
    const spawn = aura.spawnIntervalTicks && elapsed % aura.spawnIntervalTicks === 0 && aura.spawnEntityDefId;
    if (!pulse && !spawn) continue;
    if (pulse) pulseEconomy(engine, source, healing ??= new Map());
    if (spawn && belowSpawnCap(engine, source, spawn)) {
      spawnNearby(engine, source, spawn, maxPopCap, analytics);
    }
  }
  if (healing) for (const [target, amount] of healing) target.hp = Math.min(target.maxHp, target.hp + amount);
  return spatialBonus(sources);
}
