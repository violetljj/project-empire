import { z } from 'zod';
import { AgeIdSchema, ArchStyleIdSchema } from './primitives.js';

export const TEAM_COLOR_MATERIAL_NAME = 'MAT_TEAM_COLOR';

export const AssetBudgetCategorySchema = z.enum([
  'resource',
  'infantry',
  'cavalry_siege',
  'building_standard',
  'building_landmark',
]);
export type AssetBudgetCategory = z.infer<typeof AssetBudgetCategorySchema>;

export const ASSET_TRI_BUDGETS: Record<
  AssetBudgetCategory,
  { targetMax: number; hardLimit: number }
> = {
  resource: { targetMax: 1400, hardLimit: 2400 },
  infantry: { targetMax: 1800, hardLimit: 3000 },
  cavalry_siege: { targetMax: 3600, hardLimit: 5800 },
  building_standard: { targetMax: 5000, hardLimit: 8000 },
  building_landmark: { targetMax: 9500, hardLimit: 15000 },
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
