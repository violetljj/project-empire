import { GAIA_PLAYER_ID, MILLI_TILE, type HeroicDossier, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it, vi } from 'vitest';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { TacticalMicro } from '../src/ai/tactical-micro.js';
import { MatchAnalyticsTracker } from '../src/engine/match-analytics.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const starts = [[7, 8], [50, 49], [7, 50], [49, 7]] as const;
function arena(ai = false) {
  const size = 64;
  return new SimEngine(registry, { seed: 28, victoryMode: 'conquest', diplomacyLocked: false,
    map: { formatVersion: 1, id: 'm28', templateId: 'open_plains', name: 'M28', seed: 28, width: size, height: size,
      elevation: Array(size * size).fill(0), terrain: Array(size * size).fill('grass'), placements: [], triggers: [],
      playerStarts: starts.map(([tileX, tileY], playerIndex) => ({ tileX, tileY, playerIndex })) },
    players: starts.map((_, playerId) => ({ playerId, name: String(playerId), team: playerId, civId: 'aegis_kingdom',
      colorIndex: playerId, isAI: ai && playerId === 0, aiDifficulty: 'grandmaster' })) });
}

it('commits to an observed gold deposit for 90 seconds and diverts to the capital when it comes under threat', () => {
  const sim = arena(true), self = sim.players.get(0)!;
  sim.aiControllers.clear();
  self.resources.gold = 0;
  const mine = sim.spawnEntityAtTile('rich_gold_mine', GAIA_PLAYER_ID, 23, 20, true);
  sim.spawnEntityAtTile('villager', 0, 22, 19, true);
  const guards = Array.from({ length: 6 }, (_, i) => sim.spawnEntityAtTile('spearman', 0, 17, 13 + i, true).id);
  sim.step();
  sim.setAIController(0, new HierarchicalAIController('grandmaster', registry));
  sim.tick = 10;
  sim.step();
  const initial = self.strategicIntent;
  expect(initial).toMatchObject({ goal: 'secure_gold', x: mine.x, y: mine.y, sinceTick: 10 });
  for (const text of [initial?.headline, initial?.rationale, initial?.fallback]) expect(text).toMatch(/[\u3400-\u9fff]/);
  expect(sim.exportReplay().commandLog.flatMap(b => b.commands).some(c =>
    (c.type === 'move' || c.type === 'attack_move') && c.target.x === mine.x && c.target.y === mine.y &&
    c.entityIds.some(id => guards.includes(id)))).toBe(true);
  self.resources.gold = 2500;
  for (const tick of [600, 1200, 1810]) {
    sim.tick = tick;
    sim.step();
    expect(self.strategicIntent).toEqual(initial);
  }
  const home = sim.getPlayerView(0).ownEntities.find(e => registry.getEntity(e.defId).tags.includes('town_center'))!;
  for (let i = 0; i < 4; i++) sim.spawnEntityAtTile('knight', 1, 12 + i % 2, 10 + (i >> 1), true);
  sim.step();
  sim.tick = 1820;
  sim.step();
  expect(self.strategicIntent).toMatchObject({ goal: 'fortify_frontier', x: home.x, y: home.y, sinceTick: 1820 });
});

it('publishes the deputy intent only to its own seat, a reciprocal ally and the observer', () => {
  const sim = arena();
  sim.step([{ type: 'set_player_autopilot', playerId: 0, mode: 'full', difficulty: 'grandmaster', enabled: true }]);
  const intent = sim.players.get(0)!.strategicIntent;
  expect(intent).toBeDefined();
  const set = (from: number, to: number, stance: 'ally' | 'neutral'): SimCommand =>
    ({ type: 'set_diplomacy', playerId: from, targetPlayerId: to, stance });
  sim.step([set(0, 1, 'ally'), set(1, 0, 'ally'), set(2, 0, 'ally'), set(0, 2, 'neutral')]);
  const read = (viewer: number) => sim.getRenderSnapshot(viewer).players.find(p => p.playerId === 0)?.strategicIntent;
  for (const viewer of [0, 1, -1]) expect(read(viewer)).toEqual(intent);
  for (const viewer of [2, 3]) expect(read(viewer)).toBeUndefined();
  sim.getIncrementalRenderSnapshot(1);
  sim.step([set(1, 0, 'neutral')]);
  expect(sim.getIncrementalRenderSnapshot(1).snapshot.players[0]?.strategicIntent).toBeUndefined();
});

