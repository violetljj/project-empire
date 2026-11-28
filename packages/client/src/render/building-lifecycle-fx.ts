import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { isModelMesh } from '../assets/model-nodes.js';
import type { PlacementRule } from './build-placement.js';
import { dockDeckLevel, fitBuildingFootprint } from './building-footprint.js';
import { FoundationSediment } from './foundation-sediment.js';
import { TessellateModifier } from 'three/examples/jsm/modifiers/TessellateModifier.js';
import type { EntityRenderState } from '@empire/contracts';
import type { FogSubject, SceneryFog } from './scenery-fog.js';
import type { AssetManager } from '../assets/asset-manager.js';
import type { EntitySurface } from './entity-death-fx.js';
import type { TerrainRig } from './terrain-builder.js';
import type { VfxSystem } from './vfx-system.js';

// Linear multipliers preserve the painted differences between masonry, timber and team cloth.
const CHAR = [
  new THREE.Color(1, 1, 1), new THREE.Color(0.80, 0.73, 0.63),
  new THREE.Color(0.49, 0.40, 0.32), new THREE.Color(0.30, 0.23, 0.19),
] as const;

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
      const shade = 91 + face * (36 + ((stone * 71 + row * 19) % 29)) + grain * 7;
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
    const geometry = fieldTemplate(mesh.geometry).clone();
    const pos = geometry.getAttribute('position'), normal = geometry.getAttribute('normal');
    const offsets = new THREE.Float32BufferAttribute(new Float32Array(pos.count * 3), 3);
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
    geometry.morphTargetsRelative = true;
    geometry.morphAttributes.position = [offsets];
    mesh.geometry = geometry;
    mesh.updateMorphTargets();
    mesh.morphTargetInfluences![0] = 1;
    owned.push(geometry);
  });
  fittedFields.set(model, owned);
}

/** Shared per battlefield. Cache UVs by footprint and course count, never by world position. */
export interface BuildingBase { x: number; z: number; halfX: number; halfZ: number; blend: boolean; platformY?: number }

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
  private readonly coping = new THREE.MeshStandardMaterial({ color: 0xb3a48a, roughness: 0.89 });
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
    const base: BuildingBase = { x, z, halfX: width / 2, halfZ: depth / 2, blend: !coastal && !followsSlope };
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
    const capHeight = 0.065, wallHeight = height - capHeight;
    const box = this.wallBox(width, depth, Math.max(1, Math.round(wallHeight / 0.18)));
    const wall = new THREE.Mesh(box, this.stone);
    wall.scale.set(width + 0.065, wallHeight, depth + 0.065);
    wall.position.y = -capHeight - wallHeight / 2 - 0.010;
    const cap = new THREE.Mesh(box, this.coping);
    cap.scale.set(width + 0.10, capHeight, depth + 0.10);
    cap.position.y = -capHeight / 2 - 0.010;
    wall.castShadow = wall.receiveShadow = cap.castShadow = cap.receiveShadow = true;
    const assembly = new THREE.Group();
    assembly.add(model, wall, cap);
    root.add(assembly);
    base.halfX += .05;
    base.halfZ += .05;
    return { group: assembly, base };
  }

  dispose(): void {
    this.sediment.dispose();
    this.feet.clear();
    for (const resource of [this.stone, this.coping, this.texture, ...this.walls.values()]) resource.dispose();
    this.walls.clear();
  }
}

export function drawCaptureProgress(ctx: CanvasRenderingContext2D, sx: number, y: number, progress: number): void {
  const bar = 72, left = sx - bar / 2;
  ctx.fillStyle = 'rgba(42, 35, 24, .93)';
  ctx.fillRect(left, y - 6, bar, 19);
  ctx.strokeStyle = '#bb9b62';
  ctx.lineWidth = 1;
  ctx.strokeRect(left + 0.5, y - 5.5, bar - 1, 18);
  ctx.font = 'bold 11px "Microsoft YaHei", sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#ffe2a3';
  ctx.fillText(`占领中 ${Math.min(99, Math.round(progress * 100))}%`, sx, y + 1);
  ctx.fillStyle = '#e5b95f';
  ctx.fillRect(left + 3, y + 9, (bar - 6) * progress, 2);
}

