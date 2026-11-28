import { MILLI_TILE, type EntityRenderState } from '@empire/contracts';
import { mountHotkeyHelp, type SelectionShortcut } from '../ui/hotkey-help-modal.js';
import {
  canvas, canAttackGround, centerOnSelection, centerOnTownCenter, game, getSelectedEntities, isIdleMilitary,
  isMilitaryUnit, playSelectionSound, registry, setAttackMoveMode, showToast,
} from './game-state.js';
import { commitPatrol, pickingPatrol } from './command-panel.js';
import { activeCommandHotkeys, invalidateCommands, renderControlGroupBar, toggleAutopilot, updateHud } from './hud-controller.js';
import type { SessionController } from './session-controller.js';

let lastControlGroupPress = { num: -1, time: 0 };

function ownsView(): boolean {
  return !game.readOnly && !game.matchEnded && game.latestSnapshot?.viewerPlayerId === game.localPlayerId;
}

function describeControlGroup(ev: Event): void {
  const button = ev.target instanceof Element ? ev.target.closest<HTMLButtonElement>('button[data-group]') : null;
  const members = button && game.controlGroups.get(Number(button.dataset.group));
  if (!button || !members || !game.latestSnapshot) return;
  const ids = new Set(members);
  const counts = new Map<string, number>();
  for (const entity of game.latestSnapshot.entities) {
    if (ids.has(entity.id)) counts.set(entity.defId, (counts.get(entity.defId) ?? 0) + 1);
  }
  const roster = [...counts].sort((a, b) => b[1] - a[1]).slice(0, 2)
    .map(([id, count]) => `${registry.getEntity(id).displayName} ×${count}`);
  button.title = [`第 ${button.dataset.group} 编队 · ${ids.size} 个成员`, ...roster].join('，');
  button.setAttribute('aria-label', button.title);
}

export function bindKeyboardInput(session: SessionController): void {
  const { devDrawer, lobbyModal, techTreeModal } = session;
  const showHelp = mountHotkeyHelp(shortcut => runSelectionShortcut(shortcut), () => !session.atHome && ownsView());
  document.getElementById('btn-idle-mil')?.addEventListener('click', selectNextIdleMilitary);
  document.querySelector('.speed-btn[data-speed="0"]')?.addEventListener('click', () => session.togglePause());
  window.addEventListener('empire:open-archive', () => session.openArchive());
  window.addEventListener('blur', () => game.world?.cameraRig.clearKeys());
  const groups = document.getElementById('control-group-bar');
  groups?.addEventListener('pointerover', describeControlGroup);
  groups?.addEventListener('focusin', describeControlGroup);
  canvas.addEventListener('pointerdown', ev => {
    if (ev.button !== 0 || (ev.buttons & 6) || !pickingPatrol() || !game.world || session.atHome || session.isModalOpen()) return;
    const target = game.world.cameraRig.screenToMilli(ev.clientX, ev.clientY, canvas.getBoundingClientRect());
    if (commitPatrol(target)) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      updateHud();
    }
  }, { capture: true });
  window.addEventListener('keydown', (ev) => {
    if (ev.defaultPrevented || ev.isComposing) return;
    const archiveKey = !ev.shiftKey && !ev.altKey && !ev.metaKey &&
      (ev.ctrlKey ? ev.code === 'KeyS' || ev.code === 'KeyL' : ev.code === 'F5' || ev.code === 'F8');
    if (archiveKey) {
      ev.preventDefault();
      const editing = ev.target instanceof HTMLElement &&
        (ev.target.matches('input,select,textarea') || ev.target.isContentEditable);
      if (editing || ev.repeat) return;
      if (session.isModalOpen()) {
        const menu = document.querySelector<HTMLDialogElement>('#settings-dialog[open][data-location="game"]');
        if (!menu || game.multiplayer) return;
        menu.close();
      }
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
      const attackGround = getSelectedEntities().some(canAttackGround) && activeCommandHotkeys.get('KeyT');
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
        if (game.selectedIds.size) { game.clearSubgroupFocus(); game.selectedIds.clear(); }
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
    if (session.atHome) return;
    const shortcut = selectionKey(ev);
    if (shortcut && ownsView()) {
      ev.preventDefault();
      if (!ev.repeat) runSelectionShortcut(shortcut);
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
          if (!ev.repeat) session.togglePause();
          return;
        case 'Comma':
          ev.preventDefault();
          if (!ev.repeat) selectNextIdleMilitary();
          return;
        case 'Period':
          ev.preventDefault();
          if (!ev.repeat) selectNextIdleVillager();
          return;
      }
    }
    if (ev.code === 'Tab' && !devDrawer.isOpen() && plain && !ev.shiftKey &&
        !(ev.target instanceof HTMLElement && ev.target.closest('button,summary,a[href],[tabindex="0"]') && ev.target !== canvas)) {
      if (!ev.repeat && ownsView() && game.cycleSubgroup()) {
        ev.preventDefault();
        refreshSelection();
      } else if (session.underAttack.active) {
        ev.preventDefault();
        if (!ev.repeat) session.underAttack.jump();
      }
      return;
    }

    if (plain && !activeCommandHotkeys.has(ev.code)) game.world?.cameraRig.setKey(ev.code, true);

    if (ev.code === 'KeyH') {
      centerOnTownCenter();
    } else if (ev.code === 'Space') {
      ev.preventDefault();
      centerOnSelection();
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
            game.clearSubgroupFocus();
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
    } else if (plain) {
      const hotkeyFn = activeCommandHotkeys.get(ev.code);
      if (hotkeyFn) {
        ev.preventDefault();
        game.world?.cameraRig.setKey(ev.code, false);
        if (ev.code !== 'Delete' || !ev.repeat) hotkeyFn(ev.shiftKey);
      }
    }
  });

  window.addEventListener('keyup', (ev) => {
    game.world?.cameraRig.setKey(ev.code, false);
  });
}

