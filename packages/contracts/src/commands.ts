import { z } from 'zod';
import { DesktopMechanicCommandSchema } from './mechanics.js';
import {
  AgeIdSchema,
  AutopilotModeSchema,
  CampaignDirectiveKindSchema,
  CombatStanceSchema,
  DiplomaticStanceSchema,
  FormationTypeSchema,
  GAIA_PLAYER_ID,
  I32Schema,
  MILLI_TILE,
  U32Schema,
  ResourceBundleSchema,
  ResourceTypeSchema,
  RulesetIdSchema,
  StartingResourcesModeSchema,
  TurretUpgradeIdSchema,
  Vec2iSchema,
  VictoryModeSchema,
  WorkPrioritySchema,
} from './primitives.js';

export const RevealModeSchema = z.enum(['normal', 'explored', 'visible']);
export type RevealMode = z.infer<typeof RevealModeSchema>;
export const DebugFlagsSchema = z.object({
  instantBuild: z.boolean(),
  revealMode: RevealModeSchema,
});
export type DebugFlags = z.infer<typeof DebugFlagsSchema>;

const BaseCommandSchema = z.object({
  playerId: I32Schema.min(0),
  queued: z.boolean().optional(),
});

const entityId = U32Schema.positive();
const entityIds = z.array(entityId).max(1024);
const workplaceOrder = BaseCommandSchema.extend({ buildingId: entityId });
const draftGroupId = I32Schema.positive().max(0x7fff_ffff);

