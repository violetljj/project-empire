import * as THREE from 'three';
import { FogState, TEAM_COLOR_MATERIAL_NAME, type EntityRenderState } from '@empire/contracts';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';
import type { FogSubject } from './scenery-fog.js';

type Source = 'ore' | 'lamp' | 'flame';
const seedVertex = /* glsl */ `
  uniform mat3 uvTransform;
  varying vec2 vUv, vGround;
  #if defined(FLAME) && defined(USE_INSTANCING)
    attribute float effectAlpha;
    varying vec3 vEmission;
    varying float vAlpha;
  #endif
  void main() {
    vUv = (uvTransform * vec3(uv, 1.)).xy;
    vec4 local = vec4(position, 1.);
    #ifdef USE_INSTANCING
      local = instanceMatrix * local;
      #ifdef FLAME
        vAlpha = effectAlpha;
        #ifdef USE_INSTANCING_COLOR
          vEmission = instanceColor;
        #else
          vEmission = vec3(1.);
        #endif
      #endif
    #endif
    vec4 world = modelMatrix * local;
    vGround = world.xz;
    gl_Position = projectionMatrix * viewMatrix * world;
  }`;
const seedFragment = /* glsl */ `
  uniform sampler2D beauty, sceneDepth, fogTex, pattern;
  uniform vec2 inverseSize, tileSize;
  uniform vec3 emission;
  uniform float intensity, alpha;
  varying vec2 vUv, vGround;
  #ifdef BATCH_FIRE
    varying vec3 vEmission;
    varying float vAlpha;
  #endif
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
      #ifdef BATCH_FIRE
        vec3 emitted = vEmission;
        float opacity = vAlpha;
      #else
        vec3 emitted = pigment * emission * intensity;
        float opacity = alpha;
      #endif
      float peak = max(emitted.r, max(emitted.g, emitted.b));
      vec3 hue = emitted / max(peak, .001);
      // Ruby glass and vermilion silk have low luminance even when lit from within.
      float glow = (.78 + .53*sqrt(min(3., peak))) * smoothstep(.045, .54, peak);
      radiance = opacity * (hue * glow / max(.32, dot(hue, vec3(.2126,.7152,.0722)))
                          + .12 * min(radiance, vec3(2.)) * min(peak, 1.));
    #endif
    gl_FragColor = vec4(radiance / max(1., max(radiance.r,max(radiance.g,radiance.b)) / 4.), 1.);
  }`;

type Hook = { mesh: THREE.Mesh; capture: THREE.Mesh['onBeforeRender']; previous: THREE.Mesh['onBeforeRender'] };
type Tag = { object: THREE.Group | THREE.Mesh; gold: boolean; fog?: FogSubject; hooks?: Hook[] };

function surface(name: string): THREE.WebGLRenderTarget {
  const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
  // Retain existing capture/profiler labels for the fullscreen chain.
  target.texture.name = name === 'seeds' ? 'SelectiveBloom.seeds' : 'UnrealBloomPass.' + name;
  return target;
}

/** One sparse seed draw, followed by two reductions and a tent-filter reconstruction. */
export class SelectiveBloom extends Pass {
  readonly halo = { value: null as THREE.Texture | null };
  private readonly sources = new THREE.Scene();
  private readonly seeds = surface('seeds');
  private readonly bright = surface('bright');
  private readonly bloom = { renderTargetsVertical: [surface('wide')], renderTargetsHorizontal: [surface('halo')] } as const;
  private readonly quad = new FullScreenQuad();
  private readonly filters: THREE.ShaderMaterial[];
  private readonly unused = new THREE.Material();
  private readonly masks = new Map<string, THREE.ShaderMaterial>();
  private readonly uniforms = {
    beauty: { value: null as THREE.Texture | null }, sceneDepth: { value: null as THREE.DepthTexture | null },
    inverseSize: { value: new THREE.Vector2(1, 1) },
  };
  // A streamed entity owns its registration. Quality changes can revisit live entities without
  // keeping despawned models, geometries or fog subjects alive for the duration of a match.
  private readonly tags = new WeakMap<THREE.Object3D, Tag>();
  private readonly entries = new Set<WeakRef<Tag>>();
  private additions = 0;
  private flamePrepared = false;
  private readonly oldClear = new THREE.Color();
  private readonly tileSize: THREE.Vector2;

