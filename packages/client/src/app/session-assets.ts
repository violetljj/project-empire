import { Material, Mesh, Texture, type BufferGeometry, type Object3D } from 'three';
import type { AssetManager } from '../assets/asset-manager.js';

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
    if (resource instanceof Material) {
      for (const value of Object.values(resource)) if (value instanceof Texture) remember(value);
    }
    return resource;
  }
  function rememberModel<T extends Object3D | null>(model: T): T {
    model?.traverse(node => {
      if (!(node instanceof Mesh)) return;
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
  shared.createPropVisual = key => rememberModel(assets.createPropVisual(key));
  shared.getTexture = key => remember(assets.getTexture(key));
  shared.getTeamMaterial = index => remember(assets.getTeamMaterial(index));
  return {
    shared,
    release() {
      for (const ref of resources) ref.deref()?.dispose();
      resources.clear();
    },
  };
}
