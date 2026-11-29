import { GAIA_PLAYER_ID, MILLI_TILE, SIM_TPS, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { CampaignCommander } from '../src/ai/campaign-directives.js';
import { DiplomacyAgent } from '../src/ai/diplomacy-agent.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { StrategicIntentPlanner } from '../src/ai/strategic-intent.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const starts = [[7, 7], [41, 40], [6, 40]] as const;
function arena(ai = false) {
  const size = 48;
  return new SimEngine(registry, { seed: 29, victoryMode: 'conquest', diplomacyLocked: false,
    map: { formatVersion: 1, id: 'm29', templateId: 'open_plains', name: 'M29', seed: 29, width: size, height: size,
      terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(0), placements: [], triggers: [],
      playerStarts: starts.map(([tileX, tileY], playerIndex) => ({ tileX, tileY, playerIndex })) },
    players: starts.map((_, playerId) => ({ playerId, name: String(playerId), colorIndex: playerId, team: playerId,
      civId: 'aegis_kingdom', isAI: ai && playerId === 0, aiDifficulty: 'hard' })) });
}

function troops(sim: SimEngine, defId: string, owner: number, x: number, y: number, count: number) {
  return Array.from({ length: count }, (_, i) => {
    const unit = sim.spawnEntityAtTile(defId, owner, x + i % 2, y + Math.floor(i / 2), true);
    unit.stance = 'no_attack';
    return unit;
  });
}

function frame(sim: SimEngine, atTick = sim.tick): AIFrame {
  const view = { ...sim.getPlayerView(0), tick: atTick }, own = view.ownEntities, rules = DIFFICULTIES.hard;
  return { view, own, rules, defs: registry.entities, enemyDefs: registry.entities, buildings: [], techs: [],
    workers: own.filter(u => registry.getEntity(u.defId).gatherer), army: own.filter(u => registry.getEntity(u.defId).tags.includes('military')),
    home: own.find(u => registry.getEntity(u.defId).tags.includes('town_center')), budget: new OrderBudget(view, rules, []),
    uniqueUnits: new Set(), uniqueBuildings: new Set(), uniqueTechs: new Set(), disabled: new Set(), researched: new Set(), safeLeg: () => true };
}

function decide(planner: StrategicIntentPlanner, sim: SimEngine, tick = sim.tick) {
  const sees = (p: Vec2i) => sim.fog.isTileVisibleForPlayer(0, Math.floor(p.x / MILLI_TILE), Math.floor(p.y / MILLI_TILE));
  return planner.decide(frame(sim, tick), sees, () => undefined);
}

it('keeps emergency recall through a brief lull, then resumes field operations before its normal term', () => {
  const sim = arena(), planner = new StrategicIntentPlanner();
  sim.players.get(0)!.resources.gold = 0;
  const mine = sim.spawnEntityAtTile('rich_gold_mine', GAIA_PLAYER_ID, 19, 16, true);
  troops(sim, 'spearman', 0, 17, 15, 6);
  const raiders = troops(sim, 'knight', 1, 11, 9, 2);
  sim.step();
  const alert = decide(planner, sim);
  expect(alert).toMatchObject({ recall: true, intent: { goal: 'fortify_frontier' } });
  sim.step([{ type: 'delete_entity', playerId: 1, entityIds: raiders.map(u => u.id) }]);
  expect(decide(planner, sim, sim.tick).recall).toBe(true);
  expect(decide(planner, sim, sim.tick + 10 * SIM_TPS).recall).toBe(true);
  const released = decide(planner, sim, sim.tick + 21 * SIM_TPS);
  expect(released.recall).toBeFalsy();
  expect(released).toMatchObject({ intent: { goal: 'secure_gold' }, site: { id: mine.id } });
});

it('compares a modest gold shortage with an exposed caravan and discounts the same caravan under guard', () => {
  const sim = arena();
  sim.players.get(0)!.resources.gold = 105;
  troops(sim, 'knight', 0, 15, 11, 6);
  const mine = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 28, 26, true);
  sim.spawnEntityAtTile('villager', 0, 26, 25, true);
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 18, 13, true);
  sim.step();
  const view = sim.getPlayerView(0);
  expect(view.visibleEnemies.some(e => e.id === cart.id)).toBe(true);
  expect(view.visibleResources.some(e => e.id === mine.id)).toBe(true);
  expect(decide(new StrategicIntentPlanner(), sim)).toMatchObject({ intent: { goal: 'raid_trade' }, site: { id: cart.id } });
  troops(sim, 'spearman', 1, 18, 15, 10);
  sim.step();
  expect(decide(new StrategicIntentPlanner(), sim)).toMatchObject({ intent: { goal: 'secure_gold' }, site: { id: mine.id } });
});

