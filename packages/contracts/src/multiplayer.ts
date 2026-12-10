import { z } from 'zod';
import { AIDifficultySchema } from './ai.js';
import { RevealModeSchema, SimCommandSchema } from './commands.js';
import { AgeIdSchema, StartingResourcesModeSchema, U32Schema, VictoryModeSchema } from './primitives.js';

/** Fixed simulation ticks per deterministic lockstep network turn (3 ticks = 150ms @ 20 TPS). */
export const LOCKSTEP_TURN_TICKS = 3;
/** Wire protocol version validated during room entry and reconnect. */
export const LOCKSTEP_PROTOCOL_VERSION = '3';
const SimulationBuildSchema = z.string().min(1).max(128).optional();
/** Default in-flight turn pipeline depth so network RTT overlaps simulation. */
export const LOCKSTEP_PIPELINE_DEPTH = 2;
const MAX_COMMANDS_PER_SEAT_TURN = 256;
const MAX_BUNDLED_COMMANDS = 8_256;

export const FlareIntentSchema = z.enum(['ping', 'attack', 'defend', 'resources']);
export type FlareIntent = z.infer<typeof FlareIntentSchema>;

export const MatchPauseReasonSchema = z.enum(['host', 'reconnect']);
export type MatchPauseReason = z.infer<typeof MatchPauseReasonSchema>;

export const CoRuleMemberSchema = z.object({
  clientId: z.string(),
  name: z.string(),
  online: z.boolean(),
});

export const CoRuleHudSchema = z.object({
  members: z.array(CoRuleMemberSchema),
  you: z.string(),
});
export type CoRuleHud = z.infer<typeof CoRuleHudSchema>;

/** Optional desktop HUD data supplied by the network host. */
export const NetHudFieldsSchema = z.object({ coRule: CoRuleHudSchema.optional() });
export type NetHudFields = z.infer<typeof NetHudFieldsSchema>;

export const CoRuleLobbyMemberSchema = CoRuleMemberSchema.extend({ ready: z.boolean() });
export type CoRuleLobbyMember = z.infer<typeof CoRuleLobbyMemberSchema>;

export const NetSeatStateSchema = z.object({
  seatIndex: z.number().int().min(0).max(7),
  occupant: z.enum(['human', 'ai', 'open']),
  clientId: z.string().optional(),
  /** In join order, including members who can still reconnect. Absent on older relays. */
  coRulers: z.array(z.string()).optional(),
  coRulerMembers: z.array(CoRuleLobbyMemberSchema).optional(),
  name: z.string(),
  civId: z.string(),
  team: z.number().int().min(0).max(7),
  aiDifficulty: AIDifficultySchema.default('standard'),
  ready: z.boolean().default(false),
  connected: z.boolean().default(true),
  /** True when a human seat was handed to AI after disconnect and may still be reclaimed on reconnect. */
  aiReplaced: z.boolean().optional(),
  /** Latest rolling round-trip latency reported by this human seat in milliseconds. */
  rttMs: z.number().int().min(0).optional(),
});
export type NetSeatState = z.infer<typeof NetSeatStateSchema>;

export const NetRoomConfigSchema = z.object({
  templateId: z.string().default('open_plains'),
  mapSize: z.number().int().min(48).max(224).default(80),
  seed: z.number().int(),
  victoryMode: VictoryModeSchema.default('standard'),
  spawnLayout: z.enum(['together', 'interleaved', 'random']).default('together'),
  maxPopulationCap: z.number().int().min(50).max(300).default(200),
  diplomacyLocked: z.boolean().default(false),
  startingAge: AgeIdSchema.default('dark'),
  startingResourcesMode: StartingResourcesModeSchema.default('standard'),
  revealMode: RevealModeSchema.default('normal'),
  treatyMinutes: z.number().int().min(0).max(30).default(0),
  seasonsEnabled: z.boolean().default(false),
  turnTicks: z.number().int().min(1).max(10).default(LOCKSTEP_TURN_TICKS),
  /** When true, only the room host can assign or change player teams in the lobby. */
  lockTeams: z.boolean().default(true),
  allowCoRule: z.boolean().default(false),
  /** When true, the relay smoothly adapts per-bundle ticks (2..5) to match live RTT. */
  adaptiveSync: z.boolean().default(true),
  /** Soft-disconnect grace window (seconds) before handing a missing human seat to AI. */
  reconnectGraceSec: z.number().int().min(0).max(120).default(30),
  /** When true, connected human players may toggle economy/military deputy autopilot on their own seat. */
  allowAutopilot: z.boolean().default(false),
  /** When true, human seats start the match with deterministic villager auto-shelter enabled. */
  autoShelterStart: z.boolean().default(false),
});
export type NetRoomConfig = z.infer<typeof NetRoomConfigSchema>;

