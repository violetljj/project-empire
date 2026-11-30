import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import type { PlacementRule } from './build-placement.js';
import { dockDeckLevel, fitBuildingFootprint } from './building-footprint.js';
import { FoundationGroundBatch } from './scenery-grounding.js';
import { FoundationSediment } from './foundation-sediment.js';
import { TessellateModifier } from 'three/examples/jsm/modifiers/TessellateModifier.js';
import type { EntityRenderState } from '@empire/contracts';
import type { FogSubject, SceneryFog } from './scenery-fog.js';
import type { TerrainRig } from './terrain-builder.js';
import { townYardStyle, type TownYardStyle } from './ground-wear.js';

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

/** World-space contact bounds, also consumed by the shared ground-wear decal. */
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
    const result = lower.concat(upper.slice(1,-1).reverse());
    this.outlines.set(lo,result);
    return result;
  }
}

const villagePads = new Set(['house', 'market', 'mill', 'barracks', 'blacksmith']);

// Bound the fill mesh even for round monuments with hundreds of contact columns.
// Preserve the extremities, then sample long straight runs against the terrain.
function skirtOutline(outline: THREE.Vector3[], transform: THREE.Matrix4): THREE.Vector3[] {
  let ring = outline;
  if (ring.length > 16) {
    const corners = new Set<THREE.Vector3>();
    for (let step = 0; step < 16; step++) {
      const angle = step * Math.PI / 8, dx = Math.cos(angle), dz = Math.sin(angle);
      let farthest = outline[0]!;
      for (const p of outline)
        if (p.x*dx + p.z*dz > farthest.x*dx + farthest.z*dz) farthest = p;
      corners.add(farthest);
    }
    ring = outline.filter(p => corners.has(p));
  }
  return ring.map(p => p.clone().applyMatrix4(transform));
}

function slopeToes(outline: THREE.Vector3[], base: BuildingBase, floor: number, terrain: TerrainRig): THREE.Matrix4[] {
  // Clip the sharp plan corners before flaring the base. A diagonal spur at a
  // curtain-wall turn used to project almost another tile into the hillside.
  const rim = outline.flatMap((p,i) => {
    const prev = outline[(i+outline.length-1)%outline.length]!, next = outline[(i+1)%outline.length]!;
    const incoming = new THREE.Vector3(p.x-prev.x,0,p.z-prev.z);
    const outgoing = new THREE.Vector3(next.x-p.x,0,next.z-p.z);
    const cut = Math.min(.095,incoming.length()*.20,outgoing.length()*.20);
    if (incoming.normalize().dot(outgoing.normalize()) > .75) return [p];
    return [p.clone().addScaledVector(incoming,-cut),p.clone().addScaledVector(outgoing,cut)];
  });
  const lip: THREE.Vector3[] = [], shoulder: THREE.Vector3[] = [], foot: THREE.Vector3[] = [];
  const depth: number[] = [];
  for (let i = 0; i < rim.length; i++) {
    const a = rim[i]!, b = rim[(i+1) % rim.length]!;
    const steps = Math.max(1, Math.ceil(Math.hypot(b.x-a.x, b.z-a.z) / .58));
    for (let j = 0; j < steps; j++) {
      const x = THREE.MathUtils.lerp(a.x,b.x,j/steps), z = THREE.MathUtils.lerp(a.z,b.z,j/steps);
      const clearance = floor - terrain.getHeightAtWorld(x,z);
      const dx = x-base.x, dz = z-base.z, radial = Math.max(.01, Math.hypot(dx,dz));
      const outward = THREE.MathUtils.clamp(clearance * .64, 0, .29) / radial;
      const toeX = x + dx*outward, toeZ = z + dz*outward;
      const top = new THREE.Vector3(x - .016*dx/radial, floor+.012, z - .016*dz/radial);
      const bottom = new THREE.Vector3(toeX, Math.min(floor, terrain.getHeightAtWorld(toeX,toeZ))-.024, toeZ);
      lip.push(top); foot.push(bottom); depth.push(clearance);
      // Keep the upper courses plumb. Below the shoulder a short apron batters
      // back into the hillside; buried ends converge onto the same seam.
      const knee = top.clone().lerp(bottom,.22);
      knee.y = THREE.MathUtils.lerp(top.y,bottom.y,.62);
      shoulder.push(knee);
    }
  }
  const triangles: THREE.Matrix4[] = [];
  const ab = new THREE.Vector3(), ac = new THREE.Vector3(), normal = new THREE.Vector3();
  function face(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3): void {
    ab.subVectors(b,a); ac.subVectors(c,a);
    normal.crossVectors(ac,ab);
    if (normal.lengthSq() > 1e-12)
      triangles.push(new THREE.Matrix4().makeBasis(ab,normal.normalize(),ac).setPosition(a));
  }
  for (let i = 0; i < lip.length; i++) {
    const j = (i+1) % lip.length;
    if (Math.max(depth[i]!,depth[j]!) <= .045) continue;
    // On low banks the knee collapses to the toe, including the shared edge
    // of a low face next to a tall one. This avoids cracks and extra triangles.
    const a = depth[i]! > .43 ? shoulder[i]! : foot[i]!;
    const b = depth[j]! > .43 ? shoulder[j]! : foot[j]!;
    face(lip[i]!,lip[j]!,b); face(lip[i]!,b,a);
    if (b !== foot[j]) face(a,b,foot[j]!);
    if (a !== foot[i]) face(a,foot[j]!,foot[i]!);
  }
  return triangles;
}

