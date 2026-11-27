import type { VoiceLanguage } from './reverb-bus.js';

type Language = Exclude<VoiceLanguage, 'off'>;
const clips = [
  'narrator_match_start', 'narrator_age_feudal', 'narrator_age_castle', 'narrator_age_imperial',
  'narrator_under_attack', 'narrator_wall_breach', 'narrator_victory', 'narrator_defeat',
  'villager_select', 'villager_work', 'villager_build', 'infantry_select', 'infantry_move', 'infantry_attack',
  'cavalry_select', 'cavalry_attack', 'ranged_select', 'ranged_attack', 'siege_order', 'ship_order',
  'taunt_11', 'taunt_14', 'taunt_21', 'taunt_30',
] as const;
export type VoiceClipId = typeof clips[number];
export type NarratorId = Extract<VoiceClipId, `narrator_${string}`>;
type Manifest = Map<Language, Set<VoiceClipId>>;

// Alerts can yield to an age announcement, and settlement takes precedence over both.
function priority(clip: VoiceClipId): number {
  if (clip === 'narrator_victory' || clip === 'narrator_defeat') return 5;
  if (clip === 'narrator_under_attack' || clip === 'narrator_wall_breach') return 3;
  if (clip.startsWith('narrator_')) return 4;
  return clip.startsWith('taunt_') ? 2 : 1;
}

async function readManifest(signal: AbortSignal): Promise<Manifest> {
  const installed: Manifest = new Map();
  try {
    const response = await fetch('/assets/voices/manifest.json', { signal });
    if (!response.ok) return installed;
    const data: unknown = await response.json();
    if (!data || typeof data !== 'object' || !('languages' in data) || !Array.isArray(data.languages) ||
        !('voices' in data) || !data.voices || typeof data.voices !== 'object') return installed;
    const voices = data.voices as Partial<Record<Language, unknown>>;
    for (const lang of ['zh', 'en', 'ja'] as const) {
      const list = voices[lang];
      if (data.languages.includes(lang) && Array.isArray(list)) {
        installed.set(lang, new Set(clips.filter(id => list.includes(id))));
      }
    }
  } catch { /* Audio packs are optional. An unavailable index grants no clip URLs. */ }
  return installed;
}

interface Utterance { priority: number; source?: AudioBufferSourceNode }

/** A single reservation covers both decoding and playback, so late downloads cannot speak out of turn. */
export class VoiceBank {
  private manifest?: Promise<Manifest>;
  private readonly buffers = new Map<string, Promise<AudioBuffer | undefined>>();
  private readonly lifetime = new AbortController();
  private readonly nextAllowed = new Map<string, number>();
  private active?: Utterance;
  private revision = 0;

  constructor(private readonly ctx: AudioContext, private readonly output: AudioNode, private language: VoiceLanguage = 'zh') {}

  setLanguage(language: VoiceLanguage): void {
    if (this.language === language || this.lifetime.signal.aborted) return;
    this.stop();
    this.nextAllowed.clear();
    this.language = language;
    if (language !== 'off') this.loadManifest();
  }

  private loadManifest(): Promise<Manifest> {
    return this.manifest ??= readManifest(this.lifetime.signal);
  }

  private buffer(lang: Language, clip: VoiceClipId): Promise<AudioBuffer | undefined> {
    const key = lang + '/' + clip;
    let cached = this.buffers.get(key);
    if (!cached) {
      cached = (async () => {
        try {
          const response = await fetch('/assets/voices/' + key + '.mp3', { signal: this.lifetime.signal });
          if (response.ok) return await this.ctx.decodeAudioData(await response.arrayBuffer());
        } catch { /* Remember broken files for this bank instead of retrying on every order. */ }
      })();
      this.buffers.set(key, cached);
    }
    return cached;
  }

  async play(clip: VoiceClipId): Promise<boolean> {
    const lang = this.language, revision = this.revision;
    if (lang === 'off' || this.lifetime.signal.aborted) return false;
    const manifest = await this.loadManifest();
    if (revision !== this.revision || !manifest.get(lang)?.has(clip)) return false;
    const rank = priority(clip);
    const group = rank === 1 ? 'unit' : rank === 2 ? 'taunt' : clip;
    if (performance.now() < (this.nextAllowed.get(group) ?? 0) || (this.active && rank <= this.active.priority)) return false;
    this.release();
    const request: Utterance = { priority: rank };
    this.active = request;
    const buffer = await this.buffer(lang, clip);
    if (this.active !== request) return false;
    if (!buffer) { this.active = undefined; return false; }
    try {
      const source = this.ctx.createBufferSource();
      request.source = source;
      source.buffer = buffer;
      source.connect(this.output);
      source.onended = () => {
        source.disconnect();
        if (this.active === request) this.active = undefined;
      };
      source.start();
      const interval = rank === 1 ? 1600 : rank === 2 ? 1500 :
        clip === 'narrator_under_attack' ? 22000 : clip === 'narrator_wall_breach' ? 12000 : 0;
      if (interval) this.nextAllowed.set(group, performance.now() + interval);
      return true;
    } catch {
      this.release();
      return false;
    }
  }

  private release(): void {
    const source = this.active?.source;
    this.active = undefined;
    if (!source) return;
    source.onended = null;
    try { source.stop(); } catch { /* start() can fail if the audio device closes. */ }
    source.disconnect();
  }

  stop(): void {
    this.revision++;
    this.release();
  }

  dispose(): void {
    this.stop();
    this.lifetime.abort();
    this.buffers.clear();
  }
}
