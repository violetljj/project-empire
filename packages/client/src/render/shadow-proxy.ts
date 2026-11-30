import * as THREE from 'three';
import type { ModelAssetEntry } from '@empire/contracts';
import { isModelMesh } from '../assets/model-nodes.js';
import { isLiveOnlyShadowDetail, markMovingShadowGeometry, markShadowGeometry, shadowCasterGeometry } from './shadow-geometry.js';
export { shadowCasterGeometry } from './shadow-geometry.js';

let shadowPass = false;

/** r175 tests shadow casters against the *view* camera's layers. Limit proxy visibility
 * to the synchronous shadow pass itself; the beauty, picking and river passes see no hull. */
type ShadowRender = THREE.WebGLShadowMap['render'];
export function withShadowProxies(map: Pick<THREE.WebGLShadowMap, 'render'>,
  draw?: (render: ShadowRender, ...args: Parameters<ShadowRender>) => void): () => void {
  const render = map.render;
  const native = render?.bind(map);
  map.render = function (lights, scene, camera) {
    const previous = shadowPass;
    shadowPass = true;
    try {
      if (draw) draw(native, lights, scene, camera);
      else native(lights, scene, camera);
    }
    finally { shadowPass = previous; }
  };
  return () => { map.render = render; };
}

const shadowInk = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
shadowInk.shadowSide = THREE.DoubleSide;

class ShadowProxy extends THREE.Mesh {
  private shown = true;

  constructor(geometry?: THREE.BufferGeometry) {
    super(geometry, shadowInk);
    this.name = 'BuildingShadowProxy';
    this.castShadow = true;
    this.userData.staticSunCaster = true;
    Object.defineProperty(this, 'visible', {
      get() { return shadowPass && this.shown; },
      set(value: boolean) { this.shown = value; },
    });
  }

  override copy(source: this, recursive?: boolean): this {
    super.copy(source, recursive);
    this.shown = source.shown;
    return this;
  }

  override raycast(): void {} // Raycaster does not consult Object3D.visible.
}

const slices = 13, sides = 8;
const directions = Array.from({ length: sides }, (_, i) => {
  const angle = i * Math.PI / 4;
  return [Math.cos(angle), Math.sin(angle)] as const;
});

/** Measure eight horizontal support planes per height. This preserves off-centre towers,
 * narrow roof ridges and broad plinths even when a GLB batches them into one primitive. */
function measure(parts: THREE.Mesh[], root: THREE.Group, bounds: THREE.Box3): Float64Array[] {
  const levels = Array.from({ length: slices }, () => new Float64Array(sides).fill(-Infinity));
  const inverse = root.matrixWorld.clone().invert(), local = new THREE.Matrix4(), p = new THREE.Vector3();
  const binsPerTile = (slices - 1) / (bounds.max.y - bounds.min.y);
  for (const mesh of parts) {
    const pos = mesh.geometry.getAttribute('position');
    local.multiplyMatrices(inverse, mesh.matrixWorld);
    // Scan a bounded number of authored vertices per primitive, only at prototype load.
    const step = Math.max(1, Math.ceil(pos.count / 4096));
    for (let i = 0; i < pos.count; i += step) {
      p.fromBufferAttribute(pos, i).applyMatrix4(local);
      const row = levels[Math.max(0, Math.min(slices - 1, Math.round((p.y - bounds.min.y) * binsPerTile)))]!;
      const diagonal = (p.x + p.z) * Math.SQRT1_2, across = (p.z - p.x) * Math.SQRT1_2;
      row[0] = Math.max(row[0]!, p.x);       row[4] = Math.max(row[4]!, -p.x);
      row[1] = Math.max(row[1]!, diagonal);  row[5] = Math.max(row[5]!, -diagonal);
      row[2] = Math.max(row[2]!, p.z);       row[6] = Math.max(row[6]!, -p.z);
      row[3] = Math.max(row[3]!, across);    row[7] = Math.max(row[7]!, -across);
    }
  }
  // A wall primitive can have vertices only at the floor and at the eaves.
  for (let i = 0; i < slices; i++) {
    if (Number.isFinite(levels[i]![0])) continue;
    let next = i + 1;
    while (next < slices && !Number.isFinite(levels[next]![0])) next++;
    const before = levels[i - 1], after = levels[next];
    for (let j = i; j < next; j++) {
      const row = levels[j]!;
      for (let d = 0; d < sides; d++) {
        row[d] = before && after ? THREE.MathUtils.lerp(before[d]!, after[d]!, (j-i+1)/(next-i+1)) :
          (before ?? after)![d]!;
      }
    }
    i = next - 1;
  }
  return levels;
}

/** Keep the most pronounced height breaks, e.g. the transition from walls to roof. */
function fitLevels(levels: Float64Array[], tolerance: number, limit: number): number[] {
  const knots = [0, slices - 1];
  while (knots.length < limit) {
    let worst = tolerance, insert = -1, level = -1;
    for (let k = 1; k < knots.length; k++) {
      const a = knots[k - 1]!, b = knots[k]!;
      for (let j = a + 1; j < b; j++) {
        const t = (j - a) / (b - a);
        let error = 0;
        for (let d = 0; d < sides; d++) {
          const offset = THREE.MathUtils.lerp(levels[a]![d]!, levels[b]![d]!, t) - levels[j]![d]!;
          error += offset * offset;
        }
        if (error > worst) { worst = error; insert = k; level = j; }
      }
    }
    if (insert < 0) break;
    knots.splice(insert, 0, level);
  }
  return knots;
}