export const NetRoomStateSchema = z.object({
  roomCode: z.string().min(4).max(12),
  hostClientId: z.string(),
  phase: z.enum(['lobby', 'playing', 'ended']),
  config: NetRoomConfigSchema,
  seats: z.array(NetSeatStateSchema).min(2).max(8),
  paused: z.boolean().optional(),
  pauseReason: MatchPauseReasonSchema.optional(),
  pauseRemainingMs: z.number().int().min(0).optional(),
  speed: z.number().min(0.5).max(4).optional(),
  pipelineDepth: z.number().int().min(1).max(4).optional(),
});
export type NetRoomState = z.infer<typeof NetRoomStateSchema>;

export const LockstepCommandSchema = z.intersection(SimCommandSchema, z.object({
  /** Relay-assigned author. Relay-generated system orders have no client ID. */
  clientId: z.string().optional(),
}));
export type LockstepCommand = z.infer<typeof LockstepCommandSchema>;

export const LockstepTurnBundleSchema = z.object({
  turn: U32Schema,
  startTick: U32Schema,
  /** Effective tick count for this bundle (defaults to room.config.turnTicks when omitted). */
  ticks: z.number().int().min(1).max(10).optional(),
  commands: z.array(LockstepCommandSchema).max(MAX_BUNDLED_COMMANDS),
});
export type LockstepTurnBundle = z.infer<typeof LockstepTurnBundleSchema>;

export const ClientNetMessageSchema = z.discriminatedUnion('type', [
  z.object({
    type: z.literal('create_room'),
    playerName: z.string().min(1).max(24),
    seatCount: z.number().int().min(2).max(8).default(2),
    seatIndex: z.number().int().min(0).max(7).optional(),
    config: NetRoomConfigSchema.partial().optional(),
    protocolVersion: z.string().optional(),
    simulationBuild: SimulationBuildSchema,
  }),
  z.object({
    type: z.literal('join_room'),
    roomCode: z.string().min(4).max(12),
    playerName: z.string().min(1).max(24),
    seatIndex: z.number().int().min(0).max(7).optional(),
    protocolVersion: z.string().optional(),
    simulationBuild: SimulationBuildSchema,
  }),
  z.object({
    type: z.literal('reconnect_room'),
    roomCode: z.string().min(4).max(12),
    reconnectToken: z.string().min(8).max(128),
    protocolVersion: z.string().optional(),
    simulationBuild: SimulationBuildSchema,
  }),
  z.object({
    type: z.literal('leave_room'),
  }),
  z.object({
    type: z.literal('update_seat'),
    seatIndex: z.number().int().min(0).max(7),
    civId: z.string().optional(),
    team: z.number().int().min(0).max(7).optional(),
    occupant: z.enum(['ai', 'open']).optional(),
    aiDifficulty: AIDifficultySchema.optional(),
    ready: z.boolean().optional(),
  }),
  z.object({
    type: z.literal('resize_room'),
    seatCount: z.number().int().min(2).max(8),
  }),
  z.object({
    type: z.literal('kick_seat'),
    seatIndex: z.number().int().min(0).max(7),
  }),
  z.object({
    type: z.literal('transfer_host'),
    seatIndex: z.number().int().min(0).max(7),
  }),
  z.object({
    type: z.literal('update_room_config'),
    config: NetRoomConfigSchema.partial(),
  }),
  z.object({
    type: z.literal('start_match'),
  }),
  z.object({
    type: z.literal('set_match_pause'),
    paused: z.boolean(),
  }),
  z.object({
    type: z.literal('set_match_speed'),
    speed: z.union([z.literal(1), z.literal(1.5), z.literal(2)]),
  }),
  z.object({
    type: z.literal('force_ai_takeover'),
    seatIndex: z.number().int().min(0).max(7),
  }),
  z.object({
    type: z.literal('turn_commands'),
    turn: U32Schema,
    commands: z.array(SimCommandSchema).max(MAX_COMMANDS_PER_SEAT_TURN),
  }),
  z.object({
    type: z.literal('hash_report'),
    tick: U32Schema,
    stateHash: U32Schema,
  }),
  z.object({
    type: z.literal('ping'),
    sentAt: z.number(),
    rttMs: z.number().int().min(0).max(60_000).optional(),
  }),
  z.object({
    type: z.literal('chat'),
    text: z.string().min(1).max(160),
  }),
]);
export type ClientNetMessage = z.infer<typeof ClientNetMessageSchema>;

