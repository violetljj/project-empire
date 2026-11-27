import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type MapEntityPlacement, type PlayerView, type SimCommand,
  type Vec2i, type VictoryCountdown, type VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES } from '../src/ai/ai-context.js';
import { countdownMode } from '../src/ai/countdown-crisis.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = () => new HierarchicalAIController('grandmaster', registry);
const cadence = DIFFICULTIES.grandmaster.cadence;
const civs = [...registry.civilizations.keys()];
const at = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });

function field(extra: MapEntityPlacement[], teams = [0, 1]) {
  const width = 64;
  const placements = [at('town_center', 0, 7, 7), at('town_center', 1, 49, 20), ...extra];
  const players = teams.map((team, id) => ({ playerId: id, team, colorIndex: id, civId: civs[id]!, name: String(id), isAI: false }));
  const sim = new SimEngine(registry, { players, seed: 102,
    map: { formatVersion: 1, id: 'crisis', name: 'Crisis', seed: 102, templateId: 'open_plains', width, height: width,
      elevation: Array(width * width).fill(1), terrain: Array(width * width).fill('grass'), playerStarts: [], triggers: [], placements } });
  const p = sim.players.get(0)!;
  p.age = 'castle';
  p.resources = { food: 0, wood: 0, gold: 0, stone: 0 };
  return sim;
}

function clock(kind: VictoryCountdown['kind'], remainingTicks: number, ownerPlayerId = 1, ownerTeam = ownerPlayerId): VictoryCountdown {
  return { kind, ownerPlayerId, ownerTeam, remainingTicks, totalTicks: kind === 'wonder' ? 6000 : kind === 'relics' ? 4000 : 4800 };
}

function directed(orders: readonly SimCommand[], objective: VisibleEntityView, radius = 5500) {
  return new Set(orders.flatMap(cmd => {
    if (cmd.type === 'attack_target' && cmd.targetEntityId === objective.id) return cmd.entityIds;
    if ((cmd.type === 'move' || cmd.type === 'attack_move') && near(cmd.target, objective, radius)) return cmd.entityIds;
    return [];
  }));
}

function near(a: Vec2i, b: Vec2i, radius: number): boolean {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2 <= radius ** 2;
}

it('uses inclusive warning, assault and allied hold thresholds and clears the mode as soon as the clock ends', () => {
  const base = field([]).getPlayerView(0);
  const mode = (remaining: number, id = 1, team = id) => countdownMode({ ...base, victoryCountdown: clock('wonder', remaining, id, team) });
  expect([3601, 3600, 1501, 1500, 1].map(t => mode(t))).toEqual([undefined, 'prepare', 'prepare', 'assault', 'assault']);
  for (const owner of [0, 2]) {
    expect([3001, 3000, 1].map(t => mode(t, owner, 0))).toEqual([undefined, 'hold', 'hold']);
  }
  for (const [remaining, ownerTeam] of [[3602, 1], [1502, 1], [3002, 0]] as const) {
    const ai = brain();
    ai.decide({ ...base, victoryCountdown: clock('wonder', remaining, 1, ownerTeam) });
    expect(ai.shouldDecide(1)).toBe(false);
    expect(ai.shouldDecide(2)).toBe(true);
  }
  expect(countdownMode(base)).toBeUndefined();
});

it('funds siege capacity in the warning period and skips relief that cannot arrive before expiration', () => {
  const sim = field([at('house', 0, 14, 15), at('villager', 0, 11, 13), at('villager', 0, 12, 13),
    at('wonder', 1, 43, 30), at('scout_cavalry', 0, 40, 28)]);
  const p = sim.players.get(0)!;
  p.resources = { food: 1000, wood: 1300, gold: 1000, stone: 650 };
  const warning = (): PlayerView => ({ ...sim.getPlayerView(0), tick: 0, victoryCountdown: clock('wonder', 3600) });
  const orders = brain().decide(warning());
  const buildings = orders.flatMap(c => c.type === 'build' ? [registry.getEntity(c.buildingDefId)] : []);
  const workshop = buildings.find(d => d.production?.trainableIds.some(id => registry.getEntity(id).tags.includes('siege')));
  expect(workshop).toBeDefined();
  expect(buildings.some(d => d.production?.canAdvanceAge || d.tags.includes('wonder'))).toBe(false);
  sim.spawnEntityAtTile(workshop!.id, 0, 16, 8, true);
  const ready = brain().decide(warning());
  expect(ready.some(c => c.type === 'train' && registry.getEntity(c.unitDefId).tags.includes('siege'))).toBe(true);
  const late = brain().decide({ ...warning(), victoryCountdown: clock('wonder', 20) });
  expect(late.some(c => c.type === 'train' || c.type === 'advance_age')).toBe(false);
});

