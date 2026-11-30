import * as THREE from 'three';
import { daylightPalette, getScenePalette, onScenePaletteChange, type ScenePalette } from './scene-palette.js';
import { installSoftShadowFilter } from './soft-shadows.js';
import { withShadowProxies } from './shadow-proxy.js';
import { StaticShadowCache } from './static-shadow-cache.js';

export const BATTLE_SUN_OFFSET = new THREE.Vector3(-39, 29, 25);
export const BATTLE_SUN_COLOR = daylightPalette.sun;
export const BATTLE_SKY_COLOR = daylightPalette.sky;
const PAN_REFRESH_MS = 180;
const MOVEMENT_REFRESH_MS = 160;
const PAN_LIMIT_SQ = 20;

/** Bake linear sky radiance once, independently of the theme's painted backdrop. */
function bakeSky(renderer: THREE.WebGLRenderer, sunDirection: THREE.Vector3): THREE.WebGLRenderTarget {
  const skyScene = new THREE.Scene();
  const shell = new THREE.BoxGeometry(8, 8, 8);
  const sky = new THREE.ShaderMaterial({
    uniforms: { sunDirection: { value: sunDirection.clone().normalize() } },
    side: THREE.BackSide, depthWrite: false, toneMapped: false,
    vertexShader: `varying vec3 skyRay;
      void main() {
        skyRay = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }`,
    fragmentShader: `uniform vec3 sunDirection;
      varying vec3 skyRay;
      void main() {
        vec3 dir = normalize(skyRay);
        float mu = dot(dir, sunDirection), height = max(dir.y, 0.);
        float rayleigh = .75 * (1. + mu * mu);
        vec3 zenith = vec3(.15,.25,.40) + vec3(.04,.07,.12) * rayleigh;
        vec3 horizon = mix(vec3(.67,.74,.80), vec3(1.10,.91,.69), smoothstep(-.35,.82,mu));
        vec3 lowSky = mix(vec3(.43,.56,.70), horizon, exp(-7.5 * height));
        vec3 sky = mix(zenith, lowSky, exp(-2.9 * height));
        // Broad luminance bands remain visible in polished metal at lower ambient radiance.
        vec2 cloudP = dir.xz / (height + .22);
        float cloud = sin(cloudP.x * 2.1 + sin(cloudP.y * 1.7)) * cos(cloudP.y * 1.9 - cloudP.x * .8);
        float cloudBand = smoothstep(.15, .82, .5 + .5 * cloud) * smoothstep(.04, .28, height) * (1. - smoothstep(.55, .92, height));
        vec3 cloudLit = mix(vec3(.52,.59,.67), vec3(1.21,1.06,.87), smoothstep(-.2, .75, mu));
        sky = mix(sky, cloudLit, cloudBand * .46);
        vec3 ground = mix(vec3(.11,.10,.065), vec3(.34,.28,.17), smoothstep(-.9,-.06,dir.y));
        sky = mix(ground, sky, smoothstep(-.14,.02,dir.y));

        // The shadow-casting sun already supplies the direct specular lobe. Keep
        // its reflected disc broad and dim enough for a hammered edge to read.
        float sun = max(mu, 0.);
        sky += vec3(.64,.52,.36) * pow(sun, 16.);
        sky += vec3(1.06,.92,.70) * pow(sun, 96.);
        sky += vec3(2.36,2.06,1.58) * smoothstep(.996, .9996, sun);
        // Subtle cool opposite-sky rim band keeps shaded armor bevels legible.
        float antiSun = max(-mu, 0.);
        sky += vec3(.17,.24,.32) * pow(antiSun, 4.) * smoothstep(.05, .45, height);
        gl_FragColor = vec4(sky, 1.);
      }`,
  });
  skyScene.add(new THREE.Mesh(shell, sky));
  const baker = new THREE.PMREMGenerator(renderer);
  try {
    return baker.fromScene(skyScene, 0, 0.1, 16, { size: 128 });
  } finally {
    baker.dispose();
    shell.dispose();
    sky.dispose();
  }
}

