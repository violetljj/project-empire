import { describe, expect, it, vi } from 'vitest';
import { ArmorClassSchema } from '@empire/contracts';
import { DIFFICULTIES } from '../src/ai/ai-context.js';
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
  it('builds a player view only on decision ticks and polls unhinted controllers every tick', () => {
    const sim = createTestSim(83);
    sim.aiControllers.delete(1);
    const views = vi.spyOn(sim, 'getPlayerView');
    const cadence = DIFFICULTIES.standard.cadence;
    for (let t = 0; t <= cadence; t++) sim.step();
    expect(views.mock.results.map(call => call.value.tick)).toEqual([0, cadence]);

    const decide = vi.fn(() => []);
    sim.setAIController(0, { id: 'custom', difficulty: 'casual', shouldDecide: tick => tick === cadence + 2, decide });
    sim.step();
    sim.step();
    expect(decide).toHaveBeenCalledTimes(1);
    expect(views).toHaveBeenCalledTimes(3);
    sim.setAIController(0, { id: 'unhinted', difficulty: 'casual', decide });
    sim.step();
    sim.step();
    expect(decide).toHaveBeenCalledTimes(3);
    expect(views).toHaveBeenCalledTimes(5);
  });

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

  it('applies physical and fire damage universally and bonus damage only to declared armor classes', () => {
    for (const cls of ArmorClassSchema.options) {
      if (cls === 'melee' || cls === 'pierce' || cls === 'fire') continue;
      const attack = { melee: 2, pierce: 3, [cls]: 7 };
      expect(computeArmorClassDamage(attack, {}, 1, 1), cls).toBe(5);
      expect(computeArmorClassDamage(attack, { [cls]: 0 }, 1, 1), cls).toBe(12);
      expect(computeArmorClassDamage(attack, { [cls]: 4 }, 1, 1), cls).toBe(8);
    }
    expect(computeArmorClassDamage({ pierce: 3, ship: 100 }, { pierce: 9 }, 1, 2)).toBe(1);

    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const spear = registry.getEntity('spearman').combat!.weapons[0]!.damageByClass;
    for (const id of ['knight', 'villager']) {
      const target = registry.getEntity(id);
      const armor = target.health!.armorByClass;
      const physical = Math.max(0, (spear.melee ?? 0) - (armor.melee ?? 0));
      const cavalryBonus = id === 'knight' ? Math.max(0, (spear.cavalry ?? 0) - (armor.cavalry ?? 0)) : 0;
      expect(computeArmorClassDamage(spear, armor, 1, 1, target), id).toBe(Math.max(1, physical + cavalryBonus));
    }
  });

  it('gathers diagonally adjacent 1x1 trees without stalling, faces target, and auto-works completed farms', () => {
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const map = generateStarterMap({
      templateId: 'open_plains',
      seed: 42,
      width: 48,
      height: 48,
      playerCount: 2,
    });
    const sim = new SimEngine(registry, {
      seed: 42,
      map,
      players: [
        {
          playerId: 0,
          name: 'Human',
          civId: 'aegis_kingdom',
          team: 0,
          colorIndex: 0,
          isAI: false,
        },
        {
          playerId: 1,
          name: 'AI',
          civId: 'steppe_khanate',
          team: 1,
          colorIndex: 1,
          isAI: false,
        },
      ],
    });

    const tc = Array.from(sim.entities.values()).find((e) => e.ownerId === 0 && e.defId === 'town_center')!;
    const vils = Array.from(sim.entities.values()).filter((e) => e.ownerId === 0 && e.defId === 'villager');
    const vil = vils[0]!;
    const tx = Math.floor(tc.x / 1000) + 5;
    const ty = Math.floor(tc.y / 1000) + 5;
    // Spawn tree at (tx, ty) and place villager diagonally adjacent at (tx - 1, ty - 1), dist = 1414 milli-tiles
    const tree = sim.spawnEntityAtTile('pine_tree', -1, tx, ty, true);
    vil.x = (tx - 1) * 1000 + 500;
    vil.y = (ty - 1) * 1000 + 500;

    const startWood = sim.players.get(0)!.resources.wood;
    sim.step([{ type: 'gather', playerId: 0, entityIds: [vil.id], resourceEntityId: tree.id }]);
    for (let t = 0; t < 65; t++) sim.step();
    expect(vil.carryAmount).toBeGreaterThan(0);
    // Villager faces southeast toward (tx, ty) -> ~45 deg (45000 milli-deg)
    expect(vil.facingMilliDeg).toBeGreaterThan(30_000);
    expect(vil.facingMilliDeg).toBeLessThan(60_000);

    // Complete gather -> return -> deposit cycle
    for (let t = 0; t < 700; t++) sim.step();
    expect(sim.players.get(0)!.resources.wood).toBeGreaterThan(startWood);

    // Build a farm and verify builder auto-transitions to gathering on the farm
    const farmTx = Math.floor(tc.x / 1000) + 6;
    const farmTy = Math.floor(tc.y / 1000) - 2;
    sim.step([{ type: 'build', playerId: 0, builderIds: [vil.id], buildingDefId: 'farm', tileX: farmTx, tileY: farmTy }]);
    for (let t = 0; t < 320; t++) sim.step();
    const farm = Array.from(sim.entities.values()).find((e) => e.ownerId === 0 && e.defId === 'farm')!;
    expect(farm.isComplete).toBe(true);
    expect(vil.action === 'gathering' || vil.action === 'returning').toBe(true);
  });
});