it('abandons a depleted mine only after regaining sight of its tile', () => {
  const sim = arena(), planner = new StrategicIntentPlanner();
  sim.players.get(0)!.resources.gold = 0;
  troops(sim, 'spearman', 0, 10, 8, 4);
  const mine = sim.spawnEntityAtTile('rich_gold_mine', GAIA_PLAYER_ID, 29, 20, true);
  const scout = sim.spawnEntityAtTile('villager', 0, 28, 20, true);
  sim.step();
  const first = decide(planner, sim);
  expect(first).toMatchObject({ intent: { goal: 'secure_gold' }, site: { id: mine.id } });
  sim.step([{ type: 'delete_entity', playerId: 0, entityIds: [scout.id] }]);
  mine.resourceRemaining = 0;
  const alternate = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 12, 10, true);
  sim.step();
  expect(sim.fog.isTileVisibleForPlayer(0, 29, 20)).toBe(false);
  expect(decide(planner, sim).intent).toEqual(first.intent);
  sim.spawnEntityAtTile('villager', 0, 28, 20, true);
  sim.runUntilVictory(sim.tick + 2); // Includes the next fog refresh.
  expect(sim.fog.isTileVisibleForPlayer(0, 29, 20)).toBe(true);
  expect(decide(planner, sim)).toMatchObject({ intent: { goal: 'secure_gold', sinceTick: sim.tick }, site: { id: alternate.id } });
});

it.each([0, 4])('withdraws original survivors despite rear replacements and %i unrelated garrison occupants', sheltered => {
  const sim = arena(), commander = new CampaignCommander(), memory = new ScoutMemory();
  if (sheltered) {
    const home = sim.entities.get(frame(sim).home!.id)!;
    const guards = troops(sim, 'archer', 0, 9, 8, sheltered);
    sim.step([{ type: 'garrison', playerId: 0, buildingId: home.id, entityIds: guards.map(u => u.id) }]);
    while (sim.tick < 100 && home.garrisonedIds.length < sheltered) sim.step();
    expect(home.garrisonedIds).toHaveLength(sheltered);
    expect(frame(sim).army.some(u => guards.some(g => g.id === u.id))).toBe(false);
  }
  const column = troops(sim, 'spearman', 0, 21, 16, 8);
  sim.step([{ type: 'set_campaign_directive', playerId: 0, directive: {
    kind: 'seize_hold', x: 34_500, y: 23_500, radiusTiles: 4, retreatLossPct: 35, avoidCastles: false } }]);
  function orders() {
    const f = frame(sim);
    commander.run(f, memory, f.view.campaignDirective!);
    return f.budget.commands;
  }
  const outgoing = orders().find(c => c.type === 'attack_move');
  expect(outgoing?.entityIds).toEqual(expect.arrayContaining(column.map(u => u.id)));
  const headcount = frame(sim).army.length;
  for (const first of [0, 2]) {
    sim.step([{ type: 'delete_entity', playerId: 0, entityIds: column.slice(first, first + 2).map(u => u.id) }]);
    troops(sim, 'spearman', 0, 8, 12 + first, 2);
    sim.step();
    expect(frame(sim).army).toHaveLength(headcount);
    const home = frame(sim).home!;
    const withdrawing = orders().filter(c => c.type === 'move' && c.target.x === home.x && c.target.y === home.y);
    if (first === 0) expect(withdrawing).toHaveLength(0);
    else {
      const participants = withdrawing.flatMap(c => 'entityIds' in c ? c.entityIds : []);
      expect(participants.filter(id => column.some(u => u.id === id))).toEqual(column.slice(4).map(u => u.id));
      expect(participants.every(id => outgoing!.entityIds.includes(id))).toBe(true);
    }
  }
});

