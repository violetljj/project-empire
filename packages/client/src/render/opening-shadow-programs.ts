import * as THREE from 'three';
import { isModelSkin } from '../assets/model-nodes.js';

/** The opening camera need not contain all skinned shadow casters (e.g. animated castle fittings). */
export class OpeningShadowPrograms {
  private readonly materials = new Map<string, THREE.MeshDepthMaterial>();

  prepare(model: THREE.Object3D, compile: (root: THREE.Object3D) => void): void {
    const probes = new THREE.Group();
    model.traverse(mesh => {
      if (!isModelSkin(mesh) || !mesh.castShadow) return;
      const slots = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      for (const surface of slots) {
        if (!(surface instanceof THREE.MeshStandardMaterial)) continue;
        const side = surface.shadowSide ?? (surface.side === THREE.FrontSide ? THREE.BackSide
          : surface.side === THREE.BackSide ? THREE.FrontSide : THREE.DoubleSide);
        const key = [side, surface.map?.channel ?? -1, surface.alphaMap?.channel ?? -1, surface.alphaTest > 0].join('/');
        if (this.materials.has(key)) continue;
        const ink = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side,
          map: surface.map, alphaMap: surface.alphaMap, alphaTest: surface.alphaTest });
        this.materials.set(key, ink);
        const probe = new THREE.SkinnedMesh(mesh.geometry, ink);
        probe.bind(mesh.skeleton, mesh.bindMatrix);
        probes.add(probe);
      }
    });
    if (probes.children.length) compile(probes);
  }

  dispose(): void { for (const material of this.materials.values()) material.dispose(); }
}
