import * as THREE from 'three';

interface IdleCopies {
  solid?: THREE.Material;
  fade?: THREE.Material;
}

/** Each live actor needs independent uniforms. Keep one reusable clone of each
 * shade mode per source so Three doesn't unlink a program between successive hits/deaths. */
export class SurfaceMaterialPool {
  private readonly idle = new Map<THREE.Material, IdleCopies>();
  private readonly forget = ({ target }: { target: THREE.Material }) => {
    const copies = this.idle.get(target);
    copies?.solid?.dispose();
    copies?.fade?.dispose();
    this.idle.delete(target);
    target.removeEventListener('dispose', this.forget);
  };

  take(source: THREE.Material, fading: boolean): THREE.Material {
    // ShaderMaterial.copy replaces its uniforms object; a previously linked
    // ShaderMaterial can still have the old uniform list bound in Three.
    if (source instanceof THREE.ShaderMaterial) return source.clone();
    let copies = this.idle.get(source);
    if (!copies) {
      this.idle.set(source, copies = {});
      source.addEventListener('dispose', this.forget);
    }
    const mode = fading ? 'fade' : 'solid';
    const mat = copies[mode];
    if (!mat) return source.clone();
    delete copies[mode];
    mat.copy(source);
    // Its previous user may have left a clip plane, a fade or a different side.
    // Three retains the linked programs across a material version change.
    mat.needsUpdate = true;
    return mat;
  }

  release(source: THREE.Material, mat: THREE.Material, fading: boolean): void {
    const copies = this.idle.get(source);
    const mode = fading ? 'fade' : 'solid';
    if (copies && !copies[mode]) copies[mode] = mat;
    else mat.dispose();
  }

  dispose(): void {
    for (const target of this.idle.keys()) this.forget({ target });
  }
}
