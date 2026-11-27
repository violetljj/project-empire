import { mkdtempSync, readFileSync, rmdirSync, unlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { ReplayDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap, SimEngine } from '@empire/sim';
import { expect, it, vi } from 'vitest';
import { runMatch, type MatchJob } from '../src/match.js';
import { adjudicate, DepositCounter } from '../src/statistics.js';

const job: MatchJob = {
  index: 0, seed: 17, civs: ['aegis_kingdom', 'steppe_khanate'], seatA: 0,
  templateId: 'open_plains', size: 64, ticks: 110, sampleEvery: 50,
  difficultyA: 'standard', difficultyB: 'standard', verify: false,
  stopOnGameover: true, profile: false, dumpReplayOnLoss: false,
};

it('skips all history and rendering in fast mode while preserving the verified outcome and telemetry', () => {
  const hash = vi.spyOn(SimEngine.prototype, 'computeStateHash');
  const snapshot = vi.spyOn(SimEngine.prototype, 'getRenderSnapshot');
  const replay = vi.spyOn(SimEngine.prototype, 'exportReplay');
  let fast;
  try {
    fast = runMatch(job);
    expect(hash).toHaveBeenCalledTimes(1);
    expect(snapshot).not.toHaveBeenCalled();
    expect(replay).not.toHaveBeenCalled();
  } finally {
    hash.mockRestore();
    snapshot.mockRestore();
    replay.mockRestore();
  }
  const verified = runMatch({ ...job, verify: true });
  expect(fast).toMatchObject({ checkpoints: 0, finalHash: verified.finalHash, finishTick: verified.finishTick,
    ticksPlayed: verified.ticksPlayed, result: verified.result, telemetry: verified.telemetry });
  expect(verified.checkpoints).toBe(2);
  const victory = { type: 'game_over', winnerTeam: 1, tick: 50, reason: 'conquest' } as const;
  expect(adjudicate(fast.telemetry.players, victory)).toEqual({ mode: 'game-over', winner: 1 });
  expect(adjudicate(fast.telemetry.players, [victory])).toEqual(adjudicate(fast.telemetry.players, victory));
});

it('records commands and includes a terminal checkpoint when only a replay dump is requested', () => {
  const dir = mkdtempSync(join(tmpdir(), 'empire-arena-dump-'));
  let path;
  try {
    const match = runMatch({ ...job, dumpReplay: dir });
    path = match.replayPath;
    expect(match.verified).toBe(false);
    expect(match.checkpoints).toBe(2);
    const replay: ReplayDocument = JSON.parse(readFileSync(path!, 'utf8'));
    expect(replay.commandLog.length).toBeGreaterThan(0);
    expect(replay.checksums.map(point => point.tick)).toEqual([0, 100, 109]);
  } finally {
    if (path) unlinkSync(path);
    rmdirSync(dir);
  }
});

it('credits the previous owner and preserves the last working tick after worker death', () => {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const map = generateStarterMap({ templateId: job.templateId, seed: job.seed, width: 64, height: 64, playerCount: 2 });
  const players = job.civs.map((civId, id) => ({ playerId: id, team: id, colorIndex: id, name: civId, civId, isAI: false }));
  const sim = new SimEngine(registry, { map, players, seed: job.seed });
  const worker = sim.entities.roster.units.find(e => e.ownerId === 0 && sim.getDefForEntity(e).gatherer)!;
  sim.entities.clear();
  sim.entities.set(worker.id, worker);
  worker.action = 'idle';
  const counter = new DepositCounter(sim);
  worker.action = 'returning';
  worker.carryType = 'wood';
  worker.carryAmount = 7;
  counter.sample(sim);
  worker.ownerId = 1;
  worker.carryAmount = 0;
  worker.action = 'idle';
  counter.sample(sim);
  worker.action = 'dead';
  counter.sample(sim);
  counter.sample(sim);
  expect(counter.totals.get(0)?.wood).toBe(7);
  expect(counter.totals.get(1)?.wood).toBe(0);
  expect([...counter.workerTicks.values()]).toEqual([2, 1]);
  expect([...counter.idleWorkerTicks.values()]).toEqual([1, 1]);
});
