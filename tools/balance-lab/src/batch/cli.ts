import { availableParallelism } from 'node:os';
import { resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { AIDifficultySchema } from '@empire/contracts';
import { duelLayouts } from './fixture.js';
import { runBatch } from './pool.js';
import { mergeShardFiles, shardRange } from './shards.js';
import { shardSourceDigest } from './shard-source.js';
import { batchReport, checkSummary, compareBatch, readBatchBaseline, saveBatchReport, scheduleConfig } from './report.js';
import type { ActiveMatch, BatchConfig, BatchSummary } from './types.js';

const help = `pnpm sim:batch [--mode skirmish|engine|rts] [--matches N] [--workers N]
  skirmish 事件驱动的简化地面小队战，默认 10000 局，800 tick 上限。
  engine   正式 SimEngine 的平地小队战，默认 32 局，800 tick 上限。
  rts      正式 SimEngine 和战争迷雾 AI，64×64 开阔平原，默认 2 局，36000 tick 上限。
  --until-victory  RTS 逐局推进到官方胜利，默认不限 tick。另给 --ticks N 时，触顶未完赛会报错退出。
  --host local=4  在指定主机上运行正式终局，可重复（如 --host user@worker=8），主机进程通过 SSH 启动。
  --deadline-seconds N  正式终局整批墙钟验收时限，超时停止所有工作进程并报告实际完赛数。
  --units spearman,knight --budget 1000     小队战 A/B 兵种与各自的资源预算
  --civs aegis_kingdom,steppe_khanate --difficulty standard   RTS 文明与难度
  --seed 202611 --ticks N --hp knight=150   初始种子、每局上限、临时生命值（可重复）
  --calibrate N   从 skirmish 赛程抽 N 局与真实引擎逐局核对，默认最多 16 局，0 跳过
  --workers N     默认最多 8 线程，并为系统预留 2 个可用逻辑核；小型赛程按工作量缩减
  --json FILE     保存赛程、调参与确定性汇总
  --compare FILE  按相同赛程比较基线与当前结果，允许调参或修改源码
  --shard 1/4     将赛程按种子切片，只跑第 1 片，可在不同机器上分别执行
  --merge FILE    可重复；合并全部分片，可加 --json 和 --compare
  每相邻两局使用同一种子换边，奇数局数的最后一局只打一次。
  小队战超时按剩余血量比例，RTS 超时按引擎积分；超时和正式胜负分列。`;

function integer(input: string, flag: string, min = 1, max = 0x7fffffff): number {
  const n = Number(input);
  if (!input.trim() || !Number.isSafeInteger(n) || n < min || n > max) {
    throw new Error(`--${flag} 需要 ${min} 到 ${max} 之间的整数`);
  }
  return n;
}

function pair(value: string, flag: string): [string, string] {
  const ids = value.split(',').map(s => s.trim());
  if (ids.length !== 2 || !ids[0] || !ids[1]) throw new Error(`--${flag} 格式应为 A,B`);
  return [ids[0], ids[1]];
}

function printOutcomes(mode: BatchConfig['mode'], summary: BatchSummary, matches: number): void {
  const { a, b, draw, limitA, limitB, limitDraw } = summary.counts;
  const finished = a + b + draw;
  console.log(`分出胜负  A 胜 ${a} / B 胜 ${b} / 平 ${draw}；打满上限  A 领先 ${limitA} / B 领先 ${limitB} / 同分 ${limitDraw}`);
  console.log(`${mode === 'rts' ? '正式结算' : '限时内结束'} ${finished}/${matches} 局（${(100 * finished / matches).toFixed(1)}%），到时未结算 ${matches - finished}/${matches} 局（${(100 * (matches - finished) / matches).toFixed(1)}%）。`);
  console.log(`平均 ${(summary.ticks / matches).toFixed(1)} tick，每局存活 A ${(summary.aRemaining / matches).toFixed(2)} / B ${(summary.bRemaining / matches).toFixed(2)}`);
  const gold = summary.gold;
  if (gold) {
    console.log(`每局期末平均库存黄金 A ${(gold.a / gold.samples).toFixed(1)} / B ${(gold.b / gold.samples).toFixed(1)}（${gold.samples}/${matches} 局有记录）`);
  } else if (mode === 'rts') {
    console.log('本批次无期末库存黄金记录。');
  }
}

async function main(): Promise<void> {
  const string = { type: 'string' } as const;
  const { values: v } = parseArgs({ options: {
    mode: string, matches: string, workers: string, seed: string, ticks: string, units: string,
    budget: string, civs: string, difficulty: string, calibrate: string, json: string, compare: string,
    shard: string, merge: { type: 'string', multiple: true }, 'until-victory': { type: 'boolean' },
    host: { type: 'string', multiple: true }, 'deadline-seconds': string,
    hp: { type: 'string', multiple: true }, help: { type: 'boolean', short: 'h' },
  } });
  if (v.help) { console.log(help); return; }
  for (const path of [v.json, v.compare, ...(v.merge ?? [])]) if (path !== undefined && !path.trim()) throw new Error('报告路径不能为空');
  if (v.json && [v.compare, ...(v.merge ?? [])].some(p => p !== undefined && resolve(v.json!) === resolve(p))) {
    throw new Error('请分别指定基线、输入分片和输出文件');
  }
  if (v.merge) {
    if (Object.keys(v).some(key => !['merge', 'json', 'compare'].includes(key))) throw new Error('--merge 只接受输入文件、--json 和 --compare');
    const merged = await mergeShardFiles(v.merge);
    console.log(`[sim:batch] 完整合并 ${merged.fixture.matches} 局：${JSON.stringify(merged.summary.counts)}`);
    printOutcomes(merged.fixture.mode, merged.summary, merged.fixture.matches);
    if (v.compare) {
      const differences = compareBatch(await readBatchBaseline(v.compare, merged.fixture), merged);
      console.log(differences.join('\n') || '与基线一致（汇总与逐局结果指纹）。');
    }
    if (v.json) { await saveBatchReport(v.json, merged); console.log('已保存 ' + resolve(v.json)); }
    return;
  }
  const mode = v.mode ?? 'skirmish';
  if (mode !== 'skirmish' && mode !== 'engine' && mode !== 'rts') throw new Error('未知模式 ' + mode);
  const untilVictory = v['until-victory'];
  if (untilVictory && mode !== 'rts') throw new Error('--until-victory 仅用于 rts');
  if (mode === 'rts' && (v.units !== undefined || v.budget !== undefined)) throw new Error('--units/--budget 用于小队战');
  if (mode !== 'rts' && (v.civs !== undefined || v.difficulty !== undefined)) throw new Error('--civs/--difficulty 用于 rts');
  if (v.calibrate !== undefined && mode !== 'skirmish') throw new Error('--calibrate 用于 skirmish');
  const matches = integer(v.matches ?? ({ skirmish: '10000', engine: '32', rts: '2' })[mode], 'matches');
  const range = v.shard === undefined ? { start: 0, end: matches } : shardRange(matches, v.shard);
  const localMatches = range.end - range.start;
  if (v.host && !untilVictory) throw new Error('--host 需要 --mode rts --until-victory');
  const deadline = v['deadline-seconds'] === undefined ? undefined : integer(v['deadline-seconds'], 'deadline-seconds', 1, 2147483);
  if (deadline && !untilVictory) throw new Error('--deadline-seconds 仅用于正式终局赛程');
  if (v.shard && v.compare) throw new Error('请在合并完整赛程时用 --compare 对比');
  const calibrateCount = v.calibrate === undefined ? (mode === 'skirmish' ? Math.min(16, localMatches) : 0)
    : integer(v.calibrate, 'calibrate', 0, localMatches);
  const units = pair(v.units ?? 'spearman,knight', 'units');
  const hp = new Map<string, number>();
  for (const setting of v.hp ?? []) {
    const m = /^([\w-]+)=(\d+)$/.exec(setting);
    if (!m || hp.has(m[1]!)) throw new Error('请按 --hp knight=150 指定，每个兵种只能设置一次');
    if (mode !== 'rts' && !units.includes(m[1]!)) throw new Error('生命值覆盖目标未参加本次对阵：' + m[1]);
    hp.set(m[1]!, integer(m[2]!, 'hp'));
  }
  const available = availableParallelism();
  // Small event-driven fixtures cost less than starting another isolate.
  const defaultWorkers = mode === 'skirmish' ? Math.ceil(localMatches / 25000) : localMatches;
  const suggested = Math.min(8, Math.max(1, available - 2), defaultWorkers);
  const requested = v.workers === undefined ? undefined : integer(v.workers, 'workers');
  const hosts = v.host && (await import('./fleet.js')).fleetSlots(v.host, Math.min(requested ?? localMatches, localMatches));
  const config: BatchConfig = {
    mode, matches, units, workers: hosts?.length ?? Math.min(requested ?? suggested, localMatches, available),
    seed: integer(v.seed ?? '202611', 'seed', 0, 0xffffffff),
    ticks: untilVictory && v.ticks === undefined ? null : integer(v.ticks ?? (mode === 'rts' ? '36000' : '800'), 'ticks'),
    untilVictory,
    budget: integer(v.budget ?? '1000', 'budget'), hp: Object.fromEntries(hp),
    civs: pair(v.civs ?? 'aegis_kingdom,steppe_khanate', 'civs'),
    difficulty: AIDifficultySchema.parse(v.difficulty ?? 'standard'),
  };
  const sides = mode === 'rts' ? config.civs : units;
  if (config.ticks !== null && !Number.isSafeInteger(matches * config.ticks)) throw new Error('总模拟 tick 超出安全整数范围');
  const baseline = v.compare ? await readBatchBaseline(v.compare, scheduleConfig(config)) : undefined;
  const sourceDigest = v.shard ? await shardSourceDigest() : undefined;
  const start = performance.now();
  const stop = untilVictory ? '官方胜利' + (config.ticks === null ? '（不限 tick）' : `（保护上限 ${config.ticks} tick）`)
    : `上限 ${config.ticks} tick`;
  let squads;
  if (mode !== 'rts') {
    const { BASE_CONTENT_PACK, ContentRegistry } = await import('@empire/data');
    const { chooseForce } = await import('../force.js');
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    squads = units.map(id => {
      const { def, count, unitCost } = chooseForce(registry, id, config.budget);
      return { id, count, spent: count * unitCost, hp: config.hp[id] ?? def.health!.maxHp };
    });
  }
  const duel = mode === 'skirmish' && squads?.every(s => s.count === 1);
  if (duel && !requested) config.workers = 1;
  console.log(`[sim:batch] ${mode}  A=${sides[0]}  B=${sides[1]}  ${localMatches} 局 / ${Math.ceil(localMatches / 2)} 种子 / ${config.workers} 线程 / ${stop}`);
  if (v.shard) console.log(`分片 ${v.shard}，完整赛程 ${matches} 局，本片全局区间 [${range.start}, ${range.end})`);
  if (squads) {
    console.log(`每方预算 ${config.budget}；` + squads.map(s => `${s.count} × ${s.id}（${s.hp} HP，支出 ${s.spent}）`).join(' vs '));
  }
  if (duel && localMatches > duelLayouts) {
    console.log(`单人对单人：含换边最多 ${duelLayouts} 种开局。相同开局复用本批结果，每局仍按原赛程计分，不能当作独立战况。`);
  }
  if (mode === 'skirmish') console.log('简化平地交战：按单位结算伤害与弹道，省略寻路、碰撞和特殊战技；可用 --calibrate 核对。');
  const fleetHosts = hosts ?? (deadline === undefined ? undefined : Array<string>(config.workers).fill('local'));
  let firstCompletion: { done: number; seconds: number } | undefined;
  const progress = (done: number, active: ActiveMatch | undefined, ticks: number) => {
    const seconds = (performance.now() - start) / 1000;
    if (done && !firstCompletion) firstCompletion = { done, seconds };
    // Startup is paid once. Project remaining games from observed completions after startup.
    const remaining = done === localMatches ? 0 : firstCompletion && done > firstCompletion.done
      ? (localMatches - done) * (seconds - firstCompletion.seconds) / (done - firstCompletion.done) : undefined;
    const eta = remaining === undefined ? '估算中' : `${remaining.toFixed(remaining < 10 ? 1 : 0)} s`;
    const detail = active ? `；运行中 index=${active.index} seed=${active.seed} tick=${active.tick}` : '';
    console.error(`[sim:batch] ${done}/${localMatches} 局（${(100 * done / localMatches).toFixed(1)}%），` +
      `已耗 ${seconds.toFixed(1)} s，ETA ${eta}，${(done / seconds).toFixed(2)} matches/s，${Math.round(ticks / seconds)} ticks/s（已完赛）${detail}`);
  };
  const fleet = fleetHosts && await (await import('./fleet.js')).runFleet(config, range, fleetHosts, progress,
    deadline === undefined ? undefined : start + deadline * 1000);
  const summary = fleet?.summary ?? await runBatch(config, progress, range);
  const elapsed = (performance.now() - start) / 1000;
  checkSummary(summary, localMatches, range.start);
  if (localMatches >= 8) progress(localMatches, undefined, summary.ticks);
  printOutcomes(mode, summary, localMatches);
  const { a, b, draw } = summary.counts;
  const rate = localMatches / elapsed;
  const ticksPerSecond = summary.ticks / elapsed;
  const officialMatches = a + b + draw;
  const officialMatchesPerSecond = officialMatches / elapsed;
  console.log(`批次 ${elapsed.toFixed(3)} s，${rate.toFixed(rate < 1 ? 3 : 1)} matches/s，${Math.round(ticksPerSecond)} ticks/s` +
    (mode === 'rts' ? `，正式结算 ${officialMatchesPerSecond.toPrecision(3)} 局/s。` : '（含规则与线程初始化，另计 CLI 启动和抽查）。'));
  const timing = { workers: config.workers, batchSeconds: elapsed, matchesPerSecond: rate, ticksPerSecond,
    ...(mode === 'rts' && { officialMatches, officialMatchesPerSecond }) };
  const report = { ...batchReport(config, summary), timing, squads,
    ...(fleet && { kernelSha256: fleet.kernelSha256 }), ...(v.shard && { shard: range, sourceDigest }) };
  if (baseline) {
    const diff = compareBatch(baseline, report);
    console.log(diff.length ? diff.join('\n') : '与基线一致（汇总与逐局结果指纹）。');
  }
  if (calibrateCount) {
    const { calibrate } = await import('./calibration.js');
    const calibration = calibrate(config, calibrateCount, range);
    const { a: errorA, b: errorB } = calibration.meanAbsoluteRemainingError;
    if (calibration.oppositeWinners) console.log(`注意：${calibration.oppositeWinners} 个抽样局中两种模型给出了相反的获胜方；请用 engine 核实该参数。`);
    console.log(`真实引擎对照：${calibration.matchingOutcomes}/${calibration.sampled} 局结局类别一致；平均生还人数绝对偏差 A ${errorA.toFixed(2)} / B ${errorB.toFixed(2)}。`);
    for (const example of calibration.examples) {
      console.log(`  seed=${example.seed} A在${example.aWest ? '西' : '东'} 快模 ${example.skirmish.outcome} ${example.skirmish.aRemaining}:${example.skirmish.bRemaining} / 引擎 ${example.engine.outcome} ${example.engine.aRemaining}:${example.engine.bRemaining}`);
    }
    Object.assign(report, { calibration });
  }
  if (sourceDigest && sourceDigest !== await shardSourceDigest()) throw new Error('运行期间仿真源码发生变动，本分片应重跑');
  if (v.json) { await saveBatchReport(v.json, report); console.log('已保存 ' + resolve(v.json)); }
}

main().catch((error: unknown) => {
  console.error('[sim:batch]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
