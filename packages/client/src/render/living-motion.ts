import * as THREE from 'three';
import { MILLI_TILE, SIM_TPS, type EntityActionState, type EntityDef, type EntityRenderState } from '@empire/contracts';
import '../assets/model-skinning.js';
import { hasFixedCombatFacing } from './building-placement-facing.js';
import { EntityGroup } from './render-budget.js';

const tau = 2 * Math.PI;
const { clamp, damp, smoothstep } = THREE.MathUtils;
// Most channels are already settled (no recoil, turn, brace or grade).
function approach(current: number, target: number, rate: number, dt: number): number {
  return current === target ? target : damp(current, target, rate, dt);
}
const yawFromFacing = (e: EntityRenderState) => Math.PI / 2 - THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
const idle = ['idle'], walk = ['walk', 'idle'], hammer = ['build', 'gather', 'attack', 'idle'];
const isWork = (state: EntityActionState) => state === 'gathering' || state === 'building' || state === 'repairing';
const priority: Partial<Record<EntityActionState, string[]>> = {
  gathering: ['gather', 'attack', 'idle'], building: hammer, repairing: hammer,
  dead: ['death', 'idle'],
};

const changingTakes = new WeakMap<THREE.AnimationClip, boolean>();
function changesWithTime(clip: THREE.AnimationClip): boolean {
  let moving = changingTakes.get(clip);
  if (moving === undefined) {
    moving = clip.tracks.some(track => {
      const mode = track.getInterpolation(), width = track.getValueSize();
      if (mode !== THREE.InterpolateLinear && mode !== THREE.InterpolateDiscrete) return true;
      for (let i = width; i < track.values.length; ++i)
        if (track.values[i] !== track.values[i % width]) return true;
      return false;
    });
    changingTakes.set(clip, moving);
  }
  return moving;
}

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

// The GLBs key every joint channel, even on takes that never move it.
// For normal blends Three fills a missing weight with the binding's original pose:
// fading out the last animated take therefore still moves the joint back to rest.
const clipSets = new WeakMap<readonly THREE.AnimationClip[], THREE.AnimationClip[]>();
function movingTracks(model: THREE.Group, clips: readonly THREE.AnimationClip[]): THREE.AnimationClip[] {
  const cached = clipSets.get(clips);
  if (cached) return cached;
  const bindings = new Map<string, readonly number[] | null>();
  const moving = (track: THREE.KeyframeTrack) => {
    const interpolation = track.getInterpolation();
    if (interpolation !== THREE.InterpolateDiscrete && interpolation !== THREE.InterpolateLinear) return true;
    let rest = bindings.get(track.name);
    if (rest === undefined) {
      const path = THREE.PropertyBinding.parseTrackName(track.name), property = path.propertyName;
      const bone = model.getObjectByName(path.nodeName);
      rest = bone instanceof THREE.Bone && !path.objectName && path.propertyIndex === undefined &&
        (property === 'quaternion' || property === 'position' || property === 'scale') ? bone[property].toArray() : null;
      bindings.set(track.name, rest);
    }
    if (!rest || rest.length !== track.getValueSize()) return true;
    const values = track.values;
    for (let i = 0; i < values.length; i++)
      if (Math.abs(values[i]! - rest[i % rest.length]!) > 1e-7) return true;
    return false;
  };
  const trimmed = clips.map(clip => clip.blendMode !== THREE.NormalAnimationBlendMode ? clip :
    new THREE.AnimationClip(clip.name, clip.duration, clip.tracks.filter(moving), clip.blendMode));
  clipSets.set(clips, trimmed);
  return trimmed;
}

// M9 rigs keep Blender's local Z up and -Y forward below their converted root.
const offset = new THREE.Quaternion();
class Joint {
  private readonly authored = new THREE.Quaternion();
  private restHeight?: number;
  private applied = false;
  constructor(readonly node: THREE.Object3D) {}

