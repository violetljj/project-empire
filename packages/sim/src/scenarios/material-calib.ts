import { GAIA_PLAYER_ID, type MapDocument } from '@empire/contracts';
import type { MatchPlayerConfig } from '../types.js';

export function materialCalibPlayers(): MatchPlayerConfig[] {
  // Both ages use the same architecture and dye so that neither changes the comparison.
  return ['城堡展台', '黑暗展台'].map((name, playerId) => ({
    playerId, name, civId: 'aegis_kingdom', colorIndex: 0, team: 0, isAI: false,
  }));
}

export function layOutMaterialCalib(map: MapDocument): void {
  const cx = map.width / 2, cy = map.height / 2;
  // A level stone strip for the minerals and armour; roofs and foliage keep a grass backdrop.
  for (let y = cy + 2; y <= cy + 5; y++) {
    map.terrain.fill('rock', y * map.width + cx - 9, y * map.width + cx + 6);
  }
  function sample(defId: string, ownerId: number, dx: number, dy: number): void {
    map.placements.push({ defId, ownerId, tileX: cx + dx, tileY: cy + dy, facingMilliDeg: 0 });
  }

  // Masonry and split timber at the rear, domestic surfaces across the middle.
  for (const dx of [-7, -6, -4, -3]) sample('stone_wall', 0, dx, -6);
  sample('stone_gate', 0, -5, -6);
  for (const dx of [1, 2, 3, 4]) sample('palisade_wall', 0, dx, -6);
  sample('town_center', 1, -8, -2);
  sample('house', 0, -3, -2);
  sample('market', 0, 0, -2);
  sample('mill', 0, 5, -2);

  sample('gold_mine', GAIA_PLAYER_ID, -8, 3);
  sample('stone_mine', GAIA_PLAYER_ID, -5, 3);
  sample('knight', 0, -2, 4);
  sample('shield_swordsman', 0, 1, 4);
  sample('archer', 0, 4, 4);
  sample('oak_tree', GAIA_PLAYER_ID, 8, -6);
  sample('pine_tree', GAIA_PLAYER_ID, 8, 4);
}
