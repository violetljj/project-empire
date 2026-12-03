import { readFileSync } from 'node:fs';
import type { ZodType } from 'zod';
import {
  AssetManifestSchema, ClientNetMessageSchema, ContentPackSchema, DesktopHudActionRequestSchema,
  DesktopHudOutcomeSchema, DesktopHudSaveSlotSchema,
  HegemonyProgressSchema, LockstepTurnBundleSchema,
  MapDocumentSchema, NetRoomConfigSchema, NetRoomStateSchema, NetSeatStateSchema, PlayerHudStateSchema,
  RenderSnapshotSchema, ReplayDocumentSchema, ServerNetMessageSchema, SimCommandSchema, SimEventSchema,
  type NetRoomState, type SimCommand,
} from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/src/index.js';
import { SimEngine, generateStarterMap } from '../../../packages/sim/src/index.js';
import hegemonyExamples from '../fixtures/hegemony-victories.json' with { type: 'json' };

const schemas = {
  AssetManifest: AssetManifestSchema,
  ClientNetMessage: ClientNetMessageSchema,
  ContentPack: ContentPackSchema,
  DesktopHudActionRequest: DesktopHudActionRequestSchema,
  DesktopHudOutcome: DesktopHudOutcomeSchema,
  DesktopHudSaveSlot: DesktopHudSaveSlotSchema,
  HegemonyProgress: HegemonyProgressSchema,
  LockstepTurnBundle: LockstepTurnBundleSchema,
  MapDocument: MapDocumentSchema,
  NetRoomConfig: NetRoomConfigSchema,
  NetRoomState: NetRoomStateSchema,
  NetSeatState: NetSeatStateSchema,
  PlayerHudState: PlayerHudStateSchema,
  RenderSnapshot: RenderSnapshotSchema,
  ReplayDocument: ReplayDocumentSchema,
  ServerNetMessage: ServerNetMessageSchema,
  SimCommand: SimCommandSchema,
  SimEvent: SimEventSchema,
} satisfies Record<string, ZodType>;

export interface Fixture {
  readonly kind: keyof typeof schemas;
  readonly label: string;
  readonly value: unknown;
  readonly expected: unknown;
}

function readJson(path: string): unknown {
  return JSON.parse(readFileSync(new URL('../../../' + path, import.meta.url), 'utf8').replace(/^\uFEFF/, ''));
}

function fixture(kind: Fixture['kind'], label: string, value: unknown): Fixture {
  const parsed = schemas[kind].safeParse(value);
  if (!parsed.success) {
    throw new Error(label + ' failed TypeScript ' + kind + ' validation\n' + parsed.error.message);
  }
  return { kind, label, value, expected: JSON.parse(JSON.stringify(parsed.data)) };
}

function relayFixtures(): Fixture[] {
  const seed = 0xdeadbeef;
  const seats = [0, 1].map(seatIndex =>
    NetSeatStateSchema.parse({ seatIndex, occupant: 'human', name: '统帅 ' + seatIndex, civId: 'aegis_kingdom', team: seatIndex }),
  );
  const config = NetRoomConfigSchema.parse({ seed });
  const room: NetRoomState = {
    roomCode: 'ABCDEF', hostClientId: 'host', phase: 'playing', config, seats, pipelineDepth: 2,
  };
  const move: SimCommand = { type: 'move', playerId: 1, entityIds: [11], target: { x: 11000, y: 18500 } };
  const bundle = { turn: 4, startTick: 12, ticks: 3, commands: [move] };
  return [
    fixture('NetSeatState', 'seat defaults', { seatIndex: 0, occupant: 'human', name: '统帅', civId: 'aegis_kingdom', team: 0 }),
    fixture('NetRoomConfig', 'room defaults and unsigned seed', { seed }),
    fixture('NetRoomState', 'lockstep client test room', room),
    fixture('LockstepTurnBundle', 'pipeline turn', bundle),
    fixture('ClientNetMessage', 'minimal create room', { type: 'create_room', playerName: '统帅', config: { seed } }),
    fixture('ClientNetMessage', 'room patch preserves a single field', { type: 'update_room_config', config: { turnTicks: 4 } }),
    fixture('ClientNetMessage', 'empty ready command', { type: 'start_match' }),
    fixture('ClientNetMessage', 'client turn contains a command', { type: 'turn_commands', turn: bundle.turn, commands: bundle.commands }),
    fixture('ClientNetMessage', 'high unsigned hash', { type: 'hash_report', tick: 15, stateHash: 0xffff_ffff }),
    fixture('ClientNetMessage', 'fractional match speed', { type: 'set_match_speed', speed: 1.5 }),
    fixture('ServerNetMessage', 'room state observer sentinel', { type: 'room_state', room, yourSeatIndex: -1 }),
    fixture('ServerNetMessage', 'adaptive turn bundle', { type: 'turn_bundle', bundle }),
    fixture('ServerNetMessage', 'reconnect catch-up', {
      type: 'reconnect_snapshot', room, initialSeats: seats, yourSeatIndex: 0, reconnectToken: 'saved-token',
      bundles: [bundle], currentTurn: 5,
    }),
    fixture('ServerNetMessage', 'hashes above signed i32', { type: 'desync_detected', tick: 15, hashes: { '0': 0xffff_ffff, '1': 0x8000_0000 } }),
  ];
}

