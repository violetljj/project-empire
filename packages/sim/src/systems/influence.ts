import { type EntityId, type SimEvent, type Vec2i } from '@empire/contracts';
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

/** Bonuses are derived from this phase's positions and diplomacy, with no persistent aura state. */
export function computeInfluenceBonuses(engine: SimEngine, auraBonus = computeBuildingAuraBonus(engine)): Map<EntityId, number> {
  const bonuses = new Map<EntityId, number>();
  const roster = engine.entities.roster;
  const multipliers = new Map<number, number>();
  for (const p of engine.players.values()) multipliers.set(p.playerId, Math.round(100 * matchParam(engine, p, 'influenceMultiplier', 1)));
  for (const building of roster.buildings) {
    const owner = engine.players.get(building.ownerId);
    if (!owner || !active(building)) continue;
    const def = engine.getDefForEntity(building);
    const pct = multipliers.get(owner.playerId)!;
    if (def.resourceNode?.isFarm) {
      const nearDrop = countFriendly(building, roster.foodDrops, 4500, 1);
      const bonus = Math.max(nearDrop ? 15 : 0, auraBonus(building, 'farmBonusPct'));
      if (bonus) bonuses.set(building.id, bonus);
    } else if (def.tags.includes('military') && def.production?.trainableIds.length) {
      const nearTech = countFriendly(building, roster.techNeighbors, 4500, 1);
      const bonus = Math.max(nearTech ? Math.round(20 * pct / 100) : 0, auraBonus(building, 'militaryTrainPct'));
      if (bonus) bonuses.set(building.id, bonus);
    } else if (def.tags.includes('market')) {
      const houses = countFriendly(building, roster.houses, 5000, 6);
      if (houses) bonuses.set(building.id, 4 * houses);
    }
    if (!def.tags.some(tag => tag === 'castle' || tag === 'tower' || tag === 'town_center')) continue;
    const threatened = roster.militaryUnits.some(unit => {
      if (unit.ownerId === owner.playerId || !active(unit) || !inRange(building, unit, 7000)) return false;
      const other = engine.players.get(unit.ownerId);
      return other && isHostile(owner, other);
    });
    if (threatened) {
      for (const unit of roster.militaryUnits) {
        if (unit.ownerId === owner.playerId && active(unit) && inRange(building, unit, 7000)) {
          bonuses.set(unit.id, Math.round(15 * pct / 100));
        }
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
