import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { SelectiveBloom } from './selective-bloom.js';
import { FXAAShader } from 'three/addons/shaders/FXAAShader.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import type { FogSubject } from './scenery-fog.js';
import { SsaoGradePass, ReliefOutput } from './ssao-grade-pass.js';
import { LinkedProgramWarmup } from './linked-program-warmup.js';
import { OpeningShadowPrograms } from './opening-shadow-programs.js';
import { SurfaceMaterialPool } from './surface-material-pool.js';
import { EntitySurface } from './entity-death-fx.js';
import { ScenerySurface } from './scenery-surface.js';
import type { GamePreferences } from '../app/game-preferences.js';
import { QUALITY_PROFILES, type QualityProfile } from './perf-governor.js';

// The compositor already samples HDR beauty at native resolution. Share a little
// coverage across a high-contrast edge in the current fragment quad, before the
// grade, without another texture tap, target, resolve or fullscreen draw.
const reliefEdgeShader = /* glsl */ `
  uniform bool reliefEdgeAA;
  vec3 reliefCoverage(vec3 center) {
    vec3 dx = dFdx(center), dy = dFdy(center);
    float contrastX = abs(dot(dx, lumaWeight)), contrastY = abs(dot(dy, lumaWeight));
    bool alongX = contrastX >= contrastY;
    float threshold = .025 + .12 * dot(center, lumaWeight);
    float coverage = .24 * clamp(3. * (max(contrastX, contrastY) - threshold), 0., 1.);
    int lane = (alongX ? int(gl_FragCoord.x) : int(gl_FragCoord.y)) & 1;
    return max(vec3(0.), center + (lane == 0 ? coverage : -coverage) * (alongX ? dx : dy));
  }
`;

