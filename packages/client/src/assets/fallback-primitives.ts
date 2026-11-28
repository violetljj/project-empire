import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';

/** Immutable primitives can be shared by every spawn; instance transforms carry the footprint. */
export class FallbackPrimitives {
  private readonly box = new THREE.BoxGeometry();
  private readonly pyramid = new THREE.ConeGeometry(1, 0.85, 4);
  private readonly body = new THREE.CylinderGeometry(0.16, 0.2, 0.55, 7);
  private readonly head = new THREE.IcosahedronGeometry(0.13, 0);
  private readonly rock = new THREE.DodecahedronGeometry(0.42, 0);
  private readonly stone = new THREE.MeshStandardMaterial({ name: 'Rough stone', color: 0x9b9284, roughness: 0.88, flatShading: true });
  private readonly timber = new THREE.MeshStandardMaterial({ name: 'Timber', color: 0x6b4423, roughness: 0.85, flatShading: true });
  private readonly tile = new THREE.MeshStandardMaterial({ name: 'Roof tile', color: 0xa44a2a, roughness: 0.75, flatShading: true });
  private readonly skin = new THREE.MeshStandardMaterial({ name: 'Skin', color: 0xe6bfa0, roughness: 0.7, flatShading: true });

  create(entity: EntityRenderState, team: THREE.Material, castsShadow: boolean): THREE.Group {
    const group = new THREE.Group();
    if (entity.kind === 'building') {
      const w = (entity.footprintTilesX ?? 2) * 0.88;
      const d = (entity.footprintTilesY ?? 2) * 0.88;
      const h = entity.defId === 'watch_tower' ? 2.6 : entity.defId === 'barracks' ? 1.4 : 1.05;
      const base = new THREE.Mesh(this.box, this.stone);
      base.scale.set(w, h, d);
      base.position.y = h / 2;
      base.castShadow = castsShadow;
      base.userData.staticSunCaster = true;
      base.receiveShadow = true;
      const roof = new THREE.Mesh(this.pyramid, this.tile);
      const radius = Math.max(w, d) * 0.72;
      roof.scale.set(radius, 1, radius);
      roof.position.y = h + 0.42;
      roof.rotation.y = Math.PI / 4;
      roof.castShadow = castsShadow;
      roof.userData.staticSunCaster = true;
      const banner = new THREE.Mesh(this.box, team);
      banner.scale.set(0.12, 0.55, 0.42);
      banner.position.set(w * 0.35, h * 0.65, d * 0.52);
      group.add(base, roof, banner);
    } else if (entity.kind === 'unit') {
      const body = new THREE.Mesh(this.body, team);
      body.position.y = 0.28;
      body.castShadow = castsShadow;
      const head = new THREE.Mesh(this.head, this.skin);
      head.position.y = 0.66;
      head.castShadow = castsShadow;
      group.add(body, head);
    } else {
      const rock = new THREE.Mesh(this.rock, entity.defId.endsWith('_mine') ? this.stone : this.timber);
      rock.position.y = 0.35;
      rock.castShadow = castsShadow;
      rock.userData.staticSunCaster = entity.kind === 'resource';
      group.add(rock);
    }
    return group;
  }
}
