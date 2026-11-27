import type { VoiceLanguage } from './reverb-bus.js';

type Language = Exclude<VoiceLanguage, 'off'>;
const clips = [
  'narrator_match_start', 'narrator_age_feudal', 'narrator_age_castle', 'narrator_age_imperial',
  'narrator_under_attack', 'narrator_wall_breach', 'narrator_victory', 'narrator_defeat',
  'narrator_tech_complete', 'narrator_relic_secured', 'narrator_edict_enacted',
  'narrator_waystation_captured', 'narrator_treaty_ended', 'narrator_ambush',
  'villager_select', 'villager_work', 'villager_build',
  'villager_chop', 'villager_mine', 'villager_hunt', 'villager_farm', 'villager_forage', 'villager_fish', 'villager_repair',
  'villager_f_select', 'villager_f_work', 'villager_f_build', 'villager_f_chop', 'villager_f_mine',
  'villager_f_hunt', 'villager_f_farm', 'villager_f_forage', 'villager_f_fish', 'villager_f_repair',
  'infantry_select', 'infantry_move', 'infantry_attack',
  'cavalry_select', 'cavalry_move', 'cavalry_attack',
  'ranged_select', 'ranged_move', 'ranged_attack',
  'siege_order', 'siege_attack', 'ship_order', 'ship_attack',
  'monk_select', 'monk_order', 'hero_select', 'hero_move', 'hero_attack',
  'scout_select', 'scout_move', 'order_formation', 'order_wall_mount', 'order_ability',
  'taunt_11', 'taunt_14', 'taunt_21', 'taunt_30',
] as const;
export type VoiceClipId = typeof clips[number];
export type NarratorId = Extract<VoiceClipId, `narrator_${string}`>;
type Manifest = Map<Language, Map<VoiceClipId, string[]>>;

const clipSet = new Set<string>(clips);

function baseClipId(fileId: string): VoiceClipId | undefined {
  if (clipSet.has(fileId)) return fileId as VoiceClipId;
  const trimmed = fileId.replace(/_[2-9]\d*$/, '');
  return trimmed !== fileId && clipSet.has(trimmed) ? trimmed as VoiceClipId : undefined;
}

// Alerts can yield to an age announcement, and settlement takes precedence over both.
function priority(clip: VoiceClipId): number {
  if (clip === 'narrator_victory' || clip === 'narrator_defeat') return 5;
  if (clip === 'narrator_under_attack' || clip === 'narrator_wall_breach' || clip === 'narrator_ambush' ||
      clip === 'narrator_tech_complete' || clip === 'narrator_relic_secured' || clip === 'narrator_waystation_captured') return 3;
  if (clip.startsWith('narrator_')) return 4;
  return clip.startsWith('taunt_') ? 2 : 1;
}

export const UNIT_VOICE_COOLDOWN_MS = 4500;
export const SELECT_VOICE_COOLDOWN_MS = 7000;

function cooldownFor(clip: VoiceClipId, rank: number): number {
  if (rank === 1) return clip.endsWith('_select') ? SELECT_VOICE_COOLDOWN_MS : UNIT_VOICE_COOLDOWN_MS;
  if (rank === 2) return 2000;
  if (clip === 'narrator_under_attack') return 26000;
  if (clip === 'narrator_wall_breach') return 16000;
  if (clip === 'narrator_ambush') return 25000;
  if (clip === 'narrator_tech_complete' || clip === 'narrator_relic_secured' || clip === 'narrator_waystation_captured') return 20000;
  return 0;
}

function throttleGroup(clip: VoiceClipId, rank: number): string {
  if (rank === 1) return clip.endsWith('_select') ? 'unit_select' : 'unit_order';
  return rank === 2 ? 'taunt' : clip;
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
      if (!data.languages.includes(lang) || !Array.isArray(list)) continue;
      const byClip = new Map<VoiceClipId, string[]>();
      for (const raw of list) {
        if (typeof raw !== 'string') continue;
        const base = baseClipId(raw);
        if (!base) continue;
        let variants = byClip.get(base);
        if (!variants) { variants = []; byClip.set(base, variants); }
        if (!variants.includes(raw)) variants.push(raw);
      }
      installed.set(lang, byClip);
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
  private readonly lastVariant = new Map<string, string>();
  private active?: Utterance;
  private revision = 0;

  constructor(private readonly ctx: AudioContext, private readonly output: AudioNode, private language: VoiceLanguage = 'zh') {}

  setLanguage(language: VoiceLanguage): void {
    if (this.language === language || this.lifetime.signal.aborted) return;
    this.stop();
    this.nextAllowed.clear();
    this.lastVariant.clear();
    this.language = language;
    if (language !== 'off') this.loadManifest();
  }

  private loadManifest(): Promise<Manifest> {
    return this.manifest ??= readManifest(this.lifetime.signal);
  }

  private pickVariant(lang: Language, clip: VoiceClipId, variants: readonly string[]): string {
    if (variants.length <= 1) return variants[0]!;
    const key = lang + '/' + clip;
    const prev = this.lastVariant.get(key);
    const pool = prev ? variants.filter(v => v !== prev) : variants;
    const chosen = pool[Math.floor(Math.random() * pool.length)] ?? variants[0]!;
    this.lastVariant.set(key, chosen);
    return chosen;
  }

  private buffer(lang: Language, fileId: string): Promise<AudioBuffer | undefined> {
    const key = lang + '/' + fileId;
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
    const installed = manifest.get(lang);
    if (revision !== this.revision || !installed) return false;
    if (clip.startsWith('villager_f_') && !installed.has(clip)) {
      clip = baseClipId(clip.replace('villager_f_', 'villager_')) ?? clip;
    }
    const variants = installed.get(clip);
    if (!variants?.length) return false;
    const rank = priority(clip);
    const group = throttleGroup(clip, rank);
    if (performance.now() < (this.nextAllowed.get(group) ?? 0) || (this.active && rank <= this.active.priority)) return false;
    this.release();
    const request: Utterance = { priority: rank };
    this.active = request;
    const fileId = this.pickVariant(lang, clip, variants);
    const buffer = await this.buffer(lang, fileId);
    if (this.active !== request) return false;
    if (!buffer) { this.active = undefined; return false; }
    try {
      const source = this.ctx.createBufferSource();
      request.source = source;
      source.buffer = buffer;
      source.connect(this.output);
      const interval = cooldownFor(clip, rank);
      const durationMs = Number.isFinite(buffer.duration) && buffer.duration > 0 ? buffer.duration * 1000 : 0;
      source.onended = () => {
        source.disconnect();
        if (this.active === request) this.active = undefined;
        if (interval) this.nextAllowed.set(group, performance.now() + interval);
      };
      source.start();
      // Reserve silence until playback completes plus the post-speech cooldown.
      if (interval) this.nextAllowed.set(group, performance.now() + durationMs + interval);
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
