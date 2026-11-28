import { SIM_TPS, TEAM_COLORS, type MatchAnalytics, type PlayerAnalyticsSample } from '@empire/contracts';

export const CHART_METRICS = {
  score: '总积分',
  totalResources: '累计资源',
  military: '军事人口',
  villagers: '村民数量',
} satisfies Partial<Record<keyof PlayerAnalyticsSample, string>>;
export type ChartMetric = keyof typeof CHART_METRICS;
const compactValue = new Intl.NumberFormat('zh-CN', { notation: 'compact', maximumFractionDigits: 2 });
const plot = { left: 60, top: 18, right: 734, bottom: 246 };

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
  const { left, top, right, bottom } = plot;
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
  return `<svg class="postmatch-timeline" viewBox="0 0 770 284" data-end="${4 * xStep}" data-low="${low}" data-high="${high}"
    tabindex="0" role="group" aria-label="各势力${CHART_METRICS[metric]}时间轴，使用左右方向键查看采样数值">
    <g class="postmatch-axis">${grid.join('')}</g>
    <g class="postmatch-series">${lines}</g>
    <g class="postmatch-crosshair" visibility="hidden">
      <line x1="0" x2="0" y1="${top}" y2="${bottom}"/>
      <line x1="${left}" x2="${right}" y1="0" y2="0"/>
    </g>
  </svg>`;
}

/** Resolve against recorded ticks, including a final sample outside the regular interval. */
export function bindTimelineCursor(container: HTMLElement, analytics: MatchAnalytics | undefined, metric: ChartMetric,
  civName: (civId: string) => string): void {
  const svg = container.querySelector<SVGSVGElement>('svg');
  if (!svg || !analytics) return;
  const series = analytics.players.filter(player => player.timeline.length);
  const samples = series.map(player => new Map(player.timeline.map(s => [s.tick, s[metric]])));
  const ticks = [...new Set(series.flatMap(p => p.timeline.map(s => s.tick)))].sort((a, b) => a - b);
  const tip = document.createElement('div');
  tip.className = 'postmatch-chart-tip';
  tip.setAttribute('role', 'status');
  tip.hidden = true;
  const time = document.createElement('strong');
  tip.append(time);
  const cursor = svg.querySelector<SVGGElement>('.postmatch-crosshair')!;
  const [vertical, horizontal] = cursor.querySelectorAll('line');
  const rows = series.map(player => {
    const row = document.createElement('span');
    row.style.setProperty('--seat-color', factionColor(player.colorIndex));
    const value = document.createElement('b');
    row.append(`${player.playerId + 1} 号 · ${civName(player.civId)}`, value);
    tip.append(row);
    return value;
  });
  container.append(tip);
  const { left, top, right, bottom } = plot;
  const end = Number(svg.dataset.end), low = Number(svg.dataset.low), high = Number(svg.dataset.high);
  let index = -1;
  function show(next: number, pointerY?: number) {
    const tick = ticks[next]!;
    const x = left + (right - left) * tick / end;
    if (index !== next) {
      index = next;
      time.textContent = `${formatMatchTime(tick)} · 第 ${tick} 刻 · ${CHART_METRICS[metric]}`;
      rows.forEach((row, i) => { row.textContent = samples[i]!.get(tick)?.toLocaleString('zh-CN') ?? '—'; });
      tip.classList.toggle('align-left', x > (left + right) / 2);
      vertical!.setAttribute('transform', `translate(${x} 0)`);
    }
    const first = samples.find(s => s.has(tick))!.get(tick)!;
    const y = pointerY ?? bottom - (bottom - top) * (first - low) / (high - low);
    horizontal!.setAttribute('transform', `translate(0 ${y})`);
    cursor.setAttribute('visibility', 'visible');
    tip.hidden = false;
  }
  function hide() {
    cursor.setAttribute('visibility', 'hidden');
    tip.hidden = true;
    index = -1;
  }
  svg.addEventListener('pointermove', event => {
    const matrix = svg.getScreenCTM();
    if (!matrix) return;
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    if (point.x < left || point.x > right || point.y < top || point.y > bottom) { hide(); return; }
    const tick = (point.x - left) / (right - left) * end;
    let lo = 0, hi = ticks.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (ticks[mid]! < tick) lo = mid + 1;
      else hi = mid;
    }
    const nearest = lo > 0 && tick - ticks[lo - 1]! < ticks[lo]! - tick ? lo - 1 : lo;
    show(nearest, point.y);
  });
  svg.addEventListener('focus', () => show(0));
  svg.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft') show(Math.max(0, index - 1));
    else if (event.key === 'ArrowRight') show(Math.min(ticks.length - 1, index + 1));
    else return;
    event.preventDefault();
  });
  svg.addEventListener('pointerleave', hide);
  svg.addEventListener('blur', hide);
}
