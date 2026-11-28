import * as THREE from 'three';
import { FogState, GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type EntityId, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AtmosphereFx } from './atmosphere-fx.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { TerrainRig } from './terrain-builder.js';

const GROUND = 0, WORK = 1, JOIN = 2, ATTACK = 3, TRADE = 4;
const routeColors = [0xffcf63, 0x43df93, 0x65caff, 0xf34e68, 0xff9447].map(hex => new THREE.Color(hex));
const STRIDE = 5, RING_SEGMENTS = 32;
interface Route {
  x: number; z: number; endX: number; endZ: number;
  kind: number; radius: number;
}

function targetKind(t: EntityRenderState, def: EntityDef, viewer: PlayerHudState, owner: PlayerHudState | undefined,
  trainsBuilders: boolean): number {
  const own = t.ownerId === viewer.playerId;
  const teamStance = owner?.team === viewer.team ? 'ally' : 'enemy';
  const stance = owner && (viewer.diplomacy?.[owner.playerId] ?? teamStance);
  const friendly = own || (stance === 'ally' && (owner?.diplomacy?.[viewer.playerId] ?? teamStance) === 'ally');
  if ((t.kind === 'unit' || t.kind === 'building') && !own && stance === 'enemy') return ATTACK;
  const complete = (t.constructionProgress ?? 1) >= 1;
  if (!complete) return own ? WORK : GROUND;
  if (def.resourceNode && t.resourceRemaining !== 0 && (!def.resourceNode.isFarm || own)) return WORK;
  const repairable = friendly && t.hp < t.maxHp && (t.kind === 'building' || def.tags.includes('siege'));
  if (repairable && trainsBuilders) return WORK;
  const tradePost = t.ownerId === GAIA_PLAYER_ID && (def.isTradeWaystation || def.tags.includes('neutral_market'));
  const tradeMarket = own ? def.buildingAura?.isDomesticTradeHub : friendly && def.tags.includes('market');
  if (tradePost || tradeMarket) return TRADE;
  if ((own && def.garrison && (t.garrisonCount ?? 0) < def.garrison.capacity) || (friendly && t.kind === 'unit')) return JOIN;
  return GROUND;
}