  pose(pitch: number, roll: number, yaw: number, lift = 0): void {
    if (!(pitch || roll || yaw || lift)) return;
    this.authored.copy(this.node.quaternion);
    if (lift) { this.restHeight = this.node.position.z; this.node.position.z += lift; }
    // Small-angle quaternion. Keep the authored pose intact even on unkeyed bones.
    this.node.quaternion.multiply(offset.set(pitch * .5, roll * .5, yaw * .5, 1).normalize());
    this.applied = true;
  }
  restore(): void {
    if (this.applied) this.node.quaternion.copy(this.authored);
    if (this.restHeight !== undefined) { this.node.position.z = this.restHeight; this.restHeight = undefined; }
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
  readonly isAnimal: boolean;
  private readonly mobile: boolean;
  private readonly building: boolean;
  private readonly fixedCombatFacing: boolean;
  private movingBuildingTake = false;
  private buildingPosePending = false;
  private readonly mounted: boolean;
  private readonly vehicle: boolean;
  private readonly ranged: boolean;
  private readonly nominalSpeed: number;
  private readonly reload: number;
  private readonly strideLength: number;
  private readonly tempoJitter: number;
  private readonly attack?: THREE.AnimationAction;
  private readonly walkAction?: THREE.AnimationAction;
  private state: EntityActionState;
  private cooldown: number;
  private burstPending: boolean;
  private burstLeft = 0;
  private flinchLeft = 0;
  private flinchPower = 0;
  private guard = 0;
  private brace = 0;
  private pivot = 0;
  private headLead = 0;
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
  private thighL?: Joint;
  private thighR?: Joint;
  private hull?: Joint;
  private proceduralGraze = false;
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
    const wildBeast = tags.includes('predator') || tags.includes('wildlife');
    this.isAnimal = tags.includes('herdable') || tags.includes('huntable') || wildBeast;
    this.mobile = e.kind === 'unit' || this.isAnimal;
    this.building = e.kind === 'building';
    this.fixedCombatFacing = hasFixedCombatFacing(def);
    this.mounted = tags.includes('cavalry') || tags.includes('camel');
    this.vehicle = tags.includes('siege') || tags.includes('trade') || tags.includes('ship');
    this.strideLength = this.vehicle ? 1.40 : this.mounted ? 2.05 : !this.isAnimal ? 1.15 :
      tags.includes('bear') ? 1.15 : tags.includes('predator') ? 1 : 1.05;
    this.ranged = tags.includes('ranged');
    this.nominalSpeed = def?.locomotion ? def.locomotion.speedMilliPerTick * SIM_TPS / MILLI_TILE : this.isAnimal ? .65 : 1.7;
    this.reload = (def?.combat?.weapons[0]?.reloadTicks ?? SIM_TPS) / SIM_TPS;
    this.restPosition = model.position.clone();
    this.restScale = model.scale.clone();
    this.currentYaw = this.targetYaw = yawFromFacing(e);
    this.phase = (Math.imul(e.id, 0x9e3779b1) >>> 0) / 0x100000000;
    this.tempoJitter = .94 + .12 * this.phase;
    this.state = e.action;
    this.cooldown = e.attackCooldownTicks ?? 0;
    this.burstPending = this.mobile && e.action === 'attacking';
    this.time = this.phase * 12;
    this.stride = this.phase * tau;
    this.stepTravel = this.phase * .32;
    this.mixer = animations.length ? new THREE.AnimationMixer(model) : null;
    if (this.mixer) for (const clip of movingTracks(model, animations)) {
      const action = clip.name === 'death' ? this.fall = new FallAction(this.mixer, clip) : this.mixer.clipAction(clip);
      this.clips.set(clip.name, action);
    }
    this.attack = (tags.includes('siege') && this.clips.get('fire')) || this.clips.get('attack');
    this.walkAction = this.clips.get('walk');
    if (tags.includes('ship')) this.hull = this.joint('Hull');
    if (this.mobile) model.rotation.set(0, this.currentYaw, 0, 'YXZ');
    if (this.mobile && !this.vehicle) {
      this.head = this.joint('Head', 'Face');
      this.thighL = this.joint(this.isAnimal ? 'ForeL' : 'Thigh.L', 'ThighL');
      this.thighR = this.joint(this.isAnimal ? 'ForeR' : 'Thigh.R', 'ThighR');
      if (this.isAnimal) {
        this.neck = this.joint('Neck');
        this.earL = this.joint('EarL');
        this.earR = this.joint('EarR');
        this.proceduralGraze = !wildBeast && !animations.find(clip => clip.name === 'idle')?.tracks.some(track =>
          track.name === this.neck?.node.name + '.quaternion' || track.name === this.head?.node.name + '.quaternion');
        const rigid = this.neck ?? this.head;
        if (!wildBeast && !this.earL && !this.earR && rigid) this.ears = addEarFlick(rigid.node);
      } else {
        this.chest = this.joint('Chest', 'Spine');
        this.elbowL = this.joint('ForeL', 'Fore.L', 'ArmL', 'Arm.L');
        this.elbowR = this.joint('ForeR', 'Fore.R', 'ArmR', 'Arm.R');
        if (this.mounted) { this.horseHead = this.joint('HorseHead'); this.tail = this.joint('Tail'); }
      }
    }
    this.play(e.action);
    this.mixer?.update(0);
    this.buildingPosePending = false;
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

  sync(e: EntityRenderState, dx: number, dz: number, ticks: number, felled = false, inView = true): void {
    const cooldown = e.attackCooldownTicks ?? 0;
    if (!inView) { this.burstPending = false; this.burstLeft = this.flinchLeft = 0; }
    else if (this.mobile && (cooldown > this.cooldown || e.action === 'attacking' && this.state !== 'attacking')) this.burstPending = true;
    this.cooldown = cooldown;
    if (this.building && this.state !== e.action) this.play(e.action);
    this.state = e.action;
    this.travelSpeed = dx || dz ? Math.sqrt(dx * dx + dz * dz) * SIM_TPS / ticks : 0;
    // Flock separation can slide an idle animal sideways without taking a step.
    if (this.isAnimal && e.action === 'idle') this.travelSpeed = 0;
    // Sheep and deer have a ResourceVisual fall. A hunted boar stays in the snapshot as food.
    const carcass = this.isAnimal && !!e.resourceFelled && !felled;
    if ((felled || carcass) && !this.felled && this.isAnimal) {
      if (carcass && this.posedInView && inView) this.fall?.capture(this.model, [this.active, this.outgoing]);
      this.restorePose();
      if (this.ears) this.ears.weights[0] = 0;
      this.mixer?.stopAllAction();
      this.model.scale.copy(this.restScale);
      this.model.position.x = this.restPosition.x;
      this.model.position.z = this.restPosition.z;
      this.isTranslating = false;
      if (carcass) {
        if (this.fall) {
          this.fall.clampWhenFinished = true;
          this.fall.reset().setLoop(THREE.LoopOnce, 1).play();
        } else this.model.rotation.z = Math.PI / 2;
      }
      if (this.model.parent instanceof EntityGroup) this.model.parent.invalidatePose();
    }
    this.felled = felled || carcass;
    if (carcass && (!inView || !this.posedInView) && this.fall?.isRunning()) {
      this.mixer?.update(this.fall.getClip().duration);
      if (this.model.parent instanceof EntityGroup) this.model.parent.invalidatePose();
    }
    if (this.isAnimal) {
      if (!this.felled && (e.action === 'moving' || e.action === 'attacking')) this.targetYaw = yawFromFacing(e);
    } else if (e.kind === 'unit') this.targetYaw = yawFromFacing(e);
    else if ((e.kind === 'resource' && !felled) || (e.kind === 'building' && !this.fixedCombatFacing && (
      (e.footprintTilesX ?? 1) === (e.footprintTilesY ?? 1) || e.defId.endsWith('_wall') || e.defId.endsWith('_gate')))) {
      const yaw = THREE.MathUtils.degToRad(e.facingMilliDeg / 1000);
      if (Math.abs(this.model.rotation.y - yaw) > 1e-4) {
        this.model.rotation.y = yaw;
        // Raised foundations wrap the model in an assembly below the batched entity root.
        let root = this.model.parent;
        while (root && !(root instanceof EntityGroup)) root = root.parent;
        if (root) root.invalidateMatrix();
        else this.model.updateMatrixWorld(true);
      }
    }
  }

  private play(action: EntityActionState): void {
    const burst = this.burstPending && action !== 'dead' && !isWork(action);
    this.burstPending = false;
    if (burst) this.pulse = 0;
    if (!this.mixer) return;
    if (this.outgoing && this.mixer.time >= this.fadeEnd) {
      this.outgoing.stop();
      this.outgoing = undefined;
    }
    if (!burst && this.burstLeft > .12 && action !== 'dead' && !isWork(action) &&
        !(this.isTranslating && action !== 'attacking')) return;
    const names = this.isTranslating && action !== 'dead' ? walk : priority[action] ?? idle;
    let next = burst ? this.attack : undefined;
    if (this.building) next = this.clips.get(action) ?? (isWork(action) ? this.clips.get('work') : undefined);
    for (let i = 0; !next && i < names.length; i++) next = this.clips.get(names[i]!);
    if (!next) {
      if (this.building && this.active) {
        this.outgoing?.stop();
        this.outgoing = this.active.fadeOut(.16);
        this.fadeEnd = this.mixer.time + .16;
        this.active = undefined;
      }
      return;
    }
    const oneShot = burst && next === this.attack;
    const once = oneShot || next === this.fall;
    if (next === this.active && !oneShot && next.loop === (once ? THREE.LoopOnce : THREE.LoopRepeat)) return;
    this.outgoing?.stop();
    this.outgoing = undefined;
    const { name, duration } = next.getClip();
    const fade = oneShot || this.burstLeft > 0 ? .12 : name === 'death' ? .10 : .16;
    this.burstLeft = oneShot ? Math.min(duration, Math.max(.55, this.reload * .85)) : 0;
    next.reset().setLoop(once ? THREE.LoopOnce : THREE.LoopRepeat, once ? 1 : Infinity);
    next.clampWhenFinished = next === this.fall;
    if (oneShot) next.setDuration(this.burstLeft);
    else if (isWork(action) && name !== 'idle' && name !== 'walk') next.setDuration(.82);
    else next.setEffectiveTimeScale(1);
    if (name === 'walk' || name === 'idle') {
      const from = this.active?.getClip();
      const phase = this.isAnimal && from && from.duration > 0 && (from.name === 'walk' || from.name === 'idle')
        ? this.active!.time / from.duration : this.phase;
      next.time = phase * duration;
    }
    if (this.active && this.active !== next) {
      this.active.crossFadeTo(next, fade, false);
      this.outgoing = this.active;
      this.fadeEnd = this.mixer.time + fade;
    }
    this.active = next.play();
    if (this.building) {
      this.movingBuildingTake = changesWithTime(next.getClip());
      this.buildingPosePending = true;
    }
  }

  strike(): void {
    if (isWork(this.state)) this.pulse = 0;
    else if (this.mobile) this.burstPending = true;
  }
  flinch(intensity = 1): void {
    this.flinchPower = clamp(intensity, .45, 1.15) * (this.vehicle ? .32 : 1);
    this.flinchLeft = .22;
  }

  get animated(): boolean {
    if (this.felled) return this.fall?.isRunning() === true;
    if (this.building) return this.buildingPosePending || !!this.outgoing || this.movingBuildingTake && !!this.active?.isRunning();
    return this.mobile || this.mixer !== null;
  }
  /** Far idle silhouettes can breathe on a slower clock after gait, recoil and flinch have settled. */
  get relaxedIdle(): boolean {
    return !this.isTranslating && this.travelSpeed === 0 && !this.burstPending && this.burstLeft === 0 &&
      this.flinchLeft === 0 && this.pulse === 1 && Math.abs(this.targetYaw - this.currentYaw) < .02;
  }

  frame(e: EntityRenderState, distance: number, dt: number, gameDt: number, normal: THREE.Vector3,
    due: boolean): boolean | undefined {
    if (this.building && !this.animated) return;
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
    if (gameDt <= 0) return false;
    if (this.felled || !this.mobile) {
      this.mixer?.update(gameDt);
      if (this.building) {
        this.buildingPosePending = false;
        if (this.outgoing && this.mixer!.time >= this.fadeEnd) {
          this.outgoing.stop();
          this.outgoing = undefined;
        }
      }
      return false;
    }
    const previous = this.smoothedSpeed;
    this.smoothedSpeed = approach(previous, this.travelSpeed, 10, gameDt);
    const speed = this.smoothedSpeed / this.nominalSpeed;
    const gaitSpeed = this.isAnimal ? this.smoothedSpeed : this.travelSpeed;
    const moving = gaitSpeed > (this.isTranslating ? .08 : .18);
    this.gaitTimer = moving === this.isTranslating ? 0 : this.gaitTimer + gameDt;
    const gaitDelay = moving ? .04 : this.isAnimal ? .16 : .06;
    if (this.gaitTimer >= gaitDelay) { this.isTranslating = moving; this.gaitTimer = 0; }
    this.restorePose();
    this.play(e.action);
    const walkClip = this.walkAction;
    if (walkClip && (this.active === walkClip || this.outgoing === walkClip)) {
      const cadence = this.smoothedSpeed / this.strideLength * walkClip.getClip().duration * this.tempoJitter;
      walkClip.setEffectiveTimeScale(clamp(cadence * (this.mounted && e.chargeReady ? 1.12 : 1), .72, 2.15));
    }
    this.mixer?.update(gameDt);
    if (e.action === 'dead') return false;
    this.burstLeft = Math.max(0, this.burstLeft - gameDt);
    this.guard = approach(this.guard, e.action === 'attacking' && this.burstLeft === 0 && !moving ? 1 : 0, 16, gameDt);
    this.brace = approach(this.brace, e.bracing && !moving ? 1 : 0, 16, gameDt);
    this.time += gameDt * this.tempoJitter * (1 + .35 * this.guard);
    const turn = this.targetYaw - this.currentYaw;
    const remaining = Math.abs(turn) <= Math.PI ? turn : Math.atan2(Math.sin(turn), Math.cos(turn));
    const pivoting = !this.isTranslating && !this.vehicle && Math.abs(remaining) > .14;
    const delta = remaining * (1 - Math.exp(-(pivoting ? 8.5 : 13) * dt));
    const lead = this.headLead = approach(this.headLead, pivoting ? clamp(remaining - delta, -.26, .26) : 0, 32, gameDt);
    this.pivot = approach(this.pivot, pivoting ? clamp(delta / Math.max(dt, .001), -5, 5) / 5 : 0, 18, gameDt);
    const shuffle = this.pivot * Math.sin(this.time * 22);
    this.currentYaw += delta;
    const fx = Math.sin(this.currentYaw), fz = Math.cos(this.currentYaw);
    const gait = smoothstep(speed, .035, .85);
    const incline = Math.atan2(normal.x * fx + normal.z * fz, normal.y);
    const slope = this.mounted || this.vehicle ? clamp(incline, -.38, .38) : -clamp(incline, -.32, .32) * .22 * gait;
    this.pitch = approach(this.pitch, slope, 8, dt);
    this.bank = approach(this.bank, this.vehicle || dt <= 0 ? 0 : clamp(-delta / dt * gait * (this.mounted ? .052 : .018), -.14, .14), 12, dt);
    const accel = (this.smoothedSpeed - previous) / (gameDt * this.nominalSpeed);
    const cruise = this.mounted ? (e.chargeReady ? .174 : .11) : .077;
    const momentum = clamp(speed * cruise + accel * .045, -.095, this.mounted ? .225 : .14);
    this.lean = approach(this.lean, momentum, 16, gameDt);

    const walking = walkClip && this.active === walkClip;
    this.stride = walking ? tau * walkClip.time / walkClip.getClip().duration : this.stride + this.smoothedSpeed * gameDt * 15;
    const step = Math.sin(this.stride) * gait;
    const atRest = 1 - gait;
    const working = this.burstLeft > 0 || isWork(e.action);
    this.workWeight = approach(this.workWeight, working ? 1 : 0, 18, gameDt);
    const quiet = atRest * (1 - this.workWeight);
    const breath = Math.sin(this.time * 2.35) * quiet;
    const weight = Math.sin(this.time * 1.45) * quiet;
    const take = working ? this.active : this.outgoing;
    const beat = take ? take.time / take.getClip().duration : this.time / this.reload;
    const swing = working ? Math.sin(tau * (beat - .12)) * atRest * this.workWeight : 0;
    this.pulse = Math.min(1, this.pulse + gameDt / .25);
    const hit = this.pulse < 1 ? Math.sin(tau * this.pulse) * (1 - this.pulse) ** 2 : 0;
    const release = e.action === 'attacking' ? Math.max(0, swing) ** 5 * atRest : 0;
    const impulse = (hit + release) * (this.ranged && e.action === 'attacking' ? -1 : 1);
    this.flinchLeft = Math.max(0, this.flinchLeft - gameDt);
    const recoil = this.flinchPower * (this.flinchLeft / .22) ** 2;
    this.hull?.pose(-.11 * recoil, .045 * recoil, 0);
    this.thighL?.pose(.13 * shuffle, 0, 0);
    this.thighR?.pose(-.13 * shuffle, 0, 0);
    const period = 3.2 + 3.6 * this.phase, cycle = this.time / period;
    const glance = (cycle % 1) * period / 1.35;
    const look = glance < 1 ? Math.sin(Math.PI * glance) ** 2 * (Math.floor(cycle) % 2 ? 1 : -1) * quiet : 0;
    let fallbackNod = 0;
    if (this.isAnimal) {
      const graze = this.proceduralGraze ? smoothstep(Math.sin(this.time * .93), -.32, .73) * quiet : 0;
      const neck = this.neck ?? this.head;
      neck?.pose(.39 * graze - .12 * recoil, 0, this.head === neck || !this.head ? look * .11 + lead : 0);
      if (this.head && this.head !== neck) this.head.pose(-.07 * recoil, 0, look * .11 + lead);
      if (!neck) fallbackNod = graze * .12;
      const t = this.time % (2.7 + this.phase), flick = t < .23 ? Math.sin(Math.PI * t / .23) ** 2 : 0;
      this.earL?.pose(0, flick * .105, 0);
      this.earR?.pose(0, -flick * .065, 0);
      if (this.ears) this.ears.weights[0] = flick;
    } else if (!this.vehicle) {
      this.chest?.pose(.90 * this.lean + breath * .012 + impulse * .048 + .075 * this.guard + .16 * this.brace - .18 * recoil,
        weight * .013 + .032 * recoil, -.046 * step + .095 * swing - .075 * hit + .07 * this.guard + .28 * lead,
        -.014 * this.guard - .028 * this.brace);
      this.head?.pose(-.11 * recoil, 0, lead + (pivoting ? 0 : look * .19) + .023 * step);
      this.elbowL?.pose(.039 * step - .15 * this.brace, 0, 0);
      this.elbowR?.pose(-.039 * step - .25 * this.brace, 0, 0);
      this.horseHead?.pose(step * .035 + breath * .018, 0, look * .08);
      this.tail?.pose(0, 0, step * .095 + look * .24);
    }
    const bodyLean = this.vehicle ? 0 : this.chest ? this.lean * .10 : this.lean * (this.isAnimal ? .24 : 1);
    const thrust = impulse * .05 - recoil * .055;
    const bob = (walkClip ? 0 : Math.abs(step) * .026) + Math.abs(shuffle) * .012;
    this.model.scale.y = this.restScale.y * (1 + breath * (this.chest ? .003 : .007));
    this.model.position.set(this.restPosition.x + fx * thrust + fz * weight * .008, this.restPosition.y + bob,
      this.restPosition.z + fz * thrust - fx * weight * .008);
    this.model.rotation.set(this.pitch + bodyLean + fallbackNod + impulse * .042 - recoil * .055,
      this.currentYaw, this.bank + weight * .008 + shuffle * .022, 'YXZ');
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
