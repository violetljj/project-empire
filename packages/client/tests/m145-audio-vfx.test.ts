import { describe, expect, it, vi } from 'vitest';
import { Color, DataTexture, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, Scene, Vector3 } from 'three';
import { SnapshotAudio } from '../src/audio/snapshot-audio.js';
import { SoundEngine } from '../src/audio/sound-engine.js';
import { FoleySynth } from '../src/audio/foley-synth.js';
import { VfxSystem } from '../src/render/vfx-system.js';

type Snapshot = Parameters<SnapshotAudio['update']>[0];
type Entity = Snapshot['entities'][number];
type Shot = Snapshot['projectiles'][number];

function snapshot(tick: number, fields: Partial<Snapshot> = {}): Snapshot {
  return { tick, mapWidth: 2, mapHeight: 1, viewerPlayerId: 0, players: [],
    entities: [], projectiles: [], events: [], fogGrid: Uint8Array.of(2, 1), ...fields } as Snapshot;
}

function shot(id: number, kind: Shot['kind'], x = 500): Shot {
  return { id, kind, x, y: 500, z: 10, startX: x, startY: 500 } as Shot;
}

function entity(defId: string, props: Partial<Entity> = {}): Entity {
  return { id: 1, defId, ownerId: 0, kind: 'unit', x: 500, y: 500, action: 'idle',
    hp: 80, maxHp: 80, ...props } as Entity;
}

function harness() {
  const sound = {
    playProjectileRelease: vi.fn(), playBeastSnarl: vi.fn(), playUnitFall: vi.fn(),
    setCombatIntensity: vi.fn(), setSeasonAmbience: vi.fn(), setCountdownTension: vi.fn(),
  };
  return { sound, audio: new SnapshotAudio(sound as unknown as SoundEngine) };
}

describe('battlefield audio edges', () => {
  it('plays new visible bow, crossbow and javelin releases once; filters fog and gunpowder', () => {
    const { sound, audio } = harness();
    const shots = [shot(1,'arrow'), shot(2,'bolt'), shot(3,'spear'), shot(4,'arrow',1500),
      shot(5,'cannonball'), shot(6,'fire_stream')];
    const volley = snapshot(2, { projectiles: shots, matchlockProjectileIds: new Set([5]) });
    audio.update(volley, snapshot(1));
    audio.update(volley, snapshot(1));
    audio.update(snapshot(3, { projectiles: shots }), volley);
    expect(sound.playProjectileRelease.mock.calls).toEqual([['arrow'], ['bolt'], ['spear']]);
  });

  it.each([['gray_wolf','wolf'], ['brown_bear','bear'], ['desert_lion','lion'], ['wild_boar','boar']])(
    '%s vocalizes on a visible rage edge or a fresh attack', (defId, voice) => {
      const { sound, audio } = harness();
      const idle = snapshot(1, { entities: [entity(defId)] });
      const angry = snapshot(2, { entities: [entity(defId, { wildlifeEnraged: true })] });
      audio.update(angry, idle);
      audio.update(snapshot(3, { entities: angry.entities }), angry);
      expect(sound.playBeastSnarl.mock.calls).toEqual([[voice]]);
      const attack = snapshot(5, { entities: [entity(defId, { action: 'attacking' })] });
      audio.update(attack, { ...idle, tick: 4 });
      expect(sound.playBeastSnarl.mock.calls).toEqual([[voice], [voice]]);
    });

  function death(victim: Entity, x = victim.x) {
    return { type: 'entity_died', entityId: victim.id, defId: victim.defId, ownerId: victim.ownerId,
      tick: 2, x, y: victim.y } as const;
  }
  it.each([['militia', 80, false], ['knight', 95, true], ['battering_ram', 80, true], ['militia', 100, true]] as const)(
    'classifies a vanished %s with %i max HP from the previous snapshot', (id, maxHp, heavy) => {
      const { sound, audio } = harness();
      const victim = entity(id, { maxHp });
      const prev = snapshot(1, { entities: [victim] });
      const now = snapshot(2, { events: [death(victim)] });
      audio.update(now, prev);
      audio.update(now, prev);
      expect(sound.playUnitFall.mock.calls).toEqual([[heavy]]);
    });

  it('silences remembered beasts, hidden casualties, fallen buildings, pause and initial snapshots', () => {
    const { sound, audio } = harness();
    const beast = entity('gray_wolf', { x: 1500 });
    const house = entity('house', { id: 2, kind: 'building' });
    const before = snapshot(1, { entities: [beast, house] });
    const after = snapshot(2, { entities: [{ ...beast, wildlifeEnraged: true }],
      events: [death(beast), death(house)] });
    audio.update(after, before);
    const paused = snapshot(3, { entities: [entity('gray_wolf', { action: 'attacking' })],
      projectiles: [shot(2,'arrow')], events: [death(beast, 500)] });
    audio.update(paused, after, undefined, false);
    audio.update(paused, null);
    expect(sound.playUnitFall).not.toHaveBeenCalled();
    expect(sound.playBeastSnarl).not.toHaveBeenCalled();
    expect(sound.playProjectileRelease).not.toHaveBeenCalled();
  });

  it('accepts chat messages and all four taunts before an AudioContext exists', () => {
    const sound = new SoundEngine();
    for (const code of [undefined, '普通消息', '11', '14', '21', '30']) {
      expect(() => sound.playChatChime(code)).not.toThrow();
    }
  });
});

