import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { MapDocument, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';
import { BuildBlueprint } from './build-blueprint.js';
import { fitBuildingFootprint } from './building-footprint.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { createEvolutionModel } from './evolution-model.js';
import type { TerrainRig } from './terrain-builder.js';

export interface GateRig {
  pivots: THREE.Group[];
  stone: boolean;
  lift: number;
  geometry: THREE.BufferGeometry[];
}
const gateRigs = new WeakMap<THREE.Group, GateRig>();
const gatePaint = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92 });

// Measure in the clone's own axes, including nested glTF node transforms.
function localBox(node: THREE.Object3D, root: THREE.Group): THREE.Box3 {
  node.updateWorldMatrix(true, true);
  const inverse = root.matrixWorld.clone().invert();
  const box = new THREE.Box3(), relative = new THREE.Matrix4(), part = new THREE.Box3();
  node.traverse(mesh => {
    if (!(mesh instanceof THREE.Mesh)) return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    relative.multiplyMatrices(inverse, mesh.matrixWorld);
    box.union(part.copy(mesh.geometry.boundingBox!).applyMatrix4(relative));
  });
  return box;
}

export function gateRigFor(model: THREE.Group): GateRig | undefined { return gateRigs.get(model); }

/** Assemble a private clone on local X before registering fog, picking or construction materials. */
export function prepareGateModel(defId: string, model: THREE.Group, width = 1, depth = 1): GateRig | undefined {
  if (defId !== 'stone_gate' && defId !== 'palisade_gate') return;
  const existing = gateRigs.get(model);
  if (existing) return existing;
  const count = THREE.MathUtils.clamp(Math.round(Math.max(width, depth)), 1, 5);
  const span = count / Math.abs(model.scale.x);
  const stone = defId === 'stone_gate';
  const rig: GateRig = { stone, pivots: [], geometry: [], lift: .43 };
  const bay = new THREE.Group();
  for (const node of [...model.children]) bay.add(node);
  model.add(bay);
  const left = bay.getObjectByName('gate_pier_left'), right = bay.getObjectByName('gate_pier_right');
  const arch = bay.getObjectByName('gate_arch_span') ?? bay.getObjectByName('gate_span');
  const names = stone ? ['portcullis'] : ['gate_leaf_left', 'gate_leaf_right'];
  const doors = names.map(name => bay.getObjectByName(name));
  const authored = bay.getObjectByName(defId);
  for (let i = 0; i < names.length; i++) {
    const pivot = new THREE.Group(), door = doors[i];
    pivot.userData.gateMotion = stone ? 'lift' : i ? 'right' : 'left';
    if (!stone) {
      const edge = door && localBox(door, model);
      pivot.position.x = edge && !edge.isEmpty() ? (i ? edge.max.x : edge.min.x) : (i ? .324 : -.324);
      if (door && edge && !edge.isEmpty()) {
        const hinge = model.worldToLocal(door.getWorldPosition(new THREE.Vector3()));
        // Modular GLBs encode the pintle as the node origin. Older centred
        // leaves need their outer edge as the hinge instead.
        if (Math.abs(hinge.x - pivot.position.x) < (edge.max.x - edge.min.x) / 3) {
          pivot.position.copy(hinge);
        } else pivot.position.z = (edge.min.z + edge.max.z) / 2;
      }
    }
    bay.add(pivot);
    if (door) {
      if (stone) {
        const box = localBox(door, model);
        if (!box.isEmpty()) rig.lift = box.max.y - box.min.y + .02;
      }
      pivot.attach(door);
    }
    rig.pivots.push(pivot);
  }
  if (doors.every(door => !door)) {
    if (authored) {
      for (const mesh of authored.getObjectsByProperty('isMesh', true)) {
        if (mesh instanceof THREE.Mesh) partitionGate(mesh, rig);
      }
    } else if (!arch || !left || !right) {
      fallbackGate(bay, rig, bay.getObjectByName(stone ? 'stone_wall' : 'palisade_wall'));
    }
  }

  let copies = count, pitch = span / count, first = -(copies - 1) * pitch / 2;
  if (left && right && arch) {
    const lb = localBox(left, model), rb = localBox(right, model), ab = localBox(arch, model);
    if (!lb.isEmpty() && !rb.isEmpty() && ab.max.x > ab.min.x) {
      model.attach(left); model.attach(right);
      left.position.x += -span / 2 - lb.min.x;
      right.position.x += span / 2 - rb.max.x;
      left.updateMatrix(); right.updateMatrix();
      const start = -span / 2 + lb.max.x - lb.min.x, end = span / 2 - rb.max.x + rb.min.x;
      const archWidth = ab.max.x - ab.min.x;
      copies = Math.max(1, Math.floor((end - start + 1e-5) / archWidth));
      // Native arch stones keep their radius. Fit the remaining distance as bearing
      // courses between arches; the two end piers always retain their authored breadth.
      const jointWidth = Math.max(0, end - start - copies * archWidth) / (copies + 1);
      pitch = archWidth + jointWidth;
      first = start + jointWidth - ab.min.x;
      if (jointWidth > .001) {
        const mat = new THREE.MeshStandardMaterial({ color: stone ? 0x817868 : 0x614b36, roughness: .94 });
        const top = Math.min(.68, ab.max.y), thickness = ab.max.z - ab.min.z;
        const geo = new THREE.BoxGeometry(jointWidth, top, thickness);
        rig.geometry.push(geo);
        for (let i = 0; i <= copies; i++) {
          const support = new THREE.Mesh(geo, mat);
          support.name = 'Gate arch bearing';
          support.position.set(start + jointWidth / 2 + i * pitch, top / 2, (ab.min.z + ab.max.z) / 2);
          support.castShadow = support.receiveShadow = true;
          model.add(support);
        }
        geo.addEventListener('dispose', () => mat.dispose());
      } else if (end - start < archWidth) {
        first = (start + end - ab.min.x - ab.max.x) / 2;
      }
    }
  }
  bay.position.x = first;
  for (let i = 1; i < copies; i++) {
    const copy = bay.clone(true);
    copy.position.x = first + i * pitch;
    copy.traverse(node => { if (node instanceof THREE.Group && node.userData.gateMotion) rig.pivots.push(node); });
    model.add(copy);
  }
  gateRigs.set(model, rig);
  return rig;
}

