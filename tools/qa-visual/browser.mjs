import { spawn } from 'node:child_process';
import { access, mkdtemp, readFile, readdir, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { homedir, tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { connectCdp, createPage } from './cdp.mjs';
import { startPerformanceTrace } from './performance-trace.mjs';

const require = createRequire(import.meta.url);
const windows = process.platform === 'win32';
const mac = process.platform === 'darwin';

async function browserCandidates() {
  if (process.env.QA_BROWSER_PATH) return [process.env.QA_BROWSER_PATH];
  const candidates = [];
  for (const name of ['playwright', 'playwright-core', '@playwright/test']) {
    try { candidates.push(require(name).chromium.executablePath()); }
    catch { /* Browser automation is optional in this workspace. */ }
  }
  if (windows) {
    for (const base of [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean)) {
      candidates.push(join(base, 'Google/Chrome/Application/chrome.exe'), join(base, 'Microsoft/Edge/Application/msedge.exe'));
    }
  } else if (mac) {
    for (const base of ['/Applications', join(homedir(), 'Applications')]) {
      candidates.push(join(base, 'Google Chrome.app/Contents/MacOS/Google Chrome'), join(base, 'Microsoft Edge.app/Contents/MacOS/Microsoft Edge'));
    }
  }
  const names = windows ? ['chrome.exe', 'msedge.exe', 'chromium.exe'] : ['google-chrome', 'chromium', 'chromium-browser', 'microsoft-edge'];
  for (const dir of (process.env.PATH || '').split(delimiter).filter(Boolean)) {
    candidates.push(...names.map(name => join(dir, name)));
  }
  const cache = process.env.PLAYWRIGHT_BROWSERS_PATH || (windows
    ? join(process.env.LOCALAPPDATA || homedir(), 'ms-playwright')
    : join(mac ? join(homedir(), 'Library/Caches') : (process.env.XDG_CACHE_HOME || join(homedir(), '.cache')), 'ms-playwright'));
  const installs = (await readdir(cache).catch(() => []))
    .filter(name => /^chromium-\d+$/.test(name))
    .sort((a, b) => Number(b.split('-')[1]) - Number(a.split('-')[1]));
  const binaries = windows ? ['chrome-win64/chrome.exe', 'chrome-win/chrome.exe']
    : mac ? ['chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',
      'chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing', 'chrome-mac/Chromium.app/Contents/MacOS/Chromium']
    : ['chrome-linux64/chrome', 'chrome-linux/chrome'];
  for (const install of installs) candidates.push(...binaries.map(bin => join(cache, install, bin)));
  return [...new Set(candidates)];
}

async function start(executable, adapterLuid) {
  const profile = await mkdtemp(join(tmpdir(), 'empire-visual-'));
  const args = [
    '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-extensions',
    '--disable-background-networking', '--disable-background-timer-throttling',
    '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
    '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=0',
    ...(adapterLuid ? ['--use-angle=d3d11', `--use-adapter-luid=${adapterLuid}`] : []),
    `--user-data-dir=${profile}`, 'about:blank',
  ];
  const child = spawn(executable, args, { windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] });
  let stderr = '';
  child.stderr.on('data', data => { stderr = (stderr + data).slice(-1800); });
  let exitReason = '';
  const exited = new Promise(resolve => {
    child.once('error', error => { exitReason = error.message; resolve(); });
    child.once('exit', (code, signal) => { exitReason = `exit ${code ?? signal}`; resolve(); });
  });
  let cdp;
  let closing;
  function close() {
    closing ??= (async () => {
      if (cdp && !exitReason) {
        // Chrome sometimes closes its CDP connection before replying to Browser.close.
        await Promise.race([cdp.send('Browser.close').catch(() => {}), delay(1500, undefined, { ref: false })]);
      }
      cdp?.close();
      if (!exitReason) {
        if (cdp) await Promise.race([exited, delay(1500, undefined, { ref: false })]);
        if (!exitReason) {
          child.kill('SIGKILL');
          await exited;
        }
      }
      // Chrome may release its Windows profile locks just after the main process exits.
      await rm(profile, { recursive: true, force: true, maxRetries: 6, retryDelay: 150 });
    })();
    return closing;
  }
  try {
    const deadline = Date.now() + 10000;
    let endpoint;
    while (Date.now() < deadline && !exitReason) {
      const file = await readFile(join(profile, 'DevToolsActivePort'), 'utf8').catch(() => '');
      const [port, path] = file.trim().split(/\r?\n/);
      if (/^\d+$/.test(port) && path?.startsWith('/devtools/browser/')) {
        endpoint = `ws://127.0.0.1:${port}${path}`;
        break;
      }
      await delay(50);
    }
    if (!endpoint) throw new Error(`${exitReason || 'DevTools startup timed out'} ${stderr.trim()}`);
    cdp = await connectCdp(endpoint);
    const { product } = await cdp.send('Browser.getVersion');
    return {
      description: `${product} (${executable})`,
      newPage: (width, height) => createPage(cdp, width, height),
      startTrace: () => startPerformanceTrace(cdp),
      close,
    };
  } catch (error) {
    await close();
    throw error;
  }
}

export async function launchBrowser({ adapterLuid } = {}) {
  if (adapterLuid !== undefined && (!windows || !/^-?\d+,\d+$/.test(adapterLuid))) {
    throw new Error('A D3D11 adapter LUID requires Windows and decimal high,low parts');
  }
  const failures = [];
  for (const path of await browserCandidates()) {
    try { await access(path); } catch { continue; }
    try { return await start(path, adapterLuid); }
    catch (error) { failures.push(`${path}: ${error.message}`); }
  }
  const tried = failures.length ? `\n${failures.join('\n')}` : '';
  throw new Error(`No usable local Chromium browser. Set QA_BROWSER_PATH to an installed Chrome/Edge executable.${tried}`);
}
