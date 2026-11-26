import { execFile, spawnSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { constants } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import { scanWorkspace, summarizeChanges, summarizeManifest, summarizeVisual } from './status.js';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const exec = promisify(execFile);
const seconds = (start: number) => ((performance.now() - start) / 1000).toFixed(2);

async function showChanges() {
  const { stdout } = await exec('git', ['--no-optional-locks', 'status', '--porcelain=v1', '-z', '--untracked-files=all'], {
    cwd: root, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024, windowsHide: true,
  });
  const { files, groups } = summarizeChanges(stdout);
  console.log(files ? `工作区有改动 · 共 ${files} 个文件` : '工作区干净 · 0 个改动文件');
  console.table(groups.map(g => ({
    分区: g.area, 文件: g.files, 暂存: g.staged, 未暂存: g.unstaged, 未跟踪: g.untracked, 冲突: g.conflicted,
  })));
}

async function readJson(relativePath: string): Promise<unknown> {
  return JSON.parse(await readFile(join(root, relativePath), 'utf8'));
}

async function visualStatus(): Promise<string> {
  try {
    return summarizeVisual(await readJson('tools/qa-visual/out/report.json'));
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') {
      return '尚无报告（首次运行 pnpm qa:visual 后生成）';
    }
    throw error;
  }
}

function runFast(): number {
  const start = performance.now();
  const windows = process.platform === 'win32';
  const result = spawnSync(windows ? 'cmd.exe' : 'pnpm', windows ? ['/d', '/c', 'pnpm verify:fast'] : ['verify:fast'], {
    cwd: root, stdio: 'inherit', windowsHide: true,
  });
  if (result.error) console.error(result.error.message);
  const exitCode = result.status ?? (result.signal ? 128 + constants.signals[result.signal] : 1);
  console.log(`verify:fast · ${exitCode === 0 ? '绿灯' : '红灯'} · ${seconds(start)} 秒 · 退出码 ${exitCode}`);
  return exitCode;
}

async function main() {
  const start = performance.now();
  const { values } = parseArgs({ options: { fast: { type: 'boolean' }, help: { type: 'boolean', short: 'h' } } });
  if (values.help) {
    console.log('pnpm squad:status [--fast]\n显示工作区改动、资产清单、视觉报告、超过 800 行的源码与疑似遗留的临时目录。--fast 同时运行 pnpm verify:fast。');
    return;
  }
  const [git, manifest, visual, hygiene] = await Promise.allSettled([
    showChanges(), readJson('packages/client/public/assets/manifest.json').then(summarizeManifest), visualStatus(), scanWorkspace(root),
  ]);
  for (const [label, result] of [['Git', git], ['资产清单', manifest], ['视觉巡检', visual], ['源码与目录', hygiene]] as const) {
    if (result.status === 'rejected') {
      console.error(`${label}读取失败 · ${result.reason instanceof Error ? result.reason.message : String(result.reason)}`);
      process.exitCode = 1;
    } else if (typeof result.value === 'string') console.log(`${label} · ${result.value}`);
  }
  if (values.fast) {
    const code = runFast();
    if (code) process.exitCode = code;
  }
  console.log(`体检总耗时 ${seconds(start)} 秒`);
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
