import * as THREE from 'three';
import { FogState, MILLI_TILE, type EntityId, type RenderSnapshot } from '@empire/contracts';
import { getGamePreferences } from '../app/game-preferences.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { ProjectileVisuals, type ProjectileImpact } from './projectile-visuals.js';
import { BattlefieldOverlay, type OverlayNode, type HoverBadgeInfo, type LabelKind } from './battle-overlay.js';
import { gildProjectileTrail, trailStrength } from './battle-smoke-fx.js';
import { BattleParticles, type PuffKind, type Fragment } from './battle-particles.js';
import { BattleSurfaceMarks } from './battle-surface-marks.js';
import { fireModelPorts } from './artillery-muzzles.js';
import { NavalCombatFx } from './naval-combat-fx.js';
import type { ParticleMaterial } from './solid-debris-batch.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';

export type { HoverBadgeInfo } from './battle-overlay.js';

interface TacticalNode extends OverlayNode { groundMarks: THREE.Group }

const visionShader = `
  uniform sampler2D vision;
  varying vec3 fieldPosition;
  bool inSight() { return texelFetch(vision, ivec2(floor(fieldPosition.xz)), 0).b > 0.5; }`;
const fieldFragment = (inputs: string, shade: string) => `${visionShader}
  ${inputs}
  void main() { if (!inSight()) discard;
    ${shade}
    #include <colorspace_fragment>
  }`;

type WorkKind = 'wood' | 'mine' | 'food' | 'build' | 'repair';
type ImpactKind = 'arrow' | 'siege' | 'cannonball';
const workFragments = {
  wood: [['wood', 0xb78351, 3], ['leaf', 0x768357, 1]],
  mine: [['spark', 0xffa32e, 2], ['spark', 0xffe7ae, 1], ['stone', 0x665e54, 2]],
  food: [['grain', 0xcca35f, 4]], berry: [['berry', 0x84434d, 4]],
  build: [['wood', 0xbd8f5c, 2], ['dust', 0xc6ac84, 2]],
} as const;
// Older event producers supply pigment only (resource collapse, death, completion).
const BURST_FRAGMENTS: Partial<Record<number, [Fragment, number]>> = {
  [0xdc2626]: ['dust', 0xb59e7c], [0x2f855a]: ['leaf', 0x79805a],
  [0x83994e]: ['leaf', 0x83994e], [0xa77842]: ['wood', 0xa77842],
  [0x795637]: ['wood', 0x795637], [0x9b8e75]: ['stone', 0x9b8e75],
  [0xf2c573]: ['spark', 0xffa32e], [0xa69b89]: ['stone', 0x827a6c],
  [0xf6e05e]: ['foil', 0xeac578], [0xe9c97b]: ['foil', 0xe9c97b],
};

