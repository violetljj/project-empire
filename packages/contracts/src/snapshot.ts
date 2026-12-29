import { z } from 'zod';
import { DebugFlagsSchema } from './commands.js';
import { WildlifeBehaviorDefSchema } from './content.js';
import { DesktopHudMechanicsSchema, DesktopMechanicEventSchema } from './mechanics.js';
import {
  AgeIdSchema,
  ArchStyleIdSchema,
  AutopilotModeSchema,
  CampaignDirectiveSchema,
  CombatStanceSchema,
  DiplomaticStanceSchema,
  EntityActionStateSchema,
  EntityKindSchema,
  FogState,
  FormationTypeSchema,
  HeroicDossierSchema,
  HistoricalLandmarkSchema,
  RegionValueSchema,
  RegimentArchetypeSchema,
  ResourceBundleSchema,
  ResourceTypeSchema,
  SeasonIdSchema,
  StrategicIntentSchema,
  TurretUpgradeIdSchema,
  Vec2iSchema,
  VictoryCountdownSchema,
  VillagerRoleSchema,
  WorkPrioritySchema,
} from './primitives.js';

export const ProductionQueueItemViewSchema = z.object({
  kind: z.enum(['unit', 'tech', 'age']),
  id: z.string(),
  branchId: z.string().optional(),
  progressTicks: z.number().int().min(0),
  totalTicks: z.number().int().min(1),
});
export type ProductionQueueItemView = z.infer<typeof ProductionQueueItemViewSchema>;

export const DesktopEntityActivitySchema = z.enum(['idle', 'move', 'attack', 'gather', 'build', 'death']);
export type DesktopEntityActivity = z.infer<typeof DesktopEntityActivitySchema>;

const permille = z.number().int().min(0).max(1_000);
const entityId = z.number().int().positive().max(0xffff_ffff);

const regimentId = z.number().int().positive().max(0x7fff_ffff);
export const RegimentStateSchema = z.enum(['idle', 'moving', 'engaged', 'charging', 'braced', 'charge_blocked', 'wavering', 'withdrawing', 'routing']);
export type RegimentState = z.infer<typeof RegimentStateSchema>;
export const RegimentViewSchema = z.object({
  id: regimentId,
  defId: z.string(),
  archetype: RegimentArchetypeSchema,
  members: z.array(z.number().int().positive().max(0x7fff_ffff)),
  size: z.number().int().positive().max(0x7fff_ffff),
  formation: FormationTypeSchema,
  stance: CombatStanceSchema,
  state: RegimentStateSchema,
  /** Visible members' center in milli-tiles and heading in milli-degrees. */
  center: Vec2iSchema,
  facing: z.number().int(),
});
export type RegimentView = z.infer<typeof RegimentViewSchema>;
export const EngagementVerdictSchema = z.enum(['advantage', 'even', 'disadvantage']);
export type EngagementVerdict = z.infer<typeof EngagementVerdictSchema>;
export const EngagementReasonSchema = z.enum(['counter', 'numbers', 'condition', 'even']);
export type EngagementReason = z.infer<typeof EngagementReasonSchema>;
export const EngagementForecastSchema = z.object({
  verdict: EngagementVerdictSchema,
  reason: EngagementReasonSchema,
  ourArchetype: RegimentArchetypeSchema.optional(),
  theirArchetype: RegimentArchetypeSchema.optional(),
});
export type EngagementForecast = z.infer<typeof EngagementForecastSchema>;

const cityCount = z.number().int().nonnegative().max(0x7fff_ffff);
export const CityNeedSchema = z.enum(['food', 'market', 'protection']);
export type CityNeed = z.infer<typeof CityNeedSchema>;
export const ResidentStateSchema = z.enum(['idle', 'working', 'hauling', 'drafted', 'sheltered']);
export type ResidentState = z.infer<typeof ResidentStateSchema>;
export const WorkersViewSchema = z.object({
  assigned: cityCount,
  slots: cityCount,
  priority: WorkPrioritySchema,
});
export type WorkersView = z.infer<typeof WorkersViewSchema>;
export const WorkplaceOutputSchema = z.enum(['normal', 'slowed', 'stopped']);
export type WorkplaceOutput = z.infer<typeof WorkplaceOutputSchema>;
export const WorkplaceStopReasonSchema = z.enum(['blocked', 'sheltered', 'no_workers']);
export type WorkplaceStopReason = z.infer<typeof WorkplaceStopReasonSchema>;
export const NeedGapSchema = z.object({ need: CityNeedSchema, houses: cityCount.positive() });
export type NeedGap = z.infer<typeof NeedGapSchema>;
export const ResidentCountsSchema = z.object({
  idle: cityCount, working: cityCount, hauling: cityCount, drafted: cityCount, sheltered: cityCount,
});
export type ResidentCounts = z.infer<typeof ResidentCountsSchema>;

