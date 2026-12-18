import { z } from 'zod';
import { ResourceBundleSchema, ResourceTypeSchema } from './primitives.js';

const definitionId = z.string().min(1);
const definitionIds = z.array(definitionId).min(1);
const positive = z.number().int().min(1);
const nonnegative = z.number().int().min(0);
const shareBps = nonnegative.max(10_000);
export const AdvancingAgeSchema = z.enum(['feudal', 'castle', 'imperial']);
export type AdvancingAge = z.infer<typeof AdvancingAgeSchema>;

export const LivestockCostSchema = z.object({
  livestockDefId: definitionId,
  count: positive,
});
export type LivestockCost = z.infer<typeof LivestockCostSchema>;

export const DesktopHudPastureSchema = z.object({
  pastureId: positive.max(0xffff_ffff),
  livestockCount: nonnegative,
  capacity: positive,
});
export type DesktopHudPasture = z.infer<typeof DesktopHudPastureSchema>;

export const AgeProgressSourceSchema = z.enum(['prosperity', 'plunder', 'renown', 'trade_scale', 'food', 'gold', 'fame', 'patent']);
export type AgeProgressSource = z.infer<typeof AgeProgressSourceSchema>;

export const AgeProgressMechanicSchema = z.object({
  transitions: z.array(z.object({
    targetAge: AdvancingAgeSchema,
    threshold: positive.max(0x7fff_ffff),
    goldCost: positive.optional(),
    sources: z.array(z.object({
      kind: AgeProgressSourceSchema,
      maxPoints: positive.max(0x7fff_ffff),
    })).min(1),
  })).min(1),
});
export type AgeProgressMechanic = z.infer<typeof AgeProgressMechanicSchema>;

/** All values are progress points after the civilization's conversion rules. */
export const DesktopHudAgeProgressSchema = z.object({
  targetAge: AdvancingAgeSchema,
  current: nonnegative.max(0x7fff_ffff),
  threshold: positive.max(0x7fff_ffff),
  sources: z.array(z.object({
    kind: AgeProgressSourceSchema,
    points: nonnegative.max(0x7fff_ffff),
  })).min(1),
});
export type DesktopHudAgeProgress = z.infer<typeof DesktopHudAgeProgressSchema>;

export const DesktopHudWardSchema = z.object({
  tileX: nonnegative,
  tileY: nonnegative,
  buildingCount: nonnegative,
  combinations: z.array(z.object({
    id: definitionId,
    matchedTags: z.array(definitionId),
    requiredTags: definitionIds,
  })),
});

export const DesktopHudOfficialSchema = z.object({
  entityId: positive.max(0xffff_ffff),
  targetEntityId: positive.max(0xffff_ffff).optional(),
  taxCollected: nonnegative,
});

export const DesktopHudNetworkSchema = z.object({
  entityIds: z.array(positive.max(0xffff_ffff)).min(1),
});

export const MercenaryOfferSchema = z.object({
  id: definitionId,
  goldCost: positive,
  units: z.array(z.object({ unitDefId: definitionId, count: positive })).min(1),
});

export const DesktopHudMercenarySchema = z.object({
  round: nonnegative,
  ticksUntilRefresh: positive,
  offers: z.array(MercenaryOfferSchema),
});

export const DesktopHudFameSchema = z.object({
  earned: nonnegative,
  balance: nonnegative,
  raidCount: nonnegative,
  heroDeeds: nonnegative,
});

export const DesktopHudVeteranSchema = z.object({
  entityId: positive.max(0xffff_ffff),
  participations: nonnegative,
  rank: nonnegative.max(3),
  name: definitionId.optional(),
});

export const DesktopHudLandingBuffSchema = z.object({
  entityId: positive.max(0xffff_ffff),
  remainingTicks: positive,
});

export const DesktopHudCaptiveSchema = z.object({
  entityId: positive.max(0xffff_ffff),
  formerOwnerId: nonnegative,
  /** Unit escorting this prisoner (absent once delivered). */
  targetEntityId: positive.max(0xffff_ffff).optional(),
  /** Assigned destination while travelling, or the holding altar after delivery. */
  buildingId: positive.max(0xffff_ffff).optional(),
  status: z.enum(['escorting', 'held']),
});

export const DesktopHudCaptureTotalsSchema = z.object({
  captured: nonnegative,
  delivered: nonnegative,
  rescued: nonnegative,
  redeemed: nonnegative,
  laborers: nonnegative,
});

