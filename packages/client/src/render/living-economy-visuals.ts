import * as THREE from 'three';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { VfxSystem } from './vfx-system.js';
import { FogState, MILLI_TILE, PassabilityDomain, type BuildingAuraDef, type EntityDef,
  type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { NavGrid } from '@empire/sim';
import { placementFor } from './build-placement.js';

export interface EconomyPlacement { defId: string; tileX: number; tileY: number; tilesX: number; tilesY: number }
export interface BuildingRuinOverlay extends EconomyPlacement { label: string; isWall: boolean }
type Point = { x: number; y: number };
type Tile = { tileX: number; tileY: number };
type WallCell = Tile & { valid: boolean };
interface Link { kind: 'delivery' | 'aura'; from: Point; to: Point; targetId: number; label: string }
interface Route { cart: EntityRenderState; home: EntityRenderState; remote: EntityRenderState; gold: number }
interface Marks { links: Link[]; gaps: Tile[]; routes: Route[] }
const emptyMarks: Marks = { links: [], gaps: [], routes: [] };
let ruinsSource: () => readonly BuildingRuinOverlay[] = () => [];
export function setBuildingRuinsSource(fn: () => readonly BuildingRuinOverlay[]): void { ruinsSource = fn; }
const center = (e: EntityRenderState): Point => ({ x: e.x / MILLI_TILE, y: e.y / MILLI_TILE });
const built = (e: EntityRenderState) => e.kind === 'building' && e.action !== 'dead' && e.hp > 0 && (e.constructionProgress ?? 1) >= 1;
function auraLabel(a: BuildingAuraDef, target: EntityDef): string {
  if ((a.farmBonusPct || a.farmGoldPerDeposit) && target.resourceNode?.isFarm) return '农田丰产';
  if (a.goldPerNearbyDistinctBuilding || a.goldPerNearbyHouse && target.tags.includes('house') ||
      a.isDomesticTradeHub && target.tags.includes('market')) return '商贸联动';
  if (a.buildSpeedPct || a.militaryTrainPct && target.tags.includes('military') && target.production?.trainableIds.length) return '工坊加速';
  if (a.buildingHealPerInterval) return '建筑修护';
  return '光环覆盖';
}

function districtLabel(source: EntityDef, target: EntityDef, sq: number): string | undefined {
  if (sq <= 4.5 ** 2 && target.resourceNode?.isFarm && source.dropOffResources?.includes('food')) return '农田丰产';
  if (sq <= 5 ** 2 && source.tags.includes('house') && target.tags.includes('market')) return '商贸联动';
  if (sq <= 4.5 ** 2 && !source.buildingAura && source.tags.includes('tech') &&
      target.tags.includes('military') && target.production?.trainableIds.length) return '工坊加速';
  return undefined;
}

export function layoutLinks(p: EconomyPlacement, entities: readonly EntityRenderState[], owner: number, registry: ContentRegistry): Link[] {
  const def = registry.entities.get(p.defId), links: Link[] = [];
  if (!def || owner < 0) return links;
  const from = { x: p.tileX + p.tilesX / 2, y: p.tileY + p.tilesY / 2 };
  const resources = def.resourceNode ? [def.resourceNode.resourceType] : def.dropOffResources;
  const economic = def.tags.includes('economic') || !!resources?.length;
  let nearest: Link | undefined, shortest = Infinity;
  for (const e of entities) {
    if (e.ownerId !== owner || !built(e)) continue;
    const other = registry.entities.get(e.defId);
    if (!other) continue;
    const to = center(e), sq = (from.x - to.x) ** 2 + (from.y - to.y) ** 2;
    if (economic && other.dropOffResources?.some(r => !resources || resources.includes(r)) &&
        (sq < shortest || sq === shortest && e.id < nearest!.targetId)) {
      shortest = sq;
      nearest = { kind: 'delivery', from, to, targetId: e.id, label: sq <= 4.5 ** 2 ? '近交货点' : '交货较远' };
    }
    const aura = other.buildingAura, planned = def.buildingAura;
    const district = districtLabel(other, def, sq) ?? districtLabel(def, other, sq);
    const label = district ?? (aura && sq <= aura.radiusTiles ** 2 ? auraLabel(aura, def) :
      planned && sq <= planned.radiusTiles ** 2 ? auraLabel(planned, other) : undefined);
    if (label) links.push({ kind: 'aura', from, to, targetId: e.id, label });
  }
  if (nearest) links.unshift(nearest);
  return links;
}

// Inspect only the continuation beyond each drag endpoint. A perpendicular bank
// beside a wall is not the missing link in that wall.
export function wallGaps(cells: readonly WallCell[], obstacle: (x: number, y: number) => boolean,
  open: (x: number, y: number) => boolean): Tile[] {
  const gaps: Tile[] = [];
  if (cells.length < 2) return gaps;
  for (const i of [0, cells.length - 1]) {
    const end = cells[i]!, next = cells[i === 0 ? 1 : i - 1]!;
    if (!end.valid) continue;
    const dx = Math.sign(end.tileX - next.tileX), dy = Math.sign(end.tileY - next.tileY);
    const x = end.tileX + dx, y = end.tileY + dy;
    if (open(x, y) && !obstacle(x, y) && obstacle(x + dx, y + dy)) gaps.push({ tileX: x, tileY: y });
  }
  return gaps;
}

function ownMarket(e: EntityRenderState | undefined, owner: number, registry: ContentRegistry): boolean {
  if (!e || e.ownerId !== owner || !built(e)) return false;
  const def = registry.entities.get(e.defId);
  return !!(def?.tags.includes('market') || def?.buildingAura?.isDomesticTradeHub);
}
export function marketRoutes(entities: readonly EntityRenderState[], owner: number, selected: ReadonlySet<number>,
  registry: ContentRegistry): Route[] {
  if (owner < 0 || !selected.size || !entities.some(e => selected.has(e.id) && ownMarket(e, owner, registry))) return [];
  const byId = new Map(entities.filter(built).map(e => [e.id, e])), routes: Route[] = [];
  for (const cart of entities) {
    if (cart.kind !== 'unit' || cart.ownerId !== owner || cart.hp <= 0 || cart.action !== 'trading' ||
        cart.tradeHomeMarketId === undefined || cart.tradeRemoteMarketId === undefined) continue;
    const home = byId.get(cart.tradeHomeMarketId), remote = byId.get(cart.tradeRemoteMarketId);
    if (home && remote && (selected.has(home.id) && ownMarket(home, owner, registry) ||
        selected.has(remote.id) && ownMarket(remote, owner, registry))) routes.push({ cart, home, remote, gold: cart.tradeGoldCarried ?? 0 });
  }
  return routes;
}

const terrainGrids = new WeakMap<MapDocument, NavGrid>();
export function planningMarks(snapshot: RenderSnapshot, registry: ContentRegistry, map: MapDocument,
  selected: ReadonlySet<number>, p: EconomyPlacement | undefined, walls: readonly WallCell[]): Marks {
  const owner = snapshot.viewerPlayerId;
  if (owner < 0) return emptyMarks;
  let gaps: Tile[] = [];
  if (walls.length >= 2) {
    const placement = placementFor(map, registry, snapshot);
    let grid = terrainGrids.get(map);
    if (!grid) terrainGrids.set(map, grid = new NavGrid(map));
    grid.setWinterFreeze(!!snapshot.waterFrozen);
    const known = (x: number, y: number) => grid.inBounds(x, y) && snapshot.fogGrid[grid.index(x, y)] !== FogState.UNEXPLORED;
    const barrier = (x: number, y: number) => known(x, y) &&
      (!!placement.wallAt(x, y, owner) || !grid.isWalkable(x, y, PassabilityDomain.LAND | PassabilityDomain.SHALLOW));
    gaps = wallGaps(walls, barrier, (x, y) => known(x, y) && !placement.issue(x, y, 1, 1));
  }
  return { links: p ? layoutLinks(p, snapshot.entities, owner, registry) : [], gaps,
    routes: marketRoutes(snapshot.entities, owner, selected, registry) };
}

export class EconomyPlanningOverlay {
  private snapshot?: RenderSnapshot;
  private key?: string;
  private cached = emptyMarks;
  constructor(private readonly map: MapDocument, private readonly registry: ContentRegistry) {}
  sync(snapshot: RenderSnapshot): void { this.snapshot = snapshot; this.key = undefined; }
  readonly explored = (x: number, y: number): boolean => {
    const s = this.snapshot, tx = Math.floor(x), ty = Math.floor(y);
    return !!s && tx >= 0 && ty >= 0 && tx < this.map.width && ty < this.map.height &&
      (s.viewerPlayerId < 0 || s.fogGrid[ty * this.map.width + tx] !== FogState.UNEXPLORED);
  };
  marks(selected: ReadonlySet<number>, p: EconomyPlacement | undefined, walls: readonly WallCell[],
    entities?: ReadonlyMap<number, EntityRenderState>): Marks {
    const s = this.snapshot;
    if (!s || s.viewerPlayerId < 0) return emptyMarks;
    const markets: number[] = [];
    for (const id of selected) {
      const e = entities ? entities.get(id) : s.entities.find(item => item.id === id);
      if (ownMarket(e, s.viewerPlayerId, this.registry)) markets.push(id);
    }
    if (!markets.length && !p && !walls.length) return emptyMarks;
    const key = [p?.defId, p?.tileX, p?.tileY, p?.tilesX, p?.tilesY, markets.join(','),
      walls.map(c => `${c.tileX},${c.tileY},${+c.valid}`).join('/')].join('|');
    if (key !== this.key) {
      this.cached = planningMarks(s, this.registry, this.map, new Set(markets), p, walls);
      this.key = key;
    }
    return this.cached;
  }
}

export function drawEconomyOverlay(ctx: CanvasRenderingContext2D, marks: Marks,
  project: (x: number, y: number) => Point, explored: (x: number, y: number) => boolean, scale = 1): void {
  const ruins = ruinsSource();
  if (!marks.links.length && !marks.gaps.length && !marks.routes.length && !ruins.length) return;
  ctx.save(); ctx.scale(scale, scale);
  ctx.font = '600 11px "Microsoft YaHei", sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  const tag = (label: string, x: number, y: number, color: string) => {
    const w = ctx.measureText(label).width + 8;
    ctx.fillStyle = 'rgba(32,38,31,.84)'; ctx.fillRect(x - w / 2, y - 8, w, 16);
    ctx.fillStyle = color; ctx.fillText(label, x, y);
  };
  const segment = (a: Point, b: Point, color: string) => {
    ctx.strokeStyle = color; ctx.lineWidth = 1.4; ctx.setLineDash([5, 5]);
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
  };
  const box = (tile: Tile, w: number, h: number, ink: string, label: string) => {
    const { tileX: x, tileY: y } = tile;
    if (!explored(x + w / 2, y + h / 2)) return;
    ctx.strokeStyle = ink; ctx.lineWidth = 1.4; ctx.setLineDash([4, 4]); ctx.beginPath();
    for (const [dx, dy] of [[0, 0], [w, 0], [w, h], [0, h]] as const) {
      const p = project(x + dx, y + dy);
      if (!dx && !dy) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
    }
    ctx.closePath(); ctx.stroke();
    const p = project(x + w / 2, y + h / 2); tag(label, p.x, p.y, ink);
  };
  for (const ruin of ruins) box(ruin, ruin.tilesX, ruin.tilesY, '#cfbda2', '可重建');
  for (const gap of marks.gaps) box(gap, 1, 1, '#ff986b', '⚠ 1格缺口');
  for (const link of marks.links) {
    const a = { ...project(link.from.x, link.from.y) }, b = project(link.to.x, link.to.y);
    const ink = link.kind === 'aura' ? '#e7bd67' : '#a3d3be';
    segment(a, b, ink);
    const t = link.kind === 'aura' ? .68 : .32;
    tag(link.label, a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, ink);
  }
  const drawn = new Set<string>();
  for (const { cart, home, remote, gold } of marks.routes) {
    const a = { ...project(home.x / MILLI_TILE, home.y / MILLI_TILE) }, b = { ...project(remote.x / MILLI_TILE, remote.y / MILLI_TILE) };
    const key = home.id + '/' + remote.id, ink = '#e6c479';
    if (!drawn.has(key)) { segment(a, b, ink); drawn.add(key); }
    const at = project(cart.x / MILLI_TILE, cart.y / MILLI_TILE);
    const angle = Math.atan2(b.y - a.y, b.x - a.x) + (gold > 0 ? Math.PI : 0);
    ctx.save(); ctx.translate(at.x, at.y); ctx.rotate(angle); ctx.fillStyle = ink;
    ctx.beginPath(); ctx.moveTo(6, 0); ctx.lineTo(-4, -4); ctx.lineTo(-4, 4); ctx.closePath(); ctx.fill(); ctx.restore();
    tag(gold > 0 ? `载金 ${gold}` : '空车出发', at.x, at.y - 12, ink);
  }
  ctx.restore();
}

