import { performance } from 'node:perf_hooks';
import { parseArgs } from 'node:util';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/src/index.js';
import { runEconomy } from './economy.js';
import { runMatchups } from './matchups.js';

const defaults = 'militia,spearman,archer,skirmisher,knight,imperial_camel';
const help = [
  'tsx tools/balance-lab/src/cli.ts --mode matchups [--budget 1000] [--units ' + defaults + ']',
  'tsx tools/balance-lab/src/cli.ts --mode civ-economy [--ticks 1800]',
  'tsx tools/balance-lab/src/cli.ts --mode all [--budget N] [--units id,id,...] [--ticks N]',
  '不指定模式时运行 all。标准输出为可复现的 Markdown 报告，标准错误输出本机实测耗时。',
].join('\n');

function positiveInteger(value: string, option: string): number {
  const n = Number(value);
  if (!Number.isSafeInteger(n) || n < 1) throw new Error(`--${option} 需要正整数，收到 ${value}`);
  return n;
}

function main(): void {
  const { values } = parseArgs({ options: {
    mode: { type: 'string', default: 'all' },
    units: { type: 'string', default: defaults },
    budget: { type: 'string', default: '1000' },
    ticks: { type: 'string', default: '1800' },
    help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) { console.log(help); return; }
  if (!['matchups', 'civ-economy', 'all'].includes(values.mode)) {
    throw new Error(`未知模式 ${values.mode}，可选 matchups、civ-economy、all`);
  }
  const budget = positiveInteger(values.budget, 'budget');
  const ticks = positiveInteger(values.ticks, 'ticks');
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  if (values.mode !== 'civ-economy') {
    const started = performance.now();
    const unitIds = values.units.split(',').map(id => id.trim());
    console.log(runMatchups(registry, unitIds, budget));
    console.error(`[balance-lab] matchups ${(performance.now() - started).toFixed(1)} ms`);
  }
  if (values.mode !== 'matchups') {
    const timings: string[] = [];
    const started = performance.now();
    if (values.mode === 'all') console.log();
    console.log(runEconomy(registry, ticks, (civId, ms) => timings.push(`${civId} ${ms.toFixed(1)}`)));
    console.error(`[balance-lab] civ-economy ${(performance.now() - started).toFixed(1)} ms；逐文明建局及推进 (ms)：${timings.join('，')}`);
  }
}

try {
  main();
} catch (error) {
  console.error('[balance-lab]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
