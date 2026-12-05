import { readFileSync } from 'node:fs';
import type { ModelAssetEntry } from '@empire/contracts';

export const unitAnimations = ['idle', 'walk', 'gather', 'build', 'attack', 'death'] as const;
const lengthsUrl = new URL('../../src/v2/vessel-lengths.json', import.meta.url);
const lengths = JSON.parse(readFileSync(lengthsUrl, 'utf8')) as Record<string, unknown>;

function unit(logicalKey: string, archStyle: ModelAssetEntry['archStyle'], age: ModelAssetEntry['age'],
  category: ModelAssetEntry['category'], footprintTiles: [number, number]): ModelAssetEntry {
  const id = `v2_${logicalKey}_${archStyle}`;
  return { id, logicalKey, archStyle, age, category, footprintTiles, url: `/assets/models/v2/${id}.glb`,
    expectsTeamColor: true, expectedAnimations: [...unitAnimations], scale: 1 };
}

function vessel(logicalKey: string, archStyle: ModelAssetEntry['archStyle'], age: ModelAssetEntry['age'],
  category: ModelAssetEntry['category'], width: number): ModelAssetEntry {
  const length = lengths[logicalKey];
  if (typeof length !== 'number' || !Number.isFinite(length) || length <= 0) {
    throw new Error(`Missing or invalid vessel length for ${logicalKey}`);
  }
  return unit(logicalKey, archStyle, age, category, [width, length]);
}

export const desktopShipModels = [
  vessel('fishing_boat', 'west_europe', 'dark', 'cavalry_siege', 0.5446),
  vessel('fishing_boat', 'steppe_nomad', 'dark', 'cavalry_siege', 0.9893),
  vessel('transport_ship', 'west_europe', 'feudal', 'cavalry_siege', 0.8498),
  vessel('transport_ship', 'steppe_nomad', 'feudal', 'cavalry_siege', 1.1518),
  vessel('war_galley', 'west_europe', 'feudal', 'cavalry_siege', 1.4149),
  vessel('war_galley', 'steppe_nomad', 'feudal', 'cavalry_siege', 1.3435),
  vessel('fire_ship', 'west_europe', 'castle', 'cavalry_siege', 1.2115),
  vessel('fire_ship', 'steppe_nomad', 'castle', 'cavalry_siege', 1.1902),
  vessel('demolition_raft', 'west_europe', 'castle', 'cavalry_siege', 0.7266),
  vessel('demolition_raft', 'steppe_nomad', 'castle', 'cavalry_siege', 0.9910),
  vessel('cannon_galleon', 'west_europe', 'imperial', 'hero_elite', 1.1788),
  vessel('cannon_galleon', 'steppe_nomad', 'imperial', 'hero_elite', 1.6907),
];

export const desktopLandUnitModels = [
  unit('trade_cart', 'west_europe', 'feudal', 'cavalry_siege', [0.9656, 2.1330]),
  unit('trade_cart', 'steppe_nomad', 'feudal', 'cavalry_siege', [0.9799, 2.2501]),
  unit('field_pioneer', 'west_europe', 'castle', 'infantry', [0.5816, 0.4805]),
  unit('field_pioneer', 'steppe_nomad', 'castle', 'infantry', [0.5897, 0.4805]),
  unit('hospitaller_standard', 'west_europe', 'castle', 'infantry', [0.4730, 0.2036]),
  unit('hospitaller_standard', 'steppe_nomad', 'castle', 'infantry', [0.4904, 0.2421]),
];

export const desktopSliceUnitModels = [...desktopShipModels, ...desktopLandUnitModels];
export const desktopSliceUnitFiles = desktopSliceUnitModels.map(({ id, url }) => ({ id, file: url.slice('/assets/'.length) }));
