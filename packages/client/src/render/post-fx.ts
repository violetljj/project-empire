import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import { FogState } from '@empire/contracts';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import type { FogSubject } from './scenery-fog.js';

type Source = 'ore' | 'lamp' | 'flame';
const seedVertex = /* glsl */ `
  uniform mat3 uvTransform;
  varying vec2 vUv, vGround;
  void main() {
    vUv = (uvTransform * vec3(uv, 1.)).xy;
    vec4 world = modelMatrix * vec4(position, 1.);
    vGround = world.xz;
    gl_Position = projectionMatrix * viewMatrix * world;
  }`;
const seedFragment = /* glsl */ `
  uniform sampler2D beauty, sceneDepth, fogTex, pattern;
  uniform vec2 inverseSize, tileSize;
  uniform vec3 emission;
  uniform float intensity, alpha;
  varying vec2 vUv, vGround;
  void main() {
    if (texture2D(fogTex, (floor(vGround) + .5) * tileSize).b < .99) discard;
    vec2 screen = gl_FragCoord.xy * inverseSize;
    float depth = texture2D(sceneDepth, screen).r;
    float gap = gl_FragCoord.z - depth;
    float tolerance = .000015 + min(fwidth(gl_FragCoord.z), .00075);
    // Match the actual surface in the opaque depth buffer, including construction clipping.
    #ifdef FLAME
      if (gap > tolerance) discard;
    #else
      if (abs(gap) > tolerance) discard;
    #endif
    vec3 radiance = texture2D(beauty, screen).rgb;
    #ifdef PATTERN
      vec3 pigment = texture2D(pattern, vUv).rgb;
    #else
      vec3 pigment = vec3(1.);
    #endif
    #ifdef ORE
      #ifndef PATTERN
        pigment = radiance;
      #endif
      float gold = smoothstep(.08, .28, (pigment.r - pigment.b) / max(.02, pigment.r));
      radiance *= 1.10 * gold;
    #else
      float mask = max(pigment.r, max(pigment.g, pigment.b));
      radiance = (radiance * mask + pigment * emission * intensity) * alpha;
      float warmth = (radiance.r - radiance.b) / max(radiance.r, .02);
      radiance *= smoothstep(.035, .20, warmth);
    #endif
    gl_FragColor = vec4(min(radiance, vec3(4.)), 1.);
  }`;