/** Only published for the relevant entity kind in desktop_v1. */
const cityEntityFields = {
  workers: WorkersViewSchema.optional(),
  output: WorkplaceOutputSchema.optional(),
  stopReason: WorkplaceStopReasonSchema.optional(),
  residents: cityCount.optional(),
  capacity: cityCount.optional(),
  houseTier: z.number().int().min(1).max(3).optional(),
  unmetNeeds: z.array(CityNeedSchema).optional(),
  residentState: ResidentStateSchema.optional(),
  draftGroupId: cityCount.positive().optional(),
};
const cityPlayerFields = {
  prosperity: permille.optional(),
  needGaps: z.array(NeedGapSchema).optional(),
  residentCounts: ResidentCountsSchema.optional(),
};

export const DesktopCampStateSchema = z.object({
  phase: z.enum(['packing', 'packed', 'unpacking']),
  permille,
  buildingDefId: z.string(),
});
export type DesktopCampState = z.infer<typeof DesktopCampStateSchema>;

/** Presentation fields added to the native host's entity view. */
export const DesktopEntityStateSchema = z.object({
  ...cityEntityFields,
  regimentId: regimentId.optional(),
  activity: DesktopEntityActivitySchema,
  hpPermille: permille,
  buildPermille: permille.optional(),
  carrying: ResourceTypeSchema.optional(),
  deathTick: z.number().int().min(0).max(0xffff_ffff).optional(),
  camp: DesktopCampStateSchema.optional(),
});
export type DesktopEntityState = z.infer<typeof DesktopEntityStateSchema>;

/** A receipt for work actually credited by a paid return, never a distance estimate. */
export const MarketReceiptSchema = z.object({
  buildingId: entityId,
  tick: cityCount,
  advancedTicks: cityCount.positive(),
  benefit: z.enum(['recovery', 'upgrade', 'tax']),
});
export type MarketReceipt = z.infer<typeof MarketReceiptSchema>;

/** A currently visible resource node. A remembered marker carries no live stock. */
export const DesktopHudStockSchema = z.object({
  resource: ResourceTypeSchema,
  remaining: cityCount,
  /** Zero when collection is by workplace, not by individual order. */
  maxGatherers: cityCount,
  depositRatePct: cityCount.positive().optional(),
});
export type DesktopHudStock = z.infer<typeof DesktopHudStockSchema>;

/** Only a visible site in a discovered district can give a distance to its flag. */
export const DesktopHudGroundSchema = z.object({
  blocksMovement: z.boolean(),
  regionId: z.string().optional(),
  flagDistanceMilli: cityCount.optional(),
});
export type DesktopHudGround = z.infer<typeof DesktopHudGroundSchema>;

export const DesktopHudSelectionItemSchema = z.object({
  ...cityEntityFields,
  marketReceipt: MarketReceiptSchema.optional(),
  stock: DesktopHudStockSchema.optional(),
  ground: DesktopHudGroundSchema.optional(),
  /** Living, visible wild animals only; never infer a current reaction through fog. */
  wildlife: WildlifeBehaviorDefSchema.optional(),
  wildlifeEnraged: z.boolean().optional(),
  /** A mixed-use camp can support more people than it houses as resident families. */
  populationSupport: cityCount.optional(),
  regimentId: regimentId.optional(),
  entityId,
  ownerId: z.number().int(),
  defId: z.string(),
  kind: EntityKindSchema,
  hpPermille: permille,
  buildPermille: permille.optional(),
  camp: DesktopCampStateSchema.optional(),
});
export type DesktopHudSelectionItem = z.infer<typeof DesktopHudSelectionItemSchema>;

export const DesktopHudQueueItemSchema = z.object({
  buildingId: entityId,
  index: z.number().int().min(0),
  item: ProductionQueueItemViewSchema,
});
export type DesktopHudQueueItem = z.infer<typeof DesktopHudQueueItemSchema>;

export const DesktopHudActionKindSchema = z.enum([
  'train', 'research', 'advance_age', 'cancel_train', 'build', 'target', 'terms', 'workplace', 'draft', 'stance',
]);
export type DesktopHudActionKind = z.infer<typeof DesktopHudActionKindSchema>;

export const DesktopHudActionSchema = z.object({
  id: z.string().min(1),
  kind: DesktopHudActionKindSchema,
  label: z.string().min(1),
  enabled: z.boolean(),
  cost: ResourceBundleSchema.optional(),
  hotkey: z.string().min(1).optional(),
});
export type DesktopHudAction = z.infer<typeof DesktopHudActionSchema>;