export class BattleLighting {
  private readonly sun = new THREE.DirectionalLight(BATTLE_SUN_COLOR, 3.10);
  private readonly sky: THREE.HemisphereLight;
  private readonly sunAxis = BATTLE_SUN_OFFSET.clone().normalize();
  private readonly right = new THREE.Vector3().crossVectors(THREE.Object3D.DEFAULT_UP, this.sunAxis).normalize();
  private readonly up = new THREE.Vector3().crossVectors(this.sunAxis, this.right);
  private readonly viewRight = new THREE.Vector3();
  private readonly groundUp = new THREE.Vector3();
  private readonly viewBack = new THREE.Vector3();
  private readonly lastViewTarget = new THREE.Vector3();
  private readonly captureTarget = new THREE.Vector3();
  private readonly shadowAnchor = new THREE.Vector3();
  private lastShadowTime = -Infinity;
  private lastPanTime = -Infinity;
  private panSamples = 0;
  private shadowIntervalMs = 120;
  private shadowRadius = 3.1;
  private shadowDirty = true;
  private movingCasters = false;
  private readonly backdrop: THREE.CanvasTexture;
  private readonly paper = document.createElement('canvas');
  private readonly unsubscribe: () => void;
  private readonly environment: THREE.WebGLRenderTarget | null;
  private readonly cache: StaticShadowCache;
  private unbindShadows?: () => void;
  private readonly bindShadowProxies = () => {
    this.unbindShadows?.();
    this.cache.reset();
    this.unbindShadows = withShadowProxies(this.renderer.shadowMap, this.cache.render);
  };

  constructor(private readonly scene: THREE.Scene, private readonly renderer: THREE.WebGLRenderer) {
    this.paper.width = 640;
    this.paper.height = 400;
    this.backdrop = new THREE.CanvasTexture(this.paper);
    this.backdrop.colorSpace = THREE.SRGBColorSpace;
    this.paintBackdrop(getScenePalette());
    this.unsubscribe = onScenePaletteChange((palette) => this.paintBackdrop(palette));
    scene.background = this.backdrop;

    installSoftShadowFilter();
    this.environment = renderer.extensions.has('EXT_color_buffer_float') ? bakeSky(renderer, this.sunAxis) : null;
    scene.environment = this.environment?.texture ?? null;
    // Image-based specular was the main source of the glossy, plastic sheen on roofs,
    // stone and soldiers. Keep it as a soft sky tint; the hemisphere restores the diffuse fill.
    scene.environmentIntensity = 0.42;
    // Less flat ambient and a cool sky fill on the camera-right faces: warm key against cool
    // fill models roofs, walls and soldiers instead of a uniform midday wash.
    this.sky = new THREE.HemisphereLight(BATTLE_SKY_COLOR, daylightPalette.earth, this.environment ? 0.70 : 0.94);
    const rim = new THREE.DirectionalLight(daylightPalette.rim, 0.36);
    rim.position.set(30, 22, -38);
    this.sun.position.copy(BATTLE_SUN_OFFSET);
    this.sun.castShadow = true;
    this.cache = new StaticShadowCache(renderer, scene, this.sun, true);
    this.bindShadowProxies();
    renderer.domElement?.addEventListener('webglcontextrestored', this.bindShadowProxies);
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = true;
    const resolution = Math.min(2048, renderer.capabilities.maxTextureSize);
    this.sun.shadow.mapSize.set(resolution, resolution);
    this.sun.shadow.bias = -0.00011;
    this.sun.shadow.intensity = 0.76;
    this.sun.shadow.radius = 3.1;
    scene.add(this.sky, rim, this.sun, this.sun.target);
  }

  tintDaylight(sun: THREE.Color, sky: THREE.Color): void {
    this.sun.color.copy(sun);
    this.sky.color.copy(sky);
  }

  setShadowConfig(intervalMs: number, radius: number): void {
    this.shadowIntervalMs = Math.max(16, intervalMs);
    if (radius > 0) this.shadowRadius = radius;
  }

