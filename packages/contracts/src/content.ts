import { z } from 'zod';
import { CivMechanicsSchema, LivestockCostSchema } from './mechanics.js';
import { MapSkeletonDefSchema } from './skeleton.js';
import {
  AgeIdSchema,
  ArchStyleIdSchema,
  ArmorClassSchema,
  EntityKindSchema,
  FormationTypeSchema,
  RegimentArchetypeSchema,
  ResourceBundleSchema,
  ResourceTypeSchema,
  RulesetIdSchema,
  TurretUpgradeIdSchema,
} from './primitives.js';

export const TagSelectorSchema = z.object({
  defIds: z.array(z.string()).optional(),
  tags: z.array(z.string()).optional(),
  notTags: z.array(z.string()).optional(),
});
export type TagSelector = z.infer<typeof TagSelectorSchema>;

export const ModifierConditionSchema = z.object({
  minAge: AgeIdSchema.optional(),
  maxAge: AgeIdSchema.optional(),
  requiresTech: z.string().optional(),
});
export type ModifierCondition = z.infer<typeof ModifierConditionSchema>;

export const StatModifierSchema = z.object({
  id: z.string(),
  target: TagSelectorSchema,
  stat: z.string(),
  op: z.enum(['add', 'mul', 'set']),
  value: z.number(),
  condition: ModifierConditionSchema.optional(),
});
export type StatModifier = z.infer<typeof StatModifierSchema>;

export const EffectHookSchema = z.object({
  id: z.string(),
  event: z.enum([
    'onMatchStart',
    'onAgeUp',
    'onUnitSpawn',
    'onBuildingComplete',
    'onGatherDeposit',
    'onAttackHit',
    'onKill',
    'periodicAura',
  ]),
  params: z.record(z.unknown()),
});
export type EffectHook = z.infer<typeof EffectHookSchema>;

export const WeaponDefSchema = z.object({
  id: z.string(),
  damageByClass: z.record(ArmorClassSchema, z.number().int()),
  minRangeMilli: z.number().int().min(0).default(0),
  maxRangeMilli: z.number().int().min(0),
  reloadTicks: z.number().int().min(1),
  splashRadiusMilli: z.number().int().min(0).default(0),
  friendlyFire: z.boolean().default(false),
  projectileSpeedMilliPerTick: z.number().int().min(0).default(0),
  projectileArcHeightMilli: z.number().int().min(0).default(0),
  burstCount: z.number().int().min(1).default(1),
  usesBallistics: z.boolean().default(false),
  requiresUnpacked: z.boolean().default(false),
  selfDestructOnHit: z.boolean().optional(),
});
export type WeaponDef = z.infer<typeof WeaponDefSchema>;

export const BuildingAuraDefSchema = z.object({
  radiusTiles: z.number().int().min(1).max(16),
  farmBonusPct: z.number().int().optional(),
  farmGoldPerDeposit: z.number().int().optional(),
  militaryTrainPct: z.number().int().optional(),
  buildSpeedPct: z.number().int().optional(),
  miningGatherPct: z.number().int().optional(),
  infantryHealPerInterval: z.number().int().optional(),
  buildingHealPerInterval: z.number().int().optional(),
  unitAttackPct: z.number().int().optional(),
  passiveGoldPer40Ticks: z.number().int().optional(),
  goldPerNearbyDistinctBuilding: z.number().int().optional(),
  goldPerNearbyHouse: z.number().int().optional(),
  prestigePer60Ticks: z.number().int().optional(),
  spawnEntityDefId: z.string().optional(),
  spawnIntervalTicks: z.number().int().min(20).optional(),
  spawnMaxNearby: z.number().int().min(1).optional(),
  isDomesticTradeHub: z.boolean().optional(),
  networkScalePerCopyPct: z.number().int().optional(),
  shipRepairPerInterval: z.number().int().optional(),
});
export type BuildingAuraDef = z.infer<typeof BuildingAuraDefSchema>;

