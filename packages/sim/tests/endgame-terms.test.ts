import { describe, expect, it } from 'vitest';
import { FogState, type DiplomaticStance, type SimCommand, type TermsKind } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimInitConfig } from '../src/index.js';
import { EngineState } from '../src/engine/engine-state.js';
import { stepVictorySystem } from '../src/systems/victory.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function match(seats = 3, options: Partial<SimInitConfig> = {}) {
  const size = 44;
  const init: SimInitConfig = {
    seed: 9, victoryMode: 'conquest',
    map: { formatVersion: 1, id: 'terms', name: 'Terms', templateId: 'open_plains', seed: 9,
      width: size, height: size, elevation: Array(size * size).fill(1), terrain: Array(size * size).fill('grass'),
      placements: [], triggers: [], playerStarts: [[6, 6], [36, 36], [6, 36], [36, 6]].slice(0, seats)
        .map(([x, y], i) => ({ playerIndex: i, tileX: x!, tileY: y! })) },
    players: Array.from({ length: seats }, (_, i) =>
      ({ playerId: i, name: String(i), team: i, colorIndex: i, civId: 'aegis_kingdom', isAI: false })),
    ...options,
  };
  return { sim: new SimEngine(registry, init), init };
}
function propose(kind: TermsKind, playerId = 0, targetPlayerId = 1, subjectId = playerId): SimCommand {
  return { type: 'propose_terms', playerId, targetPlayerId, kind, subjectId };
}
const respond = (playerId = 1, offerId = 1, accept = true): SimCommand => ({ type: 'respond_terms', playerId, offerId, accept });
const stance = (playerId: number, targetPlayerId: number, stance: DiplomaticStance): SimCommand =>
  ({ type: 'set_diplomacy', playerId, targetPlayerId, stance });
const relation = (sim: SimEngine, a: number, b: number) => sim.players.get(a)!.diplomacy!.get(b);

