import assert from 'node:assert/strict';
import test from 'node:test';
import { runInNewContext } from 'node:vm';
import { measure, showScenario } from './probes.mjs';

// Exercise the functions as CDP does: serialize the callback and give it a page-local DOM.
function screen({ dialogs = [], splashVisibility, hitSplash = false } = {}) {
  const splash = { checkVisibility: () => splashVisibility, contains: el => el === splash };
  const document = {
    querySelectorAll: selector => selector === 'dialog[open]' ? dialogs.map(id => ({ id })) : [],
    querySelector: selector => selector === '#boot-splash' && splashVisibility !== undefined ? splash : null,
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
