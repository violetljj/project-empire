import type { Vector3 } from 'three';
import { MILLI_TILE, type CivilizationDef, type EntityDef, type EntityId, type EntityRenderState, type MapDocument, type PlayerHudState, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { AssetManager } from '../assets/asset-manager.js';
import { SoundEngine } from '../audio/sound-engine.js';
import type { MinimapRenderer } from '../render/minimap.js';
import type { WorldRenderer, HoverBadgeInfo } from '../render/world-renderer.js';
import type { ClientBattleSnapshot, ClientToWorkerMsg } from '../worker/sim.worker.js';

export const registry = new ContentRegistry([BASE_CONTENT_PACK]);
export const assets = new AssetManager();
export const sound = new SoundEngine();

export const BUILD_TABS = ['eco', 'tech', 'mil', 'def'] as const;
export type BuildTab = typeof BUILD_TABS[number];

class GameState {
  worker: Worker | null = null;
  world: WorldRenderer | null = null;
  minimap: MinimapRenderer | null = null;
  currentMap: MapDocument | null = null;
  latestSnapshot: ClientBattleSnapshot | null = null;
  readonly selectedIds = new Set<EntityId>();
  readonly controlGroups = new Map<number, EntityId[]>();
  pendingPlacement: { defId: string; advance?: Extract<SimCommand, { type: 'advance_age' }> } | null = null;
  get pendingBuildDefId(): string | null { return this.pendingPlacement?.defId ?? null; }
  set pendingBuildDefId(defId: string | null) { this.pendingPlacement = defId ? { defId } : null; }
  villagerBuildTab: BuildTab = 'eco';
  attackOrder: 'attack_move' | 'attack_ground' | null = null;
  get attackMoveMode(): boolean { return this.attackOrder === 'attack_move'; }
  flareMode = false;
  matchEnded = false;
  currentHoverBadge: HoverBadgeInfo | null = null;
  lastCursorWorld: Vector3 | null = null;
}

export const game = new GameState();
export const canvas = document.getElementById('game-canvas') as HTMLCanvasElement;
const overlayCanvas = document.getElementById('overlay-canvas') as HTMLCanvasElement;
export const overlayCtx = overlayCanvas.getContext('2d')!;
export const minimapCanvas = document.getElementById('minimap-canvas') as HTMLCanvasElement;
const toastEl = document.getElementById('toast-banner') as HTMLDivElement;
let toastTimer: number | null = null;

export function syncOverlaySize(): void {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  overlayCanvas.width = Math.floor(window.innerWidth * dpr);
  overlayCanvas.height = Math.floor(window.innerHeight * dpr);
}

export function showLoadingToast(): void {
  toastEl.textContent = '正在布置战场…';
  toastEl.classList.remove('hidden');
}

/** Fades the boot splash out once the first battlefield is on screen. */
export function dismissBootSplash(): void {
  const splash = document.getElementById('boot-splash');
  if (!splash || splash.classList.contains('done')) return;
  splash.classList.add('done');
  window.setTimeout(() => splash.remove(), 600);
}

export type ToastTone = 'info' | 'success' | 'warn' | 'error';

export function showToast(text: string, tone: ToastTone = 'info'): void {
  toastEl.textContent = text;
  toastEl.dataset.tone = tone;
  // Re-mount so every message replays its entrance (and errors their shake).
  toastEl.classList.add('hidden');
  void toastEl.offsetWidth;
  toastEl.classList.remove('hidden');
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toastEl.classList.add('hidden'), tone === 'error' ? 2200 : 2800);
}

/** Centre-screen proclamation for an age advance. */
export function showAgeBanner(roman: string, ageName: string): void {
  document.getElementById('age-banner')?.remove();
  const banner = document.createElement('div');
  banner.id = 'age-banner';
  banner.setAttribute('role', 'status');
  banner.innerHTML = `<small>帝国晋升</small><strong>${ageName}</strong><i>${roman}</i>`;
  banner.addEventListener('animationend', () => banner.remove(), { once: true });
  document.getElementById('viewport-root')?.appendChild(banner);
}

export function setAttackMoveMode(enabled: boolean): void {
  setAttackOrder(enabled ? 'attack_move' : null);
}

export function setAttackOrder(order: GameState['attackOrder']): void {
  if (order) {
    setFlareMode(false);
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
  }
  game.attackOrder = order;
  canvas.classList.toggle('cursor-attack', !!order || game.flareMode);
}

export function canAttackGround(entity: EntityRenderState): boolean {
  if (entity.ownerId !== 0 || entity.kind !== 'unit' || entity.action === 'dead') return false;
  const def = registry.getEntity(entity.defId);
  return def.tags.includes('siege') && !!def.combat?.weapons.some(w => w.splashRadiusMilli > 0 && w.projectileSpeedMilliPerTick > 0);
}

