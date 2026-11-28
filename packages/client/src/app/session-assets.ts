import type { Material, Texture, BufferGeometry, Object3D } from 'three';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelMesh } from '../assets/model-nodes.js';

// Cached models share CPU geometry and images across matches. Release their renderer-specific
// WebGL buffers/listeners while the old renderer still owns them, including off-screen models.
export function sessionAssets(assets: AssetManager) {
  type Resource = BufferGeometry | Material | Texture;
  const seen = new WeakSet<Resource>();
  const resources = new Set<WeakRef<Resource>>();
  function remember<T extends Resource | undefined>(resource: T): T {
    if (!resource || seen.has(resource)) return resource;
    seen.add(resource);
    resources.add(new WeakRef(resource));
    if ('isMaterial' in resource) {
      for (const value of Object.values(resource)) if (value?.isTexture) remember(value);
    }
    return resource;
  }
  function rememberModel<T extends Object3D | null>(model: T): T {
    model?.traverse(node => {
      if (!isModelMesh(node)) return;
      remember(node.geometry);
      if (Array.isArray(node.material)) node.material.forEach(remember);
      else remember(node.material);
    });
    return model;
  }
  const shared: typeof assets = Object.create(assets);
  shared.createEntityVisual = (...args) => {
    const visual = assets.createEntityVisual(...args);
    rememberModel(visual.group);
    return visual;
  };
  shared.createPropVisual = (...args) => rememberModel(assets.createPropVisual(...args));
  shared.createOpeningProgramProbes = (...args) => rememberModel(assets.createOpeningProgramProbes(...args));
  shared.getTexture = key => remember(assets.getTexture(key));
  shared.getTeamMaterial = (...args) => remember(assets.getTeamMaterial(...args));
  return {
    shared,
    release() {
      for (const ref of resources) ref.deref()?.dispose();
      resources.clear();
    },
  };
}
