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
    duration = 60;
    ended = false;
    paused = true;
    crossOrigin = '';
    loop = false;
    constructor() { super(); media.push(this); }
    set src(value: string) { this.url = value; this.ended = false; if (value) requests.push(value); }
    get src() { return this.url; }
    get currentSrc() { return this.url; }
    async play() { await playTrack(this.url); this.paused = false; }
    pause() { this.paused = true; }
    finish() {
      this.currentTime = this.duration;
      this.ended = this.paused = true;
      this.dispatchEvent(new Event('ended'));
    }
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

it('warms the selected opening without playing, and reuses it for the real crossfading slot', async () => {
  const play = vi.fn(async () => {});
  const { stream, requests, media, channel, manifest } = playback(['home_overture', 'civ_' + peace.civId], play);
  stream.prepareOpening(false, undefined, 0);
  await advance(0);
  expect(requests).toEqual([]); // a direct match has not supplied its civilization yet
  stream.prepareOpening(false, peace.civId, 0);
  stream.prepareOpening(false, peace.civId, 0);
  expect(requests).toEqual([url('civ_' + peace.civId)]);
  expect(media).toHaveLength(1);
  expect(media[0]!.paused).toBe(true);
  expect(channel.size).toBe(0);
  expect(play).not.toHaveBeenCalled();
  stream.start();
  await advance(0);
  expect(play).toHaveBeenCalledTimes(1);
  expect(requests).toEqual([url('civ_' + peace.civId)]);
  expect(channel.has(media[0]!)).toBe(true);
  expect(manifest).toHaveBeenCalledTimes(1);
  stream.dispose();
});

it('cancels a superseded or disposed preloaded stream without starting it', async () => {
  const play = vi.fn(async () => {});
  const { stream, media, requests } = playback(['home_overture', 'civ_' + peace.civId], play);
  stream.prepareOpening(true, undefined, 0);
  await advance(0);
  stream.prepareOpening(false, undefined, 0);
  expect(media[0]!.src).toBe('');
  stream.prepareOpening(false, peace.civId, 0);
  expect(requests).toEqual([url('home_overture'), url('civ_' + peace.civId)]);
  stream.dispose();
  expect(media.at(-1)!.src).toBe('');
  expect(play).not.toHaveBeenCalled();
});

