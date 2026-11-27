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

// Older rigid heads have no ear bones. Share one tip morph across their instances.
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

// GLB bakes often key an unchanged bone transform in every clip. Leave that binding
// to the rest pose only if every take agrees, including the fall and work actions.
const clipSets = new WeakMap<readonly THREE.AnimationClip[], THREE.AnimationClip[]>();
function movingTracks(model: THREE.Group, clips: readonly THREE.AnimationClip[]): THREE.AnimationClip[] {
  const cached = clipSets.get(clips);
  if (cached) return cached;
  const keep = new Set<string>();
  for (const clip of clips) for (const track of clip.tracks) {
    if (keep.has(track.name)) continue;
    const { nodeName, propertyName } = THREE.PropertyBinding.parseTrackName(track.name);
    const bone = model.getObjectByName(nodeName), mode = track.getInterpolation();
    const rest = bone instanceof THREE.Bone && (propertyName === 'quaternion' || propertyName === 'position' || propertyName === 'scale')
      ? bone[propertyName].toArray() : undefined;
    if (!rest || (mode !== THREE.InterpolateDiscrete && mode !== THREE.InterpolateLinear) || track.getValueSize() !== rest.length ||
        track.values.some((value, i) => Math.abs(value - rest[i % rest.length]!) > 1e-7)) keep.add(track.name);
  }
  const trimmed = clips.map(clip => new THREE.AnimationClip(clip.name, clip.duration, clip.tracks.filter(t => keep.has(t.name)), clip.blendMode));
  clipSets.set(clips, trimmed);
  return trimmed;
}

// M9 rigs keep Blender's local Z up and -Y forward below their converted root.
const offset = new THREE.Quaternion();
class Joint {
  private readonly authored = new THREE.Quaternion();
  private applied = false;
  constructor(readonly node: THREE.Object3D) {}

  pose(pitch: number, roll: number, yaw: number): void {
    if (!(pitch || roll || yaw)) return;
    this.authored.copy(this.node.quaternion);
    // Small-angle quaternion. Keep the authored pose intact even on unkeyed bones.
    this.node.quaternion.multiply(offset.set(pitch * .5, roll * .5, yaw * .5, 1).normalize());
    this.applied = true;
  }
  restore(): void {
    if (this.applied) this.node.quaternion.copy(this.authored);
    this.applied = false;
  }
}

// The retirement controller stops the live mixer before it starts the fall.
// Capture only on handoff so its first 100 ms blend from the last rendered pose.
class FallAction extends THREE.AnimationAction {
  private pose?: THREE.AnimationAction;
  capture(model: THREE.Group, actions: (THREE.AnimationAction | undefined)[]): void {
    const keyed = new Set(actions.flatMap(a => a?.getClip().tracks.map(t => THREE.PropertyBinding.parseTrackName(t.name).nodeName) ?? []));
    const tracks: THREE.KeyframeTrack[] = [];
    model.traverse(node => {
      if (!(node instanceof THREE.Bone) && !keyed.has(node.name)) return;
      tracks.push(new THREE.QuaternionKeyframeTrack(node.name + '.quaternion', [0], node.quaternion.toArray()),
        new THREE.VectorKeyframeTrack(node.name + '.position', [0], node.position.toArray()),
        new THREE.VectorKeyframeTrack(node.name + '.scale', [0], node.scale.toArray()));
    });
    this.pose = this.getMixer().clipAction(new THREE.AnimationClip('last living pose', 1, tracks));
  }
  override play(): this {
    super.play();
    this.pose?.play().crossFadeTo(this, .10, false);
    this.pose = undefined;
    return this;
  }
}