export const DesktopHudCarrySchema = z.object({
  resource: ResourceTypeSchema,
  amount: z.number().int().min(0),
  capacity: z.number().int().min(0),
});
export type DesktopHudCarry = z.infer<typeof DesktopHudCarrySchema>;

export const DesktopHudTaskSchema = z.enum(['idle', 'gather', 'build', 'repair', 'attack', 'move', 'garrison']);
export type DesktopHudTask = z.infer<typeof DesktopHudTaskSchema>;

export const DesktopHudInspectSchema = z.object({
  attack: z.number().int().optional(),
  meleeArmor: z.number().int(),
  pierceArmor: z.number().int(),
  range: z.number().int().optional(),
  speedMilli: z.number().int().optional(),
  carry: DesktopHudCarrySchema.optional(),
  task: DesktopHudTaskSchema.optional(),
});
export type DesktopHudInspect = z.infer<typeof DesktopHudInspectSchema>;

export const DesktopHudIdleSchema = z.object({
  villagers: z.number().int().min(0),
  military: z.number().int().min(0),
});
export type DesktopHudIdle = z.infer<typeof DesktopHudIdleSchema>;

export const DesktopHudSpeedSchema = z.union([
  z.literal(0.5), z.literal(1), z.literal(2), z.literal(4), z.literal(8),
]);
export type DesktopHudSpeed = z.infer<typeof DesktopHudSpeedSchema>;

export const DesktopHudOutcomeSchema = z.object({
  result: z.enum(['victory', 'defeat']),
  reason: z.enum([
    'conquest', 'surrender', 'wonder', 'relic', 'sacred_sites', 'regicide',
    'economic_hegemony', 'diplomatic_hegemony', 'battlefield_conquest', 'vassalage', 'challenge', 'challenge_timeout',
  ]),
  tick: z.number().int().min(0).max(0xffff_ffff),
});
export type DesktopHudOutcome = z.infer<typeof DesktopHudOutcomeSchema>;

export const DesktopHudSummarySchema = z.object({
  durationMs: z.number().int().nonnegative(),
  unitsTrained: z.number().int().nonnegative(),
  unitsLost: z.number().int().nonnegative(),
  buildingsBuilt: z.number().int().nonnegative(),
  buildingsLost: z.number().int().nonnegative(),
  resourcesCollected: ResourceBundleSchema,
});
export type DesktopHudSummary = z.infer<typeof DesktopHudSummarySchema>;

export const DesktopHudNoticeKindSchema = z.enum([
  'under_attack', 'rejected', 'age_up', 'research_done', 'built', 'save_done',
]);
export type DesktopHudNoticeKind = z.infer<typeof DesktopHudNoticeKindSchema>;

export const DesktopHudNoticeSchema = z.object({
  id: z.number().int().min(1).max(0x7fff_ffff),
  kind: DesktopHudNoticeKindSchema,
  text: z.string().min(1),
  /** A map location in milli-tiles, in the same axes as SimEvent.UnderAttack. */
  at: Vec2iSchema.optional(),
});
export type DesktopHudNotice = z.infer<typeof DesktopHudNoticeSchema>;

export const RegionViewSchema = z.object({
  id: z.string().min(1),
  name: z.string().min(1),
  captureTile: Vec2iSchema,
  /** A scouted flag can be known before any of its deposits are explored. */
  values: z.array(RegionValueSchema),
  /** Current control, which may change before diplomatic title does. */
  controllerPlayerId: z.number().int().nonnegative().optional(),
  ownerPlayerId: z.number().int().nonnegative().optional(),
  /** Present while control differs from title (an occupation, GDD §0.6): the share of the region's output
   *  and hegemony score its controller draws. A signed cession restores the full share. */
  occupiedValuePermille: z.number().int().min(0).max(1000).optional(),
  /** Omit when the viewer cannot observe the forces involved. */
  capture: z.object({
    playerId: z.number().int().nonnegative().optional(),
    progressPermille: z.number().int().min(0).max(1000),
    contested: z.boolean(),
    /** Only on this viewer's completed cross-region trade legs. False means
     *  our realm lacks control or a stationary guard here. Never report through fog. */
    tradeGuarded: z.boolean().optional(),
  }).optional(),
});
export type RegionView = z.infer<typeof RegionViewSchema>;