it('recaptures a site with 45 seconds left, commits every reserve and reproduces the intervention on replay', () => {
  const make = () => {
    const sim = field([at('sacred_site', GAIA_PLAYER_ID, 28, 13), at('sacred_site', GAIA_PLAYER_ID, 52, 46),
      at('knight', 0, 13, 11), at('scout_cavalry', 0, 8, 16), at('militia', 0, 17, 11),
      at('archer', 0, 15, 14), at('monk', 0, 14, 12), at('villager', 0, 7, 12)]);
    for (const site of sim.entities.values()) if (site.defId === 'sacred_site') site.sacredOwnerId = 1;
    sim.step();
    // Fast-forward only the authoritative countdown in this fixture. Both AI and replay see the normal engine state.
    sim['state'].victoryCountdown!.remainingTicks = 900;
    sim.players.get(0)!.prestige = 100;
    return sim;
  };
  const live = make(), independent = make(), replay = make();
  const view = live.getPlayerView(0);
  expect(view.victoryCountdown).toMatchObject({ kind: 'sacred_sites', remainingTicks: 900, ownerTeam: 1 });
  const site = view.visibleObjectives![0]!;
  const troops = view.ownEntities.filter(e => {
    const tags = registry.getEntity(e.defId).tags;
    return tags.includes('military') || tags.includes('monk');
  });
  expect(troops).toHaveLength(5);
  for (const sim of [live, independent]) sim.setAIController(0, brain());
  while (live.tick < 900 && live.entities.get(site.id)!.sacredOwnerId === 1) {
    live.step();
    independent.step();
  }
  expect(live.entities.get(site.id)!.sacredOwnerId).toBe(0);
  expect(live.getPlayerView(0).victoryCountdown).toBeUndefined();
  const log = live.exportReplay().commandLog;
  const opening = log.filter(f => f.tick <= 2 * cadence).flatMap(f => f.commands);
  const mobilized = directed(opening, site);
  expect(troops.filter(unit => !mobilized.has(unit.id)).map(e => e.defId)).toEqual([]);
  expect(opening.some(c => c.type === 'attack_target' && c.targetEntityId === site.id)).toBe(false);
  const decree = opening.find(c => c.type === 'enact_edict');
  expect(decree).toBeDefined();
  const edict = registry.edicts.get(decree!.edictId)!;
  expect(edict.spawnUnitsAtTc.length || edict.effects.unitSpeedPct || edict.effects.attackCooldownPct).toBeGreaterThan(0);
  expect(log.flatMap(f => f.commands).some(c => c.type === 'use_ability' &&
    registry.abilities.get(c.abilityId)!.effects.speedPct > 0)).toBe(true);
  expect(independent.exportReplay().commandLog).toEqual(log);
  let cursor = 0;
  while (replay.tick < live.tick) {
    const frame = log[cursor];
    if (frame?.tick === replay.tick) { replay.step(frame.commands); cursor++; }
    else replay.step();
  }
  expect([independent.computeStateHash(), replay.computeStateHash()]).toEqual([live.computeStateHash(), live.computeStateHash()]);
});

it.each([['wonder', 'wonder'], ['relics', 'monastery']] as const)(
  'mobilizes siege against a %s clock, admits reinforcements and never locks a hidden building', (kind, building) => {
  const sim = field([at(building, 1, 47, 44), at('trebuchet', 0, 12, 13), at('militia', 0, 13, 13),
    at('scout_cavalry', 0, 44, 20), at('villager', 0, 9, 12)]);
  const hidden = [...sim.entities.values()].find(e => e.defId === building)!;
  if (kind === 'relics') {
    const relic = sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 47, 48, true);
    relic.garrisonedInId = hidden.id;
    hidden.garrisonedIds.push(relic.id);
    hidden.relicCount = 1;
  }
  sim.step();
  expect(sim.getPlayerView(0).victoryCountdown?.kind).toBe(kind);
  const ai = brain();
  const makeView = (tick: number): PlayerView => ({ ...sim.getPlayerView(0), tick, victoryCountdown: clock(kind, 1450 - tick) });
  const first = makeView(0), castle = first.visibleEnemies.find(e => e.defId === 'town_center')!;
  expect(first.visibleEnemies.some(e => e.id === hidden.id)).toBe(false);
  const gun = first.ownEntities.find(e => e.defId === 'trebuchet')!;
  const blind = [...ai.decide(first), ...ai.decide(makeView(cadence))];
  expect(blind.some(c => c.type === 'attack_target' && c.targetEntityId === hidden.id)).toBe(false);
  expect(blind.some(c => (c.type === 'move' || c.type === 'attack_move') && near(c.target, hidden, 3000))).toBe(false);
  expect(directed(blind, castle).has(gun.id)).toBe(true);
  sim.spawnEntityAtTile('scout_cavalry', 0, 44, 42, true);
  const reserve = sim.spawnEntityAtTile('militia', 0, 6, 15, true);
  sim.step(); sim.step();
  const seen = makeView(2 * cadence);
  const wonder = seen.visibleEnemies.find(e => e.id === hidden.id)!;
  expect(wonder).toBeDefined();
  const attack = [...ai.decide(seen), ...ai.decide(makeView(3 * cadence))];
  const units = directed(attack, wonder);
  expect([gun.id, reserve.id].filter(id => !units.has(id))).toEqual([]);
  const lost = { ...makeView(4 * cadence), visibleEnemies: [],
    ownEntities: seen.ownEntities.filter(e => !near(e, wonder, 15_000)) };
  const search = ai.decide(lost);
  expect(search.some(c => c.type === 'attack_target' && c.targetEntityId === wonder.id)).toBe(false);
  expect(directed(search, wonder).has(gun.id)).toBe(true);
  const clear = ai.decide({ ...lost, tick: 5 * cadence, victoryCountdown: undefined });
  expect(clear.some(c => c.type === 'attack_target' && c.targetEntityId === wonder.id)).toBe(false);
});

