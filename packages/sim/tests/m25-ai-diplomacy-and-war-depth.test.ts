import {
  FogState, MILLI_TILE, type DiplomaticPersonality, type DiplomaticStance, type PlayerView,
  type RivalDiplomacyView, type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { DIFFICULTIES, OrderBudget } from '../src/ai/ai-context.js';
import { DiplomacyAgent, diplomacyObservations, type DiplomacyObservation } from '../src/ai/diplomacy-agent.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';
import type { SimEntity } from '../src/types.js';

const seats = [
  ['aegis_kingdom', 'balancer'], ['steppe_khanate', 'guardian'], ['aurelian_empire', 'ambitious'],
  ['xuanyao_dynasty', 'opportunist'], ['crescent_sultanate', 'mercantile'], ['frostwolf_jarldom', 'vengeful'],
] as const;
const pack = structuredClone(BASE_CONTENT_PACK);
const civs = seats.map(([id]) => pack.civilizations.find(civ => civ.id === id)!);
for (const [index, civ] of civs.entries()) civ.aiProfile!.diplomacyPersonality = seats[index]![1];
const registry = new ContentRegistry([pack]);

function arena(count = 3, diplomacyLocked = false) {
  const size = 48;
  const starts = [[5, 5], [40, 40], [5, 40], [40, 5], [22, 6], [23, 40]] as const;
  return new SimEngine(registry, {
    seed: 25, diplomacyLocked, victoryMode: 'conquest',
    map: { formatVersion: 1, id: 'm25', name: 'M25', templateId: 'open_plains', seed: 25, width: size, height: size,
      terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(0), placements: [],
      playerStarts: starts.slice(0, count).map(([x, y], playerIndex) => ({ playerIndex, tileX: x, tileY: y })), triggers: [] },
    players: civs.slice(0, count).map((civ, playerId) => ({
      playerId, name: String(playerId), civId: civ.id, colorIndex: playerId, team: playerId, isAI: false,
    })),
  });
}

function stance(playerId: number, targetPlayerId: number, stance: DiplomaticStance): SimCommand {
  return { type: 'set_diplomacy', playerId, targetPlayerId, stance };
}

function rival(playerId: number, edits: Partial<RivalDiplomacyView> = {}): RivalDiplomacyView {
  return { playerId, civId: civs[playerId]!.id, team: playerId, age: 'feudal', score: 500, power: 500, warWeariness: 0,
    defeated: false, ourStance: 'enemy', theirStance: 'enemy', ...edits };
}

function decide(view: PlayerView & DiplomacyObservation, personality: DiplomaticPersonality,
  agent = new DiplomacyAgent()) {
  const budget = new OrderBudget(view, DIFFICULTIES.standard, []);
  agent.run({ view, budget, defs: registry.entities }, personality, { food: 0, wood: 0, gold: 500, stone: 0 });
  return budget;
}

it('projects just the public standings and both stances while the hostile army stays hidden', () => {
  const sim = arena();
  const hidden = sim.spawnEntityAtTile('militia', 1, 36, 40, true);
  sim.players.get(1)!.score = 1440;
  sim.step([stance(0, 1, 'neutral')]);
  const view = sim.getPlayerView(0);
  expect(view.diplomacyLocked).toBe(false);
  const ratings = sim.getRenderSnapshot(0).players;
  const power = (id: number) => ratings.find(p => p.playerId === id)!.powerRating!.total;
  expect(view.otherPlayers).toEqual([
    rival(1, { age: 'dark', score: 1440, power: power(1), ourStance: 'neutral' }),
    rival(2, { age: 'dark', score: 0, power: power(2) }),
  ]);
  expect(sim.fog.getPlayerGrid(0)[40 * sim.map.width + 36]).toBe(FogState.UNEXPLORED);
  expect(view.visibleEnemies.some(entity => entity.id === hidden.id)).toBe(false);
});

it.each([[2, false], [3, true]] as const)('keeps %i seats with lock=%s outside dynamic diplomacy', (count, locked) => {
  const sim = arena(count, locked);
  sim.players.get(1)!.resources.gold += 100_000;
  sim.setAIController(0, new HierarchicalAIController('standard', registry));
  for (let i = 0; i < 60; i++) sim.step();
  expect(sim.getPlayerView(0).diplomacyLocked).toBe(locked);
  expect(sim.exportReplay().commandLog.flatMap(entry => entry.commands).some(command =>
    command.type === 'set_diplomacy' || command.type === 'tribute')).toBe(false);
});

it('forms a six-seat balance-of-power alliance and reproduces it on rerun and replay', () => {
  function setup(liveAI: boolean) {
    const sim = arena(6);
    // Seat 2 dominates; seats 0 and 1 are the two strongest potential coalition partners.
    sim.players.get(2)!.resources.gold += 105_000;
    for (const id of [0, 1]) sim.players.get(id)!.resources.gold += 15_000;
    if (liveAI) {
      for (const id of sim.players.keys()) sim.setAIController(id, new HierarchicalAIController('standard', registry));
    }
    return sim;
  }
  const play = () => {
    const sim = setup(true);
    for (let i = 0; i < 85; i++) sim.step();
    return sim;
  };
  const first = play(), second = play(), log = first.exportReplay().commandLog;
  expect(log.flatMap(entry => entry.commands)).toEqual(expect.arrayContaining([stance(0, 1, 'ally'), stance(1, 0, 'ally')]));
  expect(first.getPlayerView(0).alliedPlayerIds).toEqual([1]);
  expect(first.getPlayerView(0).otherPlayers?.find(p => p.playerId === 2)?.ourStance).toBe('enemy');
  expect(second.exportReplay().commandLog).toEqual(log);
  expect(second.computeStateHash()).toBe(first.computeStateHash());

  const replay = setup(false), orders = new Map(log.map(entry => [entry.tick, entry.commands]));
  while (replay.tick < first.tick) replay.step(orders.get(replay.tick));
  expect(replay.computeStateHash()).toBe(first.computeStateHash());
});

it.each(['wonder', 'relics', 'sacred_sites'] as const)('balances the public %s clock without a score lead', kind => {
  const view: PlayerView = { ...arena().getPlayerView(0), otherPlayers: [rival(1), rival(2)],
    victoryCountdown: { kind, ownerPlayerId: 1, ownerTeam: 1, remainingTicks: 3000, totalTicks: 6000 } };
  expect(decide(view, 'balancer').commands).toEqual([stance(0, 2, 'ally')]);
});

it('betrays a lagging truce with a clear advantage and limits gifts to a safe surplus', () => {
  const sim = arena(), initial = sim.getPlayerView(0);
  const view = { ...initial, otherPlayers: [rival(1, { ourStance: 'neutral', theirStance: 'neutral' }), rival(2)],
    [diplomacyObservations]: { ownPower: 2500, visibleAttackers: [] } };
  expect(decide(view, 'opportunist').commands).toEqual([stance(0, 1, 'enemy')]);
  expect(decide(view, 'guardian').commands).toEqual([]);

  const agent = new DiplomacyAgent();
  const wealthy = { ...view, otherPlayers: [rival(1, { ourStance: 'ally', theirStance: 'ally' }), rival(2)],
    resources: { food: 300, wood: 300, gold: 2500, stone: 200 } };
  const gift = decide(wealthy, 'mercantile', agent);
  expect(gift.commands).toEqual([{ type: 'tribute', playerId: 0, targetPlayerId: 1, resource: 'gold', amount: 200 }]);
  expect(gift.funds.gold).toBe(2300);
  expect(decide({ ...wealthy, tick: 2399 }, 'mercantile', agent).commands).toEqual([]);
  expect(decide({ ...wealthy, resources: { ...wealthy.resources, gold: 1700 } }, 'mercantile').commands).toEqual([]);

  const peace = { ...wealthy, otherPlayers: [rival(1, { power: 2800, theirStance: 'neutral' }), rival(2)] };
  expect(decide(peace, 'mercantile').commands).toEqual([]);
  sim.spawnEntityAtTile('market', 0, 11, 10, true);
  expect(decide({ ...peace, ownEntities: sim.getPlayerView(0).ownEntities }, 'mercantile').commands).toEqual([
    { type: 'tribute', playerId: 0, targetPlayerId: 1, resource: 'gold', amount: 200 },
    stance(0, 1, 'neutral'),
  ]);
});

function projectile(sim: SimEngine, source: SimEntity, target: SimEntity, damage: number, flankBonus = false) {
  sim.projectiles.push({ id: 1, kind: 'arrow', ownerId: source.ownerId, sourceEntityId: source.id, targetEntityId: target.id,
    x: source.x, y: source.y, z: 0, startX: source.x, startY: source.y, startZ: 0,
    targetX: target.x, targetY: target.y, targetZ: 0, arcHeightMilli: 0, elapsedTicks: 0, totalTicks: 1,
    splashRadiusMilli: 0, friendlyFire: false, damageByClass: { melee: damage }, sourceElevation: 0, flankBonus });
}

it('remembers only the visible attacker behind a neutral truce and enforces the stance cooldown', () => {
  const sim = arena();
  const victim = sim.spawnEntityAtTile('militia', 0, 19, 19, true);
  const visible = sim.spawnEntityAtTile('archer', 1, 20, 19, true);
  const hidden = sim.spawnEntityAtTile('archer', 2, 5, 34, true);
  victim.stance = visible.stance = hidden.stance = 'no_attack';
  sim.step([stance(0, 1, 'neutral'), stance(0, 2, 'neutral')]);
  expect(sim.fog.getPlayerGrid(0)[19 * sim.map.width + 20]).toBe(FogState.VISIBLE);
  expect(sim.fog.getPlayerGrid(0)[34 * sim.map.width + 5]).toBe(FogState.UNEXPLORED);
  projectile(sim, hidden, victim, 5);
  sim.step();
  expect(decide(sim.getPlayerView(0), 'vengeful').commands).toEqual([]);
  projectile(sim, visible, victim, 5);
  sim.step();
  const view = sim.getPlayerView(0), agent = new DiplomacyAgent();
  expect(decide(view, 'vengeful', agent).commands).toEqual([stance(0, 1, 'enemy')]);
  expect(decide({ ...view, tick: view.tick + 2099 }, 'vengeful', agent).commands).toEqual([]);
  expect(decide({ ...view, tick: view.tick + 2100 }, 'vengeful', agent).commands).toEqual([stance(0, 1, 'enemy')]);
});

it('announces the exact gold looted from a destroyed enemy cart once', () => {
  const sim = arena();
  const archer = sim.spawnEntityAtTile('archer', 0, 18, 18, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 20, 18, true);
  archer.stance = 'no_attack';
  cart.tradeGoldCarried = 181;
  const before = sim.players.get(0)!.resources.gold;
  projectile(sim, archer, cart, 400);
  sim.step();
  expect(sim.players.get(0)!.resources.gold - before).toBe(90);
  expect(sim.getRenderSnapshot(0).events).toContainEqual({
    type: 'civ_bonus_triggered', tick: 0, playerId: 0, title: '截获敌方商队', detail: '掠得 90 金',
  });
  sim.step();
  expect(sim.getRenderSnapshot(0).events.some(event => event.type === 'civ_bonus_triggered' && event.title === '截获敌方商队')).toBe(false);
});

it('rewards ordered flanking with 130% side and 150% rear damage on direct hits', () => {
  function hit(facing: number, flanking = false) {
    const sim = arena(2);
    const source = sim.spawnEntityAtTile('archer', 0, 18, 20, true);
    const target = sim.spawnEntityAtTile('militia', 1, 20, 20, true, facing);
    source.stance = target.stance = 'no_attack';
    expect(target.x - source.x).toBe(2 * MILLI_TILE);
    const before = target.hp;
    projectile(sim, source, target, 25, flanking);
    sim.step();
    return before - target.hp;
  }
  const front = hit(180_000);
  expect(front).toBeGreaterThan(5);
  expect(hit(90_000)).toBe(Math.trunc(front * 115 / 100));
  expect(hit(0)).toBe(Math.trunc(front * 130 / 100));
  expect(hit(90_000, true)).toBe(Math.trunc(front * 130 / 100));
  expect(hit(0, true)).toBe(Math.trunc(front * 150 / 100));
});
