import { afterEach, expect, it, vi } from 'vitest';
import { SoundEngine } from '../src/audio/sound-engine.js';

afterEach(() => vi.unstubAllGlobals());

function browser(muted = false, hidden = false) {
  const doc = Object.assign(new EventTarget(), { hidden });
  const active = { isActive: false };
  const calls: string[] = [];
  const workers: Bake[] = [];
  class Bake {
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
    }
    suspend() { calls.push('suspend'); return new Promise<void>(() => {}); }
    async resume() { calls.push('resume'); }
    async close() { calls.push('close'); }
  }
  vi.stubGlobal('window', Object.assign(new EventTarget(), { AudioContext: Device }));
  vi.stubGlobal('navigator', { userActivation: active });
  vi.stubGlobal('document', doc);
  vi.stubGlobal('localStorage', { getItem: () => JSON.stringify({ muted }), setItem() {} });
  vi.stubGlobal('Worker', Bake);
  return { calls, active, doc, workers, failNext: () => { fail = true; } };
}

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
