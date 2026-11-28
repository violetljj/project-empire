import * as THREE from 'three';
import { FogState, TEAM_COLOR_MATERIAL_NAME, type EntityRenderState } from '@empire/contracts';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { FXAAShader } from 'three/addons/shaders/FXAAShader.js';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';
import type { FogSubject } from './scenery-fog.js';
import { SsaoGradePass } from './ssao-grade-pass.js';
import { LinkedProgramWarmup } from './linked-program-warmup.js';
import type { GamePreferences } from '../app/game-preferences.js';
import { QUALITY_PROFILES, type QualityProfile } from './perf-governor.js';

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
      // Specular seams may bloom, the diffuse gold pigment itself should stay sharp.
      float glint = smoothstep(.70, 1.55, max(radiance.r, max(radiance.g, radiance.b)));
      radiance *= 1.18 * gold * glint;
    #else
      vec3 emitted = pigment * emission * intensity;
      float peak = max(emitted.r, max(emitted.g, emitted.b));
      vec3 hue = emitted / max(peak, .001);
      // Ruby glass and vermilion silk have low luminance even when lit from within.
      float glow = (.78 + .53*sqrt(min(3., peak))) * smoothstep(.045, .54, peak);
      radiance = alpha * (hue * glow / max(.32, dot(hue, vec3(.2126,.7152,.0722)))
                          + .12 * min(radiance, vec3(2.)) * min(peak, 1.));
    #endif
    gl_FragColor = vec4(radiance / max(1., max(radiance.r,max(radiance.g,radiance.b)) / 4.), 1.);
  }`;

/** Sample the opaque pass for occlusion. Only light-bearing geometry is drawn a second time. */
class SelectiveBloom extends Pass {
  readonly halo = { value: null as THREE.Texture | null };
  private readonly sources = new THREE.Scene();
  private readonly seeds = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
  private readonly bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), .19, .16, .86);
  private readonly bloomQuad = new FullScreenQuad();
  private readonly firstBlur: THREE.ShaderMaterial;
  private readonly unused = new THREE.Material();
  private readonly masks = new Map<string, THREE.ShaderMaterial>();
  private readonly uniforms = {
    beauty: { value: null as THREE.Texture | null }, sceneDepth: { value: null as THREE.DepthTexture | null },
    inverseSize: { value: new THREE.Vector2(1, 1) },
  };
  private readonly fireMeshes = new WeakSet<THREE.Mesh>();
  private flamePrepared = false;
  private readonly oldClear = new THREE.Color();
  private readonly tileSize: THREE.Vector2;

  constructor(private readonly scene: THREE.Scene, private readonly camera: THREE.Camera,
    private readonly fogTex: THREE.DataTexture) {
    super();
    this.needsSwap = false;
    this.sources.matrixWorldAutoUpdate = false;
    this.unused.visible = false;
    // The largest mip uses a 5x5 separable Gaussian. Each side's two adjacent texels
    // can be fetched at their weighted midpoint with bilinear sampling: 3x3 fetches,
    // one draw, same kernel, no horizontal intermediate/round trip through HDR memory.
    const first = this.bloom.separableBlurMaterials[0]!;
    const [center, near, far] = first.uniforms.gaussianCoefficients!.value as [number, number, number];
    const side = near + far, sum = center + 2 * side;
    this.firstBlur = new THREE.ShaderMaterial({
      vertexShader: first.vertexShader, depthTest: false, depthWrite: false, toneMapped: false,
      uniforms: { bright: { value: this.bloom.renderTargetBright.texture } },
      fragmentShader: `uniform sampler2D bright;
        varying vec2 vUv;
        void main() {
          vec2 stepUv = ${((near + 2 * far) / side).toFixed(9)} / vec2(textureSize(bright, 0));
          const float weight[3] = float[3](${(side / sum).toFixed(9)}, ${(center / sum).toFixed(9)}, ${(side / sum).toFixed(9)});
          vec3 total = vec3(0.);
          for (int y = -1; y <= 1; ++y) for (int x = -1; x <= 1; ++x) {
            total += weight[x+1] * weight[y+1] * texture2D(bright, vUv + vec2(x,y)*stepUv).rgb;
          }
          gl_FragColor = vec4(total, 1.);
        }`,
    });
    this.bloom.materialHighPassFilter.uniforms.tDiffuse!.value = this.seeds.texture;
    this.bloom.compositeMaterial.uniforms.bloomRadius!.value = this.bloom.radius;
    this.bloom.renderTargetBright.depthBuffer = false;
    for (const target of this.bloom.renderTargetsHorizontal) target.depthBuffer = false;
    for (const target of this.bloom.renderTargetsVertical) target.depthBuffer = false;
    this.tileSize = new THREE.Vector2(1 / fogTex.image.width, 1 / fogTex.image.height);
    scene.addEventListener('childadded', this.onEffect);
  }

  /** Compile against the seed pass's unlit scene, not the battle scene's light/shadow variant. */
  prepareFlame(compile: (object: THREE.Object3D, scene: THREE.Scene, target: THREE.WebGLRenderTarget) => void): void {
    if (this.flamePrepared) return;
    const geometry = new THREE.IcosahedronGeometry(.15, 0);
    try {
      compile(new THREE.Mesh(geometry, this.mask('flame')), this.sources, this.seeds);
      this.flamePrepared = true;
    } finally {
      geometry.dispose();
    }
  }

  private mask(kind: Source, original?: THREE.MeshStandardMaterial | THREE.MeshBasicMaterial): THREE.ShaderMaterial {
    const pbr = original instanceof THREE.MeshStandardMaterial ? original : undefined;
    const pattern = kind === 'ore' ? pbr?.map : pbr?.emissiveMap;
    const emission = pbr?.emissive ?? original?.color ?? new THREE.Color();
    const intensity = pbr?.emissiveIntensity ?? 1;
    // Flame proxies supply their current pigment and opacity per draw, including recycled puffs.
    const key = kind === 'flame' ? kind : [kind, pattern?.uuid, emission.r, emission.g, emission.b, intensity].join('/');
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
    const flame = mask instanceof THREE.ShaderMaterial && mask.defines.FLAME;
    let proxy: THREE.Mesh | undefined;
    const previous = mesh.onBeforeRender;
    mesh.onBeforeRender = (renderer, scene, camera, geometry, material, group) => {
      previous.call(mesh, renderer, scene, camera, geometry, material, group);
      if (!this.enabled || scene !== this.scene || camera !== this.camera || (fog && fog.state !== FogState.VISIBLE)) return;
      if (flame && !this.isFire(material)) return;
      // Medium/low quality and actors never seen by this camera need no proxy objects.
      if (!proxy) {
        proxy = new THREE.Mesh(mesh.geometry, mask);
        proxy.frustumCulled = false;
        if (flame && mask instanceof THREE.ShaderMaterial) proxy.onBeforeRender = () => {
          const pigment = mesh.material as THREE.MeshBasicMaterial;
          mask.uniforms.alpha!.value = pigment.opacity;
          mask.uniforms.emission!.value.copy(pigment.color);
          mask.uniformsNeedUpdate = true;
        };
      }
      if (proxy.parent) return;
      proxy.matrixWorld.copy(mesh.matrixWorld);
      this.sources.add(proxy);
    };
  }

  tagModel(model: THREE.Group, entity: EntityRenderState, fog: FogSubject): void {
    model.traverse(mesh => {
      if (!(mesh instanceof THREE.Mesh)) return;
      const slot = (mat: THREE.Material): THREE.Material => {
        if (!(mat instanceof THREE.MeshStandardMaterial) || mat.name.startsWith(TEAM_COLOR_MATERIAL_NAME)) return this.unused;
        if ((entity.defId === 'gold_mine' || entity.defId === 'rich_gold_mine') && /hardware|ore|gold|electrum|metal/i.test(mat.name)) {
          return this.mask('ore', mat);
        }
        if (entity.kind === 'building' && mat.emissive.r > mat.emissive.b &&
            mat.emissiveIntensity * mat.emissive.r > .025) {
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
    if (this.fireMeshes.has(child) || !this.isFire(mat)) return;
    this.fireMeshes.add(child);
    this.follow(child, this.mask('flame', mat));
  };

  private isFire(mat: THREE.Material | THREE.Material[]): mat is THREE.MeshBasicMaterial {
    if (!(mat instanceof THREE.MeshBasicMaterial) || !mat.transparent) return false;
    const pigment = mat.color.getHex();
    return pigment === 0xffa32e || pigment === 0xf6641c || pigment === 0xff7737;
  }

  override setSize(width: number, height: number): void {
    const scale = Math.min(0.5, 640 / width, 420 / height);
    const w = Math.max(1, Math.round(width * scale)), h = Math.max(1, Math.round(height * scale));
    this.seeds.setSize(w, h);
    this.bloom.setSize(w, h);
    this.uniforms.inverseSize.value.set(1 / w, 1 / h);
  }

  private drawBloom(renderer: THREE.WebGLRenderer): void {
    const { renderTargetBright, renderTargetsHorizontal, renderTargetsVertical, separableBlurMaterials } = this.bloom;
    const draw = (material: THREE.Material, to: THREE.WebGLRenderTarget) => {
      this.bloomQuad.material = material;
      renderer.setRenderTarget(to);
      this.bloomQuad.render(renderer);
    };
    // Opaque, full-target triangles; only the sparse seed pass requires a clear.
    draw(this.bloom.materialHighPassFilter, renderTargetBright);
    draw(this.firstBlur, renderTargetsVertical[0]!);
    for (let i = 1; i < renderTargetsVertical.length; i++) {
      const blur = separableBlurMaterials[i]!;
      const direction = blur.uniforms.direction!.value as THREE.Vector2;
      blur.uniforms.colorTexture!.value = renderTargetsVertical[i - 1]!.texture;
      direction.set(1, 0);
      draw(blur, renderTargetsHorizontal[i]!);
      blur.uniforms.colorTexture!.value = renderTargetsHorizontal[i]!.texture;
      direction.set(0, 1);
      draw(blur, renderTargetsVertical[i]!);
    }
    draw(this.bloom.compositeMaterial, renderTargetsHorizontal[0]!);
  }

  override render(renderer: THREE.WebGLRenderer, _write: THREE.WebGLRenderTarget, read: THREE.WebGLRenderTarget): void {
    // Leave both scene attachments in read. The grading pass consumes the original depth and adds this halo.
    this.halo.value = this.sources.children.length ? this.bloom.renderTargetsHorizontal[0]!.texture : null;
    if (!this.halo.value) return;
    this.uniforms.beauty.value = read.texture;
    this.uniforms.sceneDepth.value = read.depthTexture;
    const autoClear = renderer.autoClear, alpha = renderer.getClearAlpha();
    renderer.getClearColor(this.oldClear);
    renderer.autoClear = false;
    renderer.setRenderTarget(this.seeds);
    renderer.setClearColor(0, 0);
    renderer.clear(true, false, false);
    renderer.render(this.sources, this.camera);
    // Transient, private draw proxies. Object3D.clear() spreads and splices this array per lamp.
    for (const proxy of this.sources.children) proxy.parent = null;
    this.sources.children.length = 0;
    this.drawBloom(renderer);
    renderer.setClearColor(this.oldClear, alpha);
    renderer.autoClear = autoClear;
  }

  override dispose(): void {
    this.scene.removeEventListener('childadded', this.onEffect);
    for (const mask of this.masks.values()) mask.dispose();
    this.firstBlur.dispose();
    this.bloomQuad.dispose();
    this.bloom.materialHighPassFilter.dispose();
    this.bloom.dispose();
    this.seeds.dispose();
    this.unused.dispose();
  }
}

/** Present a smaller region of the existing HDR buffer on the entire canvas. */
class ReliefOutput extends Pass {
  private readonly uniforms;
  readonly material: THREE.ShaderMaterial;
  private readonly quad: FullScreenQuad;

  constructor(camera: THREE.Camera, focus: THREE.Vector3, vision: THREE.DataTexture, fullyVisible: THREE.IUniform<boolean>) {
    super();
    this.enabled = this.needsSwap = false;
    this.uniforms = { beauty: { value: null as THREE.Texture | null }, depth: { value: null as THREE.DepthTexture | null },
      region: { value: new THREE.Vector2(1, 1) }, vision: { value: vision }, fullyVisible, focus: { value: focus },
      invProjection: { value: camera.projectionMatrixInverse }, viewToWorld: { value: camera.matrixWorld } };
    this.material = new THREE.ShaderMaterial({
      name: 'Upscaled battlefield grade', uniforms: this.uniforms, depthTest: false, depthWrite: false,
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: `varying vec2 vUv;
        uniform vec2 region;
        uniform sampler2D beauty, depth, vision;
        uniform mat4 invProjection, viewToWorld;
        uniform vec3 focus;
        uniform bool fullyVisible;
        void main() {
          vec2 size = vec2(textureSize(beauty, 0));
          vec2 sampleUv = clamp(vUv * region, .5 / size, region - .5 / size);
          vec4 base = texture2D(beauty, sampleUv);
          float d = texture2D(depth, sampleUv).r;
          gl_FragColor = base;
          if (d < .9999) {
            // Unproject using full-screen coordinates: the reduced region still covers the whole camera.
            vec4 p = invProjection * vec4(vUv * 2. - 1., d * 2. - 1., 1.);
            vec2 fogUv = (viewToWorld * p).xz / (p.w * vec2(textureSize(vision, 0)));
            vec4 edge = texture2D(vision, fogUv);
            float vis = any(lessThan(fogUv, vec2(0.))) || any(greaterThanEqual(fogUv, vec2(1.))) ? 0. :
              fullyVisible ? 1. : smoothstep(.14, .88, edge.b) * smoothstep(.16, .58, edge.a);
            float light = max(0., dot(base.rgb, vec3(.2126,.7152,.0722)));
            float tone = light / (.52 + light);
            float peak = max(base.r, max(base.g, base.b));
            float chroma = (peak - min(base.r, min(base.g,base.b))) / max(.02, peak);
            float mids = smoothstep(.08,.38,tone) * (1. - smoothstep(.72,.96,tone));
            vec3 color = mix(vec3(light), base.rgb, 1. + .08 * mids * (1. - chroma));
            color *= mix(vec3(.90,.955,1.075), vec3(1.035,1.01,.97), smoothstep(.10,.62,tone));
            color *= .97 + .32 * smoothstep(.12,.60,tone) - .24 * smoothstep(.68,.98,tone);
            float focusDepth = dot(viewToWorld[3].xyz - focus, viewToWorld[2].xyz);
            float haze = .075 * smoothstep(1., 24., -p.z / p.w - focusDepth);
            color = mix(color, mix(vec3(.22,.42,.68), vec3(1.06,.95,.76), smoothstep(.26,.80,tone)) * (.25+.72*light), haze);
            vec2 edgeUv = vUv * 2. - 1.;
            color *= 1. - .032 * smoothstep(.34,1.74,dot(edgeUv,edgeUv));
            gl_FragColor.rgb = mix(base.rgb, max(color, vec3(0.)), vis);
          }
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    this.quad = new FullScreenQuad(this.material);
  }

  override render(renderer: THREE.WebGLRenderer, _write: THREE.WebGLRenderTarget, read: THREE.WebGLRenderTarget): void {
    this.uniforms.beauty.value = read.texture;
    this.uniforms.depth.value = read.depthTexture;
    this.uniforms.region.value.set(read.viewport.z / read.width, read.viewport.w / read.height);
    const autoClear = renderer.autoClear;
    renderer.autoClear = false;
    renderer.setRenderTarget(null);
    this.quad.render(renderer);
    renderer.autoClear = autoClear;
  }

  override dispose(): void { this.material.dispose(); this.quad.dispose(); }
}

