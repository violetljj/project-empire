import { setImmediate } from 'node:timers/promises';
import { expect, it } from 'vitest';
import { SIM_TPS, type AutopilotMode, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const cases = [
  [19401, 'aegis_kingdom'], [19402, 'aegis_kingdom'],
  [19403, 'steppe_khanate'], [19404, 'xuanyao_dynasty'],
] as const;

function openMatch(seed: number, civId: string): SimEngine {
  return new SimEngine(registry, {
    seed,
    map: generateStarterMap({ templateId: 'open_plains', seed, width: 64, height: 64, playerCount: 2 }),
    players: [
      { playerId: 0, team: 0, name: 'F6', civId, colorIndex: 0, isAI: false },
      { playerId: 1, team: 1, name: 'Standard', civId, colorIndex: 1, isAI: true, aiDifficulty: 'standard' },
    ],
  });
}

function handoff(mode: AutopilotMode): SimCommand {
  return { type: 'set_player_autopilot', playerId: 0, difficulty: 'grandmaster', enabled: true, mode };
}

it.each(['full', 'economy'] as const)('hands the farm budget to a %s deputy at the regular wood price', mode => {
  const sim = openMatch(...cases[0]);
  const owner = sim.players.get(0)!;
  const woodPrice = owner.resolvedDefs.get('farm')!.cost!.wood;
  const start = sim.map.playerStarts[0]!;
  const farm = sim.spawnEntityAtTile('farm', 0, start.tileX, start.tileY + 6, true);
  const farmer = sim.spawnEntityAtTile('villager', 0, start.tileX + 1, start.tileY + 7, true);
  // Between decision ticks the handoff changes policy, and only the pre-existing farm can spend.
  sim.step([handoff('military')]);
  expect(owner.autoReseedFarms ?? false).toBe(false);
  expect(sim.players.get(1)!.autoReseedFarms).toBe(true);
  farm.resourceRemaining = 1;
  owner.resources.wood = woodPrice;
  sim.step([handoff(mode), { type: 'gather', playerId: 0, entityIds: [farmer.id], resourceEntityId: farm.id }]);
  for (let n = 0; n < 90 && farm.resourceRemaining === 1; n++) sim.step();
  expect(owner.autoReseedFarms).toBe(true);
  expect(farm.resourceRemaining).toBe(sim.getDefForEntity(farm).resourceNode!.initialAmount);
  expect(owner.resources.wood).toBe(0);
  expect(farmer.gatherTargetId).toBe(farm.id);
  sim.step([{ type: 'toggle_auto_reseed', playerId: 0, enabled: false }]);
  sim.step([handoff(mode)]);
  expect(owner.autoReseedFarms).toBe(false);
});

async function replayHandoff(live: SimEngine, seed: number, civId: string): Promise<void> {
  const recording = live.exportReplay(), replay = openMatch(seed, civId);
  // Normal AI orders are recorded; the human deputy regenerates its orders from its handoff.
  replay.aiControllers.clear();
  let cursor = 0;
  while (replay.tick < live.tick) {
    const bundle = recording.commandLog[cursor];
    if (bundle?.tick === replay.tick) { replay.step(bundle.commands); cursor++; }
    else replay.step();
    if (replay.tick % 600 === 0) await setImmediate();
  }
  expect(replay.exportReplay().checksums).toEqual(recording.checksums);
  expect(replay.computeStateHash()).toBe(live.computeStateHash());
}

it('starts genuine human-seat autopilot in a mirror match and reproduces every opening checksum', async () => {
  const [seed, civId] = cases[0];
  const live = openMatch(seed, civId);
  const initialWorkers = live.getPlayerView(0).ownEntities.filter(e => registry.getEntity(e.defId).gatherer).length;
  expect(live.aiControllers.has(0)).toBe(false);
  expect(live.aiControllers.get(1)?.difficulty).toBe('standard');
  live.step([handoff('full')]);
  live.runUntilVictory(540);
  const view = live.getPlayerView(0);
  const workers = view.ownEntities.filter(e => registry.getEntity(e.defId).gatherer);
  expect(live.players.get(0)).toMatchObject({ isAI: false, autopilotEnabled: true, autopilotDifficulty: 'grandmaster' });
  expect(workers.length).toBeGreaterThan(initialWorkers);
  expect(workers.some(e => e.action === 'gathering' || e.action === 'returning')).toBe(true);
  await replayHandoff(live, seed, civId);
});

function forceAndEconomy(engine: SimEngine, id: number) {
  let armyCost = 0, workers = 0;
  for (const e of engine.entities.roster.units) {
    if (e.ownerId !== id) continue;
    const def = engine.getDefForEntity(e);
    if (def.gatherer) workers++;
    else if (def.combat && def.cost) armyCost += Object.values(def.cost).reduce((sum, n) => sum + n, 0);
  }
  return { armyCost, workers };
}

// Let the test worker report progress between batches without changing simulation time.
async function playUntil(sim: SimEngine, endTick: number): Promise<void> {
  while (sim.tick < endTick) {
    const next = Math.min(endTick, sim.tick + 600);
    sim.runUntilVictory(next);
    if (sim.tick < next) break;
    await setImmediate();
  }
}

// All seeds share one 30-minute simulation clock. The 20-minute snapshot exposes
// midgame deficits even when an economic investment pays off or the match ends later.
it.runIf(process.env.EMPIRE_AI_DUEL_30MIN === '1').each(cases)(
  'grandmaster deputy wins or commands a superior field economy on seed %i (%s)', async (seed, civId) => {
    const live = openMatch(seed, civId);
    live.step([handoff('full')]);
    await playUntil(live, 20 * 60 * SIM_TPS);
    const midgame = { tick: live.tick, own: forceAndEconomy(live, 0), foe: forceAndEconomy(live, 1) };
    await playUntil(live, 30 * 60 * SIM_TPS);
    const own = forceAndEconomy(live, 0), foe = forceAndEconomy(live, 1);
    console.info('AI duel', { seed, midgame, finalTick: live.tick, result: live.officialResult, own, foe });
    if (live.officialResult) expect(live.officialResult.winnerTeam).toBe(0);
    else {
      expect(own.armyCost, JSON.stringify({ own, foe })).toBeGreaterThan(foe.armyCost);
      expect(own.workers).toBeGreaterThanOrEqual(foe.workers);
    }
    await replayHandoff(live, seed, civId);
  }, 480_000);
