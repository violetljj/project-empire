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
  playerId: z.number().int().min(0),
  queued: z.boolean().optional(),
});

const workplaceOrder = BaseCommandSchema.extend({ buildingId: z.number().int().positive().max(0xffff_ffff) });
const draftGroupId = z.number().int().positive().max(0x7fff_ffff);

export const SimCommandSchema = z.discriminatedUnion('type', [
  ...DesktopMechanicCommandSchema.options,
  workplaceOrder.extend({ type: z.literal('set_worker_slots'), slots: z.number().int().nonnegative().max(0x7fff_ffff) }),
  workplaceOrder.extend({ type: z.literal('set_work_priority'), priority: WorkPrioritySchema }),
  BaseCommandSchema.extend({
    type: z.literal('draft'),
    /** Center and inclusive radius are measured in milli-tiles. */
    center: Vec2iSchema,
    radius: z.number().int().positive().max(0x7fff_ffff),
    role: z.enum(['militia', 'repair']),
  }),
  BaseCommandSchema.extend({ type: z.literal('disband'), draftGroupId }),
  BaseCommandSchema.extend({
    type: z.literal('reinforce'),
    regimentId: z.number().int().positive().max(0x7fff_ffff),
  }),
  BaseCommandSchema.extend({
    type: z.literal('move'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    target: Vec2iSchema,
    formation: FormationTypeSchema.optional(),
    lineEnd: Vec2iSchema.optional(),
    facingMilliDeg: z.number().int().optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('attack_move'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    target: Vec2iSchema,
    formation: FormationTypeSchema.optional(),
    lineEnd: Vec2iSchema.optional(),
    facingMilliDeg: z.number().int().optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('attack_target'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    targetEntityId: z.number().int().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('gather'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    resourceEntityId: z.number().int().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('build'),
    // Desktop matches can plan a foundation before selecting its builders.
    builderIds: z.array(z.number().int().min(1)),
    buildingDefId: z.string(),
    tileX: z.number().int().min(0),
    tileY: z.number().int().min(0),
    footprintTilesX: z.number().int().min(1).max(5).optional(),
    footprintTilesY: z.number().int().min(1).max(5).optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('train'),
    buildingId: z.number().int().min(1),
    unitDefId: z.string(),
    count: z.number().int().min(1).max(15).default(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('cancel_train'),
    buildingId: z.number().int().min(1),
    queueIndex: z.number().int().min(0),
  }),
  BaseCommandSchema.extend({
    type: z.literal('research'),
    buildingId: z.number().int().min(1),
    techId: z.string(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('advance_age'),
    buildingId: z.number().int().min(1),
    targetAge: AgeIdSchema,
    branchId: z.string().optional(),
    landmarkTile: Vec2iSchema.optional(),
    builderIds: z.array(z.number().int().min(1)).optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_rally'),
    buildingIds: z.array(z.number().int().min(1)).min(1),
    target: Vec2iSchema,
    targetEntityId: z.number().int().min(1).optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_stance'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    stance: CombatStanceSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_formation'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    formation: FormationTypeSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('garrison'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    buildingId: z.number().int().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('ungarrison'),
    buildingId: z.number().int().min(1),
    target: Vec2iSchema.optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('guard'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    targetEntityId: z.number().int().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('stop'),
    entityIds: z.array(z.number().int().min(1)).min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('delete_entity'),
    entityIds: z.array(z.number().int().min(1)).min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('market_trade'),
    action: z.enum(['buy', 'sell']),
    resource: ResourceTypeSchema,
    amount: z.number().int().positive(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('set_diplomacy'),
    targetPlayerId: z.number().int().min(0),
    stance: DiplomaticStanceSchema,
  }),
  // Propose endgame terms (GDD §1.1); `subjectId` is the side that yields — the sender itself
  // when suing for peace or offering fealty, the target when demanding its surrender.
  BaseCommandSchema.extend({
    type: z.literal('propose_terms'),
    targetPlayerId: z.number().int().min(0),
    kind: z.enum(['peace', 'vassalage', 'surrender']),
    subjectId: z.number().int().min(0),
  }),
  BaseCommandSchema.extend({
    type: z.literal('respond_terms'),
    offerId: z.number().int().min(1),
    accept: z.boolean(),
  }),
  // A sworn vassal renounces its overlord.
  BaseCommandSchema.extend({
    type: z.literal('declare_independence'),
  }),
  BaseCommandSchema.extend({
    type: z.literal('tribute'),
    targetPlayerId: z.number().int().min(0),
    resource: ResourceTypeSchema,
    amount: z.number().int().positive(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('repair'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    targetEntityId: z.number().int().min(1),
  }),
  BaseCommandSchema.extend({
    type: z.literal('town_bell'),
    buildingId: z.number().int().min(1),
    ring: z.boolean(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('toggle_gate_lock'),
    buildingId: z.number().int().min(1),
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
    entityIds: z.array(z.number().int().min(1)).min(1),
    targetMarketId: z.number().int().min(1),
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
        x: z.number().int(),
        y: z.number().int(),
        radiusTiles: z.number().int().min(3).max(24).optional(),
        retreatLossPct: z.number().int().min(10).max(80).optional(),
        avoidCastles: z.boolean().optional(),
      })
      .nullable(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('attack_ground'),
    entityIds: z.array(z.number().int().min(1)).min(1),
    target: Vec2iSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('use_ability'),
    entityIds: z.array(z.number().int().min(1)).min(1),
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
    entityIds: z.array(z.number().int().min(1)).min(1),
    resource: ResourceTypeSchema,
  }),
  BaseCommandSchema.extend({
    type: z.literal('upgrade_turret'),
    buildingId: z.number().int().min(1),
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
    ownerId: z.number().int().min(GAIA_PLAYER_ID),
    defId: z.string().min(1),
    tileX: z.number().int().min(0),
    tileY: z.number().int().min(0),
    complete: z.boolean().optional(),
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_set_flags'),
    ...DebugFlagsSchema.partial().shape,
  }),
  BaseCommandSchema.extend({
    type: z.literal('debug_kill_entities'),
    entityIds: z.array(z.number().int().min(1)).min(1),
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
