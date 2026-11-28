import { describe, expect, it } from 'vitest';
import { AGE_ORDER, type CivilizationDef, type EntityDef, type StatModifier, type TechDef } from '@empire/contracts';
import { ContentRegistry } from '@empire/data';
import { SimEngine } from '../../sim/src/engine.js';
import { BASE_CONTENT_PACK as base } from '../src/packs/base/index.js';
import { M23_BUILDING_TECHS } from '../src/packs/base/m23-building-techs.js';
import { M23_LANDMARK_CIV_TECHS } from '../src/packs/base/m23-landmark-civ-techs.js';

const additions = [...M23_BUILDING_TECHS, ...M23_LANDMARK_CIV_TECHS];
const registry = new ContentRegistry([base]);
const landmarks = ['landmark_feudal_eco', 'landmark_feudal_mil', 'landmark_castle_eco', 'landmark_castle_mil',
  'landmark_imperial_eco', 'landmark_imperial_mil'];
const focusBuildings = ['outpost', 'watch_tower', 'keep_tower', 'stone_bastion', 'harbor_fort', 'house',
  'treasury_vault', 'war_camp', 'wonder', ...landmarks, 'aqueduct_cistern', 'iron_rail_depot', 'jousting_arena',
  'madrasa_dome', 'obsidian_forge', 'pagoda_beacon', 'runestone_circle'];

function expectUnique(items: readonly { id: string }[]) {
  const seen = new Set<string>();
  for (const { id } of items) {
    expect(seen.has(id), 'duplicate ' + id).toBe(false);
    seen.add(id);
  }
}

function ownsHost(civ: CivilizationDef, id: string): boolean {
  const owner = base.civilizations.find(c => c.uniqueBuildingId === id || c.extraUniqueBuildingIds?.includes(id));
  return !civ.disabledEntityIds.includes(id) && (!owner || owner.id === civ.id);
}

function checkChain(civ: CivilizationDef, tech: TechDef, path: string[] = []): void {
  const trace = civ.id + ' / ' + [...path, tech.id].join(' → ');
  expect(path, trace).not.toContain(tech.id);
  expect(civ.disabledTechIds, trace).not.toContain(tech.id);
  expect(base.civilizations.some(c => c.id !== civ.id && c.uniqueTechIds.includes(tech.id)), trace).toBe(false);
  expect(tech.researchedAtIds.some(host => ownsHost(civ, host)), trace).toBe(true);
  for (const id of tech.requiresTechIds) {
    const parent = registry.getTech(id);
    expect(AGE_ORDER.indexOf(parent.age), trace).toBeLessThanOrEqual(AGE_ORDER.indexOf(tech.age));
    checkChain(civ, parent, [...path, tech.id]);
  }
}

function matches(def: EntityDef, target: StatModifier['target']) {
  return (!target.defIds?.length || target.defIds.includes(def.id)) &&
    (!target.tags || target.tags.every(tag => def.tags.includes(tag))) &&
    !target.notTags?.some(tag => def.tags.includes(tag));
}

function physicalStat(def: EntityDef, stat: string): number | undefined {
  const path = stat.replace(/^combat\.primaryAttack\./, 'combat.weapons.0.damageByClass.')
    .replace(/^combat\.primaryMaxRangeMilli$/, 'combat.weapons.0.maxRangeMilli');
  let value: unknown = def;
  for (const key of path.split('.')) {
    if (!value || typeof value !== 'object') return;
    value = Reflect.get(value, key);
  }
  return typeof value === 'number' ? value : undefined;
}

// Two modifiers can affect the same stat on the same entity (e.g. beacon vision).
// Give each its own research toggle to measure it through the real stat resolver.
const probes = additions.flatMap(tech => tech.modifiers.filter(m => m.stat !== 'garrison.capacity')
  .map(mod => ({ ...tech, id: 'probe_' + mod.id, modifiers: [mod] })));
const isolated = new ContentRegistry([{ ...base, techs: [...base.techs, ...probes] }]);

