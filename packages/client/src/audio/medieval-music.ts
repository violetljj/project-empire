import type { AgeId, ArchStyleId } from '@empire/contracts';
import { MOTIFS, pitch, resolveMotif, scoreBar, type Motif } from './civ-motifs.js';
import { playSignature } from './civ-performance.js';
import { hold, ScoreVoices } from './score-voices.js';
import { OST_CROSSFADE_SECONDS, StreamedOst } from './streamed-ost.js';

type Stinger = 'age' | 'victory' | 'defeat';
// Onset in seconds, tune and answering horn in modal degrees, held length.
const fanfares = {
  age:     [[0, -3, -7, .38], [.40, 0, -5, .4], [.85, 4, 0, 1.13]],
  victory: [[0, 0, -7, .35], [.38, 2, -3, .35], [.76, 4, 0, .55], [1.36, 7, 2, 1.50]],
  defeat:  [[0, 0, -7, .76], [.83, -1, -8, .7], [1.61, -3, -7, 1.58]],
} as const;
const ageLayer: Record<AgeId, number> = { dark: 0, feudal: 1, castle: 2, imperial: 3 };
const notesPerBar = 8;

export class MedievalMusic {
  private readonly peace: GainNode;
  private readonly skirmish: GainNode;
  private readonly siege: GainNode;
  private readonly climax: GainNode;
  private readonly fade: GainNode;
  private readonly duck: GainNode;
  private readonly score: GainNode;
  private readonly ost: StreamedOst;
  private readonly voices: ScoreVoices;
  private running = false;
  private timer?: number;
  private next = 0;
  private eighth = 0;
  private motif = MOTIFS.west_europe;
  private age: AgeId = 'dark';
  private nextMotif = this.motif;
  private nextAge: AgeId = this.age;
  private level = 0;
  private skirmishMix = 0;
  private siegeMix = 0;
  private countdown = 0;
  private climaxMix = 0;
  private readonly nextStinger = new Map<Stinger, number>();

  constructor(private readonly ctx: AudioContext, musicOut: AudioNode, private readonly stingerOut: AudioNode,
    opening?: StreamedOst) {
    this.peace = ctx.createGain();
    this.skirmish = ctx.createGain();
    this.siege = ctx.createGain();
    this.climax = ctx.createGain();
    this.duck = ctx.createGain();
    this.fade = ctx.createGain();
    this.score = ctx.createGain();
    this.skirmish.gain.value = this.siege.gain.value = this.climax.gain.value = this.fade.gain.value = 0;
    this.peace.connect(this.score);
    this.skirmish.connect(this.score);
    this.siege.connect(this.score);
    const warmth = ctx.createBiquadFilter();
    warmth.type = 'lowpass';
    warmth.frequency.value = 2300;
    warmth.Q.value = .65;
    this.climax.connect(warmth).connect(this.score);
    this.score.connect(this.duck);
    this.duck.connect(this.fade).connect(musicOut);
    this.voices = new ScoreVoices(ctx, stingerOut);
    this.ost = opening ?? new StreamedOst(ctx);
    this.ost.connect(this.duck, playing => {
      if (!this.running) return;
      if (!playing) { this.startScore(); return; }
      if (this.timer === undefined) {
        const now = ctx.currentTime;
        hold(this.score.gain, now);
        this.score.gain.setValueAtTime(0, now);
        return;
      }
      // Queue the final phrase once so short plucked notes carry across the full fade.
      this.schedule(OST_CROSSFADE_SECONDS);
      const now = ctx.currentTime;
      hold(this.score.gain, now);
      this.score.gain.linearRampToValueAtTime(0, now + OST_CROSSFADE_SECONDS);
      this.stopScore();
      this.voices.release(now + OST_CROSSFADE_SECONDS, .016);
    });
  }

  setHomeMode(home: boolean): void { this.ost.setHomeMode(home); }

  setMusicalContext(archStyle: ArchStyleId, age: AgeId, civId?: string): void {
    this.nextMotif = resolveMotif(civId, archStyle);
    this.nextAge = age;
    if (this.timer === undefined) {
      if (this.motif !== this.nextMotif) this.eighth = 0;
      this.motif = this.nextMotif;
      this.age = age;
    }
    this.ost.setAge(age);
    this.ost.setCiv(civId);
  }

  setCombatIntensity(level: number): void {
    this.level = Math.max(0, Math.min(1, level));
    this.ost.setCombatIntensity(this.level);
  }

  setCountdownTension(level: number): void {
    this.countdown = Math.max(0, Math.min(1, level));
    this.ost.setCountdownTension(this.countdown);
  }

  start(): void {
    if (this.running || this.ctx.state !== 'running') return;
    this.running = true;
    this.fade.gain.setTargetAtTime(1, this.ctx.currentTime, .32);
    // Let StreamedOst take priority cleanly without clashing with procedural synth on startup.
    this.ost.start();
  }

