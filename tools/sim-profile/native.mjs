import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';

const { values } = parseArgs({ options: {
  engine: { type: 'string' },
  out: { type: 'string', default: 'tmp/blackwood-phase-profile' },
  checkpoint: { type: 'string' },
  quick: { type: 'boolean', default: false },
  late: { type: 'boolean', default: false },
} });
const TPS = 20;
const TARGET = TPS * 8;
const BUDGET = 1e9 / TARGET;
const stages = new Map([
  ['ai', 'AI（含迷雾过滤视图）'],
  ['navigation', '移动／寻路与避障'],
  ['combat', '战斗／圣物／野兽'],
  ['economy', '经济／生产／贸易'],
  ['fog', '迷雾更新'],
  ['commands', '指令分发（含同步寻路）'],
  ['other', '其它规则／校验与统计'],
  ['simulation', '模拟小计'],
  ['hostProjection', '宿主每 tick 观察'],
  ['publication', '视图发布／回放／事件'],
  ['total', '每 tick 实际工作合计'],
]);

function run(args) {
  const binary = resolve(values.engine);
  return JSON.parse(execFileSync(binary, args, {
    env: { ...process.env, EMPIRE_OBSERVE: '1', EMPIRE_AI: 'on' },
    encoding: 'utf8', maxBuffer: 32 * 1024 * 1024,
    stdio: ['ignore', 'pipe', 'inherit'],
    ...(values.checkpoint ? { timeout: 295_000 } : {}),
  }));
}

function verify(report) {
  for (const window of report.windows) {
    if (window.samplesNs.length !== window.ticks[1] - window.ticks[0]) {
      throw new Error('Incomplete native sample window');
    }
    for (const [i, row] of window.samplesNs.entries()) {
      const segments = row.slice(0, -1);
      if (row.length !== report.columns.length || segments.reduce((sum, ns) => sum + ns, 0) !== row.at(-1)) {
        throw new Error('Native stage times do not sum to the tick work time');
      }
      if (window.publicationPartsNs[i].reduce((sum, ns) => sum + ns, 0) !== row.at(-2)) {
        throw new Error('Native publication parts do not sum to their stage');
      }
      if (window.navigationPartsNs[i].reduce((sum, ns) => sum + ns, 0) !== row[1]) {
        throw new Error('Native navigation parts do not sum to their stage');
      }
    }
  }
}

function stats(samples) {
  const sorted = samples.toSorted((a, b) => a - b);
  const rank = p => sorted[Math.ceil(p * sorted.length) - 1];
  const ms = ns => ns / 1e6;
  return {
    mean: ms(sorted.reduce((sum, ns) => sum + ns, 0) / sorted.length),
    p50: ms(rank(0.50)), p99: ms(rank(0.99)), max: ms(sorted.at(-1)),
  };
}

