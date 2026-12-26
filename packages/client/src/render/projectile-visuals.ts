import * as THREE from 'three';
import { MILLI_TILE, SIM_TPS, type RenderSnapshot } from '@empire/contracts';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { NavalCombatFx } from './naval-combat-fx.js';

type ImpactKind = 'arrow' | 'siege' | 'cannonball' | 'fire_stream';
export type ProjectileImpact = (x: number, z: number, kind: ImpactKind) => void;

/** Vertex RGBA keeps the shaft, point, fletching and translucent tracer in one draw. */
function makeDart(kind: 'arrow' | 'spear'): THREE.Mesh {
  const positions: number[] = [], colors: number[] = [];
  function piece(shape: THREE.BufferGeometry, rgb: number, alpha = 1): void {
    const vertices = shape.getAttribute('position');
    const color = new THREE.Color(rgb);
    const index = shape.index;
    for (let i = 0; i < (index?.count ?? vertices.count); i++) {
      const j = index ? index.getX(i) : i;
      positions.push(vertices.getX(j), vertices.getY(j), vertices.getZ(j));
      colors.push(color.r, color.g, color.b, alpha);
    }
    shape.dispose();
  }
  const spear = kind === 'spear';
  const length = spear ? .92 : .51, radius = spear ? .023 : .015;
  piece(new THREE.CylinderGeometry(radius, radius, length, 5), spear ? 0xac713e : 0xce9656);
  // A flattened, faceted leaf catches light differently along its two edges.
  const head = new THREE.OctahedronGeometry(1).scale(spear ? .067 : .045, spear ? .17 : .095, .021);
  head.translate(0, length / 2 + (spear ? .105 : .055), 0);
  piece(head, 0xe2edf5);
  if (spear) {
    piece(new THREE.CylinderGeometry(.028, .028, .15, 5).translate(0, .34, 0), 0x872e22);
    for (const y of [.276, .397]) piece(new THREE.CylinderGeometry(.03, .03, .015, 5).translate(0, y, 0), 0xe4b85c);
  } else {
    for (let i = 0; i < 3; i++) {
      const feather = new THREE.OctahedronGeometry(1).scale(.024, .080, .006)
        .rotateZ(.32).translate(.030, -.185, 0).rotateY(i * 2 * Math.PI / 3);
      piece(feather, 0xfff7e1);
    }
    piece(new THREE.ConeGeometry(.012, .29, 3).rotateZ(Math.PI).translate(0, -.40, 0), 0xf3deb1, .27);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 4));
  geometry.computeVertexNormals();
  const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: .48, metalness: .16, transparent: !spear, depthWrite: spear,
  }));
  mesh.name = kind;
  return mesh;
}

// Desktop snapshots also carry thrown axes. Keep their silhouette when
// looking at one in the browser without adding rules to the frozen sim.
function makeAxe(): THREE.Mesh {
  const handle = new THREE.Mesh(new THREE.CylinderGeometry(.019, .023, .41, 7),
    new THREE.MeshStandardMaterial({ color: 0x814628 }));
  const edge = new THREE.Mesh(new THREE.CylinderGeometry(.11, .049, .18, 6)
    .scale(1, 1, .23).rotateZ(-Math.PI / 2).translate(.036, .13, 0),
    new THREE.MeshStandardMaterial({ color: 0xdfdedd, metalness: .56, roughness: .4 }));
  handle.name = 'axe';
  handle.add(edge);
  return handle;
}

/** Owns the models and interpolation tracks for shots between authoritative snapshots. */
export class ProjectileVisuals {
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly direction = new THREE.Vector3();
  private readonly live = new Set<number>();
  private lastImpactTick = -1;
  private readonly arrow = makeDart('arrow');
  private readonly spear = makeDart('spear');
  private readonly axe = makeAxe();
  private readonly boulder = new THREE.Mesh(new THREE.DodecahedronGeometry(0.18),
    new THREE.MeshStandardMaterial({ color: 0x6b7280 }));
  private readonly cannonball = new THREE.Mesh(new THREE.IcosahedronGeometry(.19, 1),
    new THREE.MeshStandardMaterial({ color: 0x291f1c, roughness: .46, metalness: .64, emissive: 0x3a0e06 }));
  private readonly bolt = new THREE.Mesh(new THREE.CylinderGeometry(.035, .046, .92, 7),
    new THREE.MeshStandardMaterial({ color: 0x644233 }));
  private readonly templates = [this.arrow, this.spear, this.axe, this.boulder, this.bolt, this.cannonball];
  private readonly projectiles = new Map<number, {
    mesh: THREE.Mesh; tick: number; end: THREE.Vector3; velocity: THREE.Vector3; trail: number;
    kind: RenderSnapshot['projectiles'][number]['kind'] | 'matchlock'; source?: THREE.Vector3;
  }>();

