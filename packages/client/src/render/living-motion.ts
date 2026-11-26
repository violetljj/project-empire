import * as THREE from 'three';
import { MILLI_TILE, SIM_TPS, type EntityActionState, type EntityDef, type EntityRenderState } from '@empire/contracts';

const tau = 2 * Math.PI;
const { clamp, damp, smoothstep } = THREE.MathUtils;
const yawFromFacing = (e: EntityRenderState) => Math.PI / 2 - THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
const idle = ['idle'], walk = ['walk', 'idle'], hammer = ['build', 'gather', 'attack', 'idle'];
const priority: Partial<Record<EntityActionState, string[]>> = {
  gathering: ['gather', 'attack', 'idle'], building: hammer, repairing: hammer,
  attacking: ['attack', 'idle'], dead: ['death', 'idle'],
};

// The shipped quadrupeds have rigid ears in the head mesh. A relative morph
// raises the outer ear tips independently of the animated neck and planted feet.
const earShapes = new WeakMap<THREE.BufferGeometry, { geometry: THREE.BufferGeometry; users: number }>();
function addEarFlick(neck: THREE.Object3D) {
  const mesh = neck.children.find((part): part is THREE.Mesh => part instanceof THREE.Mesh);
  if (!mesh || mesh.morphTargetInfluences?.length) return;
  const source = mesh.geometry;
  let shape = earShapes.get(source);
  if (!shape) {
    const geometry = source.clone();
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox!;
    const pos = geometry.getAttribute('position');
    const delta = new THREE.Float32BufferAttribute(new Float32Array(pos.count * 3), 3);
    for (let i = 0; i < pos.count; i++) {
      const side = 2 * (pos.getX(i) - min.x) / (max.x - min.x || 1) - 1;
      const height = (pos.getY(i) - min.y) / (max.y - min.y || 1);
      // Ears project laterally at eye level, below the deer's antlers.
      const ear = smoothstep(Math.abs(side), .45, .95) * smoothstep(height, .29, .43) * (1 - smoothstep(height, .71, .77));
      delta.setXYZ(i, 0, ear * .065 * (max.x - min.x), -ear * .032 * (max.x - min.x));
    }
    geometry.morphTargetsRelative = true;
    geometry.morphAttributes.position = [delta];
    shape = { geometry, users: 0 };
    earShapes.set(source, shape);
  }
  const shared = shape;
  shared.users++;
  mesh.geometry = shared.geometry;
  mesh.updateMorphTargets();
  return {
    weights: mesh.morphTargetInfluences!,
    dispose() {
      mesh.geometry = source;
      mesh.morphTargetInfluences = undefined;
      mesh.morphTargetDictionary = undefined;
      if (--shared.users === 0) { shared.geometry.dispose(); earShapes.delete(source); }
    },
  };
}

/** Drives only the visual model. The ground anchor, orders and simulation positions stay authoritative. */
export class LivingMotion {
  readonly mixer: THREE.AnimationMixer | null;
  readonly deathClip?: THREE.AnimationAction;
  currentYaw: number;
  isTranslating = false;
  private readonly clips = new Map<string, THREE.AnimationAction>();
  private activeClip?: THREE.AnimationAction;
  private readonly animal: boolean;
  private readonly mobile: boolean;
  private readonly mounted: boolean;
  private readonly vehicle: boolean;
  private readonly ranged: boolean;
  private readonly nominalSpeed: number;
  private readonly reload: number;
  private readonly restPosition: THREE.Vector3;
  private readonly restScale: THREE.Vector3;
  private readonly neck?: THREE.Object3D;
  private readonly authoredNeck = new THREE.Quaternion();
  private readonly ears?: ReturnType<typeof addEarFlick>;
  private neckOffset = false;
  private readonly animPhase: number;
  private time: number;
  private stride: number;
  private nextAttack = 0;
  private pulse = 1;
  private gaitTimer = 0;
  private travelSpeed = 0;
  private stepTravel: number;
  private targetYaw: number;
  private pitch = 0;
  private bank = 0;
  private felled = false;

