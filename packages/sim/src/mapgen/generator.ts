import { MapGeneratorConfigSchema, type MapDocument, type MapGeneratorConfig, type TerrainType } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { SeededRng } from '@empire/math';
import { archipelagoStarts, buildArchipelago } from './archipelago.js';
import { RmsBoard, RmsLayoutError } from './board.js';
import { placeBridges } from './bridges.js';
import { ensureConnectivity } from './connectivity.js';
import { isCompactBlackForest } from './extreme-land.js';
import { fillCompactForestEdges, paintLandscape, placeNeutralLandscape } from './landscape.js';
import { placeRelics } from './relics.js';
import { placeMapEcology, placeStartingResources } from './resources.js';
import { layImperialRoads, prepareTinyForestRoads } from './roads.js';
import { startingSlots } from './starts.js';

function flattenHomeGround(board: RmsBoard): void {
  const { width, height, elevation, terrain, playerStarts } = board.map;
  const homeGround = board.template.biome === 'nordic_fjord' ? 'snow' :
    board.template.biome === 'desert_oasis' || board.template.biome === 'east_asia_jiangnan' ? 'meadow' : 'grass';
  for (const s of playerStarts) {
    for (let dy = -6; dy <= 6; dy++) {
      for (let dx = -6; dx <= 6; dx++) {
        if (dx * dx + dy * dy > 36) continue;
        const x = s.tileX + dx;
        const y = s.tileY + dy;
        if (x < 0 || y < 0 || x >= width || y >= height) continue;
        const i = y * width + x;
        elevation[i] = 1;
        if (terrain[i] !== 'grass' && terrain[i] !== 'meadow') terrain[i] = homeGround;
        board.woodland[i] = 0;
      }
    }
  }
}

function build(config: MapGeneratorConfig, rng: SeededRng): MapDocument {
  const { width, height, templateId, seed } = config;
  const template = BASE_CONTENT_PACK.mapTemplates.find(t => t.id === templateId)
    ?? BASE_CONTENT_PACK.mapTemplates.find(t => t.id === 'open_plains')!;
  // Keep placement cosmetics and neutral scenery independent of the starting economy.
  const seats = rng.fork(1);
  const terrainRng = rng.fork(2);
  const economy = rng.fork(3);
  const relics = rng.fork(4);
  const scenery = rng.fork(5);
  const facings = rng.fork(6);
  const ecology = rng.fork(7);
  const islands = template.biome === 'archipelago';
  const map: MapDocument = {
    formatVersion: 1, id: `rms_${templateId}_${seed}`, name: `${templateId} #${seed}`,
    templateId, seed, width, height,
    elevation: new Array<number>(width * height).fill(1),
    terrain: new Array<TerrainType>(width * height).fill('grass'),
    playerStarts: islands ? archipelagoStarts(config, seats) : startingSlots(config, seats),
    placements: [], triggers: [], bridges: [],
  };
  const board = new RmsBoard(map, template, facings);
  if (islands) {
    buildArchipelago(board, terrainRng);
    placeMapEcology(board, ecology);
    ensureConnectivity(board);
    return board.finish();
  }
  paintLandscape(board, terrainRng);
  flattenHomeGround(board);
  placeBridges(board);
  const hasVillageRoads = prepareTinyForestRoads(board);
  if (!isCompactBlackForest(board)) placeRelics(board, relics);
  placeStartingResources(board, economy);
  if (!hasVillageRoads) layImperialRoads(board);
  placeNeutralLandscape(board, scenery);
  ensureConnectivity(board);
  // Roads can turn deep water into fords. Locate fish on the finished shoreline.
  placeMapEcology(board, ecology);
  if (isCompactBlackForest(board)) fillCompactForestEdges(board, scenery);
  return board.finish();
}

export function generateFairMap(input: MapGeneratorConfig): MapDocument {
  const config = MapGeneratorConfigSchema.parse(input);
  const retries = new SeededRng(config.seed);
  let layoutRng = new SeededRng(config.seed);
  // Each candidate keeps the requested template, size and economy. An infeasible
  // compact layout is discarded in full, so failed placements never leak forward.
  for (let attempt = 0; ; attempt++) {
    try {
      return build(config, layoutRng);
    } catch (error) {
      if (!(error instanceof RmsLayoutError) || attempt >= 7) throw error;
      layoutRng = retries.fork(100 + attempt);
    }
  }
}