it('passes the whole currently visible roster to dossiers, including unchanged units on delta frames', () => {
  const sim = arena();
  const seen = sim.spawnEntityAtTile('spearman', 1, 13, 12, true);
  const distant = sim.spawnEntityAtTile('spearman', 1, 48, 47, true);
  seen.stance = distant.stance = 'no_attack';
  const dossier = (id: number): HeroicDossier => ({ entityId: id, ownerId: 1, kind: 'regiment', title: '边防卫队',
    foundedTick: 0, battles: 1, kills: 1, deeds: [] });
  const spy = vi.spyOn(MatchAnalyticsTracker.prototype, 'getVisibleDossiers').mockImplementation((viewer, visible) =>
    [seen.id, distant.id].filter(id => viewer === -1 || visible.has(id)).map(dossier));
  try {
    sim.step();
    expect(sim.getRenderSnapshot(-1).heroicDossiers).toEqual([dossier(seen.id), dossier(distant.id)]);
    expect(sim.getIncrementalRenderSnapshot(0).snapshot.heroicDossiers).toEqual([dossier(seen.id)]);
    const delta = sim.getIncrementalRenderSnapshot(0);
    expect(delta.full).toBe(false);
    expect(delta.snapshot.entities.some(e => e.id === seen.id)).toBe(false);
    expect(delta.snapshot.heroicDossiers).toEqual([dossier(seen.id)]);
    expect(sim.getRenderSnapshot(2).heroicDossiers).toBeUndefined();
  } finally { spy.mockRestore(); }
});

it('holds mobile reserves off the front and commits the same formation against an exposed battery', () => {
  const sim = arena(), tactics = new TacticalMicro(), memory = new ScoutMemory();
  const foot = Array.from({ length: 12 }, (_, i) => sim.spawnEntityAtTile('spearman', 0, 24 + i % 3, 23 + (i % 4), true));
  const horse = Array.from({ length: 4 }, (_, i) => sim.spawnEntityAtTile('knight', 0, 23, 23 + i, true));
  const enemy = sim.spawnEntityAtTile('militia', 1, 31, 25, true);
  [...foot, ...horse, enemy].forEach(u => { u.stance = 'no_attack'; });
  sim.step();
  function orders() {
    const view = sim.getPlayerView(0), own = view.ownEntities, rules = DIFFICULTIES.grandmaster;
    const fieldIds = new Set([...foot, ...horse].map(u => u.id));
    const frame: AIFrame = { view, own, rules, defs: registry.entities, enemyDefs: registry.entities, buildings: [],
      techs: [], workers: [], army: own.filter(u => fieldIds.has(u.id)), home: own.find(e => e.defId === 'town_center'),
      budget: new OrderBudget(view, rules, []), disabled: new Set(), uniqueUnits: new Set(), uniqueBuildings: new Set(),
      uniqueTechs: new Set(), researched: new Set(), safeLeg: () => true };
    memory.observe(view, registry.entities);
    tactics.defend(frame, memory, []);
    tactics.maneuver(frame, memory, 'raid');
    return frame.budget.commands;
  }
  const staged = orders().find(c => c.type === 'move' && c.formation === 'flank');
  expect(staged?.type).toBe('move');
  if (staged?.type !== 'move') throw Error('reserve staging order missing');
  expect(staged.entityIds.slice().sort((a, b) => a - b)).toEqual(horse.map(u => u.id));
  const front = { x: 25_500, y: 25_000 };
  expect(staged.target.x).toBeLessThan(front.x);
  const offset = Math.hypot(staged.target.x - front.x, staged.target.y - front.y) / MILLI_TILE;
  expect(offset).toBeGreaterThanOrEqual(4.5);
  expect(offset).toBeLessThanOrEqual(7.5);
  // Move the engagement into the centre of the observed line, with artillery on its unguarded outer flank.
  enemy.x = foot[0]!.x + 700; enemy.y = foot[0]!.y;
  const battery = sim.spawnEntityAtTile('mangonel', 1, 29, 29, true);
  battery.stance = 'no_attack';
  sim.step();
  foot[0]!.action = 'attacking';
  foot[0]!.targetEntityId = enemy.id;
  sim.tick += 15;
  const ordersAtContact = orders();
  expect(ordersAtContact.some(c => 'entityIds' in c && staged.entityIds.every(id => c.entityIds.includes(id)) &&
    (c.type === 'attack_target' && c.targetEntityId === battery.id ||
      (c.type === 'attack_move' || c.type === 'move') && c.formation === 'flank' &&
      c.target.x > front.x && (c.target.x - battery.x) ** 2 + (c.target.y - battery.y) ** 2 < 6000 ** 2))).toBe(true);
});

