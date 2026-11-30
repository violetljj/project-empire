import { MILLI_TILE, PassabilityDomain, type DiplomaticPersonality, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { AdaptiveCampaign } from '../src/ai/adaptive-campaign.js';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { CampaignCommander } from '../src/ai/campaign-directives.js';
import { DiplomacyAgent, diplomacyObservations, type DiplomacyObservation } from '../src/ai/diplomacy-agent.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civs = ['aegis_kingdom', 'crescent_sultanate', 'steppe_khanate', 'xuanyao_dynasty', 'frostwolf_jarldom', 'solaris_dominion'];
const starts = [[8, 19], [39, 39], [6, 39], [39, 6], [21, 5], [22, 39]] as const;
const size = 48;

function match(count = 3, river?: 'shallow_water' | 'deep_water') {
  return new SimEngine(registry, {
    seed: 27, diplomacyLocked: false, victoryMode: 'conquest', seasonsEnabled: river !== undefined,
    map: { formatVersion: 1, id: 'm27', name: 'M27', templateId: 'open_plains', seed: 27, width: size, height: size,
      terrain: Array.from({ length: size * size }, (_, i) => {
        const x = i % size;
        if (river === 'deep_water' && x >= 18 && x <= 21) return river;
        if (river === 'shallow_water' && x >= 19 && x <= 21) return x === 20 ? 'deep_water' : river;
        return 'grass';
      }),
      elevation: Array(size * size).fill(0), placements: [], triggers: [],
      playerStarts: starts.slice(0, count).map(([tileX, tileY], playerIndex) => ({ tileX, tileY, playerIndex })) },
    players: civs.slice(0, count).map((civId, playerId) => ({
      playerId, name: String(playerId), civId, colorIndex: playerId, team: playerId, isAI: false,
    })),
  });
}

function gift(from: number, to: number, amount: number): SimCommand {
  return { type: 'tribute', playerId: from, targetPlayerId: to, resource: 'wood', amount };
}
function stance(playerId: number, targetPlayerId: number, value: 'neutral' | 'ally'): SimCommand {
  return { type: 'set_diplomacy', playerId, targetPlayerId, stance: value };
}
function receipts(sim: SimEngine, id: number) {
  return (sim.getPlayerView(id) as DiplomacyObservation)[diplomacyObservations]?.receivedTributeByPlayer;
}
function diplomaticResponse(sim: SimEngine, id: number, personality: DiplomaticPersonality, agent = new DiplomacyAgent()) {
  const view = sim.getPlayerView(id), budget = new OrderBudget(view, DIFFICULTIES.hard, []);
  agent.run({ view, budget, defs: registry.entities }, personality);
  return budget.commands;
}

it('counts actual fee-adjusted receipts only for the addressee and expires each payment independently', () => {
  const sim = match();
  sim.step([gift(0, 1, 225)]); // No market or mutual alliance yet.
  expect(receipts(sim, 1)?.get(0)).toBeUndefined();
  sim.spawnEntityAtTile('market', 0, 12, 24, true);
  const before = sim.players.get(1)!.resources.wood;
  sim.step([gift(0, 1, 100)]);
  expect(diplomaticResponse(sim, 1, 'guardian')).toEqual([]);
  sim.step([gift(0, 1, 125)]);
  expect(sim.players.get(1)!.resources.wood - before).toBe(180);
  expect(receipts(sim, 1)?.get(0)).toBe(180);
  expect(receipts(sim, 0)?.size ?? 0).toBe(0);
  expect(receipts(sim, 2)?.size ?? 0).toBe(0);
  expect(diplomaticResponse(sim, 1, 'guardian')).toContainEqual(stance(1, 0, 'neutral'));
  sim.tick = 3601; // Only the tick-1 transfer has aged out.
  expect(receipts(sim, 1)?.get(0)).toBe(100);
  sim.step();
  expect(receipts(sim, 1)?.get(0) ?? 0).toBe(0);
});

it('reciprocates an unsolicited alliance, respects the stance cooldown, and denies a hegemon the same bargain', () => {
  const sim = match(), agent = new DiplomacyAgent();
  sim.step([stance(0, 1, 'ally')]);
  expect(diplomaticResponse(sim, 1, 'mercantile', agent)).toContainEqual(stance(1, 0, 'ally'));
  expect(diplomaticResponse(sim, 1, 'mercantile', agent)).toEqual([]);
  sim.players.get(0)!.resources.gold += 80_000;
  sim.step();
  expect(diplomaticResponse(sim, 1, 'mercantile')).not.toContainEqual(stance(1, 0, 'ally'));
});

it('seeks a strong third power after an observed attack even when the aggressor has no global power lead', () => {
  const sim = match();
  for (const [id, power] of [[0, 2000], [1, 1000], [2, 1900]] as const) sim.players.get(id)!.resources.gold += 25 * power;
  const victim = sim.spawnEntityAtTile('spearman', 1, 30, 31, true);
  const attacker = sim.spawnEntityAtTile('archer', 0, 31, 31, true);
  attacker.stance = victim.stance = 'no_attack';
  sim.step();
  expect(diplomaticResponse(sim, 1, 'vengeful')).toEqual([]);
  sim.projectiles.push({ id: 1, kind: 'arrow', ownerId: 0, sourceEntityId: attacker.id, targetEntityId: victim.id,
    x: attacker.x, y: attacker.y, z: 0, startX: attacker.x, startY: attacker.y, startZ: 0,
    targetX: victim.x, targetY: victim.y, targetZ: 0, arcHeightMilli: 0, elapsedTicks: 0, totalTicks: 1,
    splashRadiusMilli: 0, friendlyFire: false, damageByClass: { melee: 10 }, sourceElevation: 0 });
  sim.step();
  const commands = diplomaticResponse(sim, 1, 'vengeful');
  expect(commands).toContainEqual(stance(1, 2, 'ally'));
  expect(commands).not.toContainEqual(stance(1, 0, 'ally'));
});

function field(sim: SimEngine): AIFrame {
  const view = sim.getPlayerView(0), own = view.ownEntities, rules = DIFFICULTIES.grandmaster;
  return { view, own, rules, defs: registry.entities, enemyDefs: registry.entities, buildings: [], techs: [],
    army: own.filter(e => registry.getEntity(e.defId).tags.includes('military')),
    workers: own.filter(e => !!registry.getEntity(e.defId).gatherer),
    home: own.find(e => registry.getEntity(e.defId).tags.includes('town_center')),
    budget: new OrderBudget(view, rules, []), disabled: new Set(), uniqueUnits: new Set(), uniqueBuildings: new Set(),
    uniqueTechs: new Set(), researched: new Set(), safeLeg: () => true };
}

it('sends a mounted detachment across known river ice and calls it back while the ice still carries land units', () => {
  const sim = match(2, 'shallow_water');
  const horse = [17, 18, 19].map(y => sim.spawnEntityAtTile('knight', 0, 16, y, true));
  const infantry = sim.spawnEntityAtTile('spearman', 0, 16, 20, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 24, 19, true);
  cart.hp = cart.maxHp = 10_000; // Keep the target alive to isolate the thaw deadline from a successful raid.
  sim.spawnEntityAtTile('villager', 0, 23, 22, true);
  const planner = new AdaptiveCampaign(), commander = new CampaignCommander(), memory = new ScoutMemory();
  const sees = (p: Vec2i) => sim.fog.isTileVisibleForPlayer(0, Math.floor(p.x / MILLI_TILE), Math.floor(p.y / MILLI_TILE));
  sim.step();
  expect(sim.nav.isWalkable(20, 19, PassabilityDomain.LAND)).toBe(false);
  expect(planner.limitedWar(field(sim), sees)).toBeUndefined();
  sim.tick = 18_000; // Start in winter, then simulate every tick through the return crossing.
  sim.step();
  expect(sim.nav.isWalkable(20, 19, PassabilityDomain.LAND)).toBe(true);
  const outbound = field(sim);
  expect(outbound.view.visibleEnemies.some(e => e.id === cart.id)).toBe(true);
  const raid = planner.limitedWar(outbound, sees);
  expect(raid).toMatchObject({ kind: 'raid_economy', x: cart.x, y: cart.y });
  commander.run(outbound, memory, raid!, false);
  const issued = outbound.budget.commands.flatMap(c => 'entityIds' in c ? c.entityIds : []);
  expect(issued.some(id => horse.some(u => u.id === id))).toBe(true);
  expect(issued).not.toContain(infantry.id);
  sim.step(outbound.budget.commands);
  const party = issued.map(id => sim.entities.get(id)!);
  let crossed = false, recalled = false, landed = false;
  while (sim.tick < 18_721 && !landed) {
    let commands: SimCommand[] = [];
    if (sim.tick % DIFFICULTIES.grandmaster.cadence === 0) {
      const current = field(sim), duty = planner.limitedWar(current, sees);
      if (duty) commander.run(current, memory, duty, false);
      commands = current.budget.commands;
      recalled ||= crossed && commands.some(c => c.type === 'move' && c.target.x < 19_000 &&
        c.entityIds.some(id => issued.includes(id)));
    }
    sim.step(commands);
    crossed ||= party.some(unit => unit.x > 22_000);
    landed = recalled && party.every(unit => unit.x < 19_000 && unit.hp > 0);
  }
  expect({ crossed, recalled, landed }).toEqual({ crossed: true, recalled: true, landed: true });
  expect(cart.hp).toBeGreaterThan(0);
  expect(sim.getPlayerView(0).waterFrozen).toBe(true);
});

it('requires knowledge of the ice itself when an observer on the far shore can already see a caravan', () => {
  const sim = match(2, 'shallow_water'), planner = new AdaptiveCampaign();
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 33, 19, true);
  sim.spawnEntityAtTile('villager', 0, 34, 20, true);
  for (const y of [17, 18, 19]) sim.spawnEntityAtTile('knight', 0, 8, y, true);
  sim.tick = 16_000;
  sim.step();
  const sees = (p: Vec2i) => sim.fog.isTileVisibleForPlayer(0, Math.floor(p.x / MILLI_TILE), Math.floor(p.y / MILLI_TILE));
  const ice = { x: 20_500, y: 19_500 };
  expect(sim.nav.isWinterIce(sim.nav.index(20, 19))).toBe(true);
  expect(sees(cart)).toBe(true);
  expect(sees(ice)).toBe(false);
  expect(planner.limitedWar(field(sim), sees)).toBeUndefined();
});