it('separates killed mission members from living passengers when recruits also embark between decisions', () => {
  const sim = arena(), commander = new CampaignCommander(), memory = new ScoutMemory();
  const castle = sim.spawnEntityAtTile('castle', 0, 19, 16, true);
  const party = troops(sim, 'spearman', 0, 24, 16, 8);
  sim.step([{ type: 'set_campaign_directive', playerId: 0, directive: { kind: 'seize_hold', x: 34_500, y: 24_500,
    radiusTiles: 4, retreatLossPct: 35, avoidCastles: false } }]);
  function orders() {
    const f = frame(sim);
    commander.run(f, memory, f.view.campaignDirective!);
    return f.budget.commands;
  }
  expect(orders().some(c => c.type === 'attack_move' && party.every(u => c.entityIds.includes(u.id)))).toBe(true);
  const sheltered = party[6]!;
  const newGuards = [16, 17, 18].map(y => sim.spawnEntityAtTile('spearman', 0, 18, y, true));
  const hide = [sheltered, ...newGuards].map(u => u.id);
  sim.step([{ type: 'delete_entity', playerId: 0, entityIds: party.slice(0, 2).map(u => u.id) },
    { type: 'garrison', playerId: 0, buildingId: castle.id, entityIds: hide }]);
  const deadline = sim.tick + 150;
  while (sim.tick < deadline && castle.garrisonedIds.length < hide.length) sim.step();
  expect(castle.garrisonedIds).toEqual(expect.arrayContaining(hide));
  const home = frame(sim).home!;
  const recallIds = () => orders().flatMap(c =>
    c.type === 'move' && c.target.x === home.x && c.target.y === home.y ? c.entityIds : []);
  expect(recallIds()).toEqual([]); // Two dead. The sheltered original is still alive.
  sim.step([{ type: 'delete_entity', playerId: 0, entityIds: party.slice(2, 4).map(u => u.id) }]);
  const withdrawing = recallIds();
  expect(withdrawing).toEqual(expect.arrayContaining([party[4]!.id, party[5]!.id, party[7]!.id]));
  expect(withdrawing).not.toContain(sheltered.id);
  sim.step([{ type: 'ungarrison', playerId: 0, buildingId: castle.id }]);
  const disembarked = recallIds();
  expect(disembarked).toContain(sheltered.id);
  expect(disembarked.every(id => !newGuards.some(guard => guard.id === id))).toBe(true);
});

it('assigns an autonomous raid to a mobile detachment and leaves troops available at home', () => {
  const sim = arena();
  troops(sim, 'spearman', 0, 9, 8, 12);
  const riders = troops(sim, 'knight', 0, 19, 13, 6);
  const cart = sim.spawnEntityAtTile('trade_cart', 1, 22, 14, true);
  sim.step();
  const f = frame(sim);
  new CampaignCommander().run(f, new ScoutMemory(), { kind: 'raid_economy', x: cart.x, y: cart.y,
    radiusTiles: 6, retreatLossPct: 35, avoidCastles: true, issuedTick: sim.tick, initialArmyCount: f.army.length }, false);
  const raid = f.budget.commands.find(c => c.type === 'attack_target' && c.targetEntityId === cart.id);
  expect(raid?.type).toBe('attack_target');
  if (raid?.type !== 'attack_target') throw new Error('raid missing');
  expect(raid.entityIds.some(id => riders.some(r => r.id === id))).toBe(true);
  expect(raid.entityIds.length).toBeLessThanOrEqual(Math.floor(f.army.length / 2));
});

