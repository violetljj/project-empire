import { access, mkdir } from 'node:fs/promises';
import { homedir, networkInterfaces } from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { ensureClientBuild } from './client-build.js';
import { runAppWindow } from './app-window.js';

const defaultPort = 18787;

export async function startDesktopHost(staticDir: string, preferredPort = defaultPort, host = '0.0.0.0') {
  if (!Number.isInteger(preferredPort) || preferredPort < 0 || preferredPort > 65535) {
    throw new Error('端口必须为 0 至 65535 的整数。');
  }
  await access(path.join(staticDir, 'index.html'));
  // A fresh checkout builds the workspace packages before loading the relay's compiled contracts.
  const { createMpServer } = await import('../../mp-server/src/server.js');
  for (let port = preferredPort; port <= 65535; port++) {
    const server = createMpServer({ staticDir });
    try {
      const bound = await server.listen(port, host);
      return { port: bound, url: `http://127.0.0.1:${bound}/`, close: () => server.close() };
    } catch (error) {
      const code = (error as NodeJS.ErrnoException).code;
      // Windows reports an exclusive or reserved port as EACCES instead of EADDRINUSE.
      if (port === 0 || !(code === 'EADDRINUSE' || (process.platform === 'win32' && code === 'EACCES'))) throw error;
    }
  }
  throw new Error('没有可用的桌面游戏端口。');
}

async function findBrowser(): Promise<string> {
  const bases = [process.env['ProgramFiles(x86)'], process.env.ProgramFiles, process.env.LOCALAPPDATA];
  for (const executable of ['Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe']) {
    for (const base of bases) {
      if (!base) continue;
      const file = path.join(base, executable);
      if (await access(file).then(() => true, () => false)) return file;
    }
  }
  throw new Error('未找到 Microsoft Edge 或 Google Chrome，请安装后重新启动。');
}

export async function launchDesktop(): Promise<void> {
  if (process.platform !== 'win32') throw new Error('桌面窗口启动器需要 Windows。');
  const { values } = parseArgs({ options: {
    port: { type: 'string', default: String(defaultPort) }, scenario: { type: 'string' },
  } });
  if (values.scenario !== undefined && !/^[a-z][a-z0-9_]*$/.test(values.scenario)) {
    throw new Error('沙盒场景须使用场景 ID，例如 siege_battle。');
  }
  const entry = fileURLToPath(import.meta.url);
  const browser = await findBrowser();
  const portable = path.basename(entry) === 'launcher.mjs';
  const dist = portable ? path.join(path.dirname(entry), 'dist')
    : await ensureClientBuild(path.resolve(path.dirname(entry), '../../..'));
  const server = await startDesktopHost(dist, Number(values.port));
  try {
    const url = new URL(server.url);
    if (values.scenario) url.searchParams.set('scenario', values.scenario);
    console.log(`本机游戏  ${url.href}\n联机中继  ws://127.0.0.1:${server.port}/mp`);
    const addresses = new Set(Object.values(networkInterfaces()).flat()
      .filter(iface => iface?.family === 'IPv4' && !iface.internal).map(iface => iface!.address));
    for (const address of addresses) console.log(`局域网开黑  http://${address}:${server.port}/`);
    console.log('在游戏内创建房间，让朋友打开上面的局域网地址，再输入六位房间码。');
    console.log('关闭游戏窗口或按 Ctrl+C 结束本次开黑。');
    const local = process.env.LOCALAPPDATA ?? path.join(homedir(), 'AppData/Local');
    // Separate simultaneous hosts while preserving this origin's saves across ordinary launches.
    const profile = path.join(local, 'ProjectEmpire', 'Desktop', `profile-${server.port}`);
    await mkdir(profile, { recursive: true });
    await runAppWindow(browser, url.href, profile);
  } finally { await server.close(); }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  launchDesktop().catch(error => {
    console.error(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  });
}