export function drawGoldBadge(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, showBar: boolean, label: string): void {
  ctx.font = 'bold 11px Georgia, "Microsoft YaHei", serif';
  const width = Math.ceil(ctx.measureText(label).width) + 9;
  const left = showBar ? x + w + 4 : x + (w - width) / 2;
  ctx.fillStyle = 'rgba(53,42,25,.94)';
  ctx.fillRect(left, y - 4, width, 14);
  ctx.strokeStyle = '#ab8c52';
  ctx.lineWidth = 1;
  ctx.strokeRect(left + 0.5, y - 3.5, width - 1, 13);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#f7d88c';
  ctx.fillText(label, left + width / 2, y + 3);
}

interface GateRig {
  pivots: THREE.Group[];
  stone: boolean;
  lift: number;
  geometry: THREE.BufferGeometry[];
}
const gateRigs = new WeakMap<THREE.Group, GateRig>();
const gatePaint = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.82 });

// Wave 2 bakes all the joinery into PBR primitives. Weld coincident face corners just
// for component identification, so an arch or buttress crossing the door volume stays intact.
function partitionGate(mesh: THREE.Mesh, rig: GateRig): void {
  const source = mesh.geometry;
  const pos = source.getAttribute('position');
  const count = source.index?.count ?? pos.count;
  const vertex = (i: number) => source.index?.getX(i) ?? i;
  const parent = new Int32Array(pos.count);
  const corners = new Map<string, number>();
  for (let i = 0; i < pos.count; i++) {
    const key = [pos.getX(i), pos.getY(i), pos.getZ(i)].map(v => Math.round(v * 1e5)).join(',');
    parent[i] = corners.get(key) ?? i;
    corners.set(key, parent[i]!);
  }
  function component(i: number): number {
    while (parent[i] !== i) {
      parent[i] = parent[parent[i]!]!;
      i = parent[i]!;
    }
    return i;
  }
  for (let i = 0; i < count; i += 3) {
    const a = component(vertex(i));
    parent[component(vertex(i + 1))] = a;
    parent[component(vertex(i + 2))] = a;
  }
  const fixed = new Set<number>();
  for (let i = 0; i < pos.count; i++) {
    const x = Math.abs(pos.getX(i)), y = pos.getY(i), z = pos.getZ(i);
    // Door envelopes in the authored, Y-up GLB, including straps, teeth and handles.
    const inside = rig.stone
      ? x <= 0.256 && y >= 0.16 && y <= 0.62 && z >= 0.037 && z <= 0.093
      : x <= 0.345 && y >= 0.05 && y <= 0.765 && Math.abs(z) <= 0.094;
    if (!inside) fixed.add(component(i));
  }
  const parts: number[][] = [[], [], []]; // Frame, left leaf (or grille), right leaf.
  for (let i = 0; i < count; i += 3) {
    const a = vertex(i);
    const part = fixed.has(component(a)) ? 0 : rig.stone || pos.getX(a) < 0 ? 1 : 2;
    parts[part]!.push(a, vertex(i + 1), vertex(i + 2));
  }
  if (parts[0]!.length === count) return;
  for (let part = 0; part < parts.length; part++) {
    const indices = parts[part]!;
    if (!indices.length) continue;
    const geometry = source.clone();
    geometry.setIndex(indices);
    rig.geometry.push(geometry);
    if (!part) { mesh.geometry = geometry; continue; }
    const leaf = mesh.clone(false);
    leaf.geometry = geometry;
    mesh.parent!.add(leaf);
    rig.pivots[part - 1]!.attach(leaf);
  }
  if (!parts[0]!.length) mesh.removeFromParent();
}

