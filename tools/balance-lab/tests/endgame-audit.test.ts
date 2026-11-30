import { describe, expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/dist/index.js';
import { ENDGAME_SEEDS, ENDGAME_TICKS, EndgameEvents, sixKingdoms, summarizeEndgames } from '../src/endgame-audit.js';

describe('six kingdoms endgame audit', () => {
  it('uses the six solo lobby seats including full opening autopilot and a 45-minute limit', () => {
    const { sim, seats, opening } = sixKingdoms(new ContentRegistry([BASE_CONTENT_PACK]), 733);
    expect(new Set(ENDGAME_SEEDS).size).toBe(3);
    expect(ENDGAME_TICKS).toBe(54000);
    expect(new Set(seats).size).toBe(6);
    expect(new Set([...sim.players.values()].map(p => p.team)).size).toBe(6);
    expect(sim.map.width).toBe(80);
    expect(sim.aiControllers.size).toBe(5);
    sim.step([opening]);
    expect(sim.aiControllers.size).toBe(6);
  });

  it('counts accepted terms, defeats and rebellions independently; only official results decide a match', () => {
    const events = new EndgameEvents();
    events.observe({ type: 'terms_offered', tick: 10, offer: { id: 1, fromPlayerId: 0, toPlayerId: 1,
      subjectId: 0, kind: 'surrender', expiresTick: 610 } });
    const resolved = { type: 'terms_resolved', tick: 20, offerId: 1, subjectId: 0,
      otherId: 1, kind: 'surrender', accepted: true } as const;
    events.observe(resolved);
    events.observe({ type: 'player_defeated', tick: 20, playerId: 0, byPlayerId: 1, reason: 'surrender' });
    events.observe({ ...resolved, offerId: 2, kind: 'vassalage', accepted: false });
    events.observe({ type: 'vassal_rebelled', tick: 40, vassalId: 3, overlordId: 2 });
    expect(events.offered.surrender).toBe(1);
    expect(events.declinedOrExpired.vassalage).toBe(1);
    expect(events.timeline).toHaveLength(3);
    const timedOut = { result: null, events };
    const wonder = { result: { type: 'game_over', tick: 40000, winnerTeam: 2, reason: 'wonder' } as const,
      events: new EndgameEvents() };
    expect(summarizeEndgames([timedOut, wonder, wonder])).toMatchObject({
      decided: 2, nonWonder: 0, goalMet: false, vassalages: 0, surrenders: 1, rebellions: 1,
    });
    const conquest = { ...wonder, result: { ...wonder.result, reason: 'conquest' } };
    expect(summarizeEndgames([timedOut, wonder, conquest])).toMatchObject({ decided: 2, goalMet: true });
  });
});
