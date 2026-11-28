import { describe, expect, it } from 'vitest';
import { FogState, GAIA_PLAYER_ID, type DiplomaticStance, type SimCommand, type VictoryMode } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimInitConfig } from '../src/index.js';
import { EngineState } from '../src/engine/engine-state.js';
import { stepVictorySystem } from '../src/systems/victory.js';

const base = new ContentRegistry([BASE_CONTENT_PACK]);
function config(teams = [0, 1], victoryMode: VictoryMode = 'standard'): SimInitConfig {
  const size = 40;
  return {
    seed: 23, victoryMode,
    map: {
      formatVersion: 1, id: 'diplomacy', name: 'Diplomacy', templateId: 'open_plains', seed: 23,
      width: size, height: size, elevation: Array(size * size).fill(1), terrain: Array(size * size).fill('grass'),
      playerStarts: ([[5, 5], [33, 33], [5, 33]] as const).slice(0, teams.length).map(([x, y], i) =>
        ({ playerIndex: i, tileX: x, tileY: y })), placements: [], triggers: [],
    },
    players: teams.map((team, i) => ({
      playerId: i, name: String(i), team, colorIndex: i, isAI: false, civId: 'aegis_kingdom',
    })),
  };
}

function stance(playerId: number, targetPlayerId: number, stance: DiplomaticStance): SimCommand {
  return { type: 'set_diplomacy', playerId, targetPlayerId, stance };
}

