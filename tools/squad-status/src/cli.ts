import { auditDocs } from './docs.js';
import { formatDesktopStatus, readDesktopStatus } from '../../dev-dashboard/desktop.mjs';
import { execFile, spawn } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { constants } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import { formatVisual, formatWorkspace, manifestCounts, scanWorkspaceReport, summarizeChanges, visualCounts, type DesktopOwner } from './status.js';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const exec = promisify(execFile);
const seconds = (start: number) => ((performance.now() - start) / 1000).toFixed(2);

async function readChanges(includePaths: boolean, owner: DesktopOwner) {
  const { stdout } = await exec('git', ['--no-optional-locks', 'status', '--porcelain=v1', '-z', '--untracked-files=all'], {
    cwd: root, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024, windowsHide: true,
  });
  return summarizeChanges(stdout, includePaths, owner);
}

function showChanges({ files, groups, outsideOwner }: ReturnType<typeof summarizeChanges>) {
  console.log(files ? `工作区有改动 · 共 ${files} 个文件` : '工作区干净 · 0 个改动文件');
  console.table(groups.map(g => ({
    分区: g.area, 文件: g.files, 暂存: g.staged, 未暂存: g.unstaged, 未跟踪: g.untracked, 冲突: g.conflicted,
  })));
  for (const { path, owner } of outsideOwner) console.log(`跨分工路径 · ${owner} · ${path}`);
  for (const group of groups) {
    if (group.paths?.length) {
      console.log(`${group.area} · ${group.files} 个改动文件`);
      for (const path of group.paths) console.log('  ' + path);
    }
  }
}

async function readJson(relativePath: string): Promise<unknown> {
  return JSON.parse(await readFile(join(root, relativePath), 'utf8'));
}

async function visualStatus() {
  try {
    return visualCounts(await readJson('tools/qa-visual/out/report.json'));
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') {
      return null;
    }
    throw error;
  }
}

async function runFast(json: boolean): Promise<number> {
  const start = performance.now();
  // Same entry as pnpm verify:fast, without a second pnpm and shell in the process tree.
  const child = spawn(process.execPath, ['--import', 'tsx', 'tools/verify-hub/src/cli.ts', '--mode', 'fast'], {
    cwd: root, stdio: ['inherit', json ? 2 : 1, 2], windowsHide: true,
  });
  const exitCode = await new Promise<number>(resolve => {
    child.once('error', error => { console.error(error.message); resolve(1); });
    child.once('close', (code, signal) => resolve(code ?? (signal ? 128 + constants.signals[signal] : 1)));
  });
  (json ? console.error : console.log)(`verify:fast · ${exitCode === 0 ? '绿灯' : '红灯'} · ${seconds(start)} 秒 · 退出码 ${exitCode}`);
  return exitCode;
}

async function main() {
  const start = performance.now();
  const { values } = parseArgs({ options: {
    docs: { type: 'boolean' }, 'sync-docs': { type: 'boolean' }, fast: { type: 'boolean' }, json: { type: 'boolean' }, files: { type: 'boolean' },
    owner: { type: 'string', default: 'codex' },
    'changed-areas': { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) {
    console.log('pnpm squad:status [--fast] [--json] [--files | --changed-areas] [--owner codex|antigravity]\n显示工作区改动、资产清单、视觉报告与源码告警。--files 列出分区文件及 750–800 行观察项。--owner 对照桌面模块分工。--fast 同时运行 pnpm verify:fast。\n--docs 单独校验导航、工单和清单；--sync-docs 只刷新清单并复检。');
    return;
  }
  const standalone = values.docs || values['sync-docs'];
  function showDocs(report: Awaited<ReturnType<typeof auditDocs>>) {
    console.log('文档 · ' + report.guides + ' 篇已检查 · ' + report.crates + ' 个 crate · '
      + report.commands + ' 个命令 · 活跃 ' + report.active + ' / 归档 ' + report.archived
      + ' · 问题 ' + report.issues.length);
    for (const file of report.changed) console.log('已更新 · ' + file);
    for (const message of report.issues) console.log('  ' + message);
  }
  if (standalone) {
    if (values.fast) throw new Error('文档专用模式不启动 --fast');
    const report = await auditDocs(root, values['sync-docs'], true);
    if (values.json) console.log(JSON.stringify(report));
    else showDocs(report);
    if (report.issues.length) process.exitCode = 1;
    return;
  }
  const includePaths = Boolean(values.files || values['changed-areas']);
  if (values.owner !== 'codex' && values.owner !== 'antigravity') {
    throw new Error('--owner 需要 codex 或 antigravity');
  }
  const fast = values.fast ? runFast(Boolean(values.json)) : undefined;
  const results = await Promise.allSettled([
    readChanges(includePaths, values.owner), readJson('packages/client/public/assets/manifest.json').then(manifestCounts),
    visualStatus(), scanWorkspaceReport(root), auditDocs(root), readDesktopStatus(root),
  ]);
  const errors: string[] = [];
  function section<T>(result: PromiseSettledResult<T>, label: string) {
    if (result.status === 'fulfilled') return result.value;
    const message = `${label}读取失败 · ${result.reason instanceof Error ? result.reason.message : String(result.reason)}`;
    errors.push(message);
    console.error(message);
    process.exitCode = 1;
    return null;
  }
  const changes = section(results[0], 'Git');
  const manifest = section(results[1], '资产清单');
  const visual = section(results[2], '视觉巡检');
  const hygiene = section(results[3], '源码与目录');
  const docs = section(results[4], '文档');
  const desktop = section(results[5], '桌面巡检');
  if (!values.json) {
    if (docs) showDocs(docs);
    if (changes) showChanges(changes);
    if (desktop) {
      console.log('桌面全量巡检 · ' + formatDesktopStatus(desktop.full));
      if (desktop.focused) console.log('桌面定向复测 · ' + formatDesktopStatus(desktop.focused));
    }
    if (manifest) console.log(`浏览器资产清单 · 模型 ${manifest.models} · 贴图 ${manifest.textures} · 图标 ${manifest.icons}`);
    if (results[2].status === 'fulfilled') console.log('浏览器视觉巡检 · ' + (visual ? formatVisual(visual) : '尚无报告（首次运行 pnpm qa:visual 后生成）'));
    if (hygiene) {
      console.log('源码与目录 · ' + formatWorkspace(hygiene));
      if (includePaths) {
        console.log(`临界观察（750–800 行）: ${hygiene.hotspots.length}`);
        for (const file of hygiene.hotspots) console.log(`  ${file.lines} 行 · ${file.path}`);
      }
    }
  }
  if (fast) {
    const code = await fast;
    if (code) process.exitCode = code;
  }
  if (values.json) console.log(JSON.stringify({
    changes, desktop, manifest, visual, docs, largeFiles: hygiene?.largeFiles ?? null, temporaryDirs: hygiene?.temporaryDirs ?? null,
    ...(includePaths && { hotspots: hygiene?.hotspots ?? null }), ...(errors.length && { errors }),
    elapsedMs: Math.round(performance.now() - start),
  }));
  else console.log(`体检总耗时 ${seconds(start)} 秒`);
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