export const HegemonyProgressSchema = z.object({
  economy: z.object({
    guardedTradeRoutes: z.number().int().nonnegative(),
    wealth: z.number().int().nonnegative(),
    heldTicks: z.number().int().nonnegative(),
    thresholdMet: z.boolean(),
    countdownTicks: z.number().int().nonnegative().optional(),
  }),
  diplomacy: z.object({
    /** Aggregate control credit in thousandths of a region, including vassals.
     * Older snapshots carried only the floored count below. */
    controlledRegionMilli: z.number().int().nonnegative().optional(),
    /** Only the viewing seat's banked territorial lead; a receding lead is not a public deadline. */
    heldTicks: z.number().int().nonnegative().optional(),
    controlledRegions: z.number().int().nonnegative(),
    totalRegions: z.number().int().positive(),
    thresholdMet: z.boolean(),
    countdownTicks: z.number().int().nonnegative().optional(),
  }),
});
export type HegemonyProgress = z.infer<typeof HegemonyProgressSchema>;

/** The WebView receives this local-seat payload with the IPC discriminator `type: 'state'`. */
export const DesktopDelegationSchema = z.object({
  economy: z.boolean(),
  military: z.boolean(),
  diplomacy: z.boolean(),
});
export type DesktopDelegation = z.infer<typeof DesktopDelegationSchema>;

export const DesktopHudSaveSlotSchema = z.object({
  slot: z.string().min(1),
  name: z.string().min(1),
  savedAt: z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER),
  tick: z.number().int().min(0).max(0xffff_ffff),
  mapName: z.string().min(1),
  civs: z.array(z.string().min(1)),
  autosave: z.boolean(),
});
export type DesktopHudSaveSlot = z.infer<typeof DesktopHudSaveSlotSchema>;

export const DesktopHudStateSchema = z.object({
  ...cityPlayerFields,
  workforceTarget: cityCount.optional(),
  regiments: z.array(RegimentViewSchema).default([]),
  regions: z.array(RegionViewSchema).optional(),
  hegemonyProgress: HegemonyProgressSchema.optional(),
  engagementForecast: EngagementForecastSchema.nullable(),
  tick: z.number().int().min(0).max(0xffff_ffff),
  speed: DesktopHudSpeedSchema,
  paused: z.boolean(),
  /** Frozen when the local seat is eliminated or the whole match ends. */
  outcome: DesktopHudOutcomeSchema.nullable(),
  summary: DesktopHudSummarySchema.nullable(),
  playerId: z.number().int().min(0),
  resources: ResourceBundleSchema,
  population: z.number().int().min(0),
  populationCap: z.number().int().min(0),
  age: AgeIdSchema,
  selection: z.array(DesktopHudSelectionItemSchema),
  productionQueue: z.array(DesktopHudQueueItemSchema),
  actions: z.array(DesktopHudActionSchema),
  notices: z.array(DesktopHudNoticeSchema).max(5).default([]),
  matchEnded: z.boolean(),
  defeated: z.boolean(),
  mechanics: DesktopHudMechanicsSchema.optional(),
  /** Local construction anchors only; nearby terrain may also grant building rights. */
  influenceAnchorState: z.enum(['missing', 'building', 'ready']).optional(),
  /** Local prosperity opening. Omitted once a home is complete, or without that age goal. */
  firstHome: z.enum(['no_farm', 'farm_building', 'farm_ready', 'house_building']).optional(),
  delegation: DesktopDelegationSchema.optional(),
  saves: z.array(DesktopHudSaveSlotSchema).optional(),
  inspect: DesktopHudInspectSchema.optional(),
  civId: z.string().optional(),
  idle: DesktopHudIdleSchema.optional(),
});
export type DesktopHudState = z.infer<typeof DesktopHudStateSchema>;

/** A WebView click uses a host action ID. Save actions carry their slot separately. */
export const DesktopHudActionRequestSchema = z.object({
  actionId: z.string().min(1),
  slot: z.string().min(1).optional(),
  name: z.string().min(1).optional(),
}).superRefine((action, ctx) => {
  const needsSlot = ['save_game', 'load_game', 'delete_save'].includes(action.actionId);
  if (needsSlot !== (action.slot !== undefined)) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['slot'], message: 'Slot is required for save, load and delete actions only' });
  }
  if (action.name !== undefined && action.actionId !== 'save_game') {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['name'], message: 'Only save actions accept a name' });
  }
});
export type DesktopHudActionRequest = z.infer<typeof DesktopHudActionRequestSchema>;