/** One line batch and two instanced meshes for every selected producer. */
export class RallyVisuals {
  private readonly routes: Route[] = [];
  private activeRoutes = 0;
  private readonly lines: THREE.LineSegments<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private buffer = new THREE.InterleavedBuffer(new Float32Array(0), STRIDE);
  private readonly matrix = new THREE.Matrix4();
  private poles = new THREE.InstancedMesh(new THREE.CylinderGeometry(.03, .03, 1.35, 6),
    new THREE.MeshStandardMaterial({ color: 0xe2e8f0 }), 1);
  private flags = new THREE.InstancedMesh(new THREE.BoxGeometry(.48, .28, .04, 6, 1, 1),
    new THREE.MeshStandardMaterial({ emissive: 0x272727 }), 1);
  private readonly markers = new Set<number>();
  private readonly resourceRings = new Set<number>();
  private cursor = 0;

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig,
    private readonly registry: ContentRegistry, private readonly mapWidth: number, wind: AtmosphereFx) {
    const ink = new THREE.ShaderMaterial({
      uniforms: { fogMap: { value: terrain.fogTexture }, routeInk: { value: routeColors } },
      vertexShader: `attribute vec2 route;
        varying vec2 mark; varying vec2 tile;
        void main() {
          mark = route; tile = position.xz;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
        }`,
      fragmentShader: `uniform highp sampler2D fogMap;
        uniform vec3 routeInk[${routeColors.length}];
        varying vec2 mark; varying vec2 tile;
        void main() {
          ivec2 cell = ivec2(floor(tile)), size = textureSize(fogMap, 0);
          if (any(lessThan(cell, ivec2(0))) || any(greaterThanEqual(cell, size))) discard;
          vec4 fog = texelFetch(fogMap, cell, 0);
          if (fog.g < .5) discard;
          float dash = mark.x / (mark.y < .5 ? .50 : .70);
          float aa = clamp(fwidth(dash), .01, .18);
          float coverage = mark.x < 0. ? .76 : 1. - smoothstep(.30, .30 + aa, abs(fract(dash) - .5));
          if (coverage < .01) discard;
          vec3 ink = routeInk[int(mark.y + .5)];
          gl_FragColor = vec4(ink, .78 * coverage * mix(.67, 1., fog.b));
          #include <colorspace_fragment>
        }`,
      transparent: true, depthWrite: false, toneMapped: false,
    });
    this.lines = new THREE.LineSegments(new THREE.BufferGeometry(), ink);
    this.lines.name = 'Rally routes';
    this.lines.visible = this.lines.frustumCulled = false;
    this.lines.renderOrder = 5;
    this.scene.add(this.lines);
    wind.bindPennant(this.flags);
    this.attachFlags();
  }

  private attachFlags(): void {
    this.poles.name = 'Rally poles';
    this.flags.name = 'Rally pennants';
    this.poles.count = this.flags.count = 0;
    this.poles.frustumCulled = this.flags.frustumCulled = false;
    this.poles.visible = this.flags.visible = false;
    this.scene.add(this.poles, this.flags);
  }

  sync(selected: ReadonlySet<EntityId>, nodes: ReadonlyMap<EntityId, EntityVisualNode>,
    viewerId: number, players: ReadonlyMap<number, PlayerHudState>): void {
    if (!selected.size && !this.activeRoutes) return;
    let count = 0, dirty = false;
    const viewer = players.get(viewerId);
    for (const id of selected) {
      const e = nodes.get(id)?.entity;
      if (!e || e.ownerId !== viewerId || !viewer || e.kind !== 'building' || e.action === 'dead' ||
          (e.constructionProgress ?? 1) < 1 || e.rallyX === undefined || e.rallyY === undefined) continue;
      const producer = this.registry.entities.get(e.defId);
      if (!producer?.production?.trainableIds.length && !producer?.tags.includes('castle')) continue;
      let kind = GROUND, radius = 0, endX = e.rallyX, endZ = e.rallyY;
      const target = e.rallyTargetEntityId === undefined ? undefined : nodes.get(e.rallyTargetEntityId);
      if (target?.fog.state === FogState.VISIBLE && target.entity.action !== 'dead') {
        const t = target.entity;
        const def = this.registry.entities.get(t.defId);
        const trainsBuilders = t.hp < t.maxHp && !!producer.production?.trainableIds.some(
          unitId => this.registry.entities.get(unitId)?.tags.includes('villager'));
        if (def) kind = targetKind(t, def, viewer, players.get(t.ownerId), trainsBuilders);
        if (kind === WORK && def?.resourceNode && t.resourceRemaining !== 0 && (t.constructionProgress ?? 1) >= 1) {
          radius = Math.max(.55, (t.radiusMilli ?? 0) / MILLI_TILE + .12,
            .57 * Math.max(t.footprintTilesX ?? 0, t.footprintTilesY ?? 0));
        }
        if (kind !== GROUND) { endX = t.x; endZ = t.y; }
      }
      const route = this.routes[count++] ??= { x: -1, z: -1, endX: -1, endZ: -1, kind: -1, radius: 0 };
      if (route.x === e.x && route.z === e.y && route.endX === endX && route.endZ === endZ &&
          route.kind === kind && route.radius === radius) continue;
      route.x = e.x; route.z = e.y; route.endX = endX; route.endZ = endZ;
      route.kind = kind; route.radius = radius;
      dirty = true;
    }
    if (count === this.activeRoutes && !dirty) return;
    this.activeRoutes = count;
    this.rebuild();
  }

  private rebuild(): void {
    // Size once before emission. Existing attributes stay on the GPU until a larger selection needs them.
    let vertices = 0;
    for (let i = 0; i < this.activeRoutes; i++) {
      const r = this.routes[i]!;
      vertices += 2 * Math.ceil(Math.hypot(r.x - r.endX, r.z - r.endZ) / 400);
      if (r.radius) vertices += 2 * RING_SEGMENTS;
    }
    if (vertices > this.buffer.count) {
      this.lines.geometry.dispose();
      this.buffer = new THREE.InterleavedBuffer(new Float32Array(THREE.MathUtils.ceilPowerOfTwo(vertices) * STRIDE), STRIDE)
        .setUsage(THREE.DynamicDrawUsage);
      this.lines.geometry.setAttribute('position', new THREE.InterleavedBufferAttribute(this.buffer, 3, 0));
      this.lines.geometry.setAttribute('route', new THREE.InterleavedBufferAttribute(this.buffer, 2, 3));
    }
    if (this.activeRoutes > this.flags.instanceMatrix.count) {
      const capacity = THREE.MathUtils.ceilPowerOfTwo(this.activeRoutes);
      this.scene.remove(this.poles, this.flags);
      this.poles.dispose(); this.flags.dispose();
      this.poles = new THREE.InstancedMesh(this.poles.geometry, this.poles.material, capacity);
      this.flags = new THREE.InstancedMesh(this.flags.geometry, this.flags.material, capacity);
      this.attachFlags();
    }
    this.cursor = this.flags.count = this.poles.count = 0;
    this.markers.clear();
    this.resourceRings.clear();
    for (let i = 0; i < this.activeRoutes; i++) {
      const r = this.routes[i]!;
      const x = r.x / MILLI_TILE, z = r.z / MILLI_TILE, endX = r.endX / MILLI_TILE, endZ = r.endZ / MILLI_TILE;
      const dx = endX - x, dz = endZ - z, length = Math.hypot(dx, dz);
      const steps = Math.ceil(Math.hypot(r.x - r.endX, r.z - r.endZ) / 400);
      let px = x, pz = z, py = this.terrain.getWaterHeightAtWorld(x, z);
      for (let step = 1; step <= steps; step++) {
        this.vertex(px, py, pz, length * (step - 1) / steps, r.kind);
        const t = step / steps;
        px = x + dx * t; pz = z + dz * t;
        py = this.terrain.getWaterHeightAtWorld(px, pz);
        this.vertex(px, py, pz, length * t, r.kind);
      }
      const key = r.endZ * (this.mapWidth * MILLI_TILE + 1) + r.endX;
      if (r.radius && !this.resourceRings.has(key)) {
        this.resourceRings.add(key);
        this.ring(endX, endZ, r.radius);
      }
      if (this.markers.has(key)) continue;
      this.markers.add(key);
      const y = this.terrain.getWaterHeightAtWorld(endX, endZ);
      this.poles.setMatrixAt(this.poles.count++, this.matrix.makeTranslation(endX, y + .675, endZ));
      this.flags.setColorAt(this.flags.count, routeColors[r.kind]!);
      this.flags.setMatrixAt(this.flags.count++, this.matrix.makeTranslation(endX + .24, y + 1.15, endZ));
    }
    this.lines.visible = this.cursor > 0;
    this.lines.geometry.setDrawRange(0, this.cursor);
    if (this.cursor) this.buffer.needsUpdate = true;
    this.flags.visible = this.poles.visible = this.flags.count > 0;
    if (this.flags.visible) {
      this.flags.instanceMatrix.needsUpdate = this.poles.instanceMatrix.needsUpdate = true;
      this.flags.instanceColor!.needsUpdate = true;
    }
  }

  private ring(x: number, z: number, radius: number): void {
    let px = x + radius, pz = z, py = this.terrain.getWaterHeightAtWorld(px, pz);
    for (let i = 1; i <= RING_SEGMENTS; i++) {
      this.vertex(px, py, pz, -1, WORK);
      const angle = i * Math.PI * 2 / RING_SEGMENTS;
      px = x + radius * Math.cos(angle); pz = z + radius * Math.sin(angle);
      py = this.terrain.getWaterHeightAtWorld(px, pz);
      this.vertex(px, py, pz, -1, WORK);
    }
  }

  private vertex(x: number, y: number, z: number, arc: number, kind: number): void {
    const i = this.cursor++ * STRIDE, data = this.buffer.array;
    data[i] = x; data[i + 1] = y + .09; data[i + 2] = z;
    data[i + 3] = arc; data[i + 4] = kind;
  }

  dispose(): void {
    this.scene.remove(this.lines, this.poles, this.flags);
    this.lines.geometry.dispose(); this.lines.material.dispose();
    this.poles.dispose(); this.poles.geometry.dispose(); this.poles.material.dispose();
    this.flags.dispose(); this.flags.geometry.dispose(); this.flags.material.dispose();
  }
}
