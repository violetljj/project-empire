import type { Vector3 } from 'three';
import { MILLI_TILE, type CivilizationDef, type ContentPack, type EntityDef, type EntityId, type EntityRenderState, type FlareIntent, type MapDocument, type PlayerHudState, type SimCommand } from '@empire/contracts';
import type { LockstepClient } from '../net/lockstep-client.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { AssetManager } from '../assets/asset-manager.js';
import { placementFor, type PlacementRule } from '../render/build-placement.js';
import { SoundEngine } from '../audio/sound-engine.js';
import { isFemaleVillager } from '../render/villager-gender.js';
import { rememberGroundOrder } from '../render/queue-path-visuals.js';
import type { MinimapRenderer } from '../render/minimap.js';
import type { WorldRenderer, HoverBadgeInfo } from '../render/world-renderer.js';
import type { ClientBattleSnapshot, ClientToWorkerMsg } from '../worker/sim.worker.js';

const baseRegistry = new ContentRegistry([BASE_CONTENT_PACK]);
let activeRegistry = baseRegistry;
const registryMethods = new Map<PropertyKey, unknown>();

// Panels and renderers keep this reference across sessions. Their lookups must
// follow the active simulation's content when an old save is resumed.
export const registry = new Proxy(baseRegistry, {
  get(_target, key) {
    const value: unknown = Reflect.get(activeRegistry, key);
    if (typeof value !== 'function') return value;
    if (!registryMethods.has(key)) registryMethods.set(key, value.bind(activeRegistry));
    return registryMethods.get(key);
  },
});

export function setSessionContent(pack?: ContentPack): void {
  activeRegistry = pack ? new ContentRegistry([pack]) : baseRegistry;
  registryMethods.clear();
}
export const assets = new AssetManager(registry);
export const sound = new SoundEngine();
(import.meta as ImportMeta & { hot?: { dispose(cb: () => void): void } }).hot?.dispose(() => sound.dispose());

export const BUILD_TABS = ['eco', 'tech', 'mil', 'def'] as const;
export type BuildTab = typeof BUILD_TABS[number];

class GameState {
  localPlayerId = 0;
  network: LockstepClient | null = null;
  get multiplayer(): boolean { return this.network !== null; }
  multiplayerAutopilotAllowed = false;
  get autopilotAllowed(): boolean { return !this.multiplayer || this.multiplayerAutopilotAllowed; }
  worker: Worker | null = null;
  world: WorldRenderer | null = null;
  minimap: MinimapRenderer | null = null;
  currentMap: MapDocument | null = null;
  latestSnapshot: ClientBattleSnapshot | null = null;
  readonly selectedIds = new Set<EntityId>();
  private subgroup?: { ids: Set<EntityId>; defId: string; map: MapDocument | null };

  clearSubgroupFocus(): void { this.subgroup = undefined; }

  focusedSubgroup(): { members: EntityRenderState[]; defId: string } | undefined {
    const focus = this.subgroup;
    if (!focus) return;
    const members = this.latestSnapshot?.entities.filter(e => focus.ids.has(e.id) &&
      e.ownerId === this.localPlayerId && e.hp > 0 && e.action !== 'dead') ?? [];
    const selected = members.filter(e => e.defId === focus.defId);
    if (focus.map !== this.currentMap || !selected.length || selected.length !== this.selectedIds.size ||
        !selected.every(e => this.selectedIds.has(e.id))) {
      this.clearSubgroupFocus();
      return;
    }
    return { members, defId: focus.defId };
  }

