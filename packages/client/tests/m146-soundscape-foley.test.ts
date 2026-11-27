import { afterEach, expect, it, vi } from 'vitest';
import { AmbienceBed, type SceneAmbienceMix } from '../src/audio/ambience-bed.js';
import { FoleySynth } from '../src/audio/foley-synth.js';

class Param {
  value = 0;
  targets = 0;
  peak = 0;
  initial?: number;
  setValueAtTime(value: number) { this.value = value; this.initial ??= value; }
  setTargetAtTime(value: number) { this.value = value; this.targets++; }
  exponentialRampToValueAtTime(value: number) { this.value = value; }
  linearRampToValueAtTime(value: number) { this.value = value; this.peak = Math.max(value, this.peak); }
}

class MockNode {
  readonly gain = new Param();
  readonly pan = new Param();
  readonly frequency = new Param();
  readonly Q = new Param();
  type = '';
  curve?: Float32Array;
  buffer?: AudioBuffer;
  started = false;
  stopped = false;
  connected = false;
  onended?: () => void;
  constructor(readonly kind: string) {}
  connect<T>(target: T) { this.connected = true; return target; }
  disconnect() { this.connected = false; }
  setPeriodicWave() {}
  start() { this.started = true; }
  stop() { this.stopped = true; }
}

