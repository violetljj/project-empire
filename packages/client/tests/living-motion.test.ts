import * as THREE from 'three';
import { FogState, SIM_TPS, type EntityRenderState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it, vi } from 'vitest';
import { LivingMotion } from '../src/render/living-motion.js';
import { BuildingPlacementFacing } from '../src/render/building-placement-facing.js';
import { EntityFrame, hoverColor } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { SelectionRings } from '../src/render/selection-rings.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const up = new THREE.Vector3(0, 1, 0);
const dt = 1 / 60;

function rig(defId = 'spearman') {
  const entity: EntityRenderState = {
    id: 17, ownerId: 0, defId, kind: 'unit', archStyle: 'generic', age: 'feudal',
    x: 0, y: 0, z: 0, facingMilliDeg: 90000, hp: 40, maxHp: 40, action: 'idle',
  };
  const model = new THREE.Group();
  const chest = new THREE.Bone(), head = new THREE.Bone();
  chest.name = 'Chest';
  head.name = 'Head';
  chest.add(head);
  model.add(chest);
  const clips = ['idle', 'walk', 'attack', 'fire'].map(name =>
    new THREE.AnimationClip(name, name === 'walk' ? 1.04 : 1.13, []));
  // LivingMotion trims GLB tracks before passing clips to Three. Observe the real
  // actions returned by the mixer, including their loop mode, weights and clock.
  const creation = vi.spyOn(THREE.AnimationMixer.prototype, 'clipAction');
  let motion: LivingMotion;
  const actions = new Map<string, THREE.AnimationAction>();
  try {
    motion = new LivingMotion(entity, model, clips, registry.getEntity(defId));
    for (const result of creation.mock.results) {
      if (result.type === 'return') actions.set(result.value.getClip().name, result.value);
    }
  } finally {
    creation.mockRestore();
  }
  const advance = (frames: number, speed = 0, frameTime = dt) => {
    for (let frame = 0; frame < frames; frame++) {
      motion.frame(entity, speed * frameTime, frameTime, frameTime, up, true);
    }
  };
  const sync = (change: Partial<EntityRenderState>, speed = 0) => {
    Object.assign(entity, change);
    motion.sync(entity, 0, speed / SIM_TPS, 1);
  };
  return { model, chest, head, motion, advance, sync, action: (name: string) => actions.get(name)! };
}