export const EntityRenderStateSchema = z.object({
  ...cityEntityFields,
  regimentId: regimentId.optional(),
  id: z.number().int(),
  defId: z.string(),
  kind: EntityKindSchema,
  ownerId: z.number().int(),
  archStyle: ArchStyleIdSchema,
  age: AgeIdSchema,
  x: z.number().int(),
  y: z.number().int(),
  z: z.number().int(),
  facingMilliDeg: z.number().int(),
  hp: z.number().int(),
  maxHp: z.number().int(),
  action: EntityActionStateSchema,
  stance: CombatStanceSchema.optional(),
  formation: FormationTypeSchema.optional(),
  constructionProgress: z.number().min(0).max(1).optional(),
  resourceRemaining: z.number().int().optional(),
  resourceInitial: z.number().int().positive().optional(),
  resourceFelled: z.boolean().optional(),
  carryType: ResourceTypeSchema.optional(),
  carryAmount: z.number().int().optional(),
  villagerRole: VillagerRoleSchema.optional(),
  interactTargetId: z.number().int().optional(),
  garrisonCount: z.number().int().optional(),
  gateLocked: z.boolean().optional(),
  gateOpen: z.boolean().optional(),
  townBellActive: z.boolean().optional(),
  veteranRank: z.number().int().min(0).max(3).optional(),
  chargeReady: z.boolean().optional(),
  bracing: z.boolean().optional(),
  wildlifeEnraged: z.boolean().optional(),
  convertingTargetId: z.number().int().optional(),
  activeGatherers: z.number().int().min(0).optional(),
  maxGatherers: z.number().int().min(1).optional(),
  influenceBonusPct: z.number().int().min(0).optional(),
  sacredOwnerId: z.number().int().optional(),
  sacredCaptureProgress: z.number().min(0).max(1).optional(),
  waystationOwnerId: z.number().int().optional(),
  waystationCaptureProgress: z.number().min(0).max(1).optional(),
  tradeCargoResource: ResourceTypeSchema.optional(),
  tradeGoldCarried: z.number().int().min(0).optional(),
  tradeHomeMarketId: z.number().int().optional(),
  tradeRemoteMarketId: z.number().int().optional(),
  guardTargetId: z.number().int().optional(),
  landmarkAgeTarget: AgeIdSchema.optional(),
  landmarkBranchId: z.string().optional(),
  activeAbility: z
    .object({
      id: z.string(),
      label: z.string(),
      remainingTicks: z.number().int().min(0),
    })
    .optional(),
  abilityCooldownTicks: z.number().int().min(0).optional(),
  rallyX: z.number().int().optional(),
  rallyY: z.number().int().optional(),
  rallyTargetEntityId: z.number().int().optional(),
  productionQueue: z.array(ProductionQueueItemViewSchema).optional(),
  footprintTilesX: z.number().int().optional(),
  footprintTilesY: z.number().int().optional(),
  radiusMilli: z.number().int().optional(),
  waypoints: z.array(Vec2iSchema).optional(),
  queuedWaypoints: z.array(Vec2iSchema).optional(),
  turretUpgrade: TurretUpgradeIdSchema.optional(),
  pendingTurretUpgrade: TurretUpgradeIdSchema.optional(),
  turretUpgradeProgress: z.number().min(0).max(1).optional(),
  stealthed: z.boolean().optional(),
  stakeSlowed: z.boolean().optional(),
  frozenLocked: z.boolean().optional(),
  mountedOnWallId: z.number().int().optional(),
  attackCooldownTicks: z.number().int().min(0).optional(),
});
export type EntityRenderState = z.infer<typeof EntityRenderStateSchema>;

export const PlayerPowerBreakdownSchema = z.object({
  total: z.number().int().min(0),
  economy: z.number().int().min(0),
  military: z.number().int().min(0),
  technology: z.number().int().min(0),
  expansion: z.number().int().min(0),
});
export type PlayerPowerBreakdown = z.infer<typeof PlayerPowerBreakdownSchema>;

/**
 * Endgame terms between two nations (GDD §1.1). `subjectId` is the side that yields:
 * peace — both sides stand down for the truce period, the subject pays `tribute` once;
 * vassalage — the subject becomes a sworn vassal of the other side;
 * surrender — the subject is eliminated and its stockpile passes to the other side.
 */
export const TermsKindSchema = z.enum(['peace', 'vassalage', 'surrender']);
export type TermsKind = z.infer<typeof TermsKindSchema>;

export const DiplomaticRegionalTermsSchema = z.object({
  /** The subject cedes title to these regions to the other party. */
  cedeRegionIds: z.array(z.string().min(1)).min(1).optional(),
  /** Each listed region owes the other party a fixed amount of gold each interval. */
  tributeByRegion: z.array(z.object({
    regionId: z.string().min(1),
    gold: z.number().int().positive(),
    intervalTicks: z.number().int().positive(),
  })).min(1).optional(),
}).refine(terms => {
  const ids = [...(terms.cedeRegionIds ?? []), ...(terms.tributeByRegion ?? []).map(tribute => tribute.regionId)];
  return ids.length > 0 && new Set(ids).size === ids.length;
}, 'List at least one region and use each region only once');
export type DiplomaticRegionalTerms = z.infer<typeof DiplomaticRegionalTermsSchema>;

