import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import type { PlacementRule } from './build-placement.js';
import { dockDeckLevel, fitBuildingFootprint } from './building-footprint.js';
import { FoundationSediment } from './foundation-sediment.js';
import { TessellateModifier } from 'three/examples/jsm/modifiers/TessellateModifier.js';
import type { EntityRenderState } from '@empire/contracts';
import type { FogSubject, SceneryFog } from './scenery-fog.js';
import type { TerrainRig } from './terrain-builder.js';
import { townYardStyle, type TownYardStyle } from './ground-wear.js';

// Four staggered courses of dressed fieldstone. Mortar and chipped edges also
// drive the bump map, so the joints pick up the same sunlight as the stonework.
function masonryTexture(): THREE.DataTexture {
  const width = 128, height = 64;
  const pixels = new Uint8Array(width * height * 4);
  for (let y = 0; y < height; y++) {
    const row = Math.floor(y / 16);
    for (let x = 0; x < width; x++) {
      const u = (x + (row % 2) * 16 + 1.2 * Math.sin(y * Math.PI / 8)) / 32;
      const v = (y + 0.7 * Math.sin(x * Math.PI / 16)) / 16;
      const stone = Math.floor(u) % 4;
      const grain = ((Math.imul(x + 17, 757) ^ Math.imul(y + x * y, 113)) & 15) / 15;
      const joint = Math.min(32 * Math.abs(u - Math.round(u)), 16 * Math.abs(v - Math.round(v)));
      const face = THREE.MathUtils.smoothstep(joint + grain * 0.7, 0.5, 2.3);
      const shade = 56 + face * (24 + ((stone * 71 + row * 19) % 29)) + grain * 7;
      const i = (y * width + x) * 4;
      pixels.set([shade + 5, shade + 3, shade - 3, 255], i);
    }
  }
  const texture = new THREE.DataTexture(pixels, width, height);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.generateMipmaps = true;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

const fittedFields = new WeakMap<THREE.Group, THREE.BufferGeometry[]>();
export function releaseFieldGeometry(model: THREE.Group): void {
  fittedFields.get(model)?.forEach(geometry => geometry.dispose());
  fittedFields.delete(model);
}

const fieldTessellation = new TessellateModifier(0.42, 9);
const fieldTemplates = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();

// Subdivide each authored primitive once. The cached template stays on the CPU.
export function fieldTemplate(original: THREE.BufferGeometry): THREE.BufferGeometry {
  const cached = fieldTemplates.get(original);
  if (cached) return cached;
  const source = original.clone(), color = source.getAttribute('color');
  // The painted GLB stores opaque normalized RGBA16. The modifier interpolates float RGB.
  if (color && (color.normalized || color.itemSize !== 3)) {
    const rgb = new THREE.Float32BufferAttribute(new Float32Array(color.count * 3), 3);
    for (let i = 0; i < color.count; i++) rgb.setXYZ(i, color.getX(i), color.getY(i), color.getZ(i));
    source.setAttribute('color', rgb);
  }
  const template = fieldTessellation.modify(source);
  source.dispose();
  fieldTemplates.set(original, template);
  return template;
}

export function createFittedFieldGeometry(original: THREE.BufferGeometry) {
  const geometry = fieldTemplate(original).clone();
  const offsets = new THREE.Float32BufferAttribute(new Float32Array(geometry.getAttribute('position').count * 3), 3);
  geometry.morphTargetsRelative = true;
  geometry.morphAttributes.position = [offsets];
  return { geometry, offsets };
}

// A field or stake row spans the fold between terrain triangles. Add vertices on
// folded ground while keeping bind-pose heights for ResourceVisual.harvestRows.
function conformFootprint(root: THREE.Group, model: THREE.Group, width: number, depth: number, terrain: TerrainRig): void {
  const { x, y, z } = root.position;
  const up = new THREE.Vector3(0, 1, 0).applyQuaternion(root.quaternion);
  let residual = 0;
  for (let iz = Math.ceil(z - depth / 2); iz <= z + depth / 2; iz++) {
    for (let ix = Math.ceil(x - width / 2); ix <= x + width / 2; ix++) {
      const planeY = y - (up.x * (ix - x) + up.z * (iz - z)) / up.y;
      residual = Math.max(residual, Math.abs(terrain.getHeightAtWorld(ix, iz) + 0.03 - planeY));
    }
  }
  if (residual < 0.022) return;

  root.updateWorldMatrix(true, true);
  const bed = new THREE.Plane().setFromNormalAndCoplanarPoint(up, root.position);
  const owned: THREE.BufferGeometry[] = [];
  const point = new THREE.Vector3(), delta = new THREE.Vector3();
  const face = new THREE.Triangle(), before = new THREE.Vector3(), after = new THREE.Vector3();
  const turn = new THREE.Quaternion();
  model.traverse(mesh => {
    if (!(mesh instanceof THREE.Mesh)) return;
    const { geometry, offsets } = createFittedFieldGeometry(mesh.geometry);
    const pos = geometry.getAttribute('position'), normal = geometry.getAttribute('normal');
    const lift = new THREE.Vector3(0, 1, 0).applyMatrix3(new THREE.Matrix3().setFromMatrix4(mesh.matrixWorld).invert());
    for (let i = 0; i < pos.count; i++) {
      point.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      bed.projectPoint(point, point);
      const dy = terrain.getHeightAtWorld(point.x, point.z) + 0.03 - point.y;
      offsets.setXYZ(i, lift.x * dy, lift.y * dy, lift.z * dy);
    }
    // Rotate the authored, smooth normals by each triangle's change of plane.
    for (let i = 0; i < pos.count; i += 3) {
      face.a.fromBufferAttribute(pos, i); face.b.fromBufferAttribute(pos, i + 1); face.c.fromBufferAttribute(pos, i + 2);
      face.getNormal(before);
      face.a.add(delta.fromBufferAttribute(offsets, i));
      face.b.add(delta.fromBufferAttribute(offsets, i + 1));
      face.c.add(delta.fromBufferAttribute(offsets, i + 2));
      turn.setFromUnitVectors(before, face.getNormal(after));
      for (let j = i; j < i + 3; j++) {
        point.fromBufferAttribute(normal, j).applyQuaternion(turn).normalize();
        normal.setXYZ(j, point.x, point.y, point.z);
      }
    }
    mesh.geometry = geometry;
    mesh.updateMorphTargets();
    mesh.morphTargetInfluences![0] = 1;
    owned.push(geometry);
  });
  fittedFields.set(model, owned);
}

/** Shared per battlefield. Cache UVs by footprint and course count, never by world position. */
export interface BuildingBase {
  x: number; z: number; halfX: number; halfZ: number; blend: boolean; platformY?: number;
  yardStyle?: TownYardStyle;
  groundScorch?: number;
  onGroundScorch?: (intensity: number) => void;
}

const buildingBases = new WeakMap<THREE.Group, BuildingBase>();

export function foundationOf(root: THREE.Group): BuildingBase | undefined {
  return buildingBases.get(root);
}

// Buildings which use sediment stand upright (fields follow the slope separately).
// Keep each column's lowest vertex; roofs sharing the GLB primitive cannot widen
// the contact patch. The convex outline gives exact world bounds at any yaw.
class FootProfile {
  private readonly columns: THREE.Vector3[];
  private readonly outlines = new Map<number, THREE.Vector3[]>();
  private readonly levels: number[];

  constructor(model: THREE.Group, readonly ceiling: number) {
    const columns = new Map<number, Map<number, THREE.Vector3>>();
    const relative = new THREE.Matrix4(), bounds = new THREE.Box3(), p = new THREE.Vector3();
    const inverse = model.matrixWorld.clone().invert();
    model.traverse(mesh => {
      if (!isModelMesh(mesh) || mesh.name === 'BuildingShadowProxy') return;
      relative.multiplyMatrices(inverse, mesh.matrixWorld);
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      if (bounds.copy(mesh.geometry.boundingBox!).applyMatrix4(relative).min.y > ceiling) return;
      const xyz = mesh.geometry.getAttribute('position');
      for (let i = 0; i < xyz.count; i++) {
        p.fromBufferAttribute(xyz, i).applyMatrix4(relative);
        if (p.y > ceiling) continue;
        let row = columns.get(p.x);
        if (!row) columns.set(p.x, row = new Map());
        const prior = row.get(p.z);
        if (!prior) row.set(p.z, p.clone());
        else if (p.y < prior.y) prior.y = p.y;
      }
    });
    this.columns = Array.from(columns.values()).flatMap(row => Array.from(row.values())).sort((a,b) => a.x-b.x || a.z-b.z);
    this.levels = [...new Set(this.columns.map(p => p.y))].sort((a,b) => a-b);
  }

  outline(cut: number): THREE.Vector3[] {
    let lo = 0, hi = this.levels.length;
    while (lo < hi) {
      const mid = (lo+hi) >>> 1;
      if (this.levels[mid]! <= cut) lo = mid+1; else hi = mid;
    }
    const prior = this.outlines.get(lo);
    if (prior) return prior;
    const lower: THREE.Vector3[] = [], upper: THREE.Vector3[] = [];
    const push = (half: THREE.Vector3[], p: THREE.Vector3, side: number) => {
      while (half.length >= 2) {
        const a = half[half.length-2]!, b = half[half.length-1]!;
        if (side * ((b.x-a.x)*(p.z-a.z) - (b.z-a.z)*(p.x-a.x)) > 0) break;
        half.pop();
      }
      half.push(p);
    };
    for (const p of this.columns) if (p.y <= cut) { push(lower,p,1); push(upper,p,-1); }
    const result = lower.concat(upper.slice(1,-1));
    this.outlines.set(lo,result);
    return result;
  }
}

export class BuildingFoundations {
  private readonly sediment = new FoundationSediment();
  private readonly feet = new Map<string, FootProfile>();
  private readonly footPoint = new THREE.Vector3();
  private readonly footBounds = new THREE.Box3();

  prewarm(fog: SceneryFog, terrain: TerrainRig, compile: (model: THREE.Object3D, clipped: boolean) => void): void {
    this.sediment.prewarm(fog, terrain, compile);
  }

  private measureFoot(model: THREE.Group, base: BuildingBase, floor: number): void {
    model.updateWorldMatrix(true, false);
    const id: string | undefined = model.userData.assetModelId;
    const matrix = model.matrixWorld, m = matrix.elements;
    const cut = (floor + .11 - m[13]) / m[5];
    let profile = id ? this.feet.get(id) : undefined;
    if (!profile || cut > profile.ceiling) {
      model.updateWorldMatrix(false, true);
      profile = new FootProfile(model, Math.max(.25, 2*cut));
      if (id) this.feet.set(id, profile);
    }
    const foot = this.footBounds.makeEmpty();
    for (const p of profile.outline(cut))
      foot.expandByPoint(this.footPoint.copy(p).applyMatrix4(matrix));
    if (foot.max.x-foot.min.x < .1 || foot.max.z-foot.min.z < .1) return;
    base.x = (foot.min.x+foot.max.x)/2; base.z = (foot.min.z+foot.max.z)/2;
    base.halfX = (foot.max.x-foot.min.x)/2; base.halfZ = (foot.max.z-foot.min.z)/2;
  }

  blend(fog: FogSubject, base: BuildingBase, floor: number, terrain: TerrainRig): void {
    if (base.blend) this.sediment.apply(fog, floor, terrain);
  }

  release(fog: FogSubject): void { this.sediment.release(fog); }
  private readonly texture = masonryTexture();
  private readonly stone = new THREE.MeshStandardMaterial({
    map: this.texture, bumpMap: this.texture, bumpScale: 0.014, roughness: 0.96,
  });
  private readonly coping = new THREE.MeshStandardMaterial({ color: 0x5f584d, roughness: 0.95 });
  private readonly walls = new Map<string, THREE.BoxGeometry>();

  private wallBox(width: number, depth: number, courses: number): THREE.BoxGeometry {
    const key = [width, depth, courses].join('/');
    let box = this.walls.get(key);
    if (box) return box;
    box = new THREE.BoxGeometry();
    const uv = box.getAttribute('uv'), normals = box.getAttribute('normal');
    for (let i = 0; i < uv.count; i++) {
      const side = normals.getX(i) !== 0 ? depth : width;
      uv.setXY(i, uv.getX(i) * side / 1.75, uv.getY(i) * courses / 4);
    }
    this.walls.set(key, box);
    return box;
  }

  place(e: EntityRenderState, root: THREE.Group, model: THREE.Group, marks: THREE.Group, terrain: TerrainRig, rule?: PlacementRule) {
    const width = e.footprintTilesX ?? 2, depth = e.footprintTilesY ?? 2;
    const { x, z } = root.position;
    const coastal = rule === 'coastal';
    const followsSlope = e.defId === 'farm' || e.defId === 'field_stakes';
    const base: BuildingBase = { x, z, halfX: width / 2, halfZ: depth / 2, blend: !coastal && !followsSlope,
      yardStyle: townYardStyle(e.defId), groundScorch: 0 };
    buildingBases.set(root, base);
    const height = fitBuildingFootprint(root, width, depth, followsSlope, terrain, coastal ? dockDeckLevel(model) : undefined);
    marks.quaternion.identity();
    marks.position.set(0, 0.034, 0);
    if (followsSlope) {
      conformFootprint(root, model, width, depth, terrain);
      return { group: model, base };
    }

    if (!height) {
      if (base.blend) this.measureFoot(model, base, root.position.y);
      return { group: model, base };
    }
    const capHeight = 0.045, wallHeight = height - capHeight;
    const box = this.wallBox(width, depth, Math.max(1, Math.round(wallHeight / 0.18)));
    const wall = new THREE.Mesh(box, this.stone);
    wall.scale.set(width, wallHeight, depth);
    wall.position.y = -capHeight - wallHeight / 2 - 0.010;
    const cap = new THREE.Mesh(box, this.coping);
    cap.scale.set(width + 0.03, capHeight, depth + 0.03);
    cap.position.y = -capHeight / 2 - 0.010;
    wall.castShadow = wall.receiveShadow = cap.castShadow = cap.receiveShadow = true;
    const assembly = new THREE.Group();
    assembly.add(model, wall, cap);
    root.add(assembly);
    base.halfX = cap.scale.x / 2;
    base.halfZ = cap.scale.z / 2;
    return { group: assembly, base };
  }

  dispose(): void {
    this.sediment.dispose();
    this.feet.clear();
    for (const resource of [this.stone, this.coping, this.texture, ...this.walls.values()]) resource.dispose();
    this.walls.clear();
  }
}
