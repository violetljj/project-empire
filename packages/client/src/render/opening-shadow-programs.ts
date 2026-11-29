import * as THREE from 'three';
import { isModelMesh, isModelSkin } from '../assets/model-nodes.js';

/** Keep native shadow depth variants resident across caster removal and replacement. */
export class OpeningShadowPrograms {
  private readonly materials = new Map<string, THREE.MeshDepthMaterial>();

  prepare(model: THREE.Object3D, compile: (root: THREE.Object3D, planes: number) => void): void {
    const probes = new Map<number, THREE.Group>();
    model.traverse(mesh => {
      if (!isModelMesh(mesh) || !mesh.castShadow) return;
      const slots = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      for (const surface of slots) {
        if (!(surface instanceof THREE.MeshStandardMaterial || surface instanceof THREE.MeshBasicMaterial)) continue;
        const side = surface.shadowSide ?? (surface.side === THREE.FrontSide ? THREE.BackSide
          : surface.side === THREE.BackSide ? THREE.FrontSide : THREE.DoubleSide);
        const planes = surface.clipShadows ? surface.clippingPlanes?.length ?? 0 : 0;
        const displacementMap = surface instanceof THREE.MeshStandardMaterial ? surface.displacementMap : null;
        this.addProbe(probes, mesh, side, surface.map, surface.alphaMap, displacementMap, surface.alphaTest, planes);
        if (!isModelSkin(mesh) && !(mesh instanceof THREE.InstancedMesh)) {
          // The static depth pass submits coherent rigid casters as untextured instances.
          this.addProbe(probes, mesh, side, null, null, null, 0, 0, true);
        }
      }
    });
    for (const [planes, group] of probes) {
      try { compile(group, planes); }
      finally { for (const mesh of group.children) if (mesh instanceof THREE.InstancedMesh) mesh.dispose(); }
    }
  }

  private addProbe(probes: Map<number, THREE.Group>, mesh: THREE.Mesh, side: THREE.Side, map: THREE.Texture | null,
    alphaMap: THREE.Texture | null, displacementMap: THREE.Texture | null, alphaTest: number, planes: number,
    staticInstance = false): void {
    const skin = isModelSkin(mesh), instanced = mesh instanceof THREE.InstancedMesh;
    const geometry = mesh.geometry;
    const layout = skin ? 'skin' : staticInstance ? 'instance' : instanced ? `instance/${!!mesh.instanceColor}` : 'rigid';
    const morph = geometry.morphAttributes;
    const key = [layout, side, map?.channel ?? -1, alphaMap?.channel ?? -1, displacementMap?.channel ?? -1,
      alphaTest > 0, planes, morph.position?.length, morph.normal?.length, morph.color?.length].join('/');
    if (this.materials.has(key)) return;
    const ink = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side, map, alphaMap, displacementMap, alphaTest });
    this.materials.set(key, ink);
    let probe: THREE.Mesh;
    if (skin) {
      const caster = new THREE.SkinnedMesh(geometry, ink);
      caster.bind(mesh.skeleton, mesh.bindMatrix);
      probe = caster;
    } else if (staticInstance || instanced) {
      const caster = new THREE.InstancedMesh(geometry, ink, 1);
      if (instanced && mesh.instanceColor) caster.setColorAt(0, new THREE.Color(1, 1, 1));
      probe = caster;
    } else probe = new THREE.Mesh(geometry, ink);
    let group = probes.get(planes);
    if (!group) probes.set(planes, group = new THREE.Group());
    group.add(probe);
  }

  dispose(): void { for (const material of this.materials.values()) material.dispose(); }
}
