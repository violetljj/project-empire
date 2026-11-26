import type { MapDocument, MapGeneratorConfig } from '@empire/contracts';
import { generateFairMap } from './generator.js';

/** Public entry point used by the client worker, replays and headless matches. */
export function generateStarterMap(config: MapGeneratorConfig): MapDocument {
  return generateFairMap(config);
}