// Keep the painted wall GLB as two jambs while loading the old wall-alias manifest.
// An absent GLB gets a timber or masonry frame around the same working doors.
function fallbackGate(model: THREE.Group, rig: GateRig, wall: THREE.Object3D | undefined): void {
  if (wall) {
    const post = wall.clone(true);
    for (const side of [-1, 1]) {
      const jamb = side < 0 ? wall : post;
      jamb.scale.x *= 0.235;
      jamb.position.x = side * 0.385;
      model.add(jamb);
    }
  } else {
    for (const child of [...model.children]) if (!rig.pivots.includes(child as THREE.Group)) child.removeFromParent();
  }
  type Block = [number, number, number, number, number, number, number];
  function blocks(group: THREE.Group, parts: Block[]) {
    const boxes = parts.map(([x,y,z,w,h,d,tint]) => {
      const box = new THREE.BoxGeometry(w,h,d).translate(x,y,z);
      const color = new THREE.Color(tint);
      const values = new Float32Array(box.getAttribute('position').count * 3);
      for (let i = 0; i < values.length; i += 3) color.toArray(values, i);
      return box.setAttribute('color', new THREE.BufferAttribute(values, 3));
    });
    const geometry = mergeGeometries(boxes)!;
    boxes.forEach(box => box.dispose());
    rig.geometry.push(geometry);
    const mesh = new THREE.Mesh(geometry, gatePaint);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
  }
  const color = rig.stone ? 0xa19075 : 0x795332;
  const frame: Block[] = [[0,0.86,0,0.96,rig.stone ? 0.24 : 0.13,0.27,color]];
  if (!wall) for (const x of [-0.39,0.39]) frame.push([x,0.49,0,0.16,0.98,0.29,color]);
  blocks(model, frame);
  if (rig.stone) {
    const bars: Block[] = [];
    for (let i = -3; i <= 3; i++) bars.push([i*0.084,0.375,0,0.033,0.58,0.045,0x4b4540]);
    for (const y of [0.27,0.50]) bars.push([0,y,0.017,0.60,0.039,0.045,0x686057]);
    blocks(rig.pivots[0]!, bars);
    rig.lift = 0.58;
  } else {
    rig.pivots.forEach((pivot, i) => {
      const side = i ? -1 : 1;
      const boards: Block[] = [];
      for (let j = 0; j < 4; j++) boards.push([side*(j+0.5)*0.080,0.42,0,0.077,0.69,0.070,j%2 ? 0x997247 : 0x805734]);
      for (const y of [0.25,0.59]) boards.push([side*0.16,y,0.042,0.30,0.034,0.018,0x494440]);
      blocks(pivot, boards);
    });
  }
}

/** Build pivots before bounds, picking, fog material variants and construction clipping are registered. */
export function prepareGateModel(defId: string, model: THREE.Group): void {
  if (defId !== 'stone_gate' && defId !== 'palisade_gate') return;
  const stone = defId === 'stone_gate';
  const leaves = stone ? ['portcullis'] : ['gate_leaf_left', 'gate_leaf_right'];
  const named = leaves.map(name => model.getObjectByName(name));
  const pivots = leaves.map(() => new THREE.Group());
  const rig = { stone, pivots, lift: 0.43, geometry: [] as THREE.BufferGeometry[] };
  const authored = model.getObjectByName(defId);
  pivots.forEach((pivot, i) => { pivot.position.x = stone ? 0 : i ? 0.324 : -0.324; model.add(pivot); });
  if (named.every(node => node !== undefined)) {
    pivots.forEach((pivot, i) => pivot.attach(named[i]!));
  } else if (authored) {
    const meshes = authored.getObjectsByProperty('isMesh', true);
    for (const mesh of meshes) if (mesh instanceof THREE.Mesh) partitionGate(mesh, rig);
  } else {
    fallbackGate(model, rig, model.getObjectByName(stone ? 'stone_wall' : 'palisade_wall'));
  }
  gateRigs.set(model, rig);
}

