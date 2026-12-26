import { availableParallelism } from 'node:os';
import { parseArgs } from 'node:util';
import { fileURLToPath } from 'node:url';
import { existsSync, mkdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from 'node:fs';
import { gunzipSync, gzipSync } from 'node:zlib';
import { join, resolve } from 'node:path';
import { inspect, queueInspection, pool, runCase } from './native.mjs';
import { simulation } from '../../job-lock/native.mjs';
import { prepared } from '../prepared.mjs';
import { queueJob } from '../../job-lock/run.mjs';
import { duels, experiments, fixOrders, sampleRate, sha, validateBase } from './cases.mjs';
import { summarize, time, compare, series, reason } from './audit.mjs';
import { withFord } from './ford.mjs';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const help = [
  '演武台 · 桌面版原生规则 / 单局单线程 / 最多八局并行',
  '离线批测可选 --prepared 竞技场固定版目录（跳过构建）；--trial-pack 文件.json 用完整桌面包试调。实机 --at 不使用这些选项。',
  'pnpm sim:lab                                         黑林、双河各换边 1 次，跑开局 5 分钟',
  'pnpm sim:lab ford --verify                            风磨渡七种打法 + 逐局指令回放',
  'pnpm sim:lab duel --map blackwood_pass --seeds 3 --save old',
  'pnpm sim:lab duel --civs aegis_kingdom+steppe_khanate,ironforge_guild+crescent_sultanate --levels hard,standard    2v2 整队换边',
  'pnpm sim:lab duel --map blackwood_pass --seeds 3 --against old',
  'pnpm sim:lab --trace --save before                   保存基线和真实双方指令',
  'pnpm sim:lab --fixed before --against before          关闭自主决策，只比较规则',
  'pnpm sim:lab ford --case escort --at 02:40             在实机暂停打开该时刻',
  'pnpm sim:lab ford --case assault --at 420 --shot bridge.png --focus 46,61 --zoom 15',
  '          --at 可加 --view 玩家ID（仅离线全 AI；保留该席迷雾，默认首席）',
  'pnpm sim:lab custom --config match.json --registry registry.json --tape manual.json',
  'pnpm sim:lab resume --config battle.empire-lab --ticks 600    续打、重存并核验后半程每一步',
  '单局 / 续打加 --snapshot 路径.empire-lab 留下终点镜像；不覆盖文件。脚本局须先跑完外部指令。',
  '',
  '公共选项：--ticks N（20 tick/s） --interval N（位置采样间隔） --workers 1..8 --out 目录',
  '          --case id[,id] --verify（回放） --repeat（复跑 AI） --trace（另存压缩指令）',
  '          --save 名字（保存精简基线） --against 名字或.json --strict（对照不同则失败）',
  '          --profile（按阶段计时、定位最慢 tick） --fixed 基线名或指令带 .gz',
  '          --no-html（批量仅写摘要） --check（有明确失效护卫或未执行完的指令带则失败）',
  '续打加 --trace：仅录这一段的指令和轨迹，按 --interval 采样，滚动写到 --out 下的 resume.json.gz。',
  '普通地图：--seed 1207 --seeds 1 --map id[,id] --civs A,B --levels standard,hard',
  '          duel --endgame（1 对 1；附商路、攻城、谈判证据，支持 --fixed 复盘）',
  '风磨渡：idle archers assault cart escort recall dual ；依赖 LivingWard 开局，可指定 --config 和 --registry。',
  '实机 --at 需要已有调试版客户端。--shot 后台取景，仅含引擎层。默认只滚动更新一份报告。',
].join('\n');

const flags = ['help','profile','verify','repeat','trace','endgame','strict','no-html','check'];
const values = ['ticks','interval','workers','case','out','against','save','seed','seeds','map',
  'civs','levels','fixed','opening','at','shot','zoom','focus','view','config','registry','tape','snapshot','prepared','trial-pack'];
const positive = (s, low, high, name) => {
  if (!/^\d+$/.test(s) || +s < low || +s > high) throw Error(name + ' 需要 ' + low + '..' + high + ' 范围内的整数');
  return +s;
};

export function options(args) {
  const parser = Object.fromEntries([...flags.map(k => [k, { type: 'boolean' }]),
    ...values.map(k => [k, { type: 'string' }])]);
  parser.help.short = 'h';
  const { values: opts, positionals } = parseArgs({ args, allowPositionals: true, options: parser });
  opts.mode = positionals[0] ?? 'quick';
  if (opts.help) return opts;
  if (opts.prepared === '' || opts['trial-pack'] === '') throw Error('固定版和试调包需要有效路径');
  if (opts['trial-pack'] && (opts.registry || opts.mode === 'ford' || opts.at != null)) {
    throw Error('--trial-pack 使用桌面基础注册表；不能与自定义注册表、渡口剧本或客户端取景混用');
  }
  if (opts.prepared && opts.at != null) {
    throw Error('--prepared 只固定离线竞技场，不包含对应客户端。实机 --at 取景请去掉 --prepared，使用当前工作区。');
  }
  if (opts.snapshot != null) {
    if (!opts.snapshot.endsWith('.empire-lab') || opts.at != null || opts.fixed != null)
      throw Error('--snapshot 需要单局或续打的 .empire-lab 新路径，不能与 --at、--fixed 合用');
    opts.snapshot=resolve(opts.snapshot);
    if (opts.config && opts.snapshot===resolve(opts.config)) throw Error('请另选路径，不能覆盖开局文件');
  }
  if (opts.mode === 'resume') {
    if (positionals.length !== 1 || !opts.config?.endsWith('.empire-lab') ||
        Object.keys(opts).some(k=>!['mode','ticks','config','registry','snapshot','trace','out','interval','prepared','trial-pack'].includes(k))) {
      throw Error('resume 需要 --config 对局.empire-lab，可选 --ticks、--registry、--snapshot 和 --trace；不读取玩家存档槽');
    }
    opts.ticks=positive(opts.ticks ?? 600,2,2_000_000,'--ticks');
    if (opts.trace) {
      opts.interval=positive(opts.interval ?? Math.max(20,Math.ceil(opts.ticks/180)),1,2_000_000,'--interval');
      opts.out=resolve(opts.out ?? join(root,'tmp/sim-lab'));
    } else if (opts.out!=null || opts.interval!=null) {
      throw Error('续打保存轨迹需同时使用 --trace');
    }
    return opts;
  }
  if (positionals.length > 1 || !['quick', 'ford', 'duel', 'custom'].includes(opts.mode)) throw Error(help);
  if (opts.mode === 'custom' && !opts.config) throw Error('custom 需要 --config');
  if (opts.endgame && (opts.mode !== 'duel' || opts.civs?.includes('+') || opts.at != null))
    throw Error('--endgame 用于 1 对 1 duel 批次，不能与 --at 合用');
  if (!['custom','ford'].includes(opts.mode) && opts.config) throw Error('使用 custom --config 指定开局');
  if (opts.mode !== 'custom' && opts.tape) throw Error('使用 custom --tape 指定外部指令');
  if (['custom','ford'].includes(opts.mode) && ['civs','map','levels','seed','seeds'].some(k => k in opts))
    throw Error('该模式的地图、种子和玩家由开局文档决定');
  if (opts.strict && !opts.against) throw Error('--strict 需要 --against');
  if (opts.fixed && !/^[a-zA-Z0-9_-]+$/.test(opts.fixed) && !opts.fixed.endsWith('.gz')) throw Error('--fixed 指定基线名或指令带 .gz');
  if (opts.save && !/^[a-zA-Z0-9_-]+$/.test(opts.save)) throw Error('基线名称限字母、数字、横杠和下划线');
  if ((opts.shot || opts.focus || opts.zoom || opts.opening || opts.view != null) && opts.at == null) throw Error('取景参数需要 --at');
  if (opts.view != null) opts.view=positive(opts.view,0,2147483647,'--view');
  if (opts.opening != null) opts.opening=positive(opts.opening,0,4294967295,'--opening');
  if (opts.focus && !/^\d+(?:\.\d+)?,\d+(?:\.\d+)?$/.test(opts.focus)) throw Error('--focus 使用 x,y');
  if (opts.zoom && !(Number.isFinite(+opts.zoom) && +opts.zoom>0)) throw Error('--zoom 必须为正');
  if (opts.shot && !/\.png$/i.test(opts.shot)) throw Error('后台取景请使用 .png 扩展名');
  if (opts.at != null) {
    const clock = /^(\d+):([0-5]\d)$/.exec(opts.at);
    opts.at = positive(clock ? (+clock[1] * 60 + +clock[2]) * 20 : opts.at, 0, 2_000_000, '--at');
    if (['ticks','profile','against','save','trace','check','repeat','interval'].some(k => k in opts))
      throw Error('--at 只检查单个时刻，不能与批测参数合用');
  }
  const ticks = { quick:6000, duel:72000, ford:9400, custom:12000 };
  opts.explicitTicks = opts.ticks!=null;
  opts.explicitInterval = opts.interval!=null;
  opts.ticks = positive(opts.ticks ?? ticks[opts.mode], 1, 2_000_000, '--ticks');
  opts.seeds = positive(opts.seeds ?? 1, 1, 128, '--seeds');
  opts.seed = positive(opts.seed ?? 1207, 0, 2147483647, '--seed');
  opts.interval = positive(opts.interval ?? Math.max(50, Math.ceil(opts.ticks / 180)), 1, 2_000_000, '--interval');
  opts.workers = positive(opts.workers ?? Math.min(6, availableParallelism()), 1, 8, '--workers');
  opts.out = resolve(opts.out ?? join(root, 'tmp/sim-lab'));
  return opts;
}

function atomic(file, data) {
  const temp = file + '.new-' + process.pid;
  try {
    writeFileSync(temp, data);
    renameSync(temp, file);
    return Buffer.byteLength(data);
  } finally {
    if (existsSync(temp)) unlinkSync(temp);
  }
}

export function reportHTML(report) {
  const template = readFileSync(new URL('viewer.html', import.meta.url), 'utf8');
  // Full checkpoints and counters stay in the machine report. Do not
  // duplicate them (or the entire AI tape) in the offline viewer.
  const rows = report.rows?.map(({checksums,totals,commands,rejections,...row})=>row);
  const payload = gzipSync(JSON.stringify({ ...report, rows }), { level: 3 }).toString('base64');
  const script = name => readFileSync(new URL(name, import.meta.url), 'utf8');
  return template.replace('@@LAB_REPORT@@', payload)
    .replace('@@MAP_JS@@', () => script('map.mjs'))
    .replace('@@CONTROLS_JS@@', () => script('controls.mjs'));
}

function comparable(data) {
  return JSON.stringify([data.opening, data.hash, data.ticks, data.checksums, data.orders, data.endgame]);
}

export function validateSnapshot(opts, jobs) {
  if (!opts.snapshot) return;
  if (jobs.length !== 1) throw Error('--snapshot 一次只能保存一局；请使用 --case 指定');
  // A save at N has processed [0, N). AI lives in the engine; a scenario's
  // external commands live only in this runner and cannot follow the image.
  const { id, input: { tape, ticks } } = jobs[0];
  const next = tape.find(batch => batch.tick >= ticks);
  if (!next) return;
  const end = tape.at(-1).tick + 1;
  const advice = end <= 2_000_000 ? '请至少运行到 --ticks ' + end + ' 再保存。' : '请先缩短指令带。';
  throw Error(id + '：--snapshot 不保存待执行的外部指令，下一批在 tick ' + next.tick + '。' +
    advice + '只看此刻的画面，请单独使用 --at ' + ticks + '。');
}

async function main(opts, tools) {
  const start = performance.now();
  if (opts.snapshot && existsSync(opts.snapshot)) throw Error('镜像已存在，不会覆盖：'+opts.snapshot);
  const { queueMs } = tools;
  if (opts.prepared) console.log('固定竞技场 ' + tools.engine.slice(0, 12));
  // Earlier pins lack a registry digest. Keep them usable without treating
  // an edited checkout as their embedded base, or equating unrelated builds.
  if (opts.prepared || opts['trial-pack']) {
    opts.embeddedRegistry = tools.registrySha256 ?? 'engine:' + tools.engine;
  }
  if (opts['trial-pack']) {
    // A concurrent edit must not split a mirrored pair or its autonomous repeat.
    opts.trialPack = JSON.parse(readFileSync(opts['trial-pack'], 'utf8').replace(/^\uFEFF/, ''));
    if (opts.trialPack?.id !== 'desktop') throw Error('--trial-pack 需要完整的桌面包');
  }
  if (opts.mode === 'resume') {
    const input={resume:resolve(opts.config), ticks:opts.ticks, interval:opts.interval ?? 0, trace:!!opts.trace, image:opts.snapshot};
    if (opts.registry) input.registry=resolve(opts.registry);
    if (opts.trialPack) input.trialPack = opts.trialPack;
    if (!existsSync(input.resume)) throw Error('找不到实验存档：'+input.resume);
    const result=await runCase(tools.binary,input);
    if (opts.trace) {
      mkdirSync(opts.out,{recursive:true});
      const path=join(opts.out,'resume.json.gz');
      const {log,orders,...summary}=result;
      atomic(path,gzipSync(JSON.stringify(result)));
      console.log(JSON.stringify({...summary,trace:path,frames:log.frames.length,batches:orders.length}));
    } else console.log(JSON.stringify(result));
    console.log('恢复 '+result.initialTick+' → 重存 '+result.resavedTick+' → 终点 '+result.tick+
      (result.checkedTicks ? ' · 后半程逐 tick 核对指令和哈希 '+result.checkedTicks+' 次' : ' · 已重载，无后续 tick 可比对')+
      ' · 拒单 '+result.rejected+' 次'+(result.complete?'（对局结束）':'')+
      ' · 排队 '+queueMs+' ms / 构建 '+tools.buildMs+' ms / 执行 '+Math.round(performance.now()-start)+' ms');
    return;
  }
  const out = opts.out;
  const named = name => join(out, 'baseline-' + name + '.json');
  let base;
  if (opts.against) {
    const plain = named(opts.against), packed = plain+'.gz';
    const path = /\.json(\.gz)?$/i.test(opts.against) ? resolve(opts.against) :
      existsSync(packed) ? packed : plain;
    const bytes=readFileSync(path);
    base=JSON.parse(path.endsWith('.gz') ? gunzipSync(bytes) : bytes);
  }
  const compact = opts['no-html'];
  const name = compact ? 'batch' : 'latest';
  const orderFile = label => join(out, (label ? 'baseline-' + label : name) + '.orders.json.gz');
  const fixed = opts.fixed && (opts.fixed.endsWith('.gz')?resolve(opts.fixed):orderFile(opts.fixed));
  if (opts.trace && fixed === orderFile(opts.save)) throw Error('不能覆盖正在读取的指令带');
  if (opts.save && (existsSync(named(opts.save)) || existsSync(named(opts.save)+'.gz') || existsSync(orderFile(opts.save)))) throw Error('该基线已存在，请换名：' + opts.save);
  mkdirSync(out, { recursive: true });
  const recordings = fixed && JSON.parse(gunzipSync(readFileSync(fixed)));
  if (recordings && !opts.explicitTicks && recordings[0]?.limit!=null) {
    opts.ticks=positive(recordings[0].limit,1,2_000_000,'录制上限');
    if (!opts.explicitInterval) opts.interval=Math.max(50,Math.ceil(opts.ticks/180));
  }
  const run = input => runCase(tools.binary, input);
  const planned = await experiments(root, opts, run);
  const jobs = fixed ? fixOrders(planned, recordings, opts.at) : planned;
  if (opts.at != null) {
    if (jobs.length !== 1) throw Error('用 --case 选一局：' + jobs.map(j => j.id).join(', '));
    return inspect(root, tools.target, out, jobs[0], opts, run);
  }
  validateSnapshot(opts, jobs);
  if (base) for (const job of jobs) validateBase(job,base);
  const interval=sampleRate(opts,jobs);
  const workers = Math.min(opts.workers, jobs.length);
  const batch = performance.now();
  console.log('演武台 · ' + (fixed?'固定双方指令 · ':'') + jobs.length + ' 局 / ' + workers + ' 线程 · ' + opts.ticks + ' tick 上限');
  const rows = await pool(jobs, workers, async job => {
    const request = { ...job.input, profile:!!opts.profile, interval, trace: opts.trace || opts.repeat, endgame:opts.endgame };
    const data = await run({ ...request, image: opts.snapshot });
    if (fixed && data.opening !== job.expectedOpening) throw Error(job.id+'：实际开局哈希已变');
    if (opts.repeat) {
      const again = await run({ ...request, interval: 0, verify: false, profile:false });
      if (comparable(data) !== comparable(again)) throw Error(job.id + ' 自主复跑结果不一致');
    }
    const summary = summarize(job, data);
    if (opts.endgame) summary.endgame = data.endgame;
    if (opts.trace) summary.recording={digest:sha(JSON.stringify(data.orders)),ticks:data.ticks};
    if (data.profile) {
      const p=summary.profile=data.profile;
      const costs=p.stages.slice(0,4).map(c=>c.stage+' '+c.percent+'%').join(' · ');
      console.log(job.id+'  引擎 '+Math.round(p.engineNs/1e6)+' ms / 观察 '+Math.round(p.observationNs/1e6)+' ms  '+costs);
    }
    if (base) summary.comparison = compare(summary, base);
    const diff = summary.comparison;
    console.log('  ' + job.id + '  ' + time(data.ticks) + '  ' + summary.outcome + '  ' +
      summary.diagnosis.join('；') + (diff ? '  ← ' + diff.outcome + ' ' + time(diff.ticks) +
        (diff.divergedAt != null ? ' · 首个不同的校验点 ' + diff.divergedAt : '') : ''));
    return { summary, log: compact ? undefined : data.log, orders: opts.trace ? data.orders : undefined };
  });
  const simMs = Math.round(performance.now() - batch);
  const timing = { queueMs, buildMs:tools.buildMs, simMs, workers };
  const report = {
    schema:1, mode:opts.mode, fixed:!!fixed, engine:tools.engine, timing, verified:!!opts.verify, repeated:!!opts.repeat,
    trialPackSha256: opts.trialPack && sha(JSON.stringify(opts.trialPack)),
    rows:rows.map(r => r.summary),
  };
  report.series = series(report.rows);
  const table = report.series;
  if (table) {
    const pairs = table.civs.map((c,i)=>c+'/'+table.levels[i]+' '+table.wins[i]+' 胜');
    const routes = Object.entries(table.routes).map(([r,n])=>(reason[r]??r)+' '+n).join('、');
    console.log('换边 '+table.pairs+' 对 · '+pairs.join(' / ')+' · 未决 '+table.pending+' · 平局 '+
      table.draws+' · 出生位胜场 '+table.seatWins.join(':')+(routes?' · '+routes:''));
  }
  const json = JSON.stringify(report);
  let rolling = 0, kept = 0;
  if (opts.trace) {
    const traces = rows.map(({summary:r, orders})=>({id:r.id, fingerprint:r.fingerprint,
      opening:r.opening, hash:r.hash, limit:r.limit, ...r.recording, tape:orders}));
    const bytes = atomic(orderFile(opts.save),gzipSync(JSON.stringify(traces)));
    if (opts.save) kept += bytes; else rolling += bytes;
    console.log('压缩指令带：'+orderFile(opts.save));
  }
  if (opts.save) kept += atomic(named(opts.save)+'.gz', gzipSync(json));
  if (!compact) rolling += atomic(join(out, name + '.html'), reportHTML({ ...report, logs:rows.map(r => r.log) }));
  rolling += atomic(join(out, name + '.json'), json);
  const total = report.rows.reduce((sum, row) => sum + row.ticks, 0);
  const checks = report.rows.reduce((sum, row) => sum + (row.verification?.checkpointCount ?? 0), 0);
  console.log('共 ' + total + ' tick · 排队及调度 ' + queueMs + ' ms / 构建 ' + tools.buildMs +
    ' ms / 对局与校验 ' + simMs + ' ms / 执行合计 ' + Math.round(performance.now() - start + tools.buildMs) + ' ms' +
    (opts.verify ? ' · 回放通过 ' + checks + ' 个校验点及终局' : '') + (opts.repeat ? ' · 独立重跑一致' : ''));
  const size = n => n < 1048576 ? (n/1024).toFixed(1)+' KiB' : (n/1048576).toFixed(2)+' MiB';
  console.log('本轮写入 · 滚动覆盖 '+size(rolling)+(kept?' · 命名留存 '+size(kept):' · 无新增基线'));
  console.log(join(out, name + (compact ? '.json' : '.html')));
  if (opts.strict && report.rows.some(r => !r.comparison.same || r.comparison.divergedAt !== null))
    throw Error('严格对照未通过，详见战报');
  if (opts.check && report.rows.some(r => r.invalid || r.unreached))
    throw Error('存在失效护卫或未执行完的指令带');
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const opts = options(process.argv.slice(2));
    if (opts.help) console.log(help);
    else await withFord(root,opts,async () => {
      if (!process.env.EMPIRE_JOB_LOCK_LEASE && (opts.at != null || opts.profile)) {
        // Profile on a quiet machine. --at also reads the existing client in
        // target/debug; keep it stable until handoff, not while inspecting.
        const queue = () => queueJob('sim-lab', [process.execPath, ...process.argv.slice(1)], { exclusive: true });
        process.exitCode = opts.at != null && !opts.shot ? await queueInspection(root,opts,queue) : await queue();
        return;
      }
      const games = ['custom', 'resume'].includes(opts.mode) ? 1 : opts.case ? opts.case.split(',').length
        : opts.mode === 'ford' ? opts.workers : duels(opts).length;
      const code = await simulation('sim-lab', opts.prepared ? null : 'arena', {
        threads: Math.min(opts.workers ?? 1, games), outputs: [opts.out, opts.snapshot].filter(Boolean),
      }, built => main(opts, opts.prepared ? { ...built, ...prepared(root, opts.prepared) } : built));
      if (code) process.exitCode = code;
    });
  } catch (e) {
    console.error('演武台：' + e.message);
    process.exitCode = 1;
  }
}
