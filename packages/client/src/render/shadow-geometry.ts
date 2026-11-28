import * as THREE from 'three';

const originals = new WeakSet<THREE.BufferGeometry>();
const proxies = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();

export function markShadowGeometry(mesh: THREE.Mesh): void {
  mesh.userData.staticSunCaster = true;
  originals.add(mesh.geometry);
}

export function isStaticSunCaster(mesh: THREE.Mesh): boolean {
  return mesh.userData.staticSunCaster === true || originals.has(mesh.geometry) ||
    'isInstancedMesh' in mesh && (mesh.userData.fogState !== undefined || mesh.name === 'Masonry');
}

/** Collapse nearby vertices inside each primitive. Unlike a single convex hull,
 * this keeps the open spans of bridges and doors, and each mine or foliage tier.
 * Only consumed by MeshDepthMaterial during the sun pass. */
function cluster(source: THREE.BufferGeometry): THREE.BufferGeometry {
  const p = source.getAttribute('position'), triangles = source.index?.count ?? p.count;
  if (triangles <= 180 || source.drawRange.count !== Infinity) return source;
  if (!source.boundingBox) source.computeBoundingBox();
  const { min, max } = source.boundingBox!;
  const bins = THREE.MathUtils.clamp(Math.floor(Math.sqrt(triangles / 36)), 3, 9);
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
  for (let i = 0; i < triangles; i += 3) {
    const a = vertices[cells[index ? index.getX(i) : i]!]!;
    const b = vertices[cells[index ? index.getX(i+1) : i+1]!]!;
    const c = vertices[cells[index ? index.getX(i+2) : i+2]!]!;
    if (a === b || a === c || b === c) continue;
    const key = a < b && a < c ? (a*count+b)*count+c :
      b < c ? (b*count+c)*count+a : (c*count+a)*count+b;
    if (!seen.has(key)) { seen.add(key); indices.push(a, b, c); }
  }
  if (indices.length < 3 || indices.length >= triangles * .8) return source;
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
  if (!isStaticSunCaster(mesh) || mesh.customDepthMaterial || 'isSkinnedMesh' in mesh) return source;
  if (Array.isArray(mesh.material) || mesh.material.alphaTest || mesh.material.alphaHash ||
      'displacementMap' in mesh.material && mesh.material.displacementMap) return source;
  let proxy = proxies.get(source);
  if (!proxy) {
    proxy = cluster(source);
    proxies.set(source, proxy);
    if (proxy !== source) {
      const release = () => {
        proxy!.dispose();
        proxies.delete(source);
        source.removeEventListener('dispose', release);
      };
      source.addEventListener('dispose', release);
    }
  }
  return proxy;
}
