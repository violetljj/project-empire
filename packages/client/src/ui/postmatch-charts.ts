import { SIM_TPS, TEAM_COLORS, type MatchAnalytics, type PlayerAnalyticsSample } from '@empire/contracts';

export const CHART_METRICS = {
  score: '总积分',
  totalResources: '累计资源',
  military: '军事人口',
  villagers: '村民数量',
} satisfies Partial<Record<keyof PlayerAnalyticsSample, string>>;
export type ChartMetric = keyof typeof CHART_METRICS;
const compactValue = new Intl.NumberFormat('zh-CN', { notation: 'compact', maximumFractionDigits: 2 });

export function formatMatchTime(tick: number): string {
  const seconds = Math.floor(tick / SIM_TPS);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

export function factionColor(colorIndex: number): string {
  return TEAM_COLORS[colorIndex] ?? '#d8b471';
}

export function buildTimelineSvg(analytics: MatchAnalytics | undefined, metric: ChartMetric): string {
  const series = analytics?.players.filter(player => player.timeline.length) ?? [];
  if (!series.length) return '<p class="postmatch-empty">本局暂无时间轴采样。</p>';

  let min = 0, max = 0, lastTick = analytics?.finalTick ?? 0;
  for (const player of series) for (const sample of player.timeline) {
    min = Math.min(min, sample[metric]);
    max = Math.max(max, sample[metric]);
    lastTick = Math.max(lastTick, sample.tick);
  }
  // Give short games and flat series room for distinct positions and axis labels.
  const xStep = Math.max(SIM_TPS, Math.ceil(lastTick / (SIM_TPS * 4)) * SIM_TPS);
  const roughStep = Math.max(1, Math.ceil((max - min) / 4));
  const unit = 10 ** Math.floor(Math.log10(roughStep));
  const yStep = Math.ceil(roughStep / unit) * unit;
  const low = Math.floor(min / yStep) * yStep;
  const high = Math.max(yStep, Math.ceil(max / yStep) * yStep);
  const left = 60, top = 18, right = 734, bottom = 246;
  const x = (tick: number) => left + (right - left) * tick / (4 * xStep);
  const y = (value: number) => bottom - (bottom - top) * (value - low) / (high - low);

  const grid = [];
  for (let value = low; value <= high; value += yStep) {
    const py = y(value);
    grid.push(`<line x1="${left}" y1="${py}" x2="${right}" y2="${py}"/><text x="${left - 8}" y="${py + 4}" text-anchor="end">${compactValue.format(value)}</text>`);
  }
  for (let i = 0; i <= 4; i++) {
    const px = x(i * xStep);
    grid.push(`<line x1="${px}" y1="${top}" x2="${px}" y2="${bottom}"/><text x="${px}" y="${bottom + 22}" text-anchor="middle">${formatMatchTime(i * xStep)}</text>`);
  }

  const lines = series.map(player => {
    const samples = [...player.timeline].sort((a, b) => a.tick - b.tick);
    const color = factionColor(player.colorIndex);
    const line = samples.map(sample => `${x(sample.tick).toFixed(2)},${y(sample[metric]).toFixed(2)}`).join(' ');
    const last = samples[samples.length - 1]!;
    return `<g data-player-id="${player.playerId}" stroke="${color}">
      <polyline points="${line}" vector-effect="non-scaling-stroke"/>
      <circle cx="${x(last.tick).toFixed(2)}" cy="${y(last[metric]).toFixed(2)}" r="3.25" fill="${color}"/>
    </g>`;
  }).join('');
  return `<svg class="postmatch-timeline" viewBox="0 0 770 284" role="img" aria-label="各势力${CHART_METRICS[metric]}时间轴，横轴为分秒，纵轴为${CHART_METRICS[metric]}">
    <g class="postmatch-axis">${grid.join('')}</g>
    <g class="postmatch-series">${lines}</g>
  </svg>`;
}
