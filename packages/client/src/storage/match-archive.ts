import { AgeIdSchema, PlayerHudStateSchema, ReplayDocumentSchema, type AgeId, type IStorageAdapter } from '@empire/contracts';
import { BrowserStorageAdapter } from './indexeddb-storage.js';

const INDEX = 'match-archive-index';
const RECORDS = 'match-archive-replays';
export const AUTOSAVE_ID = 'autosave';
export const QUICKSAVE_ID = 'quicksave';

export type ArchiveKind = 'save' | 'replay';

const archiveReplaySchema = ReplayDocumentSchema.extend({
  viewerPlayerId: PlayerHudStateSchema.shape.playerId.optional(),
  players: ReplayDocumentSchema.shape.players.element.extend({
    defeated: PlayerHudStateSchema.shape.defeated.optional(),
  }).array().min(1),
});
type ArchiveReplay = typeof archiveReplaySchema._output;

export interface ArchiveMeta {
  age?: AgeId;
  playerCount?: number;
  population?: number;
  populationCap?: number;
  camera?: { x: number; z: number; zoom: number; azimuth?: number; pitch?: number };
  controlGroups?: Record<string, number[]>;
  kindTag?: 'auto' | 'quick' | 'manual';
}

export interface ArchiveSaveOptions {
  id?: string;
  name?: string;
  meta?: ArchiveMeta;
}

export interface ArchiveSummary extends ArchiveMeta {
  id: string;
  name: string;
  kind: ArchiveKind;
  savedAt: number;
  finalTick: number;
  mapTemplateId: string;
  playerCivId: string;
  volatile?: boolean;
}

export interface ArchiveEntry extends ArchiveSummary {
  replay: ArchiveReplay;
}

