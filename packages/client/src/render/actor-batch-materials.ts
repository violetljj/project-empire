import * as THREE from 'three';

export function isStandardInk(mat: THREE.Material | THREE.Material[]): mat is THREE.MeshStandardMaterial {
  return 'isMeshStandardMaterial' in mat && mat.isMeshStandardMaterial === true;
}

// After a hit or construction the surface may retain a private, healed copy.
export function sameSurface(mat: THREE.Material | THREE.Material[], base: THREE.MeshStandardMaterial): boolean {
  return mat === base || (isStandardInk(mat) && mat.map === base.map &&
    mat.onBeforeCompile === base.onBeforeCompile && mat.clippingPlanes === base.clippingPlanes &&
    mat.transparent === base.transparent && mat.depthWrite === base.depthWrite && mat.opacity === base.opacity &&
    mat.alphaTest === base.alphaTest && mat.alphaMap === base.alphaMap &&
    mat.color.equals(base.color) && mat.emissive.equals(base.emissive) && mat.emissiveIntensity === base.emissiveIntensity);
}

export function visibleInModel(source: THREE.Object3D, model: THREE.Object3D): boolean {
  for (let part: THREE.Object3D | null = source; part; part = part.parent) {
    if (!part.visible) return false;
    if (part === model) return true;
  }
  return false;
}

// A scaled chest and rotated arm can shear a rigid mesh. The cofactor gives the
// exact normal direction for positive determinants, preserving Three's tangent transform.
export function poseMaterial(source: THREE.MeshStandardMaterial): THREE.MeshStandardMaterial {
  const material = source.clone();
  material.customProgramCacheKey = () => source.customProgramCacheKey() + '/rigid-pose';
  material.onBeforeCompile = (shader, renderer) => {
    source.onBeforeCompile(shader, renderer);
    shader.vertexShader = shader.vertexShader.replace('#include <defaultnormal_vertex>', `#include <defaultnormal_vertex>
      mat3 pose = mat3(instanceMatrix);
      transformedNormal = normalMatrix * (cross(pose[1],pose[2])*objectNormal.x +
        cross(pose[2],pose[0])*objectNormal.y + cross(pose[0],pose[1])*objectNormal.z);
      #ifdef FLIP_SIDED
        transformedNormal = -transformedNormal;
      #endif`);
  };
  return material;
}

export function batchShaderKey(mesh: THREE.Mesh, ink: THREE.MeshStandardMaterial, variant: string): string {
  // Identically authored actors of different teams/pigments compile the same program.
  const attrs = mesh.geometry.attributes;
  const maps = [ink.map, ink.normalMap, ink.aoMap, ink.roughnessMap, ink.metalnessMap, ink.emissiveMap,
    ink.alphaMap, ink.bumpMap, ink.lightMap, ink.displacementMap];
  // GLTF physical extensions carry additional compile flags. Keep each such material's real feature set.
  const physical = ink instanceof THREE.MeshPhysicalMaterial ? ink.id : '';
  return [variant, ink.type, physical, ink.customProgramCacheKey(), mesh.receiveShadow,
    ink.side, ink.flatShading, ink.vertexColors, ink.normalMapType, ink.alphaTest > 0, ink.alphaHash,
    ink.fog, ink.toneMapped, ink.dithering, ink.envMap?.mapping, ink.clippingPlanes?.length,
    attrs.tangent?.itemSize, attrs.color?.itemSize, ...maps.map(m => m?.channel ?? '-')].join('/');
}