describe('civilization playlists', () => {
  const civ = 'civ_' + peace.civId;
  async function startPlaylist(tracks: string[], playTrack?: (path: string) => Promise<void>) {
    const player = playback(tracks, playTrack);
    player.stream.setCiv(peace.civId);
    player.stream.start();
    await advance(2000);
    const current = () => {
      const playing = player.media.filter(el => !el.paused);
      expect(playing).toHaveLength(1);
      return playing[0]!;
    };
    const finishTrack = async () => {
      current().finish();
      await advance(2000);
    };
    return { ...player, current, finishTrack };
  }

  it('cycles numbered tracks in numeric order, wraps, and ignores other civilization IDs', async () => {
    const sequence = [civ, civ + '_2', civ + '_3', civ + '_10'];
    const { requests, current, finishTrack, media } = await startPlaylist([
      civ + '_10', civ + '_2', civ + '_east_2', civ, civ + '_2', civ + '_3', civ + '_alt',
    ]);
    for (const id of sequence) {
      expect(current().src).toBe(url(id));
      expect(current().loop).toBe(false);
      await finishTrack();
    }
    expect(requests).toEqual([...sequence, civ].map(url));
    expect(media).toHaveLength(2);
  });

  it('crossfades near the end and ignores the retiring track ending during the fade', async () => {
    const { media, requests, channel, current } = await startPlaylist([civ, civ + '_2', civ + '_3']);
    const outgoing = current();
    outgoing.currentTime = outgoing.duration - 4;
    outgoing.dispatchEvent(new Event('timeupdate'));
    expect(requests).toHaveLength(1);
    outgoing.currentTime = outgoing.duration - 1.8;
    outgoing.dispatchEvent(new Event('timeupdate'));
    outgoing.dispatchEvent(new Event('timeupdate'));
    await advance(900);
    expect(requests).toEqual([url(civ), url(civ + '_2')]);
    expect(media.filter(el => !el.paused)).toHaveLength(2);
    for (const { gain } of channel.values()) expect(gain.value ** 2).toBeCloseTo(.5, 2);
    outgoing.finish();
    await advance(1000);
    expect(current().src).toBe(url(civ + '_2'));
    expect(requests).toHaveLength(2);
  });

  it('defers imperial selection until natural completion and then resumes the full rotation', async () => {
    const { stream, requests, current, finishTrack } = await startPlaylist([civ, civ + '_2', civ + '_3']);
    stream.setAge('imperial');
    await advance(2000);
    expect(current().src).toBe(url(civ));
    for (let i = 0; i < 3; i++) {
      stream.setAge('imperial');
      await finishTrack();
    }
    expect(requests).toEqual([civ, civ + '_3', civ, civ + '_2'].map(url));
  });

  it.each(['feudal', 'castle'] as const)('prefers the prosperity theme at the next boundary in %s', async age => {
    const { stream, current, finishTrack } = await startPlaylist([civ, civ + '_2', civ + '_3']);
    await finishTrack();
    await finishTrack();
    stream.setAge(age);
    expect(current().src).toBe(url(civ + '_3'));
    await finishTrack();
    expect(current().src).toBe(url(civ + '_2'));
  });

  it('rotates on returning from battle, honoring a new age and keeping the battle loop intact', async () => {
    const { stream, requests, current, finishTrack } = await startPlaylist([civ, civ + '_2', civ + '_3', 'battle_skirmish']);
    await finishTrack();
    stream.setCombatIntensity(.68);
    await advance(4500);
    expect(current().src).toBe(url('battle_skirmish'));
    expect(current().loop).toBe(true);
    stream.setAge('imperial');
    stream.setCombatIntensity(.34);
    await advance(4999);
    expect(requests).toHaveLength(3);
    await advance(2000);
    expect(current().src).toBe(url(civ + '_3'));
    stream.setCombatIntensity(.68);
    await advance(4500);
    stream.setCombatIntensity(0);
    await advance(7000);
    expect(current().src).toBe(url(civ));
    expect(current().loop).toBe(false);
  });

  it('keeps the sole playable variation looping when another file fails to decode', async () => {
    const { current, requests } = await startPlaylist([civ, civ + '_2'], async path => {
      if (path === url(civ)) throw new Error('decode failed');
    });
    expect(requests).toEqual([url(civ), url(civ + '_2')]);
    expect(current().loop).toBe(true);
  });

  it('skips an unreadable age preference without replaying the outgoing theme', async () => {
    const { stream, current, requests, finishTrack } = await startPlaylist([civ, civ + '_2', civ + '_3'], async path => {
      if (path === url(civ + '_3')) throw new Error('decode failed');
    });
    stream.setAge('imperial');
    await finishTrack();
    expect(current().src).toBe(url(civ + '_2'));
    expect(requests).toEqual([civ, civ + '_3', civ + '_2'].map(url));
  });

  it('keeps the home stream playing when a superseded playlist play promise settles on its slot', async () => {
    let finishLoading!: () => void;
    const { stream, current, requests, media } = await startPlaylist([civ, civ + '_2', 'home_overture'], path =>
      path === url(civ + '_2') ? new Promise<void>(resolve => { finishLoading = resolve; }) : Promise.resolve());
    current().finish();
    await advance(0);
    stream.setHomeMode(true);
    await advance(2000);
    expect(current().src).toBe(url('home_overture'));
    finishLoading();
    await advance(0);
    expect(current().src).toBe(url('home_overture'));
    expect(requests).toEqual([civ, civ + '_2', 'home_overture'].map(url));
    stream.dispose();
    for (const track of media) track.dispatchEvent(new Event('ended'));
    await advance(2000);
    expect(media.every(track => track.paused)).toBe(true);
    expect(requests).toHaveLength(3);
  });
});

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
