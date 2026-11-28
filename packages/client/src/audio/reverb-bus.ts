import { hallImpulse, toAudioBuffer, type StereoPcm } from './soundscape-pcm.js';

export type VoiceLanguage = 'zh' | 'en' | 'ja' | 'off';

export interface AudioPreferences {
  musicVolume: number;
  sfxVolume: number;
  voiceVolume: number;
  voiceLanguage: VoiceLanguage;
  musicEnabled: boolean;
  muted: boolean;
}

const storageKey = 'empire.audio';
const defaults: AudioPreferences = {
  musicVolume: 0.45, sfxVolume: 0.75, voiceVolume: 0.85, voiceLanguage: 'zh', musicEnabled: true, muted: false,
};

export function isVoiceLanguage(value: unknown): value is VoiceLanguage {
  return value === 'zh' || value === 'en' || value === 'ja' || value === 'off';
}

export function volume(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.min(1, value)) : fallback;
}

export function readAudioPreferences(): AudioPreferences {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) ?? 'null') as Partial<AudioPreferences> | null;
    return {
      musicVolume: volume(saved?.musicVolume, defaults.musicVolume),
      sfxVolume: volume(saved?.sfxVolume, defaults.sfxVolume),
      voiceVolume: volume(saved?.voiceVolume, defaults.voiceVolume),
      voiceLanguage: isVoiceLanguage(saved?.voiceLanguage) ? saved.voiceLanguage : defaults.voiceLanguage,
      musicEnabled: typeof saved?.musicEnabled === 'boolean' ? saved.musicEnabled : defaults.musicEnabled,
      muted: typeof saved?.muted === 'boolean' ? saved.muted : defaults.muted,
    };
  } catch {
    return { ...defaults };
  }
}

export function writeAudioPreferences(settings: AudioPreferences): void {
  try { localStorage.setItem(storageKey, JSON.stringify(settings)); }
  catch { /* When storage is unavailable the live mix still follows the controls. */ }
}

/** Setting buffer builds Chromium's native convolution kernels synchronously, even for parked audio. */
export function prepareHall(ctx: BaseAudioContext, pcm?: StereoPcm): readonly [ConvolverNode, ConvolverNode] {
  const impulse = toAudioBuffer(ctx, pcm ?? hallImpulse(ctx.sampleRate));
  const sfx = ctx.createConvolver(), music = ctx.createConvolver();
  sfx.buffer = impulse;
  music.buffer = impulse;
  return [sfx, music];
}

export class ReverbBus {
  readonly sfxInput: GainNode;
  readonly musicInput: GainNode;
  readonly voiceInput: GainNode;
  private readonly sfxGain: GainNode;
  private readonly musicGain: GainNode;
  private readonly master: GainNode;
  private readonly nodes: AudioNode[] = [];

  constructor(private readonly ctx: BaseAudioContext, settings: AudioPreferences, hall: ReturnType<typeof prepareHall>) {
    this.master = ctx.createGain();
    const limiter = ctx.createDynamicsCompressor();
    limiter.threshold.value = -8;
    limiter.knee.value = 6;
    limiter.ratio.value = 14;
    limiter.attack.value = 0.002;
    limiter.release.value = 0.16;
    // Dry voices and both hall returns meet before the compressor. The last
    // soft knee catches transients during its attack and leaves 1.4 dB headroom.
    const ceiling = ctx.createWaveShaper();
    const curve = new Float32Array(1025);
    for (let i = 0; i < curve.length; i++) {
      const x = 2 * i / (curve.length - 1) - 1;
      const excess = Math.max(0, Math.abs(x) - .7);
      curve[i] = x - Math.sign(x) * excess * excess / .6;
    }
    ceiling.curve = curve;
    this.master.connect(limiter).connect(ceiling).connect(ctx.destination);
    this.nodes.push(this.master, limiter, ceiling);

    this.sfxGain = ctx.createGain();
    this.musicGain = ctx.createGain();
    this.sfxInput = this.channel(this.sfxGain, hall[0], 0.19);
    this.musicInput = this.channel(this.musicGain, hall[1], 0.27);
    // Keep spoken consonants clear above the score and battlefield reflections.
    this.voiceInput = ctx.createGain();
    this.voiceInput.connect(this.master);
    this.nodes.push(this.voiceInput);
    this.voiceInput.gain.value = settings.voiceLanguage === 'off' ? 0 : settings.voiceVolume;
    this.master.gain.value = settings.muted ? 0 : 0.82;
    this.sfxGain.gain.value = settings.sfxVolume;
    this.musicGain.gain.value = settings.musicEnabled ? settings.musicVolume : 0;
  }

  private channel(level: GainNode, hall: ConvolverNode, wetLevel: number): GainNode {
    const input = this.ctx.createGain();
    const wet = this.ctx.createGain();
    wet.gain.value = wetLevel;
    input.connect(hall).connect(wet).connect(level);
    input.connect(level);
    level.connect(this.master);
    this.nodes.push(input, hall, wet, level);
    return input;
  }

  apply(settings: AudioPreferences, foreground = true): void {
    const now = this.ctx.currentTime;
    this.master.gain.setTargetAtTime(foreground && !settings.muted ? 0.82 : 0, now, 0.012);
    this.sfxGain.gain.setTargetAtTime(settings.sfxVolume, now, 0.02);
    this.musicGain.gain.setTargetAtTime(settings.musicEnabled ? settings.musicVolume : 0, now, 0.045);
    this.voiceInput.gain.setTargetAtTime(settings.voiceLanguage === 'off' ? 0 : settings.voiceVolume, now, 0.012);
  }

  dispose(): void {
    for (const node of this.nodes) node.disconnect();
    this.nodes.length = 0;
  }
}
