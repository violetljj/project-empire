import { GAIA_PLAYER_ID, MILLI_TILE, type CampaignDirectiveKind, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { AdaptiveCampaign } from '../src/ai/adaptive-campaign.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const kinds = ['seize_hold', 'raid_economy', 'feint_pressure', 'defend_zone'] as const;
const center = { x: 25_500, y: 17_500 };
type DirectiveInput = NonNullable<Extract<SimCommand, { type: 'set_campaign_directive' }>['directive']>;
function issue(kind: CampaignDirectiveKind, edits: Partial<DirectiveInput> = {}): SimCommand {
  return { type: 'set_campaign_directive', playerId: 0, directive: { kind, ...center, ...edits } };
}
const clear: SimCommand = { type: 'set_campaign_directive', playerId: 0, directive: null };

function arena(seed = 26, aiSeat = true) {
  const size = 48;
  const sim = new SimEngine(registry, {
    seed, victoryMode: 'conquest',
    map: { formatVersion: 1, id: 'm26', name: 'M26', templateId: 'open_plains', seed,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(0),
      playerStarts: [{ playerIndex: 0, tileX: 6, tileY: 7 }, { playerIndex: 1, tileX: 42, tileY: 41 }],
      placements: [], triggers: [] },
    players: [0, 1].map(playerId => ({ playerId, team: playerId, name: String(playerId), civId: 'aegis_kingdom',
      colorIndex: playerId, isAI: playerId === 0 && aiSeat })),
  });
  sim.aiControllers.clear();
  return sim;
}

function troops(sim: SimEngine, count: number, x: number, y: number, owner = 0) {
  return Array.from({ length: count }, (_, i) => {
    const unit = sim.spawnEntityAtTile('spearman', owner, x, y + i % 3, true);
    unit.stance = 'no_attack';
    return unit;
  });
}

// The dispatcher and fog produce the real seat view. Advance the decision clock only so
// these tactical comparisons all start with identical positions and unspent order budgets.
function orders(sim: SimEngine, ids: number[], ai = new HierarchicalAIController('grandmaster', registry)) {
  const view = sim.getPlayerView(0);
  const cadence = DIFFICULTIES.grandmaster.cadence;
  return ai.decide({ ...view, tick: Math.ceil(view.tick / cadence) * cadence })
    .filter(order => 'entityIds' in order && order.entityIds.some(id => ids.includes(id)));
}
function moves(commands: SimCommand[]) {
  return commands.filter(c => c.type === 'move' || c.type === 'attack_move');
}
function distance(a: Vec2i, b: Vec2i) { return (a.x - b.x) ** 2 + (a.y - b.y) ** 2; }

it.each(kinds)('issues and clears %s in authoritative state, own HUD, view and replay hash', kind => {
  const sim = arena(), control = arena();
  for (const match of [sim, control]) {
    troops(match, 3, 13, 12);
    troops(match, 2, 34, 33, 1);
    match.spawnEntityAtTile('trade_cart', 0, 12, 14, true);
  }
  const count = sim.getPlayerView(0).ownEntities.filter(e => registry.getEntity(e.defId).tags.includes('military')).length;
  sim.step([issue(kind)]);
  control.step();
  const expected = { kind, ...center, radiusTiles: 10, retreatLossPct: 35, avoidCastles: true, issuedTick: 0,
    initialArmyCount: count };
  expect(sim.players.get(0)!.campaignDirective).toEqual(expected);
  expect(sim.getPlayerView(0).campaignDirective).toEqual(expected);
  expect(sim.getRenderSnapshot(0).players.find(p => p.playerId === 0)?.campaignDirective).toEqual(expected);
  expect(sim.getPlayerView(1).campaignDirective).toBeUndefined();
  expect(sim.getRenderSnapshot(1).players.find(p => p.playerId === 0)?.campaignDirective).toBeUndefined();
  expect(sim.computeStateHash()).not.toBe(control.computeStateHash());
  sim.step([clear]);
  control.step();
  expect(sim.getPlayerView(0).campaignDirective).toBeUndefined();
  expect(sim.getRenderSnapshot(0).players[0]?.campaignDirective).toBeUndefined();
  expect(sim.computeStateHash()).toBe(control.computeStateHash());
});

it('advances toward the seizure zone and holds troops already inside instead of chasing a distant enemy', () => {
  const sim = arena(), column = troops(sim, 5, 14, 17), guards = troops(sim, 4, 25, 16);
  sim.spawnEntityAtTile('villager', 1, 30, 16, true);
  sim.step([issue('seize_hold', { radiusTiles: 3 })]);
  const commands = orders(sim, column.concat(guards).map(e => e.id));
  expect(moves(commands).some(c => c.entityIds.includes(column[0]!.id) && distance(c.target, center) <= (3 * MILLI_TILE) ** 2)).toBe(true);
  expect(commands.some(c => c.type === 'attack_target' && c.entityIds.some(id => guards.some(g => g.id === id)))).toBe(false);
  expect(moves(commands).filter(c => c.entityIds.some(id => guards.some(g => g.id === id)))
    .every(c => distance(c.target, center) <= (3 * MILLI_TILE) ** 2)).toBe(true);
});

it('raids visible cargo over a nearby soldier and intercepts that soldier on a defense order', () => {
  for (const kind of ['raid_economy', 'defend_zone'] as const) {
    const sim = arena(), field = troops(sim, 7, 22, 16);
    const [soldier] = troops(sim, 1, 24, 16, 1);
    const cart = sim.spawnEntityAtTile('trade_cart', 1, 25, 18, true);
    sim.step([issue(kind, { radiusTiles: 5 })]);
    const chosen = orders(sim, field.map(e => e.id)).filter(c => c.type === 'attack_target');
    expect(chosen.map(c => c.targetEntityId)).toContain(kind === 'raid_economy' ? cart.id : soldier!.id);
  }
});

it('uses a feint to open distance when the visible defenders outnumber its column', () => {
  const sim = arena(), field = troops(sim, 4, 22, 16);
  troops(sim, 12, 25, 16, 1);
  sim.step([issue('feint_pressure', { radiusTiles: 5 })]);
  const commands = orders(sim, field.map(e => e.id));
  expect(commands.some(c => c.type === 'attack_target')).toBe(false);
  expect(moves(commands).some(c => c.type === 'move' && distance(c.target, center) > distance(field[0]!, center))).toBe(true);
});

it('keeps assault orders outside the observed fortress weapon envelope', () => {
  const sim = arena(), field = troops(sim, 5, 13, 17);
  const castle = sim.spawnEntityAtTile('castle', 1, 23, 15, true);
  // A forward worker sees the fortress while the formation is still outside its weapons.
  sim.spawnEntityAtTile('villager', 0, 22, 17, true);
  sim.step([issue('seize_hold', { x: castle.x, y: castle.y, radiusTiles: 3 })]);
  expect(sim.getPlayerView(0).visibleEnemies.some(e => e.id === castle.id)).toBe(true);
  const commands = orders(sim, field.map(e => e.id)), range = Math.max(...sim.getDefForEntity(castle).combat!.weapons.map(w => w.maxRangeMilli));
  expect(commands.some(c => c.type === 'attack_target' && c.targetEntityId === castle.id)).toBe(false);
  expect(moves(commands).every(c => distance(c.target, castle) > range ** 2)).toBe(true);
  expect(moves(commands).length).toBeGreaterThan(0);
});

it('withdraws surviving troops to the capital when the issued loss threshold is exceeded', () => {
  const sim = arena(), field = troops(sim, 9, 27, 20);
  sim.step([issue('seize_hold', { x: 36_500, y: 20_500, radiusTiles: 3, retreatLossPct: 30, avoidCastles: false })]);
  expect(sim.getPlayerView(0).campaignDirective).toMatchObject({ retreatLossPct: 30, avoidCastles: false });
  sim.step([{ type: 'delete_entity', playerId: 0, entityIds: field.slice(0, 5).map(e => e.id) }]);
  const home = sim.getPlayerView(0).ownEntities.find(e => registry.getEntity(e.defId).tags.includes('town_center'))!;
  const survivors = field.slice(5), commands = orders(sim, survivors.map(e => e.id));
  for (const unit of survivors) {
    expect(moves(commands).some(c => c.type === 'move' && c.entityIds.includes(unit.id) &&
      distance(c.target, home) <= (6 * MILLI_TILE) ** 2)).toBe(true);
  }
});

function campaignFrame(sim: SimEngine): AIFrame {
  const view = sim.getPlayerView(0), own = view.ownEntities, rules = DIFFICULTIES.grandmaster;
  return { view, own, rules, defs: registry.entities, enemyDefs: registry.entities, buildings: [], techs: [],
    workers: own.filter(e => !!registry.getEntity(e.defId).gatherer), army: own.filter(e => registry.getEntity(e.defId).tags.includes('military')),
    home: own.find(e => registry.getEntity(e.defId).tags.includes('town_center')), budget: new OrderBudget(view, rules, []),
    disabled: new Set(), uniqueUnits: new Set(), uniqueBuildings: new Set(), uniqueTechs: new Set(), researched: new Set(),
    safeLeg: () => true };
}

it('commits to a scouted waystation, then consolidates it with troops on site', () => {
  const sim = arena(), planner = new AdaptiveCampaign();
  troops(sim, 7, 12, 12);
  const site = sim.spawnEntityAtTile('trade_waystation', GAIA_PLAYER_ID, 27, 19, true);
  const sees = (p: Vec2i) => sim.fog.isTileVisibleForPlayer(0, Math.floor(p.x / MILLI_TILE), Math.floor(p.y / MILLI_TILE));
  expect(planner.limitedWar(campaignFrame(sim), sees)).toBeUndefined();
  sim.spawnEntityAtTile('villager', 0, 25, 18, true);
  sim.runUntilVictory(85);
  expect(planner.limitedWar(campaignFrame(sim), sees)).toMatchObject({ kind: 'seize_hold', x: site.x, y: site.y });
  troops(sim, 3, 27, 18);
  sim.step();
  expect(planner.limitedWar(campaignFrame(sim), sees)).toMatchObject({ kind: 'defend_zone', x: site.x, y: site.y });
});

it('screens a probe at a distant work site while keeping most troops free', () => {
  const sim = arena();
  troops(sim, 12, 10, 12);
  sim.spawnEntityAtTile('mining_camp', 0, 32, 14, true);
  const [raider] = troops(sim, 1, 34, 15, 1);
  sim.step();
  const frame = campaignFrame(sim);
  const plan = new AdaptiveCampaign().plan(frame, new ScoutMemory(), undefined, false);
  expect(plan.screen?.enemy.id).toBe(raider!.id);
  expect(plan.screen!.ids.length).toBeGreaterThan(0);
  expect(plan.screen!.ids.length).toBeLessThanOrEqual(Math.floor(frame.army.length / 3));
  expect(plan.holdOffensive).toBe(false);
});

it('publishes a fallen citadel from analytics and keeps older snapshot arrays stable', () => {
  const sim = arena(), before = sim.getRenderSnapshot(0);
  const castle = sim.spawnEntityAtTile('castle', 1, 20, 19, true);
  const soldier = sim.spawnEntityAtTile('archer', 0, 18, 19, true);
  castle.hp = 1;
  sim.projectiles.push({ id: 1, kind: 'arrow', ownerId: 0, sourceEntityId: soldier.id, targetEntityId: castle.id,
    x: soldier.x, y: soldier.y, z: 0, startX: soldier.x, startY: soldier.y, startZ: 0,
    targetX: castle.x, targetY: castle.y, targetZ: 0, arcHeightMilli: 0, elapsedTicks: 0, totalTicks: 1,
    splashRadiusMilli: 0, friendlyFire: false, damageByClass: { melee: 1000 }, sourceElevation: 0 });
  sim.step();
  const landmarks = sim.getRenderSnapshot(0).historicalLandmarks;
  expect(landmarks).toEqual(sim.getMatchAnalytics().historicalLandmarks);
  expect(landmarks).toEqual([expect.objectContaining({ kind: 'fallen_citadel', x: castle.x, y: castle.y, playerIds: [0, 1] })]);
  expect(before.historicalLandmarks ?? []).toEqual([]);
});

it.each([26, 126])('replays real military autopilot and directed marches with identical hashes for seed %i', seed => {
  function setup() {
    const sim = arena(seed, false);
    troops(sim, 6, 13, 15);
    return sim;
  }
  function live() {
    const sim = setup();
    sim.step([issue('seize_hold', { radiusTiles: 3 })]);
    sim.step([{ type: 'set_player_autopilot', playerId: 0, mode: 'military', difficulty: 'grandmaster', enabled: true }]);
    while (sim.tick < 60) sim.step();
    expect(sim.getPlayerView(0).ownEntities.some(e => e.defId === 'spearman' && e.x > 14 * MILLI_TILE)).toBe(true);
    sim.step([clear]);
    return sim;
  }
  const first = live(), second = live(), log = first.exportReplay().commandLog;
  expect(second.exportReplay().commandLog).toEqual(log);
  const replay = setup(), ticks = new Map(log.map(entry => [entry.tick, entry.commands]));
  while (replay.tick < first.tick) replay.step(ticks.get(replay.tick));
  expect([second.computeStateHash(), replay.computeStateHash()]).toEqual([first.computeStateHash(), first.computeStateHash()]);
});
