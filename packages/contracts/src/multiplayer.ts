import { z } from 'zod';
import { AIDifficultySchema } from './ai.js';
import { RevealModeSchema, SimCommandSchema } from './commands.js';
import { AgeIdSchema, StartingResourcesModeSchema, VictoryModeSchema } from './primitives.js';

/** Fixed simulation ticks per deterministic lockstep network turn (3 ticks = 150ms @ 20 TPS). */
export const LOCKSTEP_TURN_TICKS = 3;

export const FlareIntentSchema = z.enum(['ping', 'attack', 'defend', 'resources']);
export type FlareIntent = z.infer<typeof FlareIntentSchema>;

export const NetSeatStateSchema = z.object({
  seatIndex: z.number().int().min(0).max(7),
  occupant: z.enum(['human', 'ai', 'open']),
  clientId: z.string().optional(),
  name: z.string(),
  civId: z.string(),
  team: z.number().int().min(0).max(7),
  aiDifficulty: AIDifficultySchema.default('standard'),
  ready: z.boolean().default(false),
  connected: z.boolean().default(true),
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
});
export type NetRoomConfig = z.infer<typeof NetRoomConfigSchema>;

export const NetRoomStateSchema = z.object({
  roomCode: z.string().min(4).max(12),
  hostClientId: z.string(),
  phase: z.enum(['lobby', 'playing', 'ended']),
  config: NetRoomConfigSchema,
  seats: z.array(NetSeatStateSchema).min(2).max(8),
});
export type NetRoomState = z.infer<typeof NetRoomStateSchema>;

export const LockstepTurnBundleSchema = z.object({
  turn: z.number().int().min(0),
  startTick: z.number().int().min(0),
  commands: z.array(SimCommandSchema),
});
export type LockstepTurnBundle = z.infer<typeof LockstepTurnBundleSchema>;

export const ClientNetMessageSchema = z.discriminatedUnion('type', [
  z.object({
    type: z.literal('create_room'),
    playerName: z.string().min(1).max(24),
    seatCount: z.number().int().min(2).max(8).default(2),
    config: NetRoomConfigSchema.partial().optional(),
  }),
  z.object({
    type: z.literal('join_room'),
    roomCode: z.string().min(4).max(12),
    playerName: z.string().min(1).max(24),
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
    type: z.literal('update_room_config'),
    config: NetRoomConfigSchema.partial(),
  }),
  z.object({
    type: z.literal('start_match'),
  }),
  z.object({
    type: z.literal('turn_commands'),
    turn: z.number().int().min(0),
    commands: z.array(SimCommandSchema),
  }),
  z.object({
    type: z.literal('hash_report'),
    tick: z.number().int().min(0),
    stateHash: z.number().int(),
  }),
  z.object({
    type: z.literal('ping'),
    sentAt: z.number(),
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
  }),
  z.object({
    type: z.literal('room_state'),
    room: NetRoomStateSchema,
    yourSeatIndex: z.number().int().min(-1).max(7),
  }),
  z.object({
    type: z.literal('match_started'),
    room: NetRoomStateSchema,
    yourSeatIndex: z.number().int().min(0).max(7),
  }),
  z.object({
    type: z.literal('turn_bundle'),
    bundle: LockstepTurnBundleSchema,
  }),
  z.object({
    type: z.literal('desync_detected'),
    tick: z.number().int().min(0),
    hashes: z.record(z.string(), z.number().int()),
  }),
  z.object({
    type: z.literal('player_disconnected'),
    seatIndex: z.number().int().min(0).max(7),
    replacedByAI: z.boolean(),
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
