import { afterEach, describe, expect, it, vi } from 'vitest';
import { resolveOstTrack, StreamedOst } from '../src/audio/streamed-ost.js';

const civs = ['aegis_kingdom', 'steppe_khanate', 'xuanyao_dynasty', 'crescent_sultanate',
  'frostwolf_jarldom', 'aurelian_empire', 'solaris_dominion', 'ironforge_guild'];
const installed = new Set(['home_overture', 'battle_skirmish', 'battle_climax', ...civs.map(id => 'civ_' + id)]);
const peace = { homeMode: false, civId: 'xuanyao_dynasty', combat: false, countdownTension: 0 };

describe('Lyria soundtrack routing', () => {
  it.each(civs)('selects the installed development theme for %s', civId => {
    expect(resolveOstTrack({ ...peace, civId }, installed)).toBe('civ_' + civId);
  });

  it('gives home precedence over a decisive countdown and the countdown precedence over battle', () => {
    const combat = { ...peace, combat: true };
    const countdown = { ...combat, countdownTension: .42 };
    expect(resolveOstTrack({ ...countdown, homeMode: true }, installed)).toBe('home_overture');
    expect(resolveOstTrack(countdown, installed)).toBe('battle_climax');
    expect(resolveOstTrack({ ...combat, countdownTension: .419 }, installed)).toBe('battle_skirmish');
    expect(resolveOstTrack({ ...peace, countdownTension: .42 }, installed)).toBe('battle_climax');
  });

  it('drops from climax to skirmish to the local theme as tracks become unavailable', () => {
    const partial = new Set(['civ_xuanyao_dynasty', 'battle_skirmish']);
    const countdown = { ...peace, countdownTension: 1 };
    expect(resolveOstTrack(countdown, partial)).toBe('battle_skirmish');
    partial.delete('battle_skirmish');
    expect(resolveOstTrack(countdown, partial)).toBe('civ_xuanyao_dynasty');
    expect(resolveOstTrack({ ...peace, combat: true }, partial)).toBe('civ_xuanyao_dynasty');
    expect(resolveOstTrack({ ...peace, homeMode: true }, partial)).toBeUndefined();
    expect(resolveOstTrack(peace, new Set(['battle_climax']))).toBeUndefined();
    expect(resolveOstTrack(countdown, new Set())).toBeUndefined();
  });
});

function playback(tracks: string[], playTrack: (url: string) => Promise<void> = async () => {}) {
  vi.useFakeTimers();
  vi.stubGlobal('window', globalThis);
  const manifest = vi.fn(async (_url: string) => ({ ok: true, json: async () => ({ tracks }) }));
  vi.stubGlobal('fetch', manifest);
  const requests: string[] = [];
  const media: TestAudio[] = [];
  class TestAudio extends EventTarget {
    private url = '';
    currentTime = 0;
    paused = true;
    crossOrigin = '';
    loop = false;
    constructor() { super(); media.push(this); }
    set src(value: string) { this.url = value; if (value) requests.push(value); }
    get src() { return this.url; }
    get currentSrc() { return this.url; }
    async play() { await playTrack(this.url); this.paused = false; }
    pause() { this.paused = true; }
    removeAttribute(name: string) { if (name === 'src') this.url = ''; }
    load() {}
  }
  vi.stubGlobal('Audio', TestAudio);
  const epoch = Date.now();
  const now = () => (Date.now() - epoch) / 1000;
  function createGain() {
    let initial = 1;
    let points: { time: number; value: number }[] = [];
    const automate = (value: number, time: number) => { points.push({ time, value }); };
    const gain = {
      set value(level: number) { initial = level; },
      get value() {
        let previous = { time: 0, value: initial };
        for (const point of points) {
          if (point.time > now()) {
            const fraction = (now() - previous.time) / (point.time - previous.time);
            return previous.value + fraction * (point.value - previous.value);
          }
          previous = point;
        }
        return previous.value;
      },
      cancelScheduledValues(time: number) { points = points.filter(point => point.time < time); },
      setValueAtTime: automate, linearRampToValueAtTime: automate,
    };
    return { gain, connect: (to: AudioNode) => to };
  }
  const channel = new Map<TestAudio, ReturnType<typeof createGain>>();
  const ctx = {
    state: 'running', get currentTime() { return now(); }, createGain,
    createMediaElementSource: (el: TestAudio) => ({
      connect(gain: ReturnType<typeof createGain>) { channel.set(el, gain); return gain; },
    }),
  };
  const handoff = vi.fn();
  const stream = new StreamedOst(ctx as unknown as AudioContext, ctx.createGain() as unknown as GainNode, handoff);
  return { stream, requests, media, handoff, manifest, channel };
}

