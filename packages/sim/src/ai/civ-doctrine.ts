import type { CivAIProfile, CivilizationDef, EntityDef, StatModifier } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { uniqueBuildingIds } from './ai-context.js';

const bounded = (n: number, low = 0) => Math.max(low, Math.min(100, n));
const byScore = (scores: Map<string, number>) => [...scores]
  .sort(([a, x], [b, y]) => y - x || (a < b ? -1 : a > b ? 1 : 0)).map(([tag]) => tag);

function doctrineFor(registry: ContentRegistry, units: EntityDef[], trade: number, fortify: number,
  usesSiege: boolean): string | undefined {
  let best: string | undefined, bestScore = 0;
  for (const doc of registry.doctrines.values()) {
    let score = Math.trunc(doc.tradeYieldPct * Math.max(0, trade - 50) / 12) +
      doc.fortRepairPer40Ticks * Math.max(0, fortify - 55);
    for (const mod of doc.modifiers) {
      const match = (def: EntityDef) => (!mod.target.defIds?.length || mod.target.defIds.includes(def.id)) &&
        (!mod.target.tags || mod.target.tags.every(t => def.tags.includes(t))) &&
        !mod.target.notTags?.some(t => def.tags.includes(t));
      if (units.some(match)) score += 12;
      if (usesSiege && mod.target.tags?.includes('siege')) score += 18;
    }
    if (score > bestScore || (score === bestScore && best !== undefined && doc.id < best)) {
      best = doc.id;
      bestScore = score;
    }
  }
  return best;
}

const discounted = (mod: StatModifier) =>
  (mod.op === 'mul' && mod.value < 1) || (mod.op === 'add' && mod.value < 0);

/** Called once per advanced seat. An authored plan is authoritative. For other
 * packs, combine economic opportunities, roster restrictions and actual bonuses.
 * A mixed farm/trade civilization can therefore benefit from both opportunities. */
