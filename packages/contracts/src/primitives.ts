import { z } from 'zod';

/** Fixed-point coordinate scale: 1 logical tile = 1000 milli-tiles */
export const MILLI_TILE = 1000;
export const SIM_TPS = 20;
export const SIM_TICK_MS = 1000 / SIM_TPS;

export type EntityId = number;
export type PlayerId = number;
export type Tick = number;
export type MilliTile = number;

/** Omission selects the legacy rules for existing packs, matches and replays. */
export const RulesetIdSchema = z.enum(['legacy', 'desktop_v1']);
export type RulesetId = z.infer<typeof RulesetIdSchema>;

export const WorkPrioritySchema = z.enum(['low', 'normal', 'high']);
export type WorkPriority = z.infer<typeof WorkPrioritySchema>;

export const I32Schema = z.number().int().min(-0x8000_0000).max(0x7fff_ffff);
export const U32Schema = z.number().int().min(0).max(0xffff_ffff);

export const Vec2iSchema = z.object({ x: I32Schema, y: I32Schema });
export type Vec2i = z.infer<typeof Vec2iSchema>;

export const Vec3iSchema = z.object({ x: I32Schema, y: I32Schema, z: I32Schema });
export type Vec3i = z.infer<typeof Vec3iSchema>;

export const ResourceTypeSchema = z.enum(['food', 'wood', 'gold', 'stone']);
export type ResourceType = z.infer<typeof ResourceTypeSchema>;

export const ResourceBundleSchema = z.object({
  food: z.number().int().min(0).default(0),
  wood: z.number().int().min(0).default(0),
  gold: z.number().int().min(0).default(0),
  stone: z.number().int().min(0).default(0),
});
export type ResourceBundle = z.infer<typeof ResourceBundleSchema>;

export const AgeIdSchema = z.enum(['dark', 'feudal', 'castle', 'imperial']);
export type AgeId = z.infer<typeof AgeIdSchema>;

export const AGE_ORDER: readonly AgeId[] = ['dark', 'feudal', 'castle', 'imperial'] as const;

export const ArchStyleIdSchema = z.enum([
  'generic',
  'west_europe',
  'steppe_nomad',
  'east_asia',
  'desert_oasis',
  'nordic_viking',
  'byzantine_med',
  'meso_sun',
  'ironforge_guild',
]);
export type ArchStyleId = z.infer<typeof ArchStyleIdSchema>;

/** Passability bitmasks designed for land, shallow water, future naval ships, and air */
export const PassabilityDomain = {
  NONE: 0,
  LAND: 1 << 0,
  SHALLOW: 1 << 1,
  WATER: 1 << 2,
  AIR: 1 << 3,
} as const;
export type PassabilityMask = number;

export const ArmorClassSchema = z.enum([
  'melee',
  'pierce',
  'siege',
  'fire',
  'infantry',
  'archer',
  'cavalry',
  'camel',
  'building',
  'stone_defense',
  'wall',
  'monk',
  'villager',
  'ship',
  'hero',
]);
export type ArmorClass = z.infer<typeof ArmorClassSchema>;

export const CombatStanceSchema = z.enum([
  'aggressive',
  'defensive',
  'stand_ground',
  'no_attack',
]);
export type CombatStance = z.infer<typeof CombatStanceSchema>;

export const FormationTypeSchema = z.enum(['box', 'staggered', 'flank', 'line']);
export type FormationType = z.infer<typeof FormationTypeSchema>;

export const RegimentArchetypeSchema = z.enum(['spear', 'archer', 'light_cavalry', 'heavy_cavalry']);
export type RegimentArchetype = z.infer<typeof RegimentArchetypeSchema>;

export const FogState = {
  UNEXPLORED: 0,
  EXPLORED: 1,
  VISIBLE: 2,
} as const;
export type FogStateValue = (typeof FogState)[keyof typeof FogState];

export const EntityKindSchema = z.enum(['unit', 'building', 'resource', 'gaia']);
export type EntityKind = z.infer<typeof EntityKindSchema>;

export const EntityActionStateSchema = z.enum([
  'idle',
  'moving',
  'gathering',
  'returning',
  'building',
  'repairing',
  'trading',
  'attacking',
  'packing',
  'unpacking',
  'dead',
]);
export type EntityActionState = z.infer<typeof EntityActionStateSchema>;

export const DiplomaticStanceSchema = z.enum(['ally', 'neutral', 'enemy']);
export type DiplomaticStance = z.infer<typeof DiplomaticStanceSchema>;

export const RegionValueKindSchema = z.enum([
  'core_resource', 'strategic_pass', 'rich_mine', 'trade_chokepoint', 'neutral_city', 'sacred_site',
]);
export type RegionValueKind = z.infer<typeof RegionValueKindSchema>;

export const RegionValueSchema = z.object({
  kind: RegionValueKindSchema,
  /** Logical tile coordinates. */
  tile: Vec2iSchema,
});
export type RegionValue = z.infer<typeof RegionValueSchema>;

export const RegionBlockerKindSchema = z.enum(['wild_beasts', 'bandit_camp']);
export type RegionBlockerKind = z.infer<typeof RegionBlockerKindSchema>;

