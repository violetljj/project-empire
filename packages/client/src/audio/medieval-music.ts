import type { AgeId, ArchStyleId } from '@empire/contracts';
import { MOTIFS, pitch, scoreBar, type Motif } from './civ-motifs.js';
import { hold, ScoreVoices } from './score-voices.js';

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
  private readonly fade: GainNode;
  private readonly duck: GainNode;
  private readonly voices: ScoreVoices;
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
  private readonly nextStinger = new Map<Stinger, number>();

  constructor(private readonly ctx: AudioContext, musicOut: AudioNode, private readonly stingerOut: AudioNode) {
    this.peace = ctx.createGain();
    this.skirmish = ctx.createGain();
    this.siege = ctx.createGain();
    this.duck = ctx.createGain();
    this.fade = ctx.createGain();
    this.skirmish.gain.value = this.siege.gain.value = this.fade.gain.value = 0;
    this.peace.connect(this.duck);
    this.skirmish.connect(this.duck);
    this.siege.connect(this.duck);
    this.duck.connect(this.fade).connect(musicOut);
    this.voices = new ScoreVoices(ctx, stingerOut);
  }

  setMusicalContext(archStyle: ArchStyleId, age: AgeId): void {
    this.nextMotif = MOTIFS[archStyle];
    this.nextAge = age;
    if (this.timer === undefined) {
      this.motif = this.nextMotif;
      this.age = age;
    }
  }

  setCombatIntensity(level: number): void {
    this.level = Math.max(0, Math.min(1, level));
  }

  start(): void {
    if (this.timer !== undefined || this.ctx.state !== 'running') return;
    this.next = this.ctx.currentTime + .045;
    this.fade.gain.setTargetAtTime(1, this.ctx.currentTime, .32);
    this.schedule();
    this.timer = window.setInterval(() => this.schedule(), 80);
  }

  stop(): void {
    if (this.timer === undefined) return;
    window.clearInterval(this.timer);
    this.timer = undefined;
    const now = this.ctx.currentTime;
    this.fade.gain.setTargetAtTime(0, now, .016);
    this.voices.release(now, .075);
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

  private schedule(): void {
    const now = this.ctx.currentTime;
    if (this.ctx.state !== 'running') return;
    let step = 30 / this.motif.bpm;
    if (this.next < now) {
      const skipped = Math.ceil((now - this.next) / step);
      this.eighth += skipped;
      this.next += skipped * step;
    }
    while (this.next < now + .22) {
      const slot = this.eighth % notesPerBar;
      if (slot === 0 && (this.nextAge !== this.age || this.nextMotif !== this.motif)) {
        // Let the outgoing harmony and room decay across the incoming downbeat.
        if (this.nextMotif !== this.motif) this.voices.release(this.next, .38);
        this.motif = this.nextMotif;
        this.age = this.nextAge;
        step = 30 / this.motif.bpm;
      }
      this.mixCombat(this.next, step);
      const bar = Math.floor(this.eighth / notesPerBar);
      this.playStep(bar, slot, this.next, step);
      this.next += step;
      this.eighth++;
    }
  }

  private mixCombat(t: number, step: number): void {
    const skirmish = this.level >= .15 ? .43 + .45 * this.level : 0;
    const siege = this.level > .55 ? .42 + .58 * ((this.level - .55) / .45) : 0;
    const ease = (current: number, target: number) => current +
      (target - current) * (1 - Math.exp(-step / (target > current ? .78 : 2.25)));
    this.skirmishMix = ease(this.skirmishMix, skirmish);
    this.siegeMix = ease(this.siegeMix, siege);
    this.skirmish.gain.setTargetAtTime(this.skirmishMix, t, .17);
    this.siege.gain.setTargetAtTime(this.siegeMix, t, .22);
    this.peace.gain.setTargetAtTime(1 - .34 * this.skirmishMix - .21 * this.siegeMix, t, .28);
  }

  private playStep(bar: number, slot: number, t: number, step: number): void {
    const part = scoreBar(bar);
    const m = this.motif;
    const layer = ageLayer[this.age];
    const bass = pitch(m, part.root - 7);
    if (this.skirmishMix > .012) this.battleStep(bar, slot, t, step, bass);
    // The fourth and eighth bars rest for two beats; the end of C rests for four.
    const cadence = part.measure % 4 === 3;
    if ((part.interlude && part.measure === 3) || (cadence && slot >= 4)) return;
    const answer = part.cycle % 2 === 1;
    const note = part.notes.find(n => n[0] === slot);
    if (note) {
      const [, degree, length] = note;
      // Across returns, the last answer resolves to a different chord tone;
      // keep the initial call and the final tonic recognisable.
      const turn = part.cycle % 3;
      const cadenceDegree = cadence && slot === 0 && part.measure === 3
        ? [degree, part.root + 2, part.root + 4][turn]! : degree;
      const harmonic = part.interlude && turn === 2 && part.measure === 2;
      const midi = pitch(m, cadenceDegree) + (harmonic ? 12 : 0);
      this.voices.pluck(this.peace, t, midi, length * step + .19, part.interlude ? .20 : .32, -.17, m.plucked);
      // A paired string, a short approach note and a bell answer give three
      // picking traditions different articulations, even during a dark-age solo.
      if (m.plucked === 'zither' && slot === 0 && part.measure % 2 === 0) {
        this.voices.pluck(this.peace, t + .043, midi + 12, step * 1.8, .085, .12, 'zither');
      } else if (m.plucked === 'oud' && part.development && slot === 3) {
        this.voices.pluck(this.peace, t + step * .55, pitch(m, degree - 1), step * .40, .14, -.23, 'oud');
      } else if (m.pulse === 'bronze' && part.interlude && slot === 0) {
        this.voices.bell(this.peace, t + .03, midi + 12, .074);
      }
    }
    if (!part.interlude && (slot === 0 || (slot === (answer ? 5 : 4) && !cadence))) {
      const degree = part.root - 7 + (slot === 0 ? 0 : 4);
      this.voices.pluck(this.peace, t + .022, pitch(m, degree), step * 3.05, .205, -.37, m.plucked);
    }
    if (layer === 0) return;
    if (slot === 0) this.sustain(m, bass, part.root, t, step * (cadence ? 3.45 : 7.55), layer, part.interlude);
    // Leave the first phrase un-doubled. A later woodwind enters in the gaps.
    const counter = part.measure % 2 === 0 ? 6 : 2;
    if (!part.interlude && slot === counter && (!note || part.development)) {
      const degree = part.root + (answer ? 4 : 2);
      this.voices.flute(this.peace, t + .037, pitch(m, degree) + 12, step * (cadence ? 1.25 : 2.25),
        m.pulse === 'clay' ? .105 : .078, .34, m.plucked === 'zither');
    }
    if (!part.interlude && !cadence) this.danceAccent(slot, bar, t);
    if (layer >= 2 && slot === 0 && part.measure % (layer === 3 ? 2 : 4) === 0 && !part.interlude) {
      this.voices.horn(this.peace, t + .09, pitch(m, part.root + 2) - 12, step * 4.25, .060, .46, m.pulse === 'hide');
      if (layer === 3) this.voices.horn(this.peace, t + step, pitch(m, part.root + 4) - 12, step * 3, .049, -.48);
    }
  }

  private sustain(m: Motif, bass: number, root: number, t: number, length: number, layer: number, interlude: boolean): void {
    const level = interlude ? .046 : .078;
    const third = pitch(m, root + 2);
    if (m.pulse === 'bronze') {
      this.voices.chant(this.peace, t + .035, bass, length, level, -.27);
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

  private danceAccent(slot: number, bar: number, t: number): void {
    const kind = this.motif.pulse;
    const hoof = kind === 'hooves' && (slot === 3 || slot === 6);
    const frame = kind === 'frame' && bar % 2 === 1 && (slot === 3 || slot === 7);
    const clay = kind === 'clay' && (slot === 0 || slot === 5);
    if (hoof || frame || clay) this.voices.drum(this.peace, t + .018, kind, slot === 0, .086, .21);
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