export const DiplomaticOfferSchema = z.object({
  id: z.number().int().min(1),
  fromPlayerId: z.number().int(),
  toPlayerId: z.number().int(),
  kind: TermsKindSchema,
  subjectId: z.number().int(),
  tribute: ResourceBundleSchema.partial().optional(),
  tributeRatePct: z.number().int().min(0).max(50).optional(),
  regionalTerms: DiplomaticRegionalTermsSchema.optional(),
  expiresTick: z.number().int().min(0),
});
export type DiplomaticOffer = z.infer<typeof DiplomaticOfferSchema>;

export const PlayerHudStateSchema = z.object({
  ...cityPlayerFields,
  regiments: z.array(RegimentViewSchema).optional(),
  playerId: z.number().int(),
  name: z.string(),
  civId: z.string(),
  archStyle: ArchStyleIdSchema,
  team: z.number().int(),
  colorIndex: z.number().int(),
  age: AgeIdSchema,
  resources: ResourceBundleSchema,
  population: z.number().int(),
  populationCap: z.number().int(),
  idleVillagerIds: z.array(z.number().int()),
  gatherersByResource: ResourceBundleSchema.optional(),
  researchedTechIds: z.array(z.string()),
  score: z.number().int(),
  defeated: z.boolean(),
  diplomacy: z.record(z.string(), DiplomaticStanceSchema).optional(),
  autoReseedFarms: z.boolean().optional(),
  autoShelterVillagers: z.boolean().optional(),
  autopilotEnabled: z.boolean().optional(),
  autopilotDifficulty: z.enum(['casual', 'standard', 'hard', 'grandmaster']).optional(),
  autopilotMode: AutopilotModeSchema.optional(),
  autopilotStatus: z.string().optional(),
  activeCivBuff: z
    .object({
      label: z.string(),
      remainingTicks: z.number().int().min(0),
    })
    .optional(),
  prestige: z.number().int().min(0).max(100).optional(),
  chosenAgeBranches: z.record(z.string(), z.string()).optional(),
  activeEdict: z
    .object({
      id: z.string(),
      label: z.string(),
      remainingTicks: z.number().int().min(0),
    })
    .optional(),
  edictCooldownTicks: z.number().int().min(0).optional(),
  economicPolicyId: z.string().optional(),
  policyCooldownTicks: z.number().int().min(0).optional(),
  doctrineId: z.string().optional(),
  prosperityScore: z.number().int().min(0).optional(),
  prosperityTier: z.number().int().min(0).max(3).optional(),
  powerRating: PlayerPowerBreakdownSchema.optional(),
  /** 0–100: losses and long wars raise it, peace lets it ease; drives AI capitulation. */
  warWeariness: z.number().int().min(0).max(100).optional(),
  /** Set while this nation is a sworn vassal. */
  overlordId: z.number().int().optional(),
  /** Terms awaiting this player's answer (only filled for the receiving player). */
  incomingOffers: z.array(DiplomaticOfferSchema).optional(),
  campaignDirective: CampaignDirectiveSchema.optional(),
  strategicIntent: StrategicIntentSchema.optional(),
});
export type PlayerHudState = z.infer<typeof PlayerHudStateSchema>;

export const ProjectileRenderStateSchema = z.object({
  id: z.number().int(),
  ownerId: z.number().int(),
  kind: z.enum(['arrow', 'bolt', 'boulder', 'spear', 'cannonball', 'fire_stream', 'axe']),
  x: z.number().int(),
  y: z.number().int(),
  z: z.number().int(),
  vx: z.number().int(),
  vy: z.number().int(),
  vz: z.number().int(),
});
export type ProjectileRenderState = z.infer<typeof ProjectileRenderStateSchema>;

