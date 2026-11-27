import test from 'node:test';
import assert from 'node:assert/strict';
import { captureGroup, recordBrowserTimeout } from './capture-group.mjs';

const group = {
  width: 1280, height: 800, url: 'http://battle.test/?play=1',
  steps: [['01_main', 'main'], ['02_villager', 'villager'], ['04_lobby', 'lobby'], ['05_tree', 'techtree']],
};

function fixture() {
  const screenshots = [], visits = [], interactions = [];
  const page = {
    goto: url => visits.push(url),
    screenshot: path => screenshots.push(path),
    onIssue: () => () => {},
    close() {},
  };
  const browser = { newPage: async () => page };
  const probes = {
    installProbes() {}, waitForGame() {},
    showScenario: (_page, state, previous) => {
      interactions.push([state, previous]);
      return { state };
    },
    measure: async () => ({ width: 1280, height: 800, failures: [] }),
  };
  return { browser, page, probes, screenshots, visits, interactions, report: { only: true, checks: [] } };
}

test('first snapshot timeout captures one failure and skips all dependent steps without any page work', async () => {
  const f = fixture();
  f.probes.waitForGame = () => { throw Error('main canvas and first simulation snapshot timed out after 20000 ms'); };
  await captureGroup(f.browser, group, f.report, '.', f.probes);
  const [first, ...dependent] = f.report.checks;
  assert.deepEqual(first.failures, ['main canvas and first simulation snapshot timed out after 20000 ms']);
  assert.equal(first.status, 'FAIL');
  assert.equal(first.ok, false);
  assert.equal(f.visits.length, 1);
  assert.deepEqual(f.screenshots, [first.screenshot]);
  assert.match(first.screenshot, /01_main\.png$/);
  assert.deepEqual(f.interactions, []);
  assert.equal(dependent.length, 3);
  for (const row of dependent) {
    assert.equal(row.status, 'SKIP');
    assert.equal(row.skipReason, 'startup timeout; skipped');
    assert.equal(row.ok, null);
    assert.equal(row.metrics, null);
    assert.equal(row.screenshot, null);
    assert.deepEqual(row.failures, []);
    assert.deepEqual(row.issues, []);
  }
  // A fresh viewport starts its own page and is independently measurable.
  f.probes.waitForGame = () => {};
  await captureGroup(f.browser, { ...group, steps: [['03_narrow', 'main']] }, f.report, '.', f.probes);
  assert.equal(f.report.checks.at(-1).status, 'PASS');
});

test('a tab creation timeout fails the first row without claiming a screenshot', async () => {
  const f = fixture();
  f.browser.newPage = () => { throw Error('CDP timed out: Target.createTarget'); };
  await captureGroup(f.browser, group, f.report, '.', f.probes);
  assert.deepEqual(f.report.checks.map(r => r.status), ['FAIL', 'SKIP', 'SKIP', 'SKIP']);
  assert.equal(f.report.checks[0].screenshot, null);
  assert.deepEqual(f.visits, []);
});

test('a navigation timeout aborts dependent sandbox URL fallbacks, not just HUD steps', async () => {
  const f = fixture();
  f.page.goto = () => { throw Error('Navigation failed: net::ERR_TIMED_OUT'); };
  await captureGroup(f.browser, { ...group, steps: [group.steps[0], ['06_parade', 'main', 'civ_parade']] }, f.report, '.', f.probes);
  assert.deepEqual(f.report.checks.map(r => r.status), ['FAIL', 'SKIP']);
  assert.equal(f.report.checks[1].skipReason, 'startup timeout; skipped');
  assert.equal(f.screenshots.length, 1);
});

test('semantic failures keep their evidence and subsequent HUD interactions run normally', async () => {
  const f = fixture();
  f.probes.measure = (_page, state) => ({
    width: 1280, height: 800, failures: state === 'main' ? ['Unexpected #postmatch-modal[open]'] : [],
  });
  await captureGroup(f.browser, group, f.report, '.', f.probes);
  assert.deepEqual(f.report.checks.map(r => r.status), ['FAIL', 'PASS', 'PASS', 'PASS']);
  assert.deepEqual(f.interactions, [['villager', 'main'], ['lobby', 'villager'], ['techtree', 'lobby']]);
  assert.equal(f.report.checks[1].interaction.state, 'villager');
  assert.equal(f.screenshots.length, 4);
});

test('an interaction timeout after startup is isolated to its row', async () => {
  const f = fixture();
  f.probes.showScenario = (_page, state) => {
    if (state === 'villager') throw Error('Gather feedback timed out after 6000 ms');
  };
  await captureGroup(f.browser, group, f.report, '.', f.probes);
  assert.deepEqual(f.report.checks.map(r => r.status), ['PASS', 'FAIL', 'PASS', 'PASS']);
  assert.equal(f.screenshots.length, 4);
});

test('a browser-level launch timeout attributes one failure across all planned viewports', () => {
  const report = { only: true, checks: [] };
  recordBrowserTimeout([group, { ...group, steps: [['03_narrow', 'main']] }], report, Error('DevTools startup timed out'));
  assert.deepEqual(report.checks.map(r => r.status), ['FAIL', 'SKIP', 'SKIP', 'SKIP', 'SKIP']);
  assert.deepEqual(report.checks.flatMap(r => r.failures), ['DevTools startup timed out']);
  assert.equal(report.checks.at(-1).name, 'narrow');
});
