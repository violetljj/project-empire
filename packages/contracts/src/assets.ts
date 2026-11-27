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
  // M15 Generational High-Craft Budgets (1024px-2048px PBR + sculpted bevels/anatomy + smooth skinning).
  resource: { targetMax: 2800, hardLimit: 4500 },
  infantry: { targetMax: 9000, hardLimit: 15000 },
  cavalry_siege: { targetMax: 16000, hardLimit: 26000 },
  // Unique civ elites, kings, and flagship imperial siege engines enjoy sculpted showcase budgets.
  hero_elite: { targetMax: 22000, hardLimit: 36000 },
  building_standard: { targetMax: 26000, hardLimit: 45000 },
  // 5x5 Castles, civ unique buildings, higher-age TCs, and Feudal/Castle age landmarks.
  building_landmark: { targetMax: 48000, hardLimit: 80000 },
  // Monumental Imperial TCs, Imperial Landmarks, and 7x7 Colossal Civilization Wonders.
  building_monument: { targetMax: 80000, hardLimit: 130000 },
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
