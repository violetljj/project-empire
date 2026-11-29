import type { EntityDef, EntityId, EntityRenderState, Vec2i } from '@empire/contracts';
import { gateFootprint, gateIntersectsMarquee, pickGateInFootprint, placementFor, type GateAxis } from '../render/build-placement.js';
import { seatCapacity } from '../ui/garrison-capacity.js';
import { resolveBattlefieldCursor } from '../ui/battlefield-cursors.js';
import { buildingPlacementAt, issueContextOrder, issuePrimaryOrder, pickBattlefieldTarget, placeWallLine } from './battlefield-orders.js';
import { clearHoverFeedback, contextualHover, pickEntityAtScreen, projectEntityAnchor, selectAllVisibleOfType, updateHoverFeedback } from './battlefield-picking.js';
import {
  canPlaceBuildingPreview, canvas, centerOnSelection, clearSubgroupFocus, game, getSelectedEntities, isMilitaryUnit, playSelectionSound, registry, setFlareMode, showToast, syncOverlaySize,
} from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';
import { bindKeyboardInput } from './keyboard-input.js';
import { rightButtonDrag } from './formation-drag.js';
import { getGamePreferences, getRightDragMode } from './game-preferences.js';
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
let pointerOverCanvas = false;
let shiftHeld = false;
let updatePointerFrame: ((modalOpen: boolean) => boolean) | undefined;
let cancelActiveDrags: (() => void) | undefined;

const atHome = () => document.body.classList.contains('at-home');

function refreshInputBounds(): void {
  canvasRect = canvas.getBoundingClientRect();
  // Pointer coordinates include the HUD's CSS zoom.
  topBarHeight = topBarEl.getBoundingClientRect().height;
}

