import { GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot, type Vec2i } from '@empire/contracts';
import type { WorldRenderer } from '../render/world-renderer.js';
import { ageAdvanceIssue } from '../ui/age-branch-modal.js';
import type { DevDrawer } from '../ui/dev-drawer.js';
import { stanceToward } from '../ui/diplomacy-modal.js';
import { pickEntityAtScreen } from './battlefield-picking.js';
import { economicAction, isLandingGround, isLoadedTransport } from './naval-orders.js';
import {
  buildingPlacementIssue, canAttackGround, canBuildWith, canPlaceBuildingPreview, game, getSelectedEntities, placeMapFlare, registry, sendCommand, setAttackOrder, setFlareMode, showToast, sound,
} from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';

interface WallCrew {
  worker: Worker;
  defId: string;
  tiles: Vec2i[];
  builders: number[];
  assignedTick: number;
  targetId?: number;
  activity?: string;
  lastActiveTick: number;
}
const wallCrews = new Set<WallCrew>();

export function cancelWallConstruction(ids: readonly number[]): void {
  for (const crew of wallCrews) {
    crew.builders = crew.builders.filter(id => !ids.includes(id));
    if (!crew.builders.length) wallCrews.delete(crew);
  }
}

export function placeWallLine(defId: string, path: Vec2i[], keepBuilding: boolean): void {
  const owner = game.latestSnapshot?.players.find(p => p.playerId === 0);
  const builders = getSelectedEntities().filter(e => e.ownerId === 0 && registry.getEntity(e.defId).tags.includes('villager')).map(e => e.id);
  if (!owner || !game.worker || !builders.length) return;
  const cost = registry.resolveEntityDef(defId, owner.civId, owner.age, new Set(owner.researchedTechIds),
    new Set(Object.values(owner.chosenAgeBranches ?? {}))).cost!;
  const budget = Math.min(...(['food', 'wood', 'gold', 'stone'] as const).filter(r => cost[r] > 0)
    .map(r => Math.floor(owner.resources[r] / cost[r])));
  const tiles = path.filter(p => canPlaceBuildingPreview(p.x, p.y, 1, 1)).slice(0, budget);
  if (!tiles.length) {
    sound.playError();
    showToast(budget < 1 ? '资源不足，无法建造这段城墙' : '这段路径没有可建造的空格', 'warn');
    return;
  }
  cancelWallConstruction(builders);
  // Each build places its foundation immediately and assigns the crew. Send the starting end last.
  for (const p of [...tiles].reverse()) {
    sendCommand({ type: 'build', playerId: 0, buildingDefId: defId, builderIds: builders, tileX: p.x, tileY: p.y });
  }
  if (tiles.length > 1) {
    const tick = game.latestSnapshot!.tick;
    wallCrews.add({ worker: game.worker, defId, tiles, builders, assignedTick: tick, lastActiveTick: tick });
  }
  sound.playBuildPlace();
  if (!keepBuilding) {
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
  }
  invalidateCommands();
  updateHud();
}

// A completed wall releases its builders to idle. Resume their next paid foundation using a normal order.
export function advanceWallConstruction(snapshot: RenderSnapshot): void {
  for (const crew of wallCrews) {
    if (crew.worker !== game.worker || game.matchEnded) { wallCrews.delete(crew); continue; }
    const walls = snapshot.entities.filter(e => e.ownerId === 0 && e.defId === crew.defId && e.action !== 'dead');
    const sites = crew.tiles.map(p => walls.find(w => Math.floor(w.x / MILLI_TILE) === p.x && Math.floor(w.y / MILLI_TILE) === p.y));
    const pending = sites.filter(e => e && (e.constructionProgress ?? 1) < 1);
    const villagers = snapshot.entities.filter(e => crew.builders.includes(e.id));
    if (crew.targetId === undefined) {
      const target = pending.find(w => w && villagers.some(v => v.interactTargetId === w.id)) ??
        sites.find(w => w && w.constructionProgress === 1 && snapshot.events.some(e => e.type === 'building_completed' && e.entityId === w.id));
      if (!target) {
        if (snapshot.tick - crew.assignedTick > 8) wallCrews.delete(crew);
        continue;
      }
      crew.targetId = target.id;
    }
    const current = sites.find(e => e?.id === crew.targetId);
    if (!current || !pending.length || !villagers.length) { wallCrews.delete(crew); continue; }
    const complete = (current.constructionProgress ?? 1) >= 1;
    const workers = villagers.filter(v => (v.action === 'building' && v.interactTargetId === current.id) ||
      (complete && v.action === 'idle'));
    if (!workers.length) {
      if (snapshot.tick - crew.assignedTick > 8) wallCrews.delete(crew);
      continue;
    }
    crew.builders = workers.map(v => v.id);
    const activity = [current.hp, ...workers.flatMap(v => [v.x, v.y])].join(',');
    if (activity !== crew.activity) { crew.activity = activity; crew.lastActiveTick = snapshot.tick; }
    if (!complete && snapshot.tick - crew.lastActiveTick < 160) continue;
    // A sealed approach cannot stall the rest of this wall.
    crew.tiles = crew.tiles.filter(p => Math.floor(current.x / MILLI_TILE) !== p.x || Math.floor(current.y / MILLI_TILE) !== p.y);
    const next = pending.find(w => w && w.id !== current.id);
    if (!next) { wallCrews.delete(crew); continue; }
    sendCommand({ type: 'gather', playerId: 0, entityIds: crew.builders, resourceEntityId: next.id });
    crew.targetId = next.id;
    crew.assignedTick = crew.lastActiveTick = snapshot.tick;
  }
}

