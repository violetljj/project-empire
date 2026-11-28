import { ImageBitmapLoader, RGBAFormat, Texture, UnsignedByteType, type MeshStandardMaterial, type Source, type WebGLRenderer } from 'three';
import type { GLTF, GLTFLoaderPlugin, GLTFParser } from 'three/examples/jsm/loaders/GLTFLoader.js';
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
  images?: { bufferView?: number; mimeType?: string; uri?: string; extras?: object }[];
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
  private readonly decoded = new Map<string, Promise<Source> | WeakRef<Source>>();
  private readonly encodedKeys = new WeakMap<Source, string>();
  private readonly uploads = new WeakMap<WebGLRenderer, {
    queue: readonly Texture[]; next: number; priorityNext: number; warmed: WeakSet<Texture>;
    context: WebGLRenderer['properties']; texelsPerMs: number; resumeAt: number;
  }>();
  private sampler?: OffscreenCanvasRenderingContext2D | CanvasRenderingContext2D | null;
  private input = 0;
  private unique = 0;

  /** Share the immutable bitmap before GLTFLoader creates per-material sampler/UV variants. */
  shareEmbeddedImages(parser: GLTFParser): GLTFLoaderPlugin {
    const plugin = { name: 'EMPIRE_shared_embedded_images' };
    const bitmapLoader = parser.textureLoader;
    if (!globalThis.crypto?.subtle || !(bitmapLoader instanceof ImageBitmapLoader)) return plugin;
    const load = parser.loadImageSource.bind(parser);
    const hashes = new Map<number, Promise<string>>();
    parser.loadImageSource = async (index, loader) => {
      const image = (parser.json as EmbeddedImages).images?.[index];
      if (loader !== bitmapLoader || image?.uri !== undefined || image?.bufferView === undefined ||
          !/^image\/(?:webp|avif|png|jpeg)$/.test(image.mimeType ?? '')) return load(index, loader);
      let hash = hashes.get(image.bufferView);
      if (!hash) {
        hash = encodedHash(parser, image.bufferView);
        hashes.set(image.bufferView, hash);
      }
      let digest: string;
      try { digest = await hash; } catch { return load(index, loader); }
      // ImageBitmapLoader fixes colorSpaceConversion to 'none'; other decode options stay independent.
      const opts: ImageBitmapOptions = bitmapLoader.options ?? {};
      const key = [image.mimeType, digest, opts.imageOrientation, opts.premultiplyAlpha,
        opts.resizeWidth, opts.resizeHeight, opts.resizeQuality].join('|');
      const cached = this.decoded.get(key);
      let pixels = cached instanceof WeakRef ? cached.deref() : cached;
      if (!pixels) {
        pixels = load(index, loader).then(texture => {
          this.decoded.set(key, new WeakRef(texture.source));
          this.encodedKeys.set(texture.source, key);
          return texture.source;
        }, error => { this.decoded.delete(key); throw error; });
        this.decoded.set(key, pixels);
      }
      const texture = new Texture();
      texture.needsUpdate = true;
      texture.source = await pixels;
      Object.assign(texture.userData, image.extras, { mimeType: image.mimeType });
      return texture;
    };
    return plugin;
  }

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
    const encoded = this.encodedKeys.get(texture.source);
    if (encoded) return encoded;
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

  warmup(renderer: WebGLRenderer, maxPerStep: number, deadline: number, queue: readonly Texture[],
         priority: readonly Texture[], session: { getTexture(texture: Texture): Texture | undefined }): boolean {
    const started = performance.now();
    deadline = Math.min(deadline, started + 1.4);
    if (!(maxPerStep > 0 && started < deadline)) return false;
    let state = this.uploads.get(renderer);
    if (!state || state.context !== renderer.properties) {
      state = { queue, next: 0, priorityNext: 0, warmed: new WeakSet(), context: renderer.properties,
        texelsPerMs: 32_768, resumeAt: 0 };
      this.uploads.set(renderer, state);
    } else if (queue !== state.queue) {
      state.queue = queue;
      state.next = 0;
      state.priorityNext = 0;
    }
    if (started < state.resumeAt) return false;
    while (state.priorityNext < priority.length || state.next < queue.length) {
      const now = performance.now();
      if (now >= deadline) return false;
      const isPriority = state.priorityNext < priority.length;
      const texture = isPriority ? priority[state.priorityNext++]! : queue[state.next++]!;
      if (state.warmed.has(texture)) continue;
      // Visible models may have uploaded in the preceding beauty pass.
      const resident = renderer.properties?.has(texture) &&
        (renderer.properties.get(texture) as { __version?: number }).__version === texture.version;
      if (resident) { state.warmed.add(texture); continue; }
      const image = texture.image;
      // Even a fast prior driver call says little about a large PBR atlas or format conversion.
      // Admit only plain RGBA8 2D uploads up to 64 KiB; the beauty pass handles other formats.
      if (!(image?.width > 0 && image.width <= 128 && image.height > 0 && image.height <= 128) ||
          texture.type !== UnsignedByteType || texture.format !== RGBAFormat ||
          (texture.internalFormat !== null && texture.internalFormat !== 'RGBA8') ||
          'isCompressedTexture' in texture || 'isDataArrayTexture' in texture || 'isData3DTexture' in texture ||
          'isCubeTexture' in texture || 'isVideoTexture' in texture || texture.mipmaps?.length) continue;
      const texels = image.width * image.height;
      const estimate = .3 + texels / state.texelsPerMs;
      // initTexture is a single, non-preemptible driver call. Leave large unproven
      // uploads demand-driven rather than submitting them and checking the clock afterwards.
      if (!(estimate < 1.3)) continue;
      if (now + estimate >= deadline) {
        if (isPriority) state.priorityNext--; else state.next--;
        return false;
      }
      renderer.initTexture(session.getTexture(texture)!);
      state.warmed.add(texture);
      const ended = performance.now(), elapsed = ended - now;
      if (texels >= 4096 && elapsed > 0) {
        state.texelsPerMs = Math.min(32_768, state.texelsPerMs * 1.15, texels / Math.max(.05, elapsed));
      }
      if (ended >= deadline) state.resumeAt = ended + 1000;
      break;
    }
    return state.priorityNext >= priority.length && state.next >= queue.length;
  }
}