export const VictoryModeSchema = z.enum(['standard', 'conquest', 'regicide']);
export type VictoryMode = z.infer<typeof VictoryModeSchema>;

export const SeasonIdSchema = z.enum(['spring', 'summer', 'autumn', 'winter']);
export type SeasonId = z.infer<typeof SeasonIdSchema>;
export const SEASON_ORDER: readonly SeasonId[] = ['spring', 'summer', 'autumn', 'winter'] as const;

export const TurretUpgradeIdSchema = z.enum(['boiling_oil', 'springald', 'cannon']);
export type TurretUpgradeId = z.infer<typeof TurretUpgradeIdSchema>;

export const StartingResourcesModeSchema = z.enum(['standard', 'high', 'deathmatch']);
export type StartingResourcesMode = z.infer<typeof StartingResourcesModeSchema>;

export const AutopilotModeSchema = z.enum(['full', 'economy', 'military']);
export type AutopilotMode = z.infer<typeof AutopilotModeSchema>;

export const CampaignDirectiveKindSchema = z.enum([
  'seize_hold',
  'raid_economy',
  'feint_pressure',
  'defend_zone',
]);
export type CampaignDirectiveKind = z.infer<typeof CampaignDirectiveKindSchema>;

export const CampaignDirectiveSchema = z.object({
  kind: CampaignDirectiveKindSchema,
  x: z.number().int(),
  y: z.number().int(),
  radiusTiles: z.number().int().min(3).max(24).default(10),
  retreatLossPct: z.number().int().min(10).max(80).default(35),
  avoidCastles: z.boolean().default(true),
  issuedTick: z.number().int().min(0),
  initialArmyCount: z.number().int().min(0),
});
export type CampaignDirective = z.infer<typeof CampaignDirectiveSchema>;

export const HistoricalLandmarkKindSchema = z.enum([
  'battlefield',
  'fallen_citadel',
  'trade_crossroad',
  'winter_crossing',
]);
export type HistoricalLandmarkKind = z.infer<typeof HistoricalLandmarkKindSchema>;

export const HistoricalLandmarkSchema = z.object({
  id: z.string().min(1),
  tick: z.number().int().min(0),
  kind: HistoricalLandmarkKindSchema,
  name: z.string().min(1),
  x: z.number().int(),
  y: z.number().int(),
  playerIds: z.array(z.number().int()),
});
export type HistoricalLandmark = z.infer<typeof HistoricalLandmarkSchema>;

export const StrategicIntentGoalSchema = z.enum([
  'secure_gold',
  'seize_choke',
  'raid_trade',
  'winter_strike',
  'fortify_frontier',
  'coalition_strike',
  'imperial_push',
]);
export type StrategicIntentGoal = z.infer<typeof StrategicIntentGoalSchema>;

export const StrategicIntentSchema = z.object({
  goal: StrategicIntentGoalSchema,
  headline: z.string().min(1),
  rationale: z.string().min(1),
  fallback: z.string().min(1),
  x: z.number().int().optional(),
  y: z.number().int().optional(),
  sinceTick: z.number().int().min(0),
  targetPlayerId: z.number().int().optional(),
});
export type StrategicIntent = z.infer<typeof StrategicIntentSchema>;

export const HeroicDossierKindSchema = z.enum(['regiment', 'citadel']);
export type HeroicDossierKind = z.infer<typeof HeroicDossierKindSchema>;

export const HeroicDeedSchema = z.object({
  tick: z.number().int().min(0),
  title: z.string().min(1),
  detail: z.string().min(1),
});
export type HeroicDeed = z.infer<typeof HeroicDeedSchema>;

export const HeroicDossierSchema = z.object({
  entityId: z.number().int(),
  ownerId: z.number().int(),
  kind: HeroicDossierKindSchema,
  title: z.string().min(1),
  foundedTick: z.number().int().min(0),
  battles: z.number().int().min(0),
  kills: z.number().int().min(0),
  fallenTick: z.number().int().min(0).optional(),
  deeds: z.array(HeroicDeedSchema).max(6),
});
export type HeroicDossier = z.infer<typeof HeroicDossierSchema>;

export const VictoryCountdownSchema = z.object({
  kind: z.enum(['wonder', 'relics', 'sacred_sites']),
  ownerPlayerId: z.number().int(),
  ownerTeam: z.number().int(),
  remainingTicks: z.number().int().min(0),
  totalTicks: z.number().int().positive(),
});
export type VictoryCountdown = z.infer<typeof VictoryCountdownSchema>;

export const VillagerRoleSchema = z.enum([
  'idle',
  'lumberjack',
  'gold_miner',
  'stone_miner',
  'forager',
  'farmer',
  'hunter',
  'shepherd',
  'builder',
]);
export type VillagerRole = z.infer<typeof VillagerRoleSchema>;

export const TEAM_COLORS: readonly string[] = [
  '#2b6cb0', // P0 Royal Blue
  '#c53030', // P1 Crimson Red
  '#2f855a', // P2 Forest Green
  '#d69e2e', // P3 Imperial Gold
  '#00a3c4', // P4 Teal Cyan
  '#805ad5', // P5 Royal Purple
  '#718096', // P6 Iron Slate
  '#dd6b20', // P7 Flame Orange
] as const;

export const GAIA_PLAYER_ID: PlayerId = -1;