  cycleSubgroup(): boolean {
    const previous = this.focusedSubgroup();
    const members = previous?.members ?? getSelectedEntities();
    if (members.some(e => e.ownerId !== this.localPlayerId || e.kind !== 'unit' || e.action === 'dead' || e.hp <= 0)) return false;
    const types = [...new Set(members.map(e => e.defId))];
    if (types.length < 2) return false;
    const index = previous ? types.indexOf(previous.defId) + 1 : 0;
    if (index === types.length) {
      this.clearSubgroupFocus();
      this.selectedIds.clear();
      for (const e of members) this.selectedIds.add(e.id);
      return true;
    }
    const defId = types[index]!;
    this.subgroup = { ids: new Set(members.map(e => e.id)), defId, map: this.currentMap };
    this.selectedIds.clear();
    for (const e of members) if (e.defId === defId) this.selectedIds.add(e.id);
    return true;
  }
  readonly controlGroups = new Map<number, EntityId[]>();
  pendingPlacement: { defId: string; advance?: Extract<SimCommand, { type: 'advance_age' }> } | null = null;
  get pendingBuildDefId(): string | null { return this.pendingPlacement?.defId ?? null; }
  set pendingBuildDefId(defId: string | null) { this.pendingPlacement = defId ? { defId } : null; }
  villagerBuildTab: BuildTab = 'eco';
  attackOrder: 'attack_move' | 'attack_ground' | 'land_transport' | 'set_rally' | null = null;
  get attackMoveMode(): boolean { return this.attackOrder === 'attack_move'; }
  flareMode = false;
  flareIntent: FlareIntent = 'ping';
  matchEnded = false;
  sandboxContinued = false;
  /** Match rules forbid stance changes (classic conquest); hides diplomacy and terms. */
  diplomacyLocked = false;
  readOnly = false;
  currentHoverBadge: HoverBadgeInfo | null = null;
  lastCursorWorld: Vector3 | null = null;

  canContinueSandbox(): boolean {
    return this.matchEnded && !this.readOnly && !this.multiplayer &&
      !!this.latestSnapshot?.players.some(p => p.playerId === this.localPlayerId && !p.defeated);
  }

  continueSandbox(): void {
    this.matchEnded = false;
    this.sandboxContinued = true;
  }

  /** Commit a Worker-confirmed handoff when the new country's snapshot is painted. */
  takeoverSeat(playerId: number): void {
    this.localPlayerId = playerId;
    this.readOnly = false;
    this.selectedIds.clear();
    this.controlGroups.clear();
    this.clearSubgroupFocus();
    this.pendingPlacement = null;
    this.currentHoverBadge = null;
    setAttackOrder(null);
    setFlareMode(false);
    this.world?.updateBuildGhost(0, 0, 1, 1, false);
  }
}

export const game = new GameState();

export function clearSubgroupFocus(): void { game.clearSubgroupFocus(); }

export function isMilitaryUnit(entity: EntityRenderState): boolean {
  if (entity.kind !== 'unit' || entity.hp <= 0 || entity.action === 'dead') return false;
  const tags = registry.getEntity(entity.defId).tags;
  return tags.includes('military') && !tags.includes('villager') && !tags.includes('king');
}

export function isIdleMilitary(entity: EntityRenderState): boolean {
  return entity.action === 'idle' && !entity.queuedWaypoints?.length && isMilitaryUnit(entity);
}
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

const BOOT_TIPS = [
  '高地弓手向坡下放箭，射程多一格。',
  '长枪兵停步面向来敌，可架枪迎击骑兵。',
  '右击己方石墙，让选中的步弓手登上城垛。',
  '按住右键拖动，为部队拉开阵线。',
  '按住 Shift 连点右键，为斥候规划路线。',
  '多名步兵可进驻冲车，加快推进。',
];
let bootTipTimer: number | undefined;
let bootTipIndex = Math.floor(Math.random() * BOOT_TIPS.length);

export function updateBootProgress(percent: number, status?: string): void {
  const splash = document.getElementById('boot-splash');
  if (!splash || splash.classList.contains('done') || splash.dataset.failed === 'true') return;
  const clamped = Math.max(4, Math.min(100, Math.round(percent)));
  document.getElementById('boot-track')!.setAttribute('aria-valuenow', String(clamped));
  document.getElementById('boot-fill')!.style.width = `${clamped}%`;
  document.getElementById('boot-pct')!.textContent = `${clamped}%`;
  const label = document.getElementById('boot-status')!;
  if (status && label.textContent !== status) label.textContent = status;
  if (bootTipTimer === undefined) {
    const tip = document.getElementById('boot-tip')!;
    const nextTip = () => {
      tip.textContent = BOOT_TIPS[bootTipIndex]!;
      bootTipIndex = (bootTipIndex + 1) % BOOT_TIPS.length;
    };
    nextTip();
    bootTipTimer = window.setInterval(nextTip, 6500);
  }
}