const advance = (ms: number) => vi.advanceTimersByTimeAsync(ms);
const url = (track: string) => '/assets/music/' + track + '.mp3';
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe('stream handoff on the audio clock', () => {
  it('fetches only the manifest in an empty installation, even when the scene changes', async () => {
    const { stream, requests, manifest, handoff } = playback([]);
    stream.setHomeMode(true);
    stream.start();
    await advance(0);
    stream.setHomeMode(false);
    stream.setCiv(peace.civId);
    stream.setCombatIntensity(1);
    stream.setCountdownTension(1);
    await advance(4000);
    expect(manifest.mock.calls.map(call => call[0])).toEqual(['/assets/music/manifest.json']);
    expect(requests).toEqual([]);
    expect(handoff).not.toHaveBeenCalledWith(true);
  });

  it('requires sustained heavy combat to enter battle, keeps both loops playing during fade, and needs 5 quiet seconds to leave', async () => {
    const civ = 'civ_' + peace.civId;
    const { stream, requests, media, channel } = playback([civ, 'battle_skirmish']);
    stream.setCiv(peace.civId);
    stream.start();
    await advance(2000);
    // Light skirmishes or brief bursts under 2.5s must keep the peaceful civ theme playing.
    stream.setCombatIntensity(.67);
    await advance(3000);
    expect(requests).toEqual([url(civ)]);
    stream.setCombatIntensity(.75);
    await advance(1500);
    stream.setCombatIntensity(.5);
    await advance(2000);
    expect(requests).toEqual([url(civ)]);
    // Sustained heavy battle (>= 0.68 for 2.5s) enters battle_skirmish with equal-power crossfade.
    stream.setCombatIntensity(.68);
    await advance(2500);
    await advance(900);
    expect(requests).toEqual([url(civ), url('battle_skirmish')]);
    expect(media.filter(el => !el.paused && el.loop && el.crossOrigin === 'anonymous')).toHaveLength(2);
    const old = media.find(el => el.src === url(civ))!;
    for (const { gain } of channel.values()) expect(gain.value ** 2).toBeCloseTo(.5, 2);
    old.currentTime = 11;
    await advance(1000);
    expect(old.paused).toBe(true);
    expect(old.currentTime).toBe(0);

    stream.setCombatIntensity(.34);
    await advance(4000);
    stream.setCombatIntensity(.35);
    await advance(1000);
    stream.setCombatIntensity(.34);
    await advance(4999);
    expect(requests).toHaveLength(2);
    await advance(2);
    expect(media.filter(el => !el.paused).map(el => el.src)).toContain(url(civ));
    expect(media).toHaveLength(2);
  });

  it('plays the latest scene after two more changes arrive during a crossfade', async () => {
    const { stream, media } = playback([...installed]);
    stream.setCiv(peace.civId);
    stream.start();
    await advance(2000);
    stream.setCombatIntensity(1);
    await advance(2600);
    stream.setCountdownTension(1);
    stream.setHomeMode(true);
    await advance(4000);
    expect(media).toHaveLength(2);
    expect(media.filter(el => !el.paused).map(el => el.src)).toEqual([url('home_overture')]);
  });

  it('returns the score to the synthesizer when the selected stream fails to play', async () => {
    const { stream, handoff } = playback(['home_overture', 'battle_climax'], async path => {
      if (path === url('battle_climax')) throw new Error('decode failed');
    });
    stream.setHomeMode(true);
    stream.start();
    await advance(2000);
    expect(handoff).toHaveBeenLastCalledWith(true);
    stream.setCountdownTension(1);
    stream.setHomeMode(false);
    await advance(2000);
    expect(handoff).toHaveBeenLastCalledWith(false);
  });

  it('resets stale combat state on home transitions and pauses late-resolving audio plays', async () => {
    const civ = 'civ_' + peace.civId;
    const { stream, media } = playback([civ, 'home_overture', 'battle_skirmish']);
    stream.setCiv(peace.civId);
    stream.start();
    await advance(2000);
    stream.setCombatIntensity(1);
    await advance(2600);
    await advance(2000);
    expect(media.filter(el => !el.paused).map(el => el.src)).toEqual([url('battle_skirmish')]);
    stream.setHomeMode(true);
    await advance(2000);
    expect(media.filter(el => !el.paused).map(el => el.src)).toEqual([url('home_overture')]);
    // Leaving home for a fresh match must start on the peaceful civ theme, never stale combat.
    stream.setHomeMode(false);
    await advance(2000);
    expect(media.filter(el => !el.paused).map(el => el.src)).toEqual([url(civ)]);
  });

  it('ignores late play completion after stopping and can start again', async () => {
    let finish!: () => void;
    const firstPlay = new Promise<void>(resolve => { finish = resolve; });
    const play = vi.fn(async () => {}).mockReturnValueOnce(firstPlay);
    const { stream, handoff } = playback(['home_overture'], play);
    stream.setHomeMode(true);
    stream.start();
    await advance(0);
    expect(play).toHaveBeenCalledOnce();
    expect(handoff).not.toHaveBeenCalledWith(true);
    stream.stop();
    finish();
    await advance(2000);
    expect(handoff).not.toHaveBeenCalledWith(true);
    stream.start();
    await advance(2000);
    expect(handoff).toHaveBeenLastCalledWith(true);
  });
});