export class VfxSystem {
  readonly naval: NavalCombatFx;
  private readonly particles: BattleParticles;
  private readonly marks: BattleSurfaceMarks;
  private readonly gilt = { value: trailStrength[getGamePreferences().graphicsQuality] };
  private readonly chantGeo = new THREE.PlaneGeometry(1, 1, 1, 16);
  private readonly chants = new Map<EntityId, { caster: TacticalNode; target: TacticalNode; ribbon: THREE.Mesh }>();
  private readonly guards = new Map<EntityId, THREE.Mesh>();
  private readonly siteMotes = new Map<EntityId, THREE.Points>();
  private readonly moteGeo = new THREE.BufferGeometry();
  private readonly moteInk: THREE.ShaderMaterial;
  private readonly chantInk: THREE.ShaderMaterial;
  private readonly guardInk: THREE.ShaderMaterial;
  private readonly chantDirection = new THREE.Vector3();
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly shots: ProjectileVisuals;
  private readonly overlay = new BattlefieldOverlay((x, z) => this.isVisible(x, z));
  private fogGrid?: Uint8Array;
  private readonly stepGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);

  /** Compile first-contact effects with the same geometries and materials as live draws. */
  prepareBattlePrograms(compile: (templates: THREE.Object3D) => void): void {
    const templates = new THREE.Group();
    const draws = [this.particles.stoneTemplate, this.particles.puffTemplate, this.marks.stepTemplate];
    // A repeated warmup may encounter already-mounted batches. Compile without disturbing the live scene.
    const parents = draws.map(draw => draw.parent);
    const visibility = draws.map(draw => draw.visible);
    const tactical = new THREE.Mesh(this.stepGeo, this.guardInk);
    tactical.add(new THREE.Mesh(this.chantGeo, this.chantInk), new THREE.Points(this.moteGeo, this.moteInk), this.naval.stream.clone());
    templates.add(...draws, tactical);
    this.shots.addProgramProbes(templates);
    try {
      for (const draw of draws) draw.visible = true;
      compile(templates);
    } finally {
      templates.clear();
      draws.forEach((draw, i) => { draw.visible = visibility[i]!; parents[i]?.add(draw); });
    }
  }

  constructor(private readonly scene: THREE.Scene, private readonly fogTexture: THREE.DataTexture) {
    this.naval = new NavalCombatFx(scene, fogTexture);
    const visible = (x: number, z: number) => this.isVisible(x, z);
    this.particles = new BattleParticles(scene, fogTexture, visible, mat => this.maskByVision(mat));
    this.marks = new BattleSurfaceMarks(scene, fogTexture, visible, mat => this.maskByVision(mat));
    this.shots = new ProjectileVisuals(scene, this.naval, m => gildProjectileTrail(this.maskByVision(m), this.gilt), (x, z) => this.isVisible(x, z),
      (x, y, z) => {
        this.spawnSmokePuff(x, y, z, 'powder');
        this.scatter(x, y, z, 'spark', 0xff962e, 2, .27, .34);
      });
    const vision = { value: fogTexture };
    this.chantInk = new THREE.ShaderMaterial({
      uniforms: { vision, time: { value: 0 } },
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
      vertexShader: `uniform float time; varying vec2 strip; varying vec3 fieldPosition;
        void main() {
          strip = uv;
          vec2 axis = modelViewMatrix[1].xy;
          vec2 side = vec2(-axis.y, axis.x) / max(length(axis), .001);
          fieldPosition = (modelMatrix * vec4(0., position.y, 0., 1.)).xyz;
          fieldPosition.y += sin(3.14159 * uv.y) * (.16 + .025 * sin(time * 3.));
          fieldPosition += transpose(mat3(viewMatrix)) * vec3(side * position.x * .15, 0.);
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition, 1.);
        }`,
      fragmentShader: fieldFragment('uniform float time; varying vec2 strip;', `
          float r = abs(strip.x * 2. - 1.);
          float core = 1. - smoothstep(.04, .32, r);
          float wave = .5 + .5 * cos(16. * strip.y - time * 4.);
          float alpha = (.32 + .54 * wave) * (core + .27 * (1. - r));
          gl_FragColor = vec4(mix(vec3(.85,.42,.10), vec3(1.,.83,.48), core), alpha);`),
    });
    this.guardInk = new THREE.ShaderMaterial({
      uniforms: { vision }, transparent: true, depthWrite: false,
      vertexShader: `varying vec2 mark; varying vec3 fieldPosition;
        void main() {
          mark = uv * 2. - 1.;
          fieldPosition = (modelMatrix * vec4(position, 1.)).xyz;
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition, 1.);
        }`,
      fragmentShader: fieldFragment('varying vec2 mark;', `
          float r = length(mark), aa = max(.016, fwidth(r));
          float rim = 1. - smoothstep(.008, aa + .025, abs(r - .78));
          float glow = 1. - smoothstep(.012, .14, abs(r - .78));
          gl_FragColor = vec4(.32,.56,.72, .46 * rim + .22 * glow);`),
    });
    const motes: number[] = [];
    for (let i = 0; i < 14; i++) {
      const angle = i * 2.39996, radius = 1.05 + .85 * ((i * 7 % 13) / 13);
      motes.push(Math.cos(angle) * radius, i / 14, Math.sin(angle) * radius);
    }
    this.moteGeo.setAttribute('position', new THREE.Float32BufferAttribute(motes, 3));
    this.moteGeo.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 1, 0), 2.5);
    this.moteInk = new THREE.ShaderMaterial({
      uniforms: this.chantInk.uniforms, transparent: true, depthWrite: false,
      vertexShader: `uniform float time; varying float fade; varying vec3 fieldPosition;
        void main() {
          float t = fract(position.y + time*.28 + modelMatrix[3].x*.071);
          vec3 p = vec3(position.x + .12*sin(t*6.28+position.z), .16 + t*1.9, position.z);
          fieldPosition = (modelMatrix * vec4(p,1.)).xyz;
          fade = smoothstep(0., .18, t) * (1. - smoothstep(.55,1.,t));
          gl_Position = projectionMatrix * viewMatrix * vec4(fieldPosition,1.);
          gl_PointSize = 2. + 2.*position.y;
        }`,
      fragmentShader: fieldFragment('varying float fade;', `
          float glow = 1.-smoothstep(.10,.49,length(gl_PointCoord-.5));
          gl_FragColor = vec4(1.,.77,.36,glow*fade*.85);`),
    });
  }

  spawnFootstep(x: number, surface: number, z: number, water: boolean, yaw: number, heavy = false): void {
    if (!this.marks.step(x, surface, z, water, yaw, heavy)) return;
    if (heavy) {
      this.spawnSmokePuff(x, surface + .06, z, water ? 'spray' : 'hoof', -.36 * Math.sin(yaw), -.36 * Math.cos(yaw));
      this.scatter(x, surface + .07, z, water ? 'grain' : 'stone', water ? 0xc8ecea : 0x99744d, 2,
        water ? .78 : .52, water ? .23 : .29);
    }
  }

  spawnWorkBurst(x: number, y: number, z: number, kind: WorkKind, berry = false): void {
    const recipe = kind === 'repair' ? 'build' : kind === 'food' && berry ? 'berry' : kind;
    for (const [shape, color, count] of workFragments[recipe]) this.scatter(x, y, z, shape, color, count, .80, .46);
    if (kind === 'repair') this.scatter(x, y, z, 'spark', 0xffe7ae, 1, .80, .46);
  }

  spawnGoldDust(x: number, y: number, z: number, count = 2): void {
    this.scatter(x, y, z, 'dust', 0xffcf6e, count, .35, .72);
  }

  spawnPetardBlast(x: number, groundY: number, z: number, normal?: THREE.Vector3): void {
    if (this.isVisible(x, z)) this.spawnCombatHit(x, groundY + .20, z, 'petard', normal);
  }

  spawnMatchlock(x: number, y: number, z: number, yaw: number): void {
    const dx = Math.sin(yaw), dz = Math.cos(yaw);
    if (!this.isVisible(x, z) || !this.isVisible(x + .46 * dx, z + .46 * dz)) return;
    this.spawnSmokePuff(x + .46 * dx, y, z + .46 * dz, 'muzzle', dx, dz);
    this.spawnSmokePuff(x + .55 * dx, y, z + .55 * dz, 'smoke', dx * .78, dz * .78);
    if (getGamePreferences().graphicsQuality !== 'low') {
      this.spawnSmokePuff(x + .47 * dx, y, z + .47 * dz, 'powder', dx * .34, dz * .34);
    }
  }

  private readonly flashBarrel = (x: number, y: number, z: number, dx: number, dy: number, dz: number): void => {
    this.spawnSmokePuff(x, y, z, 'salvo', dx, dz, dy);
    this.spawnSmokePuff(x + dx * .09, y + dy * .09, z + dz * .09, 'powder', dx, dz);
  };

  spawnCannonVolley(x: number, y: number, z: number, yaw: number, rounds: number, radius: number,
    hullYaw?: number, model?: THREE.Group): void {
    if (!this.isVisible(x, z)) return;
    if (model && fireModelPorts(model, hullYaw !== undefined, yaw, rounds, this.flashBarrel)) return;
    const dx = Math.sin(yaw), dz = Math.cos(yaw);
    let muzzleX = x + dx * radius * .86, muzzleZ = z + dz * radius * .86;
    let rowX = dz * radius * .48, rowZ = -dx * radius * .48;
    if (hullYaw !== undefined) {
      const forwardX = Math.sin(hullYaw), forwardZ = Math.cos(hullYaw);
      const across = dx * forwardZ - dz * forwardX;
      if (Math.abs(across) > .4) {
        const beam = Math.sign(across) * radius * .45;
        muzzleX = x + forwardZ * beam; muzzleZ = z - forwardX * beam;
        rowX = forwardX * radius * .46; rowZ = forwardZ * radius * .46;
      }
    }
    const count = Math.min(rounds, 5);
    for (let i = 0; i < count; i++) {
      const lane = count === 1 ? 0 : 2 * i / (count - 1) - 1;
      const mx = muzzleX + rowX * lane, mz = muzzleZ + rowZ * lane;
      this.flashBarrel(mx, y, mz, dx, 0, dz);
    }
    this.spawnSmokePuff(muzzleX + dx * .34, y + .03, muzzleZ + dz * .34, 'smoke', dx, dz);
  }

  spawnCombatHit(x: number, y: number, z: number, kind: ImpactKind | 'sword' | 'petard', normal?: THREE.Vector3): void {
    if (kind === 'cannonball' || kind === 'petard') {
      const keg = kind === 'petard';
      this.spawnSmokePuff(x, y + .18, z, 'flash');
      if (keg) {
        this.scatter(x, y, z, 'wood', 0xb78351, 10, 3.8, .89);
        for (let i = 0; i < 5; i++) this.spawnSmokePuff(x + .4*Math.cos(i*2.4), y + .27, z + .4*Math.sin(i*2.4), 'flash');
      }
      this.scatter(x, y, z, 'spark', 0xff9c31, 12, 2.4, .73);
      this.scatter(x, y, z, 'stone', 0x58473d, keg ? 10 : 6, keg ? 2.8 : 1.7, .68);
      for (let i = 0; i < (keg ? 9 : 5); i++) this.spawnSmokePuff(x + .36*Math.cos(i*2.4), y, z + .36*Math.sin(i*2.4), 'soot');
      this.marks.wave('impact', x, y - .14, z, 0xff9754, .66, keg ? 8 : 5.6, normal);
    } else if (kind === 'siege') {
      this.scatter(x, y, z, 'stone', 0x786e61, 4, 1.32, 0.54);
      this.scatter(x, y, z, 'dust', 0xc6ac84, 4, 0.88, 0.69);
    } else if (kind === 'arrow') {
      this.scatter(x, y, z, 'wood', 0xb78351, 2, 0.65, 0.32);
      this.scatter(x, y, z, 'spark', 0xfff3cf, 1, .44, .085);
    } else {
      this.scatter(x, y, z, 'spark', 0xffc75a, 2, 1.16, .28);
      this.scatter(x, y, z, 'spark', 0xfffaf0, 2, .82, .16);
      this.spawnSmokePuff(x, Math.max(.05, y - .20), z, 'parry');
    }
  }

  spawnBurst(x: number, y: number, z: number, colorHex: number, count = 10, speed = 1.6, life = 0.75): void {
    const [shape, color] = BURST_FRAGMENTS[colorHex] ?? ['stone', colorHex];
    this.scatter(x, y + 0.15, z, shape, color, count, speed, life);
  }

  private scatter(x: number, y: number, z: number, shape: Fragment, color: number, count: number,
    speed: number, life: number): void {
    this.particles.scatter(x, y, z, shape, color, count, speed, life);
  }

  spawnSmokePuff(x: number, y: number, z: number, kind: PuffKind | 'ember', dx = 0, dz = 0, dy = 0): void {
    this.particles.spawn(x, y, z, kind, dx, dz, dy);
  }

  private isVisible(x: number, z: number): boolean {
    if (!this.fogGrid) return true;
    const tx = Math.floor(x), tz = Math.floor(z), { width } = this.fogTexture.image;
    return tx >= 0 && tx < width && this.fogGrid[tz * width + tx] === FogState.VISIBLE;
  }

  syncProjectiles(snapshot: ClientBattleSnapshot, onImpact?: ProjectileImpact, heightAt?: (x: number, z: number) => number): void {
    this.fogGrid = snapshot.fogGrid;
    this.gilt.value = trailStrength[getGamePreferences().graphicsQuality];
    this.shots.sync(snapshot, onImpact, heightAt);
  }

  spawnOrderPulse(x: number, y: number, z: number, color: number): void {
    this.marks.wave('order', x, y, z, color, .55, 2.1);
  }

  spawnFloatingLabel(x: number, y: number, z: number, text: string, color: string, kind: LabelKind = 'tactical'): void {
    this.overlay.spawnFloatingLabel(x, y, z, text, color, kind);
  }

  spawnAgeUpCelebration(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.6, wz, 0xf6e05e, 24, 3.0, 1.3);
    this.marks.wave('celebration', wx, wy + .12, wz, 0xf6e05e, 1.25, 6.5);
  }

  spawnBuildingComplete(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.3, wz, 0xe9c97b, 14, 2.0, 0.85);
    this.marks.wave('celebration', wx, wy + .1, wz, 0xfde68a, .7, 3.4);
  }

  private maskByVision<T extends ParticleMaterial>(material: T): T {
    material.onBeforeCompile = shader => {
      shader.uniforms.vision = { value: this.fogTexture };
      shader.vertexShader = 'varying vec3 fieldPosition;\n' + shader.vertexShader.replace('#include <project_vertex>',
        `#include <project_vertex>
         vec4 fieldVertex = vec4(transformed, 1.);
         #ifdef USE_INSTANCING
           fieldVertex = instanceMatrix * fieldVertex;
         #endif
         fieldPosition = (modelMatrix * fieldVertex).xyz;`);
      shader.fragmentShader = visionShader + '\n' + shader.fragmentShader.replace('#include <clipping_planes_fragment>',
        '#include <clipping_planes_fragment>\n if (!inSight()) discard;');
    };
    return material;
  }

  spawnMapFlare(wx: number, wy: number, wz: number, colorHex = 0xf6e05e, capture = false): void {
    this.marks.wave(capture ? 'capture' : 'signal', wx, wy + .07, wz, colorHex, capture ? 1.65 : 4, capture ? 4.6 : 3.6);
  }

  spawnTradeCoins(wx: number, wy: number, wz: number): void {
    this.scatter(wx, wy + 0.45, wz, 'foil', 0xedc36f, 5, 0.42, 0.95);
  }

  syncTactics(snapshot: RenderSnapshot, nodes: ReadonlyMap<EntityId, TacticalNode>,
    heightAt: (x: number, z: number) => number): void {
    for (const [id, motes] of this.siteMotes) {
      const node = nodes.get(id);
      if (node && motes.parent === node.root && node.fog.state === FogState.VISIBLE && (node.entity.sacredOwnerId ?? -1) >= 0) continue;
      motes.removeFromParent();
      this.siteMotes.delete(id);
    }
    for (const [id, chant] of this.chants) {
      const caster = nodes.get(id), targetId = caster?.entity.convertingTargetId;
      if (caster === chant.caster && targetId !== undefined && nodes.get(targetId) === chant.target &&
          caster.fog.state === FogState.VISIBLE && chant.target.fog.state === FogState.VISIBLE) continue;
      chant.ribbon.removeFromParent();
      this.chants.delete(id);
    }
    for (const [id, guard] of this.guards) {
      const node = nodes.get(id);
      if (node?.entity.bracing && node.fog.state === FogState.VISIBLE && guard.parent === node.groundMarks) continue;
      guard.removeFromParent();
      this.guards.delete(id);
    }
    for (const e of snapshot.entities) {
      const node = nodes.get(e.id);
      if (!node || node.fog.state !== FogState.VISIBLE) continue;
      if (e.defId === 'sacred_site' && (e.sacredOwnerId ?? -1) >= 0 && !this.siteMotes.has(e.id)) {
        const motes = new THREE.Points(this.moteGeo, this.moteInk);
        node.root.add(motes);
        this.siteMotes.set(e.id, motes);
      }
      if (e.bracing && !this.guards.has(e.id)) {
        const guard = new THREE.Mesh(this.stepGeo, this.guardInk);
        guard.position.y = .012;
        guard.scale.setScalar(Math.max(.87, (e.radiusMilli ?? 300) * 2.4 / MILLI_TILE));
        node.groundMarks.add(guard);
        this.guards.set(e.id, guard);
      }
      if (e.convertingTargetId === undefined || this.chants.has(e.id)) continue;
      const target = nodes.get(e.convertingTargetId);
      if (!target || target.fog.state !== FogState.VISIBLE) continue;
      const ribbon = new THREE.Mesh(this.chantGeo, this.chantInk);
      this.scene.add(ribbon);
      this.chants.set(e.id, { caster: node, target, ribbon });
    }
    for (const event of snapshot.events) {
      if (event.type !== 'unit_converted' && event.type !== 'sacred_site_captured' && event.type !== 'civ_bonus_triggered') continue;
      if (event.x === undefined || event.y === undefined) continue;
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      if (!this.isVisible(x, z)) continue;
      const y = heightAt(x, z);
      if (event.type === 'sacred_site_captured') {
        this.spawnMapFlare(x, y, z, 0xffda84, true);
        continue;
      }
      if (event.type === 'civ_bonus_triggered') {
        const reward = /^(食物|木材|黄金|石料)\s*\+(\d+)$/.exec(event.detail.trim());
        const label = reward ? `+${reward[2]}${reward[1] === '黄金' ? '金' : reward[1]}` : event.title;
        if (/金|掠夺|贸易|商贸|返|税|战利/.test(event.title + event.detail)) this.spawnTradeCoins(x, y, z);
        this.spawnFloatingLabel(x, y + 1.15, z, label, '#ffdb8e', 'civBonus');
        continue;
      }
      this.scatter(x, y + .12, z, 'spark', 0xffdb87, 12, 1.15, .69);
      this.marks.wave('impact', x, y + .065, z, 0xffd789, .88, 2.4, nodes.get(event.entityId)?.groundMarks.quaternion);
    }
  }

  update(dtSec: number, realDt = dtSec): void {
    this.particles.update(dtSec);
    this.marks.update(dtSec);
    this.naval.update(dtSec);
    this.shots.advance(dtSec);
    this.chantInk.uniforms.time!.value += dtSec;
    for (const { caster, target, ribbon } of this.chants.values()) {
      const a = caster.root.position, b = target.root.position;
      const fromY = a.y + caster.modelHeight * .72, toY = b.y + target.modelHeight * .55;
      const direction = this.chantDirection.set(b.x - a.x, toY - fromY, b.z - a.z);
      const length = direction.length();
      ribbon.visible = length > .03 && this.isVisible(a.x, a.z) && this.isVisible(b.x, b.z);
      if (!ribbon.visible) continue;
      ribbon.position.set((a.x + b.x) / 2, (fromY + toY) / 2, (a.z + b.z) / 2);
      ribbon.quaternion.setFromUnitVectors(this.up, direction.multiplyScalar(1 / length));
      ribbon.scale.y = length;
    }
    this.overlay.update(dtSec, realDt);
  }

  drawOverlay(ctx: CanvasRenderingContext2D, viewportRect: DOMRect, cameraRig: IsometricCameraRig,
    nodes: Iterable<OverlayNode>, selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null, hoveredId?: EntityId | null, hovered?: OverlayNode | null): void {
    this.overlay.drawOverlay(ctx, viewportRect, cameraRig, nodes, selectedIds, hoverBadge, hoveredId, hovered);
  }

  dispose(): void {
    this.particles.dispose();
    this.marks.dispose();
    this.naval.dispose();
    for (const motes of this.siteMotes.values()) motes.removeFromParent();
    this.siteMotes.clear();
    for (const { ribbon } of this.chants.values()) ribbon.removeFromParent();
    for (const guard of this.guards.values()) guard.removeFromParent();
    this.chants.clear();
    this.guards.clear();
    this.shots.dispose();
    this.overlay.clear();
    for (const resource of [this.moteInk, this.moteGeo, this.chantInk, this.chantGeo, this.guardInk, this.stepGeo]) resource.dispose();
  }
}
