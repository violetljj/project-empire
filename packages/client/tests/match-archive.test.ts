import type { ReplayDocument } from '@empire/contracts';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { BrowserStorageAdapter } from '../src/storage/indexeddb-storage.js';
import { MatchArchive, archiveFinalTick, parseArchiveReplay } from '../src/storage/match-archive.js';
import { RollingAutosave } from '../src/app/rolling-autosave.js';

const replay: ReplayDocument = {
  formatVersion: 1,
  seed: 202611,
  mapTemplateId: 'open_plains',
  mapSizeTiles: 64,
  players: [{ civId: 'aegis_kingdom', playerId: 0, team: 0, colorIndex: 0, name: '帝国统帅', isAI: false }],
  packIds: [],
  commandLog: [{ tick: 12, commands: [] }],
  checksums: [{ tick: 100, stateHash: 4859470 }],
  finalTick: 139,
  victoryMode: 'regicide',
  spawnLayout: 'random',
  startingAge: 'castle',
  maxPopulationCap: 300,
  diplomacyLocked: true,
  treatyMinutes: 10,
  seasonsEnabled: true,
};

function localStorageFixture(): Storage {
  const values = new Map<string, string>();
  return {
    get length() { return values.size; },
    clear: () => values.clear(),
    key: index => [...values.keys()][index] ?? null,
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => { values.set(key, value); },
    removeItem: key => { values.delete(key); },
  };
}

describe('browser storage and match archive', () => {
  beforeEach(() => {
    vi.stubGlobal('indexedDB', undefined);
    vi.stubGlobal('localStorage', localStorageFixture());
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('retains the legacy localStorage key layout when IndexedDB is unavailable', async () => {
    const storage = new BrowserStorageAdapter();
    localStorage.setItem('empire:campaign:first', 'old');
    expect(await storage.getItem('campaign', 'first')).toBe('old');
    await storage.setItem('campaign', 'second', 'new');
    await storage.setItem('other', 'second', 'independent');
    expect(await storage.listKeys('campaign')).toEqual(['first', 'second']);
    await storage.deleteItem('campaign', 'first');
    expect(await storage.getItem('campaign', 'first')).toBeNull();
    expect(await storage.getItem('other', 'second')).toBe('independent');
    expect(await new BrowserStorageAdapter().getItem('campaign', 'second')).toBe('new');
  });

  it('runs when the browser refuses database access and local writes', async () => {
    const local = localStorageFixture();
    local.setItem = key => { if (key.startsWith('empire:match-archive-replays:')) throw new Error('Quota denied'); };
    vi.stubGlobal('localStorage', local);
    vi.stubGlobal('indexedDB', { open() { throw new Error('Storage denied'); } });
    const archive = new MatchArchive();
    const saved = await archive.save(replay, 'save');
    expect(saved.volatile).toBe(true);
    expect(await archive.read(saved.id)).toEqual(saved);
    expect(await archive.list()).toMatchObject([{ id: saved.id, volatile: true }]);
    expect(await new MatchArchive().list()).toEqual([]);
    await archive.remove(saved.id);
    expect(await archive.list()).toEqual([]);
    expect(await archive.read(saved.id)).toBeNull();
  });

  it('round-trips full match rules and command bundles with a separate archive index', async () => {
    const archive = new MatchArchive();
    const saved = await archive.save(replay, 'save', '帝国开局');
    const watched = await archive.save(replay, 'replay', '战报录像');
    const reopened = new MatchArchive();
    expect(await reopened.read(saved.id)).toEqual(saved);
    expect(await reopened.read(watched.id)).toEqual(watched);
    const summaries = await reopened.list();
    expect(summaries).toHaveLength(2);
    expect(summaries.find(record => record.id === saved.id)).toMatchObject({
      name: '帝国开局', kind: 'save', finalTick: 139, mapTemplateId: 'open_plains', playerCivId: 'aegis_kingdom',
    });
    expect(summaries.every(record => !('replay' in record))).toBe(true);
    await reopened.remove(watched.id);
    expect(await archive.read(watched.id)).toBeNull();
    expect(await archive.list()).toHaveLength(1);
  });
});

it('imports legacy replay JSON and derives its duration from all recorded ticks', () => {
  const old = { ...replay, finalTick: undefined };
  expect(archiveFinalTick(parseArchiveReplay(JSON.stringify(old)))).toBe(101);
  expect(archiveFinalTick({ ...old, commandLog: [], checksums: [] })).toBe(0);
  expect(() => parseArchiveReplay(JSON.stringify({ ...old, players: [] }))).toThrow();
});

it('captures once per five simulation minutes and re-arms at the next boundary after loading a save', async () => {
  const write = vi.fn(async (_replay: ReplayDocument) => true);
  const capture = vi.fn(() => replay);
  const autosave = new RollingAutosave(write);
  expect(autosave.update(5999, capture)).toBeUndefined();
  expect(await autosave.update(6001, capture)).toBe(true);
  expect(autosave.update(6001, capture)).toBeUndefined();
  expect(await autosave.update(12000, capture)).toBe(true);
  autosave.reset(18320);
  expect(autosave.update(18321, capture)).toBeUndefined();
  expect(await autosave.update(24000, capture)).toBe(true);
  expect(capture).toHaveBeenCalledTimes(3);
  expect(write).toHaveBeenCalledTimes(3);
});