describe('living motion', () => {
  it('keeps defensive masonry at its placement heading as weapon aim changes', () => {
    const def = registry.getEntity('watch_tower');
    const facing = new BuildingPlacementFacing([
      { defId: def.id, ownerId: 0, tileX: 4, tileY: 8, facingMilliDeg: 90_000 },
    ], registry.entities);
    const e: EntityRenderState = {
      id: 7, ownerId: 0, defId: def.id, kind: 'building', archStyle: 'generic', age: 'feudal',
      x: (4 + def.footprint.tilesX! / 2) * 1000, y: (8 + def.footprint.tilesY! / 2) * 1000, z: 0,
      facingMilliDeg: 18_472, hp: 500, maxHp: 500, action: 'attacking',
    };
    expect(facing.get(e, def)).toBe(90_000);
    expect(facing.get({ ...e, x: e.x + 6000 }, def)).toBe(0);
    const model = new THREE.Group();
    model.rotation.y = Math.PI / 2;
    const motion = new LivingMotion(e, model, [], def);
    try {
      motion.sync(e, 0, 0, 1);
      motion.sync({ ...e, facingMilliDeg: 19_718 }, 0, 0, 1);
      expect(model.rotation.y).toBe(Math.PI / 2);
    } finally { motion.dispose(); }
  });

  it('still follows wall topology when segments change direction', () => {
    const def = registry.getEntity('stone_wall');
    const e: EntityRenderState = {
      id: 8, ownerId: 0, defId: def.id, kind: 'building', archStyle: 'generic', age: 'castle',
      x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 500, maxHp: 500, action: 'idle',
    };
    const model = new THREE.Group();
    const motion = new LivingMotion(e, model, [], def);
    try {
      motion.sync({ ...e, facingMilliDeg: 90_000 }, 0, 0, 1);
      expect(model.rotation.y).toBe(Math.PI / 2);
    } finally { motion.dispose(); }
  });

  it('finishes a long-reload strike at natural speed, guards, and strikes again on a cooldown rise', () => {
    const unit = rig();
    const attack = unit.action('attack'), idle = unit.action('idle');
    unit.sync({ action: 'attacking', attackCooldownTicks: 50 });
    unit.advance(12);
    expect(attack.loop).toBe(THREE.LoopOnce);
    expect(attack.isRunning()).toBe(true);
    expect(attack.getClip().duration / attack.getEffectiveTimeScale()).toBeLessThanOrEqual(1.14);
    const elapsed = attack.time;
    unit.sync({ attackCooldownTicks: 46 });
    unit.advance(1);
    expect(attack.time).toBeGreaterThan(elapsed);
    unit.advance(78);
    expect(attack.isRunning()).toBe(false);
    expect(idle.isRunning()).toBe(true);
    expect(idle.getEffectiveWeight()).toBeGreaterThan(.95);
    unit.sync({ attackCooldownTicks: 20 });
    unit.advance(1);
    expect(attack.isRunning()).toBe(false);
    unit.sync({ attackCooldownTicks: 50 });
    unit.advance(2);
    expect(attack.isRunning()).toBe(true);
    expect(attack.time).toBeLessThan(.10);
  });

  it('fires a trebuchet with its fire take and transitions to walk when it moves', () => {
    const unit = rig('trebuchet');
    unit.sync({ action: 'attacking', attackCooldownTicks: 90 });
    unit.advance(12);
    expect(unit.action('fire').loop).toBe(THREE.LoopOnce);
    expect(unit.action('fire').getEffectiveWeight()).toBeGreaterThan(.9);
    expect(unit.action('attack').isRunning()).toBe(false);
    unit.sync({ action: 'moving', attackCooldownTicks: 86 }, .8);
    unit.advance(90, .8);
    expect(unit.action('walk').isRunning()).toBe(true);
    expect(unit.action('fire').isRunning()).toBe(false);
  });

  it('starts a shot on a muzzle cue and restores a looping work beat on a shared fallback clip', () => {
    const unit = rig();
    unit.motion.strike();
    unit.advance(2);
    const attack = unit.action('attack');
    expect(attack.loop).toBe(THREE.LoopOnce);
    expect(attack.isRunning()).toBe(true);
    unit.sync({ action: 'repairing' });
    unit.advance(12);
    expect(attack.loop).toBe(THREE.LoopRepeat);
    const workDuration = attack.getClip().duration / attack.getEffectiveTimeScale();
    expect(workDuration).toBeGreaterThanOrEqual(.819);
    expect(workDuration).toBeLessThanOrEqual(1.051);
    const beforeImpact = attack.time;
    unit.motion.strike();
    unit.advance(1);
    expect(attack.time).toBeGreaterThan(beforeImpact);
  });

  it.each([
    { defId: 'spearman', speed: 1.9, stride: 1.15 },
    { defId: 'knight', speed: 2.9, stride: 2.05 },
  ])('matches $defId cadence to $speed tiles per second and stops within 60 ms', ({ defId, speed, stride }) => {
    const unit = rig(defId);
    unit.sync({ action: 'moving' }, speed);
    unit.advance(3, speed);
    expect(unit.motion.isTranslating).toBe(true);
    unit.advance(117, speed);
    const walk = unit.action('walk');
    expect(walk.isRunning()).toBe(true);
    const expected = speed / stride * walk.getClip().duration;
    expect(walk.getEffectiveTimeScale()).toBeGreaterThanOrEqual(expected * .939);
    expect(walk.getEffectiveTimeScale()).toBeLessThanOrEqual(expected * 1.061);
    unit.sync({ action: 'idle' });
    unit.advance(3);
    unit.advance(1, 0, .01001);
    expect(unit.motion.isTranslating).toBe(false);
  });

  it('lowers the rider and quickens the charge at the same ground speed', () => {
    const charging = rig('knight'), cruising = rig('knight');
    charging.sync({ action: 'moving', chargeReady: true }, 2.9);
    cruising.sync({ action: 'moving' }, 2.9);
    charging.advance(120, 2.9);
    cruising.advance(120, 2.9);
    expect(charging.action('walk').getEffectiveTimeScale()).toBeGreaterThan(cruising.action('walk').getEffectiveTimeScale());
    expect(charging.chest.rotation.x - cruising.chest.rotation.x).toBeGreaterThan(.025);
  });

  it('braces the spear by lowering the chest without sinking the feet', () => {
    const braced = rig(), control = rig();
    braced.sync({ bracing: true });
    braced.advance(30);
    control.advance(30);
    expect(braced.chest.position.z).toBeLessThan(control.chest.position.z);
    expect(braced.chest.rotation.x - control.chest.rotation.x).toBeGreaterThan(.05);
    expect(braced.model.position.y).toBe(control.model.position.y);
  });

  it('recoils on hit and returns to its uninjured pose within 300 ms', () => {
    const hit = rig(), control = rig();
    hit.advance(10);
    control.advance(10);
    hit.motion.flinch();
    hit.advance(1);
    control.advance(1);
    expect(hit.chest.rotation.x - control.chest.rotation.x).toBeLessThan(-.01);
    expect(hit.model.position.z).toBeLessThan(control.model.position.z);
    hit.advance(17);
    control.advance(17);
    expect(hit.chest.quaternion.angleTo(control.chest.quaternion)).toBeLessThan(1e-6);
    expect(hit.head.quaternion.angleTo(control.head.quaternion)).toBeLessThan(1e-6);
    expect(hit.model.position.distanceTo(control.model.position)).toBeLessThan(1e-6);
  });

  it.each([1, -1])('leads a stationary turn with the head in direction %s', sign => {
    const turn = rig(), control = rig();
    turn.sync({ facingMilliDeg: 90000 - sign * 90000 });
    turn.advance(2);
    control.advance(2);
    // Blender-authored joints use local Z for yaw. The root uses scene Y.
    const headLead = sign * (turn.head.rotation.z - control.head.rotation.z);
    const chestLead = sign * (turn.chest.rotation.z - control.chest.rotation.z);
    expect(headLead).toBeGreaterThan(.025);
    expect(headLead).toBeGreaterThan(chestLead);
    expect(sign * turn.motion.currentYaw).toBeGreaterThan(0);
    expect(sign * turn.motion.currentYaw).toBeLessThan(Math.PI / 2);
  });
});

