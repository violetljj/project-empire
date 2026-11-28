import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import type { SceneryFog } from './scenery-fog.js';
import type { SceneryGrounding } from './scenery-grounding.js';
import { isModelMesh } from '../assets/model-nodes.js';

const fogStates = new Uint8Array([FogState.VISIBLE, FogState.EXPLORED]);

/** Each material of a prop has one visible and one remembered instance buffer.
 * The original authored transforms are immutable; camera and fog changes only compact the lists. */
export class SceneryInstances {
  private readonly parts: { meshes: THREE.InstancedMesh[]; world: Float32Array }[] = [];
  private readonly bounds: THREE.Sphere[];
  private readonly tiles: Uint32Array;
  private readonly states: Uint8Array;
  private readonly matrix = new THREE.Matrix4();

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
    this.states = new Uint8Array(positions.length);
    template.traverse(source => {
      if (!isModelMesh(source)) return;
      const world = new Float32Array(positions.length * 16);
      for (let i = 0; i < positions.length; i++) {
        this.matrix.multiplyMatrices(positions[i]!, source.matrixWorld).toArray(world, i * 16);
      }
      const meshes = [0, 1].map(index => {
        const mesh = new THREE.InstancedMesh(source.geometry, source.material, positions.length);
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
      });
      this.parts.push({ meshes, world });
    });
  }

  update(grid: Uint8Array, frustum: THREE.Frustum): void {
    let changed = false;
    for (let i = 0; i < this.tiles.length; i++) {
      const state = grid[this.tiles[i]!]!;
      const next = state && frustum.intersectsSphere(this.bounds[i]!) ? state : FogState.UNEXPLORED;
      if (next === this.states[i]) continue;
      this.states[i] = next;
      changed = true;
    }
    if (!changed) return;
    for (const { meshes, world } of this.parts) {
      for (const mesh of meshes) mesh.count = 0;
      for (let i = 0; i < this.states.length; i++) {
        if (!this.states[i]) continue;
        const mesh = meshes[this.states[i] === FogState.VISIBLE ? 0 : 1]!;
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
  }
}
