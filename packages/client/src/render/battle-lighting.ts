import * as THREE from 'three';
import { SIM_TICK_MS } from '@empire/contracts';
import { getScenePalette, onScenePaletteChange, type ScenePalette } from './scene-palette.js';

export const BATTLE_SUN_OFFSET = new THREE.Vector3(-39, 33, 25);
export const BATTLE_SUN_COLOR = 0xffecce;
export const BATTLE_SKY_COLOR = 0x82b2e8;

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
        vec3 zenith = vec3(.12,.30,.68) + vec3(.045,.102,.196) * rayleigh;
        vec3 horizon = mix(vec3(.70,.79,.89), vec3(1.40,1.02,.59), smoothstep(-.45,.82,mu));
        vec3 lowSky = mix(vec3(.39,.60,.91), horizon, exp(-8.5 * height));
        vec3 sky = mix(zenith, lowSky, exp(-3.1 * height));
        vec3 ground = mix(vec3(.13,.12,.075), vec3(.30,.255,.15), smoothstep(-.9,-.08,dir.y));
        sky = mix(ground, sky, smoothstep(-.16,.02,dir.y));

        // Forward haze survives rough mips. The resolvable solar disc gives polished metal a sharp catchlight.
        float sun = max(mu, 0.);
        sky += vec3(2.15,1.64,.94) * pow(sun, 14.);
        sky += vec3(4.1,3.35,2.29) * pow(sun, 222.);
        sky += vec3(20.5,17.8,13.1) * smoothstep(.9987, .99982, sun);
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
  private readonly sun = new THREE.DirectionalLight(BATTLE_SUN_COLOR, 3.48);
  private readonly sky: THREE.HemisphereLight;
  private readonly sunAxis = BATTLE_SUN_OFFSET.clone().normalize();
  private readonly right = new THREE.Vector3().crossVectors(THREE.Object3D.DEFAULT_UP, this.sunAxis).normalize();
  private readonly up = new THREE.Vector3().crossVectors(this.sunAxis, this.right);
  private readonly viewRight = new THREE.Vector3();
  private readonly groundUp = new THREE.Vector3();
  private readonly viewBack = new THREE.Vector3();
  private readonly snappedTarget = new THREE.Vector3();
  private lastShadowTime = -Infinity;
  private lastSnapshotTime = -Infinity;
  private readonly backdrop: THREE.CanvasTexture;
  private readonly paper = document.createElement('canvas');
  private readonly unsubscribe: () => void;
  private readonly environment: THREE.WebGLRenderTarget | null;

  constructor(private readonly scene: THREE.Scene, private readonly renderer: THREE.WebGLRenderer) {
    this.paper.width = 640;
    this.paper.height = 400;
    this.backdrop = new THREE.CanvasTexture(this.paper);
    this.backdrop.colorSpace = THREE.SRGBColorSpace;
    this.paintBackdrop(getScenePalette());
    this.unsubscribe = onScenePaletteChange((palette) => this.paintBackdrop(palette));
    scene.background = this.backdrop;

    this.environment = renderer.extensions.has('EXT_color_buffer_float') ? bakeSky(renderer, this.sunAxis) : null;
    scene.environment = this.environment?.texture ?? null;
    scene.environmentIntensity = 0.54;
    this.sky = new THREE.HemisphereLight(BATTLE_SKY_COLOR, 0x483b28, this.environment ? 0.36 : 0.84);
    const rim = new THREE.DirectionalLight(0x9bc9ff, 0.38);
    rim.position.set(30, 22, -38);
    this.sun.castShadow = true;
    renderer.shadowMap.type = THREE.PCFShadowMap; // This kernel honours shadow.radius in texels.
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = true;
    const resolution = Math.min(2048, renderer.capabilities.maxTextureSize);
    this.sun.shadow.mapSize.set(resolution, resolution);
    this.sun.shadow.bias = -0.00009;
    this.sun.shadow.intensity = 1;
    this.sun.shadow.radius = 1.75;
    scene.add(this.sky, rim, this.sun, this.sun.target);
  }

  tintDaylight(sun: THREE.Color, sky: THREE.Color): void {
    this.sun.color.copy(sun);
    this.sky.color.copy(sky);
  }

  /** Project the visible ground rectangle into the sun's axes and allow headroom for tall roofs. */
  frame(camera: THREE.OrthographicCamera, target: THREE.Vector3): void {
    this.viewRight.setFromMatrixColumn(camera.matrixWorld, 0);
    this.groundUp.setFromMatrixColumn(camera.matrixWorld, 1);
    this.viewBack.setFromMatrixColumn(camera.matrixWorld, 2);
    this.groundUp.addScaledVector(this.viewBack, -this.groundUp.y / this.viewBack.y);
    const spanX = this.shadowExtent(this.right, camera), spanY = this.shadowExtent(this.up, camera);
    const depth = this.shadowExtent(this.sunAxis, camera) + 2;
    const shadow = this.sun.shadow.camera;
    if (shadow.right !== spanX || shadow.top !== spanY || shadow.far !== 2 * depth) {
      shadow.left = -spanX; shadow.right = spanX;
      shadow.bottom = -spanY; shadow.top = spanY;
      shadow.near = 1; shadow.far = 2 * depth;
      shadow.updateProjectionMatrix();
      this.renderer.shadowMap.needsUpdate = true;
    }
    const texelX = 2 * spanX / this.sun.shadow.mapSize.x, texelY = 2 * spanY / this.sun.shadow.mapSize.y;
    this.sun.shadow.normalBias = .008 + .54 * Math.max(texelX, texelY);
    const x = target.dot(this.right), y = target.dot(this.up);
    this.snappedTarget.copy(target)
      .addScaledVector(this.right, Math.round(x / texelX) * texelX - x)
      .addScaledVector(this.up, Math.round(y / texelY) * texelY - y);
    // A regular 20 Hz snapshot already refreshes moving casters. Only fill gaps between snapshots.
    const now = performance.now();
    const animationDue = now - this.lastSnapshotTime > 1.5 * SIM_TICK_MS && now - this.lastShadowTime >= 1000 / 30;
    if (animationDue || !this.sun.target.position.equals(this.snappedTarget)) {
      this.renderer.shadowMap.needsUpdate = true;
    }
    // The reflection and bloom proxy scenes have no shadow-casting lights, so only the beauty pass consumes this flag.
    if (this.renderer.shadowMap.needsUpdate) this.lastShadowTime = now;
    this.sun.target.position.copy(this.snappedTarget);
    this.sun.position.copy(this.sun.target.position).addScaledVector(this.sunAxis, depth);
  }

  invalidateShadows(): void {
    this.lastSnapshotTime = performance.now();
    this.renderer.shadowMap.needsUpdate = true;
  }

  private shadowExtent(axis: THREE.Vector3, camera: THREE.OrthographicCamera): number {
    // At strategic zoom a highland wonder and its crown can sit at the very edge of the view.
    const headroom = 7 + THREE.MathUtils.clamp(camera.top - 22, 0, 2.5);
    return Math.ceil(camera.right * Math.abs(axis.dot(this.viewRight)) + camera.top * Math.abs(axis.dot(this.groundUp))
      + headroom * Math.abs(axis.dot(this.viewBack) / this.viewBack.y) + 2);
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
    this.scene.environment = null;
    this.environment?.dispose();
    this.sun.shadow.dispose();
    this.backdrop.dispose();
  }
}