// Feather both edges in geometry. The pulse needs no texture, light or extra post pass.
function groundHalo(inner: number, color: number) {
  const geometry = new THREE.RingGeometry(inner, 1, 56, 2);
  const opacity: number[] = [];
  const pos = geometry.getAttribute('position');
  for (let i = 0; i < pos.count; i++) {
    const r = Math.hypot(pos.getX(i), pos.getY(i));
    opacity.push(1, 1, 1, Math.abs(r - (1 + inner) / 2) < 0.001 ? 1 : 0);
  }
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(opacity, 4));
  geometry.rotateX(-Math.PI / 2);
  const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({
    color, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    polygonOffset: true, polygonOffsetFactor: -5, polygonOffsetUnits: -5,
  }));
  mesh.position.y = .068;
  mesh.renderOrder = 5;
  return mesh;
}

function bronzeLock() {
  const shape = new THREE.Shape();
  shape.moveTo(-0.14,0); shape.lineTo(0.14,0); shape.lineTo(0.14,0.16); shape.lineTo(0.10,0.16);
  shape.lineTo(0.10,0.22); shape.absarc(0,0.22,0.10,0,Math.PI,false); shape.lineTo(-0.10,0.16);
  shape.lineTo(-0.14,0.16); shape.closePath();
  const hole = new THREE.Path();
  hole.moveTo(-0.055,0.16); hole.lineTo(-0.055,0.22); hole.absarc(0,0.22,0.055,Math.PI,0,true);
  hole.lineTo(0.055,0.16); hole.closePath(); shape.holes.push(hole);
  const mesh = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, {
    depth: 0.045, bevelEnabled: true, bevelSegments: 1, bevelSize: 0.008, bevelThickness: 0.01,
  }), new THREE.MeshStandardMaterial({ color: 0xa07b4d, metalness: 0.63, roughness: 0.44 }));
  mesh.rotation.y = Math.PI / 4;
  return mesh;
}

