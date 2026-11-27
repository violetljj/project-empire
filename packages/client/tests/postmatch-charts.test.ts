import { SIM_TPS, TEAM_COLORS, type MatchAnalytics, type PlayerAnalyticsSample } from '@empire/contracts';
import { describe, expect, it } from 'vitest';
import { buildTimelineSvg, CHART_METRICS, formatMatchTime, type ChartMetric } from '../src/ui/postmatch-charts.js';

const sample: PlayerAnalyticsSample = { tick: 0, score: 0, totalResources: 0, villagers: 0, military: 0, population: 0 };
const player = (playerId: number, timeline: PlayerAnalyticsSample[]): MatchAnalytics['players'][number] => ({
  playerId, name: '帝国统帅', civId: 'aegis_kingdom', team: playerId, colorIndex: playerId,
  unitsKilled: 0, unitsLost: 0, buildingsDestroyed: 0, buildingsLost: 0,
  resourcesCollected: { food: 0, wood: 0, gold: 0, stone: 0 },
  tradeGoldEarned: 0, peakPopulation: 0, ageReachedTicks: { dark: 0 }, timeline,
});

describe('postmatch timeline', () => {
  it('handles no analytics, empty samples and a single opening sample', () => {
    expect(buildTimelineSvg(undefined, 'score')).toContain('暂无时间轴采样');
    expect(buildTimelineSvg({ finalTick: 0, sampleIntervalTicks: 60, players: [player(0, [])] }, 'military')).toContain('暂无时间轴采样');
    const svg = buildTimelineSvg({ finalTick: 0, sampleIntervalTicks: 60, players: [player(0, [sample])] }, 'military');
    expect(svg).toContain('points="60.00,246.00"');
    expect(svg).toContain('<circle');
    expect(svg).not.toMatch(/NaN|Infinity/);
  });

  it('draws four metrics for every sampled faction, preserving color, order and finite coordinates', () => {
    const opening = { ...sample, score: -18, totalResources: 12, villagers: 3 };
    const finalTick = SIM_TPS * 95;
    const analytics: MatchAnalytics = { finalTick, sampleIntervalTicks: SIM_TPS * 30,
      players: [player(0, [{ ...opening, tick: finalTick, score: 456, totalResources: 15000, villagers: 12, military: 8 }, opening]),
        player(1, [sample, { ...sample, tick: finalTick, score: 220, totalResources: 10000, villagers: 8, military: 11 }]), player(2, [])] };
    for (const [key, label] of Object.entries(CHART_METRICS)) {
      const svg = buildTimelineSvg(analytics, key as ChartMetric);
      expect(svg).toContain(label);
      expect(svg).toContain(`stroke="${TEAM_COLORS[0]}"`);
      expect(svg).toContain(`stroke="${TEAM_COLORS[1]}"`);
      expect(svg).toContain('points="60.00,');
      expect(svg.match(/<polyline /g)).toHaveLength(2);
      expect(svg).not.toMatch(/NaN|Infinity/);
    }
    expect(analytics.players[0]?.timeline[0]?.tick).toBe(finalTick);
    expect(formatMatchTime(finalTick)).toBe('1:35');
  });
});
