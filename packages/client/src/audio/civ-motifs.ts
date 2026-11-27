import type { ArchStyleId } from '@empire/contracts';

export type Plucked = 'lute' | 'zither' | 'oud' | 'harp' | 'marimba';
export type PulseColor = 'tabor' | 'taiko' | 'frame' | 'hooves' | 'hide' | 'bronze' | 'clay';

export interface Motif {
  root: number; // MIDI tonic in the middle register
  steps: readonly number[];
  bpm: number;
  plucked: Plucked;
  pulse: PulseColor;
}

const dorian: Motif = { root: 62, steps: [0, 2, 3, 5, 7, 9, 10], bpm: 76, plucked: 'lute', pulse: 'tabor' };
export const MOTIFS: Record<ArchStyleId, Motif> = {
  west_europe: dorian,
  generic: dorian,
  east_asia:     { root: 62, steps: [0, 2, 4, 7, 9],       bpm: 72, plucked: 'zither', pulse: 'taiko' },
  desert_oasis:  { root: 62, steps: [0, 1, 4, 5, 7, 8, 10], bpm: 80, plucked: 'oud', pulse: 'frame' },
  steppe_nomad:  { root: 62, steps: [0, 3, 5, 7, 10],      bpm: 82, plucked: 'lute', pulse: 'hooves' },
  nordic_viking: { root: 57, steps: [0, 2, 3, 5, 7, 8, 10], bpm: 68, plucked: 'harp', pulse: 'hide' },
  byzantine_med: { root: 62, steps: [0, 1, 3, 5, 7, 8, 10], bpm: 70, plucked: 'harp', pulse: 'bronze' },
  meso_sun:      { root: 62, steps: [0, 2, 5, 7, 10],      bpm: 78, plucked: 'marimba', pulse: 'clay' },
};

// The score uses seven letter-names per octave. A pentatonic arrangement
// ornaments the adjacent scale degree where the fourth or leading tone is absent.
const pentatonicDegrees = [0, 1, 2, 2, 3, 4, 4];
export function pitch(motif: Motif, degree: number): number {
  const octave = Math.floor(degree / 7);
  const letter = degree - octave * 7;
  const index = motif.steps.length === 5 ? pentatonicDegrees[letter]! : letter;
  return motif.root + octave * 12 + motif.steps[index]!;
}

// Scale degrees are relative to the tonic. B sequences the opening rising
// third an octave higher; C answers it downwards and leaves a whole bar open.
type Note = readonly [eighth: number, degree: number, length: number];
interface Section {
  bass: readonly number[];
  tune: readonly (readonly Note[])[];
}
const theme: Section = {
  bass: [0, -3, -1, 0, -2, 3, -3, 0],
  tune: [
    [[0, 0, 2.8], [3, 2, 1], [4, 4, 2.7]],
    [[0, 5, 1.7], [2, 4, 2.6], [6, 2, 1.4]],
    [[0, 1, 2], [3, 2, .8], [4, 3, 2.8]], [[0, 2, 1.6], [2, 0, 2.1]],
    [[0, 2, 1.8], [2, 4, 1.6], [5, 6, 2.2]], [[0, 5, 2.8], [4, 3, 2.2]],
    [[0, 4, 1.7], [2, 1, 2.9], [6, -1, 1.3]], [[0, 0, 3.6]],
  ],
};
const development: Section = {
  bass: [2, 3, -2, -3, 2, -1, -3, 0],
  tune: [
    [[1, 4, 1.6], [3, 6, .9], [4, 7, 2.7]], [[0, 8, 2.8], [4, 5, 1.4], [6, 4, 1.4]],
    [[0, 6, 2.7], [3, 4, .9], [4, 2, 2.8]], [[0, 1, 3.3]],
    [[1, 2, 1.7], [3, 4, .9], [4, 6, 2.6]], [[0, 5, 1.7], [2, 3, 2.2], [5, 1, 1.8]],
    [[0, 4, 2.7], [4, 1, 1.7], [6, -1, 1.4]], [[0, 0, 3.4]],
  ],
};
const interlude: Section = {
  bass: [0, -1, -3, 0],
  tune: [[[0, 4, 2.4], [4, 2, 2.1]], [[2, 1, 3.5]], [[0, -1, 2.6], [4, 0, 2.8]], []],
};

export function scoreBar(bar: number) {
  const index = bar % 20;
  const section = index < 8 ? theme : index < 16 ? development : interlude;
  const measure = index < 8 ? index : index < 16 ? index - 8 : index - 16;
  return {
    root: section.bass[measure]!, notes: section.tune[measure]!, interlude: section === interlude,
    development: section === development, measure, cycle: Math.floor(bar / 20),
  };
}
