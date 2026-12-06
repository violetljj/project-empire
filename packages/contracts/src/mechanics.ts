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

export const AgeProgressSourceSchema = z.enum(['prosperity', 'plunder', 'renown', 'trade_scale', 'food', 'gold']);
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
});
export type NetworkMechanic = z.infer<typeof NetworkMechanicSchema>;

export const MercenaryMechanicSchema = z.object({
  marketDefId: definitionId,
  refreshTicks: positive,
  offerCount: positive,
  pool: z.array(MercenaryOfferSchema).min(1),
});
export type MercenaryMechanic = z.infer<typeof MercenaryMechanicSchema>;

/** Optional in legacy CivilizationDef rows. Desktop content enables individual modules. */
export const CivMechanicsSchema = z.object({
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
});
export type CivMechanics = z.infer<typeof CivMechanicsSchema>;

const order = z.object({ playerId: nonnegative, queued: z.boolean().optional() });
const event = z.object({ tick: nonnegative, playerId: nonnegative });

/** Proposed SimCommand variants for the desktop dispatcher. */
export const DesktopMechanicCommandSchema = z.discriminatedUnion('type', [
  order.extend({ type: z.literal('hire_mercenaries'), buildingId: positive, offerId: definitionId, round: nonnegative }),
  order.extend({ type: z.literal('pack_building'), entityId: positive }),
  order.extend({ type: z.literal('unpack_building'), entityId: positive, tileX: nonnegative, tileY: nonnegative }),
  order.extend({ type: z.literal('slaughter_herd'), buildingId: positive, livestockIds: z.array(positive).min(1) }),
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