export const WildlifeBehaviorDefSchema = z.object({
  temperament: z.enum(['docile', 'timid', 'retaliatory', 'aggressive']),
  aggroRadiusMilli: z.number().int().min(0).default(0),
  leashRadiusMilli: z.number().int().min(1000).default(8000),
  chaseSpeedMilliPerTick: z.number().int().min(20).default(92),
  bountyGold: z.number().int().min(0).default(0),
});
export type WildlifeBehaviorDef = z.infer<typeof WildlifeBehaviorDefSchema>;

export const RegimentDefSchema = z.object({
  size: z.number().int().positive().max(0x7fff_ffff),
  formation: FormationTypeSchema,
});
export type RegimentDef = z.infer<typeof RegimentDefSchema>;

export const EntityDefSchema = z.object({
  id: z.string(),
  name: z.string(),
  displayName: z.string(),
  kind: EntityKindSchema,
  regiment: RegimentDefSchema.optional(),
  archetype: RegimentArchetypeSchema.optional(),
  age: AgeIdSchema.default('dark'),
  tags: z.array(z.string()).default([]),
  cost: ResourceBundleSchema.optional(),
  livestockCost: LivestockCostSchema.optional(),
  trainTicks: z.number().int().min(0).default(0),
  buildTicks: z.number().int().min(0).default(0),
  populationCost: z.number().int().min(0).default(0),
  populationProvided: z.number().int().min(0).default(0),
  formationRank: z.number().int().min(0).max(10).default(5),
  footprint: z.object({
    shape: z.enum(['circle', 'grid']),
    radiusMilli: z.number().int().min(100).optional(),
    tilesX: z.number().int().min(1).optional(),
    tilesY: z.number().int().min(1).optional(),
    passabilityMask: z.number().int().min(0),
    blocksMovement: z.boolean().default(false),
    isGate: z.boolean().default(false),
    /** Fixed plot with a second, quarter-turned orientation. No extra cost or span upgrades. */
    quarterTurn: z.boolean().optional(),
    /** Alternative frontage with two one-tile wings enclosing a public street. */
    arcadeWidth: z.number().int().min(3).max(16).optional(),
    placementRule: z.enum(['land', 'coastal', 'shore_land']).optional(),
    variableSpan: z
      .object({
        min: z.number().int().min(1),
        max: z.number().int().min(1).max(8),
        defaultSpan: z.number().int().min(1).max(8),
        extraTileCost: ResourceBundleSchema,
        extraTileHp: z.number().int().min(0),
        extraTileBuildTicks: z.number().int().min(0),
        extraGarrisonPerTile: z.number().int().min(0).default(0),
      })
      .optional(),
  }),
  health: z
    .object({
      maxHp: z.number().int().min(1),
      armorByClass: z.record(ArmorClassSchema, z.number().int()).default({}),
      regenPerMinute: z.number().int().min(0).default(0),
    })
    .optional(),
  locomotion: z
    .object({
      speedMilliPerTick: z.number().int().min(0),
      turnRateDegPerTick: z.number().int().min(1).default(18),
    })
    .optional(),
  combat: z
    .object({
      weapons: z.array(WeaponDefSchema),
      aggroRangeMilli: z.number().int().min(0).default(6000),
    })
    .optional(),
  gatherer: z
    .object({
      carryCapacity: z.number().int().min(1),
      gatherPerTickMilli: z.record(ResourceTypeSchema, z.number().int().min(1)),
      buildPowerPerTick: z.number().int().min(1).default(10),
    })
    .optional(),
  dropOffResources: z.array(ResourceTypeSchema).optional(),
  resourceNode: z
    .object({
      resourceType: ResourceTypeSchema,
      initialAmount: z.number().int().min(1),
      maxGatherers: z.number().int().min(1).default(6),
      clearsObstacleOnDeplete: z.boolean().default(false),
      isFarm: z.boolean().default(false),
    })
    .optional(),
  production: z
    .object({
      trainableIds: z.array(z.string()).default([]),
      researchableIds: z.array(z.string()).default([]),
      canAdvanceAge: z.boolean().default(false),
    })
    .optional(),
  garrison: z
    .object({
      capacity: z.number().int().min(1),
      allowedTags: z.array(z.string()),
      extraArrowsPerUnit: z.number().min(0).default(0),
      speedBonusPerUnitPercent: z.number().int().min(0).default(0),
    })
    .optional(),
  buildingAura: BuildingAuraDefSchema.optional(),
  wildlifeBehavior: WildlifeBehaviorDefSchema.optional(),
  canBuildTags: z.array(z.string()).optional(),
  prosperityPoints: z.number().int().min(0).optional(),
  isTradeWaystation: z.boolean().optional(),
  gatherRateMultiplierPct: z.number().int().min(100).optional(),
  visionRadiusTiles: z.number().int().min(0).default(6),
  visualAssetKey: z.string(),
});
export type EntityDef = z.infer<typeof EntityDefSchema>;

