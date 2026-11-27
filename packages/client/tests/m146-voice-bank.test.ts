import { afterEach, describe, expect, it, vi } from 'vitest';
import { VoiceBank } from '../src/audio/voice-bank.js';
import { readAudioPreferences, writeAudioPreferences, type VoiceLanguage } from '../src/audio/reverb-bus.js';
import { SnapshotAudio } from '../src/audio/snapshot-audio.js';
import { SoundEngine } from '../src/audio/sound-engine.js';
import { FogState, type AgeId, type PlayerHudState, type RenderSnapshot, type SimEvent } from '@empire/contracts';

class Source {
  buffer: AudioBuffer | null = null;
  onended: (() => void) | null = null;
  playing = false;
  connect = vi.fn();
  disconnect = vi.fn();
  start = vi.fn(() => { this.playing = true; });
  stop = vi.fn(() => { this.playing = false; });
  finish() {
    this.playing = false;
    this.onended?.();
  }
}

const manifestPath = '/assets/voices/manifest.json';
const mp3 = (language: string, id: string) => `/assets/voices/${language}/${id}.mp3`;

function playback(clips: string[], language: VoiceLanguage = 'zh') {
  vi.useFakeTimers();
  const requests: string[] = [];
  const voices: Record<string, string[]> = { zh: [...clips], en: [...clips], ja: [...clips] };
  const fetcher = vi.fn(async (url: string) => {
    requests.push(url);
    return url === manifestPath ? Response.json({ languages: Object.keys(voices), voices })
      : new Response(new Uint8Array([1, 2, 3]));
  });
  vi.stubGlobal('fetch', fetcher);
  const output = {} as AudioNode;
  const sources: Source[] = [];
  const clock = {
    state: 'running',
    get currentTime() { return performance.now() / 1000; },
    decodeAudioData: vi.fn(async (_bytes: ArrayBuffer) => ({ duration: 3 }) as AudioBuffer),
    createBufferSource() {
      const source = new Source();
      sources.push(source);
      return source;
    },
  };
  const bank = new VoiceBank(clock as unknown as AudioContext, output, language);
  return { bank, requests, sources, voices, decode: clock.decodeAudioData, fetcher };
}

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