export const DesktopHudTempleSchema = z.object({
  entityId: positive.max(0xffff_ffff),
  level: nonnegative,
  targetAge: AdvancingAgeSchema.optional(),
  remainingTicks: nonnegative.optional(),
});

export const DesktopHudSolarPhaseSchema = z.object({
  id: definitionId,
  remainingTicks: positive,
});

export const SubvertModeSchema = z.enum(['truce', 'defect', 'recruit_building', 'buy_ally', 'free_vassal']);
export type SubvertMode = z.infer<typeof SubvertModeSchema>;

const entityKey = positive.max(0xffff_ffff);
const subvertTarget = {
  mode: SubvertModeSchema,
  targetEntityId: entityKey.optional(),
  targetPlayerId: nonnegative.optional(),
  patronPlayerId: nonnegative.optional(),
};
export const DesktopHudSubvertQuoteSchema = z.object({ ...subvertTarget, goldCost: positive });
export const DesktopHudSubvertSchema = z.object({
  quotes: z.array(DesktopHudSubvertQuoteSchema),
  uses: nonnegative,
  defections: nonnegative,
  truces: nonnegative,
});
export const DesktopHudDistrictSchema = z.object({
  entityId: entityKey, radiusTiles: positive, entityIds: z.array(entityKey),
  unitDefId: definitionId, cost: ResourceBundleSchema,
});
export const DesktopHudFoundrySchema = z.object({
  entityId: entityKey, ore: nonnegative, arms: nonnegative, progressTicks: nonnegative,
  status: z.enum(['waiting_ore', 'waiting_charcoal', 'smelting', 'ready']),
  connectedArmory: z.boolean(),
});
export const DesktopHudChainSchema = z.object({
  arms: nonnegative, produced: nonnegative, delivered: nonnegative,
  spent: nonnegative, refitted: nonnegative, foundries: z.array(DesktopHudFoundrySchema),
});
export const DesktopHudRailSchema = z.object({
  buildingId: entityKey, entityId: entityKey.optional(), targetEntityId: entityKey.optional(),
  entityIds: z.array(entityKey),
  status: z.enum(['no_track', 'to_mine', 'to_foundry', 'depleted', 'no_cart']),
  cargo: nonnegative,
});
export const DesktopHudRefitSchema = z.object({
  entityId: entityKey, buildingId: entityKey, toDefId: definitionId,
  arms: positive, resources: ResourceBundleSchema,
});
export const DesktopHudPatentsSchema = z.object({
  earned: nonnegative, balance: nonnegative, researched: nonnegative,
});

export const DesktopHudMechanicsSchema = z.object({
  plunderBalance: nonnegative,
  pastures: z.array(DesktopHudPastureSchema),
  ageProgress: DesktopHudAgeProgressSchema.optional(),
  pendingAgeBranch: z.object({
    targetAge: AdvancingAgeSchema,
    choices: z.array(z.object({ id: definitionId, displayName: z.string().min(1) })).min(2).max(3),
  }).optional(),
  packedBuildingCount: nonnegative,
  wards: z.array(DesktopHudWardSchema).optional(),
  officials: z.array(DesktopHudOfficialSchema).optional(),
  networks: z.array(DesktopHudNetworkSchema).optional(),
  mercenary: DesktopHudMercenarySchema.optional(),
  fame: DesktopHudFameSchema.optional(),
  veterans: z.array(DesktopHudVeteranSchema).optional(),
  landingBuffs: z.array(DesktopHudLandingBuffSchema).optional(),
  landingCount: nonnegative.optional(),
  captives: z.array(DesktopHudCaptiveSchema).optional(),
  captureTotals: DesktopHudCaptureTotalsSchema.optional(),
  temples: z.array(DesktopHudTempleSchema).optional(),
  solarPhase: DesktopHudSolarPhaseSchema.optional(),
  subvert: DesktopHudSubvertSchema.optional(),
  districts: z.array(DesktopHudDistrictSchema).optional(),
  districtLevies: nonnegative.optional(),
  fortificationTier: nonnegative.optional(),
  chain: DesktopHudChainSchema.optional(),
  rails: z.array(DesktopHudRailSchema).optional(),
  patents: DesktopHudPatentsSchema.optional(),
  refits: z.array(DesktopHudRefitSchema).optional(),
});
export type DesktopHudMechanics = z.infer<typeof DesktopHudMechanicsSchema>;