  constructor(e: EntityRenderState, private readonly model: THREE.Group, animations: readonly THREE.AnimationClip[], def?: EntityDef) {
    const tags = def?.tags ?? [];
    this.animal = tags.includes('herdable') || tags.includes('huntable');
    this.mobile = e.kind === 'unit' || this.animal;
    this.mounted = tags.includes('cavalry') || tags.includes('camel');
    this.vehicle = tags.includes('siege') || tags.includes('trade');
    this.ranged = tags.includes('ranged');
    this.nominalSpeed = def?.locomotion ? def.locomotion.speedMilliPerTick * SIM_TPS / MILLI_TILE : this.animal ? .65 : 1.7;
    this.reload = (def?.combat?.weapons[0]?.reloadTicks ?? SIM_TPS) / SIM_TPS;
    this.currentYaw = this.targetYaw = yawFromFacing(e);
    this.restPosition = model.position.clone();
    this.restScale = model.scale.clone();
    // Multiplicative hashing spreads adjacent spawn IDs around a full cycle.
    this.animPhase = (Math.imul(e.id, 0x9e3779b1) >>> 0) / 0x100000000;
    this.time = this.animPhase * 12;
    this.stride = this.animPhase * tau;
    this.stepTravel = this.animPhase * .32;
    this.mixer = animations.length ? new THREE.AnimationMixer(model) : null;
    if (this.mixer) for (const clip of animations) this.clips.set(clip.name, this.mixer.clipAction(clip));
    this.deathClip = this.clips.get('death');
    if (this.mobile) model.rotation.set(0, this.currentYaw, 0, 'YXZ');
    if (this.animal) {
      this.neck = model.getObjectByName('Neck') ?? model.getObjectByName('Face') ?? model.getObjectByName('Head');
      if (this.neck) this.ears = addEarFlick(this.neck);
    }
    this.play(e.action);
    this.mixer?.update(0);
  }

  sync(e: EntityRenderState, dx: number, dz: number, ticks: number, felled = false): void {
    this.travelSpeed = Math.hypot(dx, dz) * SIM_TPS / ticks;
    if (felled && !this.felled && this.animal) {
      this.restoreNeck();
      if (this.ears) this.ears.weights[0] = 0;
      this.mixer?.stopAllAction();
      this.model.scale.copy(this.restScale);
      // ResourceVisual.sync already set height and rotation, including a carcass
      // first seen fully settled. Only remove our horizontal impulse.
      this.model.position.x = this.restPosition.x;
      this.model.position.z = this.restPosition.z;
      this.isTranslating = false;
    }
    this.felled = felled;
    if (this.animal) {
      if (!felled && this.travelSpeed > .01) this.targetYaw = Math.atan2(dx, dz);
    } else if (e.kind === 'unit') this.targetYaw = yawFromFacing(e);
    else if (e.kind === 'resource' && !felled) this.model.rotation.y = THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
  }

  private play(action: EntityActionState): void {
    if (!this.mixer) return;
    const names = this.isTranslating && action !== 'dead' ? walk : priority[action] ?? idle;
    for (const name of names) {
      const next = this.clips.get(name);
      if (!next) continue;
      if (this.activeClip === next) return;
      next.reset();
      if (name === 'walk' || name === 'idle') next.time = this.animPhase * next.getClip().duration;
      if (name === 'attack' && action === 'attacking') next.setDuration(this.reload);
      else next.setEffectiveTimeScale(1);
      if (this.activeClip) {
        const fade = name === 'walk' ? .03 : .09;
        next.fadeIn(fade);
        this.activeClip.fadeOut(fade);
      }
      next.play();
      this.activeClip = next;
      return;
    }
  }

  strike(): void { this.pulse = 0; }

  private restoreNeck(): void {
    if (this.neckOffset) this.neck!.quaternion.copy(this.authoredNeck);
    this.neckOffset = false;
  }

