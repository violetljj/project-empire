import { AGE_ORDER, MILLI_TILE, SIM_TPS, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import { canPlaceBuildingPreview, game, registry, sendCommand, showToast } from './game-state.js';

export interface BuildingRuin {
  defId: string; label: string; tileX: number; tileY: number; tilesX: number; tilesY: number;
  isWall: boolean; destroyedTick: number;
}
type Builders = readonly (number | EntityRenderState)[];
const lifetime = 120 * SIM_TPS;
const resources = ['food', 'wood', 'gold', 'stone'] as const;
const ruins: BuildingRuin[] = [];
const completed = new Map<number, EntityRenderState>();
const issued = new Map<BuildingRuin, number>();
// The simulation accepts all foundations, but each worker can queue only sixteen follow-up jobs.
const overflow = new Map<BuildingRuin, { workers: readonly number[]; tick: number; siteId?: number }>();
const knownUnits = new Set<number>();
let previous: RenderSnapshot | undefined, previousGroups: RenderSnapshot | undefined;
let sessionMap: typeof game.currentMap, viewer = -1, tick = -1;

export function clearBuildingRuins(): void {
  ruins.length = 0;
  completed.clear(); issued.clear(); overflow.clear(); knownUnits.clear();
  previous = previousGroups = undefined;
  tick = viewer = -1;
}

function inLocalSession(snapshot: RenderSnapshot): boolean {
  if (snapshot.tick < tick || viewer !== snapshot.viewerPlayerId || sessionMap !== game.currentMap) clearBuildingRuins();
  tick = snapshot.tick; viewer = snapshot.viewerPlayerId; sessionMap = game.currentMap;
  return viewer === game.localPlayerId && !game.readOnly;
}

function contains(site: BuildingRuin, x: number, y: number): boolean {
  return x >= site.tileX && x < site.tileX + site.tilesX && y >= site.tileY && y < site.tileY + site.tilesY;
}

function resumeOverflow(snapshot: RenderSnapshot): void {
  if (!overflow.size) return;
  const idle = new Set(snapshot.players.find(p => p.playerId === viewer)?.idleVillagerIds);
  const entities = new Map(snapshot.entities.map(e => [e.id, e]));
  for (const [ruin, job] of overflow) {
    if (!job.siteId) {
      const site = snapshot.entities.find(e => e.ownerId === viewer && e.defId === ruin.defId &&
        e.x === (ruin.tileX + ruin.tilesX / 2) * MILLI_TILE && e.y === (ruin.tileY + ruin.tilesY / 2) * MILLI_TILE);
      job.siteId = site?.id;
      if (!site && snapshot.tick - job.tick <= 2 * SIM_TPS) continue;
    }
    const site = job.siteId === undefined ? undefined : entities.get(job.siteId);
    const workers = job.workers.filter(id => entities.has(id));
    if (site && site.hp > 0 && (site.constructionProgress ?? 1) < 1 && workers.length) {
      const free = workers.filter(id => idle.has(id));
      if (!free.length) continue;
      sendCommand({ type: 'gather', playerId: viewer, entityIds: free, resourceEntityId: site.id, queued: true });
    }
    overflow.delete(ruin);
  }
}

export function recordBuildingRuins(snapshot: RenderSnapshot): void {
  if (!inLocalSession(snapshot) || previous === snapshot) return;
  const lastTick = previous?.tick ?? -1;
  previous = snapshot;
  const buildings = snapshot.entities.filter(e => e.kind === 'building');
  for (const b of buildings) {
    if (b.ownerId === viewer && (b.constructionProgress ?? 1) >= 1) completed.set(b.id, b);
  }
  const finished = new Set<number>();
  for (const event of snapshot.events) {
    if (event.type === 'building_completed' && event.ownerId === viewer) finished.add(event.entityId);
    if (event.type !== 'entity_died' || event.ownerId !== viewer || event.tick < lastTick ||
        (!completed.has(event.entityId) && !finished.has(event.entityId))) continue;
    const def = registry.entities.get(event.defId);
    if (!def || def.kind !== 'building' || snapshot.tick - event.tick >= lifetime) continue;
    const last = completed.get(event.entityId);
    const tilesX = last?.footprintTilesX ?? def.footprint.tilesX ?? 1;
    const tilesY = last?.footprintTilesY ?? def.footprint.tilesY ?? 1;
    const tileX = Math.floor(event.x / MILLI_TILE - tilesX / 2), tileY = Math.floor(event.y / MILLI_TILE - tilesY / 2);
    if (!ruins.some(r => r.tileX === tileX && r.tileY === tileY && r.destroyedTick === event.tick)) {
      ruins.push({ defId: def.id, label: def.displayName, tileX, tileY, tilesX, tilesY,
        isWall: def.tags.includes('wall') || !!def.footprint.isGate, destroyedTick: event.tick });
    }
    completed.delete(event.entityId);
  }
  // A dead building can remain visible for several snapshots after its death event.
  for (const b of buildings) if (b.hp <= 0 || b.action === 'dead') completed.delete(b.id);
  if (ruins.length) {
    for (const b of snapshot.entities) {
      if (b.kind === 'unit') continue;
      if (b.hp <= 0 || b.action === 'dead') continue;
      const shape = registry.entities.get(b.defId)?.footprint;
      if (b.kind !== 'building' && !(shape?.blocksMovement && shape.shape === 'grid')) continue;
      const w = b.footprintTilesX ?? shape?.tilesX ?? 1, h = b.footprintTilesY ?? shape?.tilesY ?? 1;
      const x = Math.floor(b.x / MILLI_TILE - w / 2), y = Math.floor(b.y / MILLI_TILE - h / 2);
      for (let i = ruins.length - 1; i >= 0; i--) {
        const r = ruins[i]!;
        if (x < r.tileX + r.tilesX && x + w > r.tileX && y < r.tileY + r.tilesY && y + h > r.tileY) ruins.splice(i, 1);
      }
    }
    for (let i = ruins.length - 1; i >= 0; i--) if (snapshot.tick - ruins[i]!.destroyedTick >= lifetime) ruins.splice(i, 1);
    if (ruins.length > 32) ruins.splice(0, ruins.length - 32);
  }
  for (const [site, when] of issued) if (!ruins.includes(site) || tick - when >= 2 * SIM_TPS) issued.delete(site);
  if (!game.matchEnded) resumeOverflow(snapshot);
}

export function getActiveBuildingRuins(): readonly BuildingRuin[] { return ruins; }

function dispatch(sites: readonly BuildingRuin[], builders?: Builders): number {
  const snapshot = game.latestSnapshot;
  const owner = snapshot?.players.find(p => p.playerId === game.localPlayerId);
  if (!snapshot || !owner || owner.defeated || viewer !== owner.playerId || snapshot.viewerPlayerId !== viewer ||
      game.readOnly || game.matchEnded || !sites.length) return 0;
  const villagers = snapshot.entities.filter(e => e.ownerId === viewer && e.kind === 'unit' && e.hp > 0 &&
    e.action !== 'dead' && registry.entities.get(e.defId)?.tags.includes('villager'));
  const chosen = builders?.length ? new Set(builders.map(b => typeof b === 'number' ? b : b.id)) : game.selectedIds;
  let crew = villagers.filter(e => chosen.has(e.id));
  if (!crew.length) crew = villagers.filter(e => owner.idleVillagerIds.includes(e.id));
  if (!crew.length) { showToast('请选中村民，或等空闲村民回来重建。', 'warn'); return 0; }
  const workers = crew.map(e => e.id), budget = { ...owner.resources };
  const techs = new Set(owner.researchedTechIds), branches = new Set(Object.values(owner.chosenAgeBranches ?? {}));
  const resolve = (id: string) => registry.resolveEntityDef(id, owner.civId, owner.age, techs, branches, owner.economicPolicyId, owner.doctrineId);
  for (const r of issued.keys()) {
    const cost = resolve(r.defId).cost;
    if (cost) for (const k of resources) budget[k] -= cost[k];
  }
  let count = 0, shortage = false, unavailable = false;
  for (const r of sites) {
    if (issued.has(r)) continue;
    const def = resolve(r.defId), cost = def.cost;
    if (!cost || def.tags.includes('age_landmark') || def.isTradeWaystation ||
        AGE_ORDER.indexOf(owner.age) < AGE_ORDER.indexOf(def.age) ||
        !canPlaceBuildingPreview(r.tileX, r.tileY, r.tilesX, r.tilesY, def.footprint.placementRule, r.defId)) {
      unavailable = true;
      continue;
    }
    if (resources.some(k => budget[k] < cost[k])) { shortage = true; continue; }
    for (const k of resources) budget[k] -= cost[k];
    sendCommand({ type: 'build', playerId: owner.playerId, builderIds: workers, buildingDefId: r.defId,
      tileX: r.tileX, tileY: r.tileY, queued: count > 0 });
    issued.set(r, snapshot.tick);
    if (count >= 17) overflow.set(r, { workers, tick: snapshot.tick });
    count++;
  }
  const result = count ? `已安排重建 ${count} 处。` : '';
  if (shortage || unavailable || count) showToast(result + (shortage ? '资源不足，余下残址可稍后再建。' :
    unavailable ? '部分残址暂时无法原址建造。' : ''), shortage || unavailable ? 'warn' : 'success');
  return count;
}

export function rebuildRuinAtTile(tileX: number, tileY: number, builders?: Builders): boolean {
  const site = ruins.find(r => contains(r, tileX, tileY));
  if (!site) return false;
  dispatch([site], builders);
  return true;
}

export function rebuildAllRuins(builders?: Builders): number { return dispatch(ruins, builders); }

export function syncReinforcementControlGroups(snapshot: RenderSnapshot): void {
  if (!inLocalSession(snapshot) || previousGroups === snapshot) return;
  previousGroups = snapshot;
  for (const unit of snapshot.entities) {
    if (unit.kind !== 'unit' || unit.ownerId !== viewer || unit.hp <= 0 || unit.action === 'dead' || knownUnits.has(unit.id)) continue;
    knownUnits.add(unit.id);
    if (unit.guardTargetId === undefined) continue;
    for (const members of game.controlGroups.values()) {
      if (members.includes(unit.guardTargetId) && !members.includes(unit.id)) members.push(unit.id);
    }
  }
  for (const event of snapshot.events) if (event.type === 'entity_died') knownUnits.delete(event.entityId);
}
