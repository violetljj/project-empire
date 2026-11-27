import type { PlayerHudState } from '@empire/contracts';
import { describe, expect, it } from 'vitest';
import { rankPowers } from '../src/ui/power-scoreboard.js';

type Seat = Pick<PlayerHudState, 'playerId' | 'colorIndex' | 'team' | 'score' | 'powerRating' | 'defeated'>;
function seat(playerId: number, team: number, total?: number): Seat {
  return { playerId, team, colorIndex: playerId, score: 300 - playerId, defeated: false,
    powerRating: total === undefined ? undefined : { total, economy: 60, military: 20, technology: 30, expansion: 10 } };
}

describe('实时综合强度榜', () => {
  it('updates ranks from weighted power, keeps eliminated seats last and uses seat ID for ties', () => {
    const players = [seat(1, 1, 200), seat(0, 0, 200), { ...seat(2, 2, 9999), defeated: true }];
    const ranked = () => rankPowers(players).standings.map(row => row.player.playerId);
    expect(ranked()).toEqual([0, 1, 2]);
    players[0]!.powerRating!.total = 450;
    expect(ranked()).toEqual([1, 0, 2]);
    expect(players.map(player => player.playerId)).toEqual([1, 0, 2]);
  });

  it('uses the legacy score only when a breakdown is absent, including genuine zero power', () => {
    const { standings, comparison } = rankPowers([seat(0, 0, 0), seat(1, 1), seat(2, 2, 200)]);
    expect(standings.map(({ player, total }) => [player.playerId, total])).toEqual([[1, 299], [2, 200], [0, 0]]);
    expect(comparison).toEqual([]);
  });

  it('sums each team using the displayed metric and keeps team colors stable across rank changes', () => {
    const players = [seat(3, 3, 700), seat(0, 1, 340), seat(2, 1, 210), seat(1, 3)];
    const { comparison, multipleTeams } = rankPowers(players);
    expect(multipleTeams).toBe(true);
    expect(comparison.map(({ team, total, colorIndex }) => [team, total, colorIndex]))
      .toEqual([[1, 550, 0], [3, 999, 1]]);
    expect(rankPowers(players.toReversed()).comparison).toEqual(comparison);
    expect(rankPowers([seat(0, 1, 20), seat(1, 1, 35)]).comparison).toEqual([]);
  });
});
