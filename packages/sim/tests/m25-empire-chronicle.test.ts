import { GAIA_PLAYER_ID, MatchAnalyticsSchema, SIM_TPS, type DiplomaticStance, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it } from 'vitest';
import { SimEngine, type SimInitConfig } from '../src/index.js';
import { MatchAnalyticsTracker } from '../src/engine/match-analytics.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 44;

function match(retainHistory = true) {
  const starts = [[6, 6], [37, 37], [6, 37]] as const;
  const config: SimInitConfig = {
    seed: 25, retainHistory, revealMode: 'visible',
    map: {
      formatVersion: 1, id: 'chronicle', name: 'Chronicle', templateId: 'open_plains', seed: 25,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: starts.map(([tileX, tileY], playerIndex) => ({ playerIndex, tileX, tileY })),
      placements: [], triggers: [],
    },
    players: starts.map((_, playerId) => ({
      playerId, civId: 'aegis_kingdom', name: `P${playerId}`, team: playerId, colorIndex: playerId, isAI: false,
    })),
  };
  return new SimEngine(registry, config);
}

const stance = (playerId: number, targetPlayerId: number, choice: DiplomaticStance): SimCommand =>
  ({ type: 'set_diplomacy', playerId, targetPlayerId, stance: choice });
const entries = (sim: SimEngine) => sim.getMatchAnalytics().chronicle ?? [];

