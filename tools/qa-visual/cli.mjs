import { mkdir, writeFile } from 'node:fs/promises';
import { basename, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { launchBrowser } from './browser.mjs';
import { writeOverview } from './overview.mjs';
import { captureGroup, recordBrowserTimeout, isTimeout } from './capture-group.mjs';
import { connectServer } from './server.mjs';

const supported = ['default', 'lobby', 'techtree', 'home'];
const screenChecks = ['home', 'main', 'villager', 'narrow', 'lobby', 'techtree'];
const sandboxChecks = ['civ_parade', 'slope_march', 'siege_battle', 'eco_stress', 'ai_watch', 'age_evolution'];
const help = `pnpm qa:visual [--url http://127.0.0.1:5173] [--out tools/qa-visual/out]
               [--scenarios home,default,lobby,techtree] [--extra-scenarios civ_parade,slope_march]
               [--only home,main,siege_battle] [--no-overview]
--only selects individual checks from ${[...screenChecks, ...sandboxChecks].join(', ')}.
--extra-scenarios adds named sandboxes to the selected checks.
Use QA_BROWSER_PATH to select an installed Chrome/Chromium/Edge executable.
Extra scenarios are requested via ?scenario=<id> on clients that implement sandbox scenarios.`;

function options() {
  const { values } = parseArgs({ options: {
    url: { type: 'string', default: 'http://127.0.0.1:5173' },
    out: { type: 'string', default: fileURLToPath(new URL('./out/', import.meta.url)) },
    scenarios: { type: 'string', default: supported.join(',') },
    'extra-scenarios': { type: 'string' }, only: { type: 'string' }, 'no-overview': { type: 'boolean' },
    help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) return null;
  const url = new URL(values.url);
  if (!['http:', 'https:'].includes(url.protocol)) throw new Error('--url requires an HTTP(S) URL');
  function list(input) {
    return [...new Set(input.split(',').map(x => x.trim()))];
  }
  const scenarios = list(values.scenarios);
  const extras = values['extra-scenarios'] === undefined ? [] : list(values['extra-scenarios']);
  const only = values.only === undefined ? null : list(values.only);
  for (const name of scenarios) if (!supported.includes(name)) throw new Error('Unknown --scenarios value: ' + name);
  for (const name of extras) if (!/^[a-z0-9][a-z0-9_-]*$/i.test(name)) throw new Error('Invalid extra scenario ID: ' + name);
  if (only) {
    const valid = new Set([...screenChecks, ...sandboxChecks, ...extras]);
    for (const name of only) if (!valid.has(name)) throw new Error('Unknown --only check: ' + JSON.stringify(name) + '. See --help.');
  }
  return { url: url.href, out: resolve(values.out), only, overview: !values['no-overview'],
    scenarios: only ? only.filter(name => screenChecks.includes(name)) : scenarios,
    extras: [...new Set([...(only ?? []).filter(name => !screenChecks.includes(name)), ...extras])] };
}

function groups(config, baseUrl) {
  const { scenarios, extras, only } = config;
  const standard = scenarios.includes('default');
  const wide = [];
  if (standard || scenarios.includes('main')) wide.push(['01_main_1280x800', 'main']);
  if (standard || scenarios.includes('villager')) wide.push(['02_villager_1280x800', 'villager']);
  if (scenarios.includes('lobby')) wide.push(['04_lobby', 'lobby']);
  if (scenarios.includes('techtree')) wide.push(['05_techtree', 'techtree']);
  const narrow = standard || scenarios.includes('narrow') ? [['03_narrow_1024x768', 'main']] :
    only ? [] : wide.map(([file, name]) => [file + '_1024x768', name]);
  const rootUrl = new URL('/', baseUrl);
  const playUrl = new URL(baseUrl);
  playUrl.searchParams.delete('scenario');
  playUrl.searchParams.set('play', '1');
  const widePage = { url: playUrl.href, width: 1280, height: 800, steps: wide };
  const narrowPage = { url: playUrl.href, width: 1024, height: 768, steps: narrow };
  // Targeted checks can reuse a game tab and its loaded modules. Keep the original
  // direct-URL path for custom sandboxes and full sweeps, and never carry an open modal across checks.
  const pages = [widePage, narrowPage].filter(group => group.steps.length);
  if (scenarios.includes('home')) {
    pages.unshift({ url: rootUrl.href, width: 1280, height: 800, steps: [['00_home_1280x800', 'home']] });
  }
  let gamePage = wide.length && !scenarios.some(name => name === 'techtree' || name === 'lobby') ? widePage : undefined;
  for (const [index, id] of extras.entries()) {
    const file = String(index + 6).padStart(2, '0') + '_' + id;
    const step = [file, 'main', id];
    const reuse = only && sandboxChecks.includes(id);
    if (reuse && gamePage) {
      gamePage.steps.push(step);
    } else {
      const url = new URL(baseUrl);
      url.searchParams.set('scenario', id);
      const sandbox = { url: url.href, width: 1280, height: 800, steps: [step] };
      pages.push(sandbox);
      if (reuse) gamePage = sandbox;
    }
  }
  return pages;
}

function countIssues(issues) {
  const counts = { pageerror: 0, console: 0, webgl: 0, network: 0 };
  for (const issue of issues) counts[issue.kind]++;
  return counts;
}

function showReport(report, reportPath) {
  console.table(report.checks.map(row => ({
    scene: row.name, viewport: row.width + '×' + row.height, result: row.status,
    ms: row.elapsedMs, 'overflow px': row.metrics?.overflowPx ?? '—', FPS: row.metrics?.fps ?? '—',
    'draws/frame': row.metrics?.drawCallsPerFrame ?? '—',
    ...row.counts, PNG: row.screenshot ? basename(row.screenshot) : '—', ...(row.skipReason && { reason: row.skipReason }),
  })));
  for (const row of report.checks.filter(row => row.status === 'FAIL')) {
    const details = [...row.failures, ...row.issues.map(i => i.kind + ': ' + i.message + (i.url ? ' ' + i.url : ''))];
    for (const message of new Set(details)) console.error('[qa:visual] ' + row.name + ' ' + row.width + '×' + row.height + ' | ' + message);
  }
  for (const error of report.errors) console.error('[qa:visual] ' + error);
  const { passed, failed, skipped } = report.summary;
  console.log(`[qa:visual] ${report.ok ? 'PASS' : 'FAIL'} | ${passed} passed, ${failed} failed, ${skipped} skipped in ${(report.elapsedMs / 1000).toFixed(2)}s | ${reportPath}`);
  if (report.overview) console.log('[qa:visual] Overview: ' + report.overview);
}

async function run(config) {
  await mkdir(config.out, { recursive: true });
  const start = performance.now();
  const report = { requestedUrl: config.url, scenarios: config.scenarios, extraScenarios: config.extras,
    ...(config.only && { only: config.only }),
    startedAt: new Date().toISOString(), server: null, browser: null, checks: [], errors: [], overview: null };
  let browser, server;
  let interrupted = false;
  async function stop() {
    const results = await Promise.allSettled([browser?.close(), server?.close()]);
    for (const result of results) if (result.status === 'rejected') report.errors.push('Cleanup: ' + result.reason);
  }
  const interrupt = () => {
    interrupted = true;
    process.exitCode = 130;
    // Release an active capture. An in-flight launch is awaited and closed in finally.
    void browser?.close().catch(error => report.errors.push('Interrupt: ' + error.message));
  };
  process.once('SIGINT', interrupt);
  process.once('SIGTERM', interrupt);
  try {
    const launches = await Promise.allSettled([
      connectServer(config.url).then(result => { server = result; }),
      launchBrowser().then(result => { browser = result; }),
    ]);
    for (const result of launches) if (result.status === 'rejected') throw result.reason;
    if (interrupted) throw new Error('Interrupted');
    report.server = { url: server.url, reused: server.reused };
    console.log('[qa:visual] ' + (server.reused ? 'Reusing ' : 'Started temporary Vite at ') + server.url);
    report.browser = browser.description;
    console.log('[qa:visual] ' + browser.description);
    if (config.extras.length) console.log('[qa:visual] Extra scene names come from ?scenario=. The client must implement the requested scenarios.');
    for (const group of groups(config, server.url)) {
      if (interrupted) throw new Error('Interrupted');
      try { await captureGroup(browser, group, report, config.out); }
      catch (error) { report.errors.push(group.url + ' ' + group.width + '×' + group.height + ': ' + error.message); }
    }
    report.checks.sort((a, b) => a.id.localeCompare(b.id));
    if (interrupted) throw new Error('Interrupted');
    if (config.overview) report.overview = await writeOverview(browser, report.checks, join(config.out, 'overview.png'));
  } catch (error) {
    if (!browser && !report.checks.length && isTimeout(error)) recordBrowserTimeout(groups(config, config.url), report, error);
    else report.errors.push(error.message);
  }
  finally {
    await stop();
    process.off('SIGINT', interrupt);
    process.off('SIGTERM', interrupt);
  }
  report.counts = countIssues(report.checks.flatMap(row => row.issues));
  report.summary = { passed: 0, failed: 0, skipped: 0 };
  for (const row of report.checks) {
    row.counts = countIssues(row.issues);
    if (row.status === 'SKIP') report.summary.skipped++;
    else if (row.ok) report.summary.passed++;
    else report.summary.failed++;
  }
  report.elapsedMs = Math.round(performance.now() - start);
  report.ok = !report.errors.length && report.checks.length > 0 && report.checks.every(row => row.ok);
  const reportPath = join(config.out, 'report.json');
  await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
  showReport(report, reportPath);
  if (!report.ok) process.exitCode ||= 1;
}

try {
  const config = options();
  if (config) await run(config);
  else console.log(help);
} catch (error) {
  console.error('[qa:visual] ' + error.message);
  process.exitCode = 1;
}
