import { describe, expect, it } from 'vitest';
import { AGE_ORDER, TechDefSchema, type EntityDef, type StatModifier, type TechDef } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '../src/index.js';
import { FUNCTIONAL_BUILDING_TECHS as additions } from '../src/packs/base/functional-building-techs.js';

// Before integration the suite supplies the new definitions; afterwards it checks the registered copies.
const base = BASE_CONTENT_PACK;
const installed = new Map(base.techs.map(tech => [tech.id, tech]));
const full = new ContentRegistry([{ ...base, techs: [...base.techs, ...additions.filter(t => !installed.has(t.id))] }]);
const civ = base.civilizations[0]!.id;

function prerequisites(tech: TechDef, path: string[] = []): Set<string> {
  if (path.includes(tech.id)) throw new Error(['Cyclic prerequisites', ...path, tech.id].join(' → '));
  const result = new Set<string>();
  for (const id of tech.requiresTechIds) {
    const parent = full.getTech(id);
    expect(AGE_ORDER.indexOf(parent.age), tech.id + ' requires ' + id).toBeLessThanOrEqual(AGE_ORDER.indexOf(tech.age));
    result.add(id);
    for (const ancestor of prerequisites(parent, [...path, tech.id])) result.add(ancestor);
  }
  return result;
}

function matches(def: EntityDef, { defIds, tags, notTags }: StatModifier['target']): boolean {
  return (!defIds?.length || defIds.includes(def.id))
    && (!tags || tags.every(tag => def.tags.includes(tag)))
    && (!notTags || notTags.every(tag => !def.tags.includes(tag)));
}

// Read the entity data consumed by the simulation, including the registry's weapon path aliases.
function physicalStat(def: EntityDef, stat: string): number | undefined {
  const path = stat.replace(/^combat\.primaryAttack\./, 'combat.weapons.0.damageByClass.')
    .replace(/^combat\.primaryMaxRangeMilli$/, 'combat.weapons.0.maxRangeMilli');
  let value: unknown = def;
  for (const field of path.split('.')) {
    if (typeof value !== 'object' || value === null) return undefined;
    value = Reflect.get(value, field);
  }
  return typeof value === 'number' ? value : undefined;
}