  constructor(private readonly scene: THREE.Scene, private readonly naval: NavalCombatFx,
    maskByVision: (material: THREE.MeshBasicMaterial | THREE.MeshStandardMaterial) => void,
    private readonly isVisible: (x: number, z: number) => boolean,
    private readonly powderTrail: (x: number, y: number, z: number) => void) {
    this.cannonball.add(new THREE.Mesh(new THREE.TorusGeometry(.178, .022, 5, 16).rotateX(.8),
      new THREE.MeshBasicMaterial({ color: 0xff7135 })));
    this.bolt.add(new THREE.Mesh(new THREE.ConeGeometry(.088, .28, 4).translate(0, .54, 0),
      new THREE.MeshStandardMaterial({ color: 0xd9e7ef, metalness: .70, roughness: .25 })));
    this.bolt.add(new THREE.Mesh(new THREE.ConeGeometry(.054, .60, 5).rotateZ(Math.PI).translate(0, -.70, 0),
      new THREE.MeshBasicMaterial({ color: 0xcae9fa, transparent: true, opacity: .52, depthWrite: false })));
    for (const template of this.templates) template.traverse(part => {
      if (part instanceof THREE.Mesh) maskByVision(part.material);
    });
  }

  addProgramProbes(stage: THREE.Object3D): void {
    for (const template of this.templates) stage.add(template.clone());
  }

  private visibleFlight(from: THREE.Vector3, toX: number, toZ: number): boolean {
    const dx = toX - from.x, dz = toZ - from.z, sx = Math.sign(dx), sz = Math.sign(dz);
    let x = Math.floor(from.x), z = Math.floor(from.z);
    while (this.isVisible(x, z)) {
      if (x === Math.floor(toX) && z === Math.floor(toZ)) return true;
      const tx = dx ? (x + (sx > 0 ? 1 : 0) - from.x) / dx : Infinity;
      const tz = dz ? (z + (sz > 0 ? 1 : 0) - from.z) / dz : Infinity;
      if (tx <= tz) x += sx;
      if (tz <= tx) z += sz;
    }
    return false;
  }

