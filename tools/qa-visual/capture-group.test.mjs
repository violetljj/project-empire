import test from 'node:test';
import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import { runInNewContext } from 'node:vm';
import { createPage } from './cdp.mjs';
import { captureGroup, recordBrowserTimeout } from './capture-group.mjs';
import { captureGroups, groups } from './cli.mjs';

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

const narrow = { width: 1024, height: 768 };

test('CDP resize applies device metrics and waits until two animation frames have passed', async () => {
  const events = [], frames = [];
  const browserWindow = { dispatchEvent: event => events.push(event.type) };
  const cdp = {
    events: new EventEmitter(),
    send: async (method, params) => {
      if (method === 'Target.createTarget') return { targetId: 'game' };
      if (method === 'Target.attachToTarget') return { sessionId: 'tab' };
      if (method === 'Emulation.setDeviceMetricsOverride') events.push(params);
      if (method === 'Runtime.evaluate') {
        const value = await runInNewContext(params.expression, {
          window: browserWindow, Event, requestAnimationFrame: fn => frames.push(fn),
        });
        return { result: { value } };
      }
      return {};
    },
  };
  const page = await createPage(cdp, 1280, 800);
  events.length = 0;
  let settled = false;
  const resize = page.resize(narrow.width, narrow.height).then(() => { settled = true; });
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(events, [{ ...narrow, deviceScaleFactor: 1, mobile: false }, 'resize']);
  frames.shift()();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(settled, false);
  frames.shift()();
  await resize;
  await page.close();
});

test('a warm tab resizes for the narrow screenshot and restores the wide viewport for the next step', async () => {
  const f = fixture();
  const steps = [group.steps[0], ['03_narrow', 'main', undefined, narrow], ['04_lobby', 'lobby']];
  let viewport = { width: group.width, height: group.height };
  const resizes = [], screenshots = [];
  f.page.resize = (width, height) => { viewport = { width, height }; resizes.push(viewport); };
  f.page.screenshot = () => screenshots.push(viewport);
  f.probes.measure = () => ({ ...viewport, failures: [] });
  await captureGroup(f.browser, { ...group, steps }, f.report, '.', f.probes);
  const wide = { width: 1280, height: 800 };
  assert.deepEqual(resizes, [narrow, wide]);
  assert.deepEqual(screenshots, [wide, narrow, wide]);
  assert.deepEqual(f.report.checks.map(({ width, height }) => ({ width, height })), screenshots);
  assert.deepEqual(f.report.checks.map(row => row.status), ['PASS', 'PASS', 'PASS']);
  assert.deepEqual(f.visits, [group.url]);
});

test('a browser that ignores the viewport override fails the narrow assertion', async () => {
  const f = fixture();
  f.page.resize = () => {};
  await captureGroup(f.browser, { ...group, steps: [group.steps[0], ['03_narrow', 'main', undefined, narrow]] },
    f.report, '.', f.probes);
  const row = f.report.checks[1];
  assert.equal(row.status, 'FAIL');
  assert.match(row.failures.join(' '), /1024x768.*1280x800/);
  assert.ok(row.screenshot);
});

test('a warm sandbox dismisses the tech tree and confirms an abbreviated scenario button via its worker', async () => {
  const f = fixture();
  const map = { textContent: '初始地图' };
  let modalOpen = false, switches = 0;
  const modal = { id: 'tech-tree-modal' };
  const battlefield = { scenarioId: null };
  const button = { textContent: '海战登陆', click() {
    assert.equal(modalOpen, false);
    map.textContent = '两岸海战';
    battlefield.scenarioId = 'naval_clash';
    switches++;
  } };
  const document = {
    querySelectorAll: selector => selector === 'dialog[open]' && modalOpen ? [modal] : [],
    querySelector: selector => {
      if (selector.includes('data-scenario="naval_clash"')) return button;
      if (selector === '#map-name') return map;
      if (selector.includes('[open]') && modalOpen) return modal;
      return null;
    },
  };
  f.page.evaluate = (fn, arg) => runInNewContext('(' + fn.toString() + ')(arg)', {
    document, performance, arg, __empireQaBattlefield: battlefield,
  });
  f.page.press = key => { assert.equal(key, 'Escape'); modalOpen = false; };
  f.probes.showScenario = () => { modalOpen = true; };
  await captureGroup(f.browser, { ...group, steps: [group.steps[3], ['06_naval_clash', 'main', 'naval_clash']] },
    f.report, '.', f.probes);
  assert.deepEqual(f.report.checks.map(row => row.failures), [[], []]);
  assert.deepEqual(f.visits, [group.url]);
  assert.equal(switches, 1);
  assert.equal(f.report.checks[1].entryPoint, 'scenario-control');
});

test('the default sweep shares a heated game tab for narrow and built-in sandboxes, with direct URLs for custom maps', () => {
  const pages = groups({ scenarios: ['default', 'home', 'lobby', 'techtree'],
    extras: ['siege_battle', 'custom_coast', 'slope_march'], only: null }, group.url);
  assert.equal(pages.length, 3);
  const game = pages.find(page => page.steps.some(([id]) => id === '01_main_1280x800'));
  assert.deepEqual(game.steps.map(([file]) => file).sort(), [
    '01_main_1280x800', '02_villager_1280x800', '03_narrow_1024x768', '04_lobby',
    '05_techtree', '06_siege_battle', '08_slope_march',
  ]);
  assert.deepEqual(game.steps.find(([file]) => file === '03_narrow_1024x768')[3], narrow);
  const custom = pages.find(page => new URL(page.url).searchParams.get('scenario') === 'custom_coast');
  assert.deepEqual(custom.steps.map(([id]) => id), ['07_custom_coast']);
});

test('a standalone narrow check starts at native narrow size with just one step', () => {
  const pages = groups({ scenarios: ['narrow'], only: ['narrow'], extras: [] }, group.url);
  assert.equal(pages.length, 1);
  assert.equal(pages[0].width, narrow.width);
  assert.equal(pages[0].height, narrow.height);
  assert.deepEqual(pages[0].steps.map(([file]) => file), ['03_narrow_1024x768']);
});

test('independent groups overlap two at a time, or strictly one at a time in serial mode', async () => {
  const queue = ['home', 'game', 'custom_coast', 'custom_valley'];
  for (const limit of [2, 1]) {
    const completed = [];
    let active = 0, peak = 0;
    await captureGroups(queue, limit, async name => {
      peak = Math.max(++active, peak);
      await new Promise(resolve => setImmediate(resolve));
      completed.push(name);
      active--;
    });
    assert.equal(peak, limit);
    assert.deepEqual(completed.sort(), [...queue].sort());
    assert.equal(active, 0);
  }
});
