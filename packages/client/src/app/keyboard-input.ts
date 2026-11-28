import { MILLI_TILE, type EntityRenderState } from '@empire/contracts';
import { mountHotkeyHelp } from '../ui/hotkey-help-modal.js';
import {
  centerOnSelection, centerOnTownCenter, game, playSelectionSound, registry, setAttackMoveMode, showToast,
} from './game-state.js';
import { activeCommandHotkeys, invalidateCommands, renderControlGroupBar, toggleAutopilot, updateHud } from './hud-controller.js';
import type { SessionController } from './session-controller.js';

let idleCycleIdx = 0;
let lastControlGroupPress = { num: -1, time: 0 };

export function bindKeyboardInput(session: SessionController): void {
  const { devDrawer, lobbyModal, techTreeModal } = session;
  const showHelp = mountHotkeyHelp();
  window.addEventListener('keydown', (ev) => {
    const archiveKey = !ev.shiftKey && !ev.altKey && !ev.metaKey &&
      (ev.ctrlKey ? ev.code === 'KeyS' || ev.code === 'KeyL' : ev.code === 'F5' || ev.code === 'F8');
    if (archiveKey) {
      if (ev.defaultPrevented) return;
      ev.preventDefault();
      const editing = ev.target instanceof HTMLElement &&
        (ev.target.matches('input,select,textarea') || ev.target.isContentEditable);
      if (editing || ev.repeat || session.isModalOpen()) return;
      if (ev.code === 'KeyL') session.openArchive();
      else if (ev.code === 'F8') session.quickLoad();
      else if (!session.atHome) {
        if (ev.code === 'KeyS') session.openSaveMenu();
        else session.quickSave();
      }
      return;
    }
    if (ev.code === 'F9') {
      ev.preventDefault();
      if (!game.multiplayer) devDrawer.toggle();
      return;
    }
    if (ev.code === 'F6' && !ev.ctrlKey && !ev.altKey && !ev.metaKey && !document.querySelector('dialog[open]')) {
      ev.preventDefault();
      if (!ev.repeat) toggleAutopilot();
      return;
    }
    if (ev.target instanceof HTMLElement) {
      if (ev.target.matches('input,select,textarea') || ev.target.isContentEditable) return;
      if (ev.code === 'Space' && ev.target.closest('button,summary,a[href],[role="button"]')) return;
    }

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
      // Esc peels back one layer at a time: pending order → selection → game menu.
      const pending = !!game.pendingPlacement || !!game.attackOrder;
      if (!pending && !document.querySelector('dialog[open]')) {
        if (game.selectedIds.size) game.selectedIds.clear();
        // Defer so this same Escape keydown is not taken as the new dialog's close request.
        else if (!document.getElementById('hud')?.hidden) setTimeout(() => document.getElementById('btn-settings')?.click());
      }
      game.pendingBuildDefId = null;
      setAttackMoveMode(false);
      game.world?.updateBuildGhost(0, 0, 2, 2, false);
      invalidateCommands();
      updateHud();
      return;
    }

    if (session.isModalOpen()) return;

    const plain = !ev.ctrlKey && !ev.altKey && !ev.metaKey;
    if (plain && (ev.code === 'F1' || ev.key === '?')) {
      ev.preventDefault();
      if (!ev.repeat) showHelp();
      return;
    }
    if (plain && !ev.shiftKey) {
      switch (ev.code) {
        case 'F4':
          ev.preventDefault();
          if (!ev.repeat) session.togglePowerScoreboard();
          return;
        case 'KeyP':
        case 'Pause':
          ev.preventDefault();
          if (!ev.repeat && !game.multiplayer) session.togglePause();
          return;
        case 'Comma':
          ev.preventDefault();
          if (!ev.repeat) selectNextIdleMilitary();
          return;
      }
    }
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
        } else if (ev.shiftKey && plain) {
          ev.preventDefault();
          if (ev.repeat || !game.selectedIds.size) return;
          const group = new Set(game.controlGroups.get(num));
          for (const id of game.selectedIds) group.add(id);
          game.controlGroups.set(num, [...group]);
          renderControlGroupBar();
          showToast(`已追加至编队 [${num}] · 共 ${group.size} 个成员`);
        } else if (plain) {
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

function selectAndFocus(entity: EntityRenderState): void {
  game.selectedIds.clear();
  game.selectedIds.add(entity.id);
  game.world?.cameraRig.focusOnTile(entity.x / MILLI_TILE, entity.y / MILLI_TILE);
  playSelectionSound(entity);
  invalidateCommands();
  updateHud();
}

function selectNextIdleMilitary(): void {
  const snapshot = game.latestSnapshot;
  if (!snapshot || !game.world) return;
  // Entity IDs give a stable cycle even as soldiers receive orders and rejoin the idle list.
  const current = game.selectedIds.size === 1 ? [...game.selectedIds][0]! : -1;
  let first: EntityRenderState | undefined, next: EntityRenderState | undefined;
  for (const entity of snapshot.entities) {
    if (entity.ownerId !== game.localPlayerId || entity.kind !== 'unit' || entity.action !== 'idle' || entity.hp <= 0 ||
        entity.queuedWaypoints?.length || !registry.getEntity(entity.defId).tags.includes('military')) continue;
    if (!first || entity.id < first.id) first = entity;
    if (entity.id > current && (!next || entity.id < next.id)) next = entity;
  }
  const chosen = next ?? first;
  if (chosen) selectAndFocus(chosen);
  else showToast('当前没有闲置军事单位', 'warn');
}

export function selectNextIdleVillager(): void {
  const { latestSnapshot, world } = game;
  if (!latestSnapshot || !world) return;
  const p0 = latestSnapshot.players.find((p) => p.playerId === game.localPlayerId);
  if (!p0 || p0.idleVillagerIds.length === 0) {
    showToast('当前没有闲置村民', 'warn');
    return;
  }
  const id = p0.idleVillagerIds[idleCycleIdx % p0.idleVillagerIds.length]!;
  idleCycleIdx++;
  const ent = latestSnapshot.entities.find((e) => e.id === id);
  if (ent) selectAndFocus(ent);
}