/** Preview and build commands use the same tile, including Shift's unsnapped placement. */
export function buildingPlacementAt(def: EntityDef, point: { x: number; z: number }, shift: boolean) {
  const width = def.footprint.tilesX ?? 2;
  const height = def.footprint.tilesY ?? 2;
  let tileX = Math.floor(point.x - width / 2), tileY = Math.floor(point.z - height / 2);
  const snapshot = game.latestSnapshot;
  if (!shift && def.resourceNode?.isFarm && snapshot) {
    let nearest = Infinity;
    let bestClockwise = -Infinity;
    for (const hub of snapshot.entities) {
      if (hub.ownerId !== snapshot.viewerPlayerId || hub.kind !== 'building' || hub.action === 'dead' ||
          (hub.constructionProgress ?? 1) < 1) continue;
      const cx = hub.x / MILLI_TILE, cy = hub.y / MILLI_TILE;
      if ((point.x - cx) ** 2 + (point.z - cy) ** 2 > 4.5 ** 2) continue;
      const hubDef = registry.getEntity(hub.defId);
      if (!hubDef.dropOffResources?.includes('food')) continue;
      const halfW = (hub.footprintTilesX ?? hubDef.footprint.tilesX ?? 1) / 2;
      const halfH = (hub.footprintTilesY ?? hubDef.footprint.tilesY ?? 1) / 2;
      // A 3×3 field and a 2×2 mill have different parity. Try every flush tile along the rim.
      const left = cx - halfW - width, right = cx + halfW;
      const top = cy - halfH - height, bottom = cy + halfH;
      for (let y = top; y <= bottom; y++) for (let x = left; x <= right; x++) {
        if (x !== left && x !== right && y !== top && y !== bottom) continue;
        const fx = x + width / 2, fy = y + height / 2;
        const distance = (fx - point.x) ** 2 + (fy - point.z) ** 2;
        // On a half-tile tie, turn clockwise so the four cardinal plots fit together.
        const clockwise = (point.x - cx) * (fy - cy) - (point.z - cy) * (fx - cx);
        if ((distance < nearest || (distance === nearest && clockwise > bestClockwise)) &&
            canPlaceBuildingPreview(x, y, width, height, def.footprint.placementRule)) {
          nearest = distance;
          bestClockwise = clockwise;
          tileX = x;
          tileY = y;
        }
      }
    }
  }
  return { tileX, tileY, width, height, issue: buildingPlacementIssue(tileX, tileY, width, height, def.footprint.placementRule) };
}

function landmarkBuilders(snapshot: RenderSnapshot, owner: PlayerHudState, def: EntityDef, x: number, y: number): number[] {
  const civ = registry.getCivilization(owner.civId);
  const selected: number[] = [];
  let nearest: EntityRenderState | undefined;
  let shortest = Infinity;
  for (const unit of snapshot.entities) {
    if (unit.ownerId !== owner.playerId || unit.hp <= 0 || !canBuildWith(unit, def, civ) ||
        !registry.getEntity(unit.defId).tags.includes('villager')) continue;
    if (game.selectedIds.has(unit.id)) selected.push(unit.id);
    if (unit.action !== 'idle') continue;
    const distance = (unit.x / MILLI_TILE - x) ** 2 + (unit.y / MILLI_TILE - y) ** 2;
    if (distance < shortest || (distance === shortest && nearest && unit.id < nearest.id)) {
      nearest = unit;
      shortest = distance;
    }
  }
  if (selected.length) return selected;
  return nearest ? [nearest.id] : [];
}