describe('endgame settlements', () => {
  it.each(['peace', 'vassalage', 'surrender'] as const)('only the recipient may reject %s and each card resolves once', kind => {
    const { sim } = match();
    const gold = sim.players.get(0)!.resources.gold;
    sim.step([propose(kind), propose(kind), propose(kind, 0, 1, 2), respond(2)]);
    const snap = sim.getRenderSnapshot(1);
    expect(snap.players.find(p => p.playerId === 1)?.incomingOffers).toMatchObject([{ id: 1, kind, subjectId: 0, expiresTick: 600 }]);
    expect(sim.getRenderSnapshot(2).players.find(p => p.playerId === 1)?.incomingOffers).toBeUndefined();
    sim.step([respond(1, 1, false), respond()]);
    expect(sim.getRenderSnapshot(1).events.filter(e => e.type === 'terms_resolved')).toMatchObject([{ offerId: 1, accepted: false }]);
    expect(sim.players.get(0)).toMatchObject({ defeated: false, resources: { gold } });
    expect(sim.players.get(0)?.overlordId).toBeUndefined();
    expect(relation(sim, 0, 1)).toBe('enemy');
  });

  it('expires exactly at tick 600 and a late answer cannot resuscitate the card', () => {
    const { sim } = match();
    sim.step([propose('surrender')]);
    sim.tick = 598;
    sim.step();
    expect(sim.getRenderSnapshot(1).players[1]!.incomingOffers).toHaveLength(1);
    sim.step();
    const snap = sim.getRenderSnapshot(1);
    expect(snap.players[1]!.incomingOffers).toHaveLength(0);
    expect(snap.events).toContainEqual(expect.objectContaining({ type: 'terms_resolved', tick: 600, accepted: false }));
    sim.step([respond()]);
    expect(sim.players.get(0)!.defeated).toBe(false);
  });

  it('charges the quoted subject once and enforces all eight minutes of bilateral peace', () => {
    const { sim } = match();
    const purse = sim.players.get(0)!.resources, other = sim.players.get(1)!.resources;
    purse.gold = 500;
    const original = other.gold;
    sim.step([propose('peace', 1, 0, 0)]);
    const snapshot = sim.getRenderSnapshot(0);
    expect(snapshot.players[0]!.incomingOffers?.[0]?.tribute).toEqual({ gold: 125 });
    const notice = snapshot.events.find(e => e.type === 'terms_offered')!;
    notice.offer.tribute!.gold = 0;
    sim.step([respond(0), respond(0)]);
    const end = 1 + 9600;
    expect([purse.gold, other.gold]).toEqual([375, original + 125]);
    expect([relation(sim, 0, 1), relation(sim, 1, 0)]).toEqual(['neutral', 'neutral']);
    const soldier = sim.spawnEntityAtTile('militia', 0, 21, 21, true);
    const target = sim.spawnEntityAtTile('militia', 1, 22, 21, true);
    sim.tick = end - 1;
    sim.step([stance(0, 1, 'enemy'), stance(1, 0, 'enemy'),
      { type: 'attack_target', playerId: 0, entityIds: [soldier.id], targetEntityId: target.id }]);
    expect([relation(sim, 0, 1), relation(sim, 1, 0), target.hp]).toEqual(['neutral', 'neutral', target.maxHp]);
    sim.step([stance(0, 1, 'enemy')]);
    expect(relation(sim, 0, 1)).toBe('enemy');
  });

  it('locks allies, shares vision, follows new wars and treaties, and allows the lord to release the vassal', () => {
    const { sim } = match(4);
    sim.step([propose('vassalage')]);
    sim.step([respond()]);
    expect(sim.players.get(0)?.overlordId).toBe(1);
    const snap = sim.getRenderSnapshot(0);
    expect(snap.fogGrid[36 * sim.map.width + 36]).toBe(FogState.VISIBLE);
    sim.step([stance(0, 1, 'enemy'), stance(0, 2, 'neutral'), stance(2, 1, 'neutral')]);
    expect([relation(sim, 0, 1), relation(sim, 0, 2), relation(sim, 2, 0)]).toEqual(['ally', 'enemy', 'neutral']);
    sim.step([propose('peace', 1, 2), respond(2, 2)]);
    sim.step([stance(1, 2, 'enemy')]);
    expect([relation(sim, 0, 2), relation(sim, 2, 0)]).toEqual(['neutral', 'neutral']);
    sim.step([stance(1, 3, 'neutral'), stance(1, 3, 'enemy')]);
    expect(relation(sim, 0, 3)).toBe('enemy');
    sim.step([stance(1, 0, 'neutral')]);
    expect(sim.players.get(0)?.overlordId).toBeUndefined();
    expect([relation(sim, 0, 1), relation(sim, 1, 0)]).toEqual(['neutral', 'neutral']);
  });

  it('awards the sovereign the conquest victory even when its surviving vassal has the lowest seat', () => {
    const { sim } = match(2);
    sim.step([propose('vassalage'), respond()]);
    expect(sim.players.get(0)!.defeated).toBe(false);
    expect(sim.officialResult).toMatchObject({ winnerTeam: 1, reason: 'conquest' });
  });

  it('replays offer IDs, obligations and settlement outcomes with the same per-tick state hashes', () => {
    const { sim } = match(4), { sim: replay } = match(4);
    const hashes: number[] = [];
    for (const commands of [[propose('vassalage')], [respond()], [propose('peace', 1, 2)],
      [respond(2, 2)], [propose('surrender', 3, 1)], [respond(1, 3)]]) {
      sim.step(commands);
      hashes.push(sim.computeStateHash());
      sim.getRenderSnapshot(1);
    }
    for (const entry of sim.exportReplay().commandLog) {
      replay.step(entry.commands);
      expect(replay.computeStateHash()).toBe(hashes[entry.tick]);
    }
    expect(replay.players.get(0)!.overlordId).toBe(1);
    expect(replay.players.get(3)!.defeated).toBe(true);
  });

  it('requires both a stronger vassal and an exhausted overlord for a rebellion', () => {
    const { sim } = match();
    sim.step([propose('vassalage'), respond()]);
    const rebel = { type: 'declare_independence', playerId: 0 } as const;
    const lord = sim.players.get(1)!;
    lord.warWeariness = 60;
    sim.step([rebel]);
    expect(sim.players.get(0)?.overlordId).toBe(1);
    sim.players.get(0)!.resources.gold += 100_000;
    lord.warWeariness = 59;
    sim.step([rebel]);
    expect(sim.players.get(0)?.overlordId).toBe(1);
    lord.warWeariness = 60;
    sim.step([rebel]);
    expect(sim.players.get(0)?.overlordId).toBeUndefined();
    expect([relation(sim, 0, 1), relation(sim, 1, 0)]).toEqual(['enemy', 'enemy']);
    expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'vassal_rebelled', vassalId: 0, overlordId: 1 }));
  });

  it('locked diplomacy permits only surrender, transfers the complete stockpile, and eliminates the subject exactly once', () => {
    const { sim } = match(3, { diplomacyLocked: true });
    const loser = sim.players.get(1)!, winner = sim.players.get(0)!;
    loser.resources = { food: 61, gold: 81, stone: 19, wood: 4 };
    const before = { ...winner.resources };
    sim.step([propose('peace'), propose('vassalage'), propose('surrender', 0, 1, 1), respond(), respond()]);
    const events = sim.getRenderSnapshot(1).events;
    expect(events.filter(e => e.type === 'terms_offered')).toMatchObject([{ offer: { kind: 'surrender' } }]);
    expect(events.filter(e => e.type === 'player_defeated')).toMatchObject([{ reason: 'surrender', playerId: 1, byPlayerId: 0 }]);
    expect(winner.resources).toEqual({ food: before.food + 61, gold: before.gold + 81, stone: before.stone + 19, wood: before.wood + 4 });
    expect(loser.resources).toEqual({ food: 0, gold: 0, stone: 0, wood: 0 });
    expect(loser.defeated).toBe(true);
    expect(sim.entities.roster.forces.some(e => e.ownerId === 1 && e.hp > 0)).toBe(false);
    sim.step();
    expect(sim.getRenderSnapshot(0).events.some(e => e.type === 'player_defeated')).toBe(false);
  });

  it('emits elimination events for combat, regicide and countdown victories', () => {
    for (const victoryMode of ['conquest', 'regicide'] as const) {
      const { sim } = match(2, { victoryMode });
      const enemies = sim.entities.roster.forces.filter(e => e.ownerId === 1);
      const last = enemies.find(e => e.defId === (victoryMode === 'regicide' ? 'king' : 'villager'))!;
      if (victoryMode === 'conquest')
        sim.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: enemies.filter(e => e !== last).map(e => e.id) }]);
      const attacker = sim.spawnEntityAtTile('militia', 0, 23, 20, true);
      last.x = attacker.x + 650;
      last.y = attacker.y;
      last.hp = 1;
      sim.step([{ type: 'attack_target', playerId: 0, entityIds: [attacker.id], targetEntityId: last.id }]);
      expect(sim.getRenderSnapshot(0).events.filter(e => e.type === 'player_defeated'))
        .toMatchObject([{ reason: victoryMode, playerId: 1, byPlayerId: 0 }]);
    }
    const { sim, init } = match(3, { victoryMode: 'standard' });
    sim.step([propose('vassalage'), respond()]);
    sim.spawnEntityAtTile('wonder', 0, 14, 14, true);
    const state = new EngineState(sim.nav, registry, init);
    stepVictorySystem(sim, state);
    state.victoryCountdown!.remainingTicks = 1;
    stepVictorySystem(sim, state);
    expect(state.pendingEvents.filter(e => e.type === 'player_defeated')).toMatchObject([{ reason: 'countdown', playerId: 2, byPlayerId: 0 }]);
    expect(state.gameOver).toMatchObject({ winnerTeam: 1, reason: 'wonder' });
  });

  it('credits the actual regicide attacker when a third country kills another unit in the same turn', () => {
    const { sim } = match(3, { victoryMode: 'regicide' });
    const king = sim.entities.roster.forces.find(e => e.ownerId === 1 && e.defId === 'king')!;
    const worker = sim.entities.roster.forces.find(e => e.ownerId === 1 && e.defId === 'villager')!;
    const commands: SimCommand[] = [];
    for (const [id, victim] of [[0, king], [2, worker]] as const) {
      const soldier = sim.spawnEntityAtTile('militia', id, 16 + id * 5, 20, true);
      victim.x = soldier.x + 650;
      victim.y = soldier.y;
      victim.hp = 1;
      commands.push({ type: 'attack_target', playerId: id, entityIds: [soldier.id], targetEntityId: victim.id });
    }
    sim.step(commands);
    expect(sim.players.get(1)!.lastHostileKillerId).toBe(2);
    expect(sim.getRenderSnapshot(0).events.filter(e => e.type === 'player_defeated'))
      .toMatchObject([{ reason: 'regicide', playerId: 1, byPlayerId: 0 }]);
  });
});
