import type { RenderSnapshot } from '@empire/contracts';
import {
  AUTOSAVE_ID, QUICKSAVE_ID, matchArchive, saveArchiveEntry,
  type ArchiveEntry, type ArchiveMeta, type ArchiveSaveOptions,
} from '../storage/match-archive.js';
import { ArchiveModal } from '../ui/archive-modal.js';
import { formatMatchTime } from '../ui/postmatch-charts.js';
import type { LoadingCurtain } from '../ui/loading-curtain.js';
import { game, registry, showToast, updateBootProgress } from './game-state.js';
import type { MatchRecordings } from './match-recordings.js';

function writeRestriction(): string | undefined {
  if (game.multiplayer) return '联机中由房间同步战局，回到首页后可读取本地进度。';
  if (game.readOnly) return '当前处于观战模式，可以观看录像，无法保存可玩进度。';
  if (game.matchEnded) return '本局已结束，可在结算页保存录像。';
  if (!game.latestSnapshot || !game.currentMap || !game.worker) return '请在单人对局中保存进度。';
}

export function captureArchiveMeta(): ArchiveMeta {
  const snapshot = game.latestSnapshot;
  const player = snapshot?.players.find(p => p.playerId === game.localPlayerId);
  const rig = game.world?.cameraRig;
  const controlGroups: Record<string, number[]> = {};
  for (const [slot, ids] of game.controlGroups) {
    if (slot >= 1 && slot <= 9 && ids.length) controlGroups[slot] = [...ids];
  }
  return {
    age: player?.age, playerCount: snapshot?.players.length,
    population: player?.population, populationCap: player?.populationCap,
    camera: rig && { x: rig.target.x, z: rig.target.z, zoom: rig.frustumHeight, azimuth: rig.azimuth, pitch: rig.pitch },
    controlGroups,
  };
}

function defaultName(): string {
  const snapshot = game.latestSnapshot!;
  const player = snapshot.players.find(p => p.playerId === game.localPlayerId);
  const map = game.currentMap!;
  return [document.getElementById('map-name')?.textContent || registry.mapTemplates.get(map.templateId)?.displayName || map.templateId,
    player && (registry.civilizations.get(player.civId)?.displayName ?? player.civId),
    [player && (registry.ages.get(player.age)?.displayName ?? player.age), formatMatchTime(snapshot.tick)].filter(Boolean).join(' '),
  ].filter(Boolean).join(' · ');
}

/** Apply only after the new renderer and its default opening camera are in place. */
export function restoreArchiveView(entry: ArchiveMeta, snapshot: RenderSnapshot, garrisonedUnitIds: readonly number[] = []): void {
  const camera = entry.camera;
  const rig = game.world?.cameraRig;
  if (camera && rig) {
    rig.frustumHeight = camera.zoom;
    rig.zoomBy(0);
    rig.azimuth = camera.azimuth ?? rig.azimuth;
    rig.pitch = camera.pitch ?? rig.pitch;
    rig.orbitByScreenDelta(0, 0);
    rig.focusOnTile(camera.x, camera.z);
    // focusOnTile leaves a two-tile margin; panning can legitimately reach the map edge.
    rig.target.x = camera.x;
    rig.target.z = camera.z;
    rig.panByScreenDelta(0, 0, 1);
  }
  game.controlGroups.clear();
  if (!entry.controlGroups) return;
  const alive = new Set(snapshot.entities.filter(e => e.hp > 0).map(e => e.id));
  for (const id of garrisonedUnitIds) alive.add(id);
  for (let slot = 1; slot <= 9; slot++) {
    const members = entry.controlGroups[slot]?.filter(id => alive.has(id));
    if (members?.length) game.controlGroups.set(slot, [...new Set(members)]);
  }
}

export function showRestoreProgress(curtain: LoadingCurtain, done: number, total: number): void {
  const ratio = total > 0 ? Math.min(1, Math.max(0, done / total)) : 1;
  const status = `正在还原战局进度 ${Math.round(ratio * 100)}%（${formatMatchTime(done)} / ${formatMatchTime(total)}）`;
  // The curtain reserves 33–67% of overall loading for the worker, then loads the renderer.
  const overall = 33 + Math.round(34 * ratio);
  if (curtain.root.hidden) { updateBootProgress(overall, status); return; }
  curtain.root.querySelector('.lc-stage')!.textContent = status;
  curtain.root.querySelector('.lc-percent')!.textContent = `总进度 ${overall}%`;
  curtain.root.querySelector('.lc-track')!.setAttribute('aria-valuenow', String(overall));
  curtain.root.querySelector<HTMLElement>('.lc-track i')!.style.transform = `scaleX(${overall / 100})`;
}

export class SaveLoadController {
  private readonly modal: ArchiveModal;
  private visit = 0;
  private quickWrite?: Promise<boolean>;

  constructor(private readonly recordings: MatchRecordings, private readonly launch: (entry: ArchiveEntry) => void) {
    this.modal = new ArchiveModal({ registry, onOpen: entry => {
      if (game.multiplayer) { showToast('请先退出联机房间，再打开本地战局。', 'warn'); return; }
      this.launch(entry);
    } });
  }

  hide(): void {
    ++this.visit;
    this.modal.hide();
  }

  show(forSave = false): void {
    const reason = writeRestriction();
    if (forSave && reason) { showToast(reason, 'warn'); return; }
    this.modal.show(reason ? undefined : {
      defaultName: defaultName(),
      save: (name, id) => this.save({ name, id }),
    });
  }

  private async save(options: ArchiveSaveOptions): Promise<ArchiveEntry> {
    const reason = writeRestriction();
    if (reason) throw new Error(reason);
    const meta = captureArchiveMeta();
    const replay = await this.recordings.capture();
    return saveArchiveEntry(replay, 'save', { ...options, meta });
  }

  quickSave(): void {
    const reason = writeRestriction();
    if (reason) { showToast(reason, 'warn'); return; }
    if (this.quickWrite) return;
    this.quickWrite = this.save({ id: QUICKSAVE_ID, name: defaultName() }).then(entry => {
      showToast(entry.volatile ? '快速存档仅保存在当前页面。' : '已快速保存 · F8 可读取',
        entry.volatile ? 'warn' : 'success');
      return true;
    }).catch((error: unknown) => {
      showToast(`快速保存失败：${error instanceof Error ? error.message : String(error)}`, 'error');
      return false;
    }).finally(() => { this.quickWrite = undefined; });
  }

  async load(id?: string): Promise<void> {
    if (game.multiplayer) { showToast('请先退出联机房间，再读取本地进度。', 'warn'); return; }
    if (game.worker && !game.latestSnapshot) return;
    const visit = ++this.visit;
    try {
      if (!id) {
        // F5 reports a failed write. F8 can still read the last successful quick or automatic slot.
        await this.quickWrite;
        const saves = await matchArchive.list();
        id = saves.filter(s => s.kind === 'save' && (s.id === AUTOSAVE_ID || s.id === QUICKSAVE_ID))
          .sort((a, b) => b.savedAt - a.savedAt)[0]?.id;
      }
      const entry = id && await matchArchive.read(id);
      if (visit !== this.visit) return;
      if (!entry || entry.kind !== 'save') {
        showToast(id ? '这份存档已被移除。' : '还没有快存或自动存档。按 F5 可快速保存。', 'warn');
        return;
      }
      this.launch(entry);
    } catch (error) {
      if (visit === this.visit) showToast(`读取失败：${error instanceof Error ? error.message : String(error)}`, 'error');
    }
  }
}
