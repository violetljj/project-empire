import type { MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it, vi } from 'vitest';
import { restoreSkirmishConfig } from '../src/ui/lobby-roster.js';
import {
  assignPlayerStarts, createRoster, defaultLobbySeats, firstOpponentIndex, type LobbySeatConfig,
} from '../src/worker/roster-builder.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../src/worker/sim.worker.js';

const legacy = { playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate', aiDifficulty: 'standard', seed: 202611 } as const;
const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function twoBanks(): MapDocument {
  return {
    formatVersion: 1, id: 'banks', templateId: 'twin_rivers', name: 'Banks', seed: 17, width: 64, height: 64,
    terrain: [], elevation: [], placements: [], triggers: [],
    playerStarts: [[9, 10], [54, 53], [9, 32], [54, 32], [9, 53], [54, 10]]
      .map(([x, y], playerIndex) => ({ tileX: x!, tileY: y!, playerIndex })),
  };
}

function ringTeams(map: MapDocument, teams: number[]): number[] {
  const bankOrder = [[9, 10], [9, 32], [9, 53], [54, 53], [54, 32], [54, 10]];
  return bankOrder.map(([x, y]) => teams[map.playerStarts.findIndex(start => start.tileX === x && start.tileY === y)]!);
}

describe('skirmish roster and starts', () => {
  it('fills new lobby options while preserving the last match from older local storage', () => {
    const saved = {
      ...legacy, matchFormat: '3v3', victoryMode: 'conquest', aiDifficulty: 'hard',
      templateId: 'twin_rivers', mapSize: 160, seed: 124022,
    };
    vi.stubGlobal('localStorage', { getItem: () => JSON.stringify(saved) });
    try {
      const config = restoreSkirmishConfig(registry);
      expect(config).toMatchObject({ ...saved, spawnLayout: 'together', diplomacyLocked: false, maxPopulationCap: 200 });
      expect(config.seats).toHaveLength(6);
      expect(config.seats[0]).toMatchObject({ civId: saved.playerCivId, difficulty: 'hard', team: 0 });
      expect(config.seats[firstOpponentIndex(config.seats)]).toMatchObject({
        civId: saved.enemyCivId, difficulty: 'hard', team: 1,
      });
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('restores legacy civilizations and difficulty at the first opposing seat for each preset', () => {
    const teamSeats = defaultLobbySeats({ ...legacy, matchFormat: '3v3' });
    expect(teamSeats.map(seat => seat.team)).toEqual([0, 0, 0, 1, 1, 1]);
    expect(firstOpponentIndex(teamSeats)).toBe(3);
    expect(teamSeats[0]?.civId).toBe(legacy.playerCivId);
    expect(teamSeats[3]?.civId).toBe(legacy.enemyCivId);
    expect(teamSeats.every(seat => seat.difficulty === 'standard')).toBe(true);
    for (const matchFormat of ['ffa4', 'ffa6', 'ffa8'] as const) {
      const players = createRoster(registry, { ...legacy, matchFormat });
      expect(players.map(player => player.team)).toEqual(players.map(player => player.playerId));
      expect(players[1]?.civId).toBe(legacy.enemyCivId);
      expect(new Set(players.map(player => player.civId)).size).toBe(players.length);
    }
  });

  it('honors mirror picks, reserves all explicit civilizations before seeded draws and keeps solo seats distinct', () => {
    const seats: LobbySeatConfig[] = [
      { civId: 'random', team: 'solo', difficulty: 'casual' },
      { civId: 'aegis_kingdom', team: 0, difficulty: 'grandmaster' },
      { civId: 'aegis_kingdom', team: 0, difficulty: 'hard' },
      { civId: 'steppe_khanate', team: 1, difficulty: 'casual' },
      { civId: 'random', team: 'solo', difficulty: 'standard' },
    ];
    const config = { ...legacy, seats };
    const players = createRoster(registry, config);
    expect(createRoster(registry, config)).toEqual(players);
    expect(firstOpponentIndex(seats)).toBe(1);
    expect(players.map(player => player.team)).toEqual([2, 0, 0, 1, 3]);
    expect(players.map(player => player.aiDifficulty)).toEqual([undefined, 'grandmaster', 'hard', 'casual', 'standard']);
    expect(players.map(player => player.isAI)).toEqual([false, true, true, true, true]);
    expect(players.slice(1, 4).map(player => player.civId)).toEqual(['aegis_kingdom', 'aegis_kingdom', 'steppe_khanate']);
    expect(new Set(players.map(player => player.civId)).size).toBe(4);
  });

  it('uses geographic order even when the map generator alternates which bank it places next', () => {
    const map = twoBanks();
    const teams = [0, 0, 0, 1, 1, 1];
    const players = teams.map((team, playerId) => ({ team, playerId }));
    expect(ringTeams(assignPlayerStarts(map, players), teams)).toEqual([0, 0, 0, 1, 1, 1]);
    expect(ringTeams(assignPlayerStarts(map, players, 'interleaved'), teams)).toEqual([0, 1, 0, 1, 0, 1]);
    const unevenTeams = [2, 1, 2, 0, 2, 1];
    expect(ringTeams(assignPlayerStarts(map, unevenTeams.map((team, playerId) => ({ team, playerId })), 'interleaved'), unevenTeams))
      .toEqual([0, 1, 2, 1, 2, 2]);
    expect(map.playerStarts.map(start => start.tileX)).toEqual([9, 54, 9, 54, 9, 54]);
  });

  it('shuffles the host start with a separate seed, keeping all physical slots and the seat indices', () => {
    const map = twoBanks();
    const players = map.playerStarts.map(({ playerIndex }) => ({ playerId: playerIndex, team: playerIndex % 2 }));
    const draw = (seed: number) => assignPlayerStarts({ ...map, seed }, players, 'random').playerStarts;
    const slots = (starts: MapDocument['playerStarts']) => starts.map(s => `${s.tileX},${s.tileY}`).sort();
    expect(draw(17)).toEqual(draw(17));
    expect(slots(draw(17))).toEqual(slots(map.playerStarts));
    expect(draw(17).map(start => start.playerIndex)).toEqual(players.map(p => p.playerId));
    const hostSlots = Array.from({ length: 12 }, (_, seed) => draw(seed)[0]!);
    expect(new Set(hostSlots.map(s => `${s.tileX},${s.tileY}`)).size).toBeGreaterThan(1);
  });
});

it('runs the opening handoff before posting ready and applies the requested match rules', async () => {
  const messages: WorkerToClientMsg[] = [];
  const worker: {
    onmessage?: (event: { data: ClientToWorkerMsg }) => void;
    postMessage: (message: WorkerToClientMsg) => void;
    setInterval: () => number;
  } = { postMessage: message => { messages.push(message); }, setInterval: () => 1 };
  vi.stubGlobal('self', worker);
  try {
    await import('../src/worker/sim.worker.js');
    const send = (data: ClientToWorkerMsg) => worker.onmessage!({ data });
    const seats = defaultLobbySeats(legacy);
    seats[0] = { ...seats[0]!, autopilot: true, difficulty: 'grandmaster' };
    seats[1]!.difficulty = 'hard';
    send({
      type: 'init', ...legacy, seats, templateId: 'open_plains', mapSize: 64, spawnLayout: 'random',
      maxPopulationCap: 100, diplomacyLocked: true,
    });
    const frame = messages[0];
    if (frame?.type !== 'ready') throw new Error('Worker never posted the starting frame');
    expect(frame.snapshot.tick).toBe(1);
    expect(frame.snapshot.viewerPlayerId).toBe(0);
    expect(frame.snapshot.players[0]).toMatchObject({ playerId: 0, autopilotEnabled: true, autopilotDifficulty: 'grandmaster', autopilotMode: 'full' });
    const townCenter = frame.snapshot.entities.find(entity => entity.ownerId === 0 && entity.defId === 'town_center');
    expect(townCenter?.productionQueue?.map(item => item.id)).toContain('villager');
    send({ type: 'export_replay' });
    const output = messages.at(-1);
    if (output?.type !== 'replay') throw new Error('Worker never posted a replay');
    expect(output.replay.players[1]?.aiDifficulty).toBe('hard');
    expect(output.replay.commandLog[0]).toMatchObject({
      tick: 0,
      commands: expect.arrayContaining([{ type: 'set_player_autopilot', playerId: 0, enabled: true, difficulty: 'grandmaster', mode: 'full' }]),
    });
    send({ type: 'command', command: { type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'ally' } });
    for (let i = 0; i < 24; i++) {
      send({
        type: 'command', command: { type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId: 'house',
          tileX: 8 + (i % 6) * 5, tileY: 10 + Math.floor(i / 6) * 7 },
      });
    }
    send({ type: 'step_ticks', ticks: 1 });
    const rules = messages.at(-1);
    if (rules?.type !== 'snapshot') throw new Error('Worker never posted the manual step');
    expect(rules.snapshot.players[0]).toMatchObject({ populationCap: 100, diplomacy: { '1': 'enemy' } });
    send({ type: 'set_viewer', playerId: -1 });
    const observed = messages.at(-1);
    if (observed?.type !== 'snapshot') throw new Error('Missing observer snapshot');
    expect(observed.snapshot.viewerPlayerId).toBe(-1);
    expect(observed.snapshot.stateHash).toBe(rules.snapshot.stateHash);
    send({ type: 'set_viewer', playerId: 1 });
    send({ type: 'command', command: { type: 'set_player_autopilot', playerId: 0, enabled: false } });
    send({ type: 'step_ticks', ticks: 1 });
    const manual = messages.at(-1);
    if (manual?.type !== 'snapshot') throw new Error('Missing takeover snapshot');
    expect(manual.snapshot.viewerPlayerId).toBe(0);
    expect(manual.snapshot.players[0]?.autopilotEnabled).toBe(false);
    expect(manual.snapshot.fogGrid).toContain(0);
    send({ type: 'set_viewer', playerId: -1 });
    expect(messages.at(-1)).toBe(manual);
  } finally {
    vi.unstubAllGlobals();
  }
}, 15_000);
