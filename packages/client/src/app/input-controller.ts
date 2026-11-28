import type { EntityId, EntityRenderState, Vec2i } from '@empire/contracts';
import { buildingPlacementAt, issueContextOrder, issuePrimaryOrder, placeWallLine } from './battlefield-orders.js';
import { pickEntityAtScreen, selectAllVisibleOfType, updateHoverFeedback } from './battlefield-picking.js';
import {
  canPlaceBuildingPreview, canvas, centerOnSelection, game, playSelectionSound, registry, setFlareMode, showToast, syncOverlaySize,
} from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';
import { bindKeyboardInput } from './keyboard-input.js';
import { formationDrag } from './formation-drag.js';
import { getGamePreferences } from './game-preferences.js';
import type { SessionController } from './session-controller.js';

export { selectNextIdleVillager } from './keyboard-input.js';
export { advanceWallConstruction } from './battlefield-orders.js';

const selBoxEl = document.getElementById('selection-box') as HTMLDivElement;
const selGridEl = document.getElementById('sel-grid')!;
const cgBarEl = document.getElementById('control-group-bar') as HTMLDivElement;
const topBarEl = document.getElementById('top-bar')!;
let canvasRect = new DOMRect();
let topBarHeight = 0;
let pointerClientX = window.innerWidth * 0.5;
let pointerClientY = window.innerHeight * 0.5;
let pointerInsideWindow = false;
let cancelActiveDrags: (() => void) | undefined;

const atHome = () => document.body.classList.contains('at-home');

function refreshInputBounds(): void {
  canvasRect = canvas.getBoundingClientRect();
  // Pointer coordinates include the HUD's CSS zoom.
  topBarHeight = topBarEl.getBoundingClientRect().height;
}

function getCanvasRect(): DOMRect {
  if (!canvasRect.width || !canvasRect.height) refreshInputBounds();
  return canvasRect;
}

export function resetBattlefieldInput(): void {
  cancelActiveDrags?.();
  pointerInsideWindow = false;
}

// A straight drag stays on its axis; dragging across it adds one right-angle turn.
function wallPath(start: Vec2i, end: Vec2i, horizontal: boolean): Vec2i[] {
  const cells = [{ ...start }];
  const point = { ...start };
  const axes = horizontal ? ['x', 'y'] as const : ['y', 'x'] as const;
  for (const axis of axes) {
    while (point[axis] !== end[axis] && cells.length < 20) {
      point[axis] += Math.sign(end[axis] - point[axis]);
      cells.push({ ...point });
    }
  }
  return cells;
}