it('maintains the home reserve while screening a newly exposed icy flank and ignores an unfrozen deep channel', () => {
  for (const river of ['shallow_water', 'deep_water'] as const) {
    const sim = match(2, river), planner = new AdaptiveCampaign(), memory = new ScoutMemory();
    const raider = sim.spawnEntityAtTile('spearman', 1, 24, 19, true);
    sim.spawnEntityAtTile('villager', 0, 16, 19, true);
    for (let y = 15; y < 21; y++) sim.spawnEntityAtTile('knight', 0, 17, y, true).stance = 'no_attack';
    sim.tick = 16_000;
    sim.step();
    const view = field(sim);
    expect(view.view.visibleEnemies.some(e => e.id === raider.id)).toBe(true);
    const screen = planner.plan(view, memory, undefined, false).screen;
    if (river === 'shallow_water') {
      expect(screen?.iceFlank).toBe(true);
      expect(screen?.ids.length).toBeGreaterThan(0);
      expect(screen!.ids.length).toBeLessThan(view.army.length);
    } else {
      expect(sim.nav.isWalkable(20, 19, PassabilityDomain.LAND)).toBe(false);
      expect(screen?.iceFlank).toBeFalsy();
    }
  }
});

it('reproduces six autonomous seats responding to the same tribute on an independent rerun and command replay', () => {
  function setup(ai: boolean) {
    const sim = match(6);
    sim.spawnEntityAtTile('market', 0, 12, 24, true);
    if (ai) for (const id of sim.players.keys()) sim.setAIController(id, new HierarchicalAIController('standard', registry));
    return sim;
  }
  function play() {
    const sim = setup(true);
    sim.step([gift(0, 1, 225)]);
    sim.runUntilVictory(90);
    return sim;
  }
  const first = play(), second = play(), log = first.exportReplay().commandLog;
  expect(log.flatMap(e => e.commands)).toContainEqual(stance(1, 0, 'neutral'));
  expect(second.exportReplay().commandLog).toEqual(log);
  const replay = setup(false), byTick = new Map(log.map(e => [e.tick, e.commands]));
  while (replay.tick < first.tick) replay.step(byTick.get(replay.tick));
  expect([second.computeStateHash(), replay.computeStateHash()]).toEqual([first.computeStateHash(), first.computeStateHash()]);
});