export class PostFx {
  private linkedPrograms?: LinkedProgramWarmup;
  private composerEnabled = true;
  private maxMsaaSamples = 0;
  private readonly sun?: THREE.DirectionalLight;
  private readonly composer?: EffectComposer;
  private readonly selective?: SelectiveBloom;
  private readonly grade?: SsaoGradePass;
  private readonly relief?: ReliefOutput;
  private reliefProgramReady = false;
  private renderScale = 1;
  private baseSsao = false;
  private readonly view = new THREE.Matrix4();
  private readonly projection = new THREE.Matrix4();
  private readonly drawingSize = new THREE.Vector2();
  private readonly presentMaterial = new THREE.ShaderMaterial({
    name: 'Dialog battlefield backdrop', toneMapped: false, depthTest: false, depthWrite: false,
    uniforms: { frame: { value: null as THREE.FramebufferTexture | null } },
    vertexShader: 'void main() { gl_Position = vec4(position.xy, 0., 1.); }',
    // The framebuffer already contains display-encoded, graded light. Replay those exact pixels.
    fragmentShader: 'uniform sampler2D frame; void main() { gl_FragColor = texelFetch(frame, ivec2(gl_FragCoord.xy), 0); }',
  });
  private readonly presentQuad = new FullScreenQuad(this.presentMaterial);
  private displayAA?: THREE.ShaderMaterial;
  private backdrop?: THREE.FramebufferTexture;
  private fogVersion = -1;
  private modalOpen = false;
  private nextCapture = 0;

