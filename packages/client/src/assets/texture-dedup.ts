import { Texture, type MeshStandardMaterial, type Source, type WebGLRenderer } from 'three';
import type { GLTF, GLTFParser } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { isModelMesh } from './model-nodes.js';

const slots = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap'] as const;
const side = 32;

function pixelHash(bytes: Uint8Array | Uint8ClampedArray): string {
  let a = 2166136261, b = 5381;
  for (let i = 0; i < bytes.length; i++) {
    a = Math.imul(a ^ bytes[i]!, 16777619);
    b = Math.imul(b, 33) ^ bytes[i]!;
  }
  return a.toString(36) + ':' + b.toString(36);
}

function samplingKey(t: Texture): string {
  return [t.colorSpace, t.format, t.internalFormat, t.type, t.mapping, t.channel, t.wrapS, t.wrapT,
    t.flipY, t.magFilter, t.minFilter, t.anisotropy, t.generateMipmaps, t.premultiplyAlpha, t.unpackAlignment,
    t.repeat.x, t.repeat.y, t.offset.x, t.offset.y, t.center.x, t.center.y, t.rotation,
    t.matrixAutoUpdate ? 'auto' : t.matrix.elements.join(',')].join('|');
}

interface EmbeddedImages {
  textures?: { source?: number; extensions?: { EXT_texture_webp?: { source: number }; EXT_texture_avif?: { source: number } } }[];
  images?: { bufferView?: number }[];
}

/** GLTFLoader's ORM/UV-channel clones share a Source, but need not have their own parser association. */
function imageViews(parser: GLTFParser): Map<Source, number> {
  const views = new Map<Source, number>();
  const json: EmbeddedImages = parser.json;
  for (const [object, ref] of parser.associations) {
    if (!('isTexture' in object) || ref?.textures === undefined) continue;
    const def = json.textures?.[ref.textures];
    const index = def?.extensions?.EXT_texture_webp?.source ?? def?.extensions?.EXT_texture_avif?.source ?? def?.source;
    const view = index === undefined ? undefined : json.images?.[index]?.bufferView;
    if (view !== undefined) views.set(object.source, view);
  }
  return views;
}

async function encodedHash(parser: GLTFParser, view: number): Promise<string> {
  // The loader has already read this buffer view. Verify the complete encoded image so two
  // similar atlases with a tiny different crest never merge on the 32x32 sample alone.
  const data: ArrayBuffer = await parser.getDependency('bufferView', view);
  if (!globalThis.crypto?.subtle) return data.byteLength + ':' + pixelHash(new Uint8Array(data));
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', data));
  return Array.from(digest, byte => byte.toString(16).padStart(2, '0')).join('');
}

/** An AssetManager owns the immutable CPU prototypes across matches. Each renderer has its own upload cursor. */
export class TextureDedup {
  private readonly byKey = new Map<string, Texture>();
  private readonly resolved = new WeakMap<Texture, Texture>();
  private readonly uploads = new WeakMap<WebGLRenderer, {
    queue: readonly Texture[]; next: number; warmed: WeakSet<Texture>; context: WebGLRenderer['properties'];
  }>();
  private sampler?: OffscreenCanvasRenderingContext2D | CanvasRenderingContext2D | null;
  private input = 0;
  private unique = 0;

  private sample(image: ImageBitmap | HTMLImageElement): string | undefined {
    if (this.sampler === undefined) {
      if (typeof OffscreenCanvas !== 'undefined') {
        this.sampler = new OffscreenCanvas(side, side).getContext('2d', { willReadFrequently: true });
      } else if (typeof document !== 'undefined') {
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = side;
        this.sampler = canvas.getContext('2d', { willReadFrequently: true });
      }
    }
    const ctx = this.sampler;
    if (!ctx) return;
    try {
      ctx.imageSmoothingEnabled = false;
      ctx.globalCompositeOperation = 'copy';
      ctx.drawImage(image, 0, 0, side, side);
      return pixelHash(ctx.getImageData(0, 0, side, side).data);
    } catch {
      // A tainted image must not poison the shared sampler for later, same-origin GLBs.
      ctx.canvas.width = side;
      return undefined;
    }
  }

