import { spawn } from 'node:child_process';
import type { Readable, Writable } from 'node:stream';
import { renderDiagnostics } from './render-diagnostics.js';

export function isAppPage(candidate: string, origin: string): boolean {
  if (!URL.canParse(candidate)) return false;
  const location = new URL(candidate);
  return location.protocol === 'http:' && location.origin === origin;
}

/** Track the app page over Chromium's private inherited pipes, even if Edge keeps background windows alive. */
export function runAppWindow(browser: string, url: string, profile: string): Promise<void> {
  const origin = new URL(url).origin;
  const child = spawn(browser, [`--app=${url}`, `--user-data-dir=${profile}`, '--remote-debugging-pipe',
    '--no-first-run', '--no-default-browser-check', '--disable-sync', '--disable-extensions',
    '--disable-background-mode', '--disable-features=msEdgeFirstSyncOnFirstRun,msCombinedSyncSignIn'],
  { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const commands = child.stdio[3] as Writable;
  const events = child.stdio[4] as Readable;
  const send = (command: object) => commands.write(JSON.stringify(command) + '\0');
  const diagnostics = renderDiagnostics(profile, origin, send);
  return new Promise<void>((resolve, reject) => {
    let target: string | undefined;
    let shutdown: NodeJS.Timeout | undefined;
    let buffer = '';
    const finish = (error?: Error) => {
      clearTimeout(shutdown);
      diagnostics.stop();
      process.off('SIGINT', stop);
      process.off('SIGTERM', stop);
      events.destroy();
      commands.destroy();
      child.unref();
      if (error) reject(error);
      else resolve();
    };
    const stop = () => {
      if (shutdown) return;
      // Give this dedicated browser time to flush IndexedDB and profile preferences.
      shutdown = setTimeout(() => { child.kill(); finish(); }, 2500);
      diagnostics.stop();
      send({ id: 2, method: 'Browser.close' });
    };
    process.once('SIGINT', stop);
    process.once('SIGTERM', stop);
    child.once('error', finish);
    child.once('exit', code => {
      if (shutdown || (code === 0 && target)) finish();
      else finish(new Error(`桌面窗口未正常运行（退出码 ${code}）。`));
    });
    const pipeError = (error: Error) => {
      if (!shutdown) child.kill();
      finish(shutdown ? undefined : error);
    };
    commands.on('error', pipeError);
    events.on('error', pipeError);
    events.setEncoding('utf8');
    events.on('data', (chunk: string) => {
      buffer += chunk;
      let end: number;
      while ((end = buffer.indexOf('\0')) >= 0) {
        const event = JSON.parse(buffer.slice(0, end));
        buffer = buffer.slice(end + 1);
        diagnostics.onReply(event);
        const info = event.params?.targetInfo;
        // A dedicated profile may report about:blank first and the redirected app URL later.
        if (!shutdown && !target && info?.type === 'page' && isAppPage(info.url, origin)) {
          target = info.targetId;
          if (target) diagnostics.attach(target);
        }
        if (event.method === 'Target.targetDestroyed' && target && event.params.targetId === target) stop();
      }
    });
    send({ id: 1, method: 'Target.setDiscoverTargets', params: {
      discover: true, filter: [{ type: 'page' }, { exclude: true }],
    } });
  });
}
