import { pitch, type Motif, type scoreBar } from './civ-motifs.js';
import type { ScoreVoices } from './score-voices.js';

// The signature stays audible in the dark age, before the larger ensemble joins.
export function playSignature(voices: ScoreVoices, out: AudioNode, motif: Motif,
                              part: ReturnType<typeof scoreBar>, slot: number, t: number, step: number): void {
  if (!part.notes.length) return;
  const level = part.interlude ? .68 : 1;
  const root = pitch(motif, part.root);
  for (const [onset, degree, length] of part.notes) {
    if (Math.floor(onset) !== slot) continue;
    const at = t + (onset - slot) * step;
    const midi = pitch(motif, degree);
    const duration = length * step;
    switch (motif.lead) {
      case 'herald':
        voices.horn(out, at, midi, duration, .132 * level, -.14, true);
        break;
      case 'bassHorn':
        voices.horn(out, at, midi - 12, duration, .163 * level, -.19);
        break;
      case 'bamboo':
        if (length < 2) voices.pluck(out, at, midi, duration + .28, .31 * level, -.22, 'zither');
        else voices.flute(out, at, midi, duration, .155 * level, .18, true);
        break;
      case 'fiddle':
        voices.bow(out, at, midi, duration, .155 * level, -.18, true);
        break;
      case 'oud':
        voices.pluck(out, at, midi, duration + .15, .35 * level, -.16, 'oud');
        break;
      case 'lur':
        voices.horn(out, at, midi - 12, duration, .155 * level, .16, true);
        break;
      case 'choir':
        voices.chant(out, at, midi, duration, .142 * level, .15);
        break;
      case 'marimba':
        voices.pluck(out, at, midi, duration + .12, .205 * level, -.22, 'marimba');
        if (length >= 2) voices.flute(out, at + .035, midi, duration, .098 * level, .28);
        break;
    }
  }
  if (part.interlude) return;

  switch (motif.lead) {
    case 'herald':
      // An ascending broken chord clears the downbeat for the horn.
      if (slot === 0 || slot === 2 || slot === 4) {
        const chordTone = slot === 0 ? part.root - 7 : slot === 2 ? part.root - 3 : part.root + 2;
        voices.pluck(out, t + .027, pitch(motif, chordTone), 2.7 * step, .18, -.37, 'harp');
      }
      break;
    case 'bassHorn':
      if (slot === 0 || slot === 3 || slot === 6) {
        voices.drum(out, t, 'bronze', slot === 0, slot === 0 ? .084 : .053, -.26);
        voices.bell(out, t + .014, root + (slot === 3 ? 7 : 0), slot === 0 ? .068 : .045);
      }
      break;
    case 'bamboo':
      if (slot === 4 && part.measure % 2 === 0) {
        voices.pluck(out, t, root - 5, step * 3.1, .13, -.28, 'zither');
      }
      break;
    case 'fiddle':
      // Each hoof pair divides two beats long–short. The lighter foot falls on a triplet.
      if (slot % 4 === 0) voices.drum(out, t, 'hooves', true, .105, -.27);
      if (slot % 4 === 1) voices.drum(out, t + step / 3, 'hooves', false, .080, .15);
      if (slot === 6) voices.pluck(out, t, root - 12, step * 1.4, .14, -.2, 'lute');
      break;
    case 'oud':
      if (slot === 0 || slot === 3 || slot === 5 || (slot === 7 && part.measure % 2 === 0)) {
        voices.drum(out, t + .012, 'frame', slot === 0 || slot === 5, slot === 0 ? .12 : .074, .21);
      }
      break;
    case 'lur':
      if (slot === 0) {
        voices.bow(out, t, motif.root - 12, step * 6.5, .071, -.34);
        voices.bow(out, t + .045, motif.root - 5, step * 6.3, .050, .31);
      }
      break;
    case 'choir':
      if (slot === 0) {
        voices.chant(out, t + .024, motif.root - 12, step * 6.9, .081, -.33);
        if (part.measure % 4 === 0) voices.bell(out, t + .035, root + 7, .045);
      }
      if (slot === 4 && part.measure % 2 === 1) {
        voices.pluck(out, t, pitch(motif, part.root + 4), step * 3, .14, -.23, 'harp');
      }
      break;
    case 'marimba':
      if (slot === 0 || slot === 3 || slot === 6) {
        voices.pluck(out, t + .018, pitch(motif, part.root + (slot === 3 ? -3 : -7)), step * 1.4,
          .135, .32, 'marimba');
        voices.drum(out, t, 'clay', slot === 0, slot === 0 ? .095 : .063, -.25);
      }
      break;
  }
}