it('brings the army back to its own wonder and repairs the damaged defense', () => {
  const sim = field([at('wonder', 0, 17, 23), at('watch_tower', 0, 24, 24), at('villager', 0, 25, 27),
    at('knight', 0, 35, 13), at('archer', 0, 36, 14), at('militia', 0, 35, 15)]);
  const tower = [...sim.entities.values()].find(e => e.defId === 'watch_tower')!;
  tower.hp = Math.floor(tower.maxHp / 2);
  const startHp = tower.hp;
  sim.players.get(0)!.resources = { wood: 100, stone: 200, food: 0, gold: 0 };
  sim.step();
  sim['state'].victoryCountdown!.remainingTicks = 1500;
  const view = sim.getPlayerView(0);
  const wonder = view.ownEntities.find(e => e.defId === 'wonder')!;
  const defenders = view.ownEntities.filter(e => registry.getEntity(e.defId).tags.includes('military'));
  expect(defenders).toHaveLength(3);
  sim.setAIController(0, brain());
  while (sim.tick < 2 * cadence + 1) sim.step();
  const orders = sim.exportReplay().commandLog.flatMap(f => f.commands);
  expect(defenders.filter(e => !directed(orders, wonder, 6500).has(e.id)).map(e => e.defId)).toEqual([]);
  expect(orders.some(c => c.type === 'repair' && c.targetEntityId === tower.id)).toBe(true);
  while (sim.tick < 150 && tower.hp <= startHp) sim.step();
  expect(tower.hp).toBeGreaterThan(startHp);
  const raider = sim.spawnEntityAtTile('knight', 1, 22, 21, true);
  while (sim.tick < 650 && raider.hp > 0) sim.step();
  const counter = sim.exportReplay().commandLog.flatMap(f => f.commands);
  expect(counter.some(c => c.type === 'attack_target' && c.targetEntityId === raider.id &&
    defenders.some(e => c.entityIds.includes(e.id)))).toBe(true);
  expect(raider.hp).toBeLessThanOrEqual(0);
  expect(sim.getPlayerView(0).victoryCountdown?.ownerPlayerId).toBe(0);
});

it('guards a teammate’s published sacred site, switches defended objectives, and releases fresh troops when the clock clears', () => {
  const sim = field([at('town_center', 2, 39, 45), at('militia', 0, 9, 14), at('knight', 0, 11, 14),
    at('villager', 0, 7, 12), at('sacred_site', GAIA_PLAYER_ID, 34, 15), at('sacred_site', GAIA_PLAYER_ID, 18, 49)], [0, 1, 0]);
  for (const site of sim.entities.values()) if (site.defId === 'sacred_site') site.sacredOwnerId = 2;
  sim.step();
  const state = sim.getPlayerView(0), ai = brain(), sites = state.visibleObjectives!;
  expect(state.victoryCountdown).toMatchObject({ ownerPlayerId: 2, ownerTeam: 0 });
  const guard = (tick: number, points: VisibleEntityView[]) => ai.decide({ ...state, tick,
    victoryCountdown: clock('sacred_sites', 800, 2, 0), visibleObjectives: points });
  const knight = state.ownEntities.find(e => e.defId === 'knight')!;
  expect(directed(guard(0, [...sites]), sites[0]!, 6500).has(knight.id)).toBe(true);
  const contested = { ...sites[1]!, sacredCaptureProgress: 0.7 };
  expect(directed(guard(cadence, [sites[0]!, contested]), contested, 6500).has(knight.id)).toBe(true);
  const reinforcement = sim.spawnEntityAtTile('militia', 0, 10, 12, true);
  const clear = ai.decide({ ...sim.getPlayerView(0), tick: 2 * cadence, victoryCountdown: undefined });
  expect(directed(clear, sites[1]!, 6500).has(reinforcement.id)).toBe(false);
});
