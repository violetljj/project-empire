import { AGE_ORDER } from '@empire/contracts';
import { describe, expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '../src/index.js';
import { M21_TECHS } from '../src/packs/base/m21-techs.js';
import { BASE_ENTITIES } from '../src/packs/base/entities.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const additions = new Set(M21_TECHS.map(tech => tech.id));
const producers = {
  pavise_warden: ['barracks'],
  carbine_dragoon: ['stable', 'archery_range'],
  field_pioneer: ['barracks', 'siege_workshop'],
  hospitaller_standard: ['monastery'],
};

describe('M21 base pack integration', () => {
  it('appends tactical troops to their normal production menus without mutating shared definitions', () => {
    for (const [id, hosts] of Object.entries(producers)) {
      expect(BASE_CONTENT_PACK.entities.filter(def => def.id === id)).toHaveLength(1);
      const unit = registry.getEntity(id);
      expect(unit.visualAssetKey).toBe(id);
      expect(unit.kind).toBe('unit');
      expect(unit.populationCost).toBeGreaterThan(0);
      for (const host of hosts) {
        const before = BASE_ENTITIES.find(e => e.id === host)!.production!.trainableIds;
        const installed = registry.getEntity(host).production!.trainableIds;
        expect(before).not.toContain(id);
        expect(installed.slice(0, before.length)).toEqual(before);
        expect(installed.filter(key => key === id)).toHaveLength(1);
      }
    }
  });

  it('publishes all research in age-accessible building menus and offers distinct two-way branches', () => {
    expect(additions.size).toBe(M21_TECHS.length);
    expect(additions.size).toBeGreaterThanOrEqual(14);
    expect(additions.size).toBeLessThanOrEqual(20);
    const groups = new Map<string, string[]>();
    for (const id of additions) {
      expect(BASE_CONTENT_PACK.techs.filter(t => t.id === id)).toHaveLength(1);
      const tech = registry.getTech(id);
      expect(tech.researchedAtIds.length, id).toBeGreaterThan(0);
      const hosts = tech.researchedAtIds.map(key => registry.getEntity(key));
      expect(hosts.some(e => AGE_ORDER.indexOf(e.age) <= AGE_ORDER.indexOf(tech.age)), id).toBe(true);
      for (const host of hosts) expect(host.production?.researchableIds.filter(key => key === id), host.id).toHaveLength(1);
      for (const prereq of tech.requiresTechIds) {
        expect(AGE_ORDER.indexOf(registry.getTech(prereq).age)).toBeLessThanOrEqual(AGE_ORDER.indexOf(tech.age));
      }
      if (tech.exclusiveGroup) {
        const group = groups.get(tech.exclusiveGroup) ?? [];
        group.push(id);
        groups.set(tech.exclusiveGroup, group);
      }
    }
    expect(groups.size).toBeGreaterThanOrEqual(3);
    for (const [name, members] of groups) {
      // A collision with an old group would quietly turn a two-way choice into a three- or four-way lock.
      const all = [...registry.techs.values()].filter(t => t.exclusiveGroup === name);
      expect(members, name).toHaveLength(2);
      expect(all.map(t => t.id).sort(), name).toEqual(members.sort());
    }
  });

  it('grants every civilization one new signature technology and preserves both legacy ones', () => {
    const owners = new Set<string>();
    for (const civ of registry.civilizations.values()) {
      expect(civ.uniqueTechIds).toHaveLength(3);
      const signature = civ.uniqueTechIds.filter(id => additions.has(id));
      expect(signature, civ.id).toHaveLength(1);
      const id = signature[0]!;
      expect(owners.has(id)).toBe(false);
      owners.add(id);
      expect(civ.disabledTechIds).not.toContain(id);
      expect(registry.getTech(id).researchedAtIds.some(host => !civ.disabledEntityIds.includes(host))).toBe(true);
    }
    expect(owners.size).toBe(8);
  });
});