function constructionSite(assets: AssetManager, width: number, depth: number, height: number) {
  const group = new THREE.Group();
  const parts: THREE.BufferGeometry[] = [];
  const paint = new THREE.Color();
  function painted(geometry: THREE.BufferGeometry, tint: number) {
    const pos = geometry.getAttribute('position'), colors = new Float32Array(pos.count * 3);
    paint.setHex(tint);
    for (let i = 0; i < pos.count; i++) paint.toArray(colors, i * 3);
    parts.push(geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3)));
  }

  // Feather disturbed soil into the grass, with a low mound and broken corners.
  const soil = new THREE.PlaneGeometry(width, depth, 12, 12).rotateX(-Math.PI / 2);
  painted(soil, 0x806b4f);
  const pos = soil.getAttribute('position'), colors = soil.getAttribute('color');
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i), u = Math.abs(2 * x / width), v = Math.abs(2 * z / depth);
    const grain = ((Math.imul(i + 11, 683) ^ Math.imul(i * i, 73)) & 63) / 63;
    const edge = THREE.MathUtils.smoothstep(Math.max(u, v), .67, 1);
    const taper = 1 - .19 * Math.max(0, u + v - 1.48) - .035 * edge * grain;
    pos.setXYZ(i, x * taper, .066 - .09 * edge + .017 * grain, z * taper);
    paint.setHex(0x81694c).multiplyScalar(.79 + grain * .25 + edge * .07);
    colors.setXYZ(i, paint.r, paint.g, paint.b);
  }
  soil.computeVertexNormals();

  const railHeight = THREE.MathUtils.clamp(height * 0.64, 0.48, 2.4);
  function plank(x: number, y: number, z: number, w: number, h: number, d: number, tint: number, tilt = 0) {
    painted(new THREE.BoxGeometry(w, h, d).rotateZ(tilt).translate(x, y, z), tint);
  }
  const frame = assets.createPropVisual('prop_scaffold_frame');
  if (frame) {
    // The authored gantry includes lashed knee braces, staggers in its walkway and a hoist.
    frame.scale.set(width / 1.8, railHeight / 1.6, depth / 1.8);
    group.add(frame);
  } else {
    const span = width * .83, rise = railHeight * .58;
    for (const sign of [-1, 1]) {
      const z = sign * depth * .44;
      plank(0, railHeight * .71, z, width * .93, .07, .12, 0x8a663f);
      plank(0, railHeight * .39, z, Math.hypot(span, rise), .055, .06, 0x765236, sign * Math.atan2(rise, span));
      for (const side of [-1, 1]) plank(side * span / 2, railHeight / 2, z, .075, railHeight, .08, 0x725238);
      for (let lane = 0; lane < 2; lane++)
        plank(sign * (width * .44 - lane * .084), railHeight * .67, 0, .079, .047, depth * .94, lane ? 0x806343 : 0x977b58);
    }
  }
  // A mason's landing and a staggered stack of rough-cut blocks sit beside the hoist.
  const unit = Math.min(1, width / 2, depth / 2), corner = width * .28;
  for (let i = 0; i < 3; i++)
    plank(corner, .085 + i * .003, depth * .42 - i * .09 * unit, .65 * unit, .048, .084 * unit,
      i === 1 ? 0x8b6949 : 0xa28459);
  for (let i = 0; i < 6; i++) {
    const upper = i >= 4;
    const rock = new THREE.CylinderGeometry(1, 1, 1, 8, 2, false, Math.PI / 8);
    const vertices = rock.getAttribute('position');
    for (let j = 0; j < vertices.count; j++) {
      const x = vertices.getX(j), y = vertices.getY(j), z = vertices.getZ(j);
      // Wider middle course chips the arrises; the bedding planes are nearly level.
      const bevel = 1 - Math.abs(y) * .18;
      vertices.setXYZ(j, THREE.MathUtils.clamp(x, -.78, .78) * bevel, y + .055 * x - .03 * z,
        THREE.MathUtils.clamp(z, -.8, .8) * bevel);
    }
    rock.scale(.14 * unit, .083 * unit, .097 * unit).rotateY((i % 3 - 1) * .12)
      .translate(corner + ((i % 2) - .5) * .209 * unit, .106 + (upper ? .119 : .04) * unit,
        depth * .419 - ((upper ? .5 : Math.floor(i / 2)) * .152 + .037) * unit);
    painted(rock, [0x867d70, 0x9a8b76, 0x80776a][i % 3]!);
  }
  const geometry = mergeGeometries(parts)!;
  for (const part of parts) part.dispose();
  const material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .96, flatShading: true });
  const yard = new THREE.Mesh(geometry, material);
  yard.castShadow = yard.receiveShadow = true;
  group.add(yard);
  return {
    group,
    dispose() {
      group.removeFromParent();
      geometry.dispose();
      material.dispose();
    },
  };
}

export class BuildingLifecycleFx {
  private site?: ReturnType<typeof constructionSite>;
  private clip?: THREE.Plane;
  private progress = 1;
  private damage = 0;
  private clock = 0;
  private nextPuff: number;
  private readonly phase: number;
  private readonly chimney: THREE.Object3D | undefined;
  private readonly emitter = new THREE.Vector3();
  private readonly width: number;
  private readonly depth: number;
  private readonly stakes: boolean;
  private readonly hearth?: string;
  private readonly gate?: GateRig;
  private gateTarget = 0;
  private gateTravel = 0;
  private lock?: ReturnType<typeof bronzeLock>;
  private halo?: ReturnType<typeof groundHalo>;
  private bell = false;
  private collapseTilt = 0;
  private impact = false;

  constructor(e: EntityRenderState, private readonly root: THREE.Group, private readonly model: THREE.Group,
    private readonly modelHeight: number, private readonly assets: AssetManager,
    private readonly vfx: VfxSystem, private readonly surface: EntitySurface & { setConstructionProgress?(p: number): void }) {
    this.width = e.footprintTilesX ?? 2;
    this.depth = e.footprintTilesY ?? 2;
    this.stakes = e.defId === 'field_stakes';
    this.phase = (e.id * 0.61803398875) % 1;
    this.nextPuff = 1.2 + 4 * this.phase;
    this.hearth = ['blacksmith', 'town_center', 'house'].includes(e.defId) ? e.defId : undefined;
    this.chimney = model.getObjectByName('SOCKET_FIRE_01');
    this.gate = gateRigs.get(model);
  }

