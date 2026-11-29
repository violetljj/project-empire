import type { StrategicIntent } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterEach, expect, it, vi } from 'vitest';
import {
  applyLobbyMode, applyLobbyPreset, restoreSkirmishConfig, SKIRMISH_STORAGE_KEY,
} from '../src/ui/lobby-roster.js';
import { createIntentBadge } from '../src/ui/observer-bar.js';

// The intent badge only needs the browser's event system and a button.
vi.mock('../src/ui/diplomacy-modal.js', () => ({ diplomacyRelations: vi.fn() }));
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
afterEach(() => vi.unstubAllGlobals());

it('switches between the recommended classic duel and free diplomacy without mutating the previous setup', () => {
  const original = restoreSkirmishConfig(registry);
  expect(original.lobbyMode).toBe('classic');
  const sandbox = applyLobbyMode(original, 'sandbox');
  expect(sandbox).toMatchObject({ lobbyMode: 'sandbox', matchFormat: 'ffa6', mapSize: 80, diplomacyLocked: false });
  expect(sandbox.seats.map(seat => seat.team)).toEqual(Array(6).fill('solo'));
  const middle = applyLobbyPreset(sandbox, 'midgame');
  expect(middle.fastForwardTicks).toBe(4800);
  const observer = applyLobbyPreset(middle, 'observers');
  expect(observer.observerStart).toBe(true);
  const classic = applyLobbyMode(observer, 'classic');
  expect(classic).toMatchObject({ lobbyMode: 'classic', matchFormat: '1v1', victoryMode: 'conquest',
    diplomacyLocked: true, fastForwardTicks: 0, observerStart: false });
  expect(classic.seats).toHaveLength(2);
  expect(classic.seats[0]!.autopilot).toBeFalsy();
  expect(observer.seats).toHaveLength(6);
  expect(original.matchFormat).toBe('1v1');
});

it('offers equal teams in the classic league and a six-way survival preset with editable, restorable rules', () => {
  const pairs = applyLobbyPreset(restoreSkirmishConfig(registry), 'team_duel');
  expect(pairs).toMatchObject({ lobbyMode: 'classic', matchFormat: '2v2', diplomacyLocked: true });
  expect(pairs.seats.map(seat => seat.team)).toEqual([0, 0, 1, 1]);
  const survival = applyLobbyPreset(pairs, 'survival');
  expect(survival).toMatchObject({ lobbyMode: 'sandbox', matchFormat: 'ffa6', victoryMode: 'regicide',
    templateId: 'blackwood_pass', diplomacyLocked: false });
  const customized = { ...survival, seed: 442, mapSize: 112, startingAge: 'castle' };
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => key === SKIRMISH_STORAGE_KEY ? JSON.stringify(customized) : null,
  });
  expect(restoreSkirmishConfig(registry)).toMatchObject({
    lobbyMode: 'sandbox', matchFormat: 'ffa6', seed: 442, mapSize: 112, startingAge: 'castle',
  });
});

class TestButton extends EventTarget {
  readonly attributes = new Map<string, string>();
  textContent = '';
  title = '';
  hidden = false;
  disabled = false;
  getAttribute(key: string) { return this.attributes.get(key) ?? null; }
  setAttribute(key: string, value: string) { this.attributes.set(key, value); }
  click() {
    if (!this.disabled) this.dispatchEvent(new Event('click'));
  }
}

const plan: StrategicIntent = {
  goal: 'secure_gold', headline: '夺取北境金矿', rationale: '金储见底，北坡守备薄弱',
  fallback: '若斥候遇伏，改守渡口', sinceTick: 500, x: 0, y: 17_500,
};

function intentFixture() {
  const win = new EventTarget();
  vi.stubGlobal('window', win);
  vi.stubGlobal('document', { createElement: () => new TestButton() });
  const focus = vi.fn();
  win.addEventListener('empire:focus-world', e => focus((e as CustomEvent).detail));
  return { ...createIntentBadge(), focus };
}

it('shows the live headline and full assessment, and focuses the latest plan in original world coordinates', () => {
  const { element, update, focus } = intentFixture();
  update({ defeated: false, strategicIntent: plan }, 500);
  expect(element.hidden).toBe(false);
  expect(element.textContent).toBe('谋划：夺取北境金矿');
  expect(element.title).toContain(plan.rationale);
  expect(element.title).toContain(plan.fallback);
  element.click();
  expect(focus.mock.calls).toEqual([[{ x: 0, y: 17_500 }]]);
  update({ defeated: false, strategicIntent: { ...plan, headline: '封锁渡口', x: 28_750, y: 0 } }, 520);
  expect(element.textContent).toBe('谋划：封锁渡口');
  element.click();
  expect(focus).toHaveBeenLastCalledWith({ x: 28_750, y: 0 });
});

it('retains non-positional commentary and clears stale targets when a plan disappears or its nation falls', () => {
  const { element, update, focus } = intentFixture();
  update({ defeated: false, strategicIntent: plan }, 501);
  for (const coordinates of [{ x: undefined }, { y: undefined }]) {
    update({ defeated: false, strategicIntent: { ...plan, ...coordinates } }, 502);
    expect(element.hidden).toBe(false);
    expect(element.title).toContain(plan.fallback);
    element.click();
  }
  update({ defeated: false, strategicIntent: plan }, 499);
  expect(element.hidden).toBe(true);
  element.click();
  update({ defeated: true, strategicIntent: plan }, 503);
  expect(element.hidden).toBe(true);
  element.click();
  update({ defeated: false }, 504);
  expect(element.hidden).toBe(true);
  element.click();
  expect(focus).not.toHaveBeenCalled();
});