  constructor(private readonly scene: THREE.Scene, private readonly camera: THREE.Camera,
    private readonly fogTex: THREE.DataTexture) {
    super();
    this.enabled = this.needsSwap = false;
    this.sources.matrixWorldAutoUpdate = false;
    this.unused.visible = false;
    this.tileSize = new THREE.Vector2(1 / fogTex.image.width, 1 / fogTex.image.height);
    const filter = (input: THREE.Texture, body: string) => new THREE.ShaderMaterial({
      uniforms: { inputTex: { value: input }, fine: { value: this.bright.texture } },
      vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }',
      fragmentShader: `uniform sampler2D inputTex, fine;
        varying vec2 vUv;
        void main(){
          vec2 stepUv = 1. / vec2(textureSize(inputTex, 0));
          ${body}
        }`,
      toneMapped: false, depthTest: false, depthWrite: false,
    });
    this.filters = [
      filter(this.seeds.texture, `
        vec3 color = texture2D(inputTex, vUv).rgb;
        float light = dot(color, vec3(.2126,.7152,.0722));
        gl_FragColor = vec4(color * smoothstep(.72, .92, light), 1.);`),
      filter(this.bright.texture, `
        vec2 d = stepUv * 1.5;
        vec3 sum = texture2D(inputTex, vUv + d).rgb + texture2D(inputTex, vUv - d).rgb;
        sum += texture2D(inputTex, vUv + vec2(d.x,-d.y)).rgb + texture2D(inputTex, vUv + vec2(-d.x,d.y)).rgb;
        gl_FragColor = vec4(.25 * sum, 1.);`),
      filter(this.bloom.renderTargetsVertical[0].texture, `
        vec2 d = stepUv * 1.25;
        vec3 sum = texture2D(inputTex, vUv + vec2(d.x,0.)).rgb + texture2D(inputTex, vUv - vec2(d.x,0.)).rgb;
        sum += texture2D(inputTex, vUv + vec2(0.,d.y)).rgb + texture2D(inputTex, vUv - vec2(0.,d.y)).rgb;
        gl_FragColor = vec4(.075 * sum + .13 * texture2D(fine, vUv).rgb, 1.);`),
    ];
  }

  /** Compile against the seed pass's unlit scene, not the battle scene's light/shadow variant. */
  prepareFlame(compile: (object: THREE.Object3D, scene: THREE.Scene, target: THREE.WebGLRenderTarget) => void): void {
    if (this.flamePrepared) return;
    const geometry = new THREE.IcosahedronGeometry(.15, 0);
    try {
      const sample = new THREE.Mesh(geometry, this.mask('flame'));
      // Compile the legacy puff and pooled per-instance pigment/opacity variants in the same warm-up.
      geometry.setAttribute('effectAlpha', new THREE.InstancedBufferAttribute(new Float32Array([1]), 1));
      const batch = new THREE.InstancedMesh(geometry, this.mask('flame', undefined, true), 1);
      batch.setColorAt(0, new THREE.Color(0xffa32e));
      sample.add(batch);
      for (const filter of this.filters) sample.add(new THREE.Mesh(geometry, filter));
      try { compile(sample, this.sources, this.seeds); } finally { sample.clear(); batch.dispose(); }
      this.flamePrepared = true;
    } finally {
      geometry.dispose();
    }
  }

  private mask(kind: Source, original?: THREE.MeshStandardMaterial | THREE.MeshBasicMaterial, instanced = false): THREE.ShaderMaterial {
    const pbr = original instanceof THREE.MeshStandardMaterial ? original : undefined;
    const pattern = kind === 'ore' ? pbr?.map : pbr?.emissiveMap;
    const emission = pbr?.emissive ?? original?.color ?? new THREE.Color();
    const intensity = pbr?.emissiveIntensity ?? 1;
    // Flame proxies supply their current pigment and opacity per draw, including recycled puffs.
    const key = kind === 'flame' ? (instanced ? 'batch-fire' : kind) : [kind, pattern?.uuid, emission.r, emission.g, emission.b, intensity].join('/');
    let material = this.masks.get(key);
    if (!material) {
      pattern?.updateMatrix();
      material = new THREE.ShaderMaterial({
        defines: { [kind.toUpperCase()]: 1, ...(pattern ? { PATTERN: 1 } : {}), ...(instanced ? { BATCH_FIRE: 1 } : {}) },
        uniforms: { ...this.uniforms, fogTex: { value: this.fogTex }, tileSize: { value: this.tileSize },
          pattern: { value: pattern ?? null }, uvTransform: { value: pattern?.matrix ?? new THREE.Matrix3() },
          emission: { value: emission.clone() }, intensity: { value: intensity }, alpha: { value: 1 } },
        vertexShader: seedVertex, fragmentShader: seedFragment, depthTest: false, depthWrite: false,
      });
      this.masks.set(key, material);
    }
    return material;
  }

  setActive(active: boolean): void {
    if (this.enabled === active) return;
    this.enabled = active;
    for (const ref of this.entries) {
      const tag = ref.deref();
      if (!tag) this.entries.delete(ref);
      else if (active) this.install(tag);
      else this.detach(tag);
    }
    if (active) {
      this.scene.addEventListener('childadded', this.onEffect);
      // Some live fire batches may have joined while all seed work was disabled.
      for (const child of this.scene.children) this.tagFire(child);
    } else {
      this.scene.removeEventListener('childadded', this.onEffect);
      this.clearSources();
      this.halo.value = null;
    }
  }

  private register(tag: Tag): void {
    this.tags.set(tag.object, tag);
    this.entries.add(new WeakRef(tag));
    if (++this.additions % 256 === 0) {
      for (const ref of this.entries) if (!ref.deref()) this.entries.delete(ref);
    }
    if (this.enabled) this.install(tag);
  }

  tagModel(model: THREE.Group, entity: EntityRenderState, fog: FogSubject): void {
    const gold = entity.defId === 'gold_mine' || entity.defId === 'rich_gold_mine';
    if ((!gold && entity.kind !== 'building') || this.tags.has(model)) return;
    this.register({ object: model, gold, fog });
  }

  private readonly onEffect = ({ child }: { child: THREE.Object3D }): void => this.tagFire(child);

  private tagFire(child: THREE.Object3D): void {
    if (!(child instanceof THREE.Mesh) || this.tags.has(child)) return;
    if (child instanceof THREE.InstancedMesh ? child.name !== 'VFX flame' :
        !(child.geometry instanceof THREE.IcosahedronGeometry && this.isFire(child.material))) return;
    this.register({ object: child, gold: false });
  }

  private isFire(mat: THREE.Material | THREE.Material[]): mat is THREE.MeshBasicMaterial {
    if (!(mat instanceof THREE.MeshBasicMaterial) || !mat.transparent) return false;
    const pigment = mat.color.getHex();
    return pigment === 0xffa32e || pigment === 0xf6641c || pigment === 0xff7737;
  }

  private install(tag: Tag): void {
    if (tag.hooks) {
      for (const hook of tag.hooks) {
        hook.previous = hook.mesh.onBeforeRender;
        hook.mesh.onBeforeRender = hook.capture;
      }
      return;
    }
    tag.hooks = [];
    const { object, fog, gold } = tag;
    if (object instanceof THREE.Mesh) {
      this.follow(tag, object, this.mask('flame', undefined, object instanceof THREE.InstancedMesh), true);
      return;
    }
    const slot = (mat: THREE.Material): THREE.Material => {
      if (!(mat instanceof THREE.MeshStandardMaterial) || mat.name.startsWith(TEAM_COLOR_MATERIAL_NAME)) return this.unused;
      if (gold) return /hardware|ore|gold|electrum|metal/i.test(mat.name) ? this.mask('ore', mat) : this.unused;
      return mat.emissive.r > mat.emissive.b && mat.emissiveIntensity * mat.emissive.r > .025
        ? this.mask('lamp', mat) : this.unused;
    };
    object.traverse(mesh => {
      if (!(mesh instanceof THREE.Mesh)) return;
      const mask = Array.isArray(mesh.material) ? mesh.material.map(slot) : slot(mesh.material);
      if (Array.isArray(mask) ? mask.some(m => m !== this.unused) : mask !== this.unused) this.follow(tag, mesh, mask, false, fog);
    });
  }

  private follow(tag: Tag, mesh: THREE.Mesh, mask: THREE.Material | THREE.Material[], flame: boolean, fog?: FogSubject): void {
    const batch = mesh instanceof THREE.InstancedMesh ? mesh : undefined;
    const proxy = batch ? new THREE.InstancedMesh(mesh.geometry, mask, 0) : new THREE.Mesh(mesh.geometry, mask);
    proxy.frustumCulled = false;
    if (batch && proxy instanceof THREE.InstancedMesh) {
      proxy.instanceMatrix = batch.instanceMatrix;
      proxy.instanceColor = batch.instanceColor;
    } else if (flame && mask instanceof THREE.ShaderMaterial) {
      proxy.onBeforeRender = () => {
        const pigment = mesh.material as THREE.MeshBasicMaterial;
        mask.uniforms.alpha!.value = pigment.opacity;
        mask.uniforms.emission!.value.copy(pigment.color);
        mask.uniformsNeedUpdate = true;
      };
    }
    const hook: Hook = { mesh, previous: mesh.onBeforeRender, capture: (renderer, scene, camera, geometry, material, group) => {
      hook.previous.call(mesh, renderer, scene, camera, geometry, material, group);
      if (scene !== this.scene || camera !== this.camera || proxy.parent || (fog && fog.state !== FogState.VISIBLE)) return;
      if (batch && proxy instanceof THREE.InstancedMesh) {
        if (!batch.count) return;
        proxy.count = batch.count;
        proxy.instanceColor = batch.instanceColor;
      } else if (flame && !this.isFire(material)) return;
      proxy.matrixWorld.copy(mesh.matrixWorld);
      this.sources.add(proxy);
    } };
    mesh.onBeforeRender = hook.capture;
    tag.hooks!.push(hook);
  }

  private detach(tag: Tag): void {
    if (!tag.hooks) return;
    for (const hook of tag.hooks) if (hook.mesh.onBeforeRender === hook.capture) hook.mesh.onBeforeRender = hook.previous;
  }

  override setSize(width: number, height: number): void {
    const scale = Math.min(.5, 640 / width, 420 / height);
    const w = Math.max(1, Math.round(width * scale)), h = Math.max(1, Math.round(height * scale));
    const w2 = Math.ceil(w / 2), h2 = Math.ceil(h / 2);
    this.seeds.setSize(w, h);
    this.bright.setSize(w2, h2);
    this.bloom.renderTargetsVertical[0].setSize(Math.ceil(w2 / 2), Math.ceil(h2 / 2));
    this.bloom.renderTargetsHorizontal[0].setSize(w2, h2);
    this.uniforms.inverseSize.value.set(1 / w, 1 / h);
  }

  private draw(renderer: THREE.WebGLRenderer, filter: number, target: THREE.WebGLRenderTarget): void {
    this.quad.material = this.filters[filter]!;
    renderer.setRenderTarget(target);
    this.quad.render(renderer);
  }

  private clearSources(): void {
    const children = this.sources.children;
    for (let i = 0; i < children.length; i++) children[i]!.parent = null;
    children.length = 0;
  }

  override render(renderer: THREE.WebGLRenderer, _write: THREE.WebGLRenderTarget, read: THREE.WebGLRenderTarget): void {
    this.halo.value = this.sources.children.length ? this.bloom.renderTargetsHorizontal[0].texture : null;
    if (!this.halo.value) return;
    this.uniforms.beauty.value = read.texture;
    this.uniforms.sceneDepth.value = read.depthTexture;
    const autoClear = renderer.autoClear, alpha = renderer.getClearAlpha();
    renderer.getClearColor(this.oldClear);
    renderer.autoClear = false;
    try {
      renderer.setRenderTarget(this.seeds);
      renderer.setClearColor(0, 0);
      renderer.clear(true, false, false);
      renderer.render(this.sources, this.camera);
      this.draw(renderer, 0, this.bright);
      this.draw(renderer, 1, this.bloom.renderTargetsVertical[0]);
      this.draw(renderer, 2, this.bloom.renderTargetsHorizontal[0]);
    } finally {
      this.clearSources();
      renderer.setClearColor(this.oldClear, alpha);
      renderer.autoClear = autoClear;
    }
  }

  override dispose(): void {
    this.setActive(false);
    for (const ref of this.entries) {
      const tag = ref.deref();
      if (tag) this.tags.delete(tag.object);
    }
    this.entries.clear();
    for (const mask of this.masks.values()) mask.dispose();
    this.masks.clear();
    for (const filter of this.filters) filter.dispose();
    this.quad.dispose();
    this.seeds.dispose();
    this.bright.dispose();
    this.bloom.renderTargetsVertical[0].dispose();
    this.bloom.renderTargetsHorizontal[0].dispose();
    this.unused.dispose();
  }
}
