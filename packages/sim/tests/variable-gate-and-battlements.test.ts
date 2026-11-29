import { PassabilityDomain, type MapDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it } from 'vitest';
import { SimEngine } from '../src/engine.js';
import { clearSweep } from '../src/nav/clearance.js';
import { createSandboxScenario } from '../src/scenarios/sandbox-scenarios.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const place = (defId: string, ownerId: number, tileX: number, tileY: number) => ({ defId, ownerId, tileX, tileY });
const center = (tx: number, ty: number) => ({ x: tx * 1000 + 500, y: ty * 1000 + 500 });

function field(extra: MapDocument['placements'] = [], treatyMinutes: 0 | 5 = 0) {
  const width = 48, height = 48;
  const map: MapDocument = {
    formatVersion: 1, seed: 620, id: 'gate_span', name: 'Gate span', templateId: 'open_plains',
    width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(1),
    playerStarts: [], triggers: [],
    placements: [place('town_center', 0, 2, 2), place('town_center', 1, 40, 40),
      place('villager', 0, 9, 9), ...extra],
  };
  return new SimEngine(registry, {
    map, seed: map.seed, startingAge: 'feudal', startingResourcesMode: 'deathmatch', treatyMinutes,
    players: [0, 1].map(id => ({ playerId: id, team: id, colorIndex: id, name: String(id),
      civId: 'aegis_kingdom', isAI: false })),
  });
}

function build(sim: SimEngine, defId: string, x: number, y: number, w?: number, h?: number): void {
  const builder = sim.entities.roster.units.find(u => u.defId === 'villager' && u.ownerId === 0)!;
  sim.step([{ type: 'build', playerId: 0, builderIds: [builder.id], buildingDefId: defId, tileX: x, tileY: y,
    footprintTilesX: w, footprintTilesY: h }]);
}

describe('variable gate foundations', () => {
  it.each([
    ['stone_gate', 'stone', 24, 320, 900], ['palisade_gate', 'wood', 6, 90, 400],
  ] as const)('prices and centers every span in either direction for %s', (id, resource, extraCost, extraHp, extraTicks) => {
    for (const upright of [false, true]) {
      const sim = field(), player = sim.players.get(0)!;
      const base = player.resolvedDefs.get(id)!;
      for (let span = 1; span <= 5; span++) {
        const w = upright ? 1 : span, h = upright ? span : 1;
        const x = 10 + 6 * (span - 1), y = 18;
        const before = player.resources[resource];
        build(sim, id, x, y, w, h);
        const site = sim.entities.roster.buildingTiles.at(x, y)[0]!;
        expect(before - player.resources[resource]).toBe(base.cost![resource] + (span - 1) * extraCost);
        expect(site).toMatchObject({ defId: id, maxHp: base.health!.maxHp + (span - 1) * extraHp,
          constructionWorkTotal: base.buildTicks + (span - 1) * extraTicks,
          x: x * 1000 + w * 500, y: y * 1000 + h * 500, facingMilliDeg: h > 1 ? 90_000 : 0 });
        expect(sim.entities.roster.buildingTiles.at(x + w - 1, y + h - 1)).toContain(site);
        const render = { id: site.id, footprintTilesX: w, footprintTilesY: h };
        expect(sim.getRenderSnapshot(-1).entities).toContainEqual(expect.objectContaining(render));
        expect(sim.getIncrementalRenderSnapshot(-1).snapshot.entities).toContainEqual(expect.objectContaining(render));
      }
      build(sim, id, 10, 28);
      const legacy = sim.entities.roster.buildingTiles.at(10, 28)[0]!;
      expect(legacy.maxHp).toBe(base.health!.maxHp);
      expect(sim.getRenderSnapshot(-1).entities.find(e => e.id === legacy.id)).toMatchObject({
        footprintTilesX: 1, footprintTilesY: 1,
      });
    }
  });

  it('rejects invalid geometry, a blocked last tile, and a long gate entering the treaty radius before charging', () => {
    const sim = field([place('stone_wall', 0, 14, 15), place('house', 0, 18, 15)], 5);
    const player = sim.players.get(0)!, before = { ...player.resources };
    const original = sim.entities.roster.buildingTiles.at(14, 15)[0]!;
    for (const [w, h] of [[2, 2], [6, 1], [1, 0], [1.5, 1], [5, 1]] as const)
      build(sim, 'stone_gate', 14, 15, w, h);
    // The one-tile anchor is outside the 16-tile exclusion zone but the 5×1 centre is inside it.
    build(sim, 'stone_gate', 25, 41, 5, 1);
    expect(player.resources).toEqual(before);
    expect(sim.entities.roster.liveBuildings.some(e => e.defId === 'stone_gate')).toBe(false);
    expect(sim.entities.roster.buildingTiles.at(14, 15)).toContain(original);
    expect(sim.nav.isWalkable(14, 15, PassabilityDomain.LAND, 0)).toBe(false);
  });

  it('salvages each replaced wall once, including damaged walls, and leaves a neighbor intact', () => {
    const sim = field(Array.from({ length: 4 }, (_, i) => place('stone_wall', 0, 12 + i, 16)));
    const player = sim.players.get(0)!;
    const walls = sim.entities.roster.liveBuildings.filter(e => e.defId === 'stone_wall');
    const damaged = walls[1]!;
    damaged.hp = Math.floor(damaged.maxHp / 2);
    const price = player.resolvedDefs.get('stone_gate')!.cost!.stone + 2 * 24;
    const wallPrice = player.resolvedDefs.get('stone_wall')!.cost!.stone;
    const net = price - 2 * wallPrice - Math.floor(wallPrice * damaged.hp / damaged.maxHp);
    player.resources.stone = net - 1;
    build(sim, 'stone_gate', 12, 16, 3, 1);
    expect(walls.every(e => e.action !== 'dead')).toBe(true);
    expect(player.resources.stone).toBe(net - 1);
    player.resources.stone = net;
    build(sim, 'stone_gate', 12, 16, 3, 1);
    expect(player.resources.stone).toBe(0);
    expect(walls.map(e => e.action === 'dead')).toEqual([true, true, true, false]);
    const tiles = sim.entities.roster.buildingTiles;
    const gate = tiles.at(12, 16)[0]!;
    expect(gate.defId).toBe('stone_gate');
    expect(tiles.within(12, 16, 3, 1)).toEqual([gate]);
    expect(tiles.at(15, 16)).toEqual([walls[3]]);
  });
});

