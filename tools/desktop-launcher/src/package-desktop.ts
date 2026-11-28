import { build } from 'esbuild';
import { copyFile, lstat, mkdir, mkdtemp, realpath, rename, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { ensureClientBuild } from './client-build.js';

const source = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(source, '../../..');
const batchName = '启动《代号：帝国》.bat';
const artifacts = ['node.exe', 'NODE-LICENSE.txt', 'launcher.mjs', 'dist', batchName];
class RollbackError extends Error {}

async function exists(file: string): Promise<boolean> {
  try { await lstat(file); return true; }
  catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return false;
    throw error;
  }
}

/** Portable Node distributions may not place a license beside the executable. */
export async function stageRuntime(stage: string, runtime: string): Promise<string[]> {
  await copyFile(runtime, path.join(stage, 'node.exe'));
  const license = path.join(path.dirname(runtime), 'LICENSE');
  const hasLicense = await exists(license);
  if (hasLicense) await copyFile(license, path.join(stage, 'NODE-LICENSE.txt'));
  await writeFile(path.join(stage, batchName), [
    '@echo off', 'setlocal', '"%~dp0node.exe" "%~dp0launcher.mjs" %*', 'if errorlevel 1 (pause & exit /b 1)', '',
  ].join('\r\n'), 'ascii');
  return artifacts.filter(name => hasLicense || name !== 'NODE-LICENSE.txt');
}

// Replace only the generated artifacts, keeping the previous build usable on copy/bundle failure.
async function publish(stage: string, output: string, generated: string[]): Promise<void> {
  const backup = path.join(stage, 'previous');
  await mkdir(backup);
  const previous: string[] = [];
  const installed: string[] = [];
  try {
    for (const name of artifacts) {
      const target = path.join(output, name);
      if (!await exists(target)) continue;
      if ((await lstat(target)).isSymbolicLink() || await realpath(target) !== target) {
        throw new Error(`打包目标含有重解析路径：${target}`);
      }
      await rename(target, path.join(backup, name));
      previous.push(name);
    }
    for (const name of generated) {
      await rename(path.join(stage, name), path.join(output, name));
      installed.push(name);
    }
  } catch (error) {
    try {
      for (const name of installed.reverse()) await rename(path.join(output, name), path.join(stage, name));
      for (const name of previous) await rename(path.join(backup, name), path.join(output, name));
    } catch (cause) {
      throw new RollbackError(`还原旧桌面包时遇到文件占用，旧文件保存在 ${backup}`, { cause });
    }
    throw error;
  }
}

export async function packageDesktop(destination?: string): Promise<void> {
  if (process.platform !== 'win32') throw new Error('请在 Windows 上打包，以便随包附带对应架构的 node.exe。');
  const output = destination ?? path.join(await realpath(root), '.desktop-dist');
  await mkdir(output, { recursive: true });
  if ((await lstat(output)).isSymbolicLink() || await realpath(output) !== output) {
    throw new Error('桌面输出目录指向了其他位置。');
  }
  const stage = await mkdtemp(path.join(output, '.build-'));
  let keepBackup = false;
  try {
    await ensureClientBuild(root, true, path.join(stage, 'dist'));
    await build({
      entryPoints: [path.join(source, 'launcher.ts')], outfile: path.join(stage, 'launcher.mjs'),
      bundle: true, packages: 'bundle', platform: 'node', target: 'node22', format: 'esm', legalComments: 'inline',
    });
    const generated = await stageRuntime(stage, await realpath(process.execPath));
    await publish(stage, output, generated);
  } catch (error) {
    keepBackup = error instanceof RollbackError;
    throw error;
  } finally {
    if (!keepBackup && path.dirname(await realpath(stage)) === output) {
      await rm(stage, { recursive: true });
    }
  }
  console.log(`桌面包已生成：${output}\n将整个目录复制到 Windows ${process.arch} 电脑，双击「${batchName}」即可启动。`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) packageDesktop().catch(error => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
