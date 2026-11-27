import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import type { TerrainRig } from './terrain-builder.js';

const up = new THREE.Vector3(0, 1, 0), normal = new THREE.Vector3(), level = new THREE.Quaternion();

/** Preview and construction use the same foundation. A monument can span a whole interior ridge. */
export function fitBuildingFootprint(root: THREE.Object3D, width: number, depth: number, field: boolean, terrain: TerrainRig, deckY?: number): number {
  const { x, z } = root.position;
  const coastal = deckY !== undefined;
  let low = Infinity, high = -Infinity, sum = 0, sx = 0, sz = 0;
  for (let iz = -1; iz <= 1; iz++) for (let ix = -1; ix <= 1; ix++) {
    const h = terrain.getHeightAtWorld(x + ix * width / 2, z + iz * depth / 2);
    low = Math.min(low, h);
    high = Math.max(high, h);
    sum += h;
    sx += ix * h;
    sz += iz * h;
  }
  if (!field && (coastal || Math.max(width, depth) >= 5)) {
    const left = x - width / 2, top = z - depth / 2;
    for (let j = 0; j <= depth; j++) for (let i = 0; i <= width; i++) {
      const h = terrain.getHeightAtWorld(left + i, top + j);
      high = Math.max(high, h);
      low = Math.min(low, h);
      if (coastal && i < width && j < depth)
        high = Math.max(high, terrain.getWaterHeightAtWorld(left + i + .5, top + j + .5));
    }
  }
  if (coastal) {
    root.quaternion.identity();
    root.position.y = high + .11 - deckY;
    return 0;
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

/** Pile tips and authored origins vary. Find the broad level deck in the lower half of the model. */
export function dockDeckLevel(model: THREE.Group): number {
  model.updateWorldMatrix(true, true);
  const origin = new THREE.Vector3();
  model.getWorldPosition(origin);
  const bounds = new THREE.Box3().setFromObject(model);
  const upper = (bounds.min.y + bounds.max.y) / 2 + .12;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const areas = new Map<number, number>();
  let best = 0, level = .315;
  model.traverseVisible(part => {
    if (!isModelMesh(part)) return;
    const geometry = part.geometry, positions = geometry.getAttribute('position'), index = geometry.index;
    const count = index?.count ?? positions.count;
    for (let i = 0; i < count; i += 3) {
      a.fromBufferAttribute(positions, index?.getX(i) ?? i).applyMatrix4(part.matrixWorld);
      b.fromBufferAttribute(positions, index?.getX(i+1) ?? i+1).applyMatrix4(part.matrixWorld);
      c.fromBufferAttribute(positions, index?.getX(i+2) ?? i+2).applyMatrix4(part.matrixWorld);
      if (a.y > upper || Math.abs(a.y-b.y) > .018 || Math.abs(a.y-c.y) > .018) continue;
      const upArea = (b.z-a.z)*(c.x-a.x) - (b.x-a.x)*(c.z-a.z);
      if (upArea <= 0) continue;
      const key = Math.round(40 * (a.y - origin.y));
      const area = (areas.get(key) ?? 0) + upArea;
      areas.set(key,area);
      if (area > best) { best = area; level = a.y - origin.y; }
    }
  });
  return level;
}