// A brush, attack-move or placement order consumes the primary click before drag selection starts.
export function issuePrimaryOrder(ev: PointerEvent, rect: DOMRect, world: WorldRenderer, devDrawer: DevDrawer): boolean {
  const { currentMap } = game;
  if (game.flareMode) {
    const point = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
    if (point) placeMapFlare(point.x, point.z);
    return true;
  }
  const attackOrder = game.attackOrder;
  if (attackOrder) {
    const target = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
    if (attackOrder === 'land_transport') {
      if (!target || !isLandingGround(currentMap, target, true)) {
        showToast('请选择陆地或浅滩作为登陆点', 'warn');
        return true;
      }
      landTransports(getSelectedEntities().filter(e => e.ownerId === 0 && isLoadedTransport(e, registry.getEntity(e.defId))), target, world);
      setAttackOrder(null);
      invalidateCommands();
      updateHud();
      return true;
    }
    if (attackOrder === 'attack_ground' && (!target || !currentMap || target.x < 0 || target.y < 0 ||
        target.x >= currentMap.width * MILLI_TILE || target.y >= currentMap.height * MILLI_TILE)) {
      showToast('请在地图内选择轰击位置', 'warn');
      return true;
    }
    const unitIds = getSelectedEntities()
      .filter(e => attackOrder === 'attack_ground' ? canAttackGround(e) : e.ownerId === 0 && e.kind === 'unit')
      .map(e => e.id);
    if (target && unitIds.length) {
      cancelWallConstruction(unitIds);
      sendCommand({ type: attackOrder, playerId: 0, entityIds: unitIds, target });
      world.spawnOrderPulse(target.x / MILLI_TILE, target.y / MILLI_TILE, 0xef4444);
      sound.playOrderAttack();
    }
    setAttackOrder(null);
    invalidateCommands();
    updateHud();
    return true;
  }
  if (game.pendingPlacement?.advance) devDrawer.cancelBrush();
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

  const placement = game.pendingPlacement;
  if (placement) {
    const worldPt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
    const bDef = registry.getEntity(placement.defId);
    const snapshot = game.latestSnapshot;
    const owner = snapshot?.players.find(p => p.playerId === snapshot.viewerPlayerId);
    if (!worldPt || !snapshot || !owner) return true;
    const { tileX, tileY, width, height, issue } = buildingPlacementAt(bDef, worldPt, ev.shiftKey);
    if (issue) {
      sound.playError();
      const rule = bDef.footprint.placementRule;
      const hint = rule === 'coastal' ? '码头需沿岸建造，并留出深水航道' :
        rule === 'shore_land' ? '海防炮台需建在距水两格内的空旷陆地' : '该区域被地形或建筑阻挡，无法放置';
      showToast(issue === 'cliff' ? '该处坡度过陡，无法建造' : hint, 'error');
      return true;
    }
    const advance = placement.advance;
    const civ = registry.getCivilization(owner.civId);
    const builders = advance ? landmarkBuilders(snapshot, owner, bDef, tileX + width / 2, tileY + height / 2) :
      getSelectedEntities().filter(e => canBuildWith(e, bDef, civ)).map(e => e.id);
    if (advance) {
      const reason = ageAdvanceIssue(advance.buildingId, advance.targetAge, bDef);
      if (reason) {
        showToast(reason, 'warn');
        game.pendingBuildDefId = null;
        world.updateBuildGhost(0, 0, 1, 1, false);
        return true;
      }
      if (!builders.length) {
        showToast('没有空闲村民 · Shift 点选己方村民后再选址', 'warn');
        return true;
      }
      sendCommand({ ...advance, builderIds: builders, landmarkTile: { x: tileX, y: tileY } });
    } else if (builders.length) {
      sendCommand({ type: 'build', playerId: owner.playerId, buildingDefId: bDef.id, builderIds: builders, tileX, tileY });
    }
    if (builders.length) {
      cancelWallConstruction(builders);
      sound.playBuildPlace();
      world.spawnOrderPulse(tileX + width / 2, tileY + height / 2, 0xf6e05e);
    }
    if (advance || !ev.shiftKey) {
      game.pendingBuildDefId = null;
      world.updateBuildGhost(0, 0, 2, 2, false);
    }
    invalidateCommands();
    updateHud();
    return true;
  }
  return false;
}

