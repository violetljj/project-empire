import { join } from 'node:path';
import * as probes from './probes.mjs';

async function verifySandboxUrl(page, id) {
  const active = await page.evaluate(() => {
    const drawer = document.querySelector('#dev-drawer');
    if (!drawer) return null;
    return drawer.querySelector('button.active[data-scenario]')?.dataset.scenario ?? '';
  });
  if (active !== null && active !== id) throw new Error('Requested sandbox ' + id + ', loaded ' + (active || 'main'));
}

async function switchSandbox(page, id, url) {
  const switched = await page.evaluate(async id => {
    const button = document.querySelector(`#dev-drawer button[data-scenario="${id}"]`);
    const map = document.querySelector('#map-name');
    if (!button || !map) return false;
    button.click();
    const name = button.textContent.trim();
    // The button switches immediately. The map name is written only when the new
    // simulation worker sends its ready snapshot and the renderer has bound that map.
    const deadline = performance.now() + 20_000;
    do {
      if (map.textContent.trim() === name &&
          document.querySelector(`#dev-drawer button[data-scenario="${id}"].active`)) return true;
      await new Promise(resolve => setTimeout(resolve, 50));
    } while (performance.now() < deadline);
    throw new Error('Sandbox did not load: ' + id);
  }, id);
  if (!switched) await page.goto(url);
  await probes.waitForGame(page);
  if (!switched) await verifySandboxUrl(page, id);
  return switched ? 'scenario-control' : 'url';
}

export function isTimeout(error) {
  return error.name === 'TimeoutError' || /\btimed?\s*out\b|\btimeout\b|ERR_TIMED_OUT/i.test(error.message);
}

function planChecks(group, report) {
  return group.steps.map(([id, state, extra]) => {
    const checkUrl = new URL(group.url);
    if (extra) checkUrl.searchParams.set('scenario', extra);
    const name = extra ? (report.only ? extra : '?scenario=' + extra) : id.startsWith('03_') ? 'narrow' : state;
    return { id, name, width: group.width, height: group.height, url: checkUrl.href,
      ...(extra && { requestedScenario: extra }), screenshot: null, issues: [], failures: [], metrics: null, elapsedMs: 0 };
  });
}

function skip(row, reason) {
  row.status = 'SKIP';
  row.ok = null;
  row.skipReason = reason;
}

// A browser launch can time out before even the first group's tab exists.
export function recordBrowserTimeout(groups, report, error) {
  const rows = groups.flatMap(group => planChecks(group, report));
  if (!rows.length) return;
  rows[0].failures.push(error.message);
  rows[0].status = 'FAIL';
  rows[0].ok = false;
  for (const row of rows.slice(1)) skip(row, 'startup timeout; skipped');
  report.checks.push(...rows);
}

export async function captureGroup(browser, group, report, out, checks = probes) {
  const rows = planChecks(group, report);
  report.checks.push(...rows);
  let page, unsubscribe, current, previousState, skipReason;
  try {
    for (const [index, row] of rows.entries()) {
      if (skipReason) {
        skip(row, skipReason);
        continue;
      }
      const start = performance.now();
      const [, state, extra] = group.steps[index];
      current = row;
      try {
        if (index === 0) {
          try {
            page = await browser.newPage(group.width, group.height);
            unsubscribe = page.onIssue(issue => current.issues.push(issue));
            await checks.installProbes(page);
            await page.goto(row.url);
            await checks.waitForGame(page, state);
          } catch (error) {
            skipReason = isTimeout(error) ? 'startup timeout; skipped' : 'startup failed; skipped';
            throw error;
          }
        }
        // A wrong scenario, an occluded battlefield or an interaction timeout is a
        // result for this row only. A responsive page can still run the next check.
        if (extra) {
          if (index === 0) await verifySandboxUrl(page, extra);
          else row.entryPoint = await switchSandbox(page, extra, row.url);
        }
        if (state !== 'main' && state !== 'home') {
          row.interaction = await checks.showScenario(page, state, previousState);
        }
        previousState = state;
        const { failures, ...metrics } = await checks.measure(page, extra ?? row.name);
        row.metrics = metrics;
        row.failures.push(...failures);
        if (metrics.width !== group.width || metrics.height !== group.height) {
          row.failures.push('Expected viewport ' + group.width + 'x' + group.height + ', got ' + metrics.width + 'x' + metrics.height);
        }
      } catch (error) { row.failures.push(error.message); }
      if (page) {
        try {
          const path = join(out, row.id + '.png');
          await page.screenshot(path);
          row.screenshot = path;
        } catch (error) { row.failures.push('Screenshot: ' + error.message); }
      }
      row.elapsedMs = Math.round(performance.now() - start);
    }
  } finally {
    unsubscribe?.();
    // Include asynchronous console/worker issues received up to the end of capture.
    for (const row of rows) {
      if (row.status === 'SKIP') continue;
      row.ok = !row.failures.length && !row.issues.length && Boolean(row.screenshot);
      row.status = row.ok ? 'PASS' : 'FAIL';
    }
    await page?.close();
  }
}

