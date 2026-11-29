import { GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot, type Vec2i } from '@empire/contracts';
import type { GatherVoiceTask } from '../audio/sound-engine.js';
import type { WorldRenderer } from '../render/world-renderer.js';
import { gateBuildCost, gateFootprint, pickGateInFootprint, placementFor, type GateFootprint } from '../render/build-placement.js';
import { isFemaleVillager } from '../render/villager-gender.js';
import { ageAdvanceIssue } from '../ui/age-branch-modal.js';
import { bindCursorBattlefield, canBoardCarrier, canEscortCart, canRallyFrom, isThreateningWildlife, monkInteraction } from '../ui/battlefield-cursors.js';
import { seatCapacity } from '../ui/garrison-capacity.js';
import type { DevDrawer } from '../ui/dev-drawer.js';
import { stanceToward } from '../ui/diplomacy-modal.js';
import { pickEntityAtScreen } from './battlefield-picking.js';
import { getActiveBuildingRuins, rebuildRuinAtTile } from './building-ruins.js';
import { economicAction, isLandingGround, isLoadedTransport } from './naval-orders.js';
import {
  buildingPlacementIssue, canAttackGround, canBuildWith, canPlaceBuildingPreview, game, getSelectedEntities, placeMapFlare, playUnitOrderSound, registry, sendCommand, setAttackOrder, setFlareMode, showToast, sound,
} from './game-state.js';
import { invalidateCommands, updateHud } from './hud-controller.js';

interface WallCrew {
  worker: Worker;
  defId: string;
  tiles: Vec2i[];
  builders: number[];
  assignedTick: number;
}
const wallCrews = new Set<WallCrew>();
bindCursorBattlefield(registry, () => game.latestSnapshot);

/** Foreground units retain selection priority over the ground footprint of a wide gate. */
export function pickBattlefieldTarget(x: number, y: number, rect: DOMRect) {
  const hit = pickEntityAtScreen(x, y, rect);
  const { world, latestSnapshot } = game;
  if (hit?.kind === 'unit' || !world || !latestSnapshot) return hit;
  return pickGateInFootprint(world, latestSnapshot, x, y, rect) ??
    (hit && registry.getEntity(hit.defId).footprint.isGate ? null : hit);
}

export function cancelWallConstruction(ids: readonly number[]): void {
  for (const crew of wallCrews) {
    crew.builders = crew.builders.filter(id => !ids.includes(id));
    if (!crew.builders.length) wallCrews.delete(crew);
  }
}

export function placeWallLine(defId: string, path: Vec2i[], keepBuilding: boolean): void {
  const owner = game.latestSnapshot?.players.find(p => p.playerId === game.localPlayerId);
  if (!owner || !game.worker || game.readOnly || game.matchEnded) return;
  const def = registry.resolveEntityDef(defId, owner.civId, owner.age, new Set(owner.researchedTechIds),
    new Set(Object.values(owner.chosenAgeBranches ?? {})));
  const civ = registry.getCivilization(owner.civId);
  const crew = getSelectedEntities().filter(e => canBuildWith(e, def, civ));
  const lead = crew[0];
  if (!lead) return;
  const builders = crew.map(e => e.id);
  const cost = def.cost!;
  const budget = Math.min(...(['food', 'wood', 'gold', 'stone'] as const).filter(r => cost[r] > 0)
    .map(r => Math.floor(owner.resources[r] / cost[r])));
  const placement = game.currentMap && game.latestSnapshot ? placementFor(game.currentMap, registry, game.latestSnapshot) : undefined;
  const isMultiDrag = path.length > 1;
  const tiles = path.filter(p => {
    if (isMultiDrag && placement) {
      const existing = placement.friendlyBuildingAt(p.x, p.y, game.localPlayerId);
      // Dragging a wall across your own gate or matching wall connects flush without demolishing the gate.
      if (existing && (existing.endsWith('_gate') || existing === defId || (defId === 'palisade_wall' && existing === 'stone_wall'))) {
        return false;
      }
    }
    return canPlaceBuildingPreview(p.x, p.y, 1, 1, def.footprint.placementRule, defId);
  }).slice(0, budget);
  if (!tiles.length) {
    sound.playError();
    showToast(budget < 1 ? `资源不足，无法铺设${def.displayName}` : '这段路径没有可建造的空格', 'warn');
    return;
  }
  if (!keepBuilding) cancelWallConstruction(builders);
  for (const [index, p] of tiles.entries()) {
    sendCommand({ type: 'build', playerId: game.localPlayerId, buildingDefId: defId, builderIds: builders, tileX: p.x, tileY: p.y,
      queued: keepBuilding || index > 0 });
  }
  if (keepBuilding || tiles.length > 17) {
    const tick = game.latestSnapshot!.tick;
    wallCrews.add({ worker: game.worker, defId, tiles, builders, assignedTick: tick });
  }
  sound.playBuildPlace(isFemaleVillager(lead));
  if (!keepBuilding) {
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
  }
  invalidateCommands();
  updateHud();
}