describe('manifest-driven voice playback', () => {
  it('only fetches the manifest for missing clips, including clips installed in another language', async () => {
    const { bank, voices, requests, decode } = playback([]);
    voices.en.push('narrator_match_start');
    await Promise.all([bank.play('narrator_match_start'), bank.play('villager_work')]);
    await bank.play('narrator_match_start');
    expect(requests).toEqual([manifestPath]);
    expect(decode).not.toHaveBeenCalled();
    bank.setLanguage('en');
    expect(await bank.play('narrator_match_start')).toBe(true);
    expect(requests).toEqual([manifestPath, mp3('en', 'narrator_match_start')]);
  });

  it('uses distinct language buffers, immediately silences off, and reuses decoded audio on return', async () => {
    const id = 'infantry_move';
    const { bank, requests, sources, decode } = playback([id]);
    for (const language of ['zh', 'en', 'ja'] as const) {
      bank.setLanguage(language);
      vi.advanceTimersByTime(1600);
      expect(await bank.play(id)).toBe(true);
      expect(sources.filter(s => s.playing)).toHaveLength(1);
    }
    bank.setLanguage('off');
    expect(sources.some(s => s.playing)).toBe(false);
    expect(await bank.play(id)).toBe(false);
    bank.setLanguage('zh');
    vi.advanceTimersByTime(1600);
    expect(await bank.play(id)).toBe(true);
    expect(requests).toEqual([manifestPath, ...['zh', 'en', 'ja'].map(lang => mp3(lang, id))]);
    expect(decode).toHaveBeenCalledTimes(3);
    bank.dispose();
    expect(sources.some(s => s.playing)).toBe(false);
  });

  it('permits exactly one speaker and gives narration precedence over taunts and unit acknowledgements', async () => {
    const { bank, requests, sources } = playback(['villager_select', 'taunt_11', 'narrator_under_attack', 'infantry_move', 'taunt_21']);
    for (const id of ['villager_select', 'taunt_11', 'narrator_under_attack'] as const) {
      expect(await bank.play(id)).toBe(true);
      expect(sources.filter(s => s.playing)).toEqual([sources.at(-1)]);
    }
    // A late ended notification from the preempted unit must not unlock the current narrator.
    sources[0]!.finish();
    vi.advanceTimersByTime(2100);
    expect(await bank.play('taunt_21')).toBe(false);
    expect(await bank.play('infantry_move')).toBe(false);
    expect(requests).not.toContain(mp3('zh', 'infantry_move'));
    expect(sources).toHaveLength(3);
    sources[2]!.finish();
    expect(await bank.play('infantry_move')).toBe(true);
  });

  it('does not start a stale in-flight translation after switching off', async () => {
    const { bank, sources, decode } = playback(['infantry_move']);
    let finishDecode!: (buffer: AudioBuffer) => void;
    let decoding!: () => void;
    const started = new Promise<void>(resolve => { decoding = resolve; });
    decode.mockImplementationOnce(() => new Promise(resolve => { finishDecode = resolve; decoding(); }));
    const waiting = bank.play('infantry_move');
    await started;
    bank.setLanguage('off');
    finishDecode({ duration: 2 } as AudioBuffer);
    expect(await waiting).toBe(false);
    expect(sources.some(s => s.start.mock.calls.length)).toBe(false);
  });

  it.each([
    ['villager_select', 'cavalry_attack', 1600],
    ['taunt_14', 'taunt_30', 1500],
    ['narrator_under_attack', 'narrator_under_attack', 22000],
    ['narrator_wall_breach', 'narrator_wall_breach', 12000],
  ] as const)('enforces the %s cooldown through its exact interval', async (first, next, interval) => {
    const { bank, sources } = playback([first, next]);
    expect(await bank.play(first)).toBe(true);
    sources.at(-1)!.finish();
    vi.advanceTimersByTime(interval - 1);
    expect(await bank.play(next)).toBe(false);
    vi.advanceTimersByTime(1);
    expect(await bank.play(next)).toBe(true);
    expect(sources).toHaveLength(2);
  });

  it('keeps missing or undecodable packs silent without rejecting gameplay calls', async () => {
    const { bank, sources, decode } = playback(['infantry_select']);
    decode.mockRejectedValueOnce(new Error('Unsupported audio'));
    expect(await bank.play('infantry_select')).toBe(false);
    expect(sources.some(s => s.playing)).toBe(false);
    const empty = playback(['narrator_match_start']);
    empty.fetcher.mockRejectedValueOnce(new Error('Network unavailable'));
    expect(await empty.bank.play('narrator_match_start')).toBe(false);
    expect(empty.requests.some(path => path.endsWith('.mp3'))).toBe(false);
  });
});

it('loads legacy mixer settings, validates voice preferences and persists their changes', () => {
  const values = new Map([['empire.audio', JSON.stringify({ musicVolume: .2, sfxVolume: 0, musicEnabled: false, muted: true })]]);
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
  });
  const prefs = readAudioPreferences();
  expect(prefs).toEqual({ musicVolume: .2, sfxVolume: 0, musicEnabled: false, muted: true, voiceLanguage: 'zh', voiceVolume: .85 });
  writeAudioPreferences({ ...prefs, voiceLanguage: 'ja', voiceVolume: .35 });
  expect(readAudioPreferences()).toEqual({ ...prefs, voiceLanguage: 'ja', voiceVolume: .35 });
  values.set('empire.audio', JSON.stringify({ voiceLanguage: 'invalid', voiceVolume: 5 }));
  expect(readAudioPreferences()).toMatchObject({ voiceLanguage: 'zh', voiceVolume: 1 });
});

