import { MILLI_TILE } from '@empire/contracts';
import type { WorldRenderer } from '../render/world-renderer.js';
import type { DevDrawer } from '../ui/dev-drawer.js';
import { pickEntityAtScreen } from './battlefield-picking.js';
import {
  canPlaceBuildingPreview, game, getSelectedEntities, registry, sendCommand, setAttackMoveMode, showToast, sound,
} from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';

// A brush, attack-move or placement order consumes the primary click before drag selection starts.
export function issuePrimaryOrder(ev: PointerEvent, rect: DOMRect, world: WorldRenderer, devDrawer: DevDrawer): boolean {
  const { currentMap } = game;
  const brush = devDrawer.getBrush();
  if (brush.active) {
    const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
    if (pt && currentMap) {
      const tileX = Math.max(1, Math.min(currentMap.width - 2, Math.floor(pt.x)));
      const tileY = Math.max(1, Math.min(currentMap.height - 2, Math.floor(pt.z)));
      sendCommand({
        type: 'debug_spawn_entity',
        playerId: 0,
        ownerId: brush.ownerId,
        defId: brush.defId,
        tileX,
        tileY,
        complete: true,
      });
      sound.playBuildPlace();
      world.spawnOrderPulse(pt.x, pt.z, 0xf6e05e);
    }
    return true;
  }

  if (game.attackMoveMode) {
    const targetMilli = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
    const unitIds = getSelectedEntities()
      .filter((e) => e.ownerId === 0 && e.kind === 'unit')
      .map((e) => e.id);
    if (targetMilli && unitIds.length > 0) {
      sendCommand({ type: 'attack_move', playerId: 0, entityIds: unitIds, target: targetMilli });
      world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0xef4444);
      sound.playOrderAttack();
    }
    setAttackMoveMode(false);
    invalidateCommands();
    updateHud();
    return true;
  }

  if (game.pendingBuildDefId) {
    const worldPt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
    const bDef = registry.entities.get(game.pendingBuildDefId);
    const builders = getSelectedEntities()
      .filter((e) => e.ownerId === 0 && e.defId === 'villager')
      .map((e) => e.id);
    if (worldPt && bDef && builders.length > 0) {
      const wTiles = bDef.footprint.tilesX ?? 2;
      const hTiles = bDef.footprint.tilesY ?? 2;
      const tileX = Math.floor(worldPt.x - wTiles * 0.5);
      const tileY = Math.floor(worldPt.z - hTiles * 0.5);
      if (!canPlaceBuildingPreview(tileX, tileY, wTiles, hTiles)) {
        sound.playError();
        showToast('该区域被地形或建筑阻挡，无法放置', 'error');
        return true;
      }
      sendCommand({
        type: 'build',
        playerId: 0,
        builderIds: builders,
        buildingDefId: game.pendingBuildDefId,
        tileX,
        tileY,
      });
      sound.playBuildPlace();
      world.spawnOrderPulse(worldPt.x, worldPt.z, 0xf6e05e);
    }
    if (!ev.shiftKey) {
      game.pendingBuildDefId = null;
      world.updateBuildGhost(0, 0, 2, 2, false);
    }
    invalidateCommands();
    updateHud();
    return true;
  }
  return false;
}

export function issueContextOrder(ev: PointerEvent, rect: DOMRect, world: WorldRenderer, devDrawer: DevDrawer): void {
  if (devDrawer.getBrush().active) {
    devDrawer.cancelBrush();
    return;
  }
  if (game.pendingBuildDefId || game.attackMoveMode) {
    game.pendingBuildDefId = null;
    setAttackMoveMode(false);
    world.updateBuildGhost(0, 0, 2, 2, false);
    invalidateCommands();
    updateHud();
    return;
  }

  const sel = getSelectedEntities().filter((e) => e.ownerId === 0);
  if (sel.length === 0) return;

  const targetEntity = pickEntityAtScreen(ev.clientX, ev.clientY);
  const targetMilli = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
  if (!targetMilli) return;

  if (sel.every((e) => e.kind === 'building')) {
    sendCommand({
      type: 'set_rally',
      playerId: 0,
      buildingIds: sel.map((e) => e.id),
      target: targetMilli,
      targetEntityId: targetEntity?.id,
    });
    sound.playOrderMove();
    world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0xf6e05e);
    return;
  }

  const unitIds = sel.filter((e) => e.kind === 'unit').map((e) => e.id);
  if (unitIds.length === 0) return;

  const vils = sel.filter((e) => e.defId === 'villager').map((e) => e.id);
  if (targetEntity && vils.length > 0) {
    const tDef = registry.entities.get(targetEntity.defId);
    const isGatherable =
      targetEntity.kind === 'resource' ||
      ((targetEntity.resourceRemaining ?? 0) > 0 && (targetEntity.constructionProgress ?? 1) >= 1);
    const isUnfinishedFriendly =
      targetEntity.ownerId === 0 &&
      targetEntity.kind === 'building' &&
      (targetEntity.constructionProgress ?? 1) < 1;
    const isFriendlyDropOff =
      targetEntity.ownerId === 0 &&
      targetEntity.kind === 'building' &&
      (targetEntity.constructionProgress ?? 1) >= 1 &&
      Boolean(tDef?.dropOffResources?.length) &&
      sel.some((u) => u.defId === 'villager' && (u.carryAmount ?? 0) > 0);

    if (isGatherable || isUnfinishedFriendly || isFriendlyDropOff) {
      sendCommand({
        type: 'gather',
        playerId: 0,
        entityIds: vils,
        resourceEntityId: targetEntity.id,
      });
      if (isUnfinishedFriendly) {
        sound.playBuildPlace();
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xf6e05e);
      } else {
        sound.playOrderGather();
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0x38bdf8);
      }
      return;
    }
  }

  if (targetEntity && targetEntity.ownerId >= 0 && targetEntity.ownerId !== 0) {
    sendCommand({
      type: 'attack_target',
      playerId: 0,
      entityIds: unitIds,
      targetEntityId: targetEntity.id,
    });
    sound.playOrderAttack();
    world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xef4444);
    return;
  }

  sendCommand({ type: 'move', playerId: 0, entityIds: unitIds, target: targetMilli });
  sound.playOrderMove();
  world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0x48bb78);
}
