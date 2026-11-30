import { type DiplomaticStance, type SimEvent, type TermsKind } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it } from 'vitest';
import { SimEngine } from '../src/index.js';
import { MatchAnalyticsTracker } from '../src/engine/match-analytics.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function match() {
  const size = 28;
  return new SimEngine(registry, {
    seed: 216,
    map: {
      formatVersion: 1, id: 'endgame', name: '终局', templateId: 'open_plains', seed: 216,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [{ playerIndex: 0, tileX: 5, tileY: 5 }, { playerIndex: 1, tileX: 22, tileY: 22 }],
      placements: [], triggers: [],
    },
    players: [0, 1].map(playerId => ({
      playerId, name: `P${playerId}`, civId: 'aegis_kingdom', team: playerId, colorIndex: playerId, isAI: false,
    })),
  });
}

const terms = (tick: number, kind: TermsKind, accepted = true): SimEvent =>
  ({ type: 'terms_resolved', tick, offerId: tick + 1, kind, subjectId: 1, otherId: 0, accepted });
const stance = (tick: number, playerId: number, stance: DiplomaticStance): SimEvent =>
  ({ type: 'diplomacy_changed', tick, playerId, targetPlayerId: 1 - playerId, stance });

describe('终局编年史', () => {
  it('keeps the surrender in the final report when its acceptance ends the match', () => {
    const sim = match();
    sim.step([{ type: 'propose_terms', playerId: 0, targetPlayerId: 1, kind: 'surrender', subjectId: 1 }]);
    const offered = sim.drainRenderEvents(1).find(event => event.type === 'terms_offered');
    expect(offered).toBeDefined();
    sim.step([{ type: 'respond_terms', playerId: 1, offerId: offered!.offer.id, accept: true }]);
    expect(sim.officialResult?.winnerTeam).toBe(0);
    sim.drainRenderEvents(-1);
    const rows = sim.getMatchAnalytics().chronicle!;
    expect(rows.filter(row => row.kind === 'capitulation' || row.kind === 'defeat')).toEqual([
      expect.objectContaining({ tick: sim.officialResult!.tick, title: '举国投降', playerIds: [1, 0] }),
    ]);
  });

  it('names the conceding side first and records each settlement once while preserving unrelated declarations', () => {
    const sim = match(), history = new MatchAnalyticsTracker(sim.players);
    const events: SimEvent[] = [];
    const turn = (...current: SimEvent[]) => {
      sim.tick = current[0]!.tick;
      events.push(...current);
      history.observeTick(sim, events); // The UI can leave several ticks of events unread.
    };
    turn(terms(1, 'peace', false), terms(1, 'vassalage', false), terms(1, 'surrender', false));
    turn(terms(2, 'peace'), stance(2, 1, 'neutral'), stance(2, 0, 'neutral'));
    turn(terms(3, 'vassalage'), stance(3, 0, 'ally'), stance(3, 1, 'ally'));
    turn({ type: 'vassal_rebelled', tick: 4, vassalId: 1, overlordId: 0 },
      stance(4, 1, 'enemy'), stance(4, 0, 'enemy'), stance(4, 0, 'neutral'));
    sim.players.get(1)!.defeated = true;
    turn(terms(5, 'surrender'), { type: 'player_defeated', playerId: 1, byPlayerId: 0, reason: 'surrender', tick: 5 });
    const rows = history.report(sim).chronicle!;
    expect(rows.map(row => [row.kind, row.title])).toEqual([
      ['diplomacy', '签订和约'], ['capitulation', '宣誓称臣'], ['independence', '宣布自立'],
      ['diplomacy', '停战宣告'], ['capitulation', '举国投降'],
    ]);
    for (const row of rows.filter(row => row.title !== '停战宣告')) {
      expect(row.playerIds).toEqual([1, 0]);
      expect(row.detail).toMatch(/^2 号.*1 号/);
    }
  });

  it('preserves every settlement in long matches despite the ordinary 60-entry history budget', () => {
    const sim = match(), history = new MatchAnalyticsTracker(sim.players);
    for (let tick = 1; tick <= 65; tick++) {
      sim.tick = tick;
      history.observeTick(sim, [terms(tick, 'peace'), { type: 'treaty_ended', tick }]);
    }
    const rows = history.report(sim).chronicle!;
    expect(rows.map(row => row.tick)).toEqual(Array.from({ length: 65 }, (_, i) => i + 1));
    expect(rows.every(row => row.title === '签订和约')).toBe(true);
  });
});