describe('placed gate spans and battlements', () => {
  it('keeps all three golden town street gates clear across their spans and exposes their four archer slots', () => {
    const seed = 3203, scenario = createSandboxScenario('golden_town', registry, seed);
    const sim = new SimEngine(registry, { seed, map: scenario.map, players: scenario.players });
    scenario.setup(sim);
    const delta = sim.getIncrementalRenderSnapshot(0, false, true, true);
    for (const [x, y, w, h] of [[39, 31, 1, 3], [30, 38, 3, 1], [29, 29, 3, 1]] as const) {
      const buildings = sim.entities.roster.buildingTiles;
      const gate = buildings.at(x, y)[0]!;
      expect(buildings.within(x, y, w, h)).toEqual([gate]);
      expect(buildings.at(x + w - 1, y + h - 1)).toEqual([gate]);
      expect(delta.snapshot.entities.find(e => e.id === gate.id)).toMatchObject({
        defId: 'stone_gate', footprintTilesX: w, footprintTilesY: h, facingMilliDeg: h > 1 ? 90_000 : 0,
      });
      expect(delta.garrisonCapacities?.get(gate.id)).toBe(4);
    }
  });

  it.each([false, true])('opens, locks and removes all five map-placed tiles, vertical = %s', vertical => {
    const w = vertical ? 1 : 5, h = vertical ? 5 : 1;
    const x = 15, y = 18;
    const sim = field([{ ...place('stone_gate', 0, x, y), footprintTilesX: w, footprintTilesY: h }]);
    const gate = sim.entities.roster.buildingTiles.at(x, y)[0]!;
    const access = (owner: boolean, enemy: boolean) => {
      for (let offset = 0; offset < 5; offset++) {
        const tx = x + (vertical ? 0 : offset), ty = y + (vertical ? offset : 0);
        for (const [team, pass] of [[0, owner], [1, enemy]] as const) {
          const profile = { team, mask: PassabilityDomain.LAND, radius: 240 };
          expect(sim.nav.isWalkable(tx, ty, profile.mask, team)).toBe(pass);
          const from = center(tx - Number(vertical), ty - Number(!vertical));
          const to = center(tx + Number(vertical), ty + Number(!vertical));
          expect(clearSweep(sim.nav, from, to, profile)).toBe(pass);
        }
      }
    };
    sim.step(); access(true, false);
    sim.step([{ type: 'toggle_gate_lock', playerId: 0, buildingId: gate.id, locked: true }]); access(false, false);
    sim.step([{ type: 'toggle_gate_lock', playerId: 0, buildingId: gate.id, locked: false }]); access(true, false);
    sim.step([{ type: 'delete_entity', playerId: 0, entityIds: [gate.id] }]); access(true, true);
    expect(sim.entities.roster.buildingTiles.within(x, y, w, h)).toHaveLength(0);
  });

  it('mounts six foot archers on a five-tile gate and sends overflow across its far end on replay', () => {
    const placements: MapDocument['placements'] = [
      { ...place('stone_gate', 0, 14, 18), footprintTilesX: 5, footprintTilesY: 1 },
      place('stone_wall', 0, 19, 18), place('spearman', 0, 17, 17),
      ...Array.from({ length: 8 }, (_, i) => place('archer', 0, 14 + i % 5, 17 - Math.floor(i / 5))),
    ];
    const sim = field(placements);
    const gate = sim.entities.roster.buildingTiles.at(14, 18)[0]!, wall = sim.entities.roster.buildingTiles.at(19, 18)[0]!;
    const troops = sim.entities.roster.units.filter(e => e.defId === 'archer' || e.defId === 'spearman');
    const command: SimCommand = { type: 'garrison', playerId: 0, buildingId: gate.id, entityIds: troops.map(e => e.id) };
    sim.step([command]);
    for (let tick = 0; tick < 250 && wall.garrisonedIds.length + gate.garrisonedIds.length !== 8; tick++) sim.step();
    expect([gate.garrisonedIds.length, wall.garrisonedIds.length]).toEqual([6, 2]);
    const snapshot = sim.getRenderSnapshot(-1);
    for (const host of [gate, wall]) for (const id of host.garrisonedIds) {
      expect(snapshot.entities.find(e => e.id === id)).toMatchObject({ defId: 'archer', mountedOnWallId: host.id });
    }
    build(sim, 'palisade_gate', 10, 28, 1, 4);
    while (sim.tick < 101) sim.step();
    const replay = sim.exportReplay(), restored = field(placements);
    const orders = new Map(replay.commandLog.map(entry => [entry.tick, entry.commands]));
    while (restored.tick < sim.tick) restored.step(orders.get(restored.tick));
    expect(restored.computeStateHash()).toBe(sim.computeStateHash());
    expect(restored.exportReplay().checksums).toEqual(replay.checksums);
  });
});