export class LivingMotion {
  readonly mixer: THREE.AnimationMixer | null;
  currentYaw: number;
  isTranslating = false;
  private readonly clips = new Map<string, THREE.AnimationAction>();
  private active?: THREE.AnimationAction;
  private outgoing?: THREE.AnimationAction;
  private fadeEnd = 0;
  private readonly fall?: FallAction;
  private readonly animal: boolean;
  private readonly mobile: boolean;
  private readonly mounted: boolean;
  private readonly vehicle: boolean;
  private readonly ranged: boolean;
  private readonly nominalSpeed: number;
  private readonly reload: number;
  private readonly restPosition: THREE.Vector3;
  private readonly restScale: THREE.Vector3;
  private readonly joints: Joint[] = [];
  private head?: Joint;
  private chest?: Joint;
  private elbowL?: Joint;
  private elbowR?: Joint;
  private horseHead?: Joint;
  private tail?: Joint;
  private neck?: Joint;
  private earL?: Joint;
  private earR?: Joint;
  private bakedGraze = false;
  private ears?: ReturnType<typeof addEarFlick>;
  private readonly phase: number;
  private time: number;
  private stride: number;
  private stepTravel: number;
  private workWeight = 0;
  private pulse = 1;
  private gaitTimer = 0;
  private smoothedSpeed = 0;
  private travelSpeed = 0;
  private targetYaw: number;
  private lean = 0;
  private pitch = 0;
  private bank = 0;
  private felled = false;
  private pendingTime = 0;
  private pendingFrame = 0;
  private pendingTravel = 0;
  private posedInView = false;

  constructor(e: EntityRenderState, private readonly model: THREE.Group, animations: readonly THREE.AnimationClip[], def?: EntityDef) {
    const tags = def?.tags ?? [];
    this.animal = tags.includes('herdable') || tags.includes('huntable');
    this.mobile = e.kind === 'unit' || this.animal;
    this.mounted = tags.includes('cavalry') || tags.includes('camel');
    this.vehicle = tags.includes('siege') || tags.includes('trade');
    this.ranged = tags.includes('ranged');
    this.nominalSpeed = def?.locomotion ? def.locomotion.speedMilliPerTick * SIM_TPS / MILLI_TILE : this.animal ? .65 : 1.7;
    this.reload = (def?.combat?.weapons[0]?.reloadTicks ?? SIM_TPS) / SIM_TPS;
    this.restPosition = model.position.clone();
    this.restScale = model.scale.clone();
    this.currentYaw = this.targetYaw = yawFromFacing(e);
    this.phase = (Math.imul(e.id, 0x9e3779b1) >>> 0) / 0x100000000;
    this.time = this.phase * 12;
    this.stride = this.phase * tau;
    this.stepTravel = this.phase * .32;
    this.mixer = animations.length ? new THREE.AnimationMixer(model) : null;
    if (this.mixer) for (const clip of movingTracks(model, animations)) {
      const action = clip.name === 'death' ? this.fall = new FallAction(this.mixer, clip) : this.mixer.clipAction(clip);
      this.clips.set(clip.name, action);
    }
    if (this.mobile) model.rotation.set(0, this.currentYaw, 0, 'YXZ');
    if (this.mobile && !this.vehicle) {
      this.head = this.joint('Head', 'Face');
      if (this.animal) {
        this.neck = this.joint('Neck');
        this.earL = this.joint('EarL');
        this.earR = this.joint('EarR');
        this.bakedGraze = animations.find(clip => clip.name === 'idle')?.tracks.some(track =>
          track.name === this.neck?.node.name + '.quaternion' || track.name === this.head?.node.name + '.quaternion') ?? false;
        const rigid = this.neck ?? this.head;
        if (!this.earL && !this.earR && rigid) this.ears = addEarFlick(rigid.node);
      } else {
        this.chest = this.joint('Chest', 'Spine');
        this.elbowL = this.joint('ForeL', 'Fore.L', 'ArmL', 'Arm.L');
        this.elbowR = this.joint('ForeR', 'Fore.R', 'ArmR', 'Arm.R');
        if (this.mounted) { this.horseHead = this.joint('HorseHead'); this.tail = this.joint('Tail'); }
      }
    }
    this.play(e.action);
    this.mixer?.update(0);
  }

  private joint(...names: string[]): Joint | undefined {
    for (const name of names) {
      const node = this.model.getObjectByName(name);
      if (node) { const joint = new Joint(node); this.joints.push(joint); return joint; }
    }
  }
  get deathClip(): THREE.AnimationAction | undefined {
    this.fall?.capture(this.model, [this.active, this.outgoing]);
    this.restorePose();
    return this.fall;
  }
  private restorePose(): void { for (const joint of this.joints) joint.restore(); }

