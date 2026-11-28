import { afterEach, expect, it, vi } from 'vitest';
import { SoundEngine } from '../src/audio/sound-engine.js';

afterEach(() => vi.unstubAllGlobals());

function browser(muted = false, hidden = false) {
  const doc = Object.assign(new EventTarget(), { hidden });
  const active = { isActive: false };
  const calls: string[] = [];
  const workers: Bake[] = [];
  const devices: Device[] = [];
  const filters: Array<{ buffer?: AudioBuffer }> = [];
  class Bake {
    onmessage?: (event: { data: object }) => void;
    terminate = vi.fn();
    postMessage = vi.fn();
    constructor() { workers.push(this); }
  }
  let fail = false;
  class Device {
    state = 'running'; // Browser may allow autoplay; parking must still take priority.
    sampleRate = 48000;
    constructor() {
      calls.push('create');
      if (fail) { fail = false; throw Error('unavailable'); }
      devices.push(this);
    }
    createBuffer(_channels: number, length: number) { return { getChannelData: () => new Float32Array(length) }; }
    createConvolver() { const node = {}; filters.push(node); return node; }
    suspend() { calls.push('suspend'); return new Promise<void>(() => {}); }
    async resume() { calls.push('resume'); }
    async close() { calls.push('close'); }
  }
  vi.stubGlobal('window', Object.assign(new EventTarget(), { AudioContext: Device }));
  vi.stubGlobal('navigator', { userActivation: active });
  vi.stubGlobal('document', doc);
  vi.stubGlobal('localStorage', { getItem: () => JSON.stringify({ muted }), setItem() {} });
  vi.stubGlobal('Worker', Bake);
  return { calls, active, doc, workers, devices, filters, failNext: () => { fail = true; } };
}

it('installs both kernels on disconnected nodes while suspended without activating the mix', () => {
  const { calls, workers, devices, filters } = browser();
  const engine = new SoundEngine();
  devices[0]!.state = 'suspended';
  const response = () => ({ data: { hall: { rate: 48000, channels: [new Float32Array(8), new Float32Array(8)] } } });
  try {
    workers[0]!.onmessage!(response());
    expect(filters).toHaveLength(2);
    expect(filters[0]!.buffer).toBeDefined();
    expect(filters[0]!.buffer).toBe(filters[1]!.buffer);
    expect(calls).toEqual(['create', 'suspend']);
  } finally { engine.dispose(); }
  workers[0]!.onmessage!(response());
  expect(filters).toHaveLength(2); // neither stale replies nor teardown reallocate the filters
});

it('parks one output during loading and queues resume inside the gesture even while suspend is pending', () => {
  const { calls, active, workers } = browser();
  const engine = new SoundEngine();
  try {
    expect(calls).toEqual(['create', 'suspend']);
    expect(workers[0]!.postMessage).toHaveBeenCalledWith(48000);
    engine.startMusic();
    expect(calls).not.toContain('resume');
    active.isActive = true;
    engine.startMusic();
    engine.startMusic();
    expect(calls).toEqual(['create', 'suspend', 'resume']);
  } finally { engine.dispose(); }
  expect(workers[0]!.terminate).toHaveBeenCalledTimes(1);
  expect(calls.at(-1)).toBe('close');
});

it('does not open muted or hidden devices and retries a failed warmup on the next gesture', () => {
  const { calls, active, doc, failNext } = browser(true, true);
  const engine = new SoundEngine();
  try {
    expect(calls).toEqual([]);
    active.isActive = true;
    expect(engine.toggleMute()).toBe(false);
    expect(calls).toEqual([]); // still hidden
    doc.hidden = false;
    failNext();
    doc.dispatchEvent(new Event('visibilitychange'));
    expect(calls).toEqual(['create']);
    engine.startMusic();
    expect(calls).toEqual(['create', 'create']); // second device already running
  } finally { engine.dispose(); }
  doc.dispatchEvent(new Event('visibilitychange'));
  expect(calls).toEqual(['create', 'create', 'close']); // disposed listeners cannot reopen it
});