describe('functional building technologies', () => {
  it('registers distinct schema-valid technologies and modifier IDs alongside the existing pack', () => {
    expect(additions.length).toBeGreaterThanOrEqual(16);
    expect(additions.length).toBeLessThanOrEqual(20);
    const ids = new Set(additions.map(t => t.id));
    expect(ids.size).toBe(additions.length);
    expect(installed.size).toBe(base.techs.length);
    const existingModifiers = [
      ...base.techs.filter(t => !ids.has(t.id)), ...base.civilizations, ...base.economicPolicies, ...base.doctrines,
      ...base.ages.flatMap(age => age.branches),
    ];
    const used = new Set(existingModifiers.flatMap(group => group.modifiers.map(m => m.id)));
    for (const tech of additions) {
      expect(full.getTech(tech.id)).toEqual(TechDefSchema.parse(tech));
      expect(tech.modifiers.length, tech.id).toBeGreaterThan(0);
      for (const mod of tech.modifiers) {
        expect(used.has(mod.id), 'Duplicate modifier ' + mod.id).toBe(false);
        used.add(mod.id);
      }
    }
  });

  it('has real research buildings, an age-accessible host for each technology and an acyclic prerequisite chain', () => {
    const hosts = new Set<string>();
    for (const tech of additions) {
      const buildings = tech.researchedAtIds.map(id => full.getEntity(id));
      for (const building of buildings) {
        expect(building.kind, tech.id + ' at ' + building.id).toBe('building');
        hosts.add(building.id);
      }
      expect(buildings.some(b => AGE_ORDER.indexOf(b.age) <= AGE_ORDER.indexOf(tech.age)), tech.id).toBe(true);
      prerequisites(tech);
    }
    for (const id of ['lumber_camp', 'mill', 'granary', 'ovoo_pasture', 'mining_camp', 'market', 'monastery',
      'barracks', 'stable', 'archery_range', 'siege_workshop']) expect(hosts.has(id), id).toBe(true);
  });

  for (const tech of additions) {
    it.each(tech.modifiers)(tech.id + ' resolves $id into its physical target stat', mod => {
      // A sibling modifier on the same entity must never mask an unsupported stat or an empty selector.
      const techs = [...full.techs.values()].map(t => t.id === tech.id ? { ...tech, modifiers: [mod] } : t);
      const reg = new ContentRegistry([{ ...base, techs }]);
      const prior = prerequisites(tech);
      const researched = new Set([...prior, tech.id]);
      for (const id of mod.target.defIds ?? []) expect(reg.entities.has(id), id).toBe(true);
      let changed = 0;
      for (const def of reg.entities.values()) {
        const before = physicalStat(reg.resolveEntityDef(def.id, civ, tech.age, prior), mod.stat);
        const after = physicalStat(reg.resolveEntityDef(def.id, civ, tech.age, researched), mod.stat);
        if (!matches(def, mod.target)) {
          expect(after, def.id).toBe(before);
          continue;
        }
        if (before === undefined && after === undefined) continue;
        const current = before ?? 0; // A newly introduced armor or damage class starts at zero.
        const expected = Math.round(mod.op === 'add' ? current + mod.value : mod.op === 'mul' ? current * mod.value : mod.value);
        expect(after, def.id + '.' + mod.stat).toBe(expected);
        if (after !== current) changed++;
      }
      expect(changed, mod.id + ' must alter at least one applicable numeric value').toBeGreaterThan(0);
    });
  }

  it('stacks waterwheel milling with horse collar on a new farm', () => {
    const milling = full.getTech('waterwheel_milling');
    const researched = prerequisites(milling);
    researched.add('horse_collar');
    const capacity = () => full.resolveEntityDef('farm', civ, milling.age, researched).resourceNode!.initialAmount;
    const before = capacity();
    researched.add(milling.id);
    expect(capacity()).toBeGreaterThan(before);
  });

  it('applies bloodlines to knights and camels while keeping foot troops outside its target', () => {
    const tech = full.getTech('bloodlines');
    const prior = prerequisites(tech);
    const trained = new Set([...prior, tech.id]);
    for (const unit of ['knight', 'camel_rider', 'militia', 'monk']) {
      const hp = (techs: Set<string>) => full.resolveEntityDef(unit, civ, 'castle', techs).health!.maxHp;
      if (unit === 'knight' || unit === 'camel_rider') expect(hp(trained), unit).toBeGreaterThan(hp(prior));
      else expect(hp(trained), unit).toBe(hp(prior));
    }
  });

  it('keeps thumb rings on drawn bows and axle upgrades on siege engines', () => {
    const attack = (id: string, techs: string[]) =>
      full.resolveEntityDef(id, civ, 'imperial', new Set(techs)).combat!.weapons[0]!.damageByClass.pierce;
    for (const id of ['archer', 'cavalry_archer', 'steppe_mangudai', 'nomad_horse_archer']) {
      expect(attack(id, ['thumb_ring']), id).toBeGreaterThan(attack(id, [])!);
    }
    for (const id of ['hand_cannoneer', 'heavy_crossbowman', 'skirmisher']) {
      expect(attack(id, ['thumb_ring']), id).toBe(attack(id, []));
    }
    const speed = (id: string, techs: string[]) =>
      full.resolveEntityDef(id, civ, 'imperial', new Set(techs)).locomotion!.speedMilliPerTick;
    expect(speed('battering_ram', ['iron_axles'])).toBeGreaterThan(speed('battering_ram', []));
    expect(speed('petard', ['iron_axles'])).toBe(speed('petard', []));
  });
});