export const SimEventSchema = z.discriminatedUnion('type', [
  ...DesktopMechanicEventSchema.options,
  z.object({
    type: z.literal('charge_blocked'),
    tick: z.number().int().nonnegative(),
    regimentId,
    byRegimentId: regimentId,
    at: Vec2iSchema,
  }),
  z.object({
    type: z.literal('entity_spawned'),
    tick: z.number().int(),
    entityId: z.number().int(),
    defId: z.string(),
    ownerId: z.number().int(),
    x: z.number().int(),
    y: z.number().int(),
  }),
  z.object({
    type: z.literal('entity_died'),
    tick: z.number().int(),
    entityId: z.number().int(),
    defId: z.string(),
    ownerId: z.number().int(),
    x: z.number().int(),
    y: z.number().int(),
  }),
  z.object({
    type: z.literal('building_completed'),
    tick: z.number().int(),
    entityId: z.number().int(),
    defId: z.string(),
    ownerId: z.number().int(),
  }),
  z.object({
    type: z.literal('age_advanced'),
    tick: z.number().int(),
    playerId: z.number().int(),
    newAge: AgeIdSchema,
  }),
  z.object({
    type: z.literal('resource_depleted'),
    tick: z.number().int(),
    entityId: z.number().int(),
    tileX: z.number().int(),
    tileY: z.number().int(),
  }),
  z.object({
    type: z.literal('command_rejected'),
    tick: z.number().int(),
    playerId: z.number().int(),
    reason: z.string(),
  }),
  z.object({
    type: z.literal('game_over'),
    tick: z.number().int(),
    winnerTeam: z.number().int(),
    reason: z.string().describe('DesktopV1 hegemony victories use economic_hegemony, diplomatic_hegemony or battlefield_conquest.'),
  }),
  z.object({
    type: z.literal('diplomacy_changed'),
    tick: z.number().int(),
    playerId: z.number().int(),
    targetPlayerId: z.number().int(),
    stance: DiplomaticStanceSchema,
  }),
  z.object({
    type: z.literal('player_defeated'),
    tick: z.number().int(),
    playerId: z.number().int(),
    reason: z.enum(['conquest', 'regicide', 'surrender', 'countdown']),
    byPlayerId: z.number().int().optional(),
  }),
  z.object({
    type: z.literal('terms_offered'),
    tick: z.number().int(),
    offer: DiplomaticOfferSchema,
  }),
  z.object({
    type: z.literal('terms_resolved'),
    tick: z.number().int(),
    offerId: z.number().int(),
    kind: TermsKindSchema,
    subjectId: z.number().int(),
    otherId: z.number().int(),
    accepted: z.boolean(),
  }),
  z.object({
    type: z.literal('vassal_rebelled'),
    tick: z.number().int(),
    vassalId: z.number().int(),
    overlordId: z.number().int(),
  }),
  z.object({
    type: z.literal('tribute_sent'),
    tick: z.number().int(),
    fromPlayerId: z.number().int(),
    toPlayerId: z.number().int(),
    resource: ResourceTypeSchema,
    amount: z.number().int(),
    netAmount: z.number().int(),
  }),
  z.object({
    type: z.literal('map_flare'),
    tick: z.number().int(),
    playerId: z.number().int(),
    x: z.number().int(),
    y: z.number().int(),
    intent: z.enum(['ping', 'attack', 'defend', 'resources']).optional(),
    note: z.string().optional(),
  }),
  z.object({
    type: z.literal('victory_countdown_started'),
    tick: z.number().int(),
    kind: z.enum(['wonder', 'relics', 'sacred_sites']),
    ownerPlayerId: z.number().int(),
    totalTicks: z.number().int(),
  }),
  z.object({
    type: z.literal('unit_converted'),
    tick: z.number().int(),
    entityId: z.number().int(),
    defId: z.string(),
    oldOwnerId: z.number().int(),
    newOwnerId: z.number().int(),
    x: z.number().int(),
    y: z.number().int(),
  }),
  z.object({
    type: z.literal('civ_bonus_triggered'),
    tick: z.number().int(),
    playerId: z.number().int(),
    title: z.string(),
    detail: z.string(),
    x: z.number().int().optional(),
    y: z.number().int().optional(),
  }),
  z.object({
    type: z.literal('sacred_site_captured'),
    tick: z.number().int(),
    entityId: z.number().int(),
    ownerId: z.number().int(),
    x: z.number().int(),
    y: z.number().int(),
  }),
  z.object({
    type: z.literal('ability_activated'),
    tick: z.number().int(),
    playerId: z.number().int(),
    entityId: z.number().int(),
    abilityId: z.string(),
    label: z.string(),
    x: z.number().int(),
    y: z.number().int(),
  }),
  z.object({
    type: z.literal('edict_enacted'),
    tick: z.number().int(),
    playerId: z.number().int(),
    edictId: z.string(),
    label: z.string(),
    x: z.number().int().optional(),
    y: z.number().int().optional(),
  }),
  z.object({
    type: z.literal('under_attack'),
    tick: z.number().int(),
    playerId: z.number().int(),
    entityId: z.number().int(),
    x: z.number().int(),
    y: z.number().int(),
  }),
  z.object({
    type: z.literal('season_changed'),
    tick: z.number().int(),
    season: SeasonIdSchema,
    waterFrozen: z.boolean(),
  }),
  z.object({
    type: z.literal('treaty_ended'),
    tick: z.number().int(),
  }),
  z.object({
    type: z.literal('turret_upgraded'),
    tick: z.number().int(),
    entityId: z.number().int(),
    ownerId: z.number().int(),
    turretId: TurretUpgradeIdSchema,
  }),
  z.object({
    type: z.literal('tactical_callout'),
    tick: z.number().int(),
    kind: z.enum(['ambush', 'charge', 'brace', 'stakes', 'wall_breach', 'counter', 'shield_cover']),
    x: z.number().int(),
    y: z.number().int(),
    value: z.number().int().optional(),
  }),
]);
export type SimEvent = z.infer<typeof SimEventSchema>;

