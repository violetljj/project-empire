import { FogState, MILLI_TILE, type EntityRenderState, type MapDocument } from '@empire/contracts';
import * as THREE from 'three';
import { afterEach, expect, it, vi } from 'vitest';
import { AmbienceBed, type SceneAmbienceMix } from '../src/audio/ambience-bed.js';
import { SnapshotAudio } from '../src/audio/snapshot-audio.js';
import { SoundEngine } from '../src/audio/sound-engine.js';
import { AtmosphereFx } from '../src/render/atmosphere-fx.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';

type Snapshot = Parameters<SnapshotAudio['update']>[0];
const width = 64, height = 32;

function regionMap(): MapDocument {
  return { id: 'regions', name: 'Regions', templateId: 'riverlands', formatVersion: 1, seed: 17, width, height,
    elevation: Array(width * height).fill(0), terrain: Array.from({ length: width * height }, (_, i) =>
      i % width >= 35 && i % width <= 45 ? 'shallow_water' : 'dirt'),
    playerStarts: [{ playerIndex: 0, tileX: 16, tileY: 16 }], triggers: [],
    placements: [{ defId: 'town_center', ownerId: 0, tileX: 16, tileY: 16, facingMilliDeg: 0 },
      { defId: 'oak_tree', ownerId: -1, tileX: 10, tileY: 16, facingMilliDeg: 0 }] };
}

function entity(id: number, defId: string, kind: EntityRenderState['kind'], x: number,
  action: EntityRenderState['action'] = 'idle'): EntityRenderState {
  return { id, defId, kind, ownerId: kind === 'resource' ? -1 : 0, archStyle: 'generic', age: 'dark',
    action, x: x * MILLI_TILE, y: 16 * MILLI_TILE, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100 };
}

function cameraAt(x: number) {
  const camera = new THREE.OrthographicCamera(-5, 5, 5, -5, .1, 100);
  camera.position.set(x, 24, 16);
  camera.up.set(0, 0, -1);
  camera.lookAt(x, 0, 16);
  camera.updateMatrixWorld();
  return camera;
}

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers(); });

it('listens to the visible camera region at most twice a second across a town, woods, river and battle', () => {
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  const engine = new SoundEngine();
  const mixes: (SceneAmbienceMix & { nature?: number })[] = [];
  vi.spyOn(engine, 'setSceneAmbience').mockImplementation((mix, nature) => { mixes.push({ ...mix, nature }); });
  const audio = new SnapshotAudio(engine);
  audio.setMap(regionMap());
  let frame: Snapshot = { tick: 0, stateHash: 0, mapWidth: width, mapHeight: height, viewerPlayerId: 0,
    players: [{ playerId: 0, team: 0, civId: 'xuanyao', name: 'observer', archStyle: 'generic', age: 'dark',
      colorIndex: 0, resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: 0, populationCap: 10,
      idleVillagerIds: [], researchedTechIds: [], score: 0, defeated: false }],
    fogGrid: new Uint8Array(width * height).fill(FogState.VISIBLE), projectiles: [], events: [], entities: [
      entity(1, 'town_center', 'building', 8), entity(2, 'market', 'building', 9), entity(3, 'house', 'building', 7),
      entity(4, 'oak_tree', 'resource', 23), entity(5, 'pine_tree', 'resource', 25), entity(6, 'farm', 'building', 24),
      entity(7, 'mangonel', 'unit', 55, 'attacking'), { ...entity(8, 'knight', 'unit', 54, 'attacking'), ownerId: 1 },
    ] };
  function look(x: number, ms: number) {
    now = ms;
    const next = { ...frame, tick: frame.tick + 1 };
    audio.update(next, frame.tick ? frame : null, cameraAt(x));
    frame = next;
    return mixes.at(-1)!;
  }
  const town = look(8, 0);
  expect(town.town).toBeGreaterThan(0);
  const readings = mixes.length;
  for (const ms of [1, 50, 250, 499]) look(24, ms);
  expect(mixes).toHaveLength(readings);
  const woodland = look(24, 500);
  expect(woodland.nature).toBeGreaterThan(town.nature!);
  expect(woodland.town).toBeLessThan(town.town);
  const river = look(40, 1000);
  expect(river.water).toBeGreaterThan(woodland.water);
  const frontline = look(55, 1500);
  expect(frontline.battle).toBeGreaterThan(river.battle);
  frame = { ...frame, fogGrid: new Uint8Array(width * height).fill(FogState.EXPLORED) };
  expect(look(55, 2000).battle).toBe(0);
  expect(look(8, 2500).town).toBe(0);
  expect(look(40, 3000).water).toBe(0);
  for (const mix of mixes) for (const level of [mix.town, mix.nature, mix.battle]) {
    if (level !== undefined) { expect(level).toBeGreaterThanOrEqual(0); expect(level).toBeLessThanOrEqual(1); }
  }
});