describe('M23 building research', () => {
  it('registers both waves once, with globally unique tech, modifier and hook IDs', () => {
    expect(M23_BUILDING_TECHS).toHaveLength(28);
    expect(M23_LANDMARK_CIV_TECHS).toHaveLength(22);
    expectUnique(additions);
    expectUnique(base.techs);
    const groups = [...base.techs, ...base.civilizations, ...base.ages.flatMap(a => a.branches),
      ...base.doctrines, ...base.economicPolicies];
    expectUnique(groups.flatMap(g => g.modifiers));
    expectUnique([...base.techs, ...base.civilizations].flatMap(g => g.hooks));
    for (const tech of additions) {
      expect(registry.getTech(tech.id)).toEqual(tech);
      expect(tech.modifiers.length, tech.id).toBeGreaterThan(0);
      for (const hook of tech.hooks) {
        const source = hook.params.withinAuraOf;
        if (typeof source === 'string') expect(registry.getEntity(source).buildingAura?.radiusTiles, hook.id).toBeGreaterThan(0);
        const tag = hook.params.tagFilter ?? hook.params.healAllyTag;
        if (typeof tag === 'string') expect(base.entities.some(d => d.tags.includes(tag)), hook.id).toBe(true);
      }
    }
  });

  it('publishes research on all 22 focus buildings and five existing facilities', () => {
    const ids = new Set(additions.map(t => t.id));
    const menu = (id: string) => registry.getEntity(id).production?.researchableIds ?? [];
    for (const id of [...focusBuildings, 'dock', 'siege_workshop', 'town_center', 'monastery', 'ovoo_pasture']) {
      const assigned = additions.filter(t => t.researchedAtIds.includes(id)).map(t => t.id);
      expect(assigned.length, id).toBeGreaterThan(0);
      expect(menu(id).slice(-assigned.length), id).toEqual(assigned);
    }
    expect(menu('madrasa_dome').slice(0, 2)).toEqual(['masonry', 'ballistics']);
    for (const id of landmarks) expect(menu(id).filter(key => ids.has(key)), id).toHaveLength(2);
    const dockAges = menu('dock').filter(key => ids.has(key)).map(key => registry.getTech(key).age);
    expect(dockAges).toEqual(expect.arrayContaining(['dark', 'feudal']));
    for (const tech of additions) {
      expect(tech.researchedAtIds.length, tech.id).toBeGreaterThan(0);
      for (const host of tech.researchedAtIds) {
        expect(registry.getEntity(host).kind).toBe('building');
        expect(menu(host).filter(id => id === tech.id), host + ' / ' + tech.id).toHaveLength(1);
      }
    }
  });

  it.each(base.civilizations)('has reachable, acyclic prerequisites for every legal host in $id', civ => {
    for (const tech of additions) {
      if (tech.researchedAtIds.some(id => ownsHost(civ, id))) checkChain(civ, tech);
    }
  });

  it.each(probes)('applies $id to its physical stat', probe => {
    const mod = probe.modifiers[0]!;
    const civ = base.civilizations.find(c => probe.researchedAtIds.some(id => ownsHost(c, id)))!;
    const active = new Set([probe.id]);
    let changed = 0;
    for (const id of mod.target.defIds ?? []) expect(isolated.entities.has(id), id).toBe(true);
    for (const def of base.entities) {
      if (!matches(def, mod.target)) continue;
      const before = physicalStat(isolated.resolveEntityDef(def.id, civ.id, probe.age, new Set()), mod.stat);
      const after = physicalStat(isolated.resolveEntityDef(def.id, civ.id, probe.age, active), mod.stat);
      if (before === undefined && after === undefined) continue;
      const current = before ?? 0;
      const next = mod.op === 'add' ? current + mod.value : mod.op === 'mul' ? current * mod.value : mod.value;
      const scale = mod.stat === 'gatherer.buildPowerPerTick' ? 1000 : 1;
      const expected = Math.round(next * scale) / scale;
      expect(after, def.id + ' / ' + mod.stat).toBe(mod.stat === 'trainTicks' ? Math.max(1, expected) : expected);
      if (expected !== current) changed++;
    }
    expect(changed, mod.id).toBeGreaterThan(0);
  });

  it('applies all four garrison upgrades on research completion in the simulation', () => {
    // Only shorten the research timer; the command, prerequisites, cost and completion path are real.
    const rules = new ContentRegistry([{ ...base, techs: base.techs.map(t => ({ ...t, researchTicks: 1 })) }]);
    const sim = new SimEngine(rules, { seed: 204, startingAge: 'imperial', startingResourcesMode: 'deathmatch',
      players: [{ playerId: 0, civId: 'aurelian_empire', name: 'A', team: 0, colorIndex: 0, isAI: false }],
      map: { formatVersion: 1, id: 'm23', name: 'M23', templateId: 'open_plains', seed: 204, width: 24, height: 24,
        terrain: Array(24 * 24).fill('grass'), elevation: Array(24 * 24).fill(0), playerStarts: [], placements: [], triggers: [] } });
    const player = sim.players.get(0)!;
    const capacity = (id: string) => player.resolvedDefs.get(id)!.garrison!.capacity;
    const cases = [
      ['village_militia_levy', 'town_center', 5, ['town_center']],
      ['fortified_casemates', 'keep_tower', 4, ['keep_tower', 'stone_bastion', 'theodosian_bastion']],
      ['coastal_chain_boom', 'harbor_fort', 4, ['harbor_fort']],
      ['ironclad_rams', 'siege_workshop', 2, ['battering_ram']],
    ] as const;
    const capacityTechs = additions.filter(t => t.modifiers.some(m => m.stat === 'garrison.capacity'));
    expect(capacityTechs.map(t => t.id).sort()).toEqual(cases.map(([id]) => id).sort());
    for (const [index, [id, host, increase, targets]] of cases.entries()) {
      const building = sim.spawnEntityAtTile(host, 0, 1 + 5 * index, 2, true);
      const research = (techId: string) => sim.step([{ type: 'research', playerId: 0, buildingId: building.id, techId }]);
      for (const pre of rules.getTech(id).requiresTechIds) research(pre);
      const before = targets.map(capacity);
      research(id);
      expect(player.researchedTechIds.has(id), id).toBe(true);
      expect(targets.map(capacity), id).toEqual(before.map(n => n + increase));
    }
  });

  it('keeps identity armor, organ-gun channels and heavy cavalry armor isolated', () => {
    for (const tech of additions) {
      for (const mod of tech.modifiers) {
        if (mod.stat.startsWith('health.armorByClass.')) {
          expect(['melee', 'pierce', 'fire'], mod.id).toContain(mod.stat.split('.')[2]);
        }
      }
    }
    const resolve = (id: string, ...techs: string[]) => registry.resolveEntityDef(id, 'aegis_kingdom', 'imperial', new Set(techs));
    const damage = (id: string, ...techs: string[]) => resolve(id, ...techs).combat!.weapons[0]!.damageByClass;
    const shrapnel = 'shrapnel_canisters';
    const gun = damage('organ_gun');
    expect(damage('organ_gun', shrapnel)).toEqual({ ...gun, pierce: (gun.pierce ?? 0) + 2, infantry: (gun.infantry ?? 0) + 4 });
    for (const id of ['mangonel', 'bombard_cannon']) {
      expect(damage(id, shrapnel)).toEqual({ ...damage(id), melee: damage(id).melee! + 10 });
    }
    for (const unit of base.entities.filter(d => d.tags.includes('heavy_cavalry'))) {
      const after = resolve(unit.id, 'chivalric_tournaments', 'royal_war_college', 'lionheart_cavalry_drills');
      expect(after.health!.armorByClass, unit.id).toEqual(resolve(unit.id).health!.armorByClass);
    }
  });
});