export const PlayerAnalyticsSampleSchema = z.object({
  tick: z.number().int().min(0),
  score: z.number().int(),
  totalResources: z.number().int().min(0),
  villagers: z.number().int().min(0),
  military: z.number().int().min(0),
  population: z.number().int().min(0),
});
export type PlayerAnalyticsSample = z.infer<typeof PlayerAnalyticsSampleSchema>;

export const PlayerMatchSummarySchema = z.object({
  playerId: z.number().int(),
  name: z.string(),
  civId: z.string(),
  team: z.number().int(),
  colorIndex: z.number().int(),
  unitsKilled: z.number().int().min(0),
  unitsLost: z.number().int().min(0),
  buildingsDestroyed: z.number().int().min(0),
  buildingsLost: z.number().int().min(0),
  resourcesCollected: ResourceBundleSchema,
  tradeGoldEarned: z.number().int().min(0),
  peakPopulation: z.number().int().min(0),
  ageReachedTicks: z.record(z.string(), z.number().int().min(0)),
  timeline: z.array(PlayerAnalyticsSampleSchema),
});
export type PlayerMatchSummary = z.infer<typeof PlayerMatchSummarySchema>;

export const ChronicleEntrySchema = z.object({
  tick: z.number().int().min(0),
  kind: z.enum(['age', 'diplomacy', 'tribute', 'battle', 'raid', 'landmark', 'wonder', 'defeat', 'season', 'edict',
    'capitulation', 'independence']),
  playerIds: z.array(z.number().int()),
  title: z.string(),
  detail: z.string(),
  x: z.number().int().optional(),
  y: z.number().int().optional(),
});
export type ChronicleEntry = z.infer<typeof ChronicleEntrySchema>;

export const MatchAnalyticsSchema = z.object({
  finalTick: z.number().int().min(0),
  sampleIntervalTicks: z.number().int().positive(),
  players: z.array(PlayerMatchSummarySchema),
  chronicle: z.array(ChronicleEntrySchema).optional(),
  historicalLandmarks: z.array(HistoricalLandmarkSchema).optional(),
  heroicDossiers: z.array(HeroicDossierSchema).optional(),
});
export type MatchAnalytics = z.infer<typeof MatchAnalyticsSchema>;

export const MarketPricesSchema = z.object({
  food: z.number().int().positive(),
  wood: z.number().int().positive(),
  stone: z.number().int().positive(),
});
export type MarketPrices = z.infer<typeof MarketPricesSchema>;

export const RenderSnapshotSchema = z.object({
  tick: z.number().int().min(0),
  stateHash: z.number().int(),
  mapWidth: z.number().int().positive(),
  mapHeight: z.number().int().positive(),
  viewerPlayerId: z.number().int(),
  players: z.array(PlayerHudStateSchema),
  regions: z.array(RegionViewSchema).optional(),
  /** Progress of the viewing player. */
  hegemonyProgress: HegemonyProgressSchema.optional(),
  entities: z.array(EntityRenderStateSchema),
  projectiles: z.array(ProjectileRenderStateSchema),
  fogGrid: z.custom<Uint8Array>(value => value instanceof Uint8Array)
    .refine(grid => grid.every(cell => cell <= FogState.VISIBLE), 'Invalid fog state'),
  events: z.array(SimEventSchema),
  debugFlags: DebugFlagsSchema.optional(),
  marketPrices: MarketPricesSchema.optional(),
  victoryCountdown: VictoryCountdownSchema.optional(),
  season: SeasonIdSchema.optional(),
  seasonProgress: z.number().min(0).max(1).optional(),
  waterFrozen: z.boolean().optional(),
  treatyRemainingTicks: z.number().int().min(0).optional(),
  historicalLandmarks: z.array(HistoricalLandmarkSchema).optional(),
  heroicDossiers: z.array(HeroicDossierSchema).optional(),
}).refine(snapshot => snapshot.fogGrid.length === snapshot.mapWidth * snapshot.mapHeight, {
  path: ['fogGrid'],
  message: 'Expected one fog cell per map tile',
});
export interface RenderSnapshot extends z.infer<typeof RenderSnapshotSchema> {}
