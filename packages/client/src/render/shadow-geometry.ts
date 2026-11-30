import * as THREE from 'three';

const originals = new WeakSet<THREE.BufferGeometry>();
const movingParts = new WeakSet<THREE.BufferGeometry>();
const liveOnlyDetails = new Set([
  'Bucked logs', 'Tree stumps', 'prop_tree_stump', 'prop_rock_cluster',
  'prop_waystone_milestone', 'prop_stone_lantern', 'prop_hedgerow_bush', 'prop_scaffold_frame',
]);
type Position = THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
interface ShadowShape {
  proxy: THREE.BufferGeometry;
  position: Position;
  positionVersion: number;
  index: THREE.BufferAttribute | null;
  indexVersion: number;
  start: number;
  count: number;
}
const proxies = new WeakMap<THREE.BufferGeometry, ShadowShape>();
const resourceProxies = new WeakMap<THREE.BufferGeometry, ShadowShape>();

export function markShadowGeometry(mesh: THREE.Mesh): void {
  mesh.userData.staticSunCaster = true;
  originals.add(mesh.geometry);
}

// Wheels, barrels, sails and mill rotors keep their own transforms. They can
// share a depth mesh with an instance page without becoming stationary casters.
export function markMovingShadowGeometry(mesh: THREE.Mesh): void {
  movingParts.add(mesh.geometry);
  mesh.userData.movingSunCaster = true;
}

export function markResourceShadowGeometry(mesh: THREE.Mesh): void {
  mesh.userData.resourceSunCaster = true;
}

export function isResourceSunCaster(mesh: THREE.Mesh): boolean {
  return mesh.userData.resourceSunCaster === true ||
    mesh instanceof THREE.InstancedMesh && mesh.name === 'Resource instances';
}

export function isLiveOnlyShadowDetail(name: string): boolean { return liveOnlyDetails.has(name); }

export function isLiveOnlySunCaster(mesh: THREE.Mesh): boolean {
  return mesh.userData.liveOnlySunCaster === true || isLiveOnlyShadowDetail(mesh.name);
}

export function isStaticSunCaster(mesh: THREE.Mesh): boolean {
  return !isLiveOnlySunCaster(mesh) && (isResourceSunCaster(mesh) || mesh.userData.staticSunCaster === true ||
    originals.has(mesh.geometry) || 'isInstancedMesh' in mesh && (mesh.userData.fogState !== undefined || mesh.name === 'Masonry'));
}

/** Six sides and 12 triangles capture each material batch's crown or deposit silhouette. */
function resourceEnvelope(source: THREE.BufferGeometry): THREE.BufferGeometry {
  const position = source.getAttribute('position');
  if (!position || source.drawRange.start !== 0 || source.drawRange.count !== Infinity ||
      (source.index?.count ?? position.count) <= 36) return source;
  if (!source.boundingBox) source.computeBoundingBox();
  const bounds = source.boundingBox!;
  if (bounds.isEmpty()) return source;
  const { min, max } = bounds;
  const x = (min.x + max.x) * .5, y = (min.y + max.y) * .5, z = (min.z + max.z) * .5;
  const rx = Math.max((max.x - min.x) * .5, .005);
  const rz = Math.max((max.z - min.z) * .5, .005);
  const ry = Math.max((max.y - min.y) * .5, .005);
  const result = new THREE.BufferGeometry();
  const vertices: number[] = [], indices: number[] = [];
  if (Math.max(rx, rz) * 2 < ry) {
    // A narrow trunk needs continuous shade at ground contact. Use a capped four-sided cylinder.
    for (const height of [y - ry, y + ry]) {
      vertices.push(x + rx, height, z, x, height, z + rz, x - rx, height, z, x, height, z - rz);
    }
    indices.push(0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6);
    for (let i = 0; i < 4; i++) {
      const next = (i + 1) % 4;
      indices.push(i, i + 4, next, next, i + 4, next + 4);
    }
  } else {
    // A closed bicone removes empty corners around alpha-cut foliage and squat rocks.
    vertices.push(x, y + ry, z, x, y - ry, z);
    for (let i = 0; i < 6; i++) {
      const angle = i * Math.PI / 3;
      vertices.push(x + Math.cos(angle) * rx, y, z + Math.sin(angle) * rz);
      const next = (i + 1) % 6 + 2;
      indices.push(0, next, i + 2, 1, i + 2, next);
    }
  }
  result.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
  result.setIndex(indices);
  result.computeBoundingBox();
  result.computeBoundingSphere();
  return result;
}

/** Collapse nearby vertices inside each primitive. Unlike a single convex hull,
 * this keeps the open spans of bridges and doors, and each mine or foliage tier.
 * Only consumed by MeshDepthMaterial during the sun pass. */