  private async contentKey(texture: Texture, parser: GLTFParser, view?: number): Promise<string | undefined> {
    const image = texture.image;
    if (!image?.width || !image.height || texture.mipmaps?.length || texture.isRenderTargetTexture) return;
    const size = image.width + 'x' + image.height + ':';
    if ('isDataTexture' in texture && ArrayBuffer.isView(image.data)) {
      const raw = new Uint8Array(image.data.buffer, image.data.byteOffset, image.data.byteLength);
      return size + raw.length + ':' + pixelHash(raw);
    }
    if (!(typeof ImageBitmap !== 'undefined' && image instanceof ImageBitmap) &&
        !(typeof HTMLImageElement !== 'undefined' && image instanceof HTMLImageElement)) return;
    const sample = this.sample(image);
    if (view !== undefined) return size + (sample ?? '') + ':' + await encodedHash(parser, view);
    // For a small unembedded image this sample covers every pixel. Larger external images
    // lack a lossless identity proof and keep their own textures.
    if (sample !== undefined && image.width <= side && image.height <= side) return size + sample;
  }

  async prepare(gltf: GLTF, maxAnisotropy = Infinity): Promise<Texture[]> {
    const materials = new Set<MeshStandardMaterial>();
    gltf.scene.traverse(node => {
      if (!isModelMesh(node)) return;
      for (const mat of Array.isArray(node.material) ? node.material : [node.material]) {
        if ('isMeshStandardMaterial' in mat && mat.isMeshStandardMaterial) materials.add(mat as MeshStandardMaterial);
      }
    });
    const pending = new Set<Texture>();
    for (const mat of materials) for (const slot of slots) {
      const t = mat[slot];
      if (t && !this.resolved.has(t)) pending.add(t);
    }
    const views = pending.size && gltf.parser ? imageViews(gltf.parser) : undefined;
    const keys = new Map<Source, Promise<string | undefined>>();
    await Promise.all(Array.from(pending, async t => {
      let key = keys.get(t.source);
      if (!key) {
        key = this.contentKey(t, gltf.parser, views?.get(t.source));
        keys.set(t.source, key);
      }
      const pixels = await key;
      if (this.resolved.has(t)) return;
      t.anisotropy = Math.min(t.anisotropy, maxAnisotropy);
      const signature = pixels === undefined ? undefined : pixels + '|' + samplingKey(t);
      const shared = signature === undefined ? undefined : this.byKey.get(signature);
      this.input++;
      if (shared) {
        this.resolved.set(t, shared);
        t.dispose();
      } else {
        this.unique++;
        this.resolved.set(t, t);
        if (signature !== undefined) this.byKey.set(signature, t);
      }
    }));
    const used = new Set<Texture>();
    for (const mat of materials) for (const slot of slots) {
      const t = mat[slot];
      if (t) {
        mat[slot] = this.resolved.get(t) ?? t;
        used.add(mat[slot]);
      }
    }
    return [...used];
  }

  getStats() {
    return { input: this.input, unique: this.unique, duplicates: this.input - this.unique };
  }

  warmup(renderer: WebGLRenderer, maxPerStep: number, queue: readonly Texture[],
         session: { getTexture(texture: Texture): Texture | undefined }): boolean {
    let state = this.uploads.get(renderer);
    if (!state || state.context !== renderer.properties) {
      state = { queue, next: 0, warmed: new WeakSet(), context: renderer.properties };
      this.uploads.set(renderer, state);
    } else if (queue !== state.queue) {
      state.queue = queue;
      state.next = 0;
    }
    let remaining = Math.max(0, Math.floor(maxPerStep));
    while (state.next < queue.length) {
      const texture = queue[state.next]!;
      if (!state.warmed.has(texture)) {
        if (!(remaining > 0)) return false;
        renderer.initTexture(session.getTexture(texture)!);
        state.warmed.add(texture);
        remaining--;
      }
      state.next++;
    }
    return true;
  }
}