export const TechDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  description: z.string(),
  age: AgeIdSchema,
  cost: ResourceBundleSchema,
  researchTicks: z.number().int().min(1),
  requiresTechIds: z.array(z.string()).default([]),
  exclusiveGroup: z.string().optional(),
  researchedAtIds: z.array(z.string()),
  modifiers: z.array(StatModifierSchema).default([]),
  hooks: z.array(EffectHookSchema).default([]),
  unlocksEntityIds: z.array(z.string()).default([]),
  displayNameOverrides: z.record(z.string(), z.string()).optional(),
  replacesEntity: z
    .object({
      fromId: z.string(),
      toId: z.string(),
    })
    .optional(),
  iconKey: z.string().optional(),
});
export type TechDef = z.infer<typeof TechDefSchema>;

export const AgeBranchDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  subtitle: z.string(),
  description: z.string(),
  focus: z.enum(['economy', 'military']),
  landmarkBuildingId: z.string().optional(),
  modifiers: z.array(StatModifierSchema).default([]),
  grantResources: ResourceBundleSchema.optional(),
  grantUnits: z
    .array(
      z.object({
        defId: z.string(),
        count: z.number().int().min(1),
      }),
    )
    .default([]),
  fallbackUnitDefId: z.string().optional(),
});
export type AgeBranchDef = z.infer<typeof AgeBranchDefSchema>;

export const AgeDefSchema = z.object({
  id: AgeIdSchema,
  order: z.number().int().min(1),
  displayName: z.string(),
  advanceCost: ResourceBundleSchema,
  advanceTicks: z.number().int().min(0),
  requiredPreviousAgeBuildings: z.number().int().min(0).default(0),
  branches: z.array(AgeBranchDefSchema).default([]),
});
export type AgeDef = z.infer<typeof AgeDefSchema>;

export const AbilityDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  description: z.string(),
  hotkey: z.string().default('F'),
  appliesToTags: z.array(z.string()).default([]),
  appliesToDefIds: z.array(z.string()).default([]),
  durationTicks: z.number().int().min(1),
  cooldownTicks: z.number().int().min(1),
  effects: z.object({
    meleeArmorAdd: z.number().int().default(0),
    pierceArmorAdd: z.number().int().default(0),
    speedPct: z.number().int().default(0),
    attackCooldownPct: z.number().int().default(0),
    chargeInstant: z.boolean().default(false),
  }),
});
export type AbilityDef = z.infer<typeof AbilityDefSchema>;

export const RoyalEdictDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  description: z.string(),
  prestigeCost: z.number().int().min(1),
  durationTicks: z.number().int().min(1),
  cooldownTicks: z.number().int().min(1),
  grantResources: ResourceBundleSchema.optional(),
  spawnUnitsAtTc: z
    .array(
      z.object({
        defId: z.string(),
        count: z.number().int().min(1),
      }),
    )
    .default([]),
  effects: z.object({
    trainSpeedPct: z.number().int().default(0),
    gatherRatePct: z.number().int().default(0),
    buildSpeedPct: z.number().int().default(0),
    unitSpeedPct: z.number().int().default(0),
    attackCooldownPct: z.number().int().default(0),
    armorAdd: z.number().int().default(0),
    goldIncomeMultiplierPct: z.number().int().default(0),
  }),
});
export type RoyalEdictDef = z.infer<typeof RoyalEdictDefSchema>;