function synthHarness() {
  const ctx = { currentTime: 1, sampleRate: 8000,
    createBuffer: () => ({ getChannelData: () => new Float32Array(0) }), createPeriodicWave: () => ({}),
    createStereoPanner: vi.fn(() => ({ pan: { value: 0 }, connect() {}, disconnect() {} })),
  };
  // Exercise the real cue scheduler; record the voices it would send to the mixer.
  class RecordedSynth extends FoleySynth {
    override tone = vi.fn();
    override pluck = vi.fn();
    override horn = vi.fn();
    override timber = vi.fn();
    override modes = vi.fn();
    override friction = vi.fn();
  }
  return { ctx, synth: new RecordedSynth(ctx as unknown as AudioContext, {} as GainNode) };
}

it('enforces each release interval and shared beast and fall cooldowns against the audio clock', () => {
  const { ctx, synth } = synthHarness();
  function check(gap: number, first: () => void, repeated = first) {
    ctx.currentTime += 3;
    const count = ctx.createStereoPanner.mock.calls.length;
    first();
    ctx.currentTime += gap - .001;
    repeated();
    expect(ctx.createStereoPanner).toHaveBeenCalledTimes(count + 1);
    ctx.currentTime += .002;
    repeated();
    expect(ctx.createStereoPanner).toHaveBeenCalledTimes(count + 2);
  }
  check(.14, () => synth.playProjectileRelease('arrow'));
  check(.16, () => synth.playProjectileRelease('bolt'));
  check(.18, () => synth.playProjectileRelease('spear'));
  check(1.2, () => synth.playBeastSnarl('bear'), () => synth.playBeastSnarl('lion'));
  check(.26, () => synth.playUnitFall(true), () => synth.playUnitFall(false));
});

it('schedules a three-beat laugh, double horn, drum roll and paired bells', () => {
  const { ctx, synth } = synthHarness();
  for (const [code, voice, count] of [
    ['11','tone',3], ['14','horn',2], ['21','timber',4], ['30','modes',2],
  ] as const) {
    ctx.currentTime += 2;
    synth[voice].mockClear();
    synth.playChatChime(code);
    expect(synth[voice]).toHaveBeenCalledTimes(count);
    const starts = synth[voice].mock.calls.map(([start]) => start);
    expect(new Set(starts).size).toBe(count);
  }
});

it('layers sword sparks, arrow chips and heavy steps, bounds a melee, and recycles its effects', () => {
  const scene = new Scene();
  const texture = new DataTexture();
  const vfx = new VfxSystem(scene, texture);
  const baseline = new Set(scene.children);
  const count = () => scene.children.reduce((n, node) =>
    n + (!node.visible || baseline.has(node) ? 0 : node instanceof InstancedMesh ? node.count : 1), 0);
  try {
    vfx.spawnCombatHit(1, 1, 1, 'sword');
    expect(count()).toBe(5);
    vfx.update(2);
    expect(count()).toBe(0);
    vfx.spawnCombatHit(1, 1, 1, 'arrow');
    expect(count()).toBe(3);
    vfx.update(2);
    for (const water of [true, false]) {
      vfx.spawnFootstep(1, 0, 1, water, 0);
      const light = count();
      vfx.update(2);
      vfx.spawnFootstep(1, 0, 1, water, 0, true);
      expect(count()).toBeGreaterThan(light);
      vfx.update(2);
    }
    for (let i = 0; i < 300; i++) vfx.spawnCombatHit(1, 1, 1, 'sword');
    expect(count()).toBeLessThan(200);
    expect(count()).toBeGreaterThan(5);
    vfx.update(2);
    expect(count()).toBe(0);
    vfx.spawnFootstep(1, 0, 1, true, 0, true);
  } finally {
    vfx.dispose();
    texture.dispose();
  }
  expect(scene.children).toHaveLength(0);
});

