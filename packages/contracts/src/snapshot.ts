import { z } from 'zod';
import { DebugFlagsSchema } from './commands.js';
import {
  AgeIdSchema,
  ArchStyleIdSchema,
  AutopilotModeSchema,
  CombatStanceSchema,
  DiplomaticStanceSchema,
  EntityActionStateSchema,
  EntityKindSchema,
  FogState,
  FormationTypeSchema,
  ResourceBundleSchema,
  ResourceTypeSchema,
  Vec2iSchema,
  VictoryCountdownSchema,
  VillagerRoleSchema,
} from './primitives.js';

export const ProductionQueueItemViewSchema = z.object({
  kind: z.enum(['unit', 'tech', 'age']),
  id: z.string(),
  branchId: z.string().optional(),
  progressTicks: z.number().int().min(0),
  totalTicks: z.number().int().min(1),
});
export type ProductionQueueItemView = z.infer<typeof ProductionQueueItemViewSchema>;

export const EntityRenderStateSchema = z.object({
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
  veteranRank: z.number().int().min(0).max(2).optional(),
  chargeReady: z.boolean().optional(),
  bracing: z.boolean().optional(),
  convertingTargetId: z.number().int().optional(),
  activeGatherers: z.number().int().min(0).optional(),
  maxGatherers: z.number().int().min(1).optional(),
  influenceBonusPct: z.number().int().min(0).optional(),
  sacredOwnerId: z.number().int().optional(),
  sacredCaptureProgress: z.number().min(0).max(1).optional(),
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
  productionQueue: z.array(ProductionQueueItemViewSchema).optional(),
  footprintTilesX: z.number().int().optional(),
  footprintTilesY: z.number().int().optional(),
  radiusMilli: z.number().int().optional(),
  waypoints: z.array(Vec2iSchema).optional(),
});
export type EntityRenderState = z.infer<typeof EntityRenderStateSchema>;

export const PlayerHudStateSchema = z.object({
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
  researchedTechIds: z.array(z.string()),
  score: z.number().int(),
  defeated: z.boolean(),
  diplomacy: z.record(z.string(), DiplomaticStanceSchema).optional(),
  autoReseedFarms: z.boolean().optional(),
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
});
export type PlayerHudState = z.infer<typeof PlayerHudStateSchema>;

export const ProjectileRenderStateSchema = z.object({
  id: z.number().int(),
  ownerId: z.number().int(),
  kind: z.enum(['arrow', 'bolt', 'boulder', 'spear', 'cannonball']),
  x: z.number().int(),
  y: z.number().int(),
  z: z.number().int(),
  vx: z.number().int(),
  vy: z.number().int(),
  vz: z.number().int(),
});
export type ProjectileRenderState = z.infer<typeof ProjectileRenderStateSchema>;

export const SimEventSchema = z.discriminatedUnion('type', [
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
    reason: z.string(),
  }),
  z.object({
    type: z.literal('diplomacy_changed'),
    tick: z.number().int(),
    playerId: z.number().int(),
    targetPlayerId: z.number().int(),
    stance: DiplomaticStanceSchema,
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
]);
export type SimEvent = z.infer<typeof SimEventSchema>;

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
  entities: z.array(EntityRenderStateSchema),
  projectiles: z.array(ProjectileRenderStateSchema),
  fogGrid: z.custom<Uint8Array>(value => value instanceof Uint8Array)
    .refine(grid => grid.every(cell => cell <= FogState.VISIBLE), 'Invalid fog state'),
  events: z.array(SimEventSchema),
  debugFlags: DebugFlagsSchema.optional(),
  marketPrices: MarketPricesSchema.optional(),
  victoryCountdown: VictoryCountdownSchema.optional(),
}).refine(snapshot => snapshot.fogGrid.length === snapshot.mapWidth * snapshot.mapHeight, {
  path: ['fogGrid'],
  message: 'Expected one fog cell per map tile',
});
export interface RenderSnapshot extends z.infer<typeof RenderSnapshotSchema> {}
