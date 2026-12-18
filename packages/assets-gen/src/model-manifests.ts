import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { AssetManifestSchema, type ModelAssetEntry } from '@empire/contracts';
import { desktopAnimalModels, desktopBuildingModels } from './desktop-models.js';

function readModelEntries(filename: string): ModelAssetEntry[] {
  return AssetManifestSchema.parse(JSON.parse(readFileSync(filename, 'utf8'))).models;
}

export function readVerticalSliceModels(assetsDir: string): ModelAssetEntry[] {
  try {
    return readModelEntries(join(assetsDir, 'models/v2/manifest.json'));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return [];
    throw error;
  }
}

export function readModelEntriesForInspection(assetsDir: string): ModelAssetEntry[] {
  const vertical = process.env.EMPIRE_ASSET_ROOT ? readVerticalSliceModels(assetsDir) : readDesktopVerticalModels(assetsDir);
  const models = [...readModelEntries(join(assetsDir, 'manifest.json')), ...vertical];
  if (!process.env.EMPIRE_ASSET_ROOT) {
    // A desktop atlas can replace a legacy plate with the same ID, but
    // with a different production lot. Use its source AND its own metadata.
    const authored = new Set(desktopBuildingModels.map(entry => entry.id));
    return [...models.filter(entry => !authored.has(entry.id)), ...desktopBuildingModels];
  }
  return models;
}

export function readDesktopVerticalModels(assetsDir: string): ModelAssetEntry[] {
  return [...readVerticalSliceModels(assetsDir), ...desktopAnimalModels];
}
