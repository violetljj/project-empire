import { MILLI_TILE } from '@empire/contracts';
import { cancelWallConstruction } from './battlefield-orders.js';
import { game, getSelectedEntities, sendCommand, setAttackOrder, setFlareMode, sound } from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';

export function issueMinimapOrder(x: number, z: number, queued: boolean): void {
  const snapshot = game.latestSnapshot;
  const playerId = game.localPlayerId;
  if (!snapshot || game.matchEnded || game.readOnly || snapshot.viewerPlayerId !== playerId) return;
  const actors = getSelectedEntities().filter(e => e.ownerId === playerId && e.hp > 0 && e.action !== 'dead');
  const target = {
    x: Math.min(snapshot.mapWidth * MILLI_TILE - 1, Math.round(x * MILLI_TILE)),
    y: Math.min(snapshot.mapHeight * MILLI_TILE - 1, Math.round(z * MILLI_TILE)),
  };
  const units = actors.filter(e => e.kind === 'unit').map(e => e.id);
  const attack = units.length > 0 && game.attackMoveMode;
  if (units.length) {
    if (!queued) cancelWallConstruction(units);
    sendCommand({ type: attack ? 'attack_move' : 'move', entityIds: units, playerId, target, queued: queued || undefined });
  } else if (actors.length && actors.every(e => e.kind === 'building')) {
    sendCommand({ type: 'set_rally', buildingIds: actors.map(e => e.id), playerId, target });
  } else return;
  if (game.flareMode) setFlareMode(false);
  if ((game.attackOrder && !(attack && queued)) || game.pendingBuildDefId) {
    setAttackOrder(null);
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
    invalidateCommands();
    updateHud();
  }
  if (attack) sound.playOrderAttack(); else sound.playOrderMove();
  game.minimap?.addOrder(x, z, attack);
  game.world?.spawnOrderPulse(x, z, attack ? 0xf07869 : 0x65c894);
}
