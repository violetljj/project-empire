import { z } from 'zod';
import { AgeIdSchema, ArchStyleIdSchema } from './primitives.js';

export const TEAM_COLOR_MATERIAL_NAME = 'MAT_TEAM_COLOR';

export const AssetBudgetCategorySchema = z.enum([
  'resource',
  'infantry',
  'cavalry_siege',
  'hero_elite',
  'building_standard',
  'building_landmark',
  'building_monument',
]);
export type AssetBudgetCategory = z.infer<typeof AssetBudgetCategorySchema>;

export const ASSET_TRI_BUDGETS: Record<
  AssetBudgetCategory,
  { targetMax: number; hardLimit: number }
> = {
  // High-frequency repeated map elements stay lean and rely on multi-variant silhouettes.
  resource: { targetMax: 1400, hardLimit: 2400 },
  infantry: { targetMax: 2200, hardLimit: 3600 },
  cavalry_siege: { targetMax: 4200, hardLimit: 6800 },
  // Unique civ elites, kings, and flagship imperial siege engines enjoy relaxed detail budgets.
  hero_elite: { targetMax: 6500, hardLimit: 10000 },
  building_standard: { targetMax: 5500, hardLimit: 9500 },
  // Castles, civ unique buildings, higher-age TCs, and Feudal/Castle age landmarks.
  building_landmark: { targetMax: 11000, hardLimit: 18000 },
  // Monumental Imperial TCs, 5x5 Castles, Imperial Landmarks, and 7x7 Colossal Wonders.
  building_monument: { targetMax: 20000, hardLimit: 34000 },
};

export const ModelAssetEntrySchema = z.object({
  id: z.string(),
  url: z.string(),
  logicalKey: z.string(),
  archStyle: ArchStyleIdSchema.default('generic'),
  age: AgeIdSchema.optional(),
  category: AssetBudgetCategorySchema,
  footprintTiles: z.tuple([z.number().positive(), z.number().positive()]),
  expectsTeamColor: z.boolean().default(true),
  expectedAnimations: z.array(z.string()).default([]),
  scale: z.number().positive().default(1),
});
export type ModelAssetEntry = z.infer<typeof ModelAssetEntrySchema>;

export const AssetManifestSchema = z.object({
  formatVersion: z.literal(1),
  generatedAt: z.string(),
  blenderVersion: z.string().optional(),
  models: z.array(ModelAssetEntrySchema),
  textures: z.record(z.string(), z.string()).default({}),
  icons: z.record(z.string(), z.string()).default({}),
});
export type AssetManifest = z.infer<typeof AssetManifestSchema>;