function selectionKey(ev: KeyboardEvent): SelectionShortcut | undefined {
  if (ev.metaKey) return;
  if (ev.ctrlKey && ev.shiftKey && !ev.altKey && ev.code === 'KeyA') return 'army';
  if (ev.shiftKey && !ev.altKey && !ev.ctrlKey && ev.code === 'Period') return 'villagers';
  if (ev.altKey && !ev.shiftKey && !ev.ctrlKey) {
    if (ev.code === 'Digit1') return 'traders';
    if (ev.code === 'Digit2') return 'monks';
    if (ev.code === 'Digit3') return 'scouts';
  }
}

function refreshSelection(): void {
  invalidateCommands();
  playSelectionSound();
  updateHud();
}

function selectUnits(entities: EntityRenderState[], center: boolean): void {
  game.clearSubgroupFocus();
  game.selectedIds.clear();
  for (const entity of entities) game.selectedIds.add(entity.id);
  if (center && entities[0]) game.world?.cameraRig.focusOnTile(entities[0].x / MILLI_TILE, entities[0].y / MILLI_TILE);
  refreshSelection();
}

function cycleIdle(matches: (e: EntityRenderState) => boolean, label: string): void {
  const snapshot = game.latestSnapshot;
  if (!snapshot || !ownsView()) return;
  const current = game.selectedIds.size === 1 ? [...game.selectedIds][0]! : -1;
  let first: EntityRenderState | undefined, next: EntityRenderState | undefined;
  for (const entity of snapshot.entities) {
    if (entity.ownerId !== game.localPlayerId || entity.kind !== 'unit' || entity.action !== 'idle' || entity.hp <= 0 ||
        entity.queuedWaypoints?.length || !matches(entity)) continue;
    if (!first || entity.id < first.id) first = entity;
    if (entity.id > current && (!next || entity.id < next.id)) next = entity;
  }
  const chosen = next ?? first;
  if (chosen) selectUnits([chosen], true);
  else showToast('当前没有闲置' + label, 'warn');
}

export function selectNextIdleMilitary(): void { cycleIdle(isIdleMilitary, '军事单位'); }

function idleVillagers(): Set<number> {
  const player = game.latestSnapshot?.players.find(p => p.playerId === game.localPlayerId);
  return new Set(player?.idleVillagerIds);
}

export function selectNextIdleVillager(): void {
  const ids = idleVillagers();
  cycleIdle(e => ids.has(e.id), '村民');
}

function runSelectionShortcut(shortcut: SelectionShortcut): void {
  if (!ownsView() || !game.latestSnapshot) return;
  if (shortcut === 'subgroup') {
    if (game.cycleSubgroup()) refreshSelection();
    else showToast('请先选中至少两种己方兵种');
    return;
  }
  if (shortcut === 'villagers' || shortcut === 'army') {
    const idle = shortcut === 'villagers' ? idleVillagers() : undefined;
    const units = game.latestSnapshot.entities.filter(e => e.ownerId === game.localPlayerId &&
      (idle ? idle.has(e.id) && e.hp > 0 && e.action !== 'dead' : isMilitaryUnit(e)));
    if (units.length) selectUnits(units, false);
    else showToast(idle ? '当前没有闲置村民' : '当前没有军事单位', 'warn');
    return;
  }
  if (shortcut === 'traders') cycleIdle(e => registry.getEntity(e.defId).tags.includes('trade'), '商车');
  if (shortcut === 'monks') cycleIdle(e => registry.getEntity(e.defId).tags.includes('monk'), '僧侣');
  if (shortcut === 'scouts') cycleIdle(e => registry.getEntity(e.defId).tags.includes('scout') ||
    e.defId === 'scout_cavalry' || e.defId === 'eagle_scout', '斥候');
}
