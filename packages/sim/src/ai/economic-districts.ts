import type { BuildingAuraDef, EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

type Effect = 'farmBonusPct' | 'farmGoldPerDeposit' | 'militaryTrainPct' | 'miningGatherPct';
type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const complete = (e: Unit): boolean => (e.constructionProgress ?? 1) >= 1;
const militaryYard = (d: EntityDef): boolean => d.tags.includes('military') && !!d.production?.trainableIds.length;
const mineral = (d: EntityDef): boolean => d.resourceNode?.resourceType === 'gold' || d.resourceNode?.resourceType === 'stone';

interface Zone { point: Unit; radiusSq: number; effect: Effect; amount: number }
interface Beneficiary { point: Unit; gain: number }

/** Spatial bonuses take the strongest emitter of each kind. The conventional
 * mill and smith influences also participate in their respective maxima. */
function zones(frame: AIFrame, nextCopy?: string): Zone[] {
  const result: Zone[] = [];
  const copies = new Map<string, number>();
  for (const e of frame.own) if (complete(e) && frame.defs.get(e.defId)?.buildingAura?.networkScalePerCopyPct) {
    copies.set(e.defId, Math.min(5, 1 + (copies.get(e.defId) ?? 0)));
  }
  if (nextCopy) copies.set(nextCopy, Math.min(5, 1 + (copies.get(nextCopy) ?? 0)));
  for (const e of frame.own) {
    const d = frame.defs.get(e.defId);
    if (!d || !complete(e) || d.kind !== 'building') continue;
    const aura = d.buildingAura;
    if (!aura) {
      if (d.dropOffResources?.includes('food')) result.push({ point: e, radiusSq: 4500 ** 2, effect: 'farmBonusPct', amount: 15 });
      if (d.tags.includes('tech')) result.push({ point: e, radiusSq: 4500 ** 2, effect: 'militaryTrainPct', amount: 20 });
      continue;
    }
    const scale = 100 + ((copies.get(d.id) ?? 1) - 1) * (aura.networkScalePerCopyPct ?? 0);
    for (const effect of ['farmBonusPct', 'farmGoldPerDeposit', 'militaryTrainPct', 'miningGatherPct'] as const) {
      if (aura[effect]) result.push({ point: e, effect, radiusSq: (aura.radiusTiles * 1000) ** 2, amount: Math.trunc(aura[effect] * scale / 100) });
    }
  }
  return result;
}

function strongest(zones: Zone[], at: Vec2i, effect: Effect): number {
  let best = 0;
  for (const zone of zones) {
    if (zone.effect === effect && zone.amount > best && sq(zone.point, at) <= zone.radiusSq) best = zone.amount;
  }
  return best;
}

export function harvestBenefits(frame: AIFrame): (node: Unit, d: EntityDef) => number {
  const existing = zones(frame);
  return (node, d) => d.resourceNode?.isFarm ? strongest(existing, node, 'farmBonusPct') :
    mineral(d) ? strongest(existing, node, 'miningGatherPct') : 0;
}

function gainFor(aura: BuildingAuraDef, effect: Effect, at: Unit, existing: Zone[], scale: number): number {
  return Math.max(0, Math.trunc((aura[effect] ?? 0) * scale / 100) - strongest(existing, at, effect));
}

/** Compile expected beneficiaries once per build decision, outside the tile search. */
export function districtPlacement(frame: AIFrame, def: EntityDef) {
  const existing = zones(frame, def.buildingAura?.networkScalePerCopyPct ? def.id : undefined);
  const foodDrop = !def.production?.canAdvanceAge && def.dropOffResources?.includes('food');
  const aura: BuildingAuraDef | undefined = def.buildingAura ?? (foodDrop || def.tags.includes('tech') ? {
    radiusTiles: 4, farmBonusPct: foodDrop ? 15 : 0, militaryTrainPct: def.tags.includes('tech') ? 20 : 0,
  } : undefined);
  const owned = frame.own.filter(e => frame.defs.get(e.defId)?.kind === 'building');
  const farm = !!def.resourceNode?.isFarm, yard = militaryYard(def);
  const effects = existing.filter(z => (farm && (z.effect === 'farmBonusPct' || z.effect === 'farmGoldPerDeposit')) ||
    (yard && z.effect === 'militaryTrainPct'));
  const destinations = owned.filter(e => {
    const other = frame.defs.get(e.defId)!;
    return def.tags.includes('market') && other.tags.includes('market') && (aura?.isDomesticTradeHub || other.buildingAura?.isDomesticTradeHub);
  });
  const benefits: Beneficiary[] = [];
  const copies = owned.filter(e => e.defId === def.id && complete(e)).length;
  const scale = 100 + Math.min(4, copies) * (aura?.networkScalePerCopyPct ?? 0);
  if (aura) for (const e of [...owned, ...frame.view.visibleResources]) {
    const other = frame.defs.get(e.defId);
    if (!other) continue;
    let gain = 0;
    if (other.resourceNode?.isFarm && e.ownerId === frame.view.playerId) {
      gain += gainFor(aura, 'farmBonusPct', e, existing, scale) + 5 * gainFor(aura, 'farmGoldPerDeposit', e, existing, scale);
    }
    if (other.kind === 'building' && e.ownerId === frame.view.playerId) {
      if (militaryYard(other)) gain += 2 * gainFor(aura, 'militaryTrainPct', e, existing, scale);
      if (other.tags.includes('house')) gain += 8 * (aura.goldPerNearbyHouse ?? 0);
      if (!complete(e)) gain += aura.buildSpeedPct ?? 0;
      if (e.hp < e.maxHp) gain += aura.buildingHealPerInterval ?? 0;
    }
    if (mineral(other) && (e.resourceRemaining ?? 0) > 0) gain += gainFor(aura, 'miningGatherPct', e, existing, scale);
    if (gain > 0) benefits.push({ point: e, gain });
  }
  const radiusSq = def.buildingAura ? (def.buildingAura.radiusTiles * 1000) ** 2 : 4500 ** 2;
  const mills = farm ? owned.filter(e => complete(e) && frame.defs.get(e.defId)?.dropOffResources?.length === 1 &&
    frame.defs.get(e.defId)?.dropOffResources?.includes('food')) : [];
  const goldCenters = owned.filter(e => {
    const other = frame.defs.get(e.defId)!.buildingAura;
    return other && ((def.tags.includes('house') && other.goldPerNearbyHouse) || other.goldPerNearbyDistinctBuilding);
  });
  const distinct = aura?.goldPerNearbyDistinctBuilding ? owned : [];
  const siblings = frame.profile && (aura?.networkScalePerCopyPct || aura?.spawnMaxNearby) ?
    owned.filter(e => e.defId === def.id) : [];
  const anchors: Unit[] = [];
  const beneficiaries = benefits.sort((a, b) => b.gain - a.gain || a.point.id - b.point.id);
  for (const e of [...effects.map(z => z.point), ...beneficiaries.map(v => v.point), ...goldCenters, ...destinations]) {
    if (anchors.length < 6 && anchors.every(other => sq(other, e) >= 8000 ** 2)) anchors.push(e);
  }
  function value(at: Vec2i): number {
    let score = farm ? strongest(effects, at, 'farmBonusPct') + 5 * strongest(effects, at, 'farmGoldPerDeposit') : 0;
    if (mills.some(mill => sq(mill, at) <= 4500 ** 2)) score += 3;
    if (yard) score += strongest(effects, at, 'militaryTrainPct');
    for (const b of benefits) if (sq(b.point, at) <= radiusSq) score += b.gain;
    for (const center of goldCenters) {
      const other = frame.defs.get(center.defId)!.buildingAura!;
      if (sq(center, at) > (other.radiusTiles * 1000) ** 2) continue;
      if (def.tags.includes('house')) score += 8 * (other.goldPerNearbyHouse ?? 0);
      if (other.goldPerNearbyDistinctBuilding && !owned.some(e => e.defId === def.id && sq(e, center) <= (other.radiusTiles * 1000) ** 2)) {
        score += 8 * other.goldPerNearbyDistinctBuilding;
      }
    }
    if (distinct.length) {
      const kinds = new Set(distinct.filter(e => sq(e, at) <= radiusSq).map(e => e.defId));
      score += 8 * Math.min(10, kinds.size * aura!.goldPerNearbyDistinctBuilding!);
    }
    // Adjacent pastures share a local livestock cap. A network likewise earns
    // its global multiplier everywhere, so extend the next circle to new ground.
    if (siblings.length) {
      const separation = siblings.reduce((d, e) => Math.min(d, sq(at, e)), Infinity);
      score += Math.trunc(24 * Math.min(radiusSq * 2, separation) / (radiusSq * 2 || 1));
    }
    // Route gold scales with distance. Select a longer observed, safe leg;
    // own vision and worker travel still constrain both new endpoints.
    let route = 0;
    for (const market of destinations) if (frame.safeLeg(at, market)) {
      route = Math.max(route, Math.min(90, Math.trunc(sq(at, market) / 2_000_000)));
    }
    return score + route;
  }
  return { anchors, value };
}

/** A new cistern increases all existing copies' strength even when their circles
 * do not overlap. Space extensions towards productive districts as the town grows. */
export function networkExtension(frame: AIFrame): EntityDef | undefined {
  if (!frame.rules.microDepth) return;
  for (const def of frame.buildings) {
    if (!def.cost || !def.buildingAura?.networkScalePerCopyPct || !frame.budget.canAfford(def.cost)) continue;
    if (frame.profile && def.id === frame.uniqueBuilding) continue; // Managed by the civilization's district plan.
    const copies = frame.own.filter(e => e.defId === def.id);
    if (!copies.length || copies.length >= 5 || !copies.every(complete) || frame.workers.length < 5 * (copies.length + 1)) continue;
    const sites = [...frame.own, ...frame.view.visibleResources].filter(e => {
      const d = frame.defs.get(e.defId);
      return d && (d.resourceNode?.isFarm || militaryYard(d) || (mineral(d) && (e.resourceRemaining ?? 0) > 0));
    });
    if (sites.length >= 2 * copies.length) return def;
  }
}
