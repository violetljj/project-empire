import * as THREE from 'three';

/** Opaque chips can share a draw by shape; smoke, dust and sparks must still sort against the scene. */
export class SolidDebrisBatch {
  private readonly mesh: THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  private readonly centres = new THREE.Box3();
  private readonly shapeRadius: number;
  private maxScale = 0;

  constructor(scene: THREE.Scene, shape: string, geometry: THREE.BufferGeometry, material: THREE.MeshStandardMaterial, capacity: number) {
    geometry.computeBoundingSphere();
    const sphere = geometry.boundingSphere!;
    this.shapeRadius = sphere.center.length() + sphere.radius;
    this.mesh = new THREE.InstancedMesh(geometry, material, capacity);
    this.mesh.name = 'VFX debris: ' + shape;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.boundingSphere = new THREE.Sphere();
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.setColorAt(0, material.color);
    this.mesh.instanceColor!.setUsage(THREE.DynamicDrawUsage);
    this.reset();
    scene.add(this.mesh);
  }

  reset(): void {
    this.mesh.count = 0;
    this.mesh.visible = false;
    this.centres.makeEmpty();
    this.maxScale = 0;
  }

  add(particle: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial | THREE.MeshStandardMaterial>): void {
    const slot = this.mesh.count++;
    particle.updateMatrix();
    this.mesh.setMatrixAt(slot, particle.matrix);
    this.mesh.setColorAt(slot, particle.material.color);
    this.centres.expandByPoint(particle.position);
    this.maxScale = Math.max(this.maxScale, particle.scale.x);
  }

  flush(): void {
    if (!this.mesh.count) return;
    this.mesh.visible = true;
    this.centres.getBoundingSphere(this.mesh.boundingSphere!);
    this.mesh.boundingSphere!.radius += this.shapeRadius * this.maxScale;
    // A culled batch may not upload this frame. Replace, rather than accumulate, pending ranges.
    const transforms = this.mesh.instanceMatrix, colors = this.mesh.instanceColor!;
    transforms.clearUpdateRanges();
    transforms.addUpdateRange(0, this.mesh.count * 16);
    transforms.needsUpdate = true;
    colors.clearUpdateRanges();
    colors.addUpdateRange(0, this.mesh.count * 3);
    colors.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.dispose();
  }
}