describe('diplomacy and victory', () => {
  it.each([0, 130])('breaks equal-distance targeting ties with %i extra enemies', extra => {
    const sim = new SimEngine(base, config([0, 1, 2]));
    const attacker = sim.spawnEntityAtTile('militia', 0, 20, 20, true);
    // Both factions already have units on the map. The first faction scanned
    // holds the higher-ID target, and the lower-ID target must replace it.
    const lower = sim.spawnEntityAtTile('militia', 2, 19, 20, true);
    const higher = sim.spawnEntityAtTile('militia', 1, 21, 20, true);
    lower.stance = higher.stance = 'no_attack';
    for (let i = 0; i < extra; i++) {
      sim.spawnEntityAtTile('militia', 1, 2 + i % 13, 2 + Math.floor(i / 13), true).stance = 'no_attack';
    }
    sim.step();
    expect(attacker.targetEntityId).toBe(lower.id);
  });

  it('stops automatic attacks on neutrals, permits a forced attack and protects allies', () => {
    const sim = new SimEngine(base, config());
    const attacker = sim.spawnEntityAtTile('militia', 0, 18, 13, true);
    const target = sim.spawnEntityAtTile('militia', 1, 19, 13, true);
    target.x = attacker.x + 650;
    target.stance = 'no_attack';
    const attack: SimCommand = { type: 'attack_target', playerId: 0, entityIds: [attacker.id], targetEntityId: target.id };
    sim.step();
    const wounded = target.hp;
    expect(wounded).toBeLessThan(target.maxHp);
    attacker.attackCooldownTicks = 0;
    sim.step([stance(0, 1, 'neutral')]);
    expect(attacker.targetEntityId).toBeUndefined();
    expect(target.hp).toBe(wounded);
    sim.step([attack]);
    expect(target.hp).toBeLessThan(wounded);
    const afterForced = target.hp;
    attacker.attackCooldownTicks = 0;
    sim.step([stance(0, 1, 'ally'), attack]);
    expect(target.hp).toBe(afterForced);
    sim.step([stance(0, 1, 'enemy')]);
    expect(target.hp).toBeLessThan(afterForced);
  });

  it('shares live vision bilaterally and withdraws it on a split without leaking a third ally', () => {
    const sim = new SimEngine(base, config([0, 1, 2]));
    const cell = (x: number, y: number) => sim.getRenderSnapshot(0).fogGrid[y * sim.map.width + x];
    sim.step([stance(0, 1, 'ally'), stance(1, 2, 'ally'), stance(2, 1, 'ally')]);
    expect(cell(33, 33)).not.toBe(FogState.VISIBLE);
    sim.step([stance(1, 0, 'ally')]);
    expect(cell(33, 33)).toBe(FogState.VISIBLE);
    expect(cell(5, 33)).not.toBe(FogState.VISIBLE);
    sim.step([stance(0, 1, 'neutral')]);
    expect(cell(33, 33)).not.toBe(FogState.VISIBLE);
    expect(sim.getRenderSnapshot(0).players[0]!.diplomacy).toMatchObject({ 0: 'ally', 1: 'neutral', 2: 'enemy' });
    const locked = new SimEngine(base, { ...config(), diplomacyLocked: true });
    locked.step([stance(0, 1, 'ally')]);
    expect(locked.getRenderSnapshot(0).players[0]!.diplomacy?.[1]).toBe('enemy');
  });

  it('settles tribute after tax, emits flares, and replays every command hash', () => {
    const setup = () => new SimEngine(base, config([0, 0, 2]));
    const sim = setup();
    const gold = (id: number) => sim.players.get(id)!.resources.gold;
    const balances = [gold(0), gold(1), gold(2)];
    const tribute = (to: number, amount = 31): SimCommand =>
      ({ type: 'tribute', playerId: 0, targetPlayerId: to, resource: 'gold', amount });
    const hashes: number[] = [];
    sim.step([tribute(1), { type: 'map_flare', playerId: 0, target: { x: 5300, y: 6100 } }, stance(0, 2, 'neutral')]);
    hashes.push(sim.computeStateHash());
    expect(gold(0)).toBe(balances[0]! - 31);
    expect(gold(1)).toBe(balances[1]! + 21);
    expect(sim.getRenderSnapshot(0).events).toEqual(expect.arrayContaining([
      expect.objectContaining({ type: 'tribute_sent', fromPlayerId: 0, toPlayerId: 1, resource: 'gold', amount: 31, netAmount: 21 }),
      expect.objectContaining({ type: 'map_flare', playerId: 0, x: 5300, y: 6100 }),
      expect.objectContaining({ type: 'diplomacy_changed', playerId: 0, targetPlayerId: 2, stance: 'neutral' }),
    ]));
    expect(sim.getRenderSnapshot(2).events.some(e => e.type === 'map_flare')).toBe(false);
    expect(sim.getRenderSnapshot(1).events.filter(e => e.type === 'map_flare')).toHaveLength(1);
    expect(sim.getRenderSnapshot(1).events.some(e => e.type === 'map_flare')).toBe(false);
    sim.step([{ type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId: 'market', tileX: 12, tileY: 8 },
      tribute(2), tribute(2, 5000)]);
    hashes.push(sim.computeStateHash());
    expect(gold(0)).toBe(balances[0]! - 62);
    expect(gold(2)).toBe(balances[2]! + 24);
    const replay = setup();
    for (const { tick, commands } of sim.exportReplay().commandLog) {
      replay.step(commands);
      expect(replay.computeStateHash()).toBe(hashes[tick]);
    }
    expect(replay.exportReplay().checksums).toEqual(sim.exportReplay().checksums);
  });

  it('starts a completed wonder once, counts down to victory, and cancels a destroyed wonder', () => {
    const init = config();
    const sim = new SimEngine(base, init);
    const wonder = sim.spawnEntityAtTile('wonder', 0, 16, 10, false);
    sim.step();
    expect(sim.getRenderSnapshot(0).victoryCountdown).toBeUndefined();
    wonder.isComplete = true;
    sim.step();
    const started = sim.getRenderSnapshot(0);
    expect(started.victoryCountdown).toMatchObject({ kind: 'wonder', ownerPlayerId: 0, remainingTicks: 6000, totalTicks: 6000 });
    expect(started.events.filter(e => e.type === 'victory_countdown_started')).toHaveLength(1);
    sim.step();
    const next = sim.getRenderSnapshot(0);
    expect(next.victoryCountdown?.remainingTicks).toBe(5999);
    expect(next.events.some(e => e.type === 'victory_countdown_started')).toBe(false);

    sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [wonder.id] }]);
    expect(sim.getRenderSnapshot(0).victoryCountdown).toBeUndefined();

    // Isolate the final tick without simulating a five-minute match.
    sim.spawnEntityAtTile('wonder', 0, 16, 10, true);
    const state = new EngineState(sim.nav, base, init);
    stepVictorySystem(sim, state);
    state.victoryCountdown!.remainingTicks = 1;
    stepVictorySystem(sim, state);
    expect(state.pendingEvents).toContainEqual(expect.objectContaining({ type: 'game_over', reason: 'wonder', winnerTeam: 0 }));
    expect(sim.players.get(1)!.defeated).toBe(true);
  });

  it('requires every relic to be deposited and cancels the timer when the monastery falls', () => {
    const sim = new SimEngine(base, config());
    const home = sim.spawnEntityAtTile('monastery', 0, 13, 13, true);
    const monk = sim.spawnEntityAtTile('monk', 0, 12, 14, true);
    const relics = [0, 1].map(() => sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 12, 14, true));
    for (const [i, relic] of relics.entries()) {
      sim.step([{ type: 'gather', playerId: 0, entityIds: [monk.id], resourceEntityId: relic.id }]);
      expect(relic.garrisonedInId).toBe(home.id);
      const snap = sim.getRenderSnapshot(0);
      if (i === 0) expect(snap.victoryCountdown).toBeUndefined();
      else {
        expect(snap.victoryCountdown).toMatchObject({ kind: 'relics', totalTicks: 4000, ownerPlayerId: 0 });
        expect(snap.events).toContainEqual(expect.objectContaining({ type: 'victory_countdown_started', kind: 'relics' }));
      }
    }
    sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [home.id] }]);
    expect(sim.getRenderSnapshot(0).victoryCountdown).toBeUndefined();
  });

  it('ends conquest on loss of the last force and regicide on loss of the king alone', () => {
    const sim = new SimEngine(base, config([0, 1], 'conquest'));
    const defenders = [...sim.entities.values()].filter(e => e.ownerId === 1);
    const tc = defenders.find(e => e.defId === 'town_center')!;
    const kill = (ids: number[]): SimCommand => ({ type: 'debug_kill_entities', playerId: 0, entityIds: ids });
    sim.step([kill(defenders.filter(e => e !== tc).map(e => e.id))]);
    expect(sim.players.get(1)!.defeated).toBe(false);
    sim.step([kill([tc.id])]);
    expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'game_over', reason: 'conquest', winnerTeam: 0 }));

    const king = { ...base.getEntity('monk'), id: 'king', tags: ['unit', 'king'] };
    const royalPack = base.entities.has('king') ? base : new ContentRegistry([
      { ...BASE_CONTENT_PACK, entities: [...BASE_CONTENT_PACK.entities, king] },
    ]);
    const royal = new SimEngine(royalPack, config([0, 1], 'regicide'));
    const kings = [...royal.entities.values()].filter(e => e.defId === 'king');
    expect(kings.map(e => e.ownerId).sort()).toEqual([0, 1]);
    royal.step([kill([kings.find(e => e.ownerId === 1)!.id])]);
    expect(royal.players.get(1)!.defeated).toBe(true);
    expect(royal.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'game_over', reason: 'regicide', winnerTeam: 0 }));
    royal.step();
    expect(royal.getRenderSnapshot(0).events.some(e => e.type === 'game_over')).toBe(false);
    expect(royal.officialResult).toEqual({ type: 'game_over', reason: 'regicide', winnerTeam: 0, tick: 0 });
  });

  it('does not report an official draw when both players lose their last force on the same tick', () => {
    const sim = new SimEngine(base, config([0, 1], 'conquest'));
    const entityIds = [...sim.entities.values()].filter(e => e.ownerId === 0 || e.ownerId === 1).map(e => e.id);
    sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds }]);
    expect([...sim.players.values()].every(p => p.defeated)).toBe(true);
    expect(sim.getRenderSnapshot(0).events.some(e => e.type === 'game_over')).toBe(false);
    expect(sim.officialResult).toBeUndefined();
  });
});
