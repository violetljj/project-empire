import { describe, expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, computeArmorClassDamage, generateStarterMap } from '../src/index.js';

function createTestSim(seed = 2026) {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const map = generateStarterMap({
    templateId: 'open_plains',
    seed,
    width: 64,
    height: 64,
    playerCount: 2,
  });
  return new SimEngine(registry, {
    seed,
    map,
    players: [
      {
        playerId: 0,
        name: 'Player 1',
        civId: 'aegis_kingdom',
        team: 0,
        colorIndex: 0,
        isAI: true,
        aiDifficulty: 'standard',
      },
      {
        playerId: 1,
        name: 'AI Khanate',
        civId: 'steppe_khanate',
        team: 1,
        colorIndex: 1,
        isAI: true,
        aiDifficulty: 'standard',
      },
    ],
  });
}

describe('@empire/sim deterministic core', () => {
  it('produces identical stateHash across two independent runs', () => {
    const simA = createTestSim(777);
    const simB = createTestSim(777);
    for (let t = 0; t < 400; t++) {
      simA.step();
      simB.step();
    }
    expect(simA.computeStateHash()).toBe(simB.computeStateHash());
  });

  it('completes gather, train villager, and resource deposit loop', () => {
    const sim = createTestSim(101);
    const p0StartFood = sim.players.get(0)!.resources.food;
    const p0StartPop = sim.players.get(0)!.population;

    for (let t = 0; t < 650; t++) {
      sim.step();
    }

    const p0 = sim.players.get(0)!;
    expect(p0.population).toBeGreaterThan(p0StartPop);
    expect(p0.resources.food + p0.resources.wood + p0.resources.gold).toBeGreaterThan(p0StartFood);
  });

  it('computes armor-class counter damage and elevation bonuses accurately', () => {
    // Spearman (melee 4, cavalry +15) vs Knight (melee armor 2, cavalry armor 0)
    const flat = computeArmorClassDamage({ melee: 4, cavalry: 15 }, { melee: 2, cavalry: 0 }, 1, 1);
    expect(flat).toBe(17);

    // High ground +25%, low ground -25%
    const high = computeArmorClassDamage({ melee: 4, cavalry: 15 }, { melee: 2, cavalry: 0 }, 2, 1);
    const low = computeArmorClassDamage({ melee: 4, cavalry: 15 }, { melee: 2, cavalry: 0 }, 1, 2);
    expect(high).toBe(21);
    expect(low).toBe(12);
  });
});