export const DiplomaticPersonalitySchema = z.enum([
  'ambitious',
  'guardian',
  'opportunist',
  'mercantile',
  'vengeful',
  'balancer',
]);
export type DiplomaticPersonality = z.infer<typeof DiplomaticPersonalitySchema>;

export const CivAIProfileSchema = z.object({
  playstyleName: z.string(),
  powerSpikeAge: AgeIdSchema,
  aggression: z.number().int().min(0).max(100),
  boomBias: z.number().int().min(0).max(100),
  tradeBias: z.number().int().min(0).max(100),
  fortifyBias: z.number().int().min(0).max(100),
  forwardBuildBias: z.number().int().min(0).max(100).default(20),
  raidHarassWeight: z.number().int().min(0).max(100).default(30),
  uniqueBuildingTargetCount: z.number().int().min(1).max(6).default(1),
  diplomacyPersonality: DiplomaticPersonalitySchema.optional(),
  ageUpFocus: z.object({
    feudal: z.enum(['economy', 'military']),
    castle: z.enum(['economy', 'military']),
    imperial: z.enum(['economy', 'military']),
  }),
  preferredDoctrineId: z.string().optional(),
  preferredUnitTags: z.array(z.string()).default([]),
  avoidUnitTags: z.array(z.string()).default([]),
  counterPriorityTags: z.array(z.string()).default([]),
  ecoPriorityWeights: z.object({
    food: z.number().int().min(10).max(100),
    wood: z.number().int().min(10).max(100),
    gold: z.number().int().min(10).max(100),
    stone: z.number().int().min(0).max(100),
  }),
});
export type CivAIProfile = z.infer<typeof CivAIProfileSchema>;

export const CivilizationDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  englishName: z.string(),
  tagline: z.string(),
  archStyle: ArchStyleIdSchema,
  startingResources: ResourceBundleSchema,
  startingUnits: z.array(
    z.object({
      defId: z.string(),
      count: z.number().int().min(1),
    }),
  ),
  modifiers: z.array(StatModifierSchema).default([]),
  hooks: z.array(EffectHookSchema).default([]),
  mechanics: CivMechanicsSchema.optional(),
  uniqueUnitId: z.string(),
  extraUniqueUnitIds: z.array(z.string()).optional(),
  uniqueBuildingId: z.string().optional(),
  extraUniqueBuildingIds: z.array(z.string()).optional(),
  uniqueTechIds: z.array(z.string()),
  disabledEntityIds: z.array(z.string()).default([]),
  disabledTechIds: z.array(z.string()).default([]),
  replacesEntities: z.record(z.string(), z.string()).default({}),
  aiPreferredStrategy: z.enum([
    'feudal_scout_rush',
    'archer_push',
    'fast_castle_knights',
    'boom_eco',
  ]),
  aiProfile: CivAIProfileSchema.optional(),
  emblemKey: z.string().optional(),
});
export type CivilizationDef = z.infer<typeof CivilizationDefSchema>;

export const MapTemplateDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  description: z.string(),
  biome: z.enum([
    'temperate',
    'forest',
    'golden_highland',
    'riverlands',
    'desert',
    'alpine',
    'archipelago',
    'mineral_crater',
    'east_asia_jiangnan',
    'japanese_sakura',
    'european_valley',
    'desert_oasis',
    'nordic_fjord',
  ]),
  defaultSizeTiles: z.number().int().min(48).max(256).default(96),
  waterCoveragePercent: z.number().int().min(0).max(75).default(5),
  forestDensityPercent: z.number().int().min(5).max(80).default(22),
  elevationBands: z.number().int().min(1).max(6).default(3),
  centerResourceCluster: z.boolean().default(false),
});
export type MapTemplateDef = z.infer<typeof MapTemplateDefSchema>;

