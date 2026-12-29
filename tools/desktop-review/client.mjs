import { execFile, spawn } from 'node:child_process';
import { once } from 'node:events';
import { existsSync } from 'node:fs';
import { open, stat } from 'node:fs/promises';
import { basename, delimiter, dirname, join } from 'node:path';
import { promisify } from 'node:util';
import { applyProbeDefaults } from './gpu-env.mjs';
import { configureCompiler } from '../../crates/empire-client/src/host/dx12.mjs';

const exec = promisify(execFile);

async function dynamicLibraryPath(exeDir, libraryDir, repo) {
  if (process.platform !== 'win32') return [];
  const directory = libraryDir ?? exeDir;
  if (!existsSync(join(directory, 'bevy_dylib.dll'))) {
    if (libraryDir) throw new Error(`--lib-dir 中缺少 bevy_dylib.dll ${libraryDir}`);
    return [];
  }
  // Use the active compiler for its runtime DLLs, including when rustc is a .cmd shim.
  const { stdout } = await exec(process.env.ComSpec ?? 'cmd.exe', ['/d', '/c', 'rustc --print target-libdir'], {
    cwd: repo, windowsHide: true, timeout: 10_000,
  });
  return [directory, join(directory, 'deps'), stdout.trim()];
}

export async function prepareClient({ executable, assets, libraryDir, backend, repo }) {
  if (!(await stat(executable)).isFile()) throw new Error(`客户端程序不存在 ${executable}`);
  if (basename(assets).toLowerCase() !== 'assets' || !(await stat(assets)).isDirectory()) {
    throw new Error(`--asset-root 应指向实际的 assets 目录，收到 ${assets}`);
  }
  const exeDir = dirname(executable);
  const pathKey = Object.keys(process.env).find(key => key.toUpperCase() === 'PATH') ?? 'PATH';
  const libraries = await dynamicLibraryPath(exeDir, libraryDir, repo);
  const cwd = dirname(assets);
  const env = Object.fromEntries(Object.entries(process.env)
    .filter(([key]) => key.toUpperCase() !== 'WGPU_BACKEND')
    .filter(([key]) => !/^EMPIRE_(?:LAB_|SLICE_|REVIEW_|SHOT_|CAMERA_|WEBVIEW2_|STARTUP_|SCENE$|LOOK$|FAKE_UNITS$|MATCH_CONFIG$|CONTENT_REGISTRY$)/iu.test(key)));
  const client = {
    executable, cwd, backend,
    env: {
      ...env,
      [pathKey]: [...new Set([...libraries, exeDir, env[pathKey]].filter(Boolean))].join(delimiter),
      BEVY_ASSET_ROOT: cwd,
      WGPU_BACKEND: backend,
      RUST_LOG: 'warn,empire_client::render=info',
      NO_COLOR: '1',
    },
  };
  applyProbeDefaults(client.env);
  configureCompiler(client.env, exeDir, cwd);
  return client;
}

export async function runClient(client, settings, log, timeoutMs) {
  const output = await open(log, 'wx');
  let child, timeout, reason;
  const stop = message => {
    reason ||= message;
    child?.kill();
  };
  const interrupt = () => stop('运行被中断');
  try {
    child = spawn(client.executable, ['--backend', client.backend, '--windowed'], {
      cwd: client.cwd,
      env: { ...client.env, ...settings },
      windowsHide: true,
      stdio: ['ignore', output.fd, output.fd],
    });
    timeout = setTimeout(() => stop(`运行超过 ${timeoutMs / 1000} 秒`), timeoutMs);
    for (const signal of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.once(signal, interrupt);
    const [code, signal] = await once(child, 'close');
    if (reason || code !== 0) throw new Error(reason ?? `客户端提前退出（${signal ?? code}）`);
  } catch (error) {
    throw new Error(`${error.message}。日志 ${log}`, { cause: error });
  } finally {
    clearTimeout(timeout);
    for (const signal of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.removeListener(signal, interrupt);
    if (child && child.exitCode === null && child.signalCode === null) child.kill();
    await output.close();
  }
}
