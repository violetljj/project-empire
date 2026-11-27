import { PlayerHudStateSchema, ReplayDocumentSchema, type IStorageAdapter } from '@empire/contracts';
import { BrowserStorageAdapter } from './indexeddb-storage.js';

const INDEX = 'match-archive-index';
const RECORDS = 'match-archive-replays';
export const AUTOSAVE_ID = 'autosave';

export type ArchiveKind = 'save' | 'replay';

// Seat and outcome belong to the local recording, outside the simulation's replay inputs.
const archiveReplaySchema = ReplayDocumentSchema.extend({
  viewerPlayerId: PlayerHudStateSchema.shape.playerId.optional(),
  players: ReplayDocumentSchema.shape.players.element.extend({
    defeated: PlayerHudStateSchema.shape.defeated.optional(),
  }).array().min(1),
});
type ArchiveReplay = typeof archiveReplaySchema._output;

export interface ArchiveSummary {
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

export function parseArchiveReplay(text: string): ArchiveReplay {
  const result = archiveReplaySchema.safeParse(JSON.parse(text));
  if (!result.success) {
    throw new Error('该文件缺少有效的对局录像或玩家席位。');
  }
  return result.data;
}

export function archiveFinalTick(replay: ArchiveReplay): number {
  if (replay.finalTick !== undefined) return replay.finalTick;
  let last = -1;
  for (const { tick } of replay.commandLog) last = Math.max(last, tick);
  for (const { tick } of replay.checksums) last = Math.max(last, tick);
  return last + 1;
}

function readSummary(text: string | null, id: string): ArchiveSummary | null {
  if (text === null) return null;
  try {
    const row: ArchiveSummary | null = JSON.parse(text);
    return row?.id === id && typeof row.name === 'string' && (row.kind === 'save' || row.kind === 'replay') &&
      Number.isSafeInteger(row.savedAt) && Math.abs(row.savedAt) <= 8.64e15 && Number.isSafeInteger(row.finalTick) &&
      typeof row.mapTemplateId === 'string' && typeof row.playerCivId === 'string' ? row : null;
  } catch { return null; }
}

function summarize(replay: ArchiveReplay, id: string, kind: ArchiveKind, name: string): ArchiveSummary {
  const viewer = replay.players.find(p => p.playerId === replay.viewerPlayerId)
    ?? replay.players.find(p => !p.defeated) ?? replay.players[0];
  if (!viewer) throw new Error('无法保存没有玩家席位的对局。');
  return {
    id, kind, name, savedAt: Date.now(),
    finalTick: archiveFinalTick(replay), mapTemplateId: replay.mapTemplateId,
    playerCivId: viewer.civId,
  };
}

export class MatchArchive {
  private readonly transient = new Map<string, ArchiveSummary>();

  constructor(private readonly storage: IStorageAdapter = new BrowserStorageAdapter()) {}

  async save(replay: ArchiveReplay, kind: ArchiveKind, name?: string): Promise<ArchiveEntry> {
    const id = globalThis.crypto.randomUUID?.() ?? `${Date.now()}-${globalThis.crypto.getRandomValues(new Uint32Array(2)).join('-')}`;
    const label = kind === 'save' ? '战场存档' : '对局录像';
    const summary = summarize(replay, id, kind, name?.trim() || label);
    // The index is small, so listing the library never needs to load the command logs.
    await this.storage.setItem(RECORDS, id, JSON.stringify(replay));
    try {
      const tabOnly = this.storage instanceof BrowserStorageAdapter && this.storage.isVolatile(RECORDS, id);
      if (tabOnly) {
        summary.volatile = true;
        this.transient.set(id, summary);
      } else {
        await this.storage.setItem(INDEX, id, JSON.stringify(summary));
      }
      return { ...this.withVisibility(summary), replay };
    } catch (error) {
      await this.storage.deleteItem(RECORDS, id);
      throw error;
    }
  }

  async list(): Promise<ArchiveSummary[]> {
    const keys = await this.storage.listKeys(INDEX);
    const stored = await Promise.all(keys.map(async id => readSummary(await this.storage.getItem(INDEX, id), id)));
    const summaries = [...stored, ...this.transient.values()];
    return summaries.flatMap(summary => summary ? [this.withVisibility(summary)] : [])
      .sort((a, b) => Number(b.id === AUTOSAVE_ID) - Number(a.id === AUTOSAVE_ID)
        || b.savedAt - a.savedAt || a.id.localeCompare(b.id));
  }

  async read(id: string): Promise<ArchiveEntry | null> {
    const summary = this.transient.get(id) ?? readSummary(await this.storage.getItem(INDEX, id), id);
    if (!summary) return null;
    const document = await this.storage.getItem(RECORDS, id);
    return document === null ? null : { ...this.withVisibility(summary), replay: parseArchiveReplay(document) };
  }

  async remove(id: string): Promise<void> {
    this.transient.delete(id);
    await this.storage.deleteItem(INDEX, id);
    await this.storage.deleteItem(RECORDS, id);
  }

  private withVisibility(summary: ArchiveSummary): ArchiveSummary {
    if (this.storage instanceof BrowserStorageAdapter && this.storage.isVolatile(INDEX, summary.id)) {
      return { ...summary, volatile: true };
    }
    return summary;
  }
}

const browserStorage = new BrowserStorageAdapter();
export const matchArchive = new MatchArchive(browserStorage);

/** Called from the simulation worker so large replay documents stay off the render thread. */
export function saveAutomaticMatch(replay: ArchiveReplay): Promise<boolean> {
  const summary = summarize(replay, AUTOSAVE_ID, 'save', '自动存档');
  return browserStorage.writeCheckpoint(AUTOSAVE_ID, RECORDS, JSON.stringify(replay), INDEX, JSON.stringify(summary));
}

let multiplayerViewer: number | undefined;

export function setMultiplayerArchiveViewer(playerId: number | undefined): void {
  multiplayerViewer = playerId;
}

export function saveArchiveEntry(replay: ArchiveReplay, kind: ArchiveKind, name?: string): Promise<ArchiveEntry> {
  const recording = multiplayerViewer === undefined ? replay : { ...replay, viewerPlayerId: multiplayerViewer };
  return matchArchive.save(recording, kind, name);
}