export const SimCommandSchema = z.discriminatedUnion('type', [
  ...DesktopMechanicCommandSchema.options,
  workplaceOrder.extend({ type: z.literal('set_worker_slots'), slots: I32Schema.nonnegative().max(0x7fff_ffff) }),
  workplaceOrder.extend({ type: z.literal('set_work_priority'), priority: WorkPrioritySchema }),
  BaseCommandSchema.extend({
    type: z.literal('draft'),
    /** Center and inclusive radius are measured in milli-tiles. */
    center: Vec2iSchema,
    radius: I32Schema.positive().max(256 * MILLI_TILE),
    role: z.enum(['militia', 'repair']),
  }),
  BaseCommandSchema.extend({ type: z.literal('disband'), draftGroupId }),
  BaseCommandSchema.extend({
    type: z.literal('reinforce'),
    regimentId: I32Schema.positive().max(0x7fff_ffff),
  }),
  BaseCommandSchema.extend({
    type: z.literal('move'),
    entityIds: entityIds.min(1),
    target: Vec2iSchema,
    formation: FormationTypeSchema.optional(),
    lineEnd: Vec2iSchema.optional(),
    facingMilliDeg: I32Schema.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('attack_move'),
    entityIds: entityIds.min(1),
    target: Vec2iSchema,
    formation: FormationTypeSchema.optional(),
    lineEnd: Vec2iSchema.optional(),
    facingMilliDeg: I32Schema.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('attack_target'),
    entityIds: entityIds.min(1),
    targetEntityId: entityId,
  }),
  BaseCommandSchema.extend({
    type: z.literal('gather'),
    entityIds: entityIds.min(1),
    resourceEntityId: entityId,
  }),
  BaseCommandSchema.extend({
    type: z.literal('build'),
    // Desktop matches can plan a foundation before selecting its builders.
    builderIds: entityIds,
    buildingDefId: z.string(),
    tileX: I32Schema.min(0).max(255),
    tileY: I32Schema.min(0).max(255),
    footprintTilesX: I32Schema.min(1).max(5).optional(),
    footprintTilesY: I32Schema.min(1).max(5).optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('train'),
    buildingId: entityId,
    unitDefId: z.string(),
    count: I32Schema.min(1).max(15).default(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('cancel_train'),
    buildingId: entityId,
    queueIndex: I32Schema.min(0),
  }),
  BaseCommandSchema.extend({
    type: z.literal('research'),
    buildingId: entityId,
    techId: z.string(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('advance_age'),
    buildingId: entityId,
    targetAge: AgeIdSchema,
    branchId: z.string().optional(),
    landmarkTile: Vec2iSchema.optional(),
    builderIds: entityIds.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_rally'),
    buildingIds: entityIds.min(1),
    target: Vec2iSchema,
    targetEntityId: entityId.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_stance'),
    entityIds: entityIds.min(1),
    stance: CombatStanceSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_formation'),
    entityIds: entityIds.min(1),
    formation: FormationTypeSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('garrison'),
    entityIds: entityIds.min(1),
    buildingId: entityId,
  }),
  BaseCommandSchema.extend({
    type: z.literal('ungarrison'),
    buildingId: entityId,
    target: Vec2iSchema.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('guard'),
    entityIds: entityIds.min(1),
    targetEntityId: entityId,
  }),
  BaseCommandSchema.extend({
    type: z.literal('stop'),
    entityIds: entityIds.min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('delete_entity'),
    entityIds: entityIds.min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('market_trade'),
    action: z.enum(['buy', 'sell']),
    resource: ResourceTypeSchema,
    amount: I32Schema.positive(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_diplomacy'),
    targetPlayerId: I32Schema.min(0),
    stance: DiplomaticStanceSchema,
  }),
  // Propose endgame terms (GDD §1.1); `subjectId` is the side that yields — the sender itself
  // when suing for peace or offering fealty, the target when demanding its surrender.
  BaseCommandSchema.extend({
    type: z.literal('propose_terms'),
    targetPlayerId: I32Schema.min(0),
    kind: z.enum(['peace', 'vassalage', 'surrender']),
    subjectId: I32Schema.min(0),
  }),
  BaseCommandSchema.extend({
    type: z.literal('respond_terms'),
    offerId: I32Schema.min(1),
    accept: z.boolean(),
  }),
  // A sworn vassal renounces its overlord.
  BaseCommandSchema.extend({
    type: z.literal('declare_independence'),
  }),
  // Desktop: relinquish *only* this seat. No recipient, payment or diplomatic
  // consent. A negotiated surrender remains a propose_terms / respond_terms pair.
  BaseCommandSchema.extend({
    type: z.literal('resign'),
  }),
  BaseCommandSchema.extend({
    type: z.literal('tribute'),
    targetPlayerId: I32Schema.min(0),
    resource: ResourceTypeSchema,
    amount: I32Schema.positive(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('repair'),
    entityIds: entityIds.min(1),
    targetEntityId: entityId,
  }),
  BaseCommandSchema.extend({
    type: z.literal('town_bell'),
    buildingId: entityId,
    ring: z.boolean(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('toggle_gate_lock'),
    buildingId: entityId,
    locked: z.boolean(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('toggle_auto_reseed'),
    enabled: z.boolean(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('toggle_auto_shelter'),
    enabled: z.boolean(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('trade'),
    entityIds: entityIds.min(1),
    targetMarketId: I32Schema.positive(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('map_flare'),
    target: Vec2iSchema,
    intent: z.enum(['ping', 'attack', 'defend', 'resources']).optional(),
    note: z.string().max(120).optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_player_autopilot'),
    enabled: z.boolean(),
    difficulty: z.enum(['casual', 'standard', 'hard', 'grandmaster']).optional(),
    mode: AutopilotModeSchema.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_delegation'),
    module: z.enum(['economy', 'military', 'diplomacy']),
    delegated: z.boolean(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_campaign_directive'),
    directive: z
      .object({
        kind: CampaignDirectiveKindSchema,
        x: I32Schema,
        y: I32Schema,
        radiusTiles: I32Schema.min(3).max(24).optional(),
        retreatLossPct: I32Schema.min(10).max(80).optional(),
        avoidCastles: z.boolean().optional(),
      })
      .nullable(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('attack_ground'),
    entityIds: entityIds.min(1),
    target: Vec2iSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('use_ability'),
    entityIds: entityIds.min(1),
    abilityId: z.string().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('enact_edict'),
    edictId: z.string().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_economic_policy'),
    policyId: z.string().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('adopt_doctrine'),
    doctrineId: z.string().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_trade_cargo'),
    entityIds: entityIds.min(1),
    resource: ResourceTypeSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('upgrade_turret'),
    buildingId: entityId,
    turretId: TurretUpgradeIdSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_grant_resources'),
    resources: ResourceBundleSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_set_age'),
    age: AgeIdSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_spawn_entity'),
    ownerId: I32Schema.min(GAIA_PLAYER_ID),
    defId: z.string().min(1),
    tileX: I32Schema.min(0).max(255),
    tileY: I32Schema.min(0).max(255),
    complete: z.boolean().optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_set_flags'),
    ...DebugFlagsSchema.partial().shape,
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_kill_entities'),
    entityIds: entityIds.min(1),
  }),
]);
export type SimCommand = z.infer<typeof SimCommandSchema>;

export const TickCommandBundleSchema = z.object({
  tick: z.number().int().min(0),
  commands: z.array(SimCommandSchema),
});
export type TickCommandBundle = z.infer<typeof TickCommandBundleSchema>;

/** Bump when a released simulation's rules or generated maps change. */
export const REPLAY_SIMULATION_VERSION = 'm24';
// Desktop rules can evolve without changing the frozen reference engine.
export const DESKTOP_REPLAY_SIMULATION_VERSION = 'desktop-26';

export const ReplayDocumentSchema = z.object({
  ruleset: RulesetIdSchema.optional(),
  formatVersion: z.literal(1),
  simulationVersion: z.string().min(1).max(128).optional(),
  seed: z.number().int(),
  packIds: z.array(z.string()),
  mapTemplateId: z.string(),
  mapSizeTiles: z.number().int(),
  players: z.array(
    z.object({
      playerId: z.number().int(),
      name: z.string(),
      civId: z.string(),
      team: z.number().int(),
      colorIndex: z.number().int(),
      isAI: z.boolean(),
      aiDifficulty: z.enum(['casual', 'standard', 'hard', 'grandmaster']).optional(),
    }),
  ),
  commandLog: z.array(TickCommandBundleSchema),
  checksums: z.array(
    z.object({
      tick: z.number().int(),
      stateHash: z.number().int(),
    }),
  ),
  victoryMode: VictoryModeSchema.optional(),
  maxPopulationCap: z.number().int().min(50).max(500).optional(),
  diplomacyLocked: z.boolean().optional(),
  startingAge: AgeIdSchema.optional(),
  startingResourcesMode: StartingResourcesModeSchema.optional(),
  revealMode: RevealModeSchema.optional(),
  treatyMinutes: z.number().int().min(0).max(30).optional(),
  seasonsEnabled: z.boolean().optional(),
  spawnLayout: z.enum(['together', 'interleaved', 'random']).optional(),
  finalTick: z.number().int().min(0).optional(),
});
export type ReplayDocument = z.infer<typeof ReplayDocumentSchema>;
