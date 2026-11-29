import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import type { SceneryFog } from './scenery-fog.js';
import type { SceneryGrounding } from './scenery-grounding.js';
import { isModelMesh } from '../assets/model-nodes.js';

const fogStates = new Uint8Array([FogState.VISIBLE, FogState.EXPLORED]);
const lodCells = [0.013, 0.026, 0.05, 0.085, 0.14, 0.22];
const closeUpPixels = 74;
const fogSlots = fogStates.length;
const components = ['getX', 'getY', 'getZ', 'getW'] as const;

/** The two horizontal planes of an orthographic frustum are parallel.
 * Their signed constants sum to its vertical span, regardless of pan or pitch. */
export function sceneryPixelsPerTile(frustum: THREE.Frustum,
  viewportHeight = typeof window === 'undefined' ? 0 : window.innerHeight): number {
  const bottom = frustum.planes[2]!, top = frustum.planes[3]!;
  const span = bottom.constant + top.constant;
  return viewportHeight > 0 && span > 0 && bottom.normal.dot(top.normal) < -.999
    ? viewportHeight / span : Infinity;
}

export function acceptsSceneryLod(error: number, pixelsPerTile: number, previous = false): boolean {
  return error * pixelsPerTile <= (previous ? 1 : .85);
}

/** At gameplay zoom these are ground accents; keep the tighter authored silhouette in close-up. */
function decorationError(pixels: number): number {
  return THREE.MathUtils.clamp((closeUpPixels - pixels) * .16, 0, 6);
}

function flowerRank(tile: number, index: number): number {
  const key = tile ^ Math.imul(index, 0x9e3779b1);
  const mixed = Math.imul(key ^ (key >>> 16), 0x7feb352d);
  return (Math.imul(mixed ^ (mixed >>> 15), 0x846ca68b) >>> 30);
}

/** Weld subpixel geometry once. Positions share a representative even across UV
 * seams; the duplicated UV/tangent/color vertices keep their authored island. */
export function buildProjectedGeometry(source: THREE.BufferGeometry, cellSize: number):
  { geometry: THREE.BufferGeometry; error: number } | undefined {
  const position = source.getAttribute('position');
  const uv = source.getAttribute('uv');
  const count = source.index?.count ?? position.count;
  if (count < 12 || source.groups.length || source.drawRange.start || source.drawRange.count < count) return;
  const cells = new Map<string, number>();
  const points = new Uint32Array(position.count);
  const slots = new Uint32Array(position.count);
  const representatives: number[] = [];
  const seams = new Map<string, number>();
  let errorSquared = 0;
  for (let i = 0; i < position.count; i++) {
    const x = position.getX(i), y = position.getY(i), z = position.getZ(i);
    const key = `${Math.round(x / cellSize)},${Math.round(y / cellSize)},${Math.round(z / cellSize)}`;
    let point = cells.get(key);
    if (point === undefined) cells.set(key, point = i);
    points[i] = point;
    const dx = x - position.getX(point), dy = y - position.getY(point), dz = z - position.getZ(point);
    errorSquared = Math.max(errorSquared, dx * dx + dy * dy + dz * dz);
    const seam = uv ? `${point}/${Math.floor(uv.getX(i) * 16)}/${Math.floor(uv.getY(i) * 16)}` : String(point);
    let vertex = seams.get(seam);
    if (vertex === undefined) {
      vertex = representatives.length;
      seams.set(seam, vertex);
      representatives.push(i);
    }
    slots[i] = vertex;
  }
  const indices: number[] = [];
  const faces = new Set<string>();
  for (let i = 0; i < count; i += 3) {
    const a = source.index?.getX(i) ?? i, b = source.index?.getX(i + 1) ?? i + 1, c = source.index?.getX(i + 2) ?? i + 2;
    if (points[a] === points[b] || points[b] === points[c] || points[c] === points[a]) continue;
    const u = slots[a]!, v = slots[b]!, w = slots[c]!;
    const key = u < v && u < w ? `${u}/${v}/${w}` : v < w ? `${v}/${w}/${u}` : `${w}/${u}/${v}`;
    if (faces.has(key)) continue;
    faces.add(key);
    indices.push(u, v, w);
  }
  if (!indices.length || indices.length >= count * .88) return;
  const geometry = new THREE.BufferGeometry();
  for (const [name, attribute] of Object.entries(source.attributes)) {
    const values = new Float32Array(representatives.length * attribute.itemSize);
    for (let i = 0; i < representatives.length; i++) {
      const vertex = representatives[i]!;
      const src = name === 'position' ? points[vertex]! : vertex;
      for (let component = 0; component < attribute.itemSize; component++) {
        const read = components[component];
        values[i * attribute.itemSize + component] = read ? attribute[read](src) : attribute.getComponent(src, component);
      }
    }
    geometry.setAttribute(name, new THREE.BufferAttribute(values, attribute.itemSize));
  }
  geometry.setIndex(indices);
  geometry.computeBoundingSphere();
  return { geometry, error: Math.sqrt(errorSquared) };
}

/** Each material of a prop has one visible and one remembered instance buffer.
 * The original authored transforms are immutable; camera and fog changes only compact the lists. */
export class SceneryInstances {
  private readonly parts: { meshes: THREE.InstancedMesh[]; world: Float32Array }[] = [];
  private readonly bounds: THREE.Sphere[];
  private readonly scales: Float32Array;
  private readonly lodErrors: number[] = [];
  private readonly ownedGeometry = new Set<THREE.BufferGeometry>();
  private readonly tiles: Uint32Array;
  private readonly states: Uint8Array;
  private readonly flowerRanks?: Uint8Array;
  private readonly matrix = new THREE.Matrix4();
  private flowerDensity = 4;

