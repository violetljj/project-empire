import { MILLI_TILE, PassabilityDomain } from '@empire/contracts';
import type { WorldRenderer } from '../render/world-renderer.js';
import { cancelWallConstruction } from './battlefield-orders.js';
import { canvas, game, getSelectedEntities, registry, sendCommand, sound } from './game-state.js';
import type { RightDragMode } from './game-preferences.js';

type Point = { x: number; z: number };
type Formation = { start: Point; ids: number[]; preview: boolean };
type RightPress = {
  down: PointerEvent; world: WorldRenderer; cancelledMode: boolean;
  mode: 'pending' | 'right-pan' | 'formation'; formation?: Formation; lastX: number; lastY: number;
};

function mapPoint(ev: PointerEvent, world: WorldRenderer, rect: DOMRect): Point | undefined {
  const map = game.currentMap;
  const point = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
  if (!point || !map || point.x < 0 || point.z < 0 || point.x >= map.width || point.z >= map.height) return;
  return { x: point.x, z: point.z };
}

const milli = (p: Point) => ({ x: Math.round(p.x * MILLI_TILE), y: Math.round(p.z * MILLI_TILE) });
const canCommand = () => !game.readOnly && !game.matchEnded && game.latestSnapshot?.viewerPlayerId === game.localPlayerId;

function formationAt(ev: PointerEvent, world: WorldRenderer, rect: DOMRect): Formation | undefined {
  if (!canCommand()) return;
  const ids = getSelectedEntities().filter(unit => {
    if (unit.ownerId !== game.localPlayerId || unit.kind !== 'unit' || unit.hp <= 0 || unit.mountedOnWallId !== undefined) return false;
    const def = registry.getEntity(unit.defId);
    return def.tags.includes('military') && !def.tags.includes('villager') && !!(def.footprint.passabilityMask & PassabilityDomain.LAND);
  }).map(unit => unit.id);
  const start = ids.length && mapPoint(ev, world, rect);
  return start ? { start, ids, preview: false } : undefined;
}

/** A press owns either the click, the camera, or the formation until release. */
export function rightButtonDrag(click: (ev: PointerEvent) => void) {
  let press: RightPress | undefined;

  function cancel() {
    if (!press) return;
    const { world, down, formation } = press;
    press = undefined;
    if (formation?.preview) world.updateFormationPreview();
    if (canvas.hasPointerCapture(down.pointerId)) canvas.releasePointerCapture(down.pointerId);
  }

  function begin(ev: PointerEvent, world: WorldRenderer, rect: DOMRect, cancelledMode: boolean,
    preference: RightDragMode) {
    cancel();
    if (cancelledMode) click(ev);
    const wantsLine = !cancelledMode && (preference === 'formation' || ev.shiftKey || ev.altKey);
    press = { down: ev, world, cancelledMode, mode: 'pending', lastX: ev.clientX, lastY: ev.clientY,
      formation: wantsLine ? formationAt(ev, world, rect) : undefined };
    canvas.setPointerCapture(ev.pointerId);
  }

  function update(ev: PointerEvent, rect: DOMRect, finish: boolean): boolean {
    if (!press || ev.pointerId !== press.down.pointerId) return false;
    const { down, world, formation } = press;
    if (!finish && !(ev.buttons & 2)) { cancel(); return true; }
    if (press.mode === 'pending') {
      const dx = ev.clientX - down.clientX, dy = ev.clientY - down.clientY;
      if (dx * dx + dy * dy < 36) {
        if (finish) {
          const dispatch = !press.cancelledMode;
          cancel();
          if (dispatch) click(down);
        }
        return true;
      }
      press.mode = formation ? 'formation' : 'right-pan';
    }
    if (press.mode === 'right-pan') {
      const dx = ev.clientX - press.lastX, dy = ev.clientY - press.lastY;
      if (dx || dy) world.cameraRig.panByScreenDelta(dx, dy, rect.height);
      press.lastX = ev.clientX;
      press.lastY = ev.clientY;
      if (finish) cancel();
      return true;
    }
    if (!formation || !canCommand()) { cancel(); return true; }
    const { start, ids } = formation;
    const end = mapPoint(ev, world, rect);
    const isLine = end && Math.hypot(end.x - start.x, end.z - start.z) >= 1.5;
    if (!finish) {
      if (isLine) world.updateFormationPreview(start, end, ids.length);
      else if (formation.preview) world.updateFormationPreview();
      formation.preview = !!isLine;
      return true;
    }
    cancel();
    if (!isLine) return true;
    const target = milli(start), lineEnd = milli(end);
    // Clockwise normal in map space, where +x points east and +y points south.
    const normalAngle = Math.atan2(lineEnd.x - target.x, target.y - lineEnd.y);
    const facingMilliDeg = (Math.round(normalAngle * 180_000 / Math.PI) + 360_000) % 360_000;
    if (!ev.shiftKey) cancelWallConstruction(ids);
    sendCommand({ type: 'move', playerId: game.localPlayerId, entityIds: ids,
      target, lineEnd, facingMilliDeg, queued: ev.shiftKey });
    sound.playFormationDeploy();
    world.spawnOrderPulse((start.x + end.x) / 2, (start.z + end.z) / 2, 0x48bb78);
    return true;
  }
  return { begin, update, cancel,
    get active() { return !!press; },
    get panning() { return press?.mode === 'right-pan'; },
  };
}
