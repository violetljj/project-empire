import * as THREE from 'three';

export type ParticleMaterial = THREE.MeshBasicMaterial | THREE.MeshStandardMaterial;

/** One independently fading alpha per instance, including for ordinary Three.js materials. */
export function withEffectAlpha(ink: THREE.MeshBasicMaterial): THREE.MeshBasicMaterial {
  const patch = ink.onBeforeCompile;
  const key = ink.customProgramCacheKey();
  ink.onBeforeCompile = (shader, renderer) => {
    patch.call(ink, shader, renderer);
    shader.vertexShader = 'attribute float effectAlpha; varying float vEffectAlpha;\n' +
      shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n vEffectAlpha = effectAlpha;');
    shader.fragmentShader = 'varying float vEffectAlpha;\n' +
      shader.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.a *= vEffectAlpha;');
  };
  ink.customProgramCacheKey = () => 'vfx-alpha-' + key;
  return ink;
}

/** Fixed storage for a geometry/pipeline. Transform, pigment and alpha occupy dense live prefixes. */
export class EffectInstanceBatch {
  readonly mesh: THREE.InstancedMesh;
  private readonly alpha?: THREE.InstancedBufferAttribute;
  private readonly transformRange = { start: 0, count: 0 };
  private readonly colorRange = { start: 0, count: 0 };
  private readonly alphaRange = { start: 0, count: 0 };
  private readonly centres = new THREE.Box3();
  private readonly shapeRadius: number;
  private maxScale = 0;

  constructor(private readonly scene: THREE.Scene, name: string, geometry: THREE.BufferGeometry,
    material: THREE.Material, capacity: number) {
    geometry.computeBoundingSphere();
    const sphere = geometry.boundingSphere!;
    this.shapeRadius = sphere.center.length() + sphere.radius;
    this.mesh = new THREE.InstancedMesh(geometry, material, capacity);
    this.mesh.name = name;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.boundingSphere = new THREE.Sphere();
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 3), 3).setUsage(THREE.DynamicDrawUsage);
    if (material.transparent) {
      this.alpha = new THREE.InstancedBufferAttribute(new Float32Array(capacity), 1).setUsage(THREE.DynamicDrawUsage);
      geometry.setAttribute('effectAlpha', this.alpha);
    }
    this.reset();
  }

  reset(): void {
    this.mesh.count = 0;
    this.mesh.visible = false;
    this.centres.makeEmpty();
    this.maxScale = 0;
  }

  add(pose: THREE.Object3D, color: THREE.Color, opacity = 1): void {
    const slot = this.mesh.count++;
    pose.updateMatrix();
    this.mesh.setMatrixAt(slot, pose.matrix);
    this.mesh.setColorAt(slot, color);
    this.alpha?.setX(slot, opacity);
    this.centres.expandByPoint(pose.position);
    this.maxScale = Math.max(this.maxScale, pose.scale.x, pose.scale.y, pose.scale.z);
  }

  flush(): void {
    const mesh = this.mesh;
    if (!mesh.count) return;
    if (!mesh.parent) this.scene.add(mesh);
    mesh.visible = true;
    this.centres.getBoundingSphere(mesh.boundingSphere!);
    mesh.boundingSphere!.radius += this.shapeRadius * this.maxScale;
    this.upload(mesh.instanceMatrix, this.transformRange);
    this.upload(mesh.instanceColor!, this.colorRange);
    if (this.alpha) this.upload(this.alpha, this.alphaRange);
  }

  private upload(attr: THREE.InstancedBufferAttribute, range: { start: number; count: number }): void {
    // Three clears updateRanges after each upload. A culled batch may retain its pending range.
    range.count = this.mesh.count * attr.itemSize;
    if (!attr.updateRanges.length) attr.updateRanges.push(range);
    attr.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.dispose();
  }
}
