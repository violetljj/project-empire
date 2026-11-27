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

/** Bonuses are derived from this phase's positions and diplomacy, with no persistent aura state. */
export function computeInfluenceBonuses(engine: SimEngine, auraBonus = computeBuildingAuraBonus(engine)): Map<EntityId, number> {
  const bonuses = new Map<EntityId, number>();
  const grid = new SpatialHashGrid(5000);
  const buildings: SimEntity[] = [];
  const soldiers = new Set<EntityId>();
  for (const e of engine.entities.roster.actors) {
    if (!engine.players.has(e.ownerId) || !active(e)) continue;
    const def = engine.getDefForEntity(e);
    if (def.kind === 'building') buildings.push(e);
    else if (def.kind === 'unit' && def.tags.includes('military')) soldiers.add(e.id);
    else continue;
    grid.insertOrUpdate(e.id, e.x, e.y);
  }
  const multipliers = new Map([...engine.players.values()].map(p =>
    [p.playerId, Math.round(100 * matchParam(engine, p, 'influenceMultiplier', 1))]));
  const nearby = (e: SimEntity, radius: number) => grid.queryRadius(e.x, e.y, radius)
    .map(id => engine.entities.get(id)!).filter(other => other !== e && inRange(e, other, radius));

  for (const building of buildings) {
    const def = engine.getDefForEntity(building);
    const owner = engine.players.get(building.ownerId)!;
    const pct = multipliers.get(owner.playerId)!;
    if (def.resourceNode?.isFarm) {
      const nearDrop = nearby(building, 4500).some(e => {
        if (e.ownerId !== owner.playerId) return false;
        const neighbor = engine.getDefForEntity(e);
        return !neighbor.buildingAura && neighbor.dropOffResources?.includes('food');
      });
      const bonus = Math.max(nearDrop ? 15 : 0, auraBonus(building, 'farmBonusPct'));
      if (bonus) bonuses.set(building.id, bonus);
    } else if (def.tags.includes('military') && def.production?.trainableIds.length) {
      const nearTech = nearby(building, 4500).some(e => {
        if (e.ownerId !== owner.playerId) return false;
        const neighbor = engine.getDefForEntity(e);
        return !neighbor.buildingAura && neighbor.tags.includes('tech');
      });
      const bonus = Math.max(nearTech ? Math.round(20 * pct / 100) : 0, auraBonus(building, 'militaryTrainPct'));
      if (bonus) bonuses.set(building.id, bonus);
    } else if (def.tags.includes('market')) {
      const houses = nearby(building, 5000).filter(e => e.ownerId === owner.playerId &&
        engine.getDefForEntity(e).tags.includes('house')).length;
      if (houses) bonuses.set(building.id, Math.min(24, 4 * houses));
    }
    if (!def.tags.some(tag => tag === 'castle' || tag === 'tower' || tag === 'town_center')) continue;
    const army = nearby(building, 7000).filter(e => soldiers.has(e.id));
    if (army.some(e => isHostile(owner, engine.players.get(e.ownerId)!))) {
      for (const unit of army) {
        if (unit.ownerId === owner.playerId) bonuses.set(unit.id, Math.round(15 * pct / 100));
      }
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