export function bindInputEvents(session: SessionController): void {
  const { devDrawer } = session;
  const formation = formationDrag(ev => {
    if (game.world) issueContextOrder(ev, getCanvasRect(), game.world, devDrawer);
  });
  let lastClickTime = 0;
  let lastClickedEntityId: EntityId | null = null;
  let lastMiddleClickTime = 0;
  let dragMode: 'none' | 'select' | 'pan' | 'orbit' = 'none';
  let selectPointerId: number | null = null;
  let selectStartedOnEntity = false;
  let marqueeActive = false;
  let middlePointerId: number | null = null;
  let middleMoved = false;
  let wallDrag: { id: number; defId: string; start: Vec2i; cells: Vec2i[]; horizontal?: boolean;
    end?: Vec2i; previewTick?: number } | null = null;
  function previewBuilding(shift: boolean, rect: DOMRect): void {
    if (!game.world || !game.pendingBuildDefId) return;
    const pt = game.world.cameraRig.screenToWorld(pointerClientX, pointerClientY, rect);
    if (!pt) {
      game.world.updateBuildGhost(0, 0, 1, 1, false);
      return;
    }
    const def = registry.getEntity(game.pendingBuildDefId);
    const { tileX, tileY, width, height, issue } = buildingPlacementAt(def, pt, shift);
    game.world.updateBuildGhost(tileX, tileY, width, height, true, !issue);
  }
  function previewWall(ev: PointerEvent): void {
    if (!wallDrag || wallDrag.id !== ev.pointerId) return;
    const pt = game.world?.cameraRig.screenToWorld(ev.clientX, ev.clientY, getCanvasRect());
    if (!pt || !game.world) {
      wallDrag.end = undefined;
      wallDrag.cells = [];
      game.world?.updateWallGhost([]);
      return;
    }
    const end = { x: Math.floor(pt.x - 0.5), y: Math.floor(pt.z - 0.5) };
    const drag = wallDrag;
    const tick = game.latestSnapshot?.tick;
    if (end.x === drag.end?.x && end.y === drag.end.y && drag.previewTick === tick) return;
    const { start } = drag;
    if (start.x !== end.x || start.y !== end.y) drag.horizontal ??= Math.abs(end.x - start.x) >= Math.abs(end.y - start.y);
    const cells = wallPath(start, end, drag.horizontal ?? true);
    const world = game.world;
    world.updateWallGhost(cells.map(({ x, y }) => {
      const valid = canPlaceBuildingPreview(x, y, 1, 1);
      if (!drag.cells.some(p => p.x === x && p.y === y)) world.spawnOrderPulse(x + 0.5, y + 0.5, valid ? 0xd5ac57 : 0xd96960);
      return { tileX: x, tileY: y, valid };
    }), drag.defId);
    drag.cells = cells;
    drag.end = end;
    drag.previewTick = tick;
  }

  function cancelWallDrag(): void {
    if (!wallDrag) return;
    if (canvas.hasPointerCapture(wallDrag.id)) canvas.releasePointerCapture(wallDrag.id);
    wallDrag = null;
    game.world?.updateWallGhost([]);
  }
  function cancelSelectDrag(): void {
    if (selectPointerId !== null && canvas.hasPointerCapture(selectPointerId)) {
      try { canvas.releasePointerCapture(selectPointerId); } catch {}
    }
    selectPointerId = null;
    selectStartedOnEntity = false;
    marqueeActive = false;
    if (dragMode === 'select') dragMode = 'none';
    selBoxEl.classList.add('hidden');
  }
  function cancelMiddleDrag(): void {
    if (dragMode !== 'orbit' && dragMode !== 'pan') return;
    if (middlePointerId !== null && canvas.hasPointerCapture(middlePointerId)) {
      try { canvas.releasePointerCapture(middlePointerId); } catch {}
    }
    middlePointerId = null;
    dragMode = 'none';
    canvas.style.cursor = '';
  }
  const resetCameraOrbit = () => {
    if (!game.world) return;
    game.world.cameraRig.resetOrbit();
    showToast('视角已重置为默认等距方向');
  };
  document.querySelector<HTMLElement>('.map-north')?.addEventListener('click', resetCameraOrbit);
  let startX = 0;
  let startY = 0;
  let lastPanX = 0;
  let lastPanY = 0;
  const chooseIds = (ids: EntityId[]) => {
    game.selectedIds.clear();
    for (const id of ids) game.selectedIds.add(id);
    invalidateCommands();
    playSelectionSound();
    updateHud();
  };
  selGridEl.addEventListener('click', event => {
    const tile = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-eid]') : null;
    if (tile) chooseIds([Number(tile.dataset.eid)]);
  });
  cgBarEl.addEventListener('click', event => {
    const button = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-group]') : null;
    const ids = button && game.controlGroups.get(Number(button.dataset.group));
    if (ids?.length) chooseIds(ids);
  });
  cgBarEl.addEventListener('dblclick', centerOnSelection);

  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  canvas.addEventListener('dragstart', (e) => e.preventDefault());
  canvas.addEventListener('auxclick', (e) => { if (e.button === 1) e.preventDefault(); });
  canvas.addEventListener('mousedown', (e) => { if (e.button === 1) e.preventDefault(); });
  document.addEventListener('pointerleave', () => {
    pointerInsideWindow = false;
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) cancelActiveDrags?.();
  });

  canvas.addEventListener('pointerdown', (ev) => {
    const { world } = game;
    if (atHome() || !world || !game.latestSnapshot || session.isModalOpen()) return;
    const rect = getCanvasRect();

    if (ev.button === 1) {
      ev.preventDefault();
      cancelSelectDrag();
      dragMode = ev.shiftKey ? 'pan' : 'orbit';
      middlePointerId = ev.pointerId;
      middleMoved = false;
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
      canvas.style.cursor = 'grabbing';
      try { canvas.setPointerCapture(ev.pointerId); } catch {}
      return;
    }

    if (ev.button === 0) {
      const defId = game.pendingBuildDefId;
      if (game.pendingPlacement?.advance && ev.shiftKey) {
        const worker = pickEntityAtScreen(ev.clientX, ev.clientY);
        if (worker?.ownerId === game.latestSnapshot.viewerPlayerId && worker.hp > 0 &&
            registry.getEntity(worker.defId).tags.includes('villager')) {
          const crew = game.latestSnapshot.entities.filter(e => game.selectedIds.has(e.id) &&
            e.ownerId === worker.ownerId && registry.getEntity(e.defId).tags.includes('villager')).map(e => e.id);
          chooseIds([...crew, worker.id]);
          return;
        }
      }
      if (defId && registry.getEntity(defId).tags.some(tag => tag === 'wall' || tag === 'stakes') &&
          !devDrawer.getBrush().active && !game.flareMode) {
        const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
        if (pt) {
          wallDrag = { id: ev.pointerId, defId, start: { x: Math.floor(pt.x - 0.5), y: Math.floor(pt.z - 0.5) }, cells: [] };
          canvas.setPointerCapture(ev.pointerId);
          previewWall(ev);
        }
        return;
      }
      if (issuePrimaryOrder(ev, rect, world, devDrawer)) return;

      cancelSelectDrag();
      dragMode = 'select';
      selectPointerId = ev.pointerId;
      selectStartedOnEntity = pickEntityAtScreen(ev.clientX, ev.clientY) !== null;
      marqueeActive = false;
      startX = ev.clientX;
      startY = ev.clientY;
      try { canvas.setPointerCapture(ev.pointerId); } catch {}
      return;
    }

    if (ev.button === 2) {
      cancelSelectDrag();
      cancelWallDrag();
      if (!devDrawer.getBrush().active && formation.begin(ev, world)) return;
      issueContextOrder(ev, rect, world, devDrawer);
    }
  });

  window.addEventListener('pointermove', (ev) => {
    pointerClientX = ev.clientX;
    pointerClientY = ev.clientY;
    pointerInsideWindow = true;
    const { world, currentMap } = game;
    if (atHome() || !world) return;
    if (session.isModalOpen()) formation.cancel();
    else if (formation.update(ev, false)) return;
    if (wallDrag) {
      if (wallDrag.defId !== game.pendingBuildDefId || session.isModalOpen()) cancelWallDrag();
      else previewWall(ev);
      return;
    }

    if (dragMode === 'none' && ev.target !== canvas) {
      world.setHoveredEntity(null);
      game.currentHoverBadge = null;
      game.lastCursorWorld = null;
      if (game.pendingBuildDefId) world.updateBuildGhost(0, 0, 2, 2, false);
      return;
    }
    const rect = getCanvasRect();
    if (devDrawer.isOpen() || devDrawer.getOverlayOptions().showGrid || devDrawer.getOverlayOptions().showCursor) {
      game.lastCursorWorld = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
      if (game.lastCursorWorld && currentMap) {
        const tx = Math.max(0, Math.min(currentMap.width - 1, Math.floor(game.lastCursorWorld.x)));
        const ty = Math.max(0, Math.min(currentMap.height - 1, Math.floor(game.lastCursorWorld.z)));
        const idx = ty * currentMap.width + tx;
        const elev = currentMap.elevation[idx] ?? 0;
        const terr = currentMap.terrain[idx] ?? 'grass';
        devDrawer.updateCursorReadout(
          `格(${tx},${ty}) 高程E${elev} ${terr} | W(${game.lastCursorWorld.x.toFixed(2)}, ${game.lastCursorWorld.y.toFixed(2)}, ${game.lastCursorWorld.z.toFixed(2)})`,
        );
      }
    } else {
      game.lastCursorWorld = null;
    }
    previewBuilding(ev.shiftKey, rect);

    if (dragMode === 'orbit') {
      const dx = ev.clientX - lastPanX;
      const dy = ev.clientY - lastPanY;
      if (Math.abs(dx) > 1 || Math.abs(dy) > 1) middleMoved = true;
      world.cameraRig.orbitByScreenDelta(dx, dy);
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
    } else if (dragMode === 'pan') {
      const dx = ev.clientX - lastPanX;
      const dy = ev.clientY - lastPanY;
      if (Math.abs(dx) > 1 || Math.abs(dy) > 1) middleMoved = true;
      world.cameraRig.panByScreenDelta(dx, dy, rect.height);
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
    } else if (dragMode === 'select') {
      // Never allow a marquee box if the primary button is no longer held (e.g. missed pointerup).
      if ((ev.buttons & 1) === 0 || (selectPointerId !== null && ev.pointerId !== selectPointerId)) {
        cancelSelectDrag();
        return;
      }
      const dx = Math.abs(ev.clientX - startX);
      const dy = Math.abs(ev.clientY - startY);
      const threshold = selectStartedOnEntity ? 14 : 10;
      if (marqueeActive || Math.hypot(dx, dy) >= threshold) {
        if (!marqueeActive) {
          marqueeActive = true;
          world.setHoveredEntity(null);
          game.currentHoverBadge = null;
        }
        selBoxEl.classList.remove('hidden');
        selBoxEl.style.left = `${Math.min(startX, ev.clientX)}px`;
        selBoxEl.style.top = `${Math.min(startY, ev.clientY)}px`;
        selBoxEl.style.width = `${dx}px`;
        selBoxEl.style.height = `${dy}px`;
      }
    } else if (game.flareMode) {
      world.setHoveredEntity(null);
      game.currentHoverBadge = null;
    } else {
      updateHoverFeedback(ev.clientX, ev.clientY, session.isModalOpen());
    }
  });

  window.addEventListener('pointerup', (ev) => {
    if (atHome()) return;
    const { world, latestSnapshot } = game;
    if (session.isModalOpen()) formation.cancel();
    else if (ev.button === 2 && formation.update(ev, true)) return;
    if (wallDrag && ev.pointerId === wallDrag.id && ev.button === 0) {
      previewWall(ev);
      const { defId, cells } = wallDrag;
      cancelWallDrag();
      if (defId === game.pendingBuildDefId && !session.isModalOpen()) placeWallLine(defId, cells, ev.shiftKey);
      return;
    }
    if ((dragMode === 'orbit' || dragMode === 'pan') && ev.button === 1) {
      const wasStaticClick = !middleMoved;
      cancelMiddleDrag();
      if (wasStaticClick && world) {
        const now = performance.now();
        if (now - lastMiddleClickTime < 340) {
          resetCameraOrbit();
          lastMiddleClickTime = 0;
        } else {
          lastMiddleClickTime = now;
        }
      }
      return;
    }
    if (dragMode === 'select' && ev.button === 0 && (selectPointerId === null || ev.pointerId === selectPointerId)) {
      const wasMarquee = marqueeActive;
      const sx = startX;
      const sy = startY;
      cancelSelectDrag();
      if (!world || !latestSnapshot) return;
      const rect = getCanvasRect();

      if (!ev.shiftKey) game.selectedIds.clear();

      if (!wasMarquee) {
        const hit = pickEntityAtScreen(ev.clientX, ev.clientY) ?? pickEntityAtScreen(sx, sy);
        if (hit) {
          const now = performance.now();
          if (
            hit.ownerId === game.localPlayerId &&
            hit.kind === 'unit' &&
            hit.id === lastClickedEntityId &&
            now - lastClickTime < 340
          ) {
            selectAllVisibleOfType(hit.defId, game.localPlayerId);
            showToast(
              `已选中屏幕内全部【${registry.entities.get(hit.defId)?.displayName ?? hit.defId}】`,
            );
          } else {
            game.selectedIds.add(hit.id);
          }
          lastClickTime = now;
          lastClickedEntityId = hit.id;
          playSelectionSound(hit);
        }
      } else {
        const minX = Math.min(sx, ev.clientX);
        const maxX = Math.max(sx, ev.clientX);
        const minY = Math.min(sy, ev.clientY);
        const maxY = Math.max(sy, ev.clientY);

        const boxed: EntityRenderState[] = [];
        for (const e of latestSnapshot.entities) {
          if (e.ownerId !== game.localPlayerId || e.kind !== 'unit') continue;
          const pos = world.getEntityWorldPosition(e.id);
          if (!pos) continue;
          const sp = world.cameraRig.projectWorldToScreen(pos, rect);
          if (sp.x >= minX && sp.x <= maxX && sp.y >= minY && sp.y <= maxY) {
            boxed.push(e);
          }
        }

        let chosen = boxed;
        if (ev.altKey) {
          chosen = boxed.filter(u => registry.getEntity(u.defId).tags.includes('villager'));
        } else if (getGamePreferences().preferMilitary) {
          const military = boxed.filter(u => registry.getEntity(u.defId).tags.includes('military'));
          if (military.length) chosen = military;
        }
        for (const u of chosen) game.selectedIds.add(u.id);
        if (chosen.length > 0) playSelectionSound(chosen[0]);
      }
      invalidateCommands();
      updateHud();
      return;
    }
  });
  cancelActiveDrags = () => {
    formation.cancel();
    cancelWallDrag();
    cancelMiddleDrag();
    cancelSelectDrag();
  };
  canvas.addEventListener('pointercancel', cancelActiveDrags);
  canvas.addEventListener('lostpointercapture', cancelActiveDrags);
  window.addEventListener('blur', resetBattlefieldInput);

  canvas.addEventListener(
    'wheel',
    (ev) => {
      if (atHome() || session.isModalOpen()) return;
      ev.preventDefault();
      game.world?.cameraRig.zoomBy(Math.sign(ev.deltaY));
    },
    { passive: false },
  );

  const refreshFarmOnShift = (ev: KeyboardEvent) => {
    if (atHome() || ev.key !== 'Shift' || ev.repeat || !game.pendingBuildDefId || !pointerInsideWindow ||
        !registry.getEntity(game.pendingBuildDefId).resourceNode?.isFarm ||
        document.elementFromPoint(pointerClientX, pointerClientY) !== canvas || session.isModalOpen()) return;
    previewBuilding(ev.shiftKey, getCanvasRect());
  };
  window.addEventListener('keydown', refreshFarmOnShift);
  window.addEventListener('keyup', refreshFarmOnShift);

  window.addEventListener('keydown', ev => {
    if (atHome()) return;
    const typing = ev.target instanceof HTMLElement &&
      (ev.target.matches('input,select,textarea') || ev.target.isContentEditable);
    const dialog = document.querySelector('dialog[open]');
    const diplomacy = ev.code === 'F3' && !typing && (!session.isModalOpen() || dialog?.id === 'diplomacy-modal');
    const flare = ev.altKey && ev.code === 'KeyF' && !typing && !session.isModalOpen();
    if (diplomacy || flare) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      if (!ev.repeat) document.getElementById(diplomacy ? 'btn-diplomacy' : 'btn-flare')?.click();
    } else if (dialog) {
      // Native dialog navigation and dismissal retain their browser defaults.
      if (['KeyT', 'F9', 'Escape'].includes(ev.code)) ev.stopPropagation();
    } else if (ev.code === 'Escape' && !typing) {
      formation.cancel();
      cancelWallDrag();
      if (game.flareMode) setFlareMode(false);
    }
  }, true);
  // Let focused home buttons and dialogs handle their keys before the battlefield shortcuts.
  window.addEventListener('keydown', ev => { if (atHome()) ev.stopImmediatePropagation(); });
  bindKeyboardInput(session);

  if (typeof ResizeObserver !== 'undefined') {
    const boundsObserver = new ResizeObserver(refreshInputBounds);
    boundsObserver.observe(canvas, { box: 'border-box' });
    boundsObserver.observe(topBarEl, { box: 'border-box' });
  }
  window.addEventListener('resize', () => {
    syncOverlaySize();
    game.world?.resize(window.innerWidth, window.innerHeight);
    refreshInputBounds();
  });
}

export function scrollAtViewportEdge(dt: number, session: SessionController): void {
  const { world } = game;
  if (!world || !pointerInsideWindow || !getGamePreferences().edgeScroll || atHome() || session.isModalOpen()) return;
  const edge = 10;
  const speedPx = 420 * dt;
  let dx = 0;
  let dy = 0;
  if (pointerClientX < edge) dx = speedPx;
  else if (pointerClientX > window.innerWidth - edge) dx = -speedPx;
  if (!topBarHeight) refreshInputBounds();
  if (pointerClientY >= topBarHeight && pointerClientY < topBarHeight + edge) dy = speedPx;
  else if (pointerClientY > window.innerHeight - edge) dy = -speedPx;
  if ((dx !== 0 || dy !== 0) && document.elementFromPoint(pointerClientX, pointerClientY) === canvas) {
    world.cameraRig.panByScreenDelta(dx, dy, window.innerHeight);
  }
}
