import { mkdir, writeFile } from 'node:fs/promises';
import { basename, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { launchBrowser } from './browser.mjs';
import { writeOverview } from './overview.mjs';
import { installProbes, measure, showScenario, waitForGame } from './probes.mjs';
import { connectServer } from './server.mjs';

const supported = ['default', 'lobby', 'techtree'];
const help = `pnpm qa:visual [--url http://127.0.0.1:5173] [--out tools/qa-visual/out]
               [--scenarios default,lobby,techtree] [--extra-scenarios civ_parade,slope_march]
Use QA_BROWSER_PATH to select an installed Chrome/Chromium/Edge executable.
Extra scenarios are requested via ?scenario=<id> on clients that implement sandbox scenarios.`;

function options() {
  const { values } = parseArgs({ options: {
    url: { type: 'string', default: 'http://127.0.0.1:5173' },
    out: { type: 'string', default: fileURLToPath(new URL('./out/', import.meta.url)) },
    scenarios: { type: 'string', default: supported.join(',') },
    'extra-scenarios': { type: 'string' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) return null;
  const url = new URL(values.url);
  if (!['http:', 'https:'].includes(url.protocol)) throw new Error('--url requires an HTTP(S) URL');
  function list(input) {
    return [...new Set(input.split(',').map(x => x.trim()))];
  }
  const scenarios = list(values.scenarios);
  const extras = values['extra-scenarios'] === undefined ? [] : list(values['extra-scenarios']);
  for (const name of scenarios) if (!supported.includes(name)) throw new Error('Unknown --scenarios value: ' + name);
  for (const name of extras) if (!/^[a-z0-9][a-z0-9_-]*$/i.test(name)) throw new Error('Invalid extra scenario ID: ' + name);
  return { url: url.href, out: resolve(values.out), scenarios, extras };
}

function groups(config, baseUrl) {
  const { scenarios, extras } = config;
  const standard = scenarios.includes('default');
  const wide = [];
  if (standard) wide.push(['01_main_1280x800', 'main'], ['02_villager_1280x800', 'villager']);
  if (scenarios.includes('lobby')) wide.push(['04_lobby', 'lobby']);
  if (scenarios.includes('techtree')) wide.push(['05_techtree', 'techtree']);
  const narrow = standard ? [['03_narrow_1024x768', 'main']] :
    wide.map(([file, name]) => [file + '_1024x768', name]);
  return [
    { url: baseUrl, width: 1280, height: 800, steps: wide },
    { url: baseUrl, width: 1024, height: 768, steps: narrow },
    ...extras.map((id, index) => {
      const url = new URL(baseUrl);
      url.searchParams.set('scenario', id);
      const file = String(index + 6).padStart(2, '0') + '_' + id;
      return { url: url.href, width: 1280, height: 800, steps: [[file, 'main']], extra: id };
    }),
  ];
}

async function captureGroup(browser, group, report, out) {
  const { url, width, height } = group;
  const page = await browser.newPage(width, height);
  let current;
  const unsubscribe = page.onIssue(issue => current.issues.push(issue));
  try {
    let startupError;
    for (const [index, [file, state]] of group.steps.entries()) {
      const start = performance.now();
      const row = { name: group.extra ? '?scenario=' + group.extra : (file.startsWith('03_') ? 'narrow' : state),
        width, height, url, screenshot: null, issues: [], failures: [], metrics: null };
      if (group.extra) row.requestedScenario = group.extra;
      report.checks.push(row);
      current = row;
      if (index === 0) {
        try {
          await installProbes(page);
          await page.goto(url);
          await waitForGame(page);
        } catch (error) { startupError = error.message; }
      }
      try {
        if (startupError) throw new Error(startupError);
        if (state !== 'main') await showScenario(page, state);
        const { failures, ...metrics } = await measure(page);
        row.metrics = metrics;
        row.failures.push(...failures);
        if (metrics.width !== width || metrics.height !== height) {
          row.failures.push('Expected viewport ' + width + 'x' + height + ', got ' + metrics.width + 'x' + metrics.height);
        }
      } catch (error) { row.failures.push(error.message); }
      // A failing state is precisely the one whose screenshot is most valuable.
      try {
        const path = join(out, file + '.png');
        await page.screenshot(path);
        row.screenshot = path;
      } catch (error) { row.failures.push('Screenshot: ' + error.message); }
      row.elapsedMs = Math.round(performance.now() - start);
    }
  } finally {
    unsubscribe();
    await page.close();
  }
}

function countIssues(issues) {
  const counts = { pageerror: 0, console: 0, webgl: 0, network: 0 };
  for (const issue of issues) counts[issue.kind]++;
  return counts;
}

function showReport(report, reportPath) {
  console.table(report.checks.map(row => ({
    scene: row.name, viewport: row.width + '×' + row.height, result: row.ok ? 'PASS' : 'FAIL',
    ms: row.elapsedMs, 'overflow px': row.metrics?.overflowPx ?? '—', FPS: row.metrics?.fps ?? '—',
    ...row.counts, PNG: row.screenshot ? basename(row.screenshot) : '—',
  })));
  for (const row of report.checks.filter(row => !row.ok)) {
    const details = [...row.failures, ...row.issues.map(i => i.kind + ': ' + i.message + (i.url ? ' ' + i.url : ''))];
    for (const message of new Set(details)) console.error('[qa:visual] ' + row.name + ' ' + row.width + '×' + row.height + ' | ' + message);
  }
  for (const error of report.errors) console.error('[qa:visual] ' + error);
  console.log('[qa:visual] ' + (report.ok ? 'PASS' : 'FAIL') + ' in ' + (report.elapsedMs / 1000).toFixed(2) + 's | ' + reportPath);
  if (report.overview) console.log('[qa:visual] Overview: ' + report.overview);
}

async function run(config) {
  await mkdir(config.out, { recursive: true });
  const start = performance.now();
  const report = { requestedUrl: config.url, scenarios: config.scenarios, extraScenarios: config.extras,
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
    server = await connectServer(config.url);
    if (interrupted) throw new Error('Interrupted');
    report.server = { url: server.url, reused: server.reused };
    console.log('[qa:visual] ' + (server.reused ? 'Reusing ' : 'Started temporary Vite at ') + server.url);
    browser = await launchBrowser();
    report.browser = browser.description;
    console.log('[qa:visual] ' + browser.description);
    if (config.extras.length) console.log('[qa:visual] Extra scene names come from ?scenario=. The client must implement the requested scenarios.');
    for (const group of groups(config, server.url)) {
      if (interrupted) throw new Error('Interrupted');
      try { await captureGroup(browser, group, report, config.out); }
      catch (error) { report.errors.push(group.url + ' ' + group.width + '×' + group.height + ': ' + error.message); }
    }
    report.checks.sort((a, b) => basename(a.screenshot ?? '').localeCompare(basename(b.screenshot ?? '')));
    for (const row of report.checks) {
      row.counts = countIssues(row.issues);
      row.ok = !row.failures.length && !row.issues.length && Boolean(row.screenshot);
    }
    if (interrupted) throw new Error('Interrupted');
    report.overview = await writeOverview(browser, report.checks, join(config.out, 'overview.png'));
  } catch (error) { report.errors.push(error.message); }
  finally {
    await stop();
    process.off('SIGINT', interrupt);
    process.off('SIGTERM', interrupt);
  }
  report.counts = countIssues(report.checks.flatMap(row => row.issues));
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