// A drag can place 20 foundations, longer than the sim's 16 pending orders.
// Only offer unfinished segments to idle builders once their explicit orders have drained.
export function advanceWallConstruction(snapshot: RenderSnapshot): void {
  for (const crew of wallCrews) {
    if (crew.worker !== game.worker || game.matchEnded) { wallCrews.delete(crew); continue; }
    if (snapshot.tick <= crew.assignedTick) continue;
    const builders = snapshot.entities.filter(e => crew.builders.includes(e.id));
    if (!builders.length) { wallCrews.delete(crew); continue; }
    const walls = snapshot.entities.filter(e => e.ownerId === snapshot.viewerPlayerId && e.defId === crew.defId &&
      e.action !== 'dead' && (e.constructionProgress ?? 1) < 1);
    const next = crew.tiles.findIndex(p => walls.some(w => Math.floor(w.x / MILLI_TILE) === p.x && Math.floor(w.y / MILLI_TILE) === p.y));
    if (next < 0) {
      // A snapshot already in flight can precede the accepted foundations.
      if (snapshot.tick - crew.assignedTick > 8) wallCrews.delete(crew);
      continue;
    }
    const idle = builders.filter(e => e.action === 'idle' && !e.queuedWaypoints?.length);
    if (!idle.length) continue;
    const p = crew.tiles[next]!;
    const wall = walls.find(w => Math.floor(w.x / MILLI_TILE) === p.x && Math.floor(w.y / MILLI_TILE) === p.y)!;
    sendCommand({ type: 'gather', playerId: snapshot.viewerPlayerId, entityIds: idle.map(e => e.id), resourceEntityId: wall.id, queued: true });
    crew.tiles.splice(0, next + 1);
    crew.assignedTick = snapshot.tick;
  }
}

function gatherTaskFor(def: EntityDef): GatherVoiceTask | undefined {
  const tags = def.tags;
  if (tags.includes('relic')) return 'relic';
  const res = def.resourceNode?.resourceType;
  if (tags.includes('tree') || res === 'wood') return 'chop';
  if (res === 'gold' || res === 'stone' || tags.includes('mine')) return 'mine';
  if (tags.includes('farm') || def.resourceNode?.isFarm) return 'farm';
  if (tags.includes('fish')) return 'fish';
  if (tags.some(t => t === 'huntable' || t === 'herdable' || t === 'wildlife' || t === 'deer' || t === 'boar' || t === 'sheep')) return 'hunt';
  if (tags.includes('berry') || res === 'food') return 'forage';
  return undefined;
}

