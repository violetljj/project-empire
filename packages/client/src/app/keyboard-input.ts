import { MILLI_TILE } from '@empire/contracts';
import {
  centerOnSelection, centerOnTownCenter, game, playSelectionSound, setAttackMoveMode, showToast,
} from './game-state.js';
import { activeCommandHotkeys, invalidateCommands, renderControlGroupBar, toggleAutopilot, updateHud } from './hud-controller.js';
import type { SessionController } from './session-controller.js';

let idleCycleIdx = 0;
let lastControlGroupPress = { num: -1, time: 0 };

export function bindKeyboardInput(session: SessionController): void {
  const { devDrawer, lobbyModal, techTreeModal } = session;
  window.addEventListener('keydown', (ev) => {
    if (ev.code === 'F9') {
      ev.preventDefault();
      devDrawer.toggle();
      return;
    }
    if (ev.code === 'F6' && !ev.ctrlKey && !ev.altKey && !ev.metaKey && !document.querySelector('dialog[open]')) {
      ev.preventDefault();
      if (!ev.repeat) toggleAutopilot();
      return;
    }
    if (ev.target instanceof HTMLElement && (ev.target.matches('input,select,textarea') || ev.target.isContentEditable)) return;

    if (ev.code === 'KeyT') {
      if (ev.ctrlKey || ev.altKey || ev.metaKey || session.isModalOpen()) return;
      ev.preventDefault();
      if (ev.repeat) return;
      const attackGround = activeCommandHotkeys.get('KeyT');
      if (attackGround) attackGround(ev.shiftKey);
      else session.openTechTree();
      return;
    }

    if (ev.code === 'Escape') {
      if (devDrawer.getBrush().active) {
        devDrawer.cancelBrush();
        if (!game.pendingPlacement?.advance) return;
      }
      if (techTreeModal.isOpen()) {
        techTreeModal.hide();
        return;
      }
      if (lobbyModal.isOpen()) {
        lobbyModal.hide();
        return;
      }
      game.pendingBuildDefId = null;
      setAttackMoveMode(false);
      game.world?.updateBuildGhost(0, 0, 2, 2, false);
      invalidateCommands();
      updateHud();
      return;
    }

    if (session.isModalOpen()) return;

    if (ev.code === 'Tab' && !devDrawer.isOpen() && !ev.altKey && !ev.ctrlKey && !ev.metaKey && !ev.shiftKey && session.underAttack.active) {
      ev.preventDefault();
      if (!ev.repeat) session.underAttack.jump();
      return;
    }

    if (!activeCommandHotkeys.has(ev.code)) game.world?.cameraRig.setKey(ev.code, true);

    if (ev.code === 'KeyH') {
      centerOnTownCenter();
    } else if (ev.code === 'Space') {
      ev.preventDefault();
      centerOnSelection();
    } else if (ev.code === 'Period') {
      selectNextIdleVillager();
    } else if (ev.code.startsWith('Digit')) {
      const num = Number(ev.code.slice(5));
      if (num >= 1 && num <= 9) {
        if (ev.ctrlKey) {
          ev.preventDefault();
          game.controlGroups.set(num, Array.from(game.selectedIds));
          renderControlGroupBar();
          showToast(`已编队至 [${num}]`);
        } else {
          const ids = game.controlGroups.get(num);
          if (ids && ids.length > 0) {
            game.selectedIds.clear();
            for (const id of ids) game.selectedIds.add(id);
            const now = performance.now();
            if (lastControlGroupPress.num === num && now - lastControlGroupPress.time < 350) {
              centerOnSelection();
            }
            lastControlGroupPress = { num, time: now };
            invalidateCommands();
            playSelectionSound();
            updateHud();
          }
        }
      }
    } else if (!ev.ctrlKey && !ev.altKey) {
      const hotkeyFn = activeCommandHotkeys.get(ev.code);
      if (hotkeyFn) hotkeyFn(ev.shiftKey);
    }
  });

  window.addEventListener('keyup', (ev) => {
    game.world?.cameraRig.setKey(ev.code, false);
  });
}

export function selectNextIdleVillager(): void {
  const { latestSnapshot, world } = game;
  if (!latestSnapshot || !world) return;
  const p0 = latestSnapshot.players.find((p) => p.playerId === 0);
  if (!p0 || p0.idleVillagerIds.length === 0) {
    showToast('当前没有闲置村民', 'warn');
    return;
  }
  const id = p0.idleVillagerIds[idleCycleIdx % p0.idleVillagerIds.length]!;
  idleCycleIdx++;
  game.selectedIds.clear();
  game.selectedIds.add(id);
  const ent = latestSnapshot.entities.find((e) => e.id === id);
  if (ent) world.cameraRig.focusOnTile(ent.x / MILLI_TILE, ent.y / MILLI_TILE);
  if (ent) playSelectionSound(ent);
  invalidateCommands();
  updateHud();
}