class MockContext {
  sampleRate = 16000;
  currentTime = 0;
  state = 'running';
  nodes: MockNode[] = [];
  add(kind: string) {
    const node = new MockNode(kind);
    this.nodes.push(node);
    return node;
  }
  createGain() { return this.add('gain'); }
  createOscillator() { return this.add('oscillator'); }
  createBufferSource() { return this.add('noise'); }
  createBiquadFilter() { return this.add('filter'); }
  createWaveShaper() { return this.add('shaper'); }
  createStereoPanner() { return this.add('pan'); }
  createPeriodicWave() { return {}; }
  createBuffer(channels: number, length: number, rate: number) {
    const data = Array.from({ length: channels }, () => new Float32Array(length));
    return { length, sampleRate: rate, numberOfChannels: channels, duration: length / rate,
      getChannelData: (side: number) => data[side]! };
  }
  asContext() { return this as unknown as BaseAudioContext; }
  output() { return new MockNode('output') as unknown as AudioNode; }
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function gestures() {
  const ctx = new MockContext();
  const synth = new FoleySynth(ctx.asContext(), ctx.output());
  return {
    ctx, synth,
    play(cue: () => void) {
      ctx.currentTime += 5;
      const start = ctx.nodes.length;
      cue();
      return ctx.nodes.slice(start);
    },
  };
}

it('schedules every event and variant, with bounded soft saturation on heavy impacts', () => {
  const { synth, play } = gestures();
  const events = [
    ...(['charge', 'brace', 'stakes', 'wall_breach', 'ambush'] as const).map(k => () => synth.playTacticalCallout(k)),
    ...['shield_wall', 'forced_march', 'volley', 'unknown'].map(id => () => synth.playAbility(id)),
    () => synth.playCombatHit('arrow'), () => synth.playUnitFall(), () => synth.playUnitFall(true),
    () => synth.playFormationDeploy(), () => synth.playWallMount(true), () => synth.playWallMount(false),
    () => synth.playTreeFall(), () => synth.playMonkChant(), () => synth.playRelicChime(),
  ];
  for (const event of events) expect(play(event).some(node => node.started)).toBe(true);
  const impacts = [() => synth.playCombatHit('sword'), () => synth.playCombatHit('siege'),
    () => synth.playBuildingCollapse(), () => synth.playMatchlock()];
  for (const event of impacts) {
    const curve = play(event).find(node => node.kind === 'shaper')?.curve;
    expect(curve).toBeInstanceOf(Float32Array);
    expect(curve!.every((value, i, values) => Math.abs(value) <= 1 && (!i || value >= values[i - 1]!))).toBe(true);
    expect(curve![Math.floor(curve!.length * .75)]).toBeGreaterThan(curve![curve!.length - 1]! * .5);
  }
});

it('clamps stereo placement and scales each spatial event envelope, including silence', () => {
  const { synth, play } = gestures();
  const events = [
    (p: number, g: number) => synth.playCombatHit('sword', p, g),
    (p: number, g: number) => synth.playUnitFall(true, p, g),
    (p: number, g: number) => synth.playTacticalCallout('charge', p, g),
    (p: number, g: number) => synth.playTreeFall(p, g),
    (p: number, g: number) => synth.playBuildingCollapse(p, g),
    (p: number, g: number) => synth.playMonkChant(p, g),
  ];
  for (const event of events) {
    const loud = play(() => event(-5, 1));
    const quiet = play(() => event(3, .25));
    expect(loud.find(n => n.kind === 'pan')?.pan.value).toBe(-1);
    expect(quiet.find(n => n.kind === 'pan')?.pan.value).toBe(1);
    const peak = (nodes: MockNode[]) => Math.max(...nodes.map(n => n.gain.peak));
    expect(peak(loud)).toBeGreaterThan(0);
    expect(peak(quiet)).toBeCloseTo(peak(loud) * .25, 5);
    expect(play(() => event(0, 0))).toHaveLength(0);
  }
});

it('throttles repeated tactical calls and gives the chant its full cooldown', () => {
  const { ctx, synth } = gestures();
  const cues = [() => synth.playTacticalCallout('charge'), () => synth.playMonkChant()];
  for (const [index, cue] of cues.entries()) {
    ctx.currentTime += 3;
    cue();
    const active = ctx.nodes.length;
    ctx.currentTime += index ? 1.7 : .01;
    cue();
    expect(ctx.nodes).toHaveLength(active);
    ctx.currentTime += index ? .2 : 3;
    cue();
    expect(ctx.nodes.length).toBeGreaterThan(active);
  }
});

it('selects distinct ship, lock, royal and workshop timbres through the public commands', () => {
  const { synth, play } = gestures();
  vi.spyOn(Math, 'random').mockReturnValue(.5);
  const signature = (event: () => void) => JSON.stringify(play(event).map(n => [n.kind, n.type, n.frequency.initial]));
  const unit = (...tags: string[]) => signature(() => synth.playSelectUnit(tags));
  const ship = unit('ship'), lock = unit('gunpowder'), royal = unit('hero');
  expect(new Set([ship, lock, royal, unit(), unit('infantry')]).size).toBe(5);
  expect(unit('military', 'siege', 'ship')).toBe(ship);
  expect(unit('infantry', 'gunpowder')).toBe(lock);
  expect(unit('king')).toBe(royal);
  expect(signature(() => synth.playOrderMove(['ship']))).not.toBe(ship);
  const building = (id: string) => signature(() => synth.playSelectBuilding(id));
  const dock = building('dock'), school = building('university'), wall = building('stone_wall');
  expect(new Set([dock, school, wall, building('house')]).size).toBe(4);
  expect(building('harbor_fort')).toBe(dock);
  for (const id of ['imperial_academy', 'madrasa_dome']) expect(building(id)).toBe(school);
  for (const id of ['stone_gate', 'stone_bastion', 'watch_tower', 'keep_tower']) expect(building(id)).toBe(wall);
});

it('smooths four independent scene levels, freezes winter water and stops every loop and timer', () => {
  vi.useFakeTimers();
  vi.stubGlobal('window', globalThis);
  const ctx = new MockContext(), bed = new AmbienceBed(ctx.asContext(), ctx.output());
  const off = { water: 0, town: 0, fire: 0, battle: 0 };
  bed.setSceneAmbience(off);
  bed.start();
  const sources = () => ctx.nodes.filter(n => n.started);
  const buses = new Set<MockNode>();
  for (const key of Object.keys(off) as (keyof SceneAmbienceMix)[]) {
    const before = ctx.nodes.map(n => n.gain.value);
    bed.setSceneAmbience({ ...off, [key]: 1 });
    const texture = ctx.nodes.slice(before.length).find(n => n.kind === 'noise')?.buffer;
    expect(texture?.numberOfChannels, key).toBe(2);
    for (const side of [0, 1]) {
      const samples = texture!.getChannelData(side);
      expect(samples.some(sample => Math.abs(sample) > .001), key).toBe(true);
      expect(samples.every(Number.isFinite), key).toBe(true);
    }
    const bus = ctx.nodes.find((n, i) => n.kind === 'gain' && n.gain.targets > 0 && n.gain.value > (before[i] ?? 0));
    expect(bus, key).toBeDefined();
    buses.add(bus!);
    const peak = bus!.gain.value;
    const active = sources().length;
    bed.setSceneAmbience({ ...off, [key]: 5 });
    expect(bus!.gain.value).toBe(peak);
    if (key === 'water') {
      bed.setSeasonAmbience('winter');
      expect(bus!.gain.value).toBe(0);
      bed.setSeasonAmbience('summer');
      expect(bus!.gain.value).toBe(peak);
    } else if (key === 'battle') {
      bed.setSceneAmbience({ ...off, battle: .30 });
      expect(bus!.gain.value).toBe(0);
    } else expect(sources()).toHaveLength(active);
    bed.setSceneAmbience({ ...off, [key]: -2 });
    expect(bus!.gain.value).toBe(0);
  }
  expect(buses.size).toBe(4);
  expect(vi.getTimerCount()).toBeGreaterThan(0);
  bed.stop();
  expect(sources().every(n => n.stopped)).toBe(true);
  for (const source of sources()) source.onended?.();
  expect(ctx.nodes.filter(n => n.connected)).toHaveLength(0);
  expect(vi.getTimerCount()).toBe(0);
});