it('narrates the viewing seat’s match, ages and alarms and keeps hidden or skipped events silent', () => {
  const narrator = vi.fn(), sound = Object.assign(new SoundEngine(), { playNarrator: narrator });
  const audio = new SnapshotAudio(sound);
  const player: PlayerHudState = {
    playerId: 3, team: 0, name: 'viewer', civId: 'aegis_kingdom', archStyle: 'generic', age: 'dark',
    colorIndex: 3, resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: 0, populationCap: 10,
    idleVillagerIds: [], researchedTechIds: [], score: 0, defeated: false,
  };
  let previous: RenderSnapshot | null = null;
  function frame(tick: number, age: AgeId, events: SimEvent[] = [], narrate = true) {
    const snapshot: RenderSnapshot = { tick, stateHash: 0, viewerPlayerId: 3, players: [{ ...player, age }],
      events, entities: [], projectiles: [], fogGrid: Uint8Array.of(FogState.VISIBLE, FogState.EXPLORED),
      mapWidth: 2, mapHeight: 1 };
    audio.update(snapshot, previous, undefined, true, narrate);
    previous = snapshot;
  }
  const hit = (tick: number, playerId: number): SimEvent =>
    ({ type: 'under_attack', tick, playerId, entityId: 1, x: 500, y: 500 });
  const breach = (tick: number, x: number): SimEvent =>
    ({ type: 'tactical_callout', kind: 'wall_breach', tick, x, y: 500 });
  frame(0, 'dark');
  frame(1, 'feudal');
  frame(2, 'castle');
  frame(3, 'imperial');
  frame(4, 'imperial', [hit(4, 0), breach(4, 1500)]);
  frame(5, 'imperial', [hit(5, 3)]);
  frame(6, 'imperial', [breach(6, 500)]);
  frame(7, 'imperial', [hit(7, 3)], false);
  frame(8, 'imperial', [hit(7, 3)]);
  expect(narrator.mock.calls.flat()).toEqual(['narrator_match_start', 'narrator_age_feudal', 'narrator_age_castle',
    'narrator_age_imperial', 'narrator_under_attack', 'narrator_wall_breach']);
});

it('routes real selection, order, taunt and result entry points to the voice channel', () => {
  const sound = new SoundEngine();
  const play = vi.fn().mockResolvedValue(true);
  vi.stubGlobal('document', { hidden: false });
  // Supply an unlocked device and record only the dispatch across the audio-bank boundary.
  Object.assign(sound, { ctx: { state: 'running' }, voices: { play } });
  sound.playSelectUnit(['villager']);
  sound.playOrderGather();
  sound.playBuildPlace();
  sound.playSelectUnit(['infantry']);
  sound.playOrderMove();
  sound.playOrderAttack();
  sound.playSelectUnit(['cavalry', 'ranged']);
  sound.playOrderMove();
  sound.playOrderAttack();
  sound.playSelectUnit(['archer']);
  sound.playOrderAttack(['gunpowder']);
  sound.playOrderMove(['siege']);
  sound.playSelectUnit(['ship', 'siege']);
  sound.playSelectUnit(['wildlife']);
  for (const text of ['普通聊天', '11', '14', '21', '30']) sound.playChatChime(text);
  sound.playVictoryFanfare(true);
  sound.playVictoryFanfare(false);
  expect(play.mock.calls.flat()).toEqual(['villager_select', 'villager_work', 'villager_build',
    'infantry_select', 'infantry_move', 'infantry_attack', 'cavalry_select', 'cavalry_select', 'cavalry_attack',
    'ranged_select', 'ranged_attack', 'siege_order', 'ship_order', 'taunt_11', 'taunt_14', 'taunt_21', 'taunt_30',
    'narrator_victory', 'narrator_defeat']);
});