  /** Project the visible ground rectangle into the sun's axes and allow headroom for tall roofs. */
  frame(camera: THREE.OrthographicCamera, target: THREE.Vector3, visibleUnits = 0): void {
    if (!this.renderer.shadowMap.enabled || !this.sun.castShadow) return;
    // The sign selects the compact PCF kernel through the existing light uniform.
    // Tier transitions require neither a render target nor a shader recompile.
    const crowded = visibleUnits >= 96;
    this.sun.shadow.radius = this.shadowIntervalMs >= 160 || crowded ? -this.shadowRadius : this.shadowRadius;
    this.viewRight.setFromMatrixColumn(camera.matrixWorld, 0);
    this.groundUp.setFromMatrixColumn(camera.matrixWorld, 1);
    this.viewBack.setFromMatrixColumn(camera.matrixWorld, 2);
    this.groundUp.addScaledVector(this.viewBack, -this.groundUp.y / this.viewBack.y);
    const spanX = this.shadowExtent(this.right, camera), spanY = this.shadowExtent(this.up, camera);
    const depth = this.shadowExtent(this.sunAxis, camera) + 2;
    const shadow = this.sun.shadow.camera;
    const fitChanged = shadow.right !== spanX || shadow.top !== spanY || shadow.far !== 2 * depth;
    const now = performance.now();
    if (!target.equals(this.lastViewTarget)) {
      // Pointer samples can be separated by several render frames on a high-refresh display.
      this.panSamples = now - this.lastPanTime < PAN_REFRESH_MS ? Math.min(3, this.panSamples + 1) : 1;
      this.lastPanTime = now;
      this.lastViewTarget.copy(target);
    }
    const panning = this.panSamples === 3 && now - this.lastPanTime < PAN_REFRESH_MS;
    const interval = Math.max(this.shadowIntervalMs, panning ? PAN_REFRESH_MS : 0, crowded ? 230 : 0);
    const panSquared = this.captureTarget.distanceToSquared(target);
    const elapsed = now - this.lastShadowTime;
    const cadenceDue = (this.shadowDirty || panSquared > 0) && elapsed >= interval ||
      this.movingCasters && elapsed >= Math.max(interval, MOVEMENT_REFRESH_MS);
    const leavesGuard = this.shadowAnchor.distanceToSquared(target) > PAN_LIMIT_SQ;
    if (!this.renderer.shadowMap.needsUpdate && !fitChanged && !leavesGuard && panSquared <= PAN_LIMIT_SQ && !cadenceDue) return;

    // Keep the light, projection and captured map in the same texel space between renders.
    if (fitChanged) {
      shadow.left = -spanX; shadow.right = spanX;
      shadow.bottom = -spanY; shadow.top = spanY;
      shadow.near = 1; shadow.far = 2 * depth;
      shadow.updateProjectionMatrix();
    }
    const texelX = 2 * spanX / this.sun.shadow.mapSize.x, texelY = 2 * spanY / this.sun.shadow.mapSize.y;
    this.sun.shadow.normalBias = .006 + .34 * Math.max(texelX, texelY);
    if (fitChanged || leavesGuard) {
      // shadowExtent retains six tiles of padding. Keep cached texel coordinates
      // fixed during small pans and move the sun only when the camera uses the guard.
      const x = target.dot(this.right), y = target.dot(this.up);
      this.sun.target.position.copy(target)
        .addScaledVector(this.right, Math.round(x / texelX) * texelX - x)
        .addScaledVector(this.up, Math.round(y / texelY) * texelY - y);
      this.sun.position.copy(this.sun.target.position).addScaledVector(this.sunAxis, depth);
      this.sun.target.updateMatrixWorld();
      this.sun.updateMatrixWorld();
      this.shadowAnchor.copy(target);
      this.cache.invalidateProjection();
    }
    this.captureTarget.copy(target);
    this.lastShadowTime = now;
    this.shadowDirty = false;
    this.movingCasters = false;
    this.renderer.shadowMap.needsUpdate = true;
  }

  invalidateShadows(): void {
    this.shadowDirty = true;
  }

  getShadowCacheStats(): ReturnType<StaticShadowCache['getStats']> { return this.cache.getStats(); }

  invalidateMovingShadows(): void {
    this.movingCasters = true;
  }

  private shadowExtent(axis: THREE.Vector3, camera: THREE.OrthographicCamera): number {
    // At strategic zoom a highland wonder and its crown can sit at the very edge of the view.
    const headroom = 7 + THREE.MathUtils.clamp(camera.top - 22, 0, 2.5);
    return Math.ceil(camera.right * Math.abs(axis.dot(this.viewRight)) + camera.top * Math.abs(axis.dot(this.groundUp))
      + headroom * Math.abs(axis.dot(this.viewBack) / this.viewBack.y) + 6);
  }

  /** Radial wash behind the island; recoloured whenever the UI theme changes. */
  private paintBackdrop(palette: ScenePalette): void {
    const ctx = this.paper.getContext('2d')!;
    const wash = ctx.createRadialGradient(286, 148, 12, 292, 158, 405);
    wash.addColorStop(0, palette.backdrop[0]);
    wash.addColorStop(0.52, palette.backdrop[1]);
    wash.addColorStop(1, palette.backdrop[2]);
    ctx.fillStyle = wash;
    ctx.fillRect(0, 0, this.paper.width, this.paper.height);
    this.backdrop.needsUpdate = true;
  }

  dispose(): void {
    this.unsubscribe();
    this.renderer.domElement?.removeEventListener('webglcontextrestored', this.bindShadowProxies);
    this.unbindShadows?.();
    this.cache.dispose();
    this.scene.environment = null;
    this.environment?.dispose();
    this.sun.shadow.dispose();
    this.backdrop.dispose();
  }
}