export const EstateMechanicSchema = z.object({
  manorDefId: definitionId,
  beneficiaryDefIds: definitionIds,
  radiusTiles: positive,
  gatherBonusBps: nonnegative,
  tithe: z.object({
    collectorDefId: definitionId,
    sourceResource: ResourceTypeSchema,
    targetResource: ResourceTypeSchema,
    shareBps,
  }).optional(),
});
export type EstateMechanic = z.infer<typeof EstateMechanicSchema>;

export const InfluenceMechanicSchema = z.object({
  anchors: z.array(z.object({ buildingDefId: definitionId, radiusTiles: positive })).min(1),
  terrainAnchors: z.array(z.object({
    terrain: z.enum(['shallow_water', 'deep_water']),
    radiusTiles: positive,
  })).optional(),
  exemptBuildingDefIds: z.array(definitionId),
});
export type InfluenceMechanic = z.infer<typeof InfluenceMechanicSchema>;

export const AgeBranchMechanicSchema = z.object({
  transitions: z.array(z.object({
    targetAge: AdvancingAgeSchema,
    choices: z.array(z.object({
      id: definitionId,
      displayName: z.string().min(1),
      unlockEntityDefIds: z.array(definitionId),
      unlockTechIds: z.array(definitionId),
    })).min(2).max(3),
  })).min(1),
});
export type AgeBranchMechanic = z.infer<typeof AgeBranchMechanicSchema>;

export const HerdMechanicSchema = z.object({
  pastures: z.array(z.object({
    pastureDefId: definitionId,
    livestockDefId: definitionId,
    capacity: positive,
    birthIntervalTicks: positive,
    slaughterSiteDefIds: definitionIds,
    slaughterTicks: positive,
    foodPerAnimal: positive,
    captureRadiusMilli: positive,
  })).min(1),
});
export type HerdMechanic = z.infer<typeof HerdMechanicSchema>;

export const PlunderMechanicSchema = z.object({
  rewards: z.array(z.object({
    trigger: z.enum(['destroy_building', 'kill_unit', 'raid_resource']),
    targetDefIds: definitionIds,
    amount: positive,
    perTargetCooldownTicks: nonnegative,
  })).min(1),
  ageCosts: z.array(z.object({
    targetAge: AdvancingAgeSchema,
    plunder: positive,
    resources: ResourceBundleSchema,
  })),
});
export type PlunderMechanic = z.infer<typeof PlunderMechanicSchema>;

export const PackableMechanicSchema = z.object({
  recipes: z.array(z.object({
    buildingDefId: definitionId,
    wagonDefId: definitionId,
    packTicks: positive,
    unpackTicks: positive,
  })).min(1),
});
export type PackableMechanic = z.infer<typeof PackableMechanicSchema>;

export const WardMechanicSchema = z.object({
  gridSizeTiles: positive,
  snapStepTiles: positive,
  combinations: z.array(z.object({
    id: definitionId,
    requiredTags: definitionIds,
    gatherBonusBps: nonnegative,
    productionBonusBps: nonnegative,
  })).min(1),
  officialDefId: definitionId,
  taxIntervalTicks: positive,
  taxPerBuilding: nonnegative,
  taxPerCombination: nonnegative,
});
export type WardMechanic = z.infer<typeof WardMechanicSchema>;

export const NetworkMechanicSchema = z.object({
  buildingTags: definitionIds,
  linkRadiusTiles: positive,
  sharedVision: z.boolean(),
  visionPerNodeTiles: nonnegative,
  tradeBonusPerNodeBps: nonnegative,
  serviceRadiusTiles: positive.optional(),
  repairHpPerSecond: positive.optional(),
  trainingRefundBps: shareBps.optional(),
});
export type NetworkMechanic = z.infer<typeof NetworkMechanicSchema>;

export const MercenaryMechanicSchema = z.object({
  marketDefId: definitionId,
  refreshTicks: positive,
  offerCount: positive,
  pool: z.array(MercenaryOfferSchema).min(1),
});
export type MercenaryMechanic = z.infer<typeof MercenaryMechanicSchema>;

export const FameMechanicSchema = z.object({
  unitKillPoints: nonnegative,
  buildingKillPoints: nonnegative,
  raidPoints: nonnegative,
  raidTargetTags: definitionIds,
  raidCooldownTicks: positive,
  heroDeedPoints: nonnegative,
  heroDefId: definitionId,
  heroFameCost: positive,
});
export type FameMechanic = z.infer<typeof FameMechanicSchema>;