  sync(e: EntityRenderState, visible: boolean, viewerPlayerId = 0): boolean {
    const progress = e.constructionProgress ?? 1;
    let changed = this.progress !== progress;
    if (changed) this.surface.setConstructionProgress?.(progress);
    if (progress < 1) {
      if (!this.clip) {
        if (!this.stakes) {
          this.site = constructionSite(this.assets, this.width, this.depth, this.modelHeight);
          this.root.add(this.site.group);
        }
        this.clip = new THREE.Plane(new THREE.Vector3(0, -1, 0));
        this.surface.setClipPlane(this.clip);
      }
      if (this.site) this.site.group.visible = visible;
      this.clip.constant = this.root.position.y + 0.085 + progress * this.modelHeight;
    } else if (this.clip) {
      this.site?.dispose();
      this.site = undefined;
      this.clip = undefined;
      this.surface.setClipPlane(null);
      // The local player's completion event already supplies its gold dust and sound.
      if (visible && e.ownerId !== viewerPlayerId) {
        const { x, y, z } = this.root.position;
        this.vfx.spawnBuildingComplete(x, y, z);
      }
    }
    this.progress = progress;

    const active = visible && progress >= 1;
    if (this.gate) {
      // Remember the last observed pose behind explored fog.
      if (visible) this.gateTarget = progress >= 1 && e.gateOpen && !e.gateLocked ? 1 : 0;
      if (active && e.gateLocked && !this.lock) {
        this.lock = bronzeLock();
        this.lock.position.y = this.modelHeight + 0.045;
        this.root.add(this.lock);
        changed = true;
      }
      if (this.lock) this.lock.visible = active && !!e.gateLocked;
    }
    this.bell = active && e.defId === 'town_center' && !!e.townBellActive;
    if (!this.halo && active && (this.gateTarget || this.bell)) {
      this.halo = groundHalo(this.gate ? 0.48 : 0.89, this.gate ? 0xe5be77 : 0xff9c54);
      if (this.gate) this.halo.scale.set(0.30, 1, 0.47);
      this.root.add(this.halo);
      changed = true;
    }
    if (this.halo) this.halo.visible = active && (this.bell || !!this.gate && this.gateTravel > 0.03);

    const ratio = progress < 1 ? 1 : e.hp / Math.max(1, e.maxHp);
    const stage = ratio >= 0.75 ? 0 : ratio >= 0.5 ? 1 : ratio >= 0.25 ? 2 : 3;
    if (stage === this.damage) return changed;
    this.damage = stage;
    this.surface.setTint(CHAR[stage]);
    if (stage < 3 && this.model.rotation.z !== 0) {
      this.model.rotation.z = 0;
      changed = true;
    }
    this.nextPuff = stage ? this.phase * 0.24 : 2 + 4 * this.phase;
    return changed;
  }