export function fixtures(): Fixture[] {
  const forest = readJson('empire-native/bench/fixtures/forest-t7180.replay.json');
  const legacy = readJson('packages/client/tests/fixtures/m20-replays.json');
  if (!Array.isArray(legacy) || legacy.length === 0) {
    throw new Error('Expected at least one M20 replay fixture');
  }
  const matches: Fixture[] = [
    fixture('ReplayDocument', 'blackwood pass 3v3, 7,180 ticks', forest),
    ...legacy.map((entry: unknown, index) => {
      if (!entry || typeof entry !== 'object' || !('replay' in entry)) {
        throw new Error('Missing replay in M20 fixture ' + index);
      }
      return fixture('ReplayDocument', 'M20 legacy replay ' + index, entry.replay);
    }),
  ];
  const seed = 0xdeadbeef;
  const map = generateStarterMap({ templateId: 'blackwood_pass', seed, width: 64, height: 64, playerCount: 2 });
  const bridged = generateStarterMap({ templateId: 'jiangnan_mist', seed: 195, width: 96, height: 96, playerCount: 4 });
  const players = [
    { playerId: 0, name: '统帅', civId: 'aegis_kingdom', team: 0, colorIndex: 0, isAI: false },
    { playerId: 1, name: '汗国', civId: 'steppe_khanate', team: 1, colorIndex: 1, isAI: false },
  ];
  const sim = new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), { seed, map, players });
  const command = { type: 'map_flare', playerId: 0, intent: 'ping', target: { x: 14000, y: 9000 }, note: '桥头' } as const;
  sim.step([command]);
  const snapshot = sim.getRenderSnapshot(-1);
  const hud = snapshot.players[0];
  const event = snapshot.events.find(event => event.type === 'map_flare');
  if (!hud || !event) {
    throw new Error('Expected HUD data and map flare event from the live simulation');
  }
  return [
    ...matches,
    ...Object.entries(hegemonyExamples).flatMap(([route, example]) => [
      fixture('HegemonyProgress', route, example.progress),
      fixture('SimEvent', route, example.gameOver),
      fixture('DesktopHudOutcome', route, example.outcome),
    ]),
    fixture('MapDocument', 'live blackwood map', map),
    fixture('MapDocument', 'bridge survey test map with a typed trigger', {
      ...bridged,
      triggers: [{
        id: 'bridge_survey', name: '桥头巡查', event: 'onTick',
        conditions: [{ type: 'isTick', params: { tick: 20 } }],
        actions: [{ type: 'caption', params: { text: '桥已架设', at: [20, 35] } }],
      }],
    }),
    fixture('ContentPack', 'live base content pack', BASE_CONTENT_PACK),
    fixture('DesktopHudActionRequest', 'save the current match', { actionId: 'save_game', slot: 'quick', name: '黑林' }),
    fixture('DesktopHudActionRequest', 'load a saved match', { actionId: 'load_game', slot: 'quick' }),
    fixture('DesktopHudActionRequest', 'delete a saved match', { actionId: 'delete_save', slot: 'quick' }),
    fixture('DesktopHudActionRequest', 'list saved matches', { actionId: 'list_saves' }),
    fixture('DesktopHudSaveSlot', 'save metadata with a Unix millisecond timestamp', {
      slot: 'quick', name: '黑林', savedAt: 1_796_285_000_000, tick: 12_000,
      mapName: '黑林隘道', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: false,
    }),
    fixture('AssetManifest', 'current browser asset manifest', readJson('packages/client/public/assets/manifest.json')),
    fixture('RenderSnapshot', 'live two-seat render snapshot with Uint8Array fog', snapshot),
    fixture('PlayerHudState', 'live HUD seat', hud),
    fixture('SimEvent', 'live map flare event', event),
    fixture('SimCommand', 'live map flare command', command),
    fixture('SimCommand', 'assign the military deputy for one seat', { type: 'set_delegation', playerId: 0, module: 'military', delegated: true }),
    fixture('SimCommand', 'explicit null campaign directive', { type: 'set_campaign_directive', playerId: 0, directive: null }),
    ...relayFixtures(),
  ];
}
