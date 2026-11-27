import { expect, it } from 'vitest';
import { FogState, GAIA_PLAYER_ID } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function field() {
  const size = 48;
  return new SimEngine(registry, { seed: 83, map: {
    formatVersion: 1, id: 'fog', name: 'Fog', seed: 83, templateId: 'open_plains', width: size, height: size,
    elevation: Array(size * size).fill(1), terrain: Array(size * size).fill('grass'),
    playerStarts: [], placements: [], triggers: [],
  }, players: [0, 1, 2].map(id => ({ playerId: id, team: id, colorIndex: id, civId: 'aegis_kingdom',
    name: String(id), isAI: false })) });
}

it('reveals discovered objectives and limits live capture and cargo data to current sight', () => {
  const sim = field();
  const station = sim.spawnEntityAtTile('trade_waystation', GAIA_PLAYER_ID, 8, 8, true);
  const market = sim.spawnEntityAtTile('neutral_market', GAIA_PLAYER_ID, 10, 8, true);
  const sacred = sim.spawnEntityAtTile('sacred_site', GAIA_PLAYER_ID, 8, 11, true);
  sim.spawnEntityAtTile('trade_waystation', GAIA_PLAYER_ID, 40, 40, true);
  const scout = sim.spawnEntityAtTile('scout_cavalry', 0, 8, 6, true);
  const wagon = sim.spawnEntityAtTile('trade_cart', 1, 8, 7, true);
  wagon.tradeCargoResource = 'stone';
  station.waystationOwnerId = 1;
  station.waystationCaptureProgress = 64;
  const player = sim.players.get(0)!;
  player.researchedTechIds = new Set(['loom', 'fletching']);
  player.chosenAgeBranches = { feudal: 'feudal_eco_charter' };
  expect(sim.getPlayerView(0).visibleObjectives).toEqual([]);
  sim.fog.update(sim.entities.values(), sim.players, registry);
  const current = sim.getPlayerView(0);
  expect(current).toMatchObject({ economicPolicyId: 'agrarian', policyCooldownTicks: 0, prosperityScore: 0,
    prosperityTier: 0, researchedTechIds: ['fletching', 'loom'], chosenAgeBranches: player.chosenAgeBranches });
  expect(current.visibleObjectives?.map(e => e.id)).toEqual([station.id, market.id, sacred.id]);
  expect(current.visibleObjectives?.[0]).toMatchObject({ waystationOwnerId: 1, waystationCaptureProgress: 0.64 });
  expect(current.visibleEnemies.find(e => e.id === wagon.id)?.tradeCargoResource).toBe('stone');
  scout.x += 25_000;
  station.waystationOwnerId = 2;
  station.waystationCaptureProgress = 74;
  sim.fog.update(sim.entities.values(), sim.players, registry);
  const remembered = sim.getPlayerView(0);
  expect(remembered.visibleObjectives?.map(e => e.id)).toEqual([station.id, market.id, sacred.id]);
  expect(remembered.visibleObjectives?.[0]).not.toHaveProperty('waystationOwnerId');
  expect(remembered.visibleObjectives?.[0]).not.toHaveProperty('waystationCaptureProgress');
  expect(remembered.visibleEnemies).toEqual([]);
});

it('counts shared exploration once and retains personal discoveries through diplomacy changes', () => {
  const sim = field();
  const a = sim.players.get(0)!, b = sim.players.get(1)!, c = sim.players.get(2)!;
  const scout = sim.spawnEntityAtTile('scout_cavalry', 1, 4, 4, true);
  sim.spawnEntityAtTile('scout_cavalry', 2, 40, 40, true);
  const update = () => {
    sim.fog.update(sim.entities.values(), sim.players, registry);
    for (const p of sim.players.values()) {
      const grid = sim.fog.getPlayerGrid(p.playerId);
      const ratio = grid.filter(value => value !== FogState.UNEXPLORED).length / grid.length;
      expect(sim.fog.getPlayerExploredRatio(p.playerId)).toBe(ratio);
      expect(sim.fog.getExploredRatio(p.team)).toBe(ratio);
    }
  };
  update();
  scout.x += 22_000;
  b.diplomacy!.set(2, 'ally'); c.diplomacy!.set(1, 'ally');
  update();
  a.diplomacy!.set(1, 'ally'); b.diplomacy!.set(0, 'ally');
  update();
  const view = sim.fog.getPlayerGrid(0), width = sim.map.width;
  expect([view[4 * width + 4], view[4 * width + 26], view[40 * width + 40]])
    .toEqual([FogState.EXPLORED, FogState.VISIBLE, FogState.UNEXPLORED]);
  a.diplomacy!.set(1, 'neutral');
  update();
  expect(view[4 * width + 26]).toBe(FogState.EXPLORED);
});

it('keeps overlapping sight until the last source moves, changes owner, or disappears', () => {
  const sim = field();
  const first = sim.spawnEntityAtTile('scout_cavalry', 0, 8, 8, true);
  const second = sim.spawnEntityAtTile('scout_cavalry', 0, 9, 8, true);
  const cell = 8 * sim.map.width + 8;
  const grid = sim.fog.getPlayerGrid(0);
  const update = () => sim.fog.update(sim.entities.values(), sim.players, registry);
  update();
  first.x += 30_000;
  update();
  expect(grid[cell]).toBe(FogState.VISIBLE);
  second.ownerId = 1;
  update();
  expect(grid[cell]).toBe(FogState.EXPLORED);
  expect(sim.fog.getPlayerGrid(1)[cell]).toBe(FogState.VISIBLE);
  sim.entities.delete(second.id);
  update();
  expect(sim.fog.getPlayerGrid(1)[cell]).toBe(FogState.EXPLORED);
});