it('adds rear-hit damage when a second friendly unit pins the defender in frontal melee', () => {
  function impact(engaged: boolean) {
    const sim = arena(), shooter = sim.spawnEntityAtTile('archer', 0, 23, 24, true);
    const defender = sim.spawnEntityAtTile('militia', 1, 26, 24, true);
    const front = sim.spawnEntityAtTile('spearman', 0, 27, 24, true);
    for (const unit of [shooter, defender, front]) unit.stance = 'no_attack';
    if (engaged) { defender.action = 'attacking'; defender.targetEntityId = front.id; }
    sim.projectiles.push({ id: 1, kind: 'arrow', ownerId: 0, sourceEntityId: shooter.id, targetEntityId: defender.id,
      x: shooter.x, y: shooter.y, z: 0, startX: shooter.x, startY: shooter.y, startZ: 0,
      targetX: defender.x, targetY: defender.y, targetZ: 0, arcHeightMilli: 0,
      elapsedTicks: 0, totalTicks: 1, splashRadiusMilli: 0, friendlyFire: false,
      damageByClass: { pierce: 25 }, sourceElevation: 0 });
    const before = defender.hp;
    sim.step();
    return before - defender.hp;
  }
  expect(impact(true)).toBeGreaterThan(impact(false));
});

it('honors a wounded unit’s retreat through arrival and accepts the player’s next attack immediately', () => {
  const sim = arena(), soldier = sim.spawnEntityAtTile('spearman', 0, 25, 23, true);
  const enemy = sim.spawnEntityAtTile('militia', 1, 26, 23, true);
  enemy.stance = 'no_attack';
  soldier.hp = Math.trunc(soldier.maxHp / 4);
  const attack: SimCommand = { type: 'attack_target', playerId: 0, entityIds: [soldier.id], targetEntityId: enemy.id };
  sim.step([attack]);
  expect(soldier.targetEntityId).toBe(enemy.id);
  const start = soldier.x;
  sim.step([{ type: 'move', playerId: 0, entityIds: [soldier.id], target: { x: start - 1800, y: soldier.y } }]);
  while (soldier.action === 'moving' && sim.tick < 100) sim.step();
  expect(soldier.x).toBeLessThan(start - 1000);
  expect(soldier.action).toBe('idle');
  for (let i = 0; i < 5; i++) sim.step();
  expect(soldier.targetEntityId).toBeUndefined();
  sim.step([attack]);
  expect(soldier.targetEntityId).toBe(enemy.id);
});

it('reproduces AI orders, checkpoints and final state with independent planning and AI-off command replay', () => {
  const first = arena(true), second = arena(true);
  first.runUntilVictory(220);
  second.runUntilVictory(220);
  const recorded = first.exportReplay();
  expect(recorded.checksums.length).toBeGreaterThan(1);
  expect(second.exportReplay().commandLog).toEqual(recorded.commandLog);
  const playback = arena(true);
  playback.aiControllers.clear();
  const orders = new Map(recorded.commandLog.map(bundle => [bundle.tick, bundle.commands]));
  while (playback.tick < first.tick) playback.step(orders.get(playback.tick));
  for (const sim of [second, playback]) {
    expect(sim.exportReplay().checksums).toEqual(recorded.checksums);
    expect(sim.computeStateHash()).toBe(first.computeStateHash());
  }
});
