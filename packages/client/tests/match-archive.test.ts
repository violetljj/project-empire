import type { ReplayDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { BrowserStorageAdapter } from '../src/storage/indexeddb-storage.js';
import {
  AUTOSAVE_ID, QUICKSAVE_ID, MatchArchive, archiveFinalTick, exportArchiveJson, parseArchiveReplay, type ArchiveMeta,
} from '../src/storage/match-archive.js';
import { RollingAutosave } from '../src/app/rolling-autosave.js';
import { ReplayRuntime } from '../src/worker/replay-runtime.js';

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
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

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

  it('overwrites the same slot, retains its name and renames the index without changing save order', async () => {
    const archive = new MatchArchive();
    const first = await archive.saveOrOverwrite(replay, 'save', { name: '  北境防线  ' });
    const meta = {
      age: 'castle', population: 93, populationCap: 120,
      camera: { x: 18.5, z: 32, zoom: 24, azimuth: 1.2, pitch: 0.86 },
      controlGroups: { 1: [10, 25], 9: [32] },
    } satisfies ArchiveMeta;
    const saved = await archive.saveOrOverwrite({ ...replay, finalTick: 177 }, 'save', {
      id: first.id, meta,
    });
    expect(saved).toMatchObject({ ...meta, name: '北境防线', playerCount: 1, kindTag: 'manual' });
    await archive.rename(first.id, '  城堡反击  ');
    const reopened = new MatchArchive();
    expect(await reopened.read(first.id)).toEqual({ ...saved, name: '城堡反击' });
    expect(await reopened.list()).toHaveLength(1);
    await expect(reopened.rename(first.id, '   ')).rejects.toThrow();
  });

  it('pins quick and automatic slots while the latest playable save follows the save time', async () => {
    const archive = new MatchArchive();
    let now = 100;
    vi.spyOn(Date, 'now').mockImplementation(() => ++now);
    expect(await archive.latestSave()).toBeNull();
    await archive.saveOrOverwrite(replay, 'save', { id: AUTOSAVE_ID });
    await archive.saveOrOverwrite(replay, 'save', { id: QUICKSAVE_ID });
    await archive.saveOrOverwrite({ ...replay, finalTick: 450 }, 'save', { id: QUICKSAVE_ID });
    const manual = await archive.save(replay, 'save');
    const film = await archive.save(replay, 'replay');
    expect(await archive.list()).toMatchObject([
      { id: QUICKSAVE_ID, kindTag: 'quick', finalTick: 450 }, { id: AUTOSAVE_ID, kindTag: 'auto' },
      { id: film.id }, { id: manual.id },
    ]);
    expect((await archive.latestSave())?.id).toBe(manual.id);
  });

  it('loads legacy index and body pairs and can replace them in place', async () => {
    const storage = new BrowserStorageAdapter();
    const row = { id: 'v1', name: '旧战役', kind: 'save', savedAt: 3, finalTick: replay.finalTick,
      playerCivId: replay.players[0]!.civId, mapTemplateId: replay.mapTemplateId };
    await storage.setItem('match-archive-index', row.id, JSON.stringify(row));
    await storage.setItem('match-archive-replays', row.id, JSON.stringify(replay));
    const archive = new MatchArchive();
    expect(await archive.latestSave()).toEqual(row);
    expect(await archive.read(row.id)).toEqual({ ...row, replay });
    const saved = await archive.saveOrOverwrite(replay, 'save', { id: row.id });
    expect(await new MatchArchive().read(row.id)).toEqual(saved);
  });

  it('keeps the previous durable slot available after a low-quota overwrite falls back to this tab', async () => {
    const archive = new MatchArchive();
    const original = await archive.saveOrOverwrite(replay, 'save', { id: QUICKSAVE_ID });
    const localSet = localStorage.setItem;
    localStorage.setItem = (key, value) => {
      if (key.startsWith('empire:match-archive-replays:')) throw new Error('quota');
      localSet(key, value);
    };
    const later = await archive.saveOrOverwrite({ ...replay, finalTick: 200 }, 'save', { id: QUICKSAVE_ID });
    expect(later.volatile).toBe(true);
    expect(await archive.list()).toHaveLength(1);
    expect(await archive.read(QUICKSAVE_ID)).toEqual(later);
    expect(await new MatchArchive().read(QUICKSAVE_ID)).toEqual(original);
  });

  it('imports a portable save into a fresh manual slot and resumes its checked replay with progress', async () => {
    const second = { ...replay.players[0]!, playerId: 1, team: 1, colorIndex: 1 };
    const source = new ReplayRuntime({ ...replay, packIds: [BASE_CONTENT_PACK.id],
      players: [...replay.players, second], spawnLayout: undefined, commandLog: [], checksums: [] }, true).engine;
    source.step([{ type: 'debug_grant_resources', playerId: 0, resources: { food: 45, wood: 0, gold: 0, stone: 0 } }]);
    while (source.tick < 705) source.step();
    const doc = source.exportReplay();
    expect(doc.checksums.length).toBeGreaterThan(0);
    const archive = new MatchArchive();
    const meta = { camera: { x: 17, z: 11, zoom: 20 }, controlGroups: { 2: [4, 5] } };
    const slot = await archive.saveOrOverwrite(doc, 'save', { id: QUICKSAVE_ID, name: '渡河', meta });
    const json = exportArchiveJson(slot);
    expect(parseArchiveReplay(json)).toEqual(parseArchiveReplay(JSON.stringify(doc)));
    const imported = await archive.importJson(json, '移动设备');
    expect(imported).toMatchObject({ ...meta, name: '渡河', kind: 'save', kindTag: 'manual' });
    expect(imported.id).not.toBe(slot.id);
    const oldFile = await archive.importJson(JSON.stringify(doc), '旧版录像');
    expect(oldFile).toMatchObject({ name: '旧版录像', kind: 'save' });
    const progress: number[] = [];
    const restored = new ReplayRuntime(imported.replay, true).restore((done, total) => {
      expect(total).toBe(doc.finalTick);
      progress.push(done);
    });
    expect(progress.some(tick => tick > 0 && tick < 705)).toBe(true);
    expect(progress.at(-1)).toBe(705);
    expect(progress.every((tick, index) => index === 0 || tick >= progress[index - 1]!)).toBe(true);
    expect(restored.computeStateHash()).toBe(source.computeStateHash());
    source.step();
    restored.step();
    expect(restored.computeStateHash()).toBe(source.computeStateHash());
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
