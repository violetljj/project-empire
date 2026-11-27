import { expect, it } from 'vitest';
import { BASE_CONTENT_PACK } from '../../../packages/data/dist/index.js';
import type { ReplayDocument } from '../../../packages/contracts/dist/index.js';
import { stateDiff } from '../src/diff.js';
import { createEngine } from '../src/playback.js';

it('keeps player and entity M10A changes visible ahead of ordinary field differences', () => {
  const doc: ReplayDocument = {
    formatVersion: 1, seed: 7, packIds: [BASE_CONTENT_PACK.id], mapTemplateId: 'open_plains', mapSizeTiles: 48,
    players: BASE_CONTENT_PACK.civilizations.slice(0, 2).map((c, id) => ({
      playerId: id, team: id, name: c.displayName, civId: c.id, colorIndex: id, isAI: false,
    })),
    commandLog: [], checksums: [],
  };
  const before = createEngine(doc), after = createEngine(doc);
  for (const e of after.entities.values()) e.x++;
  const owner = after.players.get(0)!;
  owner.economicPolicyId = 'mercantile';
  owner.policyCooldownTicks = 90;
  owner.doctrineId = 'civic';
  owner.prosperityScore = 100;
  owner.prosperityTier = 2;
  const road = after.spawnEntityAtTile('trade_waystation', 0, 10, 10, true);
  road.waystationOwnerId = 0;
  road.waystationCaptureProgress = 65;
  after.spawnEntityAtTile('trade_cart', 0, 12, 12, true).tradeCargoResource = 'wood';
  after.spawnEntityAtTile('landmark_feudal_eco', 0, 14, 14, false).landmarkAgeTarget = 'feudal';
  after.spawnEntityAtTile('militia', 0, 16, 16, true).veteranRank = 2;
  const changes = stateDiff(before, after);
  for (const key of ['economicPolicyId', 'policyCooldownTicks', 'doctrineId', 'prosperityScore', 'prosperityTier',
    'waystationOwnerId', 'waystationCaptureProgress', 'tradeCargoResource', 'landmarkAgeTarget', 'veteranRank']) {
    expect(changes.some(line => line.includes('.' + key + ': '))).toBe(true);
  }
  expect(changes.at(-1)).toContain('more fields');
});
