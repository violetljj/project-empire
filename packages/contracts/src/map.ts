import { z } from 'zod';
import { TriggerDefSchema } from './content.js';

export const TerrainTypeSchema = z.enum([
  'grass',
  'meadow',
  'dirt',
  'sand',
  'rock',
  'shallow_water',
  'deep_water',
  'snow',
]);
export type TerrainType = z.infer<typeof TerrainTypeSchema>;

export const MapEntityPlacementSchema = z.object({
  defId: z.string(),
  ownerId: z.number().int(),
  tileX: z.number().int().min(0),
  tileY: z.number().int().min(0),
  facingMilliDeg: z.number().int().default(0),
});
export type MapEntityPlacement = z.infer<typeof MapEntityPlacementSchema>;

export const PlayerStartSlotSchema = z.object({
  playerIndex: z.number().int().min(0),
  tileX: z.number().int().min(0),
  tileY: z.number().int().min(0),
});
export type PlayerStartSlot = z.infer<typeof PlayerStartSlotSchema>;

export const MapDocumentSchema = z.object({
  formatVersion: z.literal(1),
  id: z.string(),
  name: z.string(),
  templateId: z.string(),
  seed: z.number().int(),
  width: z.number().int().min(32).max(256),
  height: z.number().int().min(32).max(256),
  /** Discrete elevation per tile in [0..5] (1 unit = 0.75 world meters) */
  elevation: z.array(z.number().int().min(0).max(5)),
  /** Terrain enum index or string per tile (length = width * height) */
  terrain: z.array(TerrainTypeSchema),
  playerStarts: z.array(PlayerStartSlotSchema),
  placements: z.array(MapEntityPlacementSchema),
  triggers: z.array(TriggerDefSchema).default([]),
});
export type MapDocument = z.infer<typeof MapDocumentSchema>;

export const MapGeneratorConfigSchema = z.object({
  templateId: z.string(),
  seed: z.number().int(),
  width: z.number().int().min(48).max(256).default(80),
  height: z.number().int().min(48).max(256).default(80),
  playerCount: z.number().int().min(2).max(8).default(2),
});
export type MapGeneratorConfig = z.infer<typeof MapGeneratorConfigSchema>;
