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
  resource: { targetMax: 450, hardLimit: 800 },
  infantry: { targetMax: 700, hardLimit: 1200 },
  cavalry_siege: { targetMax: 1500, hardLimit: 2400 },
  building_standard: { targetMax: 2400, hardLimit: 3500 },
  building_landmark: { targetMax: 4800, hardLimit: 7000 },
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