  frame(dt: number, visible: boolean): boolean {
    if (!visible || this.progress < 1) return false;
    this.clock += dt;
    let changed = false;
    if (this.gate && this.gateTravel !== this.gateTarget) {
      const p = THREE.MathUtils.damp(this.gateTravel, this.gateTarget, 6.2, dt);
      this.gateTravel = Math.abs(p - this.gateTarget) < 0.002 ? this.gateTarget : p;
      const eased = THREE.MathUtils.smoothstep(this.gateTravel, 0, 1);
      if (this.gate.stone) this.gate.pivots[0]!.position.y = eased * this.gate.lift;
      else for (let i = 0; i < this.gate.pivots.length; i++) {
        this.gate.pivots[i]!.rotation.y = (i ? -1 : 1) * eased * 1.48;
      }
      changed = true;
    }
    if (this.halo && this.gate) {
      this.halo.visible = this.gateTravel > 0.03;
      this.halo.material.opacity = this.gateTravel * 0.44;
    } else if (this.halo && this.bell) {
      const cycle = (this.clock * 0.76) % 1;
      const radius = (0.53 + cycle * 0.19) * Math.max(this.width, this.depth);
      this.halo.scale.set(radius, 1, radius);
      this.halo.material.opacity = 0.67 * Math.sin(Math.PI * cycle);
      this.halo.material.color.setRGB(1, 0.41 - cycle * 0.25, 0.075);
      changed = true;
    }
    if (!this.damage && !this.hearth) return changed;
    if (this.damage === 3) {
      this.model.rotation.z = (0.042 + 0.008 * Math.sin(this.clock * 3 + this.phase)) * (this.phase < 0.5 ? -1 : 1);
      changed = true;
    }
    this.nextPuff -= dt;
    if (this.nextPuff > 0) return changed;

    const { x, y, z } = this.root.position;
    if (!this.damage) {
      if (this.chimney) {
        this.chimney.getWorldPosition(this.emitter);
        // The smithy's fire socket is in the firebox below the roof outlet.
        if (this.hearth === 'blacksmith') this.emitter.y = y + this.modelHeight * 0.98;
      } else {
        this.emitter.set(x + 0.15 * this.width, y + 0.90 * this.modelHeight, z - 0.19 * this.depth);
      }
      this.vfx.spawnSmokePuff(this.emitter.x, this.emitter.y, this.emitter.z, 'hearth');
      this.nextPuff = 4.5 + Math.random() * 2.7;
      return changed;
    }

    const fx = x + Math.sin(this.clock * 3) * this.width * 0.19;
    const fz = z + Math.cos(this.clock * 2 + this.phase) * this.depth * 0.19;
    const fy = y + this.modelHeight * (0.66 + Math.random() * 0.12);
    this.vfx.spawnSmokePuff(fx, fy, fz, this.damage === 1 ? 'ash' : 'soot');
    if (this.damage >= 2) this.vfx.spawnSmokePuff(fx, fy - 0.08, fz, 'flame');
    this.nextPuff = this.damage === 1 ? 1.45 : this.damage === 2 ? 0.36 : 0.15;
    return changed;
  }

  startCollapse(): void {
    if (this.lock) this.lock.visible = false;
    if (this.halo) this.halo.visible = false;
    this.collapseTilt = this.model.rotation.z;
    if (this.root.visible) this.throwDebris(0.5);
  }

  collapse(t: number): void {
    const drop = t * t * (this.modelHeight + 0.22);
    const lean = (this.phase < 0.5 ? -1 : 1) * 0.16 * t;
    this.model.position.y = -drop;
    this.model.rotation.z = this.collapseTilt + lean;
    if (this.site) {
      this.site.group.position.y = -drop;
      this.site.group.rotation.z = lean;
    }
    if (this.clip) {
      this.clip.constant = this.root.position.y + 0.085 + this.progress * this.modelHeight - drop;
    }
    if (!this.impact && t >= 0.58) {
      this.impact = true;
      if (this.root.visible) this.throwDebris(1);
    }
  }

  private throwDebris(strength: number): void {
    const { x, y, z } = this.root.position;
    this.vfx.spawnBurst(x, y + 0.12, z, 0x795637, Math.round(9 * strength), 2.6, 0.82);
    this.vfx.spawnBurst(x, y, z, 0x9b8e75, Math.round(12 * strength), 2.2, 0.65);
    for (let i = 0; i < 8 * strength; i++) {
      const a = i * Math.PI / (4 * strength) + this.phase;
      this.vfx.spawnSmokePuff(x + Math.sin(a) * this.width * 0.39, y + 0.12, z + Math.cos(a) * this.depth * 0.39, 'dust');
    }
  }

  dispose(): void {
    this.site?.dispose();
    if (this.clip) this.surface.setClipPlane(null);
    for (const mesh of [this.lock, this.halo]) {
      mesh?.removeFromParent();
      mesh?.geometry.dispose();
      mesh?.material.dispose();
    }
    this.gate?.geometry.forEach(geometry => geometry.dispose());
    fittedFields.get(this.model)?.forEach(geometry => geometry.dispose());
    fittedFields.delete(this.model);
  }
}
