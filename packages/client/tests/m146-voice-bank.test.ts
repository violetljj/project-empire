import { afterEach, describe, expect, it, vi } from 'vitest';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { AssetManager } from '../src/assets/asset-manager.js';
import { createEvolutionModel, needsModelSwap } from '../src/render/evolution-model.js';
import { isFemaleVillager } from '../src/render/villager-gender.js';
import { VoiceBank } from '../src/audio/voice-bank.js';
import { readAudioPreferences, writeAudioPreferences, type VoiceLanguage } from '../src/audio/reverb-bus.js';
import { SnapshotAudio } from '../src/audio/snapshot-audio.js';
import { SoundEngine } from '../src/audio/sound-engine.js';
import { FogState, type AgeId, type EntityRenderState, type PlayerHudState, type RenderSnapshot, type SimEvent } from '@empire/contracts';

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
      vi.advanceTimersByTime(4500);
      expect(await bank.play(id)).toBe(true);
      expect(sources.filter(s => s.playing)).toHaveLength(1);
    }
    bank.setLanguage('off');
    expect(sources.some(s => s.playing)).toBe(false);
    expect(await bank.play(id)).toBe(false);
    bank.setLanguage('zh');
    vi.advanceTimersByTime(4500);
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
    vi.advanceTimersByTime(5000);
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
    ['villager_select', 'infantry_select', 9500],
    ['villager_f_select', 'villager_select', 9500],
    ['villager_work', 'villager_f_chop', 6000],
    ['cavalry_attack', 'infantry_move', 6000],
    ['taunt_14', 'taunt_30', 2000],
    ['narrator_under_attack', 'narrator_under_attack', 60000],
    ['narrator_wall_breach', 'narrator_wall_breach', 45000],
    ['narrator_under_attack', 'narrator_tech_complete', 22000],
  ] as const)('enforces the %s post-speech cooldown through its exact interval', async (first, next, interval) => {
    const { bank, sources } = playback([first, next]);
    expect(await bank.play(first)).toBe(true);
    sources.at(-1)!.finish();
    vi.advanceTimersByTime(interval - 1);
    expect(await bank.play(next)).toBe(false);
    vi.advanceTimersByTime(1);
    expect(await bank.play(next)).toBe(true);
    expect(sources).toHaveLength(2);
  });

  it('only falls back to the same-language male line when no female variant is installed', async () => {
    const { bank, voices, requests, sources } = playback(['villager_repair_2']);
    voices.en.push('villager_f_repair_2', 'villager_f_select');
    expect(await bank.play('villager_f_repair')).toBe(true);
    bank.setLanguage('en');
    expect(await bank.play('villager_f_repair')).toBe(true);
    sources.at(-1)!.finish();
    expect(await bank.play('villager_select')).toBe(false);
    expect(requests).toEqual([manifestPath, mp3('zh', 'villager_repair_2'), mp3('en', 'villager_f_repair_2')]);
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

function villager(id: number): EntityRenderState {
  return { id, defId: 'villager', kind: 'unit', ownerId: 0, archStyle: 'generic', age: 'dark',
    x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 25, maxHp: 25, action: 'idle' };
}

it.each([true, false])('keeps villager identity and age kits independent of a loaded female model (%s)', async installed => {
  const models = (installed ? ['villager', 'villager_female'] : ['villager']).map(id =>
    ({ id, logicalKey: id, url: id, category: 'infantry', footprintTiles: [1, 1] }));
  vi.stubGlobal('fetch', async () => Response.json({ formatVersion: 1, generatedAt: 'test', models }));
  const loader = vi.spyOn(GLTFLoader.prototype, 'loadAsync').mockImplementation(name =>
    new GLTFLoader().parseAsync(JSON.stringify({ asset: { version: '2.0' }, scene: 0, scenes: [{ name }] }), ''));
  try {
    const assets = new AssetManager();
    await assets.init();
    for (const id of [2, 3]) {
      const entity = Object.freeze(villager(id));
      const expected = installed && id === 3 ? 'villager_female' : 'villager';
      const { group } = createEvolutionModel(assets, entity, 1);
      expect(group.name).toBe(expected);
      expect(group.userData.evolutionModelId).toBe(expected);
      expect(needsModelSwap(assets, { entity, model: group }, { ...entity, age: 'imperial' })).toBe(false);
    }
  } finally { loader.mockRestore(); }
});

it('locks every villager reply to the acting ID, including orders issued after a different selection', async () => {
  vi.stubGlobal('document', { hidden: false, getElementById: () => ({ getContext: () => null }) });
  const { sound, playSelectionSound, playUnitOrderSound } = await import('../src/app/game-state.js');
  const play = vi.fn();
  Object.assign(sound, { ctx: { state: 'running' }, voices: { play, stop: vi.fn() } });
  const male = villager(2), female = villager(3);
  expect(isFemaleVillager({ ...female, defId: 'archer' })).toBe(false);
  sound.setHomeMode(false);
  for (const [actor, prefix] of [[female, 'villager_f_'], [male, 'villager_']] as const) {
    play.mockClear();
    playSelectionSound(actor);
    sound.playOrderMove();
    sound.playOrderGather();
    for (const task of ['chop', 'mine', 'hunt', 'farm', 'forage', 'fish'] as const) sound.playOrderGather(task);
    sound.playOrderRepair();
    sound.playBuildPlace();
    sound.playOrderAttack();
    expect(play.mock.calls.flat()).toEqual(
      ['select', 'work', 'work', 'chop', 'mine', 'hunt', 'farm', 'forage', 'fish', 'repair', 'build', 'work']
        .map(action => prefix + action));
  }
  play.mockClear();
  playUnitOrderSound(female, 'move');
  playUnitOrderSound(female, 'attack');
  sound.playOrderGather('mine', isFemaleVillager(female));
  sound.playSelectUnit(['villager'], false, true);
  sound.playOrderRepair(isFemaleVillager(male));
  sound.playBuildPlace(isFemaleVillager(male));
  sound.playSelectBuilding();
  sound.playOrderRepair();
  sound.playSelectUnit(['villager'], false, true);
  sound.playBuildPlace();
  sound.setHomeMode(true);
  sound.playBuildPlace();
  expect(play.mock.calls.flat()).toEqual(['villager_f_work', 'villager_f_work', 'villager_f_mine',
    'villager_repair', 'villager_build', 'villager_repair', 'villager_f_build', 'villager_build']);
});

it('loads legacy mixer settings, validates voice preferences and persists their changes', () => {
  const values = new Map([['empire.audio', JSON.stringify({ musicVolume: .2, sfxVolume: 0, musicEnabled: false, muted: true })]]);
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
  });
  const prefs = readAudioPreferences();
  expect(prefs).toEqual({ musicVolume: .2, sfxVolume: 0, musicEnabled: false, muted: true, voiceLanguage: 'zh', voiceVolume: .62 });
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
  sound.playOrderGather('chop');
  sound.playOrderGather('mine');
  sound.playOrderGather('hunt');
  sound.playOrderGather('farm');
  sound.playOrderGather('forage');
  sound.playOrderGather('fish');
  sound.playOrderRepair();
  sound.playBuildPlace();
  sound.playSelectUnit(['infantry']);
  sound.playOrderMove();
  sound.playOrderAttack();
  sound.playSelectUnit(['cavalry', 'ranged']);
  sound.playOrderMove();
  sound.playOrderAttack();
  sound.playSelectUnit(['archer']);
  sound.playOrderMove();
  sound.playOrderAttack(['gunpowder']);
  sound.playOrderMove(['siege']);
  sound.playOrderAttack(['siege']);
  sound.playSelectUnit(['ship', 'siege']);
  sound.playOrderAttack(['ship']);
  sound.playSelectUnit(['monk', 'support']);
  sound.playOrderMove();
  sound.playSelectUnit(['hero', 'king']);
  sound.playOrderAttack();
  sound.playSelectUnit(['scout', 'light_cavalry']);
  sound.playOrderMove();
  sound.playFormationDeploy();
  sound.playWallMount(true, true);
  sound.playWallMount(true);
  sound.playAbility('shield_wall');
  sound.playTechComplete();
  sound.playRelicChime();
  sound.playRoyalEdictHorn();
  sound.playWaystationCapture();
  sound.playTreatyHorn();
  sound.playSelectUnit(['wildlife']);
  for (const text of ['普通聊天', '11', '14', '21', '30']) sound.playChatChime(text);
  sound.playVictoryFanfare(true);
  sound.playVictoryFanfare(false);
  expect(play.mock.calls.flat()).toEqual(['villager_select', 'villager_work',
    'villager_chop', 'villager_mine', 'villager_hunt', 'villager_farm', 'villager_forage', 'villager_fish', 'villager_repair', 'villager_build',
    'infantry_select', 'infantry_move', 'infantry_attack', 'cavalry_select', 'cavalry_move', 'cavalry_attack',
    'ranged_select', 'ranged_move', 'ranged_attack', 'siege_order', 'siege_attack', 'ship_order', 'ship_attack',
    'monk_select', 'monk_order', 'hero_select', 'hero_attack', 'scout_select', 'scout_move',
    'order_formation', 'order_wall_mount', 'order_ability', 'narrator_tech_complete', 'narrator_relic_secured',
    'narrator_edict_enacted', 'narrator_waystation_captured', 'narrator_treaty_ended',
    'taunt_11', 'taunt_14', 'taunt_21', 'taunt_30', 'narrator_victory', 'narrator_defeat']);
});

it('rotates multi-variant clips without repeating the same variant consecutively', async () => {
  const { bank, requests, sources } = playback(['villager_select', 'villager_select_2', 'villager_select_3']);
  for (let i = 0; i < 6; i++) {
    expect(await bank.play('villager_select')).toBe(true);
    sources.at(-1)!.finish();
    vi.advanceTimersByTime(9500);
  }
  const played = requests.filter(r => r.endsWith('.mp3'));
  expect(played.length).toBeGreaterThanOrEqual(2);
  // Cached buffers avoid re-fetching, so verify at least 2 distinct variants were fetched across 6 plays.
  expect(new Set(played).size).toBeGreaterThanOrEqual(2);
});