it('ends a prolonged inconclusive hostility with an AI proposal and an actual reciprocal neutral declaration', () => {
  const sim = arena(), proposer = new DiplomacyAgent(), responder = new DiplomacyAgent();
  function orders(id: number, agent: DiplomacyAgent) {
    const view = sim.getPlayerView(id), budget = new OrderBudget(view, DIFFICULTIES.hard, []);
    agent.run({ view, budget, defs: registry.entities }, 'guardian');
    return budget.commands;
  }
  for (const p of sim.players.values()) p.score = 800;
  expect(orders(0, proposer)).toEqual([]);
  sim.tick = 5 * 60 * SIM_TPS;
  sim.players.get(0)!.resources.food = 60;
  const proposal = orders(0, proposer).find(c => c.type === 'set_diplomacy' && c.stance === 'neutral');
  if (proposal?.type !== 'set_diplomacy') throw new Error('stalled fronts did not prompt a truce proposal');
  sim.step([proposal]);
  const recipient = proposal.targetPlayerId;
  sim.players.get(recipient)!.resources.food = 60;
  const reply = orders(recipient, responder);
  expect(reply).toContainEqual({ type: 'set_diplomacy', playerId: recipient, targetPlayerId: 0, stance: 'neutral' });
  sim.step(reply);
  expect(sim.getPlayerView(0).otherPlayers?.find(r => r.playerId === recipient)).toMatchObject({ ourStance: 'neutral', theirStance: 'neutral' });
  expect(sim.getMatchAnalytics().chronicle?.some(e => e.title === '达成停战')).toBe(true);
});

it('reproduces the reciprocal truce, AI commands and authoritative state on a second run and command replay', () => {
  const proposal: SimCommand = { type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' };
  const setup = () => {
    const sim = arena(true);
    sim.players.get(0)!.resources.food = 60;
    return sim;
  };
  const first = setup(), second = setup();
  for (const sim of [first, second]) { sim.step([proposal]); sim.runUntilVictory(220); }
  const log = first.exportReplay().commandLog;
  expect(log.flatMap(e => e.commands)).toContainEqual({ type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' });
  expect(second.exportReplay().commandLog).toEqual(log);
  const replay = setup(), commands = new Map(log.map(e => [e.tick, e.commands]));
  replay.aiControllers.clear();
  while (replay.tick < first.tick) replay.step(commands.get(replay.tick));
  for (const sim of [second, replay]) {
    expect(sim.exportReplay().checksums).toEqual(first.exportReplay().checksums);
    expect(sim.computeStateHash()).toBe(first.computeStateHash());
  }
});

function neutralOrders(sim: SimEngine, agent: DiplomacyAgent, tick: number) {
  const f = frame(sim, tick);
  agent.run(f, 'guardian');
  return f.budget.commands.filter(c => c.type === 'set_diplomacy' && c.stance === 'neutral');
}

it('keeps a healthy, evenly matched FFA hostile through a long quiet front and an unsupported peace offer', () => {
  const sim = arena(), agent = new DiplomacyAgent();
  for (const p of sim.players.values()) p.score = 1200;
  sim.players.get(0)!.resources = { food: 600, wood: 600, gold: 600, stone: 200 };
  const tick = 5 * 60 * SIM_TPS;
  expect(neutralOrders(sim, agent, 0)).toEqual([]);
  expect(neutralOrders(sim, agent, tick)).toEqual([]);
  sim.step([{ type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' }]);
  expect(neutralOrders(sim, agent, tick + 1)).toEqual([]);
});

it('declines a much weaker rival’s neutral offer while ahead, despite a low food stockpile', () => {
  const sim = arena();
  sim.step([{ type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' }]);
  sim.players.get(0)!.score = 3400;
  sim.players.get(1)!.score = sim.players.get(2)!.score = 800;
  sim.players.get(0)!.resources.food = 60;
  expect(neutralOrders(sim, new DiplomacyAgent(), 5 * 60 * SIM_TPS))
    .not.toContainEqual({ type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' });
});

it('spaces repeated ceasefires with the same partner beyond the global stance cooldown', () => {
  const sim = arena(), agent = new DiplomacyAgent();
  sim.step([
    { type: 'set_diplomacy', playerId: 0, targetPlayerId: 2, stance: 'ally' },
    { type: 'set_diplomacy', playerId: 2, targetPlayerId: 0, stance: 'ally' },
    { type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' },
  ]);
  for (const p of sim.players.values()) p.score = 1200;
  sim.players.get(0)!.resources.food = 60;
  const start = sim.tick, accept = { type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' };
  const first = neutralOrders(sim, agent, start);
  expect(first).toContainEqual(accept);
  sim.step(first);
  sim.step([{ type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'enemy' }]);
  expect(neutralOrders(sim, agent, start + 8 * 60 * SIM_TPS - 1)).toEqual([]);
  expect(neutralOrders(sim, agent, start + 8 * 60 * SIM_TPS)).toContainEqual(accept);
});
