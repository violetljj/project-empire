import * as THREE from 'three';
import { getScenePalette, onScenePaletteChange, type ScenePalette } from './scene-palette.js';

export const BATTLE_SUN_OFFSET = new THREE.Vector3(-40, 31, 25);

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
        vec3 sky = mix(vec3(1.05,.82,.56), vec3(.15,.35,.77), smoothstep(0., .90, dir.y));
        sky = mix(vec3(.115,.137,.084), sky, smoothstep(-.30, .12, dir.y));
        float cosine = max(dot(dir, sunDirection), 0.);
        // Broad sky around the sun reads on bronze and the narrower disc on polished steel.
        sky += vec3(1.72,1.03,.51) * pow(cosine, 18.);
        sky += vec3(11.,8.8,5.6) * smoothstep(.994, .9996, cosine);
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
  private readonly sun = new THREE.DirectionalLight(0xffd79e, 3.15);
  private readonly sunAxis = BATTLE_SUN_OFFSET.clone().normalize();
  private readonly right = new THREE.Vector3().crossVectors(THREE.Object3D.DEFAULT_UP, this.sunAxis).normalize();
  private readonly up = new THREE.Vector3().crossVectors(this.sunAxis, this.right);
  private readonly viewRight = new THREE.Vector3();
  private readonly groundUp = new THREE.Vector3();
  private readonly viewBack = new THREE.Vector3();
  private readonly backdrop: THREE.CanvasTexture;
  private readonly paper = document.createElement('canvas');
  private readonly unsubscribe: () => void;
  private readonly environment: THREE.WebGLRenderTarget | null;

  constructor(private readonly scene: THREE.Scene, renderer: THREE.WebGLRenderer) {
    this.paper.width = 640;
    this.paper.height = 400;
    this.backdrop = new THREE.CanvasTexture(this.paper);
    this.backdrop.colorSpace = THREE.SRGBColorSpace;
    this.paintBackdrop(getScenePalette());
    this.unsubscribe = onScenePaletteChange((palette) => this.paintBackdrop(palette));
    scene.background = this.backdrop;

    this.environment = renderer.extensions.has('EXT_color_buffer_float') ? bakeSky(renderer, this.sunAxis) : null;
    scene.environment = this.environment?.texture ?? null;
    scene.environmentIntensity = 0.48;
    const sky = new THREE.HemisphereLight(0x7ca6d8, 0x362d22, this.environment ? 0.34 : 0.78);
    const rim = new THREE.DirectionalLight(0x9bc4ee, 0.28);
    rim.position.set(30, 22, -38);
    this.sun.castShadow = true;
    renderer.shadowMap.type = THREE.PCFShadowMap; // This kernel honours shadow.radius in texels.
    const resolution = Math.min(4096, renderer.capabilities.maxTextureSize);
    this.sun.shadow.mapSize.set(resolution, resolution);
    this.sun.shadow.bias = -0.00009;
    this.sun.shadow.intensity = 1;
    this.sun.shadow.radius = 2;
    scene.add(sky, rim, this.sun, this.sun.target);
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
    }
    const texelX = 2 * spanX / this.sun.shadow.mapSize.x, texelY = 2 * spanY / this.sun.shadow.mapSize.y;
    this.sun.shadow.normalBias = .008 + .54 * Math.max(texelX, texelY);
    const x = target.dot(this.right), y = target.dot(this.up);
    this.sun.target.position.copy(target)
      .addScaledVector(this.right, Math.round(x / texelX) * texelX - x)
      .addScaledVector(this.up, Math.round(y / texelY) * texelY - y);
    this.sun.position.copy(this.sun.target.position).addScaledVector(this.sunAxis, depth);
  }

  private shadowExtent(axis: THREE.Vector3, camera: THREE.OrthographicCamera): number {
    return Math.ceil(camera.right * Math.abs(axis.dot(this.viewRight)) + camera.top * Math.abs(axis.dot(this.groundUp))
      + 7 * Math.abs(axis.dot(this.viewBack) / this.viewBack.y) + 2);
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