/** An unexpected startup failure leaves one keyboard-accessible way back in. */
export function showBootFailure(cause: unknown): void {
  console.error('Game startup failed', cause);
  const splash = document.getElementById('boot-splash');
  if (!splash || splash.classList.contains('done')) return;
  window.clearInterval(bootTipTimer);
  bootTipTimer = undefined;
  splash.dataset.failed = 'true';
  document.getElementById('boot-tip')!.textContent = '重新载入后将再次准备游戏。';
  document.getElementById('boot-status')!.textContent = '游戏未能启动';
  document.getElementById('boot-track')!.hidden = true;
  document.getElementById('boot-pct')!.hidden = true;
  const retry = document.getElementById('boot-retry') as HTMLButtonElement;
  retry.hidden = false;
  retry.onclick = () => window.location.reload();
  retry.focus();
}

/** Release the splash as soon as the first battlefield is ready. */
export function dismissBootSplash(): void {
  const splash = document.getElementById('boot-splash');
  if (!splash || splash.classList.contains('done')) return;
  updateBootProgress(100, '载入完成');
  window.clearInterval(bootTipTimer);
  bootTipTimer = undefined;
  splash.classList.add('done');
  window.setTimeout(() => splash.remove(), 220);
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
  if (entity.ownerId !== game.localPlayerId || entity.kind !== 'unit' || entity.action === 'dead') return false;
  const def = registry.getEntity(entity.defId);
  return def.tags.includes('siege') && !!def.combat?.weapons.some(w => w.splashRadiusMilli > 0 && w.projectileSpeedMilliPerTick > 0);
}

export function canBuildWith(entity: EntityRenderState, building: EntityDef, civ: CivilizationDef): boolean {
  if (entity.ownerId !== game.localPlayerId || entity.action === 'dead' || entity.kind !== 'unit') return false;
  const unit = registry.getEntity(entity.defId);
  if (unit.gatherer && unit.tags.includes('villager')) return true;
  if (building.tags.includes('stakes') && unit.tags.includes('infantry')) return true;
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
  sendCommand({ type: 'map_flare', playerId: game.localPlayerId, target: { x, y }, intent: game.flareIntent });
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
  if (game.readOnly) return;
  if (game.latestSnapshot && game.latestSnapshot.viewerPlayerId !== game.localPlayerId && command.type !== 'set_player_autopilot') return;
  if (!game.worker) return;
  if (game.matchEnded && !command.type.startsWith('debug_')) return;
  if (game.world && command.playerId === game.localPlayerId) rememberGroundOrder(game.world.scene, command);
  if (game.network) {
    if (command.playerId === game.localPlayerId && !command.type.startsWith('debug_') && command.type !== 'set_player_autopilot') {
      game.network.queueCommand(command);
    }
    return;
  }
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
  else sound.playSelectUnit(tags, !game.readOnly && entity.ownerId === game.localPlayerId, isFemaleVillager(entity));
}

export function playUnitOrderSound(lead: EntityRenderState, order: 'move' | 'attack'): void {
  const { tags } = registry.getEntity(lead.defId);
  if (order === 'attack') sound.playOrderAttack(tags, isFemaleVillager(lead));
  else sound.playOrderMove(tags, isFemaleVillager(lead));
}

export function centerOnTownCenter(): void {
  if (!game.latestSnapshot || !game.world) return;
  const tc = game.latestSnapshot.entities.find((e) => e.ownerId === game.localPlayerId && e.defId === 'town_center');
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

export function canPlaceBuildingPreview(x: number, y: number, w: number, h: number, rule?: PlacementRule, defId?: string): boolean {
  return buildingPlacementIssue(x, y, w, h, rule, defId) === undefined;
}

export function buildingPlacementIssue(x: number, y: number, w: number, h: number, rule?: PlacementRule, defId?: string) {
  const { currentMap, latestSnapshot, pendingBuildDefId, localPlayerId } = game;
  if (!currentMap || !latestSnapshot) return 'blocked' as const;
  const resolvedDefId = defId ?? pendingBuildDefId ?? undefined;
  const placementRule = rule ?? (resolvedDefId ? registry.entities.get(resolvedDefId)?.footprint.placementRule : undefined);
  return placementFor(currentMap, registry, latestSnapshot).issue(x, y, w, h, placementRule, undefined, resolvedDefId, localPlayerId);
}