export class BuildingFoundations {
  private readonly ground = new FoundationGroundBatch();
  private readonly sediment = new FoundationSediment();
  private readonly feet = new Map<string, FootProfile>();
  private readonly footPoint = new THREE.Vector3();
  private readonly footBounds = new THREE.Box3();

  prewarm(fog: SceneryFog, terrain: TerrainRig, compile: (model: THREE.Object3D, clipped: boolean) => void): void {
    this.sediment.prewarm(fog, terrain, compile);
    this.ground.prewarm(fog, this.sediment.groundBed(terrain), compile);
  }

  private measureFoot(model: THREE.Group, base: BuildingBase, floor: number): THREE.Vector3[] {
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
    const outline = profile.outline(cut);
    for (const p of outline)
      foot.expandByPoint(this.footPoint.copy(p).applyMatrix4(matrix));
    if (foot.max.x-foot.min.x < .1 || foot.max.z-foot.min.z < .1) return [];
    base.x = (foot.min.x+foot.max.x)/2; base.z = (foot.min.z+foot.max.z)/2;
    base.halfX = (foot.max.x-foot.min.x)/2; base.halfZ = (foot.max.z-foot.min.z)/2;
    return outline;
  }

  blend(fog: FogSubject, base: BuildingBase, floor: number, terrain: TerrainRig): void {
    if (base.blend) this.sediment.apply(fog, floor, terrain);
  }

  release(fog: FogSubject): void {
    if (fog.root.parent) this.ground.remove(fog.root.parent);
    this.sediment.release(fog);
  }

  place(e: EntityRenderState, root: THREE.Group, model: THREE.Group, marks: THREE.Group, terrain: TerrainRig, rule?: PlacementRule) {
    const width = e.footprintTilesX ?? 2, depth = e.footprintTilesY ?? 2;
    const { x, z } = root.position;
    const coastal = rule === 'coastal';
    const field = e.defId === 'farm' || e.defId === 'field_stakes';
    const wall = e.defId.endsWith('_wall'), gate = e.defId.endsWith('_gate');
    const yaw = width === depth ? e.facingMilliDeg : THREE.MathUtils.radToDeg(model.rotation.y)*1000;
    const base: BuildingBase = { x, z, halfX: width/2, halfZ: depth/2, blend: !coastal && !field,
      yardStyle: townYardStyle(e.defId, yaw), groundScorch: 0 };
    buildingBases.set(root, base);
    marks.quaternion.identity();
    marks.position.set(0,.034,0);
    if (field || coastal) {
      fitBuildingFootprint(root, width, depth, field, terrain, coastal ? dockDeckLevel(model) : undefined);
      if (field) conformFootprint(root,model,width,depth,terrain);
      return { group: model, base };
    }

    // Quarter-turn actors settle to their commanded heading in LivingMotion.sync.
    // Measure them in that pose while preserving oblique authored transforms and gate assembly.
    if (!gate && (width === depth || wall) && Math.abs(Math.sin(2*model.rotation.y)) < 1e-6)
      model.rotation.y = THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
    const outline = this.measureFoot(model,base,root.position.y);
    let low = Infinity, high = -Infinity;
    const sample = (px: number, pz: number) => {
      const h = terrain.getHeightAtWorld(px,pz);
      low = Math.min(low,h); high = Math.max(high,h);
    };
    const left = base.x-base.halfX, right = base.x+base.halfX;
    const back = base.z-base.halfZ, front = base.z+base.halfZ;
    // Include interior ridges even on a 7x7 monument and narrow runs between grid vertices.
    for (const px of [left,base.x,right]) for (const pz of [back,base.z,front]) sample(px,pz);
    for (let iz = Math.ceil(back); iz < front; iz++)
      for (let ix = Math.ceil(left); ix < right; ix++) sample(ix,iz);
    const pad = villagePads.has(e.defId), relief = high-low;
    const embed = pad ? .085 : .03;
    const cut = Math.min(wall || gate ? .14 : .38,relief*.72);
    root.position.y = high - embed - cut;
    marks.position.y += embed + cut - .03;

    let skirt: THREE.Matrix4[] = [];
    if (!gate && root.position.y-low > .045) {
      const ring = outline.length >= 3 ? skirtOutline(outline,model.matrixWorld) :
        [new THREE.Vector3(left,0,back), new THREE.Vector3(right,0,back),
         new THREE.Vector3(right,0,front), new THREE.Vector3(left,0,front)];
      skirt = slopeToes(ring,base,root.position.y,terrain);
    }
    if (pad || wall || skirt.length) this.ground.add(root, base, terrain, wall, skirt, pad || wall);
    return { group: model, base };
  }

  dispose(): void {
    this.ground.dispose();
    this.sediment.dispose();
    this.feet.clear();
  }
}