export const VeterancyMechanicSchema = z.object({
  unitTags: definitionIds,
  assistWindowTicks: positive,
  thresholds: z.array(positive).length(3),
  rankNames: definitionIds,
});
export type VeterancyMechanic = z.infer<typeof VeterancyMechanicSchema>;

export const LandingBuffMechanicSchema = z.object({
  transportTags: definitionIds,
  unitTags: definitionIds,
  durationTicks: positive,
  moveSpeedPct: nonnegative,
  attackSpeedPct: nonnegative,
});
export type LandingBuffMechanic = z.infer<typeof LandingBuffMechanicSchema>;

export const CaptureMechanicSchema = z.object({
  captorDefIds: definitionIds,
  immuneTags: z.array(definitionId),
  hpThresholdBps: positive.max(10_000),
  altarDefIds: definitionIds,
  rescueRadiusMilli: positive,
  resourceReward: ResourceBundleSchema,
  laborerDefId: definitionId,
});
export type CaptureMechanic = z.infer<typeof CaptureMechanicSchema>;

export const TerraceMechanicSchema = z.object({
  buildingDefIds: definitionIds,
  slopeBonusBps: nonnegative,
});
export type TerraceMechanic = z.infer<typeof TerraceMechanicSchema>;

export const StagedBuildingMechanicSchema = z.object({
  buildingDefId: definitionId,
  stages: z.array(z.object({
    targetAge: AdvancingAgeSchema,
    resources: ResourceBundleSchema,
    captives: nonnegative,
    baseTicks: positive,
    unlockEntityDefIds: z.array(definitionId),
    unlockTechIds: z.array(definitionId),
  })).min(1),
});
export type StagedBuildingMechanic = z.infer<typeof StagedBuildingMechanicSchema>;

export const SolarCycleMechanicSchema = z.object({
  phases: z.array(z.object({
    id: definitionId,
    durationTicks: positive,
    tributeDurationBps: positive,
  })).min(1),
});
export type SolarCycleMechanic = z.infer<typeof SolarCycleMechanicSchema>;

export const SubvertMechanicSchema = z.object({
  baseGold: positive, goldPerUnit: nonnegative, valueBps: nonnegative,
  diplomaticGold: positive, truceTicks: positive,
  mercenaryTags: definitionIds, neutralBuildingTags: definitionIds,
});
export const DistrictMechanicSchema = z.object({
  buildingDefIds: definitionIds, unitDefId: definitionId, unitCount: positive,
  radiusTiles: positive, costBps: shareBps, outsideAttackBps: shareBps,
});
export const FortificationMechanicSchema = z.object({
  buildingTags: definitionIds, hpPctPerAge: nonnegative, armorPerAge: nonnegative,
});

const armsCost = z.object({ id: definitionId, arms: positive });
export const ChainMechanicSchema = z.object({
  foundryDefId: definitionId, armoryDefId: definitionId,
  orePerBatch: positive, woodPerBatch: positive, armsPerBatch: positive,
  batchTicks: positive, adjacencyBonusBps: nonnegative,
  unitCosts: z.array(armsCost), techCosts: z.array(armsCost),
});
export const RailMechanicSchema = z.object({
  trackDefId: definitionId, cartDefId: definitionId, mineDefIds: definitionIds,
  cargoCapacity: positive, linkRadiusTiles: positive,
});
export const PatentMechanicSchema = z.object({
  pointsPerTech: positive, bonusPerPriorTech: nonnegative,
});
export const RefitMechanicSchema = z.object({
  armoryDefId: definitionId,
  recipes: z.array(z.object({
    fromDefId: definitionId, toDefId: definitionId, arms: positive, resources: ResourceBundleSchema,
  })).min(1),
});