export function resolveCivDoctrine(civ: CivilizationDef, registry: ContentRegistry): CivAIProfile {
  if (civ.aiProfile) return civ.aiProfile;
  const blocked = new Set(civ.disabledEntityIds);
  const ownUnitIds = new Set([civ.uniqueUnitId, ...(civ.extraUniqueUnitIds ?? []), ...Object.values(civ.replacesEntities)]);
  const units = [...registry.entities.values()].filter(d => d.kind === 'unit' && !d.gatherer &&
    !blocked.has(d.id) && (!d.tags.includes('unique') || ownUnitIds.has(d.id)));
  const signatures = units.filter(u => ownUnitIds.has(u.id));
  const buildings = uniqueBuildingIds(civ).map(id => registry.entities.get(id))
    .filter((d): d is EntityDef => !!d && !blocked.has(d.id));
  const trains = (building: EntityDef, tag: string) => building.production?.trainableIds.some(id =>
    !blocked.has(id) && registry.entities.get(id)?.tags.includes(tag));
  const military = new Map<string, number>(), counters = new Map<string, number>();
  const add = (scores: Map<string, number>, tag: string, gain: number) => {
    if (units.some(u => u.tags.includes(tag))) scores.set(tag, (scores.get(tag) ?? 0) + gain);
  };
  for (const u of signatures) {
    for (const tag of u.tags) {
      if (!['unit', 'military', 'unique', 'melee'].includes(tag)) add(military, tag, tag === 'ranged' ? 3 : 8);
    }
  }
  const p: CivAIProfile = {
    playstyleName: buildings[0]?.displayName ?? '均衡发展',
    powerSpikeAge: signatures.find(u => u.id === civ.uniqueUnitId)?.age ?? 'castle',
    aggression: 45, boomBias: 45, tradeBias: 25, fortifyBias: 40, forwardBuildBias: 20,
    raidHarassWeight: 30, uniqueBuildingTargetCount: 1,
    ageUpFocus: { feudal: 'economy', castle: 'military', imperial: 'military' },
    preferredUnitTags: [], avoidUnitTags: [], counterPriorityTags: [],
    ecoPriorityWeights: { food: 55, wood: 31, gold: 19, stone: 6 },
  };
  const eco = p.ecoPriorityWeights;
  for (const mod of civ.modifiers) {
    for (const tag of mod.target.tags ?? []) {
      if (tag.startsWith('anti_') && mod.stat.startsWith('cost.') && discounted(mod)) {
        add(counters, tag, 20);
        add(military, tag, 16);
      }
      if ((mod.stat.startsWith('combat.') || mod.stat.startsWith('health.') || mod.stat === 'locomotion.speedMilliPerTick') &&
          ((mod.op === 'mul' && mod.value > 1) || (mod.op === 'add' && mod.value > 0))) {
        if (units.some(u => !!u.combat && u.tags.includes(tag))) add(military, tag, 4);
      }
    }
    if (mod.op === 'mul' && mod.value > 1) {
      for (const k of ['food', 'wood', 'gold', 'stone'] as const) {
        if (mod.stat === 'gatherer.gatherPerTickMilli.' + k) eco[k] += Math.round((mod.value - 1) * 30);
      }
    }
  }
  const siege = military.has('siege');
  if (buildings.some(d => d.buildingAura?.farmGoldPerDeposit)) {
    p.boomBias += 23;
    p.fortifyBias += 10;
    eco.food += 20;
    eco.wood += 7;
    if (buildings.some(d => trains(d, 'heavy_cavalry'))) add(military, 'heavy_cavalry', 12);
  }
  const pasture = buildings.find(d => {
    const id = d.buildingAura?.spawnEntityDefId;
    const spawn = id && registry.entities.get(id);
    return spawn && (spawn.resourceNode || spawn.tags.includes('herdable'));
  });
  if (pasture) {
    p.uniqueBuildingTargetCount = 2;
    p.aggression += 26;
    p.raidHarassWeight += 34;
    p.powerSpikeAge = pasture.age;
    eco.food += 8;
    eco.wood += 6;
  }
  if (buildings.some(d => d.buildingAura?.goldPerNearbyDistinctBuilding)) {
    p.boomBias += 34;
    eco.wood += 17;
    eco.gold += 8;
    p.ageUpFocus.castle = 'economy';
  }
  if (buildings.some(d => d.buildingAura?.isDomesticTradeHub)) {
    p.boomBias += 25;
    p.tradeBias += 55;
    eco.wood += 15;
    p.ageUpFocus.castle = 'economy';
    if (buildings.some(d => trains(d, 'camel'))) add(military, 'camel', 15);
  }
  if (buildings.some(d => d.buildingAura?.networkScalePerCopyPct)) {
    p.uniqueBuildingTargetCount = 4;
    p.boomBias += 26;
    p.fortifyBias += 40;
    eco.wood += 12;
    eco.stone += 14;
    p.ageUpFocus.castle = 'economy';
  }
  const shrine = buildings.find(d => d.buildingAura?.prestigePer60Ticks && trains(d, 'monk'));
  if (shrine) {
    p.aggression += 14;
    p.raidHarassWeight += 24;
    eco.gold += 14;
    p.powerSpikeAge = shrine.age;
    add(military, 'monk', 12);
    add(counters, 'monk', 15);
  }
  if (buildings.some(d => d.buildingAura?.miningGatherPct) && siege) {
    p.fortifyBias += 40;
    p.boomBias += 18;
    eco.stone += 29;
    eco.gold += 11;
    add(military, 'siege', 18);
    add(military, 'gunpowder', 18);
    add(counters, 'anti_siege', 8);
  }
  if (civ.disabledEntityIds.some(id => registry.entities.get(id)?.tags.includes('wall'))) {
    p.raidHarassWeight += 18;
    p.fortifyBias -= 15;
  }
  for (const hook of civ.hooks) {
    const args = hook.params;
    if (typeof args.fieldBuilderTag === 'string' && Array.isArray(args.fieldBuildableTags) && args.fieldBuildableTags.length) {
      p.forwardBuildBias += 70;
      p.aggression += 38;
      p.raidHarassWeight += 22;
      p.powerSpikeAge = 'feudal';
      eco.wood += 13;
      add(military, args.fieldBuilderTag, 14);
    }
    if (hook.event === 'onKill' && args.victimKind === 'building') {
      p.raidHarassWeight += 26;
      p.aggression += 10;
    }
    if (typeof args.tradeBonusGoldPct === 'number' && args.tradeBonusGoldPct > 0) p.tradeBias += 18;
  }
  if (p.aggression >= 70) p.ageUpFocus.feudal = 'military';
  if (p.fortifyBias >= 75 || p.tradeBias >= 70) p.aggression -= 15;
  for (const key of ['aggression', 'boomBias', 'tradeBias', 'fortifyBias', 'forwardBuildBias', 'raidHarassWeight'] as const) {
    p[key] = bounded(p[key]);
  }
  for (const k of ['food', 'wood', 'gold', 'stone'] as const) eco[k] = bounded(eco[k], k === 'stone' ? 0 : 10);
  // Armor-less mounted rosters can still raid with bows. Penalize the heavy
  // shock role specifically, unless the civilization has its own heavy variant.
  const lacksMountedArmor = civ.disabledTechIds.some(id => registry.techs.get(id)?.modifiers.some(mod =>
    mod.stat.startsWith('health.armorByClass.') && mod.target.tags?.includes('cavalry')));
  if (lacksMountedArmor && !signatures.some(u => u.tags.includes('heavy_cavalry'))) p.avoidUnitTags.push('heavy_cavalry');
  for (const tag of ['cavalry', 'camel', 'gunpowder']) {
    if (!units.some(u => u.tags.includes(tag)) && civ.disabledEntityIds.some(id => registry.entities.get(id)?.tags.includes(tag))) {
      p.avoidUnitTags.push(tag);
    }
  }
  for (const u of signatures) for (const tag of u.tags) if (tag.startsWith('anti_')) add(counters, tag, 4);
  for (const tag of ['anti_cavalry', 'anti_archer', 'anti_heavy']) add(counters, tag, 1);
  p.preferredUnitTags = byScore(military).filter(tag => !p.avoidUnitTags.includes(tag));
  p.counterPriorityTags = byScore(counters);
  p.preferredDoctrineId = doctrineFor(registry, signatures, p.tradeBias, p.fortifyBias, siege);
  return p;
}