function relationTo(ownerId: number) {
  const players = game.latestSnapshot?.players;
  const own = players?.find(p => p.playerId === 0);
  const other = players?.find(p => p.playerId === ownerId);
  if (!own || !other) return { mutual: false, friendly: false };
  const friendly = ownerId === 0 || stanceToward(own, other) === 'ally';
  return { friendly, mutual: friendly && (ownerId === 0 || stanceToward(other, own) === 'ally') };
}

function passengersFor(sel: EntityRenderState[], target: EntityRenderState): EntityRenderState[] {
  if (target.kind !== 'unit' || target.ownerId !== game.latestSnapshot?.viewerPlayerId) return [];
  const carrier = registry.getEntity(target.defId).garrison;
  if (!carrier) return [];
  return sel.filter(e => e.ownerId === target.ownerId && e.kind === 'unit' && e.action !== 'dead' && e.id !== target.id &&
    !registry.getEntity(e.defId).tags.includes('ship') &&
    registry.getEntity(e.defId).tags.some(tag => carrier.allowedTags.includes(tag)));
}

function seatCapacity(target: EntityRenderState): number {
  return game.latestSnapshot?.garrisonCapacities?.get(target.id) ?? registry.getEntity(target.defId).garrison!.capacity;
}

function landTransports(ships: EntityRenderState[], target: Vec2i, world: WorldRenderer): void {
  if (!ships.length) return;
  for (const ship of ships) sendCommand({ type: 'ungarrison', playerId: ship.ownerId, buildingId: ship.id, target });
  if (game.attackOrder === 'land_transport') showToast('已下达登陆指令');
  world.spawnOrderPulse(target.x / MILLI_TILE, target.y / MILLI_TILE, 0x77dbce);
  sound.playOrderMove(registry.getEntity(ships[0]!.defId).tags);
}

function civicOrder(sel: EntityRenderState[], target: EntityRenderState, preferRepair = false): 'trade' | 'repair' | 'garrison' | undefined {
  if ((target.constructionProgress ?? 1) < 1 || target.action === 'dead') return;
  const def = registry.getEntity(target.defId);
  const allied = relationTo(target.ownerId).mutual;
  const post = target.ownerId === GAIA_PLAYER_ID && def.tags.includes('neutral_market');
  const domestic = target.ownerId === game.latestSnapshot?.viewerPlayerId && def.buildingAura?.isDomesticTradeHub;
  if ((post || domestic || (allied && target.ownerId !== 0 && def.tags.includes('market'))) &&
      sel.some(e => registry.getEntity(e.defId).tags.includes('trade'))) return 'trade';
  const canRepair = allied && target.hp < target.maxHp && (target.kind === 'building' || def.tags.includes('siege')) &&
    sel.some(e => registry.getEntity(e.defId).tags.includes('villager'));
  if (preferRepair && canRepair) return 'repair';
  if (passengersFor(sel, target).length) return 'garrison';
  if (canRepair) return 'repair';
}

// Keep hover text consistent with the right-click command, including newly negotiated alliances.
export function updateCivicHover(): void {
  const badge = game.currentHoverBadge;
  if (!badge || game.attackOrder === 'land_transport') return;
  const target = game.latestSnapshot?.entities.find(e => e.id === badge.entityId);
  if (!target) return;
  const sel = getSelectedEntities().filter(e => e.ownerId === 0);
  if (!game.attackOrder && isLandingGround(game.currentMap, target) && !registry.getEntity(target.defId).tags.includes('ship') &&
      sel.some(e => isLoadedTransport(e, registry.getEntity(e.defId)))) return;
  const order = civicOrder(sel, target);
  if (order === 'trade') badge.subtitle = '右键建立商路';
  else if (order === 'repair') badge.subtitle = `耐久 ${target.hp}/${target.maxHp} · 右键修理`;
  else if (order === 'garrison') {
    const transport = registry.getEntity(target.defId).tags.includes('transport');
    const used = target.garrisonCount ?? 0, capacity = seatCapacity(target);
    badge.subtitle = `${transport ? '载员' : '进驻'} ${used}/${capacity} · ${used >= capacity ? '已满载' : transport ? '右键登船' : '右键登车'}`;
    if (!transport && target.hp < target.maxHp && getSelectedEntities().some(e => e.ownerId === target.ownerId && registry.getEntity(e.defId).tags.includes('villager'))) {
      badge.subtitle += ' · Shift+右键修理';
    }
  }
  else if (target.ownerId > 0 && relationTo(target.ownerId).friendly) badge.subtitle = `友军 · ${target.hp}/${target.maxHp}`;
  else return;
  badge.accentColor = '#80bc9e';
}