it('submits one opaque debris draw per shape while preserving pigments, fog and batched sparks', () => {
  const scene = new Scene(), texture = new DataTexture(new Uint8Array(8), 2, 1);
  const vfx = new VfxSystem(scene, texture);
  try {
    vfx.spawnPetardBlast(.5, 0, .5);
    const batches = scene.children.filter((object): object is InstancedMesh => object instanceof InstancedMesh && object.name.startsWith('VFX debris:'));
    expect(batches.map(b => b.count)).toEqual([10, 10]);
    const sparks = scene.children.filter((object): object is InstancedMesh => object instanceof InstancedMesh && object.name === 'VFX spark');
    expect(sparks).toHaveLength(1);
    expect(sparks[0]!.count).toBe(12);
    const stones = batches.find(b => b.name === 'VFX debris: stone')!;
    vfx.spawnBurst(1.5, 0, .5, 0x9b8e75, 3, 0);
    expect(stones.count).toBe(13);
    const color = new Color();
    stones.getColorAt(0, color);
    expect(color.getHex()).toBe(0x58473d);
    stones.getColorAt(12, color);
    expect(color.getHex()).toBe(0x9b8e75);
    vfx.syncProjectiles(snapshot(1, { fogGrid: Uint8Array.of(1, 2) }));
    vfx.update(.016);
    expect(stones.count).toBe(3);
    expect(batches.find(b => b !== stones)!.visible).toBe(false);
    const transform = new Matrix4(), position = new Vector3();
    for (let i = 0; i < stones.count; i++) {
      stones.getMatrixAt(i, transform);
      position.setFromMatrixPosition(transform);
      expect(position.x).toBeGreaterThan(1);
      expect(stones.boundingSphere!.containsPoint(position)).toBe(true);
    }
    vfx.update(2);
    expect(batches.every(b => !b.visible && b.count === 0)).toBe(true);
  } finally {
    vfx.dispose();
    texture.dispose();
  }
  expect(scene.children).toHaveLength(0);
});

it('prepares first-contact effects and the exact projectile programs without adding a draw', () => {
  const scene = new Scene(), texture = new DataTexture(), vfx = new VfxSystem(scene, texture);
  const start = [...scene.children];
  let lit: MeshStandardMaterial | undefined, puff: Mesh | undefined;
  const projectileMaterials = new Set<Mesh['material']>();
  try {
    vfx.prepareBattlePrograms(templates => {
      const [debris, smoke, step, guard, ...shots] = templates.children;
      expect(shots).toHaveLength(6);
      expect(shots.find(mesh => mesh.name === 'axe')?.children).toHaveLength(1);
      expect(debris).toBeInstanceOf(InstancedMesh);
      expect((debris as InstancedMesh).instanceColor).not.toBeNull();
      lit = (debris as InstancedMesh).material as MeshStandardMaterial;
      expect(lit).toBeInstanceOf(MeshStandardMaterial);
      expect(lit.flatShading).toBe(true);
      puff = smoke as Mesh;
      expect((step as Mesh).material).not.toBe((guard as Mesh).material);
      expect(templates.parent).toBeNull();
      for (const mesh of shots) if (mesh instanceof Mesh) projectileMaterials.add(mesh.material);
    });
    expect(scene.children).toEqual(start);
    vfx.spawnPetardBlast(1, 0, 1);
    expect(scene.children).toContain(puff);
    expect((scene.children.find(o => o.name === 'VFX debris: stone') as InstancedMesh).material).toBe(lit);
    const beforeShot = [...scene.children];
    vfx.syncProjectiles(snapshot(1, { projectiles: [shot(1, 'boulder')] }));
    const boulder = scene.children.find(object => !beforeShot.includes(object)) as Mesh;
    expect(projectileMaterials.has(boulder.material)).toBe(true);
  } finally {
    vfx.dispose();
    texture.dispose();
  }
});
