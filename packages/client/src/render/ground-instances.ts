import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import type { SceneryFog } from './scenery-fog.js';

/** Wildflowers keep their authored geometry and pigments. The two draws distinguish
 * visible plants from remembered ones even when their leaves cross a tile boundary. */
export class Wildflowers {
  private readonly patches: { bounds: THREE.Sphere; tile: number; matrix: THREE.Matrix4 }[] = [];
  private readonly parts: { meshes: THREE.InstancedMesh[]; local: THREE.Matrix4 }[] = [];
  private readonly matrix = new THREE.Matrix4();

  plant(roots: THREE.Group[], scene: THREE.Scene, fog: SceneryFog, width: number): void {
    const template = roots[0];
    if (!template) return;
    template.updateMatrixWorld(true);
    const inverse = template.matrixWorld.clone().invert();
    const bounds = new THREE.Sphere();
    const states = new Uint8Array([FogState.VISIBLE, FogState.EXPLORED]);
    template.traverse(source => {
      if (!(source instanceof THREE.Mesh)) return;
      const batches = [0, 1].map(i => {
        const mesh = new THREE.InstancedMesh(source.geometry, source.material, roots.length);
        mesh.name = 'Wildflowers';
        mesh.frustumCulled = mesh.castShadow = false;
        mesh.receiveShadow = source.receiveShadow;
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        const subject = fog.track(mesh, i);
        fog.update(subject, states);
        mesh.count = 0;
        scene.add(mesh);
        return mesh;
      });
      const local = new THREE.Matrix4().multiplyMatrices(inverse, source.matrixWorld);
      if (!source.geometry.boundingSphere) source.geometry.computeBoundingSphere();
      bounds.union(source.geometry.boundingSphere!.clone().applyMatrix4(local));
      this.parts.push({ meshes: batches, local });
    });
    for (const root of roots) {
      root.updateMatrix();
      const { x, z } = root.position;
      this.patches.push({ bounds: bounds.clone().applyMatrix4(root.matrix),
        tile: Math.floor(z) * width + Math.floor(x), matrix: root.matrix });
    }
  }

  update(grid: Uint8Array, frustum: THREE.Frustum): void {
    for (const { meshes } of this.parts) for (const mesh of meshes) mesh.count = 0;
    for (const patch of this.patches) {
      const state = grid[patch.tile];
      if (!state || !frustum.intersectsSphere(patch.bounds)) continue;
      const index = state === FogState.VISIBLE ? 0 : 1;
      for (const part of this.parts) {
        const mesh = part.meshes[index]!;
        mesh.setMatrixAt(mesh.count++, this.matrix.multiplyMatrices(patch.matrix, part.local));
      }
    }
    for (const { meshes } of this.parts) for (const mesh of meshes) {
      mesh.visible = mesh.count > 0;
      if (mesh.visible) mesh.instanceMatrix.needsUpdate = true;
    }
  }

  dispose(): void {
    for (const { meshes } of this.parts) for (const mesh of meshes) { mesh.removeFromParent(); mesh.dispose(); }
  }
}

interface ContactGroup {
  mesh: THREE.InstancedMesh;
  entries: Map<THREE.Group, { root: THREE.Group; anchor: THREE.Group; scale: THREE.Vector3 }>;
}

/** Each mobile or resource footprint used to submit the same terrain-projected
 * transparent patch separately. Equal patch topologies now share one submission. */
export class ContactShadows {
  private readonly groups = new Map<THREE.BufferGeometry, ContactGroup>();
  private readonly position = new THREE.Vector3();
  private readonly matrix = new THREE.Matrix4();

  constructor(private readonly scene: THREE.Scene) {}

  add(root: THREE.Group, anchor: THREE.Group, stamp: THREE.Mesh): void {
    const geometry = stamp.geometry, ink = stamp.material as THREE.ShaderMaterial;
    let group = this.groups.get(geometry);
    if (!group || group.entries.size === group.mesh.instanceMatrix.count) {
      const old = group?.mesh;
      const mesh = new THREE.InstancedMesh(geometry, ink, old ? old.instanceMatrix.count * 2 : 32);
      ink.onBeforeCompile = shader => {
        shader.vertexShader = shader.vertexShader.replaceAll('modelMatrix[', 'placement[')
          .replace('void main() {', 'void main() {\n mat4 placement = modelMatrix * instanceMatrix;');
      };
      mesh.name = 'Ground contact shadows';
      mesh.frustumCulled = mesh.castShadow = false;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.renderOrder = stamp.renderOrder;
      mesh.count = 0;
      this.scene.add(mesh);
      if (old) { old.removeFromParent(); old.dispose(); }
      group = { mesh, entries: group?.entries ?? new Map() };
      this.groups.set(geometry, group);
    }
    group.entries.set(root, { root, anchor, scale: stamp.scale });
  }

  remove(root: THREE.Group): void {
    for (const group of this.groups.values()) group.entries.delete(root);
  }

  frame(): void {
    for (const { mesh, entries } of this.groups.values()) {
      let count = 0;
      for (const { root, anchor, scale } of entries.values()) {
        if (!root.visible || !anchor.visible) continue;
        // Non-building anchors translate in world coordinates. Their children follow the slope normal.
        this.position.addVectors(root.position, anchor.position);
        mesh.setMatrixAt(count++, this.matrix.compose(this.position, anchor.quaternion, scale));
      }
      mesh.count = count;
      mesh.visible = count > 0;
      if (count) mesh.instanceMatrix.needsUpdate = true;
    }
  }

  dispose(): void {
    for (const { mesh } of this.groups.values()) { mesh.removeFromParent(); mesh.dispose(); }
  }
}