  sync(e: EntityRenderState, dx: number, dz: number, ticks: number, felled = false): void {
    this.travelSpeed = Math.hypot(dx, dz) * SIM_TPS / ticks;
    if (felled && !this.felled && this.animal) {
      this.restorePose();
      if (this.ears) this.ears.weights[0] = 0;
      this.mixer?.stopAllAction();
      this.model.scale.copy(this.restScale);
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
    if (this.outgoing) {
      if (this.mixer.time < this.fadeEnd && action !== 'dead') return;
      this.outgoing.stop();
      this.outgoing = undefined;
    }
    const names = this.isTranslating && action !== 'dead' ? walk : priority[action] ?? idle;
    for (const name of names) {
      const next = this.clips.get(name);
      if (!next) continue;
      if (this.active === next) return;
      next.reset();
      if (name === 'walk' || name === 'idle') next.time = this.phase * next.getClip().duration;
      if (name === 'attack' && action === 'attacking') next.setDuration(this.reload);
      else next.setEffectiveTimeScale(1);
      if (name === 'death') { next.setLoop(THREE.LoopOnce, 1); next.clampWhenFinished = true; }
      if (this.active) {
        const from = this.active.getClip().name;
        const fade = name === 'death' ? .10 : name === 'attack' || from === 'attack' ? .12 :
          name === 'walk' || from === 'walk' ? .16 : .15;
        this.active.crossFadeTo(next, fade, false);
        this.outgoing = this.active;
        this.fadeEnd = this.mixer.time + fade;
      }
      this.active = next.play();
      return;
    }
  }

  strike(): void { this.pulse = 0; }

  get animated(): boolean { return !this.felled && (this.mobile || this.mixer !== null); }

  frame(e: EntityRenderState, distance: number, dt: number, gameDt: number, normal: THREE.Vector3,
    due: boolean): boolean | undefined {
    this.pendingTime += gameDt;
    this.pendingFrame += dt;
    this.pendingTravel += distance;
    if (!due && this.posedInView) return;
    this.posedInView = true;
    const step = this.pose(e, this.pendingTravel, this.pendingFrame, this.pendingTime, normal);
    this.pendingTime = this.pendingFrame = this.pendingTravel = 0;
    return step;
  }

  hidePose(): void {
    if (!this.posedInView) return;
    this.posedInView = false;
    this.pendingTime = this.pendingFrame = this.pendingTravel = 0;
  }

  private pose(e: EntityRenderState, distance: number, dt: number, gameDt: number, normal: THREE.Vector3): boolean {
    if (this.felled || gameDt <= 0) return false;
    if (!this.mobile) { this.mixer?.update(gameDt); return false; }
    const previous = this.smoothedSpeed;
    this.smoothedSpeed = damp(previous, this.travelSpeed, 10, gameDt);
    const speed = this.smoothedSpeed / this.nominalSpeed;
    const moving = this.travelSpeed > (this.isTranslating ? .08 : .18);
    this.gaitTimer = moving === this.isTranslating ? 0 : this.gaitTimer + gameDt;
    if (this.gaitTimer >= (moving ? .055 : .12)) { this.isTranslating = moving; this.gaitTimer = 0; }
    this.restorePose();
    this.play(e.action);
    const walkClip = this.clips.get('walk');
    if (walkClip && (this.active === walkClip || this.outgoing === walkClip)) {
      walkClip.setEffectiveTimeScale(clamp(speed, .72, 1.75));
    }
    this.mixer?.update(gameDt);
    if (e.action === 'dead') return false;
    this.time += gameDt;
    const turn = this.targetYaw - this.currentYaw;
    const delta = Math.atan2(Math.sin(turn), Math.cos(turn)) * (1 - Math.exp(-13 * dt));
    this.currentYaw += delta;
    const fx = Math.sin(this.currentYaw), fz = Math.cos(this.currentYaw);
    const gait = smoothstep(speed, .035, .85);
    const incline = Math.atan2(normal.x * fx + normal.z * fz, normal.y);
    const slope = this.mounted || this.vehicle ? clamp(incline, -.38, .38) : -clamp(incline, -.32, .32) * .22 * gait;
    this.pitch = damp(this.pitch, slope, 8, dt);
    this.bank = damp(this.bank, this.vehicle ? 0 : clamp(-delta / dt * gait * (this.mounted ? .052 : .018), -.14, .14), 12, dt);
    const accel = (this.smoothedSpeed - previous) / (gameDt * this.nominalSpeed);
    const cruise = this.mounted ? (e.chargeReady ? .174 : .11) : .077;
    const momentum = clamp(speed * cruise + accel * .045, -.095, this.mounted ? .225 : .14);
    this.lean = damp(this.lean, momentum, 16, gameDt);

    const walking = walkClip && this.active === walkClip;
    this.stride = walking ? tau * walkClip.time / walkClip.getClip().duration : this.stride + this.smoothedSpeed * gameDt * 15;
    const step = Math.sin(this.stride) * gait;
    const atRest = 1 - gait;
    const working = e.action === 'attacking' || e.action === 'gathering' || e.action === 'building' || e.action === 'repairing';
    this.workWeight = damp(this.workWeight, working ? 1 : 0, 18, gameDt);
    const quiet = atRest * (1 - this.workWeight);
    const breath = Math.sin(this.time * 2.35) * quiet;
    const weight = Math.sin(this.time * 1.45) * quiet;
    const take = working ? this.active : this.outgoing;
    const beat = take ? take.time / take.getClip().duration : this.time / this.reload;
    const swing = Math.sin(tau * (beat - .12)) * atRest * this.workWeight;
    this.pulse = Math.min(1, this.pulse + gameDt / .25);
    const hit = this.pulse < 1 ? Math.sin(tau * this.pulse) * (1 - this.pulse) ** 2 : 0;
    const release = e.action === 'attacking' ? Math.max(0, swing) ** 5 * atRest : 0;
    const impulse = (hit + release) * (this.ranged && e.action === 'attacking' ? -1 : 1);
    const period = 3.2 + 3.6 * this.phase, cycle = this.time / period;
    const glance = (cycle % 1) * period / 1.35;
    const look = glance < 1 ? Math.sin(Math.PI * glance) ** 2 * (Math.floor(cycle) % 2 ? 1 : -1) * quiet : 0;
    let fallbackNod = 0;
    if (this.animal) {
      const graze = this.bakedGraze ? 0 : smoothstep(Math.sin(this.time * .93), -.32, .73) * quiet;
      const neck = this.neck ?? this.head;
      neck?.pose(.39 * graze, 0, this.head === neck || !this.head ? look * .11 : 0);
      if (this.head && this.head !== neck) this.head.pose(0, 0, look * .11);
      if (!neck) fallbackNod = graze * .12;
      const t = this.time % (2.7 + this.phase), flick = t < .23 ? Math.sin(Math.PI * t / .23) ** 2 : 0;
      this.earL?.pose(0, flick * .105, 0);
      this.earR?.pose(0, -flick * .065, 0);
      if (this.ears) this.ears.weights[0] = flick;
    } else if (!this.vehicle) {
      this.chest?.pose(.90 * this.lean + breath * .012 + impulse * .048, weight * .013, -.046 * step + .095 * swing - .075 * hit);
      this.head?.pose(0, 0, look * .19 + .023 * step);
      this.elbowL?.pose(.039 * step, 0, 0);
      this.elbowR?.pose(-.039 * step, 0, 0);
      this.horseHead?.pose(step * .035 + breath * .018, 0, look * .08);
      this.tail?.pose(0, 0, step * .095 + look * .24);
    }
    const bodyLean = this.vehicle ? 0 : this.chest ? this.lean * .10 : this.lean * (this.animal ? .24 : 1);
    const thrust = impulse * .05;
    const bob = walkClip ? 0 : Math.abs(step) * .026;
    this.model.scale.y = this.restScale.y * (1 + breath * (this.chest ? .003 : .007));
    this.model.position.set(this.restPosition.x + fx * thrust + fz * weight * .008, this.restPosition.y + bob,
      this.restPosition.z + fz * thrust - fx * weight * .008);
    this.model.rotation.set(this.pitch + bodyLean + fallbackNod + impulse * .042, this.currentYaw, this.bank + weight * .008, 'YXZ');
    if (!this.isTranslating) return false;
    const heavy = e.chargeReady || (e.kind === 'unit' && (e.garrisonCount ?? 0) > 0);
    const spacing = heavy ? .32 : this.mounted || this.vehicle ? .79 : .58;
    this.stepTravel += distance;
    if (this.stepTravel < spacing) return false;
    this.stepTravel %= spacing;
    return true;
  }

  dispose(): void {
    this.restorePose();
    this.mixer?.stopAllAction();
    this.mixer?.uncacheRoot(this.model);
    this.ears?.dispose();
  }
}
