import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { AssetManifestSchema, type ModelAssetEntry } from '@empire/contracts';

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
  return [...readModelEntries(join(assetsDir, 'manifest.json')), ...readVerticalSliceModels(assetsDir)];
}
