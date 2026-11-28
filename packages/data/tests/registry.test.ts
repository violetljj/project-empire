import { describe, expect, it } from 'vitest';
import { PassabilityDomain, type ContentPack } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '../src/index.js';

describe('@empire/data ContentRegistry extensibility', () => {
  it('loads base pack with 4 ages, 8 civilizations, 32+ techs, and 8 map templates', () => {
    const reg = new ContentRegistry([BASE_CONTENT_PACK]);
    expect(reg.ages.size).toBe(4);
    expect(reg.civilizations.size).toBe(8);
    expect(reg.techs.size).toBeGreaterThanOrEqual(32);
    expect(reg.mapTemplates.size).toBeGreaterThanOrEqual(8);
    expect(reg.entities.has('town_center')).toBe(true);
    expect(reg.entities.has('villager')).toBe(true);
    expect(reg.getCivilization('solaris_dominion').disabledEntityIds).toContain('stable');
    expect(reg.getCivilization('frostwolf_jarldom').uniqueUnitId).toBe('frost_berserker');
  });

  it('applies civilization & tech declarative modifiers without hardcoding', () => {
    const reg = new ContentRegistry([BASE_CONTENT_PACK]);

    // Steppe yurts retain their three extra places on top of the common house.
    const steppeHouse = reg.resolveEntityDef('house', 'steppe_khanate', 'dark', new Set());
    const baseHouse = reg.getEntity('house');
    expect(baseHouse.populationProvided).toBe(10);
    expect(steppeHouse.populationProvided).toBe(baseHouse.populationProvided + 3);

    // Aegis Kingdom knights gain +1/+1 armor in Castle Age, not Dark Age
    const darkKnight = reg.resolveEntityDef('knight', 'aegis_kingdom', 'dark', new Set());
    const castleKnight = reg.resolveEntityDef('knight', 'aegis_kingdom', 'castle', new Set());
    expect(darkKnight.health?.armorByClass.melee).toBe(2);
    expect(castleKnight.health?.armorByClass.melee).toBe(3);

    // Loom adds +15 HP to villager
    const loomedVillager = reg.resolveEntityDef(
      'villager',
      'aegis_kingdom',
      'dark',
      new Set(['loom']),
    );
    expect(loomedVillager.health?.maxHp).toBe(40);
  });

  it('supports layering an external naval/DLC ContentPack via dependencies', () => {
    const navalModPack: ContentPack = {
      id: 'dlc-naval-preview',
      version: '0.1.0',
      displayName: 'Naval Expansion Preview',
      dependencies: ['base'],
      ages: [],
      techs: [],
      civilizations: [],
      mapTemplates: [],
      triggers: [],
      entities: [
        {
          id: 'galley',
          name: 'Galley',
          displayName: '战船',
          kind: 'unit',
          age: 'feudal',
          tags: ['unit', 'military', 'ship', 'ranged'],
          cost: { food: 0, wood: 90, gold: 30, stone: 0 },
          trainTicks: 1200,
          buildTicks: 0,
          populationCost: 1,
          populationProvided: 0,
          formationRank: 4,
          footprint: {
            shape: 'circle',
            radiusMilli: 650,
            passabilityMask: PassabilityDomain.WATER,
            blocksMovement: false,
            isGate: false,
          },
          health: { maxHp: 120, armorByClass: { melee: 0, pierce: 6, ship: 0 }, regenPerMinute: 0 },
          locomotion: { speedMilliPerTick: 130, turnRateDegPerTick: 12 },
          visionRadiusTiles: 8,
          visualAssetKey: 'galley',
        },
      ],
    };

    // Intentionally pass out of dependency order to verify topological resolution
    const reg = new ContentRegistry([navalModPack, BASE_CONTENT_PACK]);
    expect(reg.packIds).toEqual(['base', 'dlc-naval-preview']);
    expect(reg.getEntity('galley').footprint.passabilityMask).toBe(PassabilityDomain.WATER);
  });
});