  constructor(private readonly renderer: THREE.WebGLRenderer, private readonly scene: THREE.Scene,
    private readonly camera: THREE.Camera, focus: THREE.Vector3, private readonly fogTexture: THREE.DataTexture,
    fullyVisible: THREE.IUniform<boolean>) {
    this.sun = scene.children.find((light): light is THREE.DirectionalLight =>
      light instanceof THREE.DirectionalLight && light.castShadow);
    if (!renderer.extensions.has('EXT_color_buffer_float')) return;
    // Canvas MSAA does not cover offscreen passes. Keep rooflines and grass tips antialiased.
    const gl = renderer.getContext() as WebGL2RenderingContext;
    const counts: Int32Array = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES);
    // WebGL can round this request up if the driver only offers 4 samples for RGBA16F.
    const samples = (counts[0] ?? 0) >= 2 ? 2 : 0;
    this.maxMsaaSamples = samples;
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType,
      samples,
      depthTexture: new THREE.DepthTexture(1, 1, THREE.UnsignedIntType) });
    this.composer = new EffectComposer(renderer, target);
    this.composer.setPixelRatio(1); // resize() supplies integer framebuffer dimensions.
    this.selective = new SelectiveBloom(scene, camera, fogTexture);
    this.grade = new SsaoGradePass(camera, focus, fogTexture, this.selective.halo, fullyVisible);
    this.grade.needsSwap = false; // Screen output needs only one full-resolution MSAA beauty/depth buffer.
    this.composer.addPass(new RenderPass(scene, camera));
    this.composer.addPass(this.selective);
    this.composer.addPass(this.grade);
    this.relief = new ReliefOutput(camera, focus, fogTexture, fullyVisible);
    this.composer.addPass(this.relief);
  }

  applyGraphicsQuality(quality: GamePreferences['graphicsQuality']): void {
    this.applyProfile(QUALITY_PROFILES[quality]);
  }

  applyProfile(profile: QualityProfile, allowRebuild = true): void {
    this.renderScale = profile.renderScale;
    if (allowRebuild) this.baseSsao = profile.ssao;
    if (this.selective) {
      this.selective.enabled = profile.bloom;
      if (!profile.bloom) this.selective.halo.value = null;
    }
    if (this.grade && this.relief) {
      this.relief.enabled = this.renderScale < 1 || (this.baseSsao && !profile.ssao);
      this.grade.enabled = !this.relief.enabled;
    }
    if (!allowRebuild) {
      // Disabling SsaoGradePass through setAoEnabled disposes its AO surface.
      // Skip that entire pass while under pressure and keep its GPU storage for recovery.
      this.updateBeautyViewport();
      return;
    }
    const nativeDpr = typeof window !== 'undefined' ? (window.devicePixelRatio || 1) : 1;
    const ratio = Math.max(0.5, Math.min(nativeDpr, profile.maxPixelRatio));
    this.composerEnabled = profile.composer;
    this.renderer.setPixelRatio(ratio);
    this.renderer.shadowMap.enabled = profile.shadowSize > 0;
    if (this.sun) {
      this.sun.castShadow = profile.shadowSize > 0;
      if (profile.shadowRadius > 0) this.sun.shadow.radius = profile.shadowRadius;
      const target = this.sun.shadow;
      const size = Math.min(profile.shadowSize, this.renderer.capabilities.maxTextureSize);
      if (!size || target.mapSize.x !== size) {
        target.map?.dispose();
        target.map = null;
        if (size) target.mapSize.set(size, size);
      }
      this.renderer.shadowMap.needsUpdate = true;
    }
    if (this.composer) {
      const nextSamples = profile.msaa ? this.maxMsaaSamples : 0;
      for (const rt of [this.composer.renderTarget1, this.composer.renderTarget2]) {
        if (rt.samples !== nextSamples) {
          rt.samples = nextSamples;
          rt.dispose();
        }
      }
    }
    // No float target (or no multisampled RGBA16F): keep the normal display pass,
    // including its original ACES/sRGB encoding, and smooth its final edges on demand.
    if (profile.msaa && this.maxMsaaSamples === 0) {
      this.displayAA ??= new THREE.ShaderMaterial({
        name: 'Display edge AA', toneMapped: false, depthTest: false, depthWrite: false,
        vertexShader: FXAAShader.vertexShader, fragmentShader: FXAAShader.fragmentShader,
        uniforms: { tDiffuse: this.presentMaterial.uniforms.frame!, resolution: { value: new THREE.Vector2() } },
      });
      this.presentQuad.material = this.displayAA;
    } else if (this.displayAA) {
      this.presentQuad.material = this.presentMaterial;
      this.displayAA.dispose();
      this.displayAA = undefined;
    }
    this.grade?.setAoEnabled(profile.ssao);
    const size = this.renderer.getSize(this.drawingSize);
    this.resize(size.x, size.y);
    if (this.selective?.enabled && this.composerEnabled) {
      this.selective.prepareFlame((object, scene, target) => this.compilePass(object, scene, target));
    }
  }

  tagModel(model: THREE.Group, entity: EntityRenderState, fog: FogSubject): void {
    this.selective?.tagModel(model, entity, fog);
  }

  /** Queue imminent variants with the same lights and output encoding as their first real draw. */
  compileBeauty(object: THREE.Object3D): void {
    if (this.relief && !this.reliefProgramReady) {
      const warmup = new THREE.Mesh(new THREE.BufferGeometry(), this.relief.material);
      this.compilePass(warmup, new THREE.Scene(), null);
      warmup.geometry.dispose();
      this.reliefProgramReady = true;
    }
    const beauty = this.composerEnabled && this.composer ? this.composer.readBuffer : null;
    this.compilePass(object, this.scene, beauty);
  }

  /** Three r175 only selects per-material clipping planes in its real draw path.
   * Exercise that path behind the loading curtain, with the battlefield's program keys. */
  prewarmFoundation(probe: THREE.Object3D, clipped: boolean): void {
    if (!clipped) { this.compileBeauty(probe); return; }
    const renderer = this.renderer, shadow = renderer.shadowMap, stage = new THREE.Scene();
    stage.matrixWorldAutoUpdate = false;
    stage.fog = this.scene.fog;
    stage.environment = this.scene.environment;
    this.scene.traverseVisible(light => { if (light instanceof THREE.Light) stage.children.push(light); });
    probe.updateWorldMatrix(true, true);
    stage.children.push(probe); // Borrow lights and probes without changing scene ownership.
    const hdr = this.composerEnabled && this.composer ? new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType }) : null;
    const target = renderer.getRenderTarget(), face = renderer.getActiveCubeFace(), mip = renderer.getActiveMipmapLevel();
    const scissor = renderer.getScissor(new THREE.Vector4()), scissorTest = renderer.getScissorTest();
    const clear = renderer.autoClear, autoShadow = shadow.autoUpdate, needsShadow = shadow.needsUpdate;
    try {
      renderer.setRenderTarget(hdr); // Direct-output profiles use the canvas' sRGB/tone-mapping variant.
      if (!hdr) { renderer.setScissor(0, 0, 1, 1); renderer.setScissorTest(true); }
      renderer.autoClear = shadow.autoUpdate = shadow.needsUpdate = false;
      renderer.render(stage, this.camera);
      stage.children.length = 0;
      renderer.render(stage, this.camera); // Restore Three's global clipping count before the next compile().
    } finally {
      renderer.autoClear = clear;
      shadow.autoUpdate = autoShadow;
      shadow.needsUpdate = needsShadow;
      if (!hdr) { renderer.setScissor(scissor); renderer.setScissorTest(scissorTest); }
      renderer.setRenderTarget(target, face, mip);
      hdr?.dispose();
    }
  }

  /** Link the incoming model with the battlefield light, fog and HDR variants while its fallback stays live. */
  prepareStream(model: THREE.Object3D): () => boolean {
    return this.preparePrograms(model, true);
  }

  /** Without a nonblocking link probe the corpse keeps its normal material as it sinks. */
  prepareFade(model: THREE.Object3D): () => boolean {
    return this.preparePrograms(model, false);
  }

  private preparePrograms(model: THREE.Object3D, drawWithoutProbe: boolean): () => boolean {
    const gl = this.renderer.getContext(), parallel = gl.getExtension('KHR_parallel_shader_compile');
    if (!parallel) return () => drawWithoutProbe;
    const materials = this.compilePass(model, this.scene, this.composerEnabled && this.composer ? this.composer.readBuffer : null);
    const programs = new Set<THREE.WebGLProgram>();
    for (const mat of materials) {
      // Transparent double-sided materials link separate back and front programs.
      const props = this.renderer.properties.get(mat) as { programs?: Map<string, THREE.WebGLProgram> };
      if (props.programs) for (const program of props.programs.values()) programs.add(program);
    }
    return () => {
      for (const program of programs) {
        if (program.program && !gl.getProgramParameter(program.program, parallel.COMPLETION_STATUS_KHR)) return false;
        programs.delete(program);
      }
      return true;
    };
  }

  private compilePass(object: THREE.Object3D, scene: THREE.Scene, target: THREE.WebGLRenderTarget | null): Set<THREE.Material> {
    const renderer = this.renderer;
    const previous = renderer.getRenderTarget();
    const face = renderer.getActiveCubeFace(), mip = renderer.getActiveMipmapLevel();
    const programs = renderer.info.programs, first = programs?.length ?? 0;
    let materials: Set<THREE.Material>;
    try {
      if (previous !== target) renderer.setRenderTarget(target);
      materials = renderer.compile(object, this.camera, scene);
    } finally {
      if (previous !== target) renderer.setRenderTarget(previous, face, mip);
    }
    if (programs && programs.length > first) {
      (this.linkedPrograms ??= new LinkedProgramWarmup(renderer.getContext())).enqueue(programs, first);
    }
    return materials;
  }

  /** A blurred dialog presents live snapshots between full world draws. The HUD remains native. */
  presentCached(modalOpen: boolean): boolean {
    if (modalOpen !== this.modalOpen) {
      this.modalOpen = modalOpen;
      this.nextCapture = 0;
      this.renderer.shadowMap.needsUpdate = true;
    }
    if (!modalOpen || !this.backdrop || performance.now() >= this.nextCapture ||
        this.fogVersion !== this.fogTexture.version || !this.view.equals(this.camera.matrixWorld) ||
        !this.projection.equals(this.camera.projectionMatrix)) return false;
    this.presentDisplayFrame();
    return true;
  }

  private presentDisplayFrame(): void {
    const autoClear = this.renderer.autoClear;
    this.renderer.autoClear = false;
    this.presentQuad.render(this.renderer);
    this.renderer.autoClear = autoClear;
  }

  render(): void {
    if (this.composer && this.composerEnabled) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
    if (!this.modalOpen && !this.displayAA) return;
    if (!this.backdrop) {
      this.renderer.getDrawingBufferSize(this.drawingSize);
      this.backdrop = new THREE.FramebufferTexture(this.drawingSize.x, this.drawingSize.y);
      if (this.displayAA) {
        this.backdrop.minFilter = this.backdrop.magFilter = THREE.LinearFilter;
        this.displayAA.uniforms.resolution!.value.set(1 / this.drawingSize.x, 1 / this.drawingSize.y);
      }
      this.presentMaterial.uniforms.frame!.value = this.backdrop;
    }
    this.renderer.copyFramebufferToTexture(this.backdrop);
    if (this.displayAA) this.presentDisplayFrame();
    if (!this.modalOpen) return;
    this.nextCapture = performance.now() + 1000 / 15;
    this.fogVersion = this.fogTexture.version;
    this.view.copy(this.camera.matrixWorld);
    this.projection.copy(this.camera.projectionMatrix);
  }

  resize(width: number, height: number): void {
    const scale = this.composerEnabled ? this.renderer.getPixelRatio() : 0;
    this.composer?.setSize(Math.max(1, Math.floor(width * scale)), Math.max(1, Math.floor(height * scale)));
    this.updateBeautyViewport();
    this.backdrop?.dispose();
    this.backdrop = undefined;
    this.presentMaterial.uniforms.frame!.value = null;
    this.nextCapture = 0;
  }

  private updateBeautyViewport(): void {
    const target = this.composer?.readBuffer;
    if (!target) return;
    const w = Math.max(1, Math.round(target.width * this.renderScale));
    const h = Math.max(1, Math.round(target.height * this.renderScale));
    target.viewport.set(0, 0, w, h);
    target.scissor.copy(target.viewport);
    target.scissorTest = this.renderScale < 1;
  }

  dispose(): void {
    this.linkedPrograms?.dispose();
    this.backdrop?.dispose();
    this.presentMaterial.dispose();
    this.displayAA?.dispose();
    this.presentQuad.dispose();
    this.selective?.dispose();
    this.grade?.dispose();
    this.relief?.dispose();
    this.composer?.dispose();
  }
}