export function resetBattlefieldInput(): void {
  cancelActiveDrags?.();
  pointerOverCanvas = false;
  shiftHeld = false;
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
  refreshInputBounds();
  const right = rightButtonDrag(ev => {
    if (game.world) issueContextOrder(ev, canvasRect, game.world, devDrawer);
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
  let gateDrag: { id: number; order: NonNullable<typeof game.pendingPlacement>; start: Vec2i } | null = null;
  let gateOrder: typeof game.pendingPlacement = null;
  let manualAxis: GateAxis | undefined;
  function pendingGate(): EntityDef | undefined {
    const order = game.pendingPlacement;
    if (order !== gateOrder) { gateOrder = order; manualAxis = undefined; }
    if (!order) return;
    const def = registry.getEntity(order.defId);
    return def.footprint.isGate || def.footprint.variableSpan ? def : undefined;
  }
  function gateSite(def: EntityDef, pt: { x: number; z: number }) {
    const end = { x: Math.floor(pt.x), y: Math.floor(pt.z) };
    const start = gateDrag?.start ?? end;
    const policy = def.footprint.variableSpan;
    const auto = !manualAxis && start.x === end.x && start.y === end.y && game.currentMap
      ? placementFor(game.currentMap, registry, game.latestSnapshot ?? undefined).gateAxisAt(start.x, start.y, game.localPlayerId, policy?.defaultSpan)
      : undefined;
    return gateFootprint(start, end, manualAxis ?? auto, policy);
  }
  function previewBuilding(shift: boolean, rect: DOMRect): boolean | undefined {
    if (!game.world || !game.pendingBuildDefId) return;
    const pt = game.world.cameraRig.screenToWorld(pointerClientX, pointerClientY, rect);
    if (!pt) {
      game.world.updateBuildGhost(0, 0, 1, 1, false);
      return false;
    }
    const def = registry.getEntity(game.pendingBuildDefId);
    const gate = pendingGate();
    const { tileX, tileY, width, height, issue, label } = buildingPlacementAt(def, pt, shift, gate && gateSite(gate, pt));
    if (gate) game.world.updateBuildGhost(tileX, tileY, width, height, true, !issue, def.id, label);
    else game.world.updateBuildGhost(tileX, tileY, width, height, true, !issue);
    return !issue;
  }
  function previewWall(ev: PointerEvent): void {
    if (!wallDrag || wallDrag.id !== ev.pointerId) return;
    const pt = game.world?.cameraRig.screenToWorld(ev.clientX, ev.clientY, canvasRect);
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
      const valid = canPlaceBuildingPreview(x, y, 1, 1, undefined, drag.defId);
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
  function cancelGateDrag(): void {
    if (!gateDrag) return;
    const { id } = gateDrag;
    gateDrag = null;
    if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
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
    clearHoverFeedback();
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
    clearSubgroupFocus();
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
  function trackPointer(ev: PointerEvent): void {
    pointerClientX = ev.clientX;
    pointerClientY = ev.clientY;
    pointerOverCanvas = ev.target === canvas;
    shiftHeld = ev.shiftKey;
  }
  canvas.addEventListener('pointerenter', trackPointer);
  canvas.addEventListener('pointerleave', () => {
    pointerOverCanvas = false;
    if (!right.active && middlePointerId === null) clearHoverFeedback();
    game.lastCursorWorld = null;
    if (game.pendingBuildDefId) game.world?.updateBuildGhost(0, 0, 2, 2, false);
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) resetBattlefieldInput();
  });

  canvas.addEventListener('pointerdown', (ev) => {
    const { world } = game;
    if (atHome() || !world || !game.latestSnapshot || session.isModalOpen()) return;
    trackPointer(ev);
    const rect = canvasRect;

    if (ev.button === 1) {
      ev.preventDefault();
      right.cancel();
      cancelWallDrag();
      cancelGateDrag();
      cancelSelectDrag();
      dragMode = ev.shiftKey ? 'pan' : 'orbit';
      middlePointerId = ev.pointerId;
      middleMoved = false;
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
      clearHoverFeedback('pan');
      try { canvas.setPointerCapture(ev.pointerId); } catch {}
      return;
    }

    if (ev.button === 0) {
      if (right.active || middlePointerId !== null || gateDrag) return;
      const defId = game.pendingBuildDefId;
      if (game.pendingPlacement?.advance && ev.shiftKey) {
        const worker = pickEntityAtScreen(ev.clientX, ev.clientY, rect);
        if (worker?.ownerId === game.latestSnapshot.viewerPlayerId && worker.hp > 0 &&
            registry.getEntity(worker.defId).tags.includes('villager')) {
          const crew = game.latestSnapshot.entities.filter(e => game.selectedIds.has(e.id) &&
            e.ownerId === worker.ownerId && registry.getEntity(e.defId).tags.includes('villager')).map(e => e.id);
          chooseIds([...crew, worker.id]);
          return;
        }
      }
      if (pendingGate() && game.pendingPlacement && !devDrawer.getBrush().active && !game.flareMode && !game.attackOrder) {
        const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
        if (pt) {
          gateDrag = { id: ev.pointerId, order: game.pendingPlacement, start: { x: Math.floor(pt.x), y: Math.floor(pt.z) } };
          canvas.setPointerCapture(ev.pointerId);
          previewBuilding(ev.shiftKey, rect);
        }
        return;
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
      selectStartedOnEntity = pickBattlefieldTarget(ev.clientX, ev.clientY, rect) !== null;
      marqueeActive = false;
      startX = ev.clientX;
      startY = ev.clientY;
      try { canvas.setPointerCapture(ev.pointerId); } catch {}
      return;
    }

    if (ev.button === 2) {
      cancelSelectDrag();
      cancelWallDrag();
      cancelGateDrag();
      cancelMiddleDrag();
      ev.preventDefault();
      const cancelMode = !!(game.pendingBuildDefId || game.attackOrder || game.flareMode || devDrawer.getBrush().active);
      right.begin(ev, world, rect, cancelMode, getRightDragMode());
      if (cancelMode) clearHoverFeedback();
    }
  });

  let lastHoverTime = -Infinity;
  let hoverEntityIndex = -1;
  updatePointerFrame = modalOpen => {
    const { world, currentMap } = game;
    if (!world) return false;
    if (modalOpen) {
      if (right.active || dragMode !== 'none' || wallDrag || gateDrag) cancelActiveDrags?.();
      else if (game.currentHoverBadge || pointerOverCanvas) clearHoverFeedback();
      return false;
    }
    if (gateDrag && gateDrag.order !== game.pendingPlacement) cancelGateDrag();
    if (!pointerOverCanvas || right.active || dragMode === 'orbit' || dragMode === 'pan' || wallDrag) return false;
    if (dragMode === 'select') return true;
    // Refresh moving targets, placement and keyboard modes even when the mouse is still.
    const now = performance.now();
    if (now - lastHoverTime < 16) return true;
    lastHoverTime = now;
    const rect = canvasRect;
    if (devDrawer.isOpen() || devDrawer.getOverlayOptions().showGrid || devDrawer.getOverlayOptions().showCursor) {
      game.lastCursorWorld = world.cameraRig.screenToWorld(pointerClientX, pointerClientY, rect);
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
    const buildValid = previewBuilding(shiftHeld, rect);
    if (game.flareMode) clearHoverFeedback('flare');
    else if (devDrawer.getBrush().active) clearHoverFeedback('build');
    else {
      updateHoverFeedback(pointerClientX, pointerClientY, rect, shiftHeld, buildValid);
      const snapshot = game.latestSnapshot;
      if (snapshot && !game.pendingBuildDefId && !game.attackOrder) {
        const gate = pickGateInFootprint(world, snapshot, pointerClientX, pointerClientY, rect);
        const hit = game.currentHoverBadge;
        if (hit && hit.entityId !== gate?.id && snapshot.entities[hoverEntityIndex]?.id !== hit.entityId)
          hoverEntityIndex = snapshot.entities.findIndex(e => e.id === hit.entityId);
        const picked = hit && hit.entityId !== gate?.id ? snapshot.entities[hoverEntityIndex] : undefined;
        if (!gate && picked && registry.getEntity(picked.defId).footprint.isGate) clearHoverFeedback();
        else if (gate && gate.id !== hit?.entityId && picked?.kind !== 'unit') {
          const selected = game.readOnly || game.matchEnded ? [] : getSelectedEntities();
          const capacity = seatCapacity(gate), viewerId = snapshot.viewerPlayerId;
          const ctx = { hit: gate, selected, players: snapshot.players, defs: registry.entities, viewerId, capacity, preferRepair: shiftHeld };
          clearHoverFeedback(resolveBattlefieldCursor(ctx));
          const { subtitle, accentColor } = contextualHover(gate, selected, snapshot.players, viewerId, registry.entities, capacity);
          game.currentHoverBadge = { entityId: gate.id, title: registry.getEntity(gate.defId).displayName, subtitle, accentColor };
          world.setHoveredEntity(gate.id);
        }
      }
    }
    return true;
  };

  window.addEventListener('pointermove', ev => {
    trackPointer(ev);
    if (!right.active && dragMode === 'none' && !wallDrag && !gateDrag) return;
    const { world } = game;
    if (!world || atHome() || session.isModalOpen()) { cancelActiveDrags?.(); return; }
    const wasPanning = right.panning;
    if (right.update(ev, canvasRect, false)) {
      if (!wasPanning && right.panning) clearHoverFeedback('pan');
      else if (wasPanning && !right.active) clearHoverFeedback();
      return;
    }
    if (gateDrag) {
      if (ev.pointerId !== gateDrag.id) return;
      if (gateDrag.order !== game.pendingPlacement || !(ev.buttons & 1)) cancelGateDrag();
      else previewBuilding(ev.shiftKey, canvasRect);
      return;
    }
    if (wallDrag) {
      if (wallDrag.defId !== game.pendingBuildDefId) cancelWallDrag();
      else previewWall(ev);
      return;
    }
    if (dragMode === 'orbit' || dragMode === 'pan') {
      if (ev.pointerId !== middlePointerId) return;
      if (!(ev.buttons & 4)) { cancelMiddleDrag(); return; }
      const dx = ev.clientX - lastPanX;
      const dy = ev.clientY - lastPanY;
      if (Math.abs(dx) > 1 || Math.abs(dy) > 1) middleMoved = true;
      if (dragMode === 'orbit') world.cameraRig.orbitByScreenDelta(dx, dy);
      else world.cameraRig.panByScreenDelta(dx, dy, canvasRect.height);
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
          clearHoverFeedback();
        }
        selBoxEl.classList.remove('hidden');
        selBoxEl.style.left = `${Math.min(startX, ev.clientX)}px`;
        selBoxEl.style.top = `${Math.min(startY, ev.clientY)}px`;
        selBoxEl.style.width = `${dx}px`;
        selBoxEl.style.height = `${dy}px`;
      }
    }
  });

  window.addEventListener('pointerup', (ev) => {
    if (atHome() || session.isModalOpen()) { cancelActiveDrags?.(); return; }
    const { world, latestSnapshot } = game;
    const wasPanning = right.panning;
    if (ev.button === 2 && right.update(ev, canvasRect, true)) {
      if (wasPanning) clearHoverFeedback();
      lastHoverTime = -Infinity;
      return;
    }
    if (gateDrag && ev.pointerId === gateDrag.id && ev.button === 0) {
      const def = gateDrag.order === game.pendingPlacement && pendingGate();
      const inside = ev.clientX >= canvasRect.left && ev.clientX < canvasRect.right &&
        ev.clientY >= canvasRect.top && ev.clientY < canvasRect.bottom;
      const pt = inside && world?.cameraRig.screenToWorld(ev.clientX, ev.clientY, canvasRect);
      const site = def && pt && gateSite(def, pt);
      cancelGateDrag();
      if (site && world) issuePrimaryOrder(ev, canvasRect, world, devDrawer, site);
      lastHoverTime = -Infinity;
      return;
    }
    if (wallDrag && ev.pointerId === wallDrag.id && ev.button === 0) {
      previewWall(ev);
      const { defId, cells } = wallDrag;
      cancelWallDrag();
      if (defId === game.pendingBuildDefId && !session.isModalOpen()) placeWallLine(defId, cells, ev.shiftKey);
      return;
    }
    if ((dragMode === 'orbit' || dragMode === 'pan') && ev.button === 1 && ev.pointerId === middlePointerId) {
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
      const rect = canvasRect;

      if (!wasMarquee) {
        clearSubgroupFocus();
        if (!ev.shiftKey) game.selectedIds.clear();
        const hit = pickBattlefieldTarget(ev.clientX, ev.clientY, rect) ?? pickBattlefieldTarget(sx, sy, rect);
        if (hit) {
          const now = performance.now();
          if (
            hit.ownerId === game.localPlayerId &&
            (hit.kind === 'unit' || hit.kind === 'building') &&
            (ev.ctrlKey || (hit.id === lastClickedEntityId && now - lastClickTime < 340))
          ) {
            selectAllVisibleOfType(hit.defId, game.localPlayerId, rect, ev.shiftKey);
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
          if (e.ownerId !== game.localPlayerId || e.kind !== 'unit' || e.action === 'dead' || e.hp <= 0) continue;
          const sp = projectEntityAnchor(world, e.id, rect);
          if (sp && sp.x >= minX && sp.x <= maxX && sp.y >= minY && sp.y <= maxY) {
            boxed.push(e);
          }
        }

        if (!boxed.length && !ev.altKey) {
          for (const gate of latestSnapshot.entities) {
            if (gate.kind === 'building' && gate.ownerId === game.localPlayerId && gate.hp > 0 && gate.action !== 'dead' &&
                registry.getEntity(gate.defId).footprint.isGate && gateIntersectsMarquee(world, gate, rect, minX, minY, maxX, maxY)) boxed.push(gate);
          }
        }
        let chosen = boxed;
        if (ev.ctrlKey && ev.altKey) {
          chosen = boxed.filter(isMilitaryUnit);
        } else if (ev.altKey) {
          const villagers = boxed.filter(u => registry.getEntity(u.defId).tags.includes('villager'));
          if (villagers.length) chosen = villagers;
        } else if (getGamePreferences().preferMilitary) {
          const military = boxed.filter(isMilitaryUnit);
          if (military.length) chosen = military;
        }
        if (!chosen.length && ev.altKey) return;
        clearSubgroupFocus();
        if (!ev.shiftKey) game.selectedIds.clear();
        for (const u of chosen) game.selectedIds.add(u.id);
        if (chosen.length > 0) playSelectionSound(chosen[0]);
      }
      invalidateCommands();
      updateHud();
      return;
    }
  });
  cancelActiveDrags = () => {
    right.cancel();
    cancelWallDrag();
    cancelGateDrag();
    cancelMiddleDrag();
    cancelSelectDrag();
    clearHoverFeedback();
  };
  canvas.addEventListener('pointercancel', resetBattlefieldInput);
  canvas.addEventListener('lostpointercapture', ev => {
    if (right.active || dragMode !== 'none' || wallDrag || gateDrag?.id === ev.pointerId) cancelActiveDrags?.();
  });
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

  const trackShift = (ev: KeyboardEvent) => {
    if (ev.key === 'Shift') shiftHeld = ev.shiftKey;
  };
  window.addEventListener('keydown', trackShift);
  window.addEventListener('keyup', trackShift);

  window.addEventListener('keydown', ev => {
    if (atHome()) return;
    const typing = ev.target instanceof HTMLElement &&
      (ev.target.matches('input,select,textarea') || ev.target.isContentEditable);
    const dialog = document.querySelector('dialog[open]');
    if (!typing && !dialog && !session.isModalOpen() && !devDrawer.isOpen?.() && !ev.altKey && !ev.ctrlKey && !ev.metaKey &&
        (ev.code === 'KeyR' || ev.code === 'Tab')) {
      const gate = pendingGate();
      if (gate) {
        ev.preventDefault();
        ev.stopImmediatePropagation();
        if (!ev.repeat) {
          const pt = game.world?.cameraRig.screenToWorld(pointerClientX, pointerClientY, canvasRect);
          const horizontal = pt ? gateSite(gate, pt).height === 1 : manualAxis !== 'y';
          manualAxis = horizontal ? 'y' : 'x';
          if (pointerOverCanvas) previewBuilding(ev.shiftKey, canvasRect);
        }
        return;
      }
    }
    const diplomacy = ev.code === 'F3' && !typing && (!session.isModalOpen() || dialog?.id === 'diplomacy-modal');
    const flare = ev.altKey && ev.code === 'KeyF' && !typing && !session.isModalOpen();
    if (diplomacy || flare) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      if (!ev.repeat) document.getElementById(diplomacy ? 'btn-diplomacy' : 'btn-flare')?.click();
    } else if (dialog) {
      // Native dialog navigation and dismissal retain their browser defaults.
      if ((ev.code === 'KeyT' && dialog.id !== 'tech-tree-modal') || ev.code === 'F9' || ev.code === 'Escape') ev.stopPropagation();
    } else if (ev.code === 'Escape' && !typing) {
      cancelActiveDrags?.();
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
  if (!world || atHome() || !updatePointerFrame?.(session.isModalOpen()) || !getGamePreferences().edgeScroll) return;
  const edge = 10;
  const speedPx = 420 * dt;
  let dx = 0;
  let dy = 0;
  if (pointerClientX < edge) dx = speedPx;
  else if (pointerClientX > window.innerWidth - edge) dx = -speedPx;
  if (pointerClientY >= topBarHeight && pointerClientY < topBarHeight + edge) dy = speedPx;
  else if (pointerClientY > window.innerHeight - edge) dy = -speedPx;
  if (dx !== 0 || dy !== 0) {
    world.cameraRig.panByScreenDelta(dx, dy, window.innerHeight);
  }
}