function envelope(parts: THREE.Mesh[], root: THREE.Group, bounds: THREE.Box3, rings: number): THREE.BufferGeometry {
  const levels = measure(parts, root, bounds);
  const height = bounds.max.y - bounds.min.y;
  const knots = fitLevels(levels, sides * (height * .025) ** 2, rings);
  const position: number[] = [], indices: number[] = [];
  for (const k of knots) {
    const row = levels[k]!, y = bounds.min.y + k * height / (slices - 1);
    // Intersect adjacent support planes. Inset toward the roof centre to keep
    // the coarse caster inside the painted building and avoid dark roof patches.
    const cx = (row[0]! - row[4]!) / 2, cz = (row[2]! - row[6]!) / 2;
    for (let d = 0; d < sides; d++) {
      const next = (d + 1) % sides;
      const [a, b] = directions[d]!, [c, e] = directions[next]!;
      const det = a * e - b * c;
      const x = (row[d]! * e - b * row[next]!) / det, z = (a * row[next]! - row[d]! * c) / det;
      position.push(THREE.MathUtils.lerp(cx, x, .94), y, THREE.MathUtils.lerp(cz, z, .94));
    }
  }
  for (let k = 1; k < knots.length; k++) {
    for (let d = 0; d < sides; d++) {
      const a = (k-1)*sides+d, b = (k-1)*sides+(d+1)%sides;
      indices.push(a, a+sides, b, b, a+sides, b+sides);
    }
  }
  // Cap the up-facing roof. The fixed daylight never sees the underside of the ground ring.
  const top = (knots.length - 1) * sides;
  for (let d = 1; d < sides-1; d++) indices.push(top, top+d+1, top+d);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

/** A castle's banners and a mill's rotor stay animated while the rigid masonry gets a proxy. */
export function installShadowProxy(root: THREE.Group, entry: Pick<ModelAssetEntry, 'category' | 'logicalKey'>,
                                   clips: readonly THREE.AnimationClip[] = []): THREE.Mesh | undefined {
  const key = entry.logicalKey;
  const groundDetail = key === 'farm' || key === 'prop_flowers_grass' || key === 'prop_tree_stump' ||
    key === 'shore_fish' || key === 'deep_fish' || key.startsWith('prop_carry_');
  if (groundDetail) { root.traverse(mesh => { mesh.castShadow = false; }); return; }
  if (isLiveOnlyShadowDetail(key)) {
    root.traverse(part => { if (isModelMesh(part)) part.userData.liveOnlySunCaster = true; });
    return;
  }
  const building = entry.category.startsWith('building_') && !key.startsWith('prop_');
  const natural = /(?:_tree|_mine|_grove|_bush)$/.test(key) || key === 'sacred_site';
  const mobile = entry.category === 'hero_elite' || entry.category === 'cavalry_siege';
  if (!building && !natural && !key.startsWith('prop_') && !mobile) return;
  const parts: THREE.Mesh[] = [];
  const moving = new Set<object>();
  for (const clip of clips) for (const track of clip.tracks) {
    const path = THREE.PropertyBinding.parseTrackName(track.name);
    const target = THREE.PropertyBinding.findNode(root, path.nodeName);
    if (target) moving.add(target);
  }
  let triangles = 0;
  function collect(node: THREE.Object3D, articulated: boolean): void {
    if (!node.visible || 'isSkinnedMesh' in node) return;
    articulated ||= moving.has(node);
    if (isModelMesh(node) && node.castShadow && !node.morphTargetInfluences?.length && node.geometry.hasAttribute('position')) {
      if (articulated) {
        markMovingShadowGeometry(node);
        shadowCasterGeometry(node);
      } else {
        parts.push(node);
        triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
      }
    }
    for (const child of node.children) collect(child, articulated);
  }
  collect(root, mobile);
  if (!parts.length) return;
  // Preserve the actual tier/hinge hierarchy and the open spaces under bridges.
  // Each of these nodes has a shared depth-only replacement in the cache pass.
  for (const mesh of parts) markShadowGeometry(mesh);
  if (!building || key.endsWith('_gate') || triangles <= 1200) {
    // Fit prototype proxies during asset loading. Bridges receive a terrain
    // deformation and a fresh geometry in map-scenery, so fit their final bays.
    if (!key.includes('bridge')) for (const mesh of parts) shadowCasterGeometry(mesh);
    return;
  }
  root.updateWorldMatrix(true, true);
  const bounds = new THREE.Box3(), local = new THREE.Box3();
  const inverse = root.matrixWorld.clone().invert(), relative = new THREE.Matrix4();
  for (const part of parts) {
    if (!part.geometry.boundingBox) part.geometry.computeBoundingBox();
    bounds.union(local.copy(part.geometry.boundingBox!).applyMatrix4(relative.multiplyMatrices(inverse, part.matrixWorld)));
  }
  if (bounds.isEmpty() || bounds.max.y <= bounds.min.y) return;
  const proxy = new ShadowProxy(envelope(parts, root, bounds, entry.category === 'building_standard' ? 3 : 4));
  for (const mesh of parts) mesh.castShadow = false;
  root.add(proxy);
  return proxy;
}