/** Preview and build commands use the same tile, including Shift's unsnapped placement. */
export function buildingPlacementAt(def: EntityDef, point: { x: number; z: number }, shift: boolean,
  gate?: GateFootprint): GateFootprint & { issue?: 'blocked' | 'cliff' | 'funds'; label?: string } {
  const snapshot = game.latestSnapshot;
  if (def.footprint.isGate || def.footprint.variableSpan) {
    const tile = { x: Math.floor(point.x), y: Math.floor(point.z) };
    const planning = game.currentMap && placementFor(game.currentMap, registry, snapshot ?? undefined);
    const site = gate ?? gateFootprint(tile, undefined, planning?.gateAxisAt(tile.x, tile.y, game.localPlayerId,
      def.footprint.variableSpan?.defaultSpan), def.footprint.variableSpan);
    const span = Math.max(site.width, site.height);
    const player = snapshot?.players.find(p => p.playerId === game.localPlayerId);
    const price = gateBuildCost(player ? resolvedFortification(def.id, player) : def, span);
    const quote = player && planning?.gateReplacementQuote(site, player.playerId, price, id => resolvedFortification(id, player));
    const cost = quote?.net ?? price;
    const needed = ([['food','食物'], ['wood','木材'], ['gold','黄金'], ['stone','石料']] as const).filter(([key]) => cost[key] > 0);
    const costLabel = needed.map(([key,name]) => `${cost[key]} ${name}`).join(' + ');
    const issue = buildingPlacementIssue(site.tileX, site.tileY, site.width, site.height, def.footprint.placementRule, def.id);
    const label = quote?.replacing ? `${span} 格 · 抵扣后约 ${costLabel || '0'}` : `${span} 格 · ${costLabel || '0'}`;
    // The snapshot does not publish the wall's original paid price. The worker settles replacements.
    return { ...site, label, issue: issue ?? (!quote?.replacing && player && needed.some(([key]) => player.resources[key] < cost[key]) ? 'funds' : undefined) };
  }
  const width = def.footprint.tilesX ?? 2;
  const height = def.footprint.tilesY ?? 2;
  let tileX = Math.floor(point.x - width / 2), tileY = Math.floor(point.z - height / 2);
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

// A stationary pointer renders every frame. Resolve the civ's price once per HUD snapshot.
const fortificationPrices = new WeakMap<PlayerHudState, Map<string, EntityDef>>();
function resolvedFortification(id: string, player: PlayerHudState): EntityDef {
  let byId = fortificationPrices.get(player);
  if (!byId) fortificationPrices.set(player, byId = new Map());
  let resolved = byId.get(id);
  if (!resolved) {
    resolved = registry.resolveEntityDef(id, player.civId, player.age, new Set(player.researchedTechIds),
      new Set(Object.values(player.chosenAgeBranches ?? {})), player.economicPolicyId, player.doctrineId);
    byId.set(id, resolved);
  }
  return resolved;
}

function landmarkBuilders(snapshot: RenderSnapshot, owner: PlayerHudState, def: EntityDef, x: number, y: number): EntityRenderState[] {
  const civ = registry.getCivilization(owner.civId);
  const selected: EntityRenderState[] = [];
  let nearest: EntityRenderState | undefined;
  let shortest = Infinity;
  for (const unit of snapshot.entities) {
    if (unit.ownerId !== owner.playerId || unit.hp <= 0 || !canBuildWith(unit, def, civ) ||
        !registry.getEntity(unit.defId).tags.includes('villager')) continue;
    if (game.selectedIds.has(unit.id)) selected.push(unit);
    if (unit.action !== 'idle') continue;
    const distance = (unit.x / MILLI_TILE - x) ** 2 + (unit.y / MILLI_TILE - y) ** 2;
    if (distance < shortest || (distance === shortest && nearest && unit.id < nearest.id)) {
      nearest = unit;
      shortest = distance;
    }
  }
  if (selected.length) return selected;
  return nearest ? [nearest] : [];
}

function setRallyPoint(selection: EntityRenderState[], ground: Vec2i | null, hit: EntityRenderState | null, world: WorldRenderer): boolean {
  if (game.readOnly || game.matchEnded || game.latestSnapshot?.viewerPlayerId !== game.localPlayerId) return false;
  const map = game.currentMap;
  // The roof of an edge building can project beyond the last terrain tile.
  const onMap = ground && (!map || (ground.x >= 0 && ground.y >= 0 &&
    ground.x < map.width * MILLI_TILE && ground.y < map.height * MILLI_TILE));
  const target = onMap ? ground : hit && { x: hit.x, y: hit.y };
  if (!target) return false;
  const producers = selection.filter(e => canRallyFrom(e, registry.getEntity(e.defId), game.localPlayerId));
  const lead = producers[0];
  if (!lead) return false;
  sendCommand({ type: 'set_rally', playerId: game.localPlayerId, buildingIds: producers.map(e => e.id),
    target, targetEntityId: hit?.id });
  playUnitOrderSound(lead, 'move');
  world.spawnOrderPulse(target.x / MILLI_TILE, target.y / MILLI_TILE, 0xf6e05e);
  return true;
}

// A pending order consumes the primary click before drag selection starts.
export function issuePrimaryOrder(ev: PointerEvent, rect: DOMRect, world: WorldRenderer, devDrawer: DevDrawer,
  gate?: GateFootprint): boolean {
  const { currentMap } = game;
  if (game.flareMode) {
    const point = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
    if (point) placeMapFlare(point.x, point.z);
    return true;
  }
  const attackOrder = game.attackOrder;
  if (attackOrder) {
    const target = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
    if (attackOrder === 'set_rally') {
      const hit = pickBattlefieldTarget(ev.clientX, ev.clientY, rect);
      if (!setRallyPoint(getSelectedEntities(), target, hit, world)) return true;
      if (!ev.shiftKey) setAttackOrder(null);
      invalidateCommands();
      updateHud();
      return true;
    }
    if (attackOrder === 'land_transport') {
      if (!target || !isLandingGround(currentMap, target, true)) {
        showToast('请选择陆地或浅滩作为登陆点', 'warn');
        return true;
      }
      landTransports(getSelectedEntities().filter(e => e.ownerId === game.localPlayerId && isLoadedTransport(e, registry.getEntity(e.defId))), target, world);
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
    const units = getSelectedEntities()
      .filter(e => attackOrder === 'attack_ground' ? canAttackGround(e) : e.ownerId === game.localPlayerId && e.kind === 'unit');
    const lead = units[0];
    if (target && lead) {
      const unitIds = units.map(e => e.id);
      const queued = attackOrder === 'attack_move' && ev.shiftKey;
      if (!queued) cancelWallConstruction(unitIds);
      sendCommand({ type: attackOrder, playerId: game.localPlayerId, entityIds: unitIds, target, queued });
      world.spawnOrderPulse(target.x / MILLI_TILE, target.y / MILLI_TILE, 0xef4444);
      playUnitOrderSound(lead, 'attack');
    }
    if (attackOrder !== 'attack_move' || !ev.shiftKey) setAttackOrder(null);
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
        playerId: game.localPlayerId,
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
    const { tileX, tileY, width, height, issue } = buildingPlacementAt(bDef, worldPt, ev.shiftKey, gate);
    if (issue) {
      sound.playError();
      const rule = bDef.footprint.placementRule;
      const hint = rule === 'coastal' ? '码头需沿岸建造，并留出深水航道' :
        rule === 'shore_land' ? '海防炮台需建在距水两格内的空旷陆地' : '该区域被地形或建筑阻挡，无法放置';
      showToast(issue === 'funds' ? '资源不足，可缩短城门跨度' : issue === 'cliff' ? '该处坡度过陡，无法建造' : hint, 'error');
      return true;
    }
    const advance = placement.advance;
    const civ = registry.getCivilization(owner.civId);
    const crew = advance ? landmarkBuilders(snapshot, owner, bDef, tileX + width / 2, tileY + height / 2) :
      getSelectedEntities().filter(e => canBuildWith(e, bDef, civ));
    const lead = crew[0];
    const builders = crew.map(e => e.id);
    if (advance) {
      const reason = ageAdvanceIssue(advance.buildingId, advance.targetAge, bDef);
      if (reason) {
        showToast(reason, 'warn');
        game.pendingBuildDefId = null;
        world.updateBuildGhost(0, 0, 1, 1, false);
        return true;
      }
      if (!lead) {
        showToast('没有空闲村民 · Shift 点选己方村民后再选址', 'warn');
        return true;
      }
      sendCommand({ ...advance, builderIds: builders, landmarkTile: { x: tileX, y: tileY } });
    } else if (lead) {
      const dimensions = bDef.footprint.isGate || bDef.footprint.variableSpan ? { footprintTilesX: width, footprintTilesY: height } : {};
      sendCommand({ type: 'build', playerId: owner.playerId, buildingDefId: bDef.id, builderIds: builders, tileX, tileY,
        ...dimensions, queued: ev.shiftKey });
    }
    if (lead) {
      if (advance || !ev.shiftKey) cancelWallConstruction(builders);
      sound.playBuildPlace(isFemaleVillager(lead));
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
  const own = players?.find(p => p.playerId === game.localPlayerId);
  const other = players?.find(p => p.playerId === ownerId);
  if (!own || !other) return { mutual: false, friendly: false };
  const friendly = ownerId === game.localPlayerId || stanceToward(own, other) === 'ally';
  return { friendly, mutual: friendly && (ownerId === game.localPlayerId || stanceToward(other, own) === 'ally') };
}

function passengersFor(sel: EntityRenderState[], target: EntityRenderState): EntityRenderState[] {
  const targetDef = registry.getEntity(target.defId);
  return sel.filter(e => canBoardCarrier(e, registry.getEntity(e.defId), target, targetDef));
}

function landTransports(ships: EntityRenderState[], target: Vec2i, world: WorldRenderer): void {
  if (!ships.length) return;
  for (const ship of ships) sendCommand({ type: 'ungarrison', playerId: ship.ownerId, buildingId: ship.id, target });
  if (game.attackOrder === 'land_transport') showToast('已下达登陆指令');
  world.spawnOrderPulse(target.x / MILLI_TILE, target.y / MILLI_TILE, 0x77dbce);
  playUnitOrderSound(ships[0]!, 'move');
}

function civicOrder(sel: EntityRenderState[], target: EntityRenderState, preferRepair = false): 'trade' | 'repair' | 'garrison' | undefined {
  if ((target.constructionProgress ?? 1) < 1 || target.action === 'dead') return;
  const def = registry.getEntity(target.defId);
  const allied = relationTo(target.ownerId).mutual;
  const post = target.ownerId === GAIA_PLAYER_ID && (def.isTradeWaystation || def.tags.includes('neutral_market'));
  const domestic = target.ownerId === game.latestSnapshot?.viewerPlayerId && def.buildingAura?.isDomesticTradeHub;
  if ((post || domestic || (allied && target.ownerId !== game.localPlayerId && def.tags.includes('market'))) &&
      sel.some(e => registry.getEntity(e.defId).tags.includes('trade'))) return 'trade';
  const canRepair = allied && target.hp < target.maxHp && (target.kind === 'building' || def.tags.includes('siege')) &&
    sel.some(e => registry.getEntity(e.defId).tags.includes('villager'));
  if (preferRepair && canRepair) return 'repair';
  // A loaded worker can still deliver to a garrisonable drop-off with Shift + right click.
  if (preferRepair && sel.some(e => economicAction(e, registry.getEntity(e.defId), target, def) === 'deposit')) return;
  if (passengersFor(sel, target).length) return 'garrison';
  if (canRepair) return 'repair';
}

// Keep hover text consistent with the right-click command, including newly negotiated alliances.
export function updateCivicHover(): void {
  const badge = game.currentHoverBadge;
  if (!badge || game.attackOrder === 'land_transport') return;
  const target = game.latestSnapshot?.entities.find(e => e.id === badge.entityId);
  if (!target) return;
  const sel = getSelectedEntities().filter(e => e.ownerId === game.localPlayerId);
  if (!game.attackOrder && isLandingGround(game.currentMap, target) && !registry.getEntity(target.defId).tags.includes('ship') &&
      sel.some(e => isLoadedTransport(e, registry.getEntity(e.defId)))) return;
  const order = civicOrder(sel, target);
  if (order === 'trade') badge.subtitle = '右键建立商路';
  else if (order === 'repair') badge.subtitle = `耐久 ${target.hp}/${target.maxHp} · 右键修理`;
  else if (order === 'garrison') {
    const transport = registry.getEntity(target.defId).tags.includes('transport');
    const used = target.garrisonCount ?? 0, capacity = seatCapacity(target);
    const wall = registry.getEntity(target.defId).tags.includes('wall');
    badge.subtitle = `${wall ? '城垛' : transport ? '载员' : '驻军'} ${used}/${capacity} · ${used >= capacity ? '已满员' : wall ? '右键登墙' : target.kind === 'building' ? '右键驻扎' : transport ? '右键登船' : '右键登车'}`;
    if (!transport && target.hp < target.maxHp && getSelectedEntities().some(e => e.ownerId === target.ownerId && registry.getEntity(e.defId).tags.includes('villager'))) {
      badge.subtitle += ' · Shift+右键修理';
    }
  }
  else if (target.ownerId >= 0 && target.ownerId !== game.localPlayerId && relationTo(target.ownerId).friendly) badge.subtitle = `友军 · ${target.hp}/${target.maxHp}`;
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
  if (game.readOnly || game.matchEnded || game.latestSnapshot?.viewerPlayerId !== game.localPlayerId) return;

  const sel = getSelectedEntities().filter((e) => e.ownerId === game.localPlayerId);
  if (sel.length === 0) return;

  const targetEntity = pickBattlefieldTarget(ev.clientX, ev.clientY, rect);
  const targetMilli = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
  if (sel.every((e) => e.kind === 'building')) {
    setRallyPoint(sel, targetMilli, targetEntity, world);
    return;
  }
  if (!targetMilli) return;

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
  const threat = targetEntity && isThreateningWildlife(targetEntity, registry.getEntity(targetEntity.defId));

  if (getActiveBuildingRuins().length) {
    const builders = units.filter(e => registry.getEntity(e.defId).tags.includes('villager'));
    if (builders.length && rebuildRuinAtTile(Math.floor(targetMilli.x / MILLI_TILE), Math.floor(targetMilli.y / MILLI_TILE), builders)) return;
  }
  if (targetEntity && !threat) {
    const tDef = registry.getEntity(targetEntity.defId);
    if (tDef.tags.includes('trade') && relationTo(targetEntity.ownerId).mutual) {
      const escorts = units.filter(e => canEscortCart(e, registry.getEntity(e.defId), targetEntity, tDef));
      if (escorts[0]) {
        const ids = escorts.map(e => e.id);
        cancelWallConstruction(ids);
        sendCommand({ type: 'guard', playerId: game.localPlayerId, entityIds: ids, targetEntityId: targetEntity.id });
        playUnitOrderSound(escorts[0], 'move');
        showToast('护航商队');
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0x79cead);
        return;
      }
    }
    const order = civicOrder(units, targetEntity, ev.shiftKey);
    if (order === 'garrison') {
      const wall = tDef.tags.includes('wall');
      const seats = seatCapacity(targetEntity) - (targetEntity.garrisonCount ?? 0);
      if (!wall && seats <= 0) { showToast(targetEntity.kind === 'building' ? '驻军已满' : '载员已满', 'warn'); return; }
      const eligible = passengersFor(units, targetEntity);
      const passengers = wall ? eligible : eligible.slice(0, seats);
      const ids = passengers.map(e => e.id);
      cancelWallConstruction(ids);
      sendCommand({ type: 'garrison', playerId: game.localPlayerId, entityIds: ids, buildingId: targetEntity.id });
      // The snapshot plays the wall-mount cue when the archer actually reaches the battlement.
      if (!wall) playUnitOrderSound(passengers[0]!, 'move');
    } else if (order === 'repair') {
      const repairers = units.filter(e => registry.getEntity(e.defId).tags.includes('villager'));
      const vils = repairers.map(e => e.id);
      if (!ev.shiftKey) cancelWallConstruction(vils);
      sendCommand({ type: 'repair', playerId: game.localPlayerId, entityIds: vils, targetEntityId: targetEntity.id, queued: ev.shiftKey });
      sound.playOrderRepair(isFemaleVillager(repairers[0]!));
    } else if (order === 'trade') {
      const carts = units.filter(e => registry.getEntity(e.defId).tags.includes('trade'));
      sendCommand({ type: 'trade', playerId: game.localPlayerId, entityIds: carts.map(e => e.id), targetMarketId: targetEntity.id });
      playUnitOrderSound(carts[0]!, 'move');
    }
    if (order) { world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xd5ac57); return; }
    const crew = units.filter(e => economicAction(e, registry.getEntity(e.defId), targetEntity, tDef));
    const worker = crew[0];
    if (worker) {
      const workers = crew.map(e => e.id);
      if (!ev.shiftKey) cancelWallConstruction(workers);
      sendCommand({
        type: 'gather',
        playerId: game.localPlayerId,
        entityIds: workers,
        resourceEntityId: targetEntity.id,
        queued: ev.shiftKey,
      });
      if ((targetEntity.constructionProgress ?? 1) < 1) {
        sound.playBuildPlace(isFemaleVillager(worker));
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xf6e05e);
      } else {
        sound.playOrderGather(gatherTaskFor(tDef), isFemaleVillager(worker));
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0x38bdf8);
      }
      return;
    }
    // Healing and relic retrieval both use the simulation's targeted gather order.
    const monks = units.filter(e => monkInteraction(e, registry.getEntity(e.defId), targetEntity, tDef, false));
    if (monks.length) {
      const ids = monks.map(e => e.id);
      if (!ev.shiftKey) cancelWallConstruction(ids);
      sendCommand({ type: 'gather', playerId: game.localPlayerId, entityIds: ids, resourceEntityId: targetEntity.id, queued: ev.shiftKey });
      sound.playMonkChant();
      world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, tDef.tags.includes('relic') ? 0xf6e05e : 0x65d39a);
      return;
    }
  }

  if (!ev.shiftKey) cancelWallConstruction(unitIds);
  if (targetEntity && (threat || (targetEntity.ownerId >= 0 && targetEntity.ownerId !== game.localPlayerId && !relationTo(targetEntity.ownerId).friendly))) {
    sendCommand({
      type: 'attack_target',
      playerId: game.localPlayerId,
      entityIds: unitIds,
      targetEntityId: targetEntity.id,
      queued: ev.shiftKey,
    });
    playUnitOrderSound(lead, 'attack');
    world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xef4444);
    return;
  }

  sendCommand({ type: 'move', playerId: game.localPlayerId, entityIds: unitIds, target: targetMilli, queued: ev.shiftKey });
  playUnitOrderSound(lead, 'move');
  world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0x48bb78);
}