  /** Returns a single footfall when the interpolated actor has travelled one step. */
  frame(e: EntityRenderState, distance: number, dt: number, gameDt: number, normal: THREE.Vector3): boolean {
    if (this.felled || gameDt <= 0) return false;
    if (!this.mobile) { this.mixer?.update(gameDt); return false; }
    const moving = this.travelSpeed > (this.isTranslating ? .08 : .16);
    this.gaitTimer = moving === this.isTranslating ? 0 : this.gaitTimer + dt;
    if (this.gaitTimer >= (moving ? .03 : .09)) {
      this.isTranslating = moving;
      this.gaitTimer = 0;
    }
    this.play(e.action);
    if (this.activeClip?.getClip().name === 'walk') {
      // Render interpolation can briefly exhaust its snapshot. Freeze the planted
      // foot in that interval; scaling game time again here would double fast-forward.
      this.activeClip.setEffectiveTimeScale(distance / (gameDt * Math.max(.01, this.nominalSpeed)));
    }
    this.restoreNeck();
    this.mixer?.update(gameDt);
    this.time += gameDt;
    this.stride += distance * (this.animal ? 18 : 15);
    const turn = this.targetYaw - this.currentYaw;
    const delta = Math.atan2(Math.sin(turn), Math.cos(turn)) * (1 - Math.exp(-13 * dt));
    this.currentYaw += delta;
    const forwardX = Math.sin(this.currentYaw), forwardZ = Math.cos(this.currentYaw);
    if (this.mounted || this.vehicle) {
      const incline = Math.atan2(normal.x * forwardX + normal.z * forwardZ, normal.y);
      this.pitch = damp(this.pitch, clamp(incline, -.38, .38), 8, dt);
    }
    const movingBank = this.isTranslating && !this.vehicle ? (this.mounted ? .055 : .032) : 0;
    this.bank = damp(this.bank, clamp(-delta / Math.max(.001, dt) * movingBank, -.16, .16), 12, dt);
    if (e.action === 'attacking' && !this.isTranslating) {
      this.nextAttack -= gameDt;
      if (this.nextAttack <= 0) { this.strike(); this.nextAttack = this.reload; }
    } else this.nextAttack = 0;
    this.pulse = Math.min(1, this.pulse + gameDt / .24);
    const impulse = Math.sin(tau * this.pulse) * (1 - this.pulse) ** 2;
    const thrust = impulse * (e.action === 'attacking' && this.ranged ? -.053 : .055);
    const idle = !this.isTranslating && !this.vehicle;
    const breath = idle ? Math.sin(this.time * 2.8) : 0;
    const sway = idle ? Math.sin(this.time * 1.56) : 0;
    const grazing = this.animal && idle ? smoothstep(Math.sin(this.time * .85), -.30, .72) : 0;
    if (this.neck && idle) {
      this.authoredNeck.copy(this.neck.quaternion);
      this.neck.rotateX(.34 * grazing - .06 + .018 * Math.cos(this.time * 5) * grazing);
      this.neck.rotateZ(.065 * sway * (1 - grazing));
      this.neckOffset = true;
    }
    if (this.ears) {
      const flick = (this.time % 3.9) / .24;
      this.ears.weights[0] = flick < 1 ? Math.sin(Math.PI * flick) ** 2 : 0;
    }
    const bodyStep = this.isTranslating && this.activeClip?.getClip().name !== 'walk';
    const bob = bodyStep ? Math.abs(Math.sin(this.stride)) * .028 : 0;
    const chargeLean = this.mounted && this.isTranslating && e.chargeReady ? .065 : 0;
    const fallbackNod = this.neck ? 0 : grazing * .11;
    this.model.scale.y = this.restScale.y * (1 + breath * .009);
    this.model.position.set(this.restPosition.x + thrust * forwardX, this.restPosition.y + bob, this.restPosition.z + thrust * forwardZ);
    this.model.rotation.set(this.pitch + chargeLean + fallbackNod + impulse * .085, this.currentYaw + sway * .015,
      this.bank + sway * .007 + (bodyStep ? .025 * Math.sin(this.stride) : 0), 'YXZ');
    if (!this.isTranslating) return false;
    const heavy = e.chargeReady || (e.kind === 'unit' && (e.garrisonCount ?? 0) > 0);
    const spacing = heavy ? .32 : this.mounted || this.vehicle ? .79 : .58;
    this.stepTravel += distance;
    if (this.stepTravel < spacing) return false;
    this.stepTravel %= spacing;
    return true;
  }

  dispose(): void {
    this.restoreNeck();
    this.mixer?.stopAllAction();
    this.mixer?.uncacheRoot(this.model);
    this.ears?.dispose();
  }
}