export function canBuildWith(entity: EntityRenderState, building: EntityDef, civ: CivilizationDef): boolean {
  if (entity.ownerId !== 0 || entity.action === 'dead' || entity.kind !== 'unit') return false;
  const unit = registry.getEntity(entity.defId);
  if (unit.gatherer) return true;
  if (unit.canBuildTags?.some(tag => building.tags.includes(tag))) return true;
  return civ.hooks.some(({ event, params }) => event === 'onMatchStart' &&
    typeof params.fieldBuilderTag === 'string' && unit.tags.includes(params.fieldBuilderTag) &&
    Array.isArray(params.fieldBuildableTags) && params.fieldBuildableTags.some(tag => building.tags.includes(tag)));
}

export function setFlareMode(enabled: boolean): void {
  if (enabled) {
    game.attackOrder = null;
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
  }
  game.flareMode = enabled;
  canvas.classList.toggle('cursor-attack', enabled || !!game.attackOrder);
  document.getElementById('btn-flare')?.setAttribute('aria-pressed', String(enabled));
}

export function placeMapFlare(worldX: number, worldZ: number): void {
  const snapshot = game.latestSnapshot;
  if (!snapshot || !game.flareMode) return;
  const x = Math.max(0, Math.min(snapshot.mapWidth * MILLI_TILE - 1, Math.round(worldX * MILLI_TILE)));
  const y = Math.max(0, Math.min(snapshot.mapHeight * MILLI_TILE - 1, Math.round(worldZ * MILLI_TILE)));
  sendCommand({ type: 'map_flare', playerId: snapshot.viewerPlayerId, target: { x, y } });
  setFlareMode(false);
}

/** Rate at a completed market, including the owner's civilization and researched technology. */
export function getMarketFeePercent(player: PlayerHudState): number {
  const hooks = [...registry.getCivilization(player.civId).hooks];
  for (const id of player.researchedTechIds) hooks.push(...registry.getTech(id).hooks);
  let fee = 20;
  for (const hook of hooks) {
    const rate = hook.params.marketFeePercent;
    if (typeof rate === 'number' && Number.isInteger(rate) && rate >= 0) fee = Math.min(fee, rate);
  }
  return fee;
}

export function sendCommand(command: SimCommand): void {
  if (!game.worker) return;
  if (game.matchEnded && !command.type.startsWith('debug_')) return;
  const msg: ClientToWorkerMsg = { type: 'command', command };
  game.worker.postMessage(msg);
}

export function getSelectedEntities(): EntityRenderState[] {
  if (!game.latestSnapshot) return [];
  const list: EntityRenderState[] = [];
  for (const e of game.latestSnapshot.entities) {
    if (game.selectedIds.has(e.id)) list.push(e);
  }
  return list;
}

export function playSelectionSound(entity = getSelectedEntities()[0]): void {
  if (!entity) return;
  const { tags } = registry.getEntity(entity.defId);
  if (entity.kind === 'building') sound.playSelectBuilding(entity.defId, tags);
  else sound.playSelectUnit(tags);
}

export function centerOnTownCenter(): void {
  if (!game.latestSnapshot || !game.world) return;
  const tc = game.latestSnapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'town_center');
  if (tc) {
    game.world.cameraRig.focusOnTile(tc.x / MILLI_TILE, tc.y / MILLI_TILE);
  }
}

export function centerOnSelection(): void {
  if (!game.world) return;
  const sel = getSelectedEntities();
  if (sel.length === 0) return;
  let sx = 0;
  let sy = 0;
  for (const e of sel) {
    sx += e.x / MILLI_TILE;
    sy += e.y / MILLI_TILE;
  }
  game.world.cameraRig.focusOnTile(sx / sel.length, sy / sel.length);
}

export function canPlaceBuildingPreview(tileX: number, tileY: number, wTiles: number, hTiles: number): boolean {
  return buildingPlacementIssue(tileX, tileY, wTiles, hTiles) === undefined;
}

export function buildingPlacementIssue(tileX: number, tileY: number, wTiles: number, hTiles: number): 'blocked' | 'cliff' | undefined {
  const map = game.currentMap;
  if (!map || !game.latestSnapshot) return 'blocked';
  if (
    tileX < 1 ||
    tileY < 1 ||
    tileX + wTiles >= map.width - 1 ||
    tileY + hTiles >= map.height - 1
  ) {
    return 'blocked';
  }
  let low = Infinity, high = -Infinity;
  for (let dy = 0; dy < hTiles; dy++) {
    for (let dx = 0; dx < wTiles; dx++) {
      const index = (tileY + dy) * map.width + tileX + dx;
      const t = map.terrain[index];
      if (t === 'deep_water' || t === 'shallow_water') return 'blocked';
      const height = map.elevation[index]!;
      low = Math.min(low, height);
      high = Math.max(high, height);
    }
  }
  if (high - low > 1) return 'cliff';
  for (const e of game.latestSnapshot.entities) {
    if (e.kind === 'unit') continue;
    const ex = e.x / MILLI_TILE;
    const ey = e.y / MILLI_TILE;
    const halfW = (e.footprintTilesX ?? 1) * 0.5;
    const halfH = (e.footprintTilesY ?? 1) * 0.5;
    const overlapX = tileX < ex + halfW && tileX + wTiles > ex - halfW;
    const overlapY = tileY < ey + halfH && tileY + hTiles > ey - halfH;
    if (overlapX && overlapY) return 'blocked';
  }
}