describe('M25 empire chronicle', () => {
  it('records same-tick betrayal, merges tribute, and leaves state hashes and live events unchanged', () => {
    const observed = match(), unobserved = match(false);
    for (const sim of [observed, unobserved]) {
      sim.spawnEntityAtTile('market', 0, 12, 9, true);
      sim.spawnEntityAtTile('wonder', 0, 15, 14, true);
    }
    const tribute: SimCommand = { type: 'tribute', playerId: 0, targetPlayerId: 1, resource: 'gold', amount: 40 };
    const turns: SimCommand[][] = [
      [stance(0, 1, 'ally'), stance(1, 0, 'ally'), stance(0, 1, 'enemy'), tribute, tribute],
      [{ type: 'debug_set_age', playerId: 0, age: 'feudal' }, stance(0, 1, 'neutral')],
      [tribute, stance(1, 0, 'neutral'), stance(2, 0, 'ally')],
      [{ type: 'debug_kill_entities', playerId: 0,
        entityIds: [...observed.entities.values()].filter(entity => entity.ownerId === 1).map(entity => entity.id) }],
    ];
    for (const commands of turns) {
      observed.step(commands);
      unobserved.step(commands);
      expect(observed.computeStateHash()).toBe(unobserved.computeStateHash());
    }
    expect(unobserved.getMatchAnalytics().chronicle).toBeUndefined();
    const chronicle = entries(observed);
    expect(chronicle.filter(entry => entry.kind === 'diplomacy').map(entry => entry.title))
      .toEqual(['缔结同盟', '背盟宣战', '停战宣告', '达成停战', '结盟提议']);
    expect(chronicle.filter(entry => entry.kind === 'tribute')).toEqual([
      expect.objectContaining({ playerIds: [0, 1], detail: expect.stringContaining('实收 96 黄金') }),
    ]);
    expect(chronicle).toEqual(expect.arrayContaining([
      expect.objectContaining({ kind: 'age', title: '晋升封建时代', playerIds: [0] }),
      expect.objectContaining({ kind: 'wonder', title: '帝国奇观倒计时', playerIds: [0] }),
      expect.objectContaining({ kind: 'defeat', playerIds: [1] }),
    ]));
    expect(MatchAnalyticsSchema.parse(observed.getMatchAnalytics()).chronicle).toEqual(chronicle);
    const live = observed.drainRenderEvents(-1);
    expect(live.filter(event => event.type === 'tribute_sent')).toHaveLength(3);
    expect(entries(observed)).toEqual(chronicle);
    chronicle[0]!.title = 'caller mutation';
    expect(entries(observed)[0]!.title).not.toBe('caller mutation');
  });

  it('clusters bilateral losses on one front and keeps separate fronts and expired encounters apart', () => {
    const sim = match();
    const tracker = new MatchAnalyticsTracker(sim.players);
    const unit = sim.spawnEntityAtTile('militia', 1, 14, 12, true);
    const def = sim.getDefForEntity(unit);
    const kill = (owner: number, x = 14_500) => {
      unit.ownerId = owner;
      unit.x = x;
      tracker.observeKill(sim, sim.players.get(1 - owner)!, unit, def, true);
      sim.tick += 10;
    };
    for (let i = 0; i < 5; i++) kill(i % 2);
    kill(1, 30_500);
    expect(tracker.report(sim).chronicle).toEqual([]);
    kill(1, 15_500);
    kill(0);
    expect(tracker.report(sim).chronicle).toEqual([
      expect.objectContaining({ tick: 0, kind: 'battle', title: '关键战役', playerIds: [0, 1],
        detail: expect.stringMatching(/阵亡 4 人.*阵亡 3 人/), x: 14642, y: 12500 }),
    ]);
    sim.tick += 13 * SIM_TPS;
    for (let i = 0; i < 6; i++) kill(i % 2);
    expect(tracker.report(sim).chronicle?.filter(entry => entry.kind === 'battle')).toHaveLength(2);
  });

  it('captures real trade loot before combat clears it and records a fallen stronghold', () => {
    const sim = match();
    const cart = sim.spawnEntityAtTile('trade_cart', 1, 20, 20, true);
    cart.tradeGoldCarried = 80;
    cart.tradeCargoResource = 'stone';
    const fort = sim.spawnEntityAtTile('castle', 1, 23, 19, true);
    const raider = sim.spawnEntityAtTile('militia', 0, 19, 20, true);
    const siege = sim.spawnEntityAtTile('militia', 0, 22, 20, true);
    raider.x = cart.x - 500;
    siege.x = 22_800;
    cart.hp = fort.hp = 1;
    const initialStone = sim.players.get(0)!.resources.stone;
    sim.step([
      { type: 'attack_target', playerId: 0, entityIds: [raider.id], targetEntityId: cart.id },
      { type: 'attack_target', playerId: 0, entityIds: [siege.id], targetEntityId: fort.id },
    ]);
    expect(sim.players.get(0)!.resources.stone - initialStone).toBe(30);
    expect(entries(sim)).toEqual(expect.arrayContaining([
      expect.objectContaining({ kind: 'raid', playerIds: [0, 1], detail: expect.stringContaining('30 石料'), x: cart.x, y: cart.y }),
      expect.objectContaining({ kind: 'landmark', playerIds: [0, 1], title: expect.stringContaining('陷落') }),
    ]));
  });

  it('keeps at most 60 entries and preserves pivotal records during later diplomacy churn', () => {
    const sim = match();
    const tracker = new MatchAnalyticsTracker(sim.players);
    tracker.observeTick(sim, [
      { type: 'victory_countdown_started', tick: 0, ownerPlayerId: 0, kind: 'relics', totalTicks: 4000 },
      { type: 'victory_countdown_started', tick: 0, ownerPlayerId: 1, kind: 'sacred_sites', totalTicks: 4000 },
      { type: 'season_changed', tick: 0, season: 'winter', waterFrozen: false },
      { type: 'edict_enacted', tick: 0, playerId: 1, edictId: 'test', label: '王庭诏令', x: 1000, y: 2000 },
    ]);
    expect(tracker.report(sim).chronicle?.map(entry => entry.title))
      .toEqual(['全圣物倒计时', '圣地控制倒计时', '严冬降临', '王庭诏令']);
    sim.tick++;
    for (let i = 0; i < 140; i++, sim.tick++) {
      tracker.observeTick(sim, [{ type: 'diplomacy_changed', tick: sim.tick, playerId: 0, targetPlayerId: 1,
        stance: i === 0 ? 'ally' : i % 2 ? 'enemy' : 'neutral' }]);
    }
    const chronicle = tracker.report(sim).chronicle!;
    expect(chronicle).toHaveLength(60);
    expect(chronicle.map(entry => entry.tick)).toEqual(chronicle.map(entry => entry.tick).sort((a, b) => a - b));
    expect(chronicle.map(entry => entry.title)).toEqual(expect.arrayContaining(['全圣物倒计时', '圣地控制倒计时', '背盟宣战']));
  });
});