export function farmFullness(e: EntityRenderState): number | undefined {
  if (e.defId !== 'farm' || e.resourceRemaining === undefined || !e.resourceInitial) return;
  return Math.min(1, Math.max(0, e.resourceRemaining / e.resourceInitial));
}

export function busyWorkshop(e: EntityRenderState): boolean {
  return built(e) && (e.productionQueue?.length ?? 0) > 0;
}

export function loadedTradeCart(e: EntityRenderState): boolean {
  return e.kind === 'unit' && e.hp > 0 && e.action !== 'dead' && (e.tradeGoldCarried ?? 0) > 0;
}

const maxCargo = 48;
export class LivingEconomyWorld {
  private readonly active = new Set<EntityVisualNode>();
  private readonly baseHeight = new WeakMap<EntityVisualNode, number>();
  private readonly ripening = new Map<EntityVisualNode, number>();
  private readonly nextPuff = new WeakMap<EntityVisualNode, number>();
  private readonly cargo = new THREE.InstancedMesh(new THREE.BoxGeometry(.39, .25, .32),
    new THREE.MeshStandardMaterial({ color: 0xd6a04e, roughness: .85 }), maxCargo);
  private readonly pose = new THREE.Object3D();
  private elapsed = 0;

  constructor(scene: THREE.Scene, private readonly vfx: Pick<VfxSystem, 'spawnSmokePuff'>,
    warm: (object: THREE.Object3D) => void) {
    this.cargo.name = 'Merchant cargo';
    this.cargo.frustumCulled = false;
    this.cargo.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    warm(this.cargo);
    this.cargo.count = 0;
    this.cargo.visible = false;
    scene.add(this.cargo);
  }