// Older records and the worker's atomic autosave use the slot ID directly.
interface IndexRow extends ArchiveSummary { recordKey?: string }

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function finite(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

// Portable UI fields are outside the replay contract and cannot override slot identity or match rules.
function portableMeta(value: unknown): ArchiveMeta {
  const meta: ArchiveMeta = {};
  if (!isObject(value)) return meta;
  const age = AgeIdSchema.safeParse(value.age);
  if (age.success) meta.age = age.data;
  for (const key of ['playerCount', 'population', 'populationCap'] as const) {
    const count = value[key];
    if (finite(count) && Number.isSafeInteger(count) && count >= 0) meta[key] = count;
  }
  const c = value.camera;
  if (isObject(c) && finite(c.x) && finite(c.z) && finite(c.zoom) && c.zoom > 0) {
    meta.camera = { x: c.x, z: c.z, zoom: c.zoom };
    if (finite(c.azimuth)) meta.camera.azimuth = c.azimuth;
    if (finite(c.pitch)) meta.camera.pitch = c.pitch;
  }
  if (isObject(value.controlGroups)) {
    meta.controlGroups = {};
    for (const [group, members] of Object.entries(value.controlGroups)) {
      if (/^[1-9]$/.test(group) && Array.isArray(members)) {
        meta.controlGroups[group] = members.filter((id): id is number => Number.isSafeInteger(id) && id >= 0);
      }
    }
  }
  return meta;
}

function validatedReplay(value: unknown): ArchiveReplay {
  const result = archiveReplaySchema.safeParse(value);
  if (!result.success) throw new Error('该文件缺少有效的对局录像或玩家席位。');
  return result.data;
}

export function parseArchiveReplay(text: string): ArchiveReplay {
  return validatedReplay(JSON.parse(text));
}

export function exportArchiveJson(entry: ArchiveEntry): string {
  return JSON.stringify({ ...entry.replay, archive: { name: entry.name, kind: entry.kind, meta: portableMeta(entry) } });
}

export function archiveFinalTick(replay: ArchiveReplay): number {
  if (replay.finalTick !== undefined) return replay.finalTick;
  let last = -1;
  for (const { tick } of replay.commandLog) last = Math.max(last, tick);
  for (const { tick } of replay.checksums) last = Math.max(last, tick);
  return last + 1;
}

function readSummary(text: string | null, id: string): IndexRow | null {
  if (text === null) return null;
  try {
    const row: IndexRow | null = JSON.parse(text);
    return row?.id === id && typeof row.name === 'string' && (row.kind === 'save' || row.kind === 'replay') &&
      Number.isSafeInteger(row.savedAt) && Math.abs(row.savedAt) <= 8.64e15 && Number.isSafeInteger(row.finalTick) &&
      typeof row.mapTemplateId === 'string' && typeof row.playerCivId === 'string' &&
      (row.recordKey === undefined || typeof row.recordKey === 'string') ? row : null;
  } catch { return null; }
}

function newId(): string {
  return globalThis.crypto.randomUUID?.() ?? `${Date.now()}-${globalThis.crypto.getRandomValues(new Uint32Array(2)).join('-')}`;
}

function summarize(replay: ArchiveReplay, id: string, kind: ArchiveKind, name: string, meta?: ArchiveMeta): ArchiveSummary {
  const viewer = replay.players.find(p => p.playerId === replay.viewerPlayerId)
    ?? replay.players.find(p => !p.defeated) ?? replay.players[0];
  if (!viewer) throw new Error('无法保存没有玩家席位的对局。');
  return {
    ...meta, id, kind, name, savedAt: Date.now(), playerCount: replay.players.length,
    finalTick: archiveFinalTick(replay), mapTemplateId: replay.mapTemplateId, playerCivId: viewer.civId,
    kindTag: id === QUICKSAVE_ID ? 'quick' : id === AUTOSAVE_ID ? 'auto' : kind === 'save' ? 'manual' : undefined,
  };
}

function pinned(id: string): number {
  return id === QUICKSAVE_ID || id === AUTOSAVE_ID ? 1 : 0;
}

export class MatchArchive {
  private readonly transient = new Map<string, IndexRow>();
  private writes: Promise<void> = Promise.resolve();

  constructor(private readonly storage: IStorageAdapter = new BrowserStorageAdapter()) {}

  private mutate<T>(operation: () => Promise<T>): Promise<T> {
    const result = this.writes.then(operation);
    this.writes = result.then(() => {}, () => {});
    return result;
  }

  private async stored(id: string): Promise<IndexRow | null> {
    return readSummary(await this.storage.getItem(INDEX, id), id);
  }

  private isVolatile(namespace: string, key: string): boolean {
    return this.storage instanceof BrowserStorageAdapter && this.storage.isVolatile(namespace, key);
  }

  private summary({ recordKey: _, ...summary }: IndexRow): ArchiveSummary {
    if (this.isVolatile(INDEX, summary.id)) summary.volatile = true;
    return summary;
  }

  save(replay: ArchiveReplay, kind: ArchiveKind, name?: string): Promise<ArchiveEntry> {
    return this.saveOrOverwrite(replay, kind, { name });
  }

  saveOrOverwrite(replay: ArchiveReplay, kind: ArchiveKind, options: ArchiveSaveOptions = {}): Promise<ArchiveEntry> {
    return this.mutate(async () => {
      const id = options.id ?? newId();
      const stored = options.id ? await this.stored(id) : null;
      const tab = this.transient.get(id);
      const previous = tab ?? stored;
      const name = options.name?.trim() || previous?.name || (kind === 'save' ? '战场存档' : '对局录像');
      const row: IndexRow = summarize(replay, id, kind, name, options.meta);
      // Stage overwrites under a fresh key. Readers keep the previous complete slot
      // even when the replacement exceeds quota or the index write fails.
      const key = options.id ? newId() : id;
      if (key !== id) row.recordKey = key;
      await this.storage.setItem(RECORDS, key, JSON.stringify(replay));
      if (this.isVolatile(RECORDS, key)) {
        row.volatile = true;
        this.transient.set(id, row);
      } else {
        try { await this.storage.setItem(INDEX, id, JSON.stringify(row)); }
        catch (error) { await this.storage.deleteItem(RECORDS, key); throw error; }
        this.transient.delete(id);
        if (stored && !this.isVolatile(INDEX, id)) await this.storage.deleteItem(RECORDS, stored.recordKey ?? id);
      }
      if (tab) await this.storage.deleteItem(RECORDS, tab.recordKey ?? id);
      return { ...this.summary(row), replay };
    });
  }

  async importJson(text: string, fallbackName?: string, kind?: ArchiveKind): Promise<ArchiveEntry> {
    const data: unknown = JSON.parse(text);
    const replay = validatedReplay(data);
    const archive = isObject(data) && isObject(data.archive) ? data.archive : {};
    return this.saveOrOverwrite(replay, kind ?? (archive.kind === 'replay' ? 'replay' : 'save'), {
      name: typeof archive.name === 'string' && archive.name.trim() ? archive.name : fallbackName,
      meta: portableMeta(archive.meta),
    });
  }

  rename(id: string, newName: string): Promise<void> {
    return this.mutate(async () => {
      const name = newName.trim();
      if (!name) throw new Error('请输入存档名称。');
      const tab = this.transient.get(id);
      const row = tab ?? await this.stored(id);
      if (!row) throw new Error('该档案已不存在。');
      if (tab) this.transient.set(id, { ...tab, name });
      else await this.storage.setItem(INDEX, id, JSON.stringify({ ...row, name }));
    });
  }

  async list(): Promise<ArchiveSummary[]> {
    const keys = await this.storage.listKeys(INDEX);
    const rows = new Map(this.transient);
    await Promise.all(keys.map(async id => {
      if (rows.has(id)) return;
      const row = await this.stored(id);
      if (row) rows.set(id, row);
    }));
    return [...rows.values()].map(row => this.summary(row))
      .sort((a, b) => pinned(b.id) - pinned(a.id) || b.savedAt - a.savedAt || a.id.localeCompare(b.id));
  }

  async latestSave(): Promise<ArchiveSummary | null> {
    let latest: ArchiveSummary | null = null;
    for (const row of await this.list()) {
      if (row.kind === 'save' && (!latest || row.savedAt > latest.savedAt)) latest = row;
    }
    return latest;
  }

  async read(id: string): Promise<ArchiveEntry | null> {
    const row = this.transient.get(id) ?? await this.stored(id);
    if (!row) return null;
    const document = await this.storage.getItem(RECORDS, row.recordKey ?? id);
    return document === null ? null : { ...this.summary(row), replay: parseArchiveReplay(document) };
  }

  remove(id: string): Promise<void> {
    return this.mutate(async () => {
      const tab = this.transient.get(id);
      const stored = await this.stored(id);
      await this.storage.deleteItem(INDEX, id);
      this.transient.delete(id);
      if (stored) await this.storage.deleteItem(RECORDS, stored.recordKey ?? id);
      if (tab) await this.storage.deleteItem(RECORDS, tab.recordKey ?? id);
    });
  }
}

const browserStorage = new BrowserStorageAdapter();
export const matchArchive = new MatchArchive(browserStorage);

/** Called from the simulation worker so large replay documents stay off the render thread. */
export function saveAutomaticMatch(replay: ArchiveReplay, meta?: ArchiveMeta): Promise<boolean> {
  const summary = summarize(replay, AUTOSAVE_ID, 'save', '自动存档', meta);
  return browserStorage.writeCheckpoint(AUTOSAVE_ID, RECORDS, JSON.stringify(replay), INDEX, JSON.stringify(summary));
}

let multiplayerViewer: number | undefined;

export function setMultiplayerArchiveViewer(playerId: number | undefined): void {
  multiplayerViewer = playerId;
}

export function saveArchiveEntry(replay: ArchiveReplay, kind: ArchiveKind, options?: string | ArchiveSaveOptions): Promise<ArchiveEntry> {
  const recording = multiplayerViewer === undefined ? replay : { ...replay, viewerPlayerId: multiplayerViewer };
  return matchArchive.saveOrOverwrite(recording, kind, typeof options === 'string' ? { name: options } : options);
}