  sync(snapshot: ClientBattleSnapshot, onImpact?: ProjectileImpact, heightAt?: (x: number, z: number) => number): void {
    if (snapshot.artilleryImpacts && this.lastImpactTick !== snapshot.tick) {
      for (const hit of snapshot.artilleryImpacts) onImpact?.(hit.x/MILLI_TILE, hit.y/MILLI_TILE, hit.kind);
      this.lastImpactTick = snapshot.tick;
    }
    this.live.clear();
    for (const shot of snapshot.projectiles) {
      const x = shot.x / MILLI_TILE, y = shot.z / MILLI_TILE, z = shot.y / MILLI_TILE;
      let track = this.projectiles.get(shot.id);
      if (!this.isVisible(x, z)) {
        track?.mesh.removeFromParent();
        this.projectiles.delete(shot.id);
        continue;
      }
      this.live.add(shot.id);
      if (!track) {
        const template = shot.kind === 'fire_stream' ? this.naval.stream : this[shot.kind];
        const kind = snapshot.matchlockProjectileIds?.has(shot.id) ? 'matchlock' : shot.kind;
        const mesh = template.clone(kind !== 'matchlock');
        if (kind === 'matchlock') mesh.scale.setScalar(.17);
        mesh.position.set(x, y, z);
        track = { mesh, tick: snapshot.tick, kind, end: mesh.position.clone(), trail: 0,
          source: kind === 'fire_stream' ? mesh.position.clone() : undefined,
          velocity: new THREE.Vector3(shot.vx, shot.vz, shot.vy).divideScalar(MILLI_TILE) };
        if (track.source) mesh.scale.y = .15;
        this.projectiles.set(shot.id, track);
        this.scene.add(mesh);
      } else if (snapshot.tick > track.tick) {
        track.velocity.set(x, y, z).sub(track.end).divideScalar(snapshot.tick - track.tick);
      }
      track.end.set(x, y, z);
      track.tick = snapshot.tick;
      if (track.velocity.lengthSq() > 0 && (track.source || shot.kind === 'bolt' || shot.kind === 'arrow' || shot.kind === 'spear'))
        track.mesh.quaternion.setFromUnitVectors(this.up, this.direction.copy(track.velocity).normalize());
    }
    for (const [id, track] of this.projectiles) {
      if (this.live.has(id)) continue;
      const ticks = snapshot.tick - track.tick, { x, z } = track.end;
      const step = track.velocity, firstX = x + step.x, firstZ = z + step.z;
      let hitX = firstX, hitZ = firstZ, known = step.x !== 0 || step.z !== 0;
      if (ticks > 1 && (track.kind === 'cannonball' || track.kind === 'fire_stream') && heightAt) {
        // A fast snapshot may span the final approach. Follow the observed descent to ground level.
        for (let t = 1; t < ticks && this.isVisible(hitX, hitZ); t++) {
          if (track.end.y + step.y * t <= heightAt(hitX, hitZ) + .4) break;
          hitX += step.x; hitZ += step.z;
        }
      } else if (ticks > 1) {
        const lastX = x + ticks * step.x, lastZ = z + ticks * step.z;
        if (Math.floor(firstX) !== Math.floor(lastX) || Math.floor(firstZ) !== Math.floor(lastZ)) known = false;
        else { hitX = (firstX + lastX) / 2; hitZ = (firstZ + lastZ) / 2; }
      }
      const resolvedByWorker = snapshot.artilleryImpacts && (track.kind === 'cannonball' || track.kind === 'fire_stream');
      if (!resolvedByWorker && ticks > 0 && known && track.kind !== 'matchlock' && this.visibleFlight(track.end, hitX, hitZ)) {
        const kind = track.kind === 'cannonball' || track.kind === 'fire_stream' ? track.kind : track.kind === 'boulder' ? 'siege' : 'arrow';
        onImpact?.(hitX, hitZ, kind);
      }
      track.mesh.removeFromParent();
      this.projectiles.delete(id);
    }
  }

  advance(dt: number): void {
    if (!dt) return;
    for (const shot of this.projectiles.values()) {
      const p = shot.mesh.position;
      const distance = p.distanceTo(shot.end);
      if (distance < .001) continue;
      p.lerp(shot.end, Math.min(1, dt * SIM_TPS * shot.velocity.length() / distance));
      if (shot.kind === 'axe') {
        const { x, z } = shot.velocity;
        const tick = shot.tick - p.distanceTo(shot.end) / Math.max(.001, shot.velocity.length());
        shot.mesh.rotation.set(0, Math.atan2(-z, x), -tick * Math.PI / 4, 'YXZ');
      }
      shot.mesh.visible = this.isVisible(p.x, p.z);
      if (shot.source && shot.mesh.visible) {
        shot.mesh.scale.y = Math.max(.15, Math.min(3.8, p.distanceTo(shot.source)));
        shot.trail -= dt;
        if (shot.trail <= 0) { this.naval.embers(p.x,p.y,p.z); shot.trail = .055; }
      }
      if (shot.kind !== 'cannonball' || !shot.mesh.visible) continue;
      shot.trail -= dt;
      if (shot.trail <= 0) {
        this.powderTrail(p.x, p.y, p.z);
        shot.trail = .065;
      }
    }
  }

  dispose(): void {
    for (const { mesh } of this.projectiles.values()) this.scene.remove(mesh);
    this.projectiles.clear();
    for (const template of this.templates) template.traverse(part => {
      if (part instanceof THREE.Mesh) { part.material.dispose(); part.geometry.dispose(); }
    });
  }
}