  sync(node: EntityVisualNode): void {
    const e = node.entity;
    if (node.fog.state !== FogState.VISIBLE) { this.forget(node); return; }
    const fill = farmFullness(e);
    if (fill !== undefined) {
      const base = this.baseHeight.get(node) ?? node.model.scale.y;
      const y = base * (.86 + .14 * fill);
      if (!this.baseHeight.has(node)) {
        this.baseHeight.set(node, base);
        node.model.scale.y = y;
        node.root.invalidateMatrix();
      } else if (node.model.scale.y !== y) this.ripening.set(node, y);
      else this.ripening.delete(node);
    }
    if (loadedTradeCart(e) || busyWorkshop(e) || e.chargeReady) {
      this.active.add(node);
    } else this.active.delete(node);
  }

  forget(node: EntityVisualNode): void {
    this.active.delete(node);
    this.ripening.delete(node);
  }

  frame(dt: number): void {
    this.elapsed += dt;
    if (dt > 0 && this.ripening.size) {
      const blend = 1 - Math.exp(-dt * 6);
      for (const [node, target] of this.ripening) {
        const y = node.model.scale.y + (target - node.model.scale.y) * blend;
        node.model.scale.y = Math.abs(y - target) < .0005 ? target : y;
        node.root.invalidateMatrix();
        if (node.model.scale.y === target) this.ripening.delete(node);
      }
    }
    let slots = 0;
    const matrices = this.cargo.instanceMatrix;
    let firstChanged = maxCargo, lastChanged = -1;
    for (const node of this.active) {
      if (!node.inView || !node.root.visible || node.root.retiring || node.fog.state !== FogState.VISIBLE) continue;
      const e = node.entity, { x, y, z } = node.root.position;
      if (loadedTradeCart(e) && slots < maxCargo) {
        const yaw = node.currentYaw;
        this.pose.position.set(x - .38 * Math.sin(yaw), y + .55 * node.modelHeight, z - .38 * Math.cos(yaw));
        this.pose.rotation.y = yaw;
        this.pose.updateMatrix();
        const values = this.pose.matrix.elements;
        for (let i = 0; i < 16; i++) {
          if (Math.fround(values[i]!) === matrices.array[slots * 16 + i]) continue;
          this.cargo.setMatrixAt(slots, this.pose.matrix);
          firstChanged = Math.min(firstChanged, slots);
          lastChanged = slots;
          break;
        }
        slots++;
      }
      if (dt <= 0 || this.elapsed < (this.nextPuff.get(node) ?? 0)) continue;
      if (busyWorkshop(e)) {
        const roof = y + .88 * node.modelHeight;
        this.vfx.spawnSmokePuff(x + .19, roof, z - .17, 'ash', .06, .03);
        this.vfx.spawnSmokePuff(x + .19, roof - .08, z - .17, 'ember', .02, .01);
        this.nextPuff.set(node, this.elapsed + 2.2 + (e.id % 7) * .13);
      } else if (e.chargeReady && node.isTranslating) {
        const dx = Math.sin(node.currentYaw), dz = Math.cos(node.currentYaw);
        this.vfx.spawnSmokePuff(x - .43 * dx, y + .05, z - .43 * dz, 'hoof', -.18 * dx, -.18 * dz);
        this.nextPuff.set(node, this.elapsed + .40 + (e.id % 5) * .035);
      }
    }
    this.cargo.count = slots;
    this.cargo.visible = slots > 0;
    if (lastChanged >= 0) {
      matrices.addUpdateRange(firstChanged * 16, (lastChanged - firstChanged + 1) * 16);
      matrices.needsUpdate = true;
    }
  }

  dispose(): void {
    this.active.clear();
    this.ripening.clear();
    this.cargo.removeFromParent();
    this.cargo.dispose();
    this.cargo.geometry.dispose();
    this.cargo.material.dispose();
  }
}