const beasts = ['gray_wolf', 'brown_bear', 'desert_lion', 'wild_boar'];

function wildlife(defId: string) {
  const def = registry.getEntity(defId);
  const entity: EntityRenderState = {
    id: 17, ownerId: -1, defId, kind: def.kind, age: 'dark', archStyle: 'generic',
    x: 1000, y: 1000, z: 0, facingMilliDeg: 90000, hp: 30, maxHp: 30, action: 'idle',
  };
  const model = new THREE.Group(), head = new THREE.Bone(), limb = new THREE.Bone();
  head.name = 'Head';
  limb.name = 'Paw';
  model.add(head, limb);
  // A dedicated bone makes each authored take observable through the rendered pose.
  const clip = (name: string, start: number, end: number) => new THREE.AnimationClip(name, 1, [
    new THREE.NumberKeyframeTrack('Paw.position[x]', [0, 1], [start, end]),
  ]);
  const motion = new LivingMotion(entity, model, [
    clip('idle', 0, 0), clip('walk', 1, 1), clip('attack', 2, 3), clip('death', 0, 5),
  ], def);
  const step = (frames: number) => {
    for (let i = 0; i < frames; i++) {
      if (motion.animated) motion.frame(entity, 0, dt, dt, up, true);
    }
  };
  const sync = (state: Partial<EntityRenderState>, dz = 0) => {
    Object.assign(entity, state);
    motion.sync(entity, 0, dz, 1);
  };
  return { entity, motion, model, head, limb, step, sync };
}

describe('wildlife animation and ground contact', () => {
  it.each(beasts)('%s walks, faces its prey, bites on cooldown rises and reacts to a hit', defId => {
    const beast = wildlife(defId);
    expect(beast.motion.isAnimal).toBe(true);
    expect(beast.motion.animated).toBe(true);
    let largestIdleDip = 0;
    for (let i = 0; i < 240; i++) {
      beast.step(1);
      largestIdleDip = Math.max(largestIdleDip, Math.abs(beast.head.rotation.x));
    }
    expect(largestIdleDip).toBeLessThan(.09);
    beast.sync({ action: 'moving' }, .1);
    beast.step(30);
    expect(beast.limb.position.x).toBeCloseTo(1);
    beast.sync({ action: 'attacking', attackCooldownTicks: 35, facingMilliDeg: 0 });
    beast.step(30);
    expect(beast.motion.currentYaw).toBeCloseTo(Math.PI / 2, 1);
    expect(beast.limb.position.x).toBeGreaterThan(2.2);
    beast.sync({ attackCooldownTicks: 3 });
    beast.step(60);
    expect(beast.limb.position.x).toBeCloseTo(0);
    beast.sync({ attackCooldownTicks: 35 });
    beast.step(15);
    expect(beast.limb.position.x).toBeGreaterThan(2);
    const pitch = beast.head.rotation.x;
    beast.motion.flinch();
    beast.step(1);
    expect(beast.head.rotation.x).toBeLessThan(pitch - .01);
    expect(beast.motion.deathClip?.getClip().name).toBe('death');
  });

  it('holds the authored death pose as the slain boar remains a harvestable food resource', () => {
    const boar = wildlife('wild_boar');
    boar.step(1);
    boar.sync({ hp: 0, action: 'idle', resourceFelled: true, resourceRemaining: 350 });
    boar.step(20);
    expect(boar.limb.position.x).toBeGreaterThan(0);
    expect(boar.limb.position.x).toBeLessThan(5);
    boar.step(60);
    expect(boar.limb.position.x).toBeCloseTo(5);
    boar.sync({ resourceRemaining: 300 });
    boar.step(60);
    expect(boar.limb.position.x).toBeCloseTo(5);
    const discovered = wildlife('wild_boar');
    discovered.sync({ hp: 0, resourceFelled: true });
    discovered.step(1);
    expect(discovered.limb.position.x).toBeCloseTo(5);
  });

  it('places a gaia wolf on river ice and returns it to the riverbed on thaw', () => {
    const wolf = wildlife('gray_wolf');
    const terrain = {
      getHeightAtWorld: () => -2, getWaterHeightAtWorld: () => .5,
      getNormalAtWorld: (_x: number, _z: number, out: THREE.Vector3) => out.set(.6, .8, 0),
    };
    const frame = new EntityFrame(terrain as ConstructorParameters<typeof EntityFrame>[0],
      { distant: false } as ConstructorParameters<typeof EntityFrame>[1],
      { width: 4 } as ConstructorParameters<typeof EntityFrame>[2]);
    const root = new EntityGroup();
    const node = {
      entity: wolf.entity, motion: wolf.motion, root, inView: true, waterborne: false,
      normal: up.clone(), groundMarks: new THREE.Group(), fog: { state: FogState.VISIBLE },
      prevPos: root.position.clone(), targetPos: new THREE.Vector3(1, 0, 1), surface: { frame() {} },
    } as EntityVisualNode;
    const seasons = { iceCover: 1, isIceTile: (index: number) => index === 5 };
    const update = () => {
      frame.begin(1, 0, dt, dt, false, seasons as Parameters<EntityFrame['begin']>[5]);
      frame.update(node);
    };
    update();
    expect(node.onIce).toBe(true);
    expect(root.position.y).toBe(.5);
    expect(node.normal.y).toBe(1);
    seasons.iceCover = 0;
    update();
    expect(node.onIce).toBe(false);
    expect(root.position.y).toBe(-2);
    expect(node.normal.y).toBe(.8);
  });
});