export function poseGate(rig: GateRig, eased: number): void {
  for (const pivot of rig.pivots) {
    if (pivot.userData.gateMotion === 'lift') pivot.position.y = eased * rig.lift;
    else pivot.rotation.y = (pivot.userData.gateMotion === 'right' ? -1 : 1) * eased * 1.48;
  }
}

export function releaseGateModel(model: THREE.Group): void {
  gateRigs.get(model)?.geometry.forEach(geometry => geometry.dispose());
  gateRigs.delete(model);
}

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

/** Preview the same bays that will be placed, with a cell mask from the ordinary build rules. */
export class GatePlacementGhost {
  readonly group = new THREE.Group();
  private readonly pose = new THREE.Group();
  private readonly material = new THREE.MeshBasicMaterial({ transparent: true, opacity: .56, depthWrite: false });
  private readonly blueprint: BuildBlueprint;
  private readonly models = new Map<string, THREE.Group>();
  private snapshot?: RenderSnapshot;
  private active?: { id: string; x: number; z: number; w: number; d: number; valid: boolean; label: string };
  private readonly anchor = new THREE.Vector3();

  constructor(map: MapDocument, private readonly terrain: TerrainRig, private readonly assets: AssetManager, registry: ContentRegistry) {
    this.blueprint = new BuildBlueprint(map, terrain, registry);
    this.group.add(this.pose, this.blueprint.lines);
    this.group.visible = false;
  }
  sync(snapshot: RenderSnapshot): void {
    this.snapshot = snapshot;
    this.blueprint.snapshot(snapshot);
    if (this.group.visible) this.draw();
  }
  show(id: string, x: number, z: number, w: number, d: number, valid: boolean, label: string): void {
    this.active = { id, x, z, w, d, valid, label };
    this.group.visible = true;
    this.draw();
  }
  private draw(): void {
    const { id, x, z, w, d, valid } = this.active!;
    const player = this.snapshot?.players.find(p => p.playerId === this.snapshot?.viewerPlayerId);
    const span = Math.max(w, d);
    const key = [id, span, player?.archStyle, player?.age, this.assets.hasModel(id)].join('/');
    let model = this.models.get(key);
    if (!model) {
      model = createEvolutionModel(this.assets, { id: 0, defId: id, kind: 'building', ownerId: player?.playerId ?? 0,
        age: player?.age ?? 'dark', archStyle: player?.archStyle ?? 'generic', x: 0, y: 0, z: 0,
        facingMilliDeg: 0, hp: 1, maxHp: 1, action: 'idle',
        footprintTilesX: 1, footprintTilesY: 1 }, player?.colorIndex ?? 0).group;
      prepareGateModel(id, model, span, 1);
      model.traverse(part => {
        if (part instanceof THREE.Mesh) {
          part.material = this.material;
          part.castShadow = part.receiveShadow = false;
          part.renderOrder = 17;
        }
      });
      this.models.set(key, model);
    }
    if (this.pose.children[0] !== model) { this.pose.clear(); this.pose.add(model); }
    model.rotation.y = d > w ? Math.PI / 2 : 0;
    this.pose.position.set(x + w / 2, 0, z + d / 2);
    fitBuildingFootprint(this.pose, w, d, false, this.terrain);
    const clear = this.blueprint.draw(x, z, w, d, 'land', id, player?.playerId);
    this.material.color.setHex(clear && valid ? 0x68cda8 : 0xe66d59);
  }
  drawLabel(ctx: CanvasRenderingContext2D, rect: DOMRect, camera: IsometricCameraRig): void {
    if (!this.group.visible || !this.active?.label) return;
    this.anchor.copy(this.pose.position); this.anchor.y += 1.35;
    const point = camera.projectWorldToScreen(this.anchor, rect), scale = ctx.canvas.width / rect.width;
    ctx.save(); ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.font = '12px "Microsoft YaHei", sans-serif';
    const width = Math.ceil(ctx.measureText(this.active.label).width) + 14;
    const x = THREE.MathUtils.clamp(point.x - rect.left - width / 2, 0, rect.width - width);
    const y = THREE.MathUtils.clamp(point.y - rect.top - 22, 0, rect.height - 21);
    ctx.fillStyle = 'rgba(19,21,24,.86)'; ctx.fillRect(x, y, width, 21);
    ctx.fillStyle = '#e8dec6'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    ctx.fillText(this.active.label, x + 7, y + 10); ctx.restore();
  }
  dispose(): void {
    for (const model of this.models.values()) { releaseGateModel(model); this.assets.releaseFallbackGeometry(model); }
    this.models.clear(); this.group.removeFromParent(); this.blueprint.dispose(); this.material.dispose();
  }
}