function cluster(source: THREE.BufferGeometry): THREE.BufferGeometry {
  const p = source.getAttribute('position'), corners = source.index?.count ?? p.count;
  if (corners <= 180 || source.drawRange.start !== 0 || source.drawRange.count < corners) return source;
  if (!source.boundingBox) source.computeBoundingBox();
  const { min, max } = source.boundingBox!;
  // At most six cells per axis for depth. Keeping separate occupied clusters
  // preserves the air between bridge piers, gate leaves and siege axles.
  const bins = THREE.MathUtils.clamp(Math.ceil(Math.cbrt(corners / 3) * .32), 3, 6);
  const kx = bins / (max.x - min.x || 1), ky = bins / (max.y - min.y || 1), kz = bins / (max.z - min.z || 1);
  const count = (bins + 1) ** 3, sums = new Float64Array(count * 3);
  const weights = new Uint32Array(count), cells = new Uint16Array(p.count);
  const width = bins + 1;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const cell = Math.round((x-min.x)*kx) + width * (Math.round((y-min.y)*ky) + width * Math.round((z-min.z)*kz));
    cells[i] = cell;
    weights[cell] = weights[cell]! + 1;
    sums[cell*3] = sums[cell*3]! + x;
    sums[cell*3+1] = sums[cell*3+1]! + y;
    sums[cell*3+2] = sums[cell*3+2]! + z;
  }
  const coords: number[] = [], indices: number[] = [], vertices = new Uint16Array(count);
  for (let i = 0; i < count; i++) if (weights[i]) {
    vertices[i] = coords.length / 3;
    for (let j = 0; j < 3; j++) coords.push(sums[i*3+j]! / weights[i]!);
  }
  const seen = new Set<number>(), index = source.index;
  for (let i = 0; i < corners; i += 3) {
    const a = vertices[cells[index ? index.getX(i) : i]!]!;
    const b = vertices[cells[index ? index.getX(i+1) : i+1]!]!;
    const c = vertices[cells[index ? index.getX(i+2) : i+2]!]!;
    if (a === b || a === c || b === c) continue;
    const key = a < b && a < c ? (a*count+b)*count+c :
      b < c ? (b*count+c)*count+a : (c*count+a)*count+b;
    if (!seen.has(key)) { seen.add(key); indices.push(a, b, c); }
  }
  if (indices.length < 3 || indices.length >= corners * .8) return source;
  const result = new THREE.BufferGeometry();
  result.setAttribute('position', new THREE.Float32BufferAttribute(coords, 3));
  result.setIndex(indices);
  result.boundingBox = source.boundingBox!.clone();
  if (!source.boundingSphere) source.computeBoundingSphere();
  result.boundingSphere = source.boundingSphere!.clone();
  return result;
}

/** Cloned gate leaves and bank-conforming bridge sections get fresh geometries.
 * Build their depth proxies once against the finished shape. Shared prototypes
 * and instance batches reuse the result without modifying the beauty geometry. */
export function shadowCasterGeometry(mesh: THREE.Mesh): THREE.BufferGeometry {
  const source = mesh.geometry;
  const rigid = mesh.userData.movingSunCaster || movingParts.has(source)
    || mesh instanceof THREE.InstancedMesh && mesh.name === 'Rigid model parts';
  if ((!rigid && !isStaticSunCaster(mesh)) || mesh.customDepthMaterial || 'isSkinnedMesh' in mesh || mesh.morphTargetInfluences?.length) return source;
  const resource = isResourceSunCaster(mesh);
  if (Array.isArray(mesh.material) || !resource && (mesh.material.alphaTest || mesh.material.alphaHash) ||
      'displacementMap' in mesh.material && mesh.material.displacementMap) return source;
  const position = source.getAttribute('position');
  if (!position) return source;
  const positionVersion = position instanceof THREE.InterleavedBufferAttribute ? position.data.version : position.version;
  const { index, drawRange: { start, count } } = source, indexVersion = index?.version ?? -1;
  const cache = resource ? resourceProxies : proxies;
  const previous = cache.get(source);
  if (previous?.position === position && previous.positionVersion === positionVersion &&
      previous.index === index && previous.indexVersion === indexVersion && previous.start === start && previous.count === count) {
    return previous.proxy;
  }
  if (previous) {
    if (previous.proxy !== source) previous.proxy.dispose();
    source.computeBoundingBox();
    source.computeBoundingSphere();
  } else {
    const release = () => {
      const geometry = cache.get(source)?.proxy;
      if (geometry && geometry !== source) geometry.dispose();
      cache.delete(source);
      source.removeEventListener('dispose', release);
    };
    source.addEventListener('dispose', release);
  }
  const proxy = resource ? resourceEnvelope(source) : cluster(source);
  cache.set(source, { proxy, position, positionVersion, index, indexVersion, start, count });
  return proxy;
}