  constructor(parent: THREE.Group, name: string, template: THREE.Group, positions: THREE.Matrix4[],
    mapWidth: number, fog: SceneryFog, castsShadow: boolean, grounding?: SceneryGrounding) {
    const sphere = new THREE.Box3().setFromObject(template).getBoundingSphere(new THREE.Sphere());
    // Keep off-screen casters whose shadows can reach the edge of the view.
    this.bounds = positions.map(pose => {
      const bound = sphere.clone().applyMatrix4(pose);
      if (castsShadow) bound.radius *= 2.8;
      return bound;
    });
    this.tiles = Uint32Array.from(positions, ({ elements: e }) => Math.floor(e[12]!) + mapWidth * Math.floor(e[14]!));
    this.scales = Float32Array.from(positions, pose => pose.getMaxScaleOnAxis());
    this.states = new Uint8Array(positions.length);
    const decoration = name === 'prop_flowers_grass' || name === 'prop_hedgerow_bush';
    if (name === 'prop_flowers_grass') {
      this.flowerRanks = Uint8Array.from(this.tiles, flowerRank);
    }
    const lodCache = new Map<THREE.BufferGeometry, ReturnType<typeof buildProjectedGeometry>[]>();
    template.traverse(source => {
      if (!isModelMesh(source)) return;
      const world = new Float32Array(positions.length * 16);
      for (let i = 0; i < positions.length; i++) {
        this.matrix.multiplyMatrices(positions[i]!, source.matrixWorld).toArray(world, i * 16);
      }
      let lods = lodCache.get(source.geometry);
      if (!lods) {
        let best: ReturnType<typeof buildProjectedGeometry>;
        lods = decoration ? lodCells.map(cell => {
          const next = buildProjectedGeometry(source.geometry, cell);
          if (next && (!best || next.geometry.index!.count < best.geometry.index!.count)) {
            best = next;
            this.ownedGeometry.add(next.geometry);
          } else next?.geometry.dispose();
          return best;
        }) : [];
        lodCache.set(source.geometry, lods);
      }
      const errors = lods.map(lod => (lod?.error ?? 0) * source.matrixWorld.getMaxScaleOnAxis());
      for (let i = 0; i < errors.length; i++) this.lodErrors[i] = Math.max(this.lodErrors[i] ?? 0, errors[i]!);
      const geometries = [source.geometry, ...lods.map(lod => lod?.geometry ?? source.geometry)];
      const meshes = geometries.flatMap(geometry => [0, 1].map(index => {
        const mesh = new THREE.InstancedMesh(geometry, source.material, positions.length);
        mesh.name = name;
        mesh.userData.fogState = fogStates[index];
        mesh.castShadow = castsShadow && source.castShadow;
        mesh.receiveShadow = source.receiveShadow;
        mesh.frustumCulled = mesh.matrixAutoUpdate = false;
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        fog.update(fog.track(mesh, index), fogStates);
        grounding?.apply(name, mesh);
        mesh.visible = false;
        mesh.count = 0;
        parent.add(mesh);
        return mesh;
      }));
      this.parts.push({ meshes, world });
    });
  }

  update(grid: Uint8Array, frustum: THREE.Frustum, pixelsPerTile = sceneryPixelsPerTile(frustum)): void {
    if (this.flowerRanks) {
      this.flowerDensity = pixelsPerTile <= (this.flowerDensity === 2 ? 51 : 48) ? 2 :
        pixelsPerTile <= (this.flowerDensity < 4 ? 65 : 62) ? 3 : 4;
    }
    const relaxedError = decorationError(pixelsPerTile);
    let changed = false;
    for (let i = 0; i < this.tiles.length; i++) {
      const state = grid[this.tiles[i]!]!;
      let next = FogState.UNEXPLORED as number;
      if (state && (!this.flowerRanks || this.flowerRanks[i]! < this.flowerDensity) &&
          frustum.intersectsSphere(this.bounds[i]!)) {
        const previous = Math.floor((this.states[i]! - 1) / fogSlots);
        let lod = 0;
        if (pixelsPerTile < closeUpPixels) for (let tier = this.lodErrors.length; tier > 0; tier--) {
          const error = this.lodErrors[tier - 1]! * this.scales[i]!;
          if (error && acceptsSceneryLod(error, pixelsPerTile / (1 + relaxedError), previous === tier)) {
            lod = tier;
            break;
          }
        }
        next = state + lod * fogSlots;
      }
      if (next === this.states[i]) continue;
      this.states[i] = next;
      changed = true;
    }
    if (!changed) return;
    for (const { meshes, world } of this.parts) {
      for (const mesh of meshes) mesh.count = 0;
      for (let i = 0; i < this.states.length; i++) {
        if (!this.states[i]) continue;
        const mark = this.states[i]! - 1;
        const mesh = meshes[Math.floor(mark / fogSlots) * fogSlots + (mark % fogSlots === FogState.VISIBLE - 1 ? 0 : 1)]!;
        mesh.setMatrixAt(mesh.count++, this.matrix.fromArray(world, i * 16));
      }
      for (const mesh of meshes) {
        mesh.visible = mesh.count > 0;
        if (!mesh.visible) continue;
        mesh.instanceMatrix.clearUpdateRanges();
        mesh.instanceMatrix.addUpdateRange(0, mesh.count * 16);
        mesh.instanceMatrix.needsUpdate = true;
      }
    }
  }

  dispose(): void {
    for (const { meshes } of this.parts) for (const mesh of meshes) mesh.removeFromParent().dispose();
    for (const geometry of this.ownedGeometry) geometry.dispose();
  }
}
