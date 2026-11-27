import * as THREE from 'three';
import type { TerrainRig } from './terrain-builder.js';

const up = new THREE.Vector3(0, 1, 0), normal = new THREE.Vector3(), level = new THREE.Quaternion();

/** Use the same nine-point foundation plane during placement and after construction. */
export function fitBuildingFootprint(root: THREE.Object3D, width: number, depth: number, field: boolean, terrain: TerrainRig): number {
  const { x, z } = root.position;
  let low = Infinity, high = -Infinity, sum = 0, sx = 0, sz = 0;
  for (let iz = -1; iz <= 1; iz++) for (let ix = -1; ix <= 1; ix++) {
    const h = terrain.getHeightAtWorld(x + ix * width / 2, z + iz * depth / 2);
    low = Math.min(low, h);
    high = Math.max(high, h);
    sum += h;
    sx += ix * h;
    sz += iz * h;
  }
  if (field) {
    normal.set(-sx / (3 * width), 1, -sz / (3 * depth)).normalize();
    root.quaternion.setFromUnitVectors(up, normal);
    const angle = Math.acos(THREE.MathUtils.clamp(normal.y, -1, 1));
    if (angle > .28) root.quaternion.slerp(level, 1 - .28 / angle);
    root.position.y = sum / 9 + .03;
  } else {
    root.quaternion.identity();
    root.position.y = high - .03;
  }
  return !field && high - low > .06 ? root.position.y - (low - .40) : 0;
}