export const ServerNetMessageSchema = z.discriminatedUnion('type', [
  z.object({
    type: z.literal('welcome'),
    clientId: z.string(),
    serverVersion: z.string(),
    protocolVersion: z.string().optional(),
  }),
  z.object({
    type: z.literal('room_state'),
    room: NetRoomStateSchema,
    yourSeatIndex: z.number().int().min(-1).max(7),
    yourClientId: z.string().optional(),
    reconnectToken: z.string().optional(),
  }),
  z.object({
    type: z.literal('match_started'),
    room: NetRoomStateSchema,
    yourSeatIndex: z.number().int().min(0).max(7),
    yourClientId: z.string().optional(),
    reconnectToken: z.string().optional(),
    initialSeats: z.array(NetSeatStateSchema).optional(),
  }),
  z.object({
    type: z.literal('reconnect_snapshot'),
    room: NetRoomStateSchema,
    initialSeats: z.array(NetSeatStateSchema),
    yourSeatIndex: z.number().int().min(0).max(7),
    yourClientId: z.string().optional(),
    reconnectToken: z.string(),
    bundles: z.array(LockstepTurnBundleSchema),
    currentTurn: U32Schema,
  }),
  z.object({
    type: z.literal('turn_bundle'),
    bundle: LockstepTurnBundleSchema,
  }),
  z.object({
    type: z.literal('match_control'),
    paused: z.boolean(),
    pauseReason: MatchPauseReasonSchema.optional(),
    pauseRemainingMs: z.number().int().min(0).optional(),
    speed: z.number().min(0.5).max(4),
  }),
  z.object({
    type: z.literal('desync_detected'),
    tick: U32Schema,
    hashes: z.record(z.string(), z.number().int()),
  }),
  z.object({
    type: z.literal('player_disconnected'),
    seatIndex: z.number().int().min(0).max(7),
    replacedByAI: z.boolean(),
    graceRemainingMs: z.number().int().min(0).optional(),
  }),
  z.object({
    type: z.literal('player_reconnected'),
    seatIndex: z.number().int().min(0).max(7),
    name: z.string(),
  }),
  z.object({
    type: z.literal('kicked'),
    reason: z.string(),
  }),
  z.object({
    type: z.literal('pong'),
    sentAt: z.number(),
  }),
  z.object({
    type: z.literal('chat'),
    seatIndex: z.number().int().min(-1).max(7),
    senderName: z.string(),
    text: z.string(),
  }),
  z.object({
    type: z.literal('error'),
    code: z.string(),
    message: z.string(),
  }),
]);
export type ServerNetMessage = z.infer<typeof ServerNetMessageSchema>;