/** Sample the opaque pass for occlusion. Only light-bearing geometry is drawn a second time. */
class SelectiveBloom extends Pass {
  private readonly sources = new THREE.Scene();
  private readonly seeds = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
  private readonly bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.24, 0.42, 0.90);
  private readonly add = new THREE.MeshBasicMaterial({ map: this.bloom.renderTargetsHorizontal[0]!.texture,
    blending: THREE.AdditiveBlending, transparent: true, toneMapped: false, depthTest: false, depthWrite: false });
  private readonly quad = new FullScreenQuad(this.add);
  private readonly unused = new THREE.Material();
  private readonly masks = new Map<string, THREE.ShaderMaterial>();
  private readonly uniforms = {
    beauty: { value: null as THREE.Texture | null }, sceneDepth: { value: null as THREE.DepthTexture | null },
    inverseSize: { value: new THREE.Vector2(1, 1) },
  };
  private readonly oldClear = new THREE.Color();
  private readonly tileSize: THREE.Vector2;

  constructor(private readonly scene: THREE.Scene, private readonly camera: THREE.Camera,
    private readonly fogTex: THREE.DataTexture) {
    super();
    this.needsSwap = false;
    this.sources.matrixWorldAutoUpdate = false;
    this.unused.visible = false;
    this.tileSize = new THREE.Vector2(1 / fogTex.image.width, 1 / fogTex.image.height);
    scene.addEventListener('childadded', this.onEffect);
  }

  private mask(kind: Source, original: THREE.MeshStandardMaterial | THREE.MeshBasicMaterial): THREE.ShaderMaterial {
    const pbr = original instanceof THREE.MeshStandardMaterial ? original : undefined;
    const pattern = kind === 'ore' ? pbr?.map : pbr?.emissiveMap;
    const emission = pbr?.emissive ?? original.color;
    const intensity = (pbr?.emissiveIntensity ?? 1) * (kind === 'flame' ? 2.8 : 2.2);
    const key = [kind, pattern?.uuid, emission.r, emission.g, emission.b, intensity].join('/');
    let material = this.masks.get(key);
    if (!material) {
      pattern?.updateMatrix();
      material = new THREE.ShaderMaterial({
        defines: { [kind.toUpperCase()]: 1, ...(pattern ? { PATTERN: 1 } : {}) },
        uniforms: { ...this.uniforms, fogTex: { value: this.fogTex }, tileSize: { value: this.tileSize },
          pattern: { value: pattern ?? null }, uvTransform: { value: pattern?.matrix ?? new THREE.Matrix3() },
          emission: { value: emission.clone() }, intensity: { value: intensity }, alpha: { value: 1 } },
        vertexShader: seedVertex, fragmentShader: seedFragment, depthTest: false, depthWrite: false,
      });
      this.masks.set(key, material);
    }
    return material;
  }

  private follow(mesh: THREE.Mesh, mask: THREE.Material | THREE.Material[], fog?: FogSubject): void {
    const proxy = new THREE.Mesh(mesh.geometry, mask);
    proxy.frustumCulled = false;
    if (mask instanceof THREE.ShaderMaterial && mask.defines.FLAME) {
      proxy.onBeforeRender = () => {
        mask.uniforms.alpha!.value = (mesh.material as THREE.MeshBasicMaterial).opacity;
        mask.uniformsNeedUpdate = true;
      };
    }
    const previous = mesh.onBeforeRender;
    mesh.onBeforeRender = (renderer, scene, camera, geometry, material, group) => {
      previous.call(mesh, renderer, scene, camera, geometry, material, group);
      if (scene !== this.scene || camera !== this.camera || (fog && fog.state !== FogState.VISIBLE)) return;
      if (proxy.parent) return;
      proxy.matrixWorld.copy(mesh.matrixWorld);
      this.sources.add(proxy);
    };
  }

  tagModel(model: THREE.Group, entity: EntityRenderState, fog: FogSubject): void {
    if (entity.kind !== 'building' && entity.defId !== 'gold_mine' && entity.defId !== 'relic') return;
    model.traverse(mesh => {
      if (!(mesh instanceof THREE.Mesh)) return;
      const slot = (mat: THREE.Material): THREE.Material => {
        if (!(mat instanceof THREE.MeshStandardMaterial)) return this.unused;
        if (entity.defId === 'gold_mine' && /hardware|ore|gold|electrum|metal/i.test(mat.name)) {
          return this.mask('ore', mat);
        }
        const warm = mat.emissive.r > mat.emissive.b * 1.2 && mat.emissive.r > 0.007;
        // glTF may use a white emissiveFactor and an atlas carrying only the warm window panes.
        if (mat.emissiveMap || (warm && (entity.defId === 'relic' || /window|lamp|glow|flame|ember|fire|glaz|glass|lantern/i.test(mat.name)))) {
          return this.mask('lamp', mat);
        }
        return this.unused;
      };
      const mask = Array.isArray(mesh.material) ? mesh.material.map(slot) : slot(mesh.material);
      if (Array.isArray(mask) ? mask.some(m => m !== this.unused) : mask !== this.unused) this.follow(mesh, mask, fog);
    });
  }

  private readonly onEffect = ({ child }: { child: THREE.Object3D }): void => {
    if (!(child instanceof THREE.Mesh && child.geometry instanceof THREE.IcosahedronGeometry)) return;
    const mat = child.material;
    if (!(mat instanceof THREE.MeshBasicMaterial) || !mat.transparent) return;
    // These are the two flame pigments in VfxSystem. Soil dust, smoke and order rings have no halo.
    const pigment = mat.color.getHex();
    if (pigment === 0xffa32e || pigment === 0xf6641c) this.follow(child, this.mask('flame', mat));
  };

  override setSize(width: number, height: number): void {
    const scale = Math.min(0.5, 640 / width, 420 / height);
    const w = Math.max(1, Math.round(width * scale)), h = Math.max(1, Math.round(height * scale));
    this.seeds.setSize(w, h);
    this.bloom.setSize(w, h);
    this.uniforms.inverseSize.value.set(1 / w, 1 / h);
  }

  override render(renderer: THREE.WebGLRenderer, write: THREE.WebGLRenderTarget, read: THREE.WebGLRenderTarget): void {
    if (!this.sources.children.length) return;
    this.uniforms.beauty.value = read.texture;
    this.uniforms.sceneDepth.value = read.depthTexture;
    const autoClear = renderer.autoClear, alpha = renderer.getClearAlpha();
    renderer.getClearColor(this.oldClear);
    renderer.autoClear = false;
    renderer.setRenderTarget(this.seeds);
    renderer.setClearColor(0, 0);
    renderer.clear();
    renderer.render(this.sources, this.camera);
    this.sources.clear();
    this.bloom.render(renderer, write, this.seeds, 0, false);
    renderer.setRenderTarget(read);
    this.quad.render(renderer);
    renderer.setClearColor(this.oldClear, alpha);
    renderer.autoClear = autoClear;
  }

  override dispose(): void {
    this.scene.removeEventListener('childadded', this.onEffect);
    for (const mask of this.masks.values()) mask.dispose();
    this.bloom.materialHighPassFilter.dispose();
    this.bloom.dispose();
    this.seeds.dispose();
    this.quad.dispose();
    this.add.dispose();
    this.unused.dispose();
  }
}

export class PostFx {
  private readonly composer?: EffectComposer;
  private readonly selective?: SelectiveBloom;
  private readonly output?: OutputPass;

  constructor(private readonly renderer: THREE.WebGLRenderer, private readonly scene: THREE.Scene,
    private readonly camera: THREE.Camera, fogTexture: THREE.DataTexture) {
    if (!renderer.extensions.has('EXT_color_buffer_float')) return;
    // Canvas MSAA does not cover offscreen passes. Keep rooflines and grass tips antialiased.
    const gl = renderer.getContext() as WebGL2RenderingContext;
    const counts: Int32Array = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES);
    const samples = counts.find(count => count <= 4) ?? 0;
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType,
      samples,
      depthTexture: new THREE.DepthTexture(1, 1, THREE.UnsignedIntType) });
    this.composer = new EffectComposer(renderer, target);
    this.selective = new SelectiveBloom(scene, camera, fogTexture);
    this.output = new OutputPass();
    this.composer.addPass(new RenderPass(scene, camera));
    this.composer.addPass(this.selective);
    this.composer.addPass(this.output);
    const size = renderer.getSize(new THREE.Vector2());
    this.resize(size.x, size.y);
  }

  tagModel(model: THREE.Group, entity: EntityRenderState, fog: FogSubject): void {
    this.selective?.tagModel(model, entity, fog);
  }

  render(): void {
    if (this.composer) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
  }

  resize(width: number, height: number): void {
    if (!this.composer) return;
    this.composer.setPixelRatio(this.renderer.getPixelRatio());
    this.composer.setSize(width, height);
  }

  dispose(): void {
    this.selective?.dispose();
    this.output?.dispose();
    this.composer?.dispose();
  }
}
