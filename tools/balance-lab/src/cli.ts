import { performance } from 'node:perf_hooks';
import { parseArgs } from 'node:util';
import { availableParallelism } from 'node:os';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { AIDifficultySchema } from '../../../packages/contracts/src/ai.js';

const defaults = 'militia,spearman,archer,skirmisher,knight,imperial_camel';
const help = [
  'tsx tools/balance-lab/src/cli.ts --mode matchups [--budget 1000] [--units ' + defaults + ']',
  'tsx tools/balance-lab/src/cli.ts --mode civ-economy [--ticks 1800] [--workers N] [--difficulty casual|standard|hard|grandmaster] [--json result.json]',
  'tsx tools/balance-lab/src/cli.ts --mode audit [--budget 1000]',
  'tsx tools/balance-lab/src/cli.ts --mode all [--budget N] [--units id,id,...] [--ticks N]',
  'all 同样支持经济实验选项。默认开局实验（≤ 1800 tick）最多 3 路，长局最多 8 路。',
  '--workers 1 为串行，--json 保存按文明 ID 排序的经济实验数据。',
  '不指定模式时运行 all。标准输出为可复现的 Markdown 报告，标准错误输出本机实测耗时。',
].join('\n');

function positiveInteger(value: string, option: string): number {
  const n = Number(value);
  if (!Number.isSafeInteger(n) || n < 1) throw new Error(`--${option} 需要正整数，收到 ${value}`);
  return n;
}

async function main(): Promise<void> {
  const { values } = parseArgs({ options: {
    mode: { type: 'string', default: 'all' },
    units: { type: 'string', default: defaults },
    budget: { type: 'string', default: '1000' },
    ticks: { type: 'string', default: '1800' },
    workers: { type: 'string' },
    difficulty: { type: 'string' },
    json: { type: 'string' },
    help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) { console.log(help); return; }
  if (!['matchups', 'civ-economy', 'audit', 'all'].includes(values.mode)) {
    throw new Error(`未知模式 ${values.mode}，可选 matchups、civ-economy、audit、all`);
  }
  const budget = positiveInteger(values.budget, 'budget');
  const ticks = positiveInteger(values.ticks, 'ticks');
  if (values.mode !== 'civ-economy' && values.mode !== 'all' &&
    [values.workers, values.difficulty, values.json].some(v => v !== undefined)) {
    throw new Error('--workers、--difficulty、--json 用于 civ-economy 或 all 模式');
  }
  if (values.json !== undefined && !values.json.trim()) throw new Error('--json 需要输出文件路径');
  if (values.mode === 'audit') {
    const started = performance.now();
    const { runAudit } = await import('./audit.js');
    console.log(await runAudit(budget));
    console.error(`[balance-lab] audit ${(performance.now() - started).toFixed(1)} ms`);
    return;
  }
  const { BASE_CONTENT_PACK, ContentRegistry } = await import('../../../packages/data/src/index.js');
  if (values.mode !== 'civ-economy') {
    const { runMatchups } = await import('./matchups.js');
    const started = performance.now();
    const unitIds = values.units.split(',').map(id => id.trim());
    console.log(runMatchups(new ContentRegistry([BASE_CONTENT_PACK]), unitIds, budget));
    console.error(`[balance-lab] matchups ${(performance.now() - started).toFixed(1)} ms`);
  }
  if (values.mode !== 'matchups') {
    // Short openings finish before eight copies of the simulator warm up.
    const suggested = Math.min(ticks <= 1800 ? 3 : 8, Math.max(1, availableParallelism() - 2));
    const workers = values.workers === undefined ? suggested : positiveInteger(values.workers, 'workers');
    const difficulty = AIDifficultySchema.parse(values.difficulty ?? 'standard');
    const { runEconomyExperiment } = await import('./economy-pool.js');
    const timings: string[] = [];
    const started = performance.now();
    if (values.mode === 'all') console.log();
    const report = await runEconomyExperiment(BASE_CONTENT_PACK, { workers, difficulty, ticks },
      (civId, ms) => timings.push(`${civId} ${ms.toFixed(1)}`));
    const { formatEconomyReport } = await import('./economy-format.js');
    console.log(formatEconomyReport(report));
    if (values.json) {
      await mkdir(dirname(values.json), { recursive: true });
      await writeFile(values.json, JSON.stringify(report, null, 2) + '\n', 'utf8');
    }
    console.error(`[balance-lab] civ-economy ${(performance.now() - started).toFixed(1)} ms (${Math.min(workers, report.civilizations.length)} 路)；逐文明建局及推进 (ms)：${timings.join('，')}`);
  }
}

try {
  await main();
} catch (error) {
  console.error('[balance-lab]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
