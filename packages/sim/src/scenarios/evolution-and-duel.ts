import { AGE_ORDER, GAIA_PLAYER_ID, type DebugFlags, type MapDocument, type SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SimEngine } from '../engine.js';
import type { MatchPlayerConfig } from '../types.js';

// The camera opens on seat zero's TC, near the middle of the four chronological columns.
const galleries = [
  { age: 'castle', host: 'aegis_kingdom', guest: 'xuanyao_dynasty' },
  { age: 'imperial', host: 'ironforge_guild', guest: 'aurelian_empire' },
  { age: 'feudal', host: 'ironforge_guild', guest: 'crescent_sultanate' },
  { age: 'dark', host: 'aegis_kingdom', guest: 'steppe_khanate' },
] as const;

export function evolutionPlayers(registry: ContentRegistry): MatchPlayerConfig[] {
  return galleries.flatMap(({ age, host, guest }, i) => [host, guest].map((civId, j) => {
    const playerId = 2 * i + j;
    const name = registry.getCivilization(civId).displayName + ' · ' + registry.getAge(age).displayName;
    return { playerId, civId, name, team: 0, colorIndex: playerId, isAI: false };
  }));
}

function place(map: MapDocument, defId: string, ownerId: number, tileX: number, tileY: number, facingMilliDeg = 0): void {
  map.placements.push({ defId, ownerId, tileX, tileY, facingMilliDeg });
}

export function layOutEvolution(map: MapDocument, registry: ContentRegistry, players: MatchPlayerConfig[]): void {
  const civs = [...registry.civilizations.values()].sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  for (const [i, { age }] of galleries.entries()) {
    const stage = AGE_ORDER.indexOf(age);
    const x = 8 + stage * 12;
    const host = i * 2, guest = host + 1;
    for (let y = 16; y < 47; y++) {
      for (let dx = 0; dx < 12; dx++) {
        map.terrain[y * map.width + x + dx] = y === 32 || y === 37 || dx === 11 ? 'dirt' : 'meadow';
      }
    }
    place(map, 'town_center', host, x, 27);
    place(map, 'town_center', guest, x + 6, 27);
    for (const [j, branch] of registry.getAge(age).branches.entries()) {
      if (branch.landmarkBuildingId) place(map, branch.landmarkBuildingId, host, x + j * 6, 20);
    }
    for (const [j, unitId] of ['militia', 'spearman', 'archer', 'knight'].entries()) {
      place(map, unitId, host, x + 1 + j * 2, 34, 90000);
    }
    for (const [j, civ] of civs.slice(stage * 2, stage * 2 + 2).entries()) {
      const owner = players.find(p => p.civId === civ.id)?.playerId ?? guest;
      place(map, civ.uniqueUnitId, owner, x + 2 + j * 4, 36, 90000);
    }
    if (stage >= 1) place(map, 'barracks', host, x, 40);
    if (stage >= 2) place(map, 'archery_range', host, x + 5, 40);
    if (age === 'imperial') {
      place(map, 'stable', host, x, 46);
      place(map, 'wonder', host, x + 2, 13);
    }
  }
  place(map, 'rich_gold_mine', GAIA_PLAYER_ID, 9, 20);
  place(map, 'rich_stone_mine', GAIA_PLAYER_ID, 13, 20);
  place(map, 'trade_waystation', GAIA_PLAYER_ID, 16, 22);
}

export function startEvolution(engine: SimEngine, flags: DebugFlags): void {
  const opening: SimCommand[] = [{ type: 'debug_set_flags', playerId: 0, ...flags, instantBuild: true }];
  // Neutral delegates can inspect each other's units without fighting or triggering allied conquest.
  for (const [a, b] of [[0, 1], [1, 0]] as const) {
    opening.push({ type: 'set_diplomacy', playerId: a, targetPlayerId: b, stance: 'neutral' });
  }
  for (const [i, { age }] of galleries.entries()) {
    for (const playerId of [2 * i, 2 * i + 1]) {
      opening.push({ type: 'debug_set_age', playerId, age }, { type: 'debug_grant_resources', playerId,
        resources: { food: 8000, wood: 8000, stone: 8000, gold: 8000 } });
    }
  }
  engine.step(opening);
  // Resolve prerequisites through production so the initial upgrades also survive replay.
  const hosts = [...engine.entities.values()].filter(e => e.ownerId >= 0 && e.ownerId % 2 === 0);
  for (const batch of [['man_at_arms', 'crossbowman', 'cavalier'], ['long_swordsman', 'arbalester'],
    ['champion'], ['pikeman'], ['halberdier']]) {
    const orders: SimCommand[] = [];
    for (const techId of batch) {
      const tech = engine.registry.getTech(techId);
      for (const building of hosts) {
        const player = engine.players.get(building.ownerId)!;
        if (tech.researchedAtIds.includes(building.defId) && AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf(tech.age)) {
          orders.push({ type: 'research', playerId: player.playerId, buildingId: building.id, techId });
        }
      }
    }
    engine.step(orders);
  }
  engine.step([{ type: 'debug_set_flags', playerId: 0, ...flags }]);
}

export function layOutDuel(map: MapDocument): void {
  const mid = map.width / 2;
  for (let x = 7; x < map.width - 7; x++) {
    for (let y = mid - 1; y <= mid + 1; y++) map.terrain[y * map.width + x] = 'dirt';
  }
  place(map, 'trade_waystation', GAIA_PLAYER_ID, mid - 1, mid - 1);
  place(map, 'rich_gold_mine', GAIA_PLAYER_ID, mid - 1, mid - 8);
  place(map, 'rich_stone_mine', GAIA_PLAYER_ID, mid - 1, mid + 7);
  for (const side of [0, 1]) {
    const startX = side === 0 ? 12 : map.width - 12;
    const sign = side === 0 ? 1 : -1;
    map.playerStarts.push({ playerIndex: side, tileX: startX, tileY: mid });
    const node = (id: string, dx: number, dy: number) => place(map, id, GAIA_PLAYER_ID, startX + sign * dx, mid + dy);
    for (let row = 0; row < 3; row++) {
      for (let col = 0; col < 6; col++) node(col % 2 ? 'oak_tree' : 'pine_tree', col - 5, -9 - row);
    }
    node('gold_mine', 5, -4);
    node('stone_mine', -6, 4);
    node('berry_bush', 3, 6);
    node('berry_bush', 5, 7);
    node('deer', 8, 4);
    node('sheep', 4, 4);
    node('relic', 10, -11);
  }
}
