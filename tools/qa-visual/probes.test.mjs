import assert from 'node:assert/strict';
import test from 'node:test';
import { runInNewContext } from 'node:vm';
import { measure, showScenario, waitForGame } from './probes.mjs';

// Exercise the functions as CDP does: serialize the callback and give it a page-local DOM.
function screen({ dialogs = [], splashVisibility, hitSplash = false, curtainVisible = false } = {}) {
  const splash = { checkVisibility: () => splashVisibility, contains: el => el === splash };
  const document = {
    querySelectorAll: selector => selector === 'dialog[open]' ? dialogs.map(id => ({ id })) : [],
    querySelector: selector => selector === '#boot-splash' && splashVisibility !== undefined ? splash :
      selector === '.loading-curtain' && curtainVisible ? { checkVisibility: () => true, contains: () => false } : null,
    elementFromPoint: () => hitSplash ? splash : null,
    body: { scrollWidth: 1280, clientWidth: 1280 }, documentElement: { scrollWidth: 1280, clientWidth: 1280 },
  };
  return {
    evaluate: (fn, arg) => runInNewContext('(' + fn.toString() + ')(arg)', {
      document, arg, innerWidth: 1280, innerHeight: 800, window: {},
    }),
  };
}

test('measure reports the open results dialog on battlefield and sandbox screens', async () => {
  for (const state of ['main', 'narrow', 'villager', 'civ_parade', 'age_evolution']) {
    const result = await measure(screen({ dialogs: ['postmatch-modal'] }), state);
    assert.ok(result.failures.some(f => f.includes('#postmatch-modal[open]')), state);
  }
});

test('the boot splash fails even on home, or when transparent and still intercepting input', async () => {
  for (const state of ['main', 'home']) {
    for (const fixture of [{ splashVisibility: true }, { splashVisibility: false, hitSplash: true }]) {
      const result = await measure(screen(fixture), state);
      assert.ok(result.failures.some(f => f.includes('#boot-splash')), state);
    }
  }
  const hidden = await measure(screen({ splashVisibility: false }), 'main');
  assert.equal(hidden.bootSplashVisible, false);
  assert.ok(hidden.failures.every(f => !f.includes('#boot-splash')));
  assert.ok(hidden.failures.includes('Missing visible #top-bar or controls'));
  const curtain = await measure(screen({ curtainVisible: true }), 'main');
  assert.ok(curtain.failures.includes('.loading-curtain still covers the scene'));
});

test('a populated snapshot waits for the session curtain and the actual visible HUD controls', async () => {
  let frame = 0;
  const canvas = {};
  const button = { checkVisibility: () => frame >= 3 };
  const bar = { checkVisibility: () => frame >= 2, querySelectorAll: () => [button] };
  const curtain = { checkVisibility: () => frame < 2, contains: () => false };
  const document = {
    querySelector: selector => selector === '#game-canvas' ? canvas : selector === '#top-bar' ? bar : { textContent: '40' },
    querySelectorAll: () => [curtain], elementFromPoint: () => canvas,
  };
  const window = { __empireQaGameContext: { canvas, isContextLost: () => false } };
  const page = { evaluate: (fn, arg) => runInNewContext('(' + fn.toString() + ')(arg)', {
    arg, document, window, innerWidth: 1280, innerHeight: 800, performance: { now: () => frame * 40 },
    setTimeout: resolve => { frame++; resolve(); },
  }) };
  await waitForGame(page, 'main');
  assert.equal(frame, 3);
});

test('only the requested dialog is permitted and a second open dialog remains a failure', async () => {
  const lobby = await measure(screen({ dialogs: ['skirmish-lobby-modal', 'settings-modal'] }), 'lobby');
  assert.equal(lobby.failures.length, 1);
  assert.match(lobby.failures[0], /#settings-modal\[open\]/);
  const tree = await measure(screen(), 'techtree');
  assert.match(tree.failures[0], /Missing #tech-tree-modal\[open\]/);
});

test('villager setup leaves an unexpected results modal open for the failure screenshot', async () => {
  const page = screen({ dialogs: ['postmatch-modal'] });
  page.press = () => assert.fail('must not dismiss the evidence');
  await assert.rejects(showScenario(page, 'villager', 'main'), /#postmatch-modal\[open\]/);
});
