import { spawn } from 'node:child_process';
import { access, mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { connectCdp } from '../qa-visual/cdp.mjs';
import { instrument, scriptProbe } from './instrument.mjs';
import { viewport } from './scenario.mjs';

async function executable(mode) {
  if (process.env.QA_BROWSER_PATH) return process.env.QA_BROWSER_PATH;
  const windows = process.platform === 'win32';
  const edge = mode === 'edge-app';
  const install = edge ? 'Microsoft/Edge/Application/msedge.exe' : 'Google/Chrome/Application/chrome.exe';
  const paths = windows
    ? [process.env.ProgramFiles, process.env['ProgramFiles(x86)'], process.env.LOCALAPPDATA]
      .filter(Boolean).map(dir => join(dir, install))
    : ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      ...String(process.env.PATH ?? '').split(delimiter)
        .flatMap(dir => (edge ? ['microsoft-edge'] : ['google-chrome', 'chromium']).map(file => join(dir, file)))];
  for (const file of paths) {
    try { await access(file); return file; } catch { /* Try next installation. */ }
  }
  throw new Error(`No ${mode} binary found. Set QA_BROWSER_PATH.`);
}

export async function withBrowser(mode, action) {
  const bin = await executable(mode);
  const profile = await mkdtemp(join(tmpdir(), 'empire-blackwood-bench-'));
  let child, cdp, stopped, close;
  try {
    const app = mode === 'edge-app';
    child = spawn(bin, [
      ...(app ? ['--app=about:blank', '--disable-sync', '--disable-background-mode',
        '--disable-features=msEdgeFirstSyncOnFirstRun,msCombinedSyncSignIn'] : ['about:blank']),
      '--window-size=1920,1080', '--no-first-run', '--no-default-browser-check', '--disable-extensions',
      '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
      '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    ], { stdio: 'ignore' });
    let failure;
    stopped = new Promise(resolve => {
      child.once('exit', resolve);
      child.once('error', error => { failure = error; resolve(); });
    });
    for (let attempts = 0; attempts < 120; attempts++) {
      if (failure) throw failure;
      if (child.exitCode !== null) throw new Error(`${mode} exited with code ${child.exitCode}`);
      const address = await readFile(join(profile, 'DevToolsActivePort'), 'utf8').catch(() => '');
      const [port, path] = address.trim().split(/\r?\n/);
      if (port && path) {
        cdp = await connectCdp(`ws://127.0.0.1:${port}${path}`);
        break;
      }
      await delay(100);
    }
    if (!cdp) throw new Error(`${mode} did not start its private debugging session`);
    // Closing the private instance also releases active Fetch pauses.
    close = () => cdp.send('Browser.close', {}, undefined, 1500).catch(() => {});
    process.once('SIGINT', close);
    process.once('SIGTERM', close);
    return await action(await preparePage(cdp), { ...(await cdp.send('Browser.getVersion')), mode });
  } finally {
    if (close) {
      process.off('SIGINT', close);
      process.off('SIGTERM', close);
      await close();
    }
    cdp?.close();
    if (child) {
      await Promise.race([stopped, delay(1800, undefined, { ref: false })]);
      if (child.exitCode === null && child.signalCode === null) child.kill();
      await stopped;
    }
    await rm(profile, { recursive: true, maxRetries: 8, retryDelay: 150 });
  }
}

async function preparePage(cdp) {
  const { targetInfos } = await cdp.send('Target.getTargets');
  const page = targetInfos.find(target => target.type === 'page' && target.url === 'about:blank');
  if (!page) throw new Error('Could not find the isolated browser window');
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId: page.targetId, flatten: true });
  const send = (method, params = {}, timeout) => cdp.send(method, params, sessionId, timeout);
  const faults = [];
  const patched = new Map();
  const patterns = ['*/src/main.ts*', '*/assets/index-*.js*', '*/sim.worker*', '*/vendor-three-*.js*',
    '*/three.js*', '*/three.module.js*', '*/WebGLRenderer.js*', '*/.vite/deps/chunk-*.js*']
    .map(urlPattern => ({ urlPattern, requestStage: 'Response' }));
  function listen(session) {
    const onEvent = (method, event) => {
      if (method === 'Runtime.exceptionThrown') {
        faults.push(event.exceptionDetails.exception?.description ?? event.exceptionDetails.text);
      }
      if (method === 'Fetch.requestPaused') {
        void intercept(session, event).catch(async error => {
          faults.push(`${event.request.url}: ${error.message}`);
          await cdp.send('Fetch.continueRequest', { requestId: event.requestId }, session).catch(() => {});
        });
      }
      if (method === 'Target.attachedToTarget') {
        const child = event.sessionId;
        listen(child);
        void cdp.send('Runtime.enable', {}, child).catch(error => faults.push(error.message))
          .finally(() => cdp.send('Runtime.runIfWaitingForDebugger', {}, child).catch(() => {}));
      }
    };
    cdp.events.on(session, onEvent);
  }
  async function intercept(session, event) {
    const { requestId, responseStatusCode, request } = event;
    const kind = scriptProbe(request.url);
    if (!kind || responseStatusCode !== 200) {
      await cdp.send('Fetch.continueRequest', { requestId }, session);
      return;
    }
    const { body, base64Encoded } = await cdp.send('Fetch.getResponseBody', { requestId }, session);
    const source = base64Encoded ? Buffer.from(body, 'base64').toString('utf8') : body;
    // A re-export-only Three entry can accompany the real renderer chunk.
    const needsThree = (kind === 'three' || kind === 'three-chunk') && source.includes('sortObjects') &&
      source.includes('renderBufferDirect');
    const probeKind = needsThree ? 'three' : kind;
    const rewritten = kind.startsWith('three') && !needsThree ? source : instrument(source, probeKind);
    if (rewritten !== source) patched.set(probeKind, request.url);
    const responseHeaders = (event.responseHeaders ?? []).filter(header =>
      !['content-length', 'content-encoding', 'transfer-encoding', 'etag'].includes(header.name.toLowerCase()));
    await cdp.send('Fetch.fulfillRequest', {
      requestId, responseCode: 200, responseHeaders, body: Buffer.from(rewritten).toString('base64'),
    }, session);
  }

  listen(sessionId);
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  await send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  await send('Fetch.enable', { patterns });
  await send('Emulation.setDeviceMetricsOverride', { ...viewport, mobile: false });
  await send('Page.bringToFront');
  await send('Emulation.setFocusEmulationEnabled', { enabled: true });
  return {
    faults,
    patched,
    async navigate(url, init, config, telemetry) {
      await send('Page.addScriptToEvaluateOnNewDocument', { source: `(${init})(${JSON.stringify(config)}, (${telemetry}))` });
      const result = await send('Page.navigate', { url });
      if (result.errorText) throw new Error(result.errorText);
    },
    async evaluate(fn, args, timeout) {
      const result = await send('Runtime.evaluate', {
        expression: `(${fn})(${JSON.stringify(args ?? null)})`,
        returnByValue: true, awaitPromise: true,
      }, timeout);
      if (result.exceptionDetails) {
        throw new Error(result.exceptionDetails.exception?.description ?? result.exceptionDetails.text);
      }
      return result.result.value;
    },
  };
}
