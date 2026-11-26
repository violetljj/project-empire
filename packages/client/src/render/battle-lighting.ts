import * as THREE from 'three';

export class BattleLighting {
  private readonly sun = new THREE.DirectionalLight(0xffe4ba, 2.05);
  private readonly sunOffset = new THREE.Vector3(-28, 50, 32);
  private readonly backdrop: THREE.CanvasTexture;

  constructor(scene: THREE.Scene) {
    const paper = document.createElement('canvas');
    paper.width = 640;
    paper.height = 400;
    const ctx = paper.getContext('2d')!;
    const wash = ctx.createRadialGradient(286, 148, 12, 292, 158, 405);
    // Midnight-indigo surround: a cool complement to the warm painted terrain.
    wash.addColorStop(0, '#2a3654');
    wash.addColorStop(0.52, '#18213a');
    wash.addColorStop(1, '#080c17');
    ctx.fillStyle = wash;
    ctx.fillRect(0, 0, paper.width, paper.height);
    this.backdrop = new THREE.CanvasTexture(paper);
    this.backdrop.colorSpace = THREE.SRGBColorSpace;
    scene.background = this.backdrop;

    const sky = new THREE.HemisphereLight(0xe1edf7, 0xc1a07c, 1.45);
    const bounce = new THREE.DirectionalLight(0xffebc9, 0.67);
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

  dispose(): void {
    this.sun.shadow.dispose();
    this.backdrop.dispose();
  }
}