  stop(): void {
    if (!this.running) return;
    this.running = false;
    this.ost.stop();
    const now = this.ctx.currentTime;
    this.fade.gain.setTargetAtTime(0, now, .016);
    this.climaxMix = 0;
    this.climax.gain.cancelScheduledValues(now);
    this.climax.gain.setTargetAtTime(0, now, .035);
    this.stopScore();
    this.voices.release(now, .075);
  }

  dispose(): void {
    this.stop();
    this.ost.dispose();
  }

  private startScore(): void {
    if (this.timer !== undefined) return;
    const now = this.ctx.currentTime;
    // A stream can fail before the outgoing score has finished its last phrase.
    this.voices.release(now, .04);
    for (const layer of [this.peace, this.skirmish, this.siege, this.climax]) hold(layer.gain, now);
    hold(this.score.gain, now);
    this.score.gain.linearRampToValueAtTime(1, now + .12);
    this.next = now + .045;
    this.schedule();
    this.timer = window.setInterval(() => this.schedule(), 80);
  }

  private stopScore(): void {
    window.clearInterval(this.timer);
    this.timer = undefined;
    this.eighth = Math.ceil(this.eighth / notesPerBar) * notesPerBar;
  }

  playStinger(kind: Stinger): void {
    if (this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + .012;
    if (t < (this.nextStinger.get(kind) ?? 0)) return;
    const phrase = fanfares[kind];
    const last = phrase[phrase.length - 1]!;
    const end = t + last[0] + last[3];
    this.nextStinger.set(kind, end);
    hold(this.duck.gain, t);
    this.duck.gain.setTargetAtTime(.34, t, .055);
    this.duck.gain.setTargetAtTime(1, end - .12, .40);
    for (const [offset, melody, harmony, duration] of phrase) {
      this.voices.horn(this.stingerOut, t + offset, pitch(this.nextMotif, melody), duration, .13, .22, true);
      this.voices.horn(this.stingerOut, t + offset + .017, pitch(this.nextMotif, harmony), duration, .085, -.3);
    }
    this.voices.bow(this.stingerOut, t, this.nextMotif.root - 24, end - t, .10, -.17);
  }

  private schedule(lookahead = .22): void {
    const now = this.ctx.currentTime;
    if (this.ctx.state !== 'running') return;
    let step = this.stepDuration();
    if (this.next < now) {
      const skipped = Math.ceil((now - this.next) / step);
      this.eighth += skipped;
      this.next += skipped * step;
    }
    while (this.next < now + lookahead) {
      if (this.eighth % 2 === 0 && this.nextMotif !== this.motif) {
        // Release the previous ensemble on the beat. A new civ enters with its opening call.
        this.voices.release(this.next, .30);
        this.motif = this.nextMotif;
        this.eighth = 0;
      }
      const slot = this.eighth % notesPerBar;
      if (slot === 0) this.age = this.nextAge;
      this.mixLayers(this.next, step);
      step = this.stepDuration();
      const bar = Math.floor(this.eighth / notesPerBar);
      this.playStep(bar, slot, this.next, step);
      this.next += step;
      this.eighth++;
    }
  }

  private stepDuration(): number {
    return 30 / (this.motif.bpm * (1 + this.climaxMix * (.08 + .04 * this.skirmishMix)));
  }

  private mixLayers(t: number, step: number): void {
    const skirmish = this.level >= .15 ? .43 + .45 * this.level : 0;
    const siege = this.level > .55 ? .42 + .58 * ((this.level - .55) / .45) : 0;
    const ease = (current: number, target: number) => current +
      (target - current) * (1 - Math.exp(-step / (target > current ? .78 : 2.25)));
    this.skirmishMix = ease(this.skirmishMix, skirmish);
    this.siegeMix = ease(this.siegeMix, siege);
    this.climaxMix = ease(this.climaxMix, this.countdown);
    this.skirmish.gain.setTargetAtTime(this.skirmishMix, t, .17);
    this.siege.gain.setTargetAtTime(this.siegeMix, t, .22);
    this.climax.gain.setTargetAtTime(this.climaxMix * (.74 + .26 * this.skirmishMix), t, .18);
    this.peace.gain.setTargetAtTime(1 - .34 * this.skirmishMix - .21 * this.siegeMix - .11 * this.climaxMix, t, .28);
  }

  private playStep(bar: number, slot: number, t: number, step: number): void {
    const m = this.motif;
    const part = scoreBar(bar, m);
    const layer = ageLayer[this.age];
    const bass = pitch(m, part.root - 7);
    if (this.skirmishMix > .012) this.battleStep(bar, slot, t, step, bass);
    if (this.climaxMix > .015) this.countdownStep(bar, slot, t, step, part.root);
    playSignature(this.voices, this.peace, m, part, slot, t, step);
    // Leave space in the accompaniment for the end of each phrase.
    const phrase = part.interlude ? m.interlude : part.development ? m.development : m.theme;
    const cadence = part.measure === phrase.length - 1;
    if (layer === 0 || (part.interlude && !part.notes.length) || (cadence && slot >= 4)) return;
    const answer = part.cycle % 2 === 1;
    if (!part.interlude && (slot === 0 || (slot === (answer ? 5 : 4) && !cadence))) {
      const degree = part.root - 7 + (slot === 0 ? 0 : 4);
      this.voices.pluck(this.peace, t + .022, pitch(m, degree), step * 3.05, .13, -.37, m.plucked);
    }
    if (slot === 0) this.sustain(m, bass, part.root, t, step * (cadence ? 3.45 : 7.55), layer, part.interlude);
    // Leave the first phrase un-doubled. A later woodwind enters in the gaps.
    const counter = part.measure % 2 === 0 ? 6 : 2;
    if (!part.interlude && slot === counter && !part.notes.some(n => Math.floor(n[0]) === slot)) {
      const degree = part.root + (answer ? 4 : 2);
      this.voices.flute(this.peace, t + .037, pitch(m, degree) + 12, step * (cadence ? 1.25 : 2.25),
        m.pulse === 'clay' ? .105 : .078, .34, m.plucked === 'zither');
    }
    if (layer >= 2 && slot === 0 && part.measure % (layer === 3 ? 2 : 4) === 0 && !part.interlude) {
      this.voices.horn(this.peace, t + .09, pitch(m, part.root + 2) - 12, step * 4.25, .060, .46, m.pulse === 'hide');
      if (layer === 3) this.voices.horn(this.peace, t + step, pitch(m, part.root + 4) - 12, step * 3, .049, -.48);
    }
  }

  private sustain(m: Motif, bass: number, root: number, t: number, length: number, layer: number, interlude: boolean): void {
    const level = interlude ? .046 : .078;
    const third = pitch(m, root + 2);
    if (m.lead === 'choir') {
      this.voices.chant(this.peace, t + .08, third, length, level * .78, .25);
    } else {
      this.voices.bow(this.peace, t + .03, bass + 7, length, level, -.31, m.pulse === 'hooves');
    }
    if (m.pulse === 'hooves' || m.pulse === 'hide' || layer === 3) {
      this.voices.bow(this.peace, t, m.root - 24, length, level * .8, .08, m.pulse === 'hooves');
    }
    if (layer >= 2) this.voices.bow(this.peace, t + .06, bass - 12, length, level * 1.05, -.13);
    if (layer === 3) this.voices.bow(this.peace, t + .15, third, length * .88, level * .76, .58);
  }

  private countdownStep(bar: number, slot: number, t: number, step: number, root: number): void {
    const m = this.motif;
    const urgent = this.climaxMix > .62;
    const bass = pitch(m, root - 7);
    if (slot % 2 === 0 || urgent) {
      this.voices.bow(this.climax, t + .012, slot === 6 ? bass + 7 : bass,
        step * (urgent ? .51 : .70), slot % 2 === 0 ? .12 : .073, -.22);
    }
    if (slot === 0 || slot === 4 || (urgent && (slot === 3 || slot === 7))) {
      this.voices.drum(this.climax, t, 'hide', slot % 4 === 0, slot % 4 === 0 ? .16 : .095, .16);
    }
    if (urgent && this.skirmishMix > .45 && slot === 7) {
      this.voices.drum(this.climax, t + step * .55, m.pulse, false, .085, -.24);
    }
    // A rising call from the left, answered across the field at the next half-bar.
    if (this.climaxMix > .32 && (bar % 2 === 0 || urgent && this.skirmishMix > .45)) {
      if (slot === 0) this.voices.horn(this.climax, t + .025, bass, step * 2.5, .10, -.45);
      if (slot === 4) this.voices.horn(this.climax, t + .045, pitch(m, root + 4),
        step * 2.4, .085, .43, urgent);
    }
  }

  private battleStep(bar: number, slot: number, t: number, step: number, bass: number): void {
    const kind = this.motif.pulse;
    if (slot === 0 || slot === 4 || (slot === 6 && bar % 2 === 1)) {
      this.voices.drum(this.skirmish, t, kind, slot !== 6, slot === 0 ? .27 : .18, -.16);
    }
    if (slot % 2 === 0 || (kind === 'hooves' && slot === 3)) {
      this.voices.bow(this.skirmish, t + .016, bass + (slot === 6 ? 7 : 0), step * .51, .12, .18);
    }
    if (this.siegeMix < .012) return;
    if (slot === 0 || slot === 3 || slot === 6) this.voices.drum(this.siege, t + .009, 'hide', true, .29, .28);
    if (slot === 0 && bar % 2 === 0) {
      this.voices.horn(this.siege, t + .024, bass + 12, step * 3.2, .13, -.39, true);
      this.voices.horn(this.siege, t + .048, bass + 7, step * 3.6, .095, .42, true);
    }
    if (slot === 7 && bar % 4 === 3) this.voices.bell(this.siege, t, this.motif.root + 12, .11);
  }
}
