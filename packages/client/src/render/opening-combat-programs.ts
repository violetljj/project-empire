import * as THREE from 'three';
import { createBuildingLifecycleProgramProbes } from './building-lifecycle-fx.js';
import { withEffectAlpha } from './solid-debris-batch.js';

/** Prelink the coloured hit batches with the battlefield's fog shaders. */
export class OpeningCombatPrograms {
  private readonly retained: THREE.Material[] = [];
  private readonly buildings = createBuildingLifecycleProgramProbes();

  compile(templates: THREE.Object3D, compileBeauty: (root: THREE.Object3D) => void): void {
    const probes: THREE.Mesh[] = [];
    const particle = templates.children.find((part): part is THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshBasicMaterial> =>
      part instanceof THREE.InstancedMesh && part.material instanceof THREE.MeshBasicMaterial);
    if (particle) {
      for (const side of [THREE.FrontSide, THREE.DoubleSide] as const) {
        const ink = particle.material.clone();
        ink.onBeforeCompile = particle.material.onBeforeCompile;
        ink.customProgramCacheKey = particle.material.customProgramCacheKey.bind(particle.material);
        ink.vertexColors = false;
        ink.side = side;
        ink.forceSinglePass = side === THREE.DoubleSide;
        const mesh = new THREE.InstancedMesh(particle.geometry, ink, 1);
        mesh.setColorAt(0, ink.color);
        probes.push(mesh);
        this.retained.push(ink);
      }
      // Order/signal marks omit the vision mask. Their instanced alpha hook has a distinct key.
      for (const vertexColors of [false, true]) {
        const ink = withEffectAlpha(new THREE.MeshBasicMaterial({ vertexColors,
          transparent: true, depthWrite: false, side: THREE.DoubleSide, forceSinglePass: true }));
        const mesh = new THREE.InstancedMesh(particle.geometry, ink, 1);
        mesh.setColorAt(0, ink.color);
        probes.push(mesh);
        this.retained.push(ink);
      }
    }
    try {
      templates.add(...probes, ...this.buildings);
      compileBeauty(templates);
    } finally {
      for (const mesh of this.buildings) mesh.removeFromParent();
      for (const mesh of probes) {
        mesh.removeFromParent();
        if (mesh instanceof THREE.InstancedMesh) mesh.dispose();
      }
    }
  }

  dispose(): void {
    for (const material of this.retained) material.dispose();
    for (const mesh of this.buildings) {
      mesh.geometry.dispose();
      mesh.material.dispose();
    }
  }
}