export const TriggerDefSchema = z.object({
  id: z.string(),
  name: z.string(),
  enabled: z.boolean().default(true),
  looping: z.boolean().default(false),
  event: z.enum([
    'onTick',
    'onEntityDied',
    'onBuildingCompleted',
    'onAgeAdvanced',
    'onRelicDeposited',
  ]),
  conditions: z.array(
    z.object({
      type: z.string(),
      params: z.record(z.unknown()),
    }),
  ),
  actions: z.array(
    z.object({
      type: z.string(),
      params: z.record(z.unknown()),
    }),
  ),
});
export type TriggerDef = z.infer<typeof TriggerDefSchema>;

export const EconomicPolicyDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  subtitle: z.string(),
  description: z.string(),
  cooldownTicks: z.number().int().min(1).default(600),
  modifiers: z.array(StatModifierSchema).default([]),
  prosperityTaxBonusPct: z.number().int().default(0),
  tradeYieldPct: z.number().int().default(0),
  marketFeeDiscountPct: z.number().int().default(0),
});
export type EconomicPolicyDef = z.infer<typeof EconomicPolicyDefSchema>;

export const ImperialDoctrineDefSchema = z.object({
  id: z.string(),
  displayName: z.string(),
  subtitle: z.string(),
  description: z.string(),
  minAge: AgeIdSchema.default('castle'),
  prestigeCost: z.number().int().min(1),
  modifiers: z.array(StatModifierSchema).default([]),
  fortRepairPer40Ticks: z.number().int().min(0).default(0),
  tradeYieldPct: z.number().int().default(0),
  marketNoPricePenalty: z.boolean().default(false),
});
export type ImperialDoctrineDef = z.infer<typeof ImperialDoctrineDefSchema>;

export const ProsperityTierDefSchema = z.object({
  tier: z.number().int().min(1).max(3),
  label: z.string(),
  minScore: z.number().int().min(1),
  taxGoldPer60Ticks: z.number().int().min(0),
  villagerTrainPct: z.number().int().min(0),
  tcAttackBonusPct: z.number().int().min(0),
});
export type ProsperityTierDef = z.infer<typeof ProsperityTierDefSchema>;

export const TurretUpgradeDefSchema = z.object({
  id: TurretUpgradeIdSchema,
  displayName: z.string(),
  description: z.string(),
  minAge: AgeIdSchema,
  cost: ResourceBundleSchema,
  researchTicks: z.number().int().min(1),
  applicableTags: z.array(z.string()).min(1),
  weapon: WeaponDefSchema,
  visualAssetKey: z.string(),
});
export type TurretUpgradeDef = z.infer<typeof TurretUpgradeDefSchema>;

export const ContentPackSchema = z.object({
  ruleset: RulesetIdSchema.optional(),
  id: z.string(),
  version: z.string(),
  displayName: z.string(),
  dependencies: z.array(z.string()).default([]),
  ages: z.array(AgeDefSchema).default([]),
  entities: z.array(EntityDefSchema).default([]),
  techs: z.array(TechDefSchema).default([]),
  civilizations: z.array(CivilizationDefSchema).default([]),
  mapTemplates: z.array(MapTemplateDefSchema).default([]),
  /** Desktop maps (docs/MAPS.md); the browser templates above stay for parity tests only. */
  mapSkeletons: z.array(MapSkeletonDefSchema).default([]),
  triggers: z.array(TriggerDefSchema).default([]),
  abilities: z.array(AbilityDefSchema).default([]),
  edicts: z.array(RoyalEdictDefSchema).default([]),
  economicPolicies: z.array(EconomicPolicyDefSchema).default([]),
  doctrines: z.array(ImperialDoctrineDefSchema).default([]),
  prosperityTiers: z.array(ProsperityTierDefSchema).default([]),
  turretUpgrades: z.array(TurretUpgradeDefSchema).default([]),
});
export type ContentPack = z.infer<typeof ContentPackSchema>;
