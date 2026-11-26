import type { EntityId, EntityRenderState } from '@empire/contracts';
import { issueContextOrder, issuePrimaryOrder } from './battlefield-orders.js';
import { pickEntityAtScreen, selectAllVisibleOfType, updateHoverFeedback } from './battlefield-picking.js';
import {
  canPlaceBuildingPreview, canvas, centerOnSelection, game, registry, showToast, sound, syncOverlaySize,
} from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';
import { bindKeyboardInput } from './keyboard-input.js';
import type { SessionController } from './session-controller.js';

export { selectNextIdleVillager } from './keyboard-input.js';

const selBoxEl = document.getElementById('selection-box') as HTMLDivElement;
const selGridEl = document.getElementById('sel-grid')!;
const cgBarEl = document.getElementById('control-group-bar') as HTMLDivElement;
const topBarEl = document.getElementById('top-bar')!;
let pointerClientX = window.innerWidth * 0.5;
let pointerClientY = window.innerHeight * 0.5;
let pointerInsideWindow = false;

export function bindInputEvents(session: SessionController): void {
  const { devDrawer } = session;
  let lastClickTime = 0;
  let lastClickedEntityId: EntityId | null = null;
  let dragMode: 'none' | 'select' | 'pan' = 'none';
  let startX = 0;
  let startY = 0;
  let lastPanX = 0;
  let lastPanY = 0;
  const chooseIds = (ids: EntityId[]) => {
    game.selectedIds.clear();
    for (const id of ids) game.selectedIds.add(id);
    invalidateCommands();
    sound.playSelectUnit();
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
  document.addEventListener('pointerleave', () => {
    pointerInsideWindow = false;
  });

  canvas.addEventListener('pointerdown', (ev) => {
    const { world } = game;
    if (!world || !game.latestSnapshot || session.isModalOpen()) return;
    const rect = canvas.getBoundingClientRect();

    if (ev.button === 1) {
      dragMode = 'pan';
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
      return;
    }

    if (ev.button === 0) {
      if (issuePrimaryOrder(ev, rect, world, devDrawer)) return;

      dragMode = 'select';
      startX = ev.clientX;
      startY = ev.clientY;
      return;
    }

    if (ev.button === 2) {
      issueContextOrder(ev, rect, world, devDrawer);
    }
  });

  window.addEventListener('pointermove', (ev) => {
    pointerClientX = ev.clientX;
    pointerClientY = ev.clientY;
    pointerInsideWindow = true;
    const { world, currentMap } = game;
    if (!world) return;
    const rect = canvas.getBoundingClientRect();

    if (dragMode === 'none' && ev.target !== canvas) {
      world.setHoveredEntity(null);
      game.currentHoverBadge = null;
      game.lastCursorWorld = null;
      if (game.pendingBuildDefId) world.updateBuildGhost(0, 0, 2, 2, false);
      return;
    }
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
    if (game.pendingBuildDefId) {
      const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
      const bDef = registry.entities.get(game.pendingBuildDefId);
      if (pt && bDef) {
        const wt = bDef.footprint.tilesX ?? 2;
        const ht = bDef.footprint.tilesY ?? 2;
        const tx = Math.floor(pt.x - wt * 0.5);
        const ty = Math.floor(pt.z - ht * 0.5);
        const valid = canPlaceBuildingPreview(tx, ty, wt, ht);
        world.updateBuildGhost(tx, ty, wt, ht, true, valid);
      }
    }

    if (dragMode === 'pan') {
      world.cameraRig.panByScreenDelta(ev.clientX - lastPanX, ev.clientY - lastPanY, rect.height);
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
    } else if (dragMode === 'select') {
      const dx = Math.abs(ev.clientX - startX);
      const dy = Math.abs(ev.clientY - startY);
      if (dx > 6 || dy > 6) {
        selBoxEl.classList.remove('hidden');
        selBoxEl.style.left = `${Math.min(startX, ev.clientX)}px`;
        selBoxEl.style.top = `${Math.min(startY, ev.clientY)}px`;
        selBoxEl.style.width = `${dx}px`;
        selBoxEl.style.height = `${dy}px`;
      }
    } else {
      updateHoverFeedback(ev.clientX, ev.clientY, session.isModalOpen());
    }
  });

  window.addEventListener('pointerup', (ev) => {
    const { world, latestSnapshot } = game;
    if (dragMode === 'select' && world && latestSnapshot) {
      selBoxEl.classList.add('hidden');
      const dx = Math.abs(ev.clientX - startX);
      const dy = Math.abs(ev.clientY - startY);
      const rect = canvas.getBoundingClientRect();

      if (!ev.shiftKey) game.selectedIds.clear();

      if (dx <= 6 && dy <= 6) {
        const hit = pickEntityAtScreen(ev.clientX, ev.clientY);
        if (hit) {
          const now = performance.now();
          if (
            hit.ownerId === 0 &&
            hit.kind === 'unit' &&
            hit.id === lastClickedEntityId &&
            now - lastClickTime < 340
          ) {
            selectAllVisibleOfType(hit.defId, 0);
            showToast(
              `已选中屏幕内全部【${registry.entities.get(hit.defId)?.displayName ?? hit.defId}】`,
            );
          } else {
            game.selectedIds.add(hit.id);
          }
          lastClickTime = now;
          lastClickedEntityId = hit.id;
          if (hit.kind === 'building') sound.playSelectBuilding();
          else sound.playSelectUnit();
        }
      } else {
        const minX = Math.min(startX, ev.clientX);
        const maxX = Math.max(startX, ev.clientX);
        const minY = Math.min(startY, ev.clientY);
        const maxY = Math.max(startY, ev.clientY);

        const boxed: EntityRenderState[] = [];
        for (const e of latestSnapshot.entities) {
          if (e.ownerId !== 0 || e.kind !== 'unit') continue;
          const pos = world.getEntityWorldPosition(e.id);
          if (!pos) continue;
          const sp = world.cameraRig.projectWorldToScreen(pos, rect);
          if (sp.x >= minX && sp.x <= maxX && sp.y >= minY && sp.y <= maxY) {
            boxed.push(e);
          }
        }

        const military = boxed.filter((u) => u.defId !== 'villager');
        const villagers = boxed.filter((u) => u.defId === 'villager');
        const chosen = ev.altKey ? villagers : military.length > 0 ? military : boxed;
        for (const u of chosen) game.selectedIds.add(u.id);
        if (chosen.length > 0) sound.playSelectUnit();
      }
      invalidateCommands();
      updateHud();
    }
    dragMode = 'none';
  });

  canvas.addEventListener(
    'wheel',
    (ev) => {
      ev.preventDefault();
      game.world?.cameraRig.zoomBy(Math.sign(ev.deltaY));
    },
    { passive: false },
  );

  bindKeyboardInput(session);

  window.addEventListener('resize', () => {
    syncOverlaySize();
    game.world?.resize(window.innerWidth, window.innerHeight);
  });
}

export function scrollAtViewportEdge(dt: number, session: SessionController): void {
  const { world } = game;
  if (!world || !pointerInsideWindow || session.isModalOpen()) return;
  if (document.elementFromPoint(pointerClientX, pointerClientY) !== canvas) return;
  const edge = 10;
  const speedPx = 420 * dt;
  let dx = 0;
  let dy = 0;
  if (pointerClientX < edge) dx = speedPx;
  else if (pointerClientX > window.innerWidth - edge) dx = -speedPx;
  const topEdge = topBarEl.offsetHeight;
  if (pointerClientY >= topEdge && pointerClientY < topEdge + edge) dy = speedPx;
  else if (pointerClientY > window.innerHeight - edge) dy = -speedPx;
  if (dx !== 0 || dy !== 0) {
    world.cameraRig.panByScreenDelta(dx, dy, window.innerHeight);
  }
}
