import { MILLI_TILE, PassabilityDomain } from '@empire/contracts';
import type { WorldRenderer } from '../render/world-renderer.js';
import { cancelWallConstruction } from './battlefield-orders.js';
import { canvas, game, getSelectedEntities, registry, sendCommand, setAttackOrder, sound } from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';

type Point = { x: number; z: number };

function mapPoint(ev: PointerEvent, world: WorldRenderer): Point | undefined {
  const map = game.currentMap;
  const point = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, canvas.getBoundingClientRect());
  if (!point || !map || point.x < 0 || point.z < 0 || point.x >= map.width || point.z >= map.height) return;
  return { x: point.x, z: point.z };
}

const milli = (p: Point) => ({ x: Math.round(p.x * MILLI_TILE), y: Math.round(p.z * MILLI_TILE) });

/** Short clicks keep the context target under the initial press, including its modifiers. */
export function formationDrag(click: (ev: PointerEvent) => void) {
  let drag: { down: PointerEvent; start: Point; ids: number[]; tags: string[]; world: WorldRenderer; preview: boolean } | undefined;
  const canCommand = () => !game.readOnly && !game.matchEnded && game.latestSnapshot?.viewerPlayerId === game.localPlayerId;

  function cancel() {
    if (!drag) return;
    const { world, down, preview } = drag;
    drag = undefined;
    if (preview) world.updateFormationPreview();
    if (canvas.hasPointerCapture(down.pointerId)) canvas.releasePointerCapture(down.pointerId);
  }

  function begin(ev: PointerEvent, world: WorldRenderer): boolean {
    if (!canCommand() || game.pendingBuildDefId || game.flareMode || (game.attackOrder && !game.attackMoveMode)) return false;
    const units = getSelectedEntities().filter(unit => {
      if (unit.ownerId !== game.localPlayerId || unit.kind !== 'unit' || unit.hp <= 0 || unit.mountedOnWallId !== undefined) return false;
      const def = registry.getEntity(unit.defId);
      return def.tags.includes('military') && !!(def.footprint.passabilityMask & PassabilityDomain.LAND);
    });
    const start = units.length && mapPoint(ev, world);
    if (!start) return false;
    drag = { down: ev, start, ids: units.map(e => e.id), tags: registry.getEntity(units[0]!.defId).tags, world, preview: false };
    canvas.setPointerCapture(ev.pointerId);
    return true;
  }

  function update(ev: PointerEvent, finish: boolean): boolean {
    if (!drag || ev.pointerId !== drag.down.pointerId) return false;
    if (!canCommand()) { cancel(); return true; }
    const { world, down, start, ids, tags } = drag;
    const end = mapPoint(ev, world);
    const isLine = end && Math.hypot(end.x - start.x, end.z - start.z) >= 1.5;
    if (!finish) {
      if (isLine) world.updateFormationPreview(start, end, ids.length);
      else if (drag.preview) world.updateFormationPreview();
      drag.preview = !!isLine;
      return true;
    }
    cancel();
    if (!end) return true;
    if (!isLine) { click(down); return true; }
    const target = milli(start), lineEnd = milli(end);
    // In map space +x points east and +y south. The clockwise normal points to the line's right.
    const normalAngle = Math.atan2(lineEnd.x - target.x, target.y - lineEnd.y);
    const facingMilliDeg = (Math.round(normalAngle * 180_000 / Math.PI) + 360_000) % 360_000;
    const attack = game.attackMoveMode;
    if (!ev.shiftKey) cancelWallConstruction(ids);
    sendCommand({ type: attack ? 'attack_move' : 'move', playerId: game.localPlayerId, entityIds: ids,
      target, lineEnd, facingMilliDeg, queued: ev.shiftKey });
    if (attack) {
      sound.playOrderAttack();
      if (!ev.shiftKey) { setAttackOrder(null); invalidateCommands(); updateHud(); }
    } else sound.playOrderMove(tags);
    world.spawnOrderPulse((start.x + end.x) / 2, (start.z + end.z) / 2, attack ? 0xef4444 : 0x48bb78);
    return true;
  }
  return { begin, update, cancel };
}