export class PostFx {
  private linkedPrograms?: LinkedProgramWarmup;
  private readonly streamShadows = new OpeningShadowPrograms();
  private readonly streamSurfaces = new SurfaceMaterialPool();
  private readonly clipStage = new THREE.Scene();
  private readonly depthTarget = new THREE.WebGLRenderTarget(1, 1);
  private composerEnabled = true;
  private effectsFailed = false;
  private maxMsaaSamples = 0;
  private readonly sun?: THREE.DirectionalLight;
  private readonly composer?: EffectComposer;
  private readonly selective?: SelectiveBloom;
  private readonly grade?: SsaoGradePass;
  private readonly relief?: ReliefOutput;
  private readonly reliefEdgeAA = { value: false };
  private reliefProgramReady = false;
  private renderScale = 1;
  private useSpareBeauty = false;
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
    // RenderPass/grade never swap. The composer's spare attachment can serve adaptive frames
    // without multisample resolves; switching back preserves the full quality buffer and depth.
    this.composer.writeBuffer.samples = 0;
    this.composer.setPixelRatio(1); // resize() supplies integer framebuffer dimensions.
    this.selective = new SelectiveBloom(scene, camera, fogTexture);
    this.grade = new SsaoGradePass(camera, focus, fogTexture, this.selective.halo, fullyVisible);
    this.grade.needsSwap = false; // Screen output needs only one full-resolution MSAA beauty/depth buffer.
    this.composer.addPass(new RenderPass(scene, camera));
    this.composer.addPass(this.selective);
    this.composer.addPass(this.grade);
    this.relief = new ReliefOutput(camera, focus, fogTexture, fullyVisible);
    const relief = this.relief.material;
    relief.uniforms.reliefEdgeAA = this.reliefEdgeAA;
    relief.fragmentShader = relief.fragmentShader
      .replace('vec4 gradeScene() {', `${reliefEdgeShader}\nvec4 gradeScene() {`)
      .replace(`#ifdef CONTACT
      vec2 uv = vUv;
    #else
      vec2 halfPixel = .5 / vec2(textureSize(beauty, 0));
      vec2 uv = clamp(vUv * region, halfPixel, region - halfPixel);
    #endif
    vec4 base = texture2D(beauty, uv);
    float depth = texture2D(sceneDepth, uv).r;`, `vec4 base;
      float depth;
      if (reliefEdgeAA) {
        ivec2 pixel = ivec2(gl_FragCoord.xy);
        base = texelFetch(beauty, pixel, 0);
        base.rgb = reliefCoverage(base.rgb);
        depth = texelFetch(sceneDepth, pixel, 0).r;
      } else {
        vec2 halfPixel = .5 / vec2(textureSize(beauty, 0));
        vec2 uv = clamp(vUv * region, halfPixel, region - halfPixel);
        base = texture2D(beauty, uv);
        depth = texture2D(sceneDepth, uv).r;
      }`);
    if (camera instanceof THREE.OrthographicCamera) {
      // The relief depth transform is affine for the isometric camera.
      relief.fragmentShader = relief.fragmentShader.replace(
        `vec4 view = invProjection * vec4(vUv * 2. - 1., depth * 2. - 1., 1.);
      vec3 p = view.xyz / view.w;`,
        'vec3 p = viewPosition(vUv, depth);',
      );
    }
    this.composer.addPass(this.relief);
  }

  applyGraphicsQuality(quality: GamePreferences['graphicsQuality']): void {
    this.applyProfile(QUALITY_PROFILES[quality]);
  }

  applyProfile(profile: QualityProfile, allowRebuild = true): void {
    if (allowRebuild) {
      this.effectsFailed = false;
      delete this.renderer.domElement.dataset.postFxFault;
    }
    this.renderScale = profile.renderScale;
    this.selective?.setActive(profile.composer && profile.bloom);
    if (this.grade && this.relief) {
      this.relief.enabled = !profile.ssao || this.renderScale < 1;
      this.grade.enabled = !this.relief.enabled;
      this.reliefEdgeAA.value = profile.composer && profile.msaa && this.relief.enabled && this.renderScale === 1;
    }
    // Base High/Ultra keeps its allocated multisample buffer ready for recovery.
    this.useSpareBeauty = Boolean(!allowRebuild && !profile.ssao && this.composer?.readBuffer.samples);
    if (!allowRebuild) {
      if (this.displayAA) this.presentQuad.material = this.reliefEdgeAA.value ? this.presentMaterial : this.displayAA;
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
      const nextSamples = profile.msaa && profile.ssao ? this.maxMsaaSamples : 0;
      const target = this.composer.readBuffer;
      if (target.samples !== nextSamples) {
        target.samples = nextSamples;
        target.dispose();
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
      this.presentQuad.material = this.reliefEdgeAA.value ? this.presentMaterial : this.displayAA;
    } else if (this.displayAA) {
      this.presentQuad.material = this.presentMaterial;
      this.displayAA.dispose();
      this.displayAA = undefined;
    }
    if (!profile.ssao) this.grade?.releaseContact();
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
    this.compileBeautyVariants(object);
  }

  private beautyTarget(): THREE.WebGLRenderTarget | null {
    if (this.effectsFailed || !this.composerEnabled || !this.composer) return null;
    return this.useSpareBeauty ? this.composer.writeBuffer : this.composer.readBuffer;
  }

  /** Use the live clipping key without drawing the probe or reflecting its program on the render thread. */
  prewarmFoundation(probe: THREE.Object3D, clipped: boolean): void {
    if (!clipped) this.compileBeauty(probe);
    else this.withClipping(1, () => this.compilePass(probe, this.scene, this.beautyTarget()));
  }

  private withClipping<T>(planes: number, compile: () => T): T {
    if (!planes) return compile();
    const renderer = this.renderer;
    const original = renderer.clippingPlanes, clear = renderer.autoClear, reset = renderer.info.autoReset;
    try {
      renderer.clippingPlanes = Array.from({ length: planes }, () => new THREE.Plane());
      renderer.autoClear = renderer.info.autoReset = false;
      // Three r175's compile() reads the clip count set by the last render.
      renderer.render(this.clipStage, this.camera);
      return compile();
    } finally {
      renderer.clippingPlanes = original;
      try { renderer.render(this.clipStage, this.camera); }
      finally { renderer.autoClear = clear; renderer.info.autoReset = reset; }
    }
  }

  /** Link the incoming model with the battlefield light, fog and HDR variants while its fallback stays live. */
  prepareStream(model: THREE.Object3D): () => boolean {
    return this.preparePrograms(model, true, true);
  }

  /** Without a nonblocking link probe the corpse keeps its normal material as it sinks. */
  prepareFade(model: THREE.Object3D): () => boolean {
    return this.preparePrograms(model, false);
  }

  private preparePrograms(model: THREE.Object3D, drawWithoutProbe: boolean, shadow = false): () => boolean {
    const warmup = this.linkedPrograms ??= new LinkedProgramWarmup(this.renderer.getContext());
    if (!warmup.canPoll) return () => drawWithoutProbe;
    const materials = this.compileBeautyVariants(model);
    if (shadow) {
      let kind: 'unit' | 'building' | undefined;
      model.traverse(object => {
        const candidate = object.userData.shaderWarmupKind;
        if (candidate === 'unit' || candidate === 'building') kind = candidate;
      });
      const beauty = (root: THREE.Object3D) => {
        for (const ink of this.compileBeautyVariants(root)) materials.add(ink);
      };
      const depth = (root: THREE.Object3D, planes: number) => {
        for (const ink of this.withClipping(planes, () => this.compilePass(root, this.scene, this.depthTarget))) materials.add(ink);
      };
      if (kind === 'unit') {
        const fade = new EntitySurface(model, this.streamSurfaces);
        try { fade.prepareFade(beauty); }
        finally { fade.dispose(); }
      }
      const castsShadow = this.renderer.shadowMap.enabled;
      if (castsShadow) this.streamShadows.prepare(model, depth);
      const fog = (model as THREE.Object3D & { fog?: FogSubject }).fog;
      if (kind === 'building' && fog) {
        // The candidate is linked before its lifecycle applies construction progress.
        const construction = new ScenerySurface(fog, this.streamSurfaces);
        try {
          construction.setClipPlane(new THREE.Plane(new THREE.Vector3(0, -1, 0)));
          beauty(model);
          if (castsShadow) this.streamShadows.prepare(model, depth);
        } finally { construction.dispose(); }
      }
    }
    const programs = new Set<THREE.WebGLProgram>();
    for (const mat of materials) {
      // Transparent double-sided materials link separate back and front programs.
      const props = this.renderer.properties.get(mat) as { programs?: Map<string, THREE.WebGLProgram> };
      if (props.programs) for (const program of props.programs.values()) programs.add(program);
    }
    warmup.enqueue(programs);
    return () => warmup.ready(programs);
  }

  private compileBeautyVariants(model: THREE.Object3D): Set<THREE.Material> {
    const target = this.beautyTarget();
    const stages = new Map<number, THREE.Group>();
    model.traverse(object => {
      if (!(object instanceof THREE.Mesh)) return;
      for (const ink of Array.isArray(object.material) ? object.material : [object.material]) {
        const planes = ink.clippingPlanes?.length ?? 0;
        if (!planes) continue;
        let stage = stages.get(planes);
        if (!stage) stages.set(planes, stage = new THREE.Group());
        const probe = object.clone(false);
        probe.material = ink;
        stage.add(probe);
      }
    });
    if (!stages.size) return this.compilePass(model, this.scene, target);
    const solid = new THREE.Group();
    model.traverse(object => {
      if (object instanceof THREE.Mesh) {
        for (const ink of Array.isArray(object.material) ? object.material : [object.material]) {
          if (ink.clippingPlanes?.length) continue;
          const probe = object.clone(false);
          probe.material = ink;
          solid.add(probe);
        }
      } else if (object instanceof THREE.Sprite || object instanceof THREE.Points || object instanceof THREE.Line) {
        solid.add(object.clone(false));
      }
    });
    if (solid.children.length) stages.set(0, solid);
    const materials = new Set<THREE.Material>();
    for (const [planes, stage] of stages) {
      try {
        for (const ink of this.withClipping(planes, () => this.compilePass(stage, this.scene, target))) materials.add(ink);
      } finally {
        for (const probe of stage.children) if (probe instanceof THREE.InstancedMesh) probe.dispose();
      }
    }
    return materials;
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
    if (this.effectsFailed || !modalOpen || !this.backdrop || performance.now() >= this.nextCapture ||
        this.fogVersion !== this.fogTexture.version || !this.view.equals(this.camera.matrixWorld) ||
        !this.projection.equals(this.camera.projectionMatrix)) return false;
    try {
      this.presentDisplayFrame();
      return true;
    } catch (error) {
      this.fallbackToDirectDraw(error, this.renderer.autoClear);
      return false;
    }
  }

  private presentDisplayFrame(): void {
    const autoClear = this.renderer.autoClear;
    this.renderer.autoClear = false;
    try { this.presentQuad.render(this.renderer); }
    finally { this.renderer.autoClear = autoClear; }
  }

  render(): void {
    const composer = !this.effectsFailed && this.composerEnabled ? this.composer : undefined;
    if (!composer) this.renderer.render(this.scene, this.camera);
    if (this.effectsFailed) return;
    const autoClear = this.renderer.autoClear;
    try {
      if (composer) {
        if (this.useSpareBeauty) {
          composer.swapBuffers();
          try { composer.render(); } finally { composer.swapBuffers(); }
        } else composer.render();
      }
      this.captureDisplayFrame();
    } catch (error) {
      this.fallbackToDirectDraw(error, autoClear);
      this.renderer.render(this.scene, this.camera);
    }
  }

  private fallbackToDirectDraw(error: unknown, autoClear: boolean): void {
    this.effectsFailed = true;
    this.renderer.autoClear = autoClear;
    this.renderer.setRenderTarget(null);
    this.renderer.domElement.dataset.postFxFault = (error instanceof Error ? error.stack ?? error.message : String(error)).slice(0, 1200);
    console.warn('Battlefield post-processing stopped. Drawing directly to the canvas.', error);
  }

  private captureDisplayFrame(): void {
    const applyDisplayAA = this.displayAA && this.presentQuad.material === this.displayAA;
    if (!this.modalOpen && !applyDisplayAA) return;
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
    if (applyDisplayAA) this.presentDisplayFrame();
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
    const spare = this.composer!.writeBuffer;
    spare.viewport.copy(target.viewport);
    spare.scissor.copy(target.scissor);
    spare.scissorTest = target.scissorTest;
  }

  dispose(): void {
    this.linkedPrograms?.dispose();
    this.streamShadows.dispose();
    this.streamSurfaces.dispose();
    this.depthTarget.dispose();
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
