import type { Texture, WebGLRenderer } from 'three';

/** Only invoked while the loading curtain covers the world. Yield after a handful of driver
 * calls, also after a single expensive atlas upload. Interactive frames use TextureDedup.warmup. */
export function uploadOpeningTextures(renderer: WebGLRenderer, textures: Iterable<Texture>,
  remember: (texture: Texture) => Texture | undefined): () => boolean {
  const pending = Array.from(new Set(textures));
  let index = 0;
  return () => {
    const start = performance.now();
    let uploaded = 0;
    while (index < pending.length) {
      const texture = pending[index++]!;
      if (!texture.image?.width || !texture.image.height || texture.isRenderTargetTexture) continue;
      if (renderer.properties.has(texture) &&
          (renderer.properties.get(texture) as { __version?: number }).__version === texture.version) continue;
      const tracked = remember(texture);
      if (!tracked) continue;
      renderer.initTexture(tracked);
      if (++uploaded >= 8 || performance.now() - start >= 6) break;
    }
    return index === pending.length;
  };
}