it('resolves hover allegiance for the current viewing seat and honors explicit diplomacy', () => {
  const players = new Map([
    [0, { team: 1 }], [1, { team: 2, diplomacy: { '3': 'enemy', '4': 'neutral', '5': 'ally' } as const }],
    [2, { team: 2 }], [3, { team: 2 }], [4, { team: 1 }], [5, { team: 1 }],
  ]);
  expect(hoverColor(-1, 1, players)).toBe(0xc4d0b0);
  expect(hoverColor(1, 1, players)).toBe(0xe8cc83);
  expect(hoverColor(2, 1, players)).toBe(0x67d4c8);
  expect(hoverColor(0, 1, players)).toBe(0xe8a58d);
  expect(hoverColor(3, 1, players)).toBe(0xe8a58d);
  expect(hoverColor(4, 1, players)).toBe(0xc4d0b0);
  expect(hoverColor(5, 1, players)).toBe(0x67d4c8);
  expect(hoverColor(0, 0, players)).toBe(0xe8cc83);
});

it('changes the hovered material when the viewer switches seats or diplomacy changes, preserving shared ink', () => {
  const ground = new THREE.Mesh(new THREE.PlaneGeometry());
  const rings = new SelectionRings(ground, 1, 1);
  const frame = new EntityFrame({} as ConstructorParameters<typeof EntityFrame>[0],
    {} as ConstructorParameters<typeof EntityFrame>[1], {} as ConstructorParameters<typeof EntityFrame>[2]);
  const node = (ownerId: number) => ({
    entity: { ownerId }, selectionRing: { visible: false }, waterborne: false,
    hoverRing: rings.create(.6, new THREE.Color(0xc4d0b0), true),
  } as EntityVisualNode);
  const ink = (n: EntityVisualNode): number =>
    ((n.hoverRing.material as THREE.ShaderMaterial).uniforms.ink!.value as THREE.Color).getHex();
  const ally = node(0), watched = node(1);
  const players = new Map<number, { team: number; diplomacy?: Record<string, 'enemy' | 'ally'> }>(
    [[0, { team: 1 }], [1, { team: 1 }], [2, { team: 1 }]]);
  frame.showHover(ally, rings, 2, players);
  frame.showHover(watched, rings, 2, players);
  expect(watched.hoverRing.material).toBe(ally.hoverRing.material);
  expect(ink(watched)).toBe(0x67d4c8);
  players.set(2, { team: 1, diplomacy: { '1': 'enemy' } });
  frame.showHover(watched, rings, 2, players);
  expect(ink(watched)).toBe(0xe8a58d);
  frame.showHover(watched, rings, 1, players);
  expect(ink(watched)).toBe(0xe8cc83);
  expect(ink(ally)).toBe(0x67d4c8);
  rings.dispose();
  ground.geometry.dispose();
  ground.material.dispose();
});