/** Optional in legacy CivilizationDef rows. Desktop content enables individual modules. */
export const CivMechanicsSchema = z.object({
  /** Ground plans in the building's front-facing frame (local X, then depth). */
  buildingPlots: z.array(z.object({
    buildingDefId: definitionId,
    tilesX: positive.max(16),
    tilesY: positive.max(16),
    /** For a compact square only: a larger street-spanning frontage. */
    arcadeWidth: positive.min(3).max(16).optional(),
  })).optional(),
  ageProgress: AgeProgressMechanicSchema.optional(),
  estate: EstateMechanicSchema.optional(),
  influence: InfluenceMechanicSchema.optional(),
  ageBranch: AgeBranchMechanicSchema.optional(),
  herd: HerdMechanicSchema.optional(),
  plunder: PlunderMechanicSchema.optional(),
  packable: PackableMechanicSchema.optional(),
  ward: WardMechanicSchema.optional(),
  network: NetworkMechanicSchema.optional(),
  mercenary: MercenaryMechanicSchema.optional(),
  fame: FameMechanicSchema.optional(),
  veterancy: VeterancyMechanicSchema.optional(),
  landingBuff: LandingBuffMechanicSchema.optional(),
  capture: CaptureMechanicSchema.optional(),
  terrace: TerraceMechanicSchema.optional(),
  stagedBuilding: StagedBuildingMechanicSchema.optional(),
  solarCycle: SolarCycleMechanicSchema.optional(),
  subvert: SubvertMechanicSchema.optional(),
  district: DistrictMechanicSchema.optional(),
  fortification: FortificationMechanicSchema.optional(),
  chain: ChainMechanicSchema.optional(),
  rail: RailMechanicSchema.optional(),
  patent: PatentMechanicSchema.optional(),
  refit: RefitMechanicSchema.optional(),
});
export type CivMechanics = z.infer<typeof CivMechanicsSchema>;

const order = z.object({ playerId: nonnegative, queued: z.boolean().optional() });
const event = z.object({ tick: nonnegative, playerId: nonnegative });

/** Proposed SimCommand variants for the desktop dispatcher. */
export const DesktopMechanicCommandSchema = z.discriminatedUnion('type', [
  order.extend({ type: z.literal('subvert'), ...subvertTarget }),
  order.extend({ type: z.literal('levy_district'), buildingId: entityKey }),
  order.extend({ type: z.literal('refit_unit'), entityId: entityKey, buildingId: entityKey, toDefId: definitionId }),
  order.extend({ type: z.literal('redeem_captive'), entityId: positive.max(0xffff_ffff), mode: z.enum(['resources', 'labor']) }),
  order.extend({ type: z.literal('hire_mercenaries'), buildingId: positive, offerId: definitionId, round: nonnegative }),
  order.extend({ type: z.literal('pack_building'), entityId: entityKey }),
  order.extend({ type: z.literal('unpack_building'), entityId: entityKey, tileX: nonnegative.max(255), tileY: nonnegative.max(255) }),
  order.extend({ type: z.literal('slaughter_herd'), buildingId: entityKey, livestockIds: z.array(positive.max(0x7fff_ffff)).min(1).max(1024) }),
  order.extend({ type: z.literal('select_age_branch'), targetAge: AdvancingAgeSchema, branchId: definitionId }),
]);
export type DesktopMechanicCommand = z.infer<typeof DesktopMechanicCommandSchema>;

/** Proposed SimEvent variants for mechanics state changes. */
export const DesktopMechanicEventSchema = z.discriminatedUnion('type', [
  event.extend({ type: z.literal('mercenaries_hired'), buildingId: positive, offerId: definitionId, goldCost: positive }),
  event.extend({ type: z.literal('estate_bonus_applied'), manorId: positive, workplaceId: positive, bonus: positive }),
  event.extend({ type: z.literal('estate_tithe_paid'), manorId: positive, collectorId: positive, resource: ResourceTypeSchema, amount: positive }),
  event.extend({ type: z.literal('herd_born'), pastureId: positive, livestockId: positive }),
  event.extend({ type: z.literal('herd_slaughtered'), buildingId: positive, livestockIds: z.array(positive).min(1), food: positive }),
  event.extend({ type: z.literal('herd_driven_off'), pastureId: positive, livestockId: positive, formerOwnerId: nonnegative }),
  event.extend({ type: z.literal('plunder_awarded'), targetId: positive, amount: positive, balance: nonnegative }),
  event.extend({ type: z.literal('building_packed'), entityId: positive, buildingDefId: definitionId, wagonDefId: definitionId }),
  event.extend({ type: z.literal('building_unpacked'), entityId: positive, buildingDefId: definitionId, tileX: nonnegative, tileY: nonnegative }),
  event.extend({ type: z.literal('age_branch_selected'), targetAge: AdvancingAgeSchema, branchId: definitionId }),
]);
export type DesktopMechanicEvent = z.infer<typeof DesktopMechanicEventSchema>;
