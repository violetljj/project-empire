import type { Mesh, Object3D, SkinnedMesh } from 'three';

// GLTFLoader and the renderer can come from different Vite dependency chunks.
// Three's object flags survive that boundary and cloning.
export function isModelMesh(node: Object3D): node is Mesh {
  return 'isMesh' in node && node.isMesh === true;
}

export function isModelSkin(node: Object3D): node is SkinnedMesh {
  return 'isSkinnedMesh' in node && node.isSkinnedMesh === true;
}
