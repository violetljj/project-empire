import { AgeIdSchema, PlayerHudStateSchema, ReplayDocumentSchema, type AgeId, type IStorageAdapter } from '@empire/contracts';
import { BrowserStorageAdapter } from './indexeddb-storage.js';
import { decodeReplayRecord, encodeReplayRecord, readReplayFile, replayFile } from './replay-codec.js';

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
  return JSON.stringify(portableDocument(entry));
}

function portableDocument(entry: ArchiveEntry) {
  return { ...entry.replay, archive: { name: entry.name, kind: entry.kind, meta: portableMeta(entry) } };
}

export function exportArchiveFile(entry: ArchiveEntry): Promise<Blob> { return replayFile(portableDocument(entry)); }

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

let localWrites: Promise<void> = Promise.resolve();

export class MatchArchive {
  constructor(private readonly storage: IStorageAdapter = new BrowserStorageAdapter()) {}

  private async mutate<T>(operation: () => Promise<T>): Promise<T> {
    // Web Locks span same-origin workers and tabs; IDB still commits the record and
    // index together when running in an older browser without the Locks API.
    let acquired = false;
    try {
      const locks = globalThis.navigator?.locks;
      if (locks) return await locks.request('empire:match-archive', () => {
        acquired = true;
        return operation();
      });
    } catch (error) {
      if (acquired || !(error instanceof DOMException && error.name === 'SecurityError')) throw error;
    }
    const result = localWrites.then(operation);
    localWrites = result.then(() => {}, () => {});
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
      const previous = options.id ? await this.stored(id) : null;
      const name = options.name?.trim() || previous?.name || (kind === 'save' ? '战场存档' : '对局录像');
      const row: IndexRow = summarize(replay, id, kind, name, options.meta);
      const key = options.id ? newId() : id;
      if (key !== id) row.recordKey = key;
      const record = await encodeReplayRecord(replay);
      if (this.storage instanceof BrowserStorageAdapter) {
        const volatile = this.storage.isVolatile(INDEX, id);
        const durable = volatile ? readSummary(await this.storage.getPersistentItem(INDEX, id), id) : previous;
        await this.storage.writeCheckpoint(id, RECORDS, record, INDEX, JSON.stringify(row), key, durable?.recordKey ?? durable?.id);
        if (volatile && previous) this.storage.forgetVolatile(RECORDS, previous.recordKey ?? id);
      } else {
        await this.storage.setItem(RECORDS, key, record);
        try { await this.storage.setItem(INDEX, id, JSON.stringify(row)); }
        catch (error) { await this.storage.deleteItem(RECORDS, key); throw error; }
        if (previous) await this.storage.deleteItem(RECORDS, previous.recordKey ?? id);
      }
      return { ...this.summary(row), replay };
    });
  }

  async importFile(file: Blob, fallbackName?: string, kind?: ArchiveKind): Promise<ArchiveEntry> {
    return this.importJson(await readReplayFile(file), fallbackName, kind);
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
      const row = await this.stored(id);
      if (!row) throw new Error('该档案已不存在。');
      const text = JSON.stringify({ ...row, name });
      if (this.storage instanceof BrowserStorageAdapter && this.storage.isVolatile(RECORDS, row.recordKey ?? id)) {
        this.storage.setVolatile(INDEX, id, text);
      } else await this.storage.setItem(INDEX, id, text);
    });
  }

  async list(): Promise<ArchiveSummary[]> {
    const keys = await this.storage.listKeys(INDEX);
    const rows = new Map<string, IndexRow>();
    await Promise.all(keys.map(async id => {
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
    const pair = await this.mutate(async () => {
      const row = await this.stored(id);
      if (!row) return null;
      const document = await this.storage.getItem(RECORDS, row.recordKey ?? id);
      return document === null ? null : { row: this.summary(row), document };
    });
    return pair && { ...pair.row, replay: parseArchiveReplay(await decodeReplayRecord(pair.document)) };
  }

  remove(id: string): Promise<void> {
    return this.mutate(async () => {
      const stored = await this.stored(id);
      const durable = this.storage instanceof BrowserStorageAdapter && this.storage.isVolatile(INDEX, id)
        ? readSummary(await this.storage.getPersistentItem(INDEX, id), id) : null;
      await this.storage.deleteItem(INDEX, id);
      if (stored) await this.storage.deleteItem(RECORDS, stored.recordKey ?? id);
      if (durable && durable.recordKey !== stored?.recordKey) await this.storage.deleteItem(RECORDS, durable.recordKey ?? id);
    });
  }
}

const browserStorage = new BrowserStorageAdapter();
export const matchArchive = new MatchArchive(browserStorage);

/** Called from the simulation worker so large replay documents stay off the render thread. */
export async function saveAutomaticMatch(replay: ArchiveReplay, meta?: ArchiveMeta): Promise<boolean> {
  const entry = await matchArchive.saveOrOverwrite(replay, 'save', { id: AUTOSAVE_ID, name: '自动存档', meta });
  return !entry.volatile;
}

let multiplayerViewer: number | undefined;

export function setMultiplayerArchiveViewer(playerId: number | undefined): void {
  multiplayerViewer = playerId;
}

export function saveArchiveEntry(replay: ArchiveReplay, kind: ArchiveKind, options?: string | ArchiveSaveOptions): Promise<ArchiveEntry> {
  const recording = multiplayerViewer === undefined ? replay : { ...replay, viewerPlayerId: multiplayerViewer };
  return matchArchive.saveOrOverwrite(recording, kind, typeof options === 'string' ? { name: options } : options);
}
