import { readFileSync } from 'node:fs';
import type { ModelAssetEntry } from '@empire/contracts';

export const shipAnimations = ['idle', 'walk', 'gather', 'build', 'attack', 'death'] as const;
const lengthsUrl = new URL('../../src/v2/vessel-lengths.json', import.meta.url);
const lengths = JSON.parse(readFileSync(lengthsUrl, 'utf8')) as Record<string, unknown>;

function vessel(logicalKey: string, archStyle: ModelAssetEntry['archStyle'], age: ModelAssetEntry['age'],
  category: ModelAssetEntry['category'], width: number): ModelAssetEntry {
  const length = lengths[logicalKey];
  if (typeof length !== 'number' || !Number.isFinite(length) || length <= 0) {
    throw new Error(`Missing or invalid vessel length for ${logicalKey}`);
  }
  const id = `v2_${logicalKey}_${archStyle}`;
  return { id, logicalKey, archStyle, age, category, footprintTiles: [width, length], url: `/assets/models/v2/${id}.glb`,
    expectsTeamColor: true, expectedAnimations: [...shipAnimations], scale: 1 };
}

export const desktopShipModels = [
  vessel('fishing_boat', 'west_europe', 'dark', 'cavalry_siege', 0.5446),
  vessel('war_galley', 'steppe_nomad', 'feudal', 'cavalry_siege', 1.3435),
  vessel('cannon_galleon', 'west_europe', 'imperial', 'hero_elite', 1.1788),
];

export type DesktopShipModel = (typeof desktopShipModels)[number];
export const desktopShipFiles = desktopShipModels.map(({ id, url }) => ({ id, file: url.slice('/assets/'.length) }));