function summarize(report) {
  const perWindow = report.windows.map(window => {
    const n = window.samplesNs.length;
    const work = window.samplesNs.map(row => row.at(-1));
    const ticksPerSecond = n / (window.elapsedNs / 1e9);
    const metrics = Object.fromEntries(report.columns.map((key, i) =>
      [key, stats(window.samplesNs.map(row => row[i]))]));
    metrics.simulation = stats(window.samplesNs.map(row => row.slice(0, 7).reduce((sum, ns) => sum + ns, 0)));
    const publicationNames = ['replay', 'viewBuild', 'viewExchange', 'events'];
    const publication = Object.fromEntries(publicationNames.map((key, i) =>
      [key, stats(window.publicationPartsNs.map(row => row[i]))]));
    const navigationNames = ['index', 'prepare', 'traffic', 'steering', 'orca', 'contacts', 'apply', 'phaseBoundary'];
    const navigation = Object.fromEntries(navigationNames.map((key, i) =>
      [key, stats(window.navigationPartsNs.map(row => row[i]))]));
    const aiNames = ['view', 'planning'];
    const ai = Object.fromEntries(aiNames.map((key, i) => [key, stats(window.aiSeatsNs.map(
      seats => Math.max(...seats.map(times => times[i])),
    ))]));
    const aiSpikes = window.samplesNs
      .map((row, i) => ({
        tick: window.ticks[0] + i, totalMs: row[0] / 1e6,
        seatsMs: window.aiSeatsNs[i].map(parts => parts.map(ns => ns / 1e6)),
      }))
      .toSorted((a, b) => b.totalMs - a.totalMs).slice(0, 5);
    return {
      ticks: window.ticks, population: window.population, published: window.published, startHash: window.startHash, endHash: window.endHash,
      elapsedSeconds: window.elapsedNs / 1e9, ticksPerSecond, actualSpeed: ticksPerSecond / TPS,
      targetFraction: ticksPerSecond / TARGET, overBudget: work.filter(ns => ns > BUDGET).length,
      metrics, publication, navigation, ai, aiSpikes,
    };
  });
  const e = perWindow.find(window => window.ticks[0] === 0);
  const l = perWindow.at(-1);
  const fmt = n => n === undefined ? '—' : n.toFixed(3);
  const span = window => '[' + window.ticks.join(', ') + ')';
  const rows = [...stages].map(([key, title]) => {
    const first = e?.metrics[key];
    const last = l.metrics[key];
    return '| ' + [title, fmt(first?.mean), fmt(last.mean), fmt(last.p50), fmt(last.p99),
      fmt(last.max)].join(' | ') + ' |';
  });
  const markdown = [
    '# 黑林隘道 4 席：8 倍速分阶段计时',
    '',
    '种子 ' + report.seed + '，' + report.mapTiles.join(' × ') + '，四席电脑（' +
    report.seats.map(seat => seat.civId + '/' + seat.team + '/' + seat.aiDifficulty).join('、') + '）' +
    '，规则：' + (report.ruleset ?? 'Legacy（回归）') + '；开局哈希 ' + report.initialHash + '。',
    '',
    '使用原生模拟和宿主的 TickClock、视图发布、回放与事件路径；无 GPU、渲染、WebView2 或玩家指令。',
    '计时窗口之间不等待时钟、不构建未被消费的视图。目标 160 tick/s，每 tick 工作预算 6.25 ms。',
    '',
    '| 窗口（游戏时间） | tick（左闭右开） | 样本 | 总人口 | 墙钟秒 | tick/s | 实际倍速 | 达到 8x 目标 | 超预算 tick | 发布帧数 | 起始哈希 | 终态哈希 |',
    '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ...report.windows.map((window, index) => {
      const result = perWindow[index];
      const label = window.ticks[0] === 0 ? '00:00–01:00' : '64:00–72:00';
      return '| ' + [label, span(window), window.samplesNs.length, result.population.join('–'),
        fmt(result.elapsedSeconds), fmt(result.ticksPerSecond), fmt(result.actualSpeed),
        (result.targetFraction * 100).toFixed(2) + '%', result.overBudget, result.published, result.startHash, result.endHash].join(' | ') + ' |';
    }),
    '',
    '## 分阶段工作耗时（ms/tick）',
    '',
    '| 阶段 | 开局均值 | 后期均值 | 后期 P50 | 后期 P99 | 后期最大 |',
    '|---|---:|---:|---:|---:|---:|',
    ...rows,
    '',
    '| 发布子阶段 | 开局均值 | 后期均值 | 后期 P99 |',
    '|---|---:|---:|---:|',
    ...Object.keys(l.publication).map(key => '| ' + [key, fmt(e?.publication[key].mean),
      fmt(l.publication[key].mean), fmt(l.publication[key].p99)].join(' | ') + ' |'),
    '',
    '| 移动子阶段 | 开局均值 | 后期均值 | 后期 P99 |',
    '|---|---:|---:|---:|',
    ...Object.keys(l.navigation).map(key => '| ' + [key, fmt(e?.navigation[key].mean),
      fmt(l.navigation[key].mean), fmt(l.navigation[key].p99)].join(' | ') + ' |'),
    '',
    '| 桌面 AI 子阶段（每 tick 最慢席） | 开局均值 | 后期均值 | 后期 P99 |',
    '|---|---:|---:|---:|',
    ...Object.keys(l.ai).map(key => '| ' + [key, fmt(e?.ai[key].mean),
      fmt(l.ai[key].mean), fmt(l.ai[key].p99)].join(' | ') + ' |'),
    '',
    ...(report.ruleset === 'desktop_v1' ? [
      '| AI 最慢 tick | AI 墙钟 ms | 席位 0–3：视图／规划 ms |',
      '|---:|---:|---|',
      ...l.aiSpikes.map(row => '| ' + [row.tick, fmt(row.totalMs),
        row.seatsMs.map(parts => parts.map(fmt).join('／')).join('；')].join(' | ') + ' |'),
      '',
    ] : []),
    '席位任务可能并行，视图和规划的最慢席不求和；Legacy 没有桌面副官的席位计时。',
    '',
    '阶段未执行的 tick 记作 0。各阶段均值可加，百分位不可加。',
    '移动阶段计移动系统、避障与队列中的路径工作；分发阶段另计发令时同步进行的路径工作。',
    'AI 含准备决策视图；迷雾列只计权威迷雾更新。视图发布列还包含回放记账、视图交换和事件搬运。8× 以 60 Hz 模拟消费请求；无请求的 tick 跳过视图构建。',
    '总工作时长不含主机等待时钟。实际倍速按整段墙钟计算，包含赶帧限制、休眠以及系统调度。',
    '',
  ].join('\n');
  return { markdown, perWindow };
}

if (!values.engine) {
  throw new Error('Pass --engine <blackwood-phase-profile executable>');
}
if (values.late && (!values.checkpoint || values.quick)) {
  throw new Error('--late requires --checkpoint and cannot be used with --quick');
}
const started = performance.now();
const checkpointFlag = values.late ? '--late' : '--checkpoint';
const report = run(values.quick ? ['--quick'] : values.checkpoint ? [checkpointFlag, resolve(values.checkpoint)] : []);
report.wallSeconds = (performance.now() - started) / 1000;
verify(report);
mkdirSync(values.out, { recursive: true });
if (values.quick) {
  const control = run(['--control']);
  verify(control);
  if (report.initialHash !== control.initialHash || report.windows[0].endHash !== control.windows[0].endHash) {
    throw new Error('Timing changes the native state hash');
  }
  writeFileSync(join(values.out, 'quick.json'), JSON.stringify({ report, control }));
  console.log('[sim-profile] 64 ticks; identical final hash: ' + control.windows[0].endHash);
} else {
  const { markdown, perWindow } = summarize(report);
  writeFileSync(join(values.out, 'samples.json'), JSON.stringify(report));
  writeFileSync(join(values.out, 'summary.json'), JSON.stringify(perWindow, null, 2));
  const wall = report.wallSeconds.toFixed(3) + ' s';
  const timeScope = values.late ? '启动与存档恢复' : '开局窗口、启动与存档恢复';
  writeFileSync(join(values.out, 'report.md'), markdown + '\n测量进程墙钟（含' + timeScope + '）：' + wall + '。\n');
  console.log('[sim-profile] ' + join(values.out, 'report.md') + ' (' + wall + ')');
}
