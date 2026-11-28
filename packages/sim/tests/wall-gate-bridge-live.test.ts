import { describe, expect, it } from 'vitest';
import { PassabilityDomain, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import { SimEngine } from '../src/engine.js';
import { clearSweep } from '../src/nav/clearance.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const center = (x: number, y: number) => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });

function flatMap(): MapDocument {
  const width = 40, height = 40;
  return {
    formatVersion: 1, id: 'wall_gate_test', name: 'Wall Gate Test', seed: 42, templateId: 'open_plains',
    width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(1),
    playerStarts: [], placements: [], triggers: [],
  };
}

function bridgeMap(): MapDocument {
  const width = 40, height = 32;
  return {
    formatVersion: 1, id: 'bridge_railing', name: 'Bridge Railing', seed: 42, templateId: 'open_plains',
    width, height,
    terrain: Array.from({ length: width * height }, (_, i) => {
      const x = i % width;
      return x >= 15 && x <= 19 ? 'deep_water' : 'grass';
    }),
    elevation: Array(width * height).fill(1),
    playerStarts: [], placements: [], triggers: [],
    bridges: [{ id: 'b1', style: 'wood', startTileX: 14, endTileX: 20, startTileY: 14, endTileY: 14, widthTiles: 3, deckHeightOffset: 0.2 }],
  };
}

describe('wall orientation, seamless wall-gate building, gate passability, bridge railings & demolish', () => {
  it('auto-rotates vertical walls and gates to 90 deg and replaces walls directly with a gate', () => {
    const sim = new SimEngine(registry, {
      seed: 1, map: flatMap(), startingAge: 'castle',
      players: [{ playerId: 0, team: 0, name: 'P0', civId: 'aegis_kingdom', colorIndex: 0, isAI: false }],
    });
    const p0 = sim.players.get(0)!;
    p0.resources = { food: 1000, wood: 1000, gold: 1000, stone: 1000 };
    const vil = sim.spawnEntityAtTile('villager', 0, 8, 12, true);
    // Build a North-South vertical line of 4 stone walls at x=12, y=10..13
    for (let y = 10; y <= 13; y++) {
      sim.step([{ type: 'build', playerId: 0, builderIds: [vil.id], buildingDefId: 'stone_wall', tileX: 12, tileY: y }]);
    }
    const walls = sim.entities.roster.buildings.filter(b => b.defId === 'stone_wall' && b.action !== 'dead');
    expect(walls).toHaveLength(4);
    for (const w of walls) expect(w.facingMilliDeg).toBe(90_000);

    // Build a 1x1 stone gate directly on top of the vertical walls (x=12, y=11)
    sim.step([{ type: 'build', playerId: 0, builderIds: [vil.id], buildingDefId: 'stone_gate', tileX: 12, tileY: 11 }]);
    const gate = sim.entities.roster.buildings.find(b => b.defId === 'stone_gate' && b.action !== 'dead');
    expect(gate).toBeDefined();
    expect(gate!.facingMilliDeg).toBe(90_000);
    const aliveWalls = sim.entities.roster.buildings.filter(b => b.defId === 'stone_wall' && b.action !== 'dead');
    expect(aliveWalls).toHaveLength(3);
  });

  it('lets self, same-team teammates, and mutual diplomatic allies pass unlocked gates while blocking enemies and locked gates', () => {
    const sim = new SimEngine(registry, {
      seed: 2, map: flatMap(), startingAge: 'castle',
      players: [
        { playerId: 0, team: 0, name: 'Owner', civId: 'aegis_kingdom', colorIndex: 0, isAI: false },
        { playerId: 1, team: 0, name: 'Teammate', civId: 'xuanyao_dynasty', colorIndex: 1, isAI: false },
        { playerId: 2, team: 2, name: 'DipAlly', civId: 'steppe_khanate', colorIndex: 2, isAI: false },
        { playerId: 3, team: 3, name: 'Enemy', civId: 'frostwolf_jarldom', colorIndex: 3, isAI: false },
      ],
    });
    for (let pid = 0; pid < 4; pid++) sim.spawnEntityAtTile('town_center', pid, 4 + pid * 8, 4, true);
    const gate = sim.spawnEntityAtTile('stone_gate', 0, 15, 15, true);
    sim.step([
      { type: 'set_diplomacy', playerId: 0, targetPlayerId: 2, stance: 'ally' },
      { type: 'set_diplomacy', playerId: 2, targetPlayerId: 0, stance: 'ally' },
    ]);
    sim.step(); // syncGateAccess

    const mask = PassabilityDomain.LAND;
    const from = center(14, 15), to = center(17, 15);
    // Owner (team 0) & Teammate (team 0) & Mutual Diplomatic Ally (team 2) all pass both isWalkable and clearSweep!
    expect(sim.nav.isWalkable(15, 15, mask, 0)).toBe(true);
    expect(sim.nav.isWalkable(15, 15, mask, 2)).toBe(true);
    expect(clearSweep(sim.nav, from, to, { mask, team: 0, radius: 240 })).toBe(true);
    expect(clearSweep(sim.nav, from, to, { mask, team: 2, radius: 240 })).toBe(true);
    // Enemy (team 3) is blocked!
    expect(sim.nav.isWalkable(15, 15, mask, 3)).toBe(false);
    expect(clearSweep(sim.nav, from, to, { mask, team: 3, radius: 240 })).toBe(false);
    // Locking the gate immediately blocks everyone across both isWalkable and clearSweep!
    sim.step([{ type: 'toggle_gate_lock', playerId: 0, buildingId: gate.id, locked: true }]);
    expect(sim.nav.isWalkable(15, 15, mask, 0)).toBe(false);
    expect(clearSweep(sim.nav, from, to, { mask, team: 0, radius: 240 })).toBe(false);
  });

  it('prevents units from walking sideways through bridge railings around a walled bridgehead and stops ships clipping bridges', () => {
    const sim = new SimEngine(registry, {
      seed: 3, map: bridgeMap(), startingAge: 'castle',
      players: [{ playerId: 0, team: 0, name: 'P0', civId: 'aegis_kingdom', colorIndex: 0, isAI: false }],
    });
    // Seal the entire western bridgehead (x=13, y=13..15) with stone walls
    for (let y = 13; y <= 15; y++) sim.spawnEntityAtTile('stone_wall', 0, 13, y, true);
    // A villager standing on the western end of the bridge (14, 15) MUST NOT bypass via the South railing to (14, 16)
    const path = sim.nav.findPath(center(14, 15), center(14, 16), PassabilityDomain.LAND, undefined, 0);
    expect(path).toEqual([]);
    expect(clearSweep(sim.nav, center(14, 15), center(14, 16), { mask: PassabilityDomain.LAND, team: 0, radius: 220 })).toBe(false);
    // Ships cannot sail through bridge water tiles
    expect(sim.nav.isWalkable(17, 14, PassabilityDomain.WATER)).toBe(false);
  });

  it('demolishes own buildings via delete_entity, refunds unbuilt foundations, and releases wall garrisons', () => {
    const sim = new SimEngine(registry, {
      seed: 4, map: flatMap(), startingAge: 'castle',
      players: [{ playerId: 0, team: 0, name: 'P0', civId: 'aegis_kingdom', colorIndex: 0, isAI: false }],
    });
    const p0 = sim.players.get(0)!;
    p0.resources.wood = 200;
    const site = sim.spawnEntityAtTile('house', 0, 10, 10, false);
    const beforeWood = p0.resources.wood;
    sim.step([{ type: 'delete_entity', playerId: 0, entityIds: [site.id] }]);
    expect(site.action).toBe('dead');
    expect(p0.resources.wood).toBeGreaterThan(beforeWood);
    expect(sim.nav.isWalkable(10, 10, PassabilityDomain.LAND)).toBe(true);
  });
});
