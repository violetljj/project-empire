import * as THREE from 'three';
import { getScenePalette, onScenePaletteChange, type ScenePalette } from './scene-palette.js';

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
        vec3 sky = mix(vec3(.88,.94,.89), vec3(.23,.52,.84), smoothstep(0., .93, dir.y));
        sky = mix(vec3(.20,.23,.12), sky, smoothstep(-.32, .05, dir.y));
        float cosine = max(dot(dir, sunDirection), 0.);
        sky += vec3(1.24,.62,.23) * pow(cosine, 13.);
        sky += vec3(18.,12.8,6.5) * smoothstep(.997, .9996, cosine);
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
  private readonly sun = new THREE.DirectionalLight(0xffe0ad, 2.14);
  private readonly sunOffset = new THREE.Vector3(-28, 50, 32);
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

    this.environment = renderer.extensions.has('EXT_color_buffer_float') ? bakeSky(renderer, this.sunOffset) : null;
    scene.environment = this.environment?.texture ?? null;
    scene.environmentIntensity = 0.85;
    const sky = new THREE.HemisphereLight(0xc7e3fa, 0xb79b74, this.environment ? 0.98 : 1.44);
    const bounce = new THREE.DirectionalLight(0xffebce, 0.48);
    bounce.position.set(2, 1, -1.8);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.camera.near = 1;
    this.sun.shadow.camera.far = 145;
    this.sun.shadow.bias = -0.00016;
    this.sun.shadow.normalBias = 0.026;
    this.sun.shadow.intensity = 0.82;
    scene.add(sky, bounce, this.sun, this.sun.target);
  }

  /** Follow the playable view so a larger map does not reduce shadow resolution at the town gate. */
  frame(camera: THREE.OrthographicCamera, target: THREE.Vector3): void {
    const span = Math.ceil(Math.hypot(camera.right, camera.top / 0.6) + 4);
    const shadow = this.sun.shadow.camera;
    if (shadow.right !== span) {
      shadow.left = shadow.bottom = -span;
      shadow.right = shadow.top = span;
      shadow.updateProjectionMatrix();
    }
    const snap = 0.5;
    this.sun.target.position.set(
      Math.round(target.x / snap) * snap, target.y, Math.round(target.z / snap) * snap,
    );
    this.sun.position.copy(this.sun.target.position).add(this.sunOffset);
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
