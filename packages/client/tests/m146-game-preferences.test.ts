import { SIM_TPS, type ReplayDocument } from '@empire/contracts';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const key = 'empire.game.preferences';
const load = () => import('../src/app/game-preferences.js');
const defaults = {
  graphicsQuality: 'high', healthBars: 'smart', showFps: false, panSpeed: 100, zoomSensitivity: 100,
  edgeScroll: true, preferMilitary: true, tacticalCallouts: true, autosaveMinutes: 5, uiScale: 100, revealAllSystems: false,
};

describe('game preferences', () => {
  beforeEach(() => {
    vi.resetModules();
    const values = new Map<string, string>();
    vi.stubGlobal('localStorage', {
      getItem: (k: string) => values.get(k) ?? null,
      setItem: (k: string, value: string) => values.set(k, value),
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  it('starts with the default settings and reloads saved choices', async () => {
    const prefs = await load();
    expect(prefs.getGamePreferences()).toEqual(defaults);
    prefs.updateGamePreferences({ graphicsQuality: 'low', zoomSensitivity: 200, autosaveMinutes: 0 });
    vi.resetModules();
    expect((await load()).getGamePreferences()).toEqual({
      ...defaults, graphicsQuality: 'low', zoomSensitivity: 200, autosaveMinutes: 0,
    });
  });

  it('keeps valid choices when other fields are malformed or outside their ranges', async () => {
    localStorage.setItem(key, JSON.stringify({ healthBars: 'selected', tacticalCallouts: false, panSpeed: 201,
      zoomSensitivity: '50', graphicsQuality: 'potato', edgeScroll: 'false', autosaveMinutes: -1, uiScale: 115 }));
    expect((await load()).getGamePreferences()).toEqual({ ...defaults, healthBars: 'selected', tacticalCallouts: false });
  });

  it('survives malformed JSON and denied storage while retaining session changes', async () => {
    localStorage.setItem(key, '{');
    const prefs = await load();
    expect(prefs.getGamePreferences()).toEqual(defaults);
    vi.stubGlobal('localStorage', {
      getItem() { throw new Error('access denied'); }, setItem() { throw new Error('access denied'); },
    });
    prefs.updateGamePreferences({ showFps: true });
    expect(prefs.getGamePreferences().showFps).toBe(true);
    vi.resetModules();
    expect((await load()).getGamePreferences()).toEqual(defaults);
  });

  it('notifies once per change, supports unsubscribe and persists a reset', async () => {
    const prefs = await load();
    const seen = vi.fn();
    const unsubscribe = prefs.subscribeGamePreferences(seen);
    prefs.updateGamePreferences({ preferMilitary: false, uiScale: 110 });
    prefs.updateGamePreferences({ uiScale: 110 });
    expect(seen).toHaveBeenCalledTimes(1);
    expect(seen).toHaveBeenLastCalledWith({ ...defaults, preferMilitary: false, uiScale: 110 });
    prefs.resetGamePreferences();
    expect(seen).toHaveBeenLastCalledWith(defaults);
    expect(JSON.parse(localStorage.getItem(key)!)).toEqual(defaults);
    unsubscribe();
    prefs.updateGamePreferences({ panSpeed: 50 });
    expect(seen).toHaveBeenCalledTimes(2);
  });

  it('changes an active match save clock without capturing when disabled or duplicating a save', async () => {
    const prefs = await load();
    const { RollingAutosave } = await import('../src/app/rolling-autosave.js');
    const save = vi.fn(async () => true);
    const capture = vi.fn(() => ({} as ReplayDocument));
    const clock = new RollingAutosave(save);
    const minute = 60 * SIM_TPS;
    prefs.updateGamePreferences({ autosaveMinutes: 0 });
    clock.update(5 * minute + 1, capture);
    expect(capture).not.toHaveBeenCalled();
    prefs.updateGamePreferences({ autosaveMinutes: 3 });
    clock.update(6 * minute - 1, capture);
    expect(await clock.update(6 * minute + 1, capture)).toBe(true);
    clock.update(6 * minute + 2, capture);
    prefs.updateGamePreferences({ autosaveMinutes: 10 });
    clock.reset(18 * minute);
    clock.update(20 * minute - 1, capture);
    expect(await clock.update(20 * minute, capture)).toBe(true);
    expect(save).toHaveBeenCalledTimes(2);
    expect(capture).toHaveBeenCalledTimes(2);
  });
});
