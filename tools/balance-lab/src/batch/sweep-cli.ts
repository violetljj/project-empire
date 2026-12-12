import { writeJsonReport } from '../quick/report.js';
import { parseSweep } from './sweep-args.js';

const help = `pnpm sim:sweep --units A,B [--matches N] [--seed N] [--ticks N] [--json FILE]
  --hp knight=90:190             逐点扫描某一方的 HP，可另设 --budget 1000
  --budget 600:1400              逐点扫描双方共同预算，可另设 --hp knight=150
  --mode skirmish | engine       快模默认 1000 局；正式引擎默认 32 局，只支持预算扫描
  闭区间内每个整数使用相同种子和换边顺序。默认种子 202611、800 tick 上限。
  快模不含正式引擎抽查，等价于按参数逐个跑 sim:batch --calibrate 0。
  例：pnpm sim:sweep --units knight,templar_paladin --hp knight=90:190 --matches 512`;

async function main() {
  const args = parseSweep(process.argv.slice(2));
  if (!args) { console.log(help); return; }
  const { config, json } = args;
  const { axis, units, matches, ticks, mode, seed } = config;
  const { runSweep } = await import('./sweep.js');
  const points = axis.to - axis.from + 1;
  const label = axis.kind === 'hp' ? axis.unit + ' HP' : '双方预算';
  const model = mode === 'skirmish' ? '快模（不含正式引擎抽查）' : '正式引擎平地攻移';
  const fixed = Object.entries(config.hp).filter(([id]) => axis.kind !== 'hp' || id !== axis.unit)
    .map(([id, hp]) => `${id} HP=${hp}`);
  if (axis.kind === 'hp') fixed.unshift(`预算 ${config.budget}`);
  console.log(`[sim:sweep] ${model} A=${units[0]} B=${units[1]}，每点 ${matches} 局，${ticks} tick 上限，种子 ${seed}`);
  if (fixed.length) console.log(fixed.join('，'));
  let next = performance.now() + 3000;
  const report = await runSweep(config, to => {
    if (performance.now() < next || to === axis.to) return;
    console.error(`[sim:sweep] ${label} 已算到 ${to}（${to - axis.from + 1}/${points}）`);
    next = performance.now() + 3000;
  });
  console.log(`${label} ${axis.from}–${axis.to}，${points} 个取值共跑 ${report.evaluated} 组赛程。超时领先不算胜局。`);
  console.log('范围\t人数 A:B\t胜局 A:B:平\t到时领先 A:B:平\t平均 tick\t结果指纹');
  for (const { from, to, aCount, bCount, summary } of report.bands) {
    const { a, b, draw, limitA, limitB, limitDraw } = summary.counts;
    const interval = from === to ? String(from) : `${from}–${to}`;
    console.log([interval, `${aCount}:${bCount}`, `${a}:${b}:${draw}`, `${limitA}:${limitB}:${limitDraw}`,
      (summary.ticks / matches).toFixed(1), summary.checksum.toString(16).padStart(8, '0')].join('\t'));
  }
  if (json) await writeJsonReport(json, report);
}

main().catch((error: unknown) => {
  console.error('[sim:sweep]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