// Observe the actual Web Audio automation calls and the lifetime of every allocated node.
function audioGraph() {
  const createNode = () => ({
    gain: { value: 0, setTargetAtTime: vi.fn((_target: number, _time: number, _constant: number) => {}) },
    frequency: { value: 0 }, Q: { value: 0 }, start: vi.fn(), stop: vi.fn(), disconnect: vi.fn(),
    connect: <T>(destination: T) => destination,
  });
  const nodes: ReturnType<typeof createNode>[] = [];
  const allocate = () => { const node = createNode(); nodes.push(node); return node; };
  const context = { state: 'running', currentTime: 0, createGain: allocate, createOscillator: allocate,
    createBiquadFilter: allocate, createBufferSource: allocate,
    createBuffer: (_channels: number, count: number, rate: number) => {
      const channels = [new Float32Array(count), new Float32Array(count)];
      return { duration: count / rate, sampleRate: rate, getChannelData: (ch: number) => channels[ch]! };
    } };
  return { nodes, context: context as unknown as BaseAudioContext, output: createNode() as unknown as AudioNode };
}

it('crossfades town, nature and battle on reused nodes and releases the entire bed and timer', () => {
  vi.useFakeTimers();
  vi.stubGlobal('window', globalThis);
  const graph = audioGraph(), bed = new AmbienceBed(graph.context, graph.output);
  const scene = { town: 0, battle: 0, water: 0, fire: 0 };
  bed.start();
  try {
    bed.setSceneAmbience({ ...scene, town: 1, water: 1, battle: 1 }, 1);
    const nodeCount = graph.nodes.length;
    for (const node of graph.nodes) node.gain.setTargetAtTime.mockClear();
    for (const weight of [0, .4, 1, .25]) {
      bed.setSceneAmbience({ ...scene, town: weight, battle: weight, water: weight }, weight);
    }
    expect(graph.nodes).toHaveLength(nodeCount);
    const ramps = graph.nodes.filter(n => n.gain.setTargetAtTime.mock.calls.length >= 2);
    expect(ramps.length).toBeGreaterThanOrEqual(4);
    for (const bus of ramps) for (const [target,, timeConstant] of bus.gain.setTargetAtTime.mock.calls) {
      expect(timeConstant).toBeGreaterThanOrEqual(.2);
      expect(target).toBeGreaterThanOrEqual(0);
    }
  } finally { bed.stop(true); }
  expect(graph.nodes.filter(n => n.start.mock.calls.length).every(n => n.stop.mock.calls.length > 0)).toBe(true);
  expect(graph.nodes.every(n => n.disconnect.mock.calls.length > 0)).toBe(true);
  expect(vi.getTimerCount()).toBe(0);
});

it('draws the visible high flock in one unshadowed batch under 150 submitted triangles', () => {
  const map = regionMap(), rig = buildTerrainRig(map), scene = new THREE.Scene();
  const fx = new AtmosphereFx(scene, map, rig), fog = new Uint8Array(width * height).fill(FogState.VISIBLE);
  const target = new THREE.Vector3(16, 0, 16), bounds = new THREE.Frustum();
  try {
    fx.frame(1, target, bounds, true, fog, 1);
    const flock = scene.getObjectsByProperty('name', 'High gliding birds');
    expect(flock).toHaveLength(1);
    const birds = flock[0]!;
    expect(birds).toBeInstanceOf(THREE.InstancedMesh);
    if (!(birds instanceof THREE.InstancedMesh)) throw new Error('Missing instanced flock');
    expect(Array.isArray(birds.material)).toBe(false);
    expect(birds.visible).toBe(true);
    expect(birds.castShadow).toBe(false);
    expect(birds.count).toBeGreaterThanOrEqual(3);
    expect(birds.count).toBeLessThanOrEqual(6);
    const triangles = (birds.geometry.index?.count ?? birds.geometry.getAttribute('position').count) / 3;
    expect(triangles * birds.count).toBeGreaterThan(0);
    expect(triangles * birds.count).toBeLessThanOrEqual(150);
    const before = new THREE.Matrix4(), after = new THREE.Matrix4();
    birds.getMatrixAt(0, before);
    expect(before.elements[13]).toBeGreaterThan(3);
    fx.frame(2, target, bounds, false, fog, 1);
    birds.getMatrixAt(0, after);
    expect(after.elements[12]).not.toBe(before.elements[12]);
    fx.frame(3, target, bounds, false, fog.fill(FogState.EXPLORED), 2);
    expect(birds.count).toBe(0);
  } finally { fx.dispose(); rig.dispose(); }
  expect(scene.getObjectByName('High gliding birds')).toBeUndefined();
});
