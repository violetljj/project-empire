import * as THREE from 'three';
import { gildProjectileTrail } from './battle-smoke-fx.js';

/** Prelink the bolt tracer and the coloured hit batches with the battlefield's actual fog shaders. */
export class OpeningCombatPrograms {
  private readonly retained: THREE.Material[] = [];

  compile(templates: THREE.Object3D, compileBeauty: (root: THREE.Object3D) => void): void {
    const probes: THREE.Mesh[] = [];
    const particle = templates.children.find((part): part is THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshBasicMaterial> =>
      part instanceof THREE.InstancedMesh && part.material instanceof THREE.MeshBasicMaterial);
    const stone = templates.children.find((part): part is THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial> =>
      part instanceof THREE.Mesh && part.material instanceof THREE.MeshStandardMaterial);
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
    }
    if (stone) {
      const ink = new THREE.MeshBasicMaterial({ transparent: true, opacity: .52, depthWrite: false });
      ink.onBeforeCompile = stone.material.onBeforeCompile;
      gildProjectileTrail(ink, { value: 1 });
      probes.push(new THREE.Mesh(stone.geometry, ink));
      this.retained.push(ink);
    }
    try {
      for (const mesh of probes) templates.add(mesh);
      compileBeauty(templates);
    } finally {
      for (const mesh of probes) {
        mesh.removeFromParent();
        if (mesh instanceof THREE.InstancedMesh) mesh.dispose();
      }
    }
  }

  dispose(): void { for (const material of this.retained) material.dispose(); }
}