export function issueContextOrder(ev: PointerEvent, rect: DOMRect, world: WorldRenderer, devDrawer: DevDrawer): void {
  if (game.flareMode) { setFlareMode(false); return; }
  if (game.pendingBuildDefId || game.attackOrder) {
    if (game.pendingPlacement?.advance) devDrawer.cancelBrush();
    game.pendingBuildDefId = null;
    setAttackOrder(null);
    world.updateBuildGhost(0, 0, 2, 2, false);
    invalidateCommands();
    updateHud();
    return;
  }
  if (devDrawer.getBrush().active) {
    devDrawer.cancelBrush();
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

  let units = sel.filter((e) => e.kind === 'unit');
  const landingPoint = targetEntity ? { x: targetEntity.x, y: targetEntity.y } : targetMilli;
  if ((!targetEntity || !registry.getEntity(targetEntity.defId).tags.includes('ship')) && isLandingGround(game.currentMap, landingPoint)) {
    const transports = units.filter(e => isLoadedTransport(e, registry.getEntity(e.defId)));
    if (transports.length) {
      landTransports(transports, landingPoint, world);
      units = units.filter(e => !transports.includes(e));
    }
  }
  const lead = units[0];
  if (!lead) return;
  const unitIds = units.map(e => e.id);

  if (targetEntity) {
    const order = civicOrder(units, targetEntity, ev.shiftKey);
    if (order === 'garrison') {
      const seats = seatCapacity(targetEntity) - (targetEntity.garrisonCount ?? 0);
      if (seats <= 0) { showToast('乘员已满', 'warn'); return; }
      const passengers = passengersFor(units, targetEntity).slice(0, seats);
      const ids = passengers.map(e => e.id);
      cancelWallConstruction(ids);
      sendCommand({ type: 'garrison', playerId: targetEntity.ownerId, entityIds: ids, buildingId: targetEntity.id });
      sound.playOrderMove(registry.getEntity(passengers[0]!.defId).tags);
    } else if (order === 'repair') {
      const vils = units.filter(e => registry.getEntity(e.defId).tags.includes('villager')).map(e => e.id);
      cancelWallConstruction(vils);
      sendCommand({ type: 'repair', playerId: 0, entityIds: vils, targetEntityId: targetEntity.id });
      sound.playBuildPlace();
    } else if (order === 'trade') {
      const carts = units.filter(e => registry.getEntity(e.defId).tags.includes('trade'));
      sendCommand({ type: 'trade', playerId: 0, entityIds: carts.map(e => e.id), targetMarketId: targetEntity.id });
      sound.playOrderMove(registry.getEntity(carts[0]!.defId).tags);
    }
    if (order) { world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xd5ac57); return; }
    const tDef = registry.getEntity(targetEntity.defId);
    const workers = units.filter(e => economicAction(e, registry.getEntity(e.defId), targetEntity, tDef)).map(e => e.id);
    if (workers.length) {
      cancelWallConstruction(workers);
      sendCommand({
        type: 'gather',
        playerId: 0,
        entityIds: workers,
        resourceEntityId: targetEntity.id,
      });
      if ((targetEntity.constructionProgress ?? 1) < 1) {
        sound.playBuildPlace();
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xf6e05e);
      } else {
        sound.playOrderGather();
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0x38bdf8);
      }
      return;
    }
  }

  cancelWallConstruction(unitIds);
  if (targetEntity && targetEntity.ownerId >= 0 && targetEntity.ownerId !== 0 && !relationTo(targetEntity.ownerId).friendly) {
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
  sound.playOrderMove(registry.getEntity(lead.defId).tags);
  world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0x48bb78);
}
