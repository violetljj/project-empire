import * as THREE from 'three';

interface ContactStamp {
  root: THREE.Group;
  anchor: THREE.Group;
  stamp: THREE.Mesh;
  position: THREE.Vector3;
  rotation: THREE.Quaternion;
}

interface ContactGroup {
  mesh: THREE.InstancedMesh;
  entries: Map<THREE.Group, ContactStamp>;
  order: ContactStamp[];
}

/** Each mobile or resource footprint used to submit the same terrain-projected
 * transparent patch separately. Equal patch topologies now share one submission. */
export class ContactShadows {
  private readonly groups = new Map<THREE.BufferGeometry, ContactGroup>();
  private readonly position = new THREE.Vector3();
  private readonly matrix = new THREE.Matrix4();

  constructor(private readonly scene: THREE.Scene) {}

  add(root: THREE.Group, anchor: THREE.Group, stamp: THREE.Mesh): void {
    const geometry = stamp.geometry, ink = stamp.material as THREE.ShaderMaterial;
    let group = this.groups.get(geometry);
    if (!group || group.entries.size === group.mesh.instanceMatrix.count) {
      const old = group?.mesh;
      const mesh = new THREE.InstancedMesh(geometry, ink, old ? old.instanceMatrix.count * 2 : 32);
      ink.onBeforeCompile = shader => {
        shader.vertexShader = shader.vertexShader.replaceAll('modelMatrix[', 'placement[')
          .replace('void main() {', 'void main() {\n mat4 placement = modelMatrix * instanceMatrix;');
      };
      mesh.name = 'Ground contact shadows';
      mesh.frustumCulled = mesh.castShadow = false;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.renderOrder = stamp.renderOrder;
      mesh.count = 0;
      this.scene.add(mesh);
      if (old) { old.removeFromParent(); old.dispose(); }
      group = { mesh, entries: group?.entries ?? new Map(), order: [] };
      this.groups.set(geometry, group);
    }
    group.entries.set(root, { root, anchor, stamp, position: new THREE.Vector3(), rotation: new THREE.Quaternion() });
  }

  remove(root: THREE.Group): void {
    for (const group of this.groups.values()) group.entries.delete(root);
  }

  frame(): void {
    for (const { mesh, entries, order } of this.groups.values()) {
      let count = 0, changed = false;
      for (const entry of entries.values()) {
        const { root, anchor, stamp, position, rotation } = entry;
        if (!root.visible || !anchor.visible || !stamp.visible) continue;
        // Non-building anchors translate in world coordinates. Their children follow the slope normal.
        this.position.addVectors(root.position, anchor.position);
        if (order[count] !== entry || !position.equals(this.position) || !rotation.equals(anchor.quaternion)) {
          mesh.setMatrixAt(count, this.matrix.compose(position.copy(this.position), rotation.copy(anchor.quaternion), stamp.scale));
          order[count] = entry;
          changed = true;
        }
        count++;
      }
      order.length = count;
      mesh.count = count;
      mesh.visible = count > 0;
      if (changed) mesh.instanceMatrix.needsUpdate = true;
    }
  }

  dispose(): void {
    for (const { mesh } of this.groups.values()) { mesh.removeFromParent(); mesh.dispose(); }
  }
}
