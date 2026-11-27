import type { ArchStyleId } from '@empire/contracts';

export type Plucked = 'lute' | 'zither' | 'oud' | 'harp' | 'marimba';
export type PulseColor = 'tabor' | 'taiko' | 'frame' | 'hooves' | 'hide' | 'bronze' | 'clay';

type Lead = 'herald' | 'bassHorn' | 'bamboo' | 'fiddle' | 'oud' | 'lur' | 'choir' | 'marimba';
// Onset and duration are in eighth notes. Fractional onsets are ornaments, pickups and triplets.
type Note = readonly [onset: number, degree: number, duration: number];
function bar(root: number, ...notes: Note[]) {
  return { root, notes };
}
type Phrase = readonly ReturnType<typeof bar>[];

export interface Motif {
  root: number; // MIDI tonic
  steps: readonly number[];
  bpm: number;
  plucked: Plucked;
  pulse: PulseColor;
  lead: Lead;
  theme: Phrase;
  development: Phrase;
  interlude: Phrase;
}

// D Dorian. A rising fifth opens the herald's call. The answering voice climbs to the natural sixth.
const aegis: Motif = {
  root: 62, steps: [0, 2, 3, 5, 7, 9, 10], bpm: 76, plucked: 'harp', pulse: 'tabor', lead: 'herald',
  theme: [
    bar(0, [0, 0, 1.6], [2, 4, 3.5], [6, 5, 1.5]), bar(3, [0, 4, 2.7], [3, 2, .8], [4, 3, 3.3]),
    bar(-3, [0, 1, 1.5], [2, 4, 3], [6, 2, 1.4]), bar(0, [0, 0, 4.5]),
    bar(0, [0, 2, 1.7], [2, 6, 3.4], [6, 7, 1.4]), bar(3, [0, 5, 3], [4, 4, 2.8]),
    bar(-3, [0, 4, 1.7], [2, 1, 2.7], [5, -1, 1.3]), bar(0, [0, 0, 4.7]),
  ],
  development: [
    bar(3, [1, 3, 1.5], [3, 5, .8], [4, 7, 2.8]), bar(0, [0, 6, 1.7], [2, 4, 3.2]),
    bar(-2, [0, 2, 1.8], [2, 5, 1.7], [4, 7, 2.7]), bar(-3, [0, 8, 2.8], [4, 4, 2.7]),
    bar(3, [0, 5, 2.7], [3, 3, .8], [4, 1, 2.7]), bar(0, [0, 2, 1.5], [2, 0, 3.8]),
  ],
  interlude: [bar(0, [0, 4, 3]), bar(3, [2, 2, 2.8]), bar(-3, [0, 1, 2], [3, 0, 3]), bar(0)],
};

// A Aeolian. Short repeated notes land just behind the anvil, then stride down to the tonic.
const ironforge: Motif = {
  root: 57, steps: [0, 2, 3, 5, 7, 8, 10], bpm: 94, plucked: 'lute', pulse: 'bronze', lead: 'bassHorn',
  theme: [
    bar(0, [.5, 0, .8], [2, 0, .7], [3, 2, 1.6], [5.5, 1, 1.1], [7, 0, .65]),
    bar(-2, [1, -2, 1.4], [3, 0, .75], [4.5, 2, 2.1]), bar(-3, [0, 1, 1.6], [3, 1, .8], [4.5, -1, 1.1], [6, -3, 1.5]),
    bar(0, [.5, 0, 2], [3.5, 0, .8], [5, 0, 1.7]),
  ],
  development: [
    bar(2, [0, 2, .75], [1.5, 2, .75], [3, 4, 2.1], [6.5, 3, 1]), bar(-1, [1, 2, 1.4], [3, 0, .75], [4.5, -1, 2]),
    bar(3, [.5, 3, 1], [2, 3, .75], [3.5, 5, 1.7], [6, 4, 1.4]), bar(-3, [0, 1, 1.6], [3, -1, 1.1], [5, -3, 1.8]),
    bar(-2, [1, -2, 1.5], [3, 0, .8], [4.5, 1, 2]), bar(0, [.5, 0, 2.2], [4, -7, 2.2]),
  ],
  interlude: [bar(0, [1, 0, 1.5], [4.5, 2, 1]), bar(-3, [3, 1, 1.2]), bar(0, [0, 0, 2.5]), bar(0)],
};

// Gu-zheng sweeps hand the line to a bamboo flute, leaving a full breath after each long note.
const xuanyao: Motif = {
  root: 62, steps: [0, 2, 4, 7, 9], bpm: 70, plucked: 'zither', pulse: 'taiko', lead: 'bamboo',
  theme: [
    bar(0, [0, 0, .55], [.67, 2, .55], [1.33, 4, .55], [2, 7, 3.8]),
    bar(4, [1, 5, 2.8], [5, 4, 1.65]), bar(1, [0, 1, .7], [1, 2, .7], [2, 5, 3.7]), bar(0, [1, 4, 3.4]),
    bar(5, [0, 5, .55], [.67, 7, .55], [1.33, 8, .55], [2, 9, 3.5]),
    bar(2, [1, 7, 2.6], [5, 5, 1.8]), bar(4, [0, 4, 2.4], [4, 1, 1.7]), bar(0, [0, 0, 4.7]),
  ],
  development: [
    bar(5, [1, 5, 1.6], [3, 7, 3.1]), bar(4, [0, 8, 2.8], [4, 7, .65], [5, 5, 1.8]),
    bar(2, [0, 4, .6], [.75, 5, .55], [1.5, 7, .55], [2.25, 9, 3.45]), bar(1, [1, 8, 3.6]),
    bar(4, [0, 7, 1.5], [2, 5, 1.6], [5, 4, 1.6]), bar(0, [1, 2, 1.8], [4, 0, 2.7]),
  ],
  interlude: [bar(5, [2, 5, 3]), bar(4, [1, 4, 1.7], [4, 1, 2.1]), bar(0, [0, 0, 4]), bar(0)],
};

// The fiddle crosses its two strings from an open fifth up to an octave and back down in a single bow.
const steppe: Motif = {
  root: 60, steps: [0, 3, 5, 7, 10], bpm: 86, plucked: 'lute', pulse: 'hooves', lead: 'fiddle',
  theme: [
    bar(0, [0, -3, 1.7], [2, 4, 3.2], [5.5, 2, 1.8]), bar(0, [0, 7, 4.1], [5, 5, 2]),
    bar(-3, [0, 4, 2.7], [3, 1, 1.5], [5, -3, 2.2]), bar(0, [0, 0, 4.5]),
    bar(0, [0, -3, 1.7], [2, 4, 2.6], [5, 7, 2.1]), bar(-2, [0, 5, 3.6], [4.67, 4, 2.4]),
    bar(-3, [0, 2, 2.6], [3, 1, 1.1], [5, -3, 2]), bar(0, [0, 0, 4.8]),
  ],
  development: [
    bar(0, [0, 7, 2.4], [3, 4, 1.7], [5, 0, 2.1]), bar(-2, [0, 5, 3.5], [4.67, 2, 2.5]),
    bar(-3, [0, 4, 2.6], [3, 1, 1.6], [5, -3, 2.4]), bar(0, [0, 0, 4.8]),
  ],
  interlude: [bar(0, [0, -3, 3.6]), bar(-3, [2, 4, 2.4]), bar(0, [0, 0, 4]), bar(0)],
};

// The opening Hijaz turn moves E–F–G♯ on one oud string, then folds back through F.
const crescent: Motif = {
  root: 64, steps: [0, 1, 4, 5, 7, 8, 10], bpm: 82, plucked: 'oud', pulse: 'frame', lead: 'oud',
  theme: [
    bar(0, [0, 0, .8], [1, 1, .45], [1.5, 2, .42], [2, 3, 1.7], [4.5, 2, .7], [5.5, 1, 1.5]),
    bar(-1, [0, -1, 1.3], [2, 1, .7], [3, 2, 1.55], [5.5, 0, 1.8]),
    bar(3, [0, 3, .8], [1, 4, .6], [2, 5, 1.6], [4.5, 4, .8], [6, 2, 1.4]),
    bar(0, [0, 1, .65], [.75, 2, .45], [1.25, 1, .6], [2, 0, 3]),
  ],
  development: [
    bar(3, [.5, 3, .65], [1.25, 4, .65], [2, 5, 1.6], [4.5, 4, 1.7]), bar(4, [0, 6, 1.5], [2, 5, .7], [3, 4, 2.6]),
    bar(1, [0, 1, .45], [.5, 2, .45], [1, 3, .7], [2, 4, 1.65], [5, 2, 1.8]),
    bar(0, [0, 3, 1.5], [2, 2, .7], [3, 1, .7], [4, 0, 2.6]),
  ],
  interlude: [bar(-1, [1, 1, 1.4], [4, -1, 2]), bar(0, [0, 2, .65], [1, 1, .7], [2, 0, 2.5]), bar(0)],
};

// The lur sings down a fifth against an open A–E drone. Syllables are separated by whole beats of air.
const frostwolf: Motif = {
  root: 57, steps: [0, 2, 3, 5, 7, 8, 10], bpm: 62, plucked: 'harp', pulse: 'hide', lead: 'lur',
  theme: [
    bar(0, [0, 4, 3.25], [4, 0, 2.6]), bar(0, [1, -1, 1.7], [4, 0, 2.7]),
    bar(-2, [0, 2, 3.4], [5, 0, 2]), bar(-3, [0, -3, 4.2]),
    bar(0, [0, 4, 3.1], [4, 7, 2.6]), bar(-2, [0, 5, 3.2], [5, 2, 1.8]),
    bar(-3, [0, 1, 2.6], [4, -3, 2.7]), bar(0, [0, 0, 4.6]),
  ],
  development: [
    bar(-2, [0, -2, 2.6], [4, 2, 2.6]), bar(3, [0, 3, 3.6], [5, 5, 1.7]),
    bar(-3, [0, 4, 2.5], [4, 1, 2.8]), bar(0, [0, 0, 4.8]),
  ],
  interlude: [bar(0, [0, -3, 3.2]), bar(-3, [2, -1, 2.6]), bar(0, [0, 0, 4.2]), bar(0)],
};

// A Byzantine upper voice circles its reciting tone over the lower voice's sustained ison.
const aurelian: Motif = {
  root: 62, steps: [0, 1, 3, 5, 7, 8, 10], bpm: 68, plucked: 'harp', pulse: 'bronze', lead: 'choir',
  theme: [
    bar(0, [0, 2, 2.6], [3, 3, .8], [4, 2, 1.5], [6, 1, 1.4]), bar(0, [0, 0, 4.9]),
    bar(3, [0, 3, 1.6], [2, 4, 2.5], [5, 3, .8], [6, 2, 1.6]), bar(0, [0, 1, 1.6], [2, 0, 3.5]),
  ],
  development: [
    bar(3, [0, 4, 2.6], [3, 5, .8], [4, 4, 2.6]), bar(-1, [0, 3, 1.6], [2, 2, 1.6], [4, 1, 2.7]),
    bar(-2, [1, 2, 1.6], [3, 3, .8], [4, 5, 2.6]), bar(-3, [0, 4, 2.6], [3, 2, 1.7], [5, 1, 1.8]),
    bar(0, [0, 2, 2.6], [3, 1, .8], [4, 0, 2.8]), bar(0, [0, 0, 4.8]),
  ],
  interlude: [bar(0, [0, 2, 3.2]), bar(-1, [2, 1, 2.4]), bar(0, [0, 0, 4.3]), bar(0)],
};

// Two wooden mallets trade short strokes in 3+3+2. A pipe answers the last strike of each pair of bars.
const solaris: Motif = {
  root: 65, steps: [0, 2, 5, 7, 10], bpm: 88, plucked: 'marimba', pulse: 'clay', lead: 'marimba',
  theme: [
    bar(0, [0, 4, .8], [1.5, 2, .7], [3, 0, .8], [4.5, 4, .7], [6, 5, 1.2]),
    bar(-3, [0, 2, 1.2], [2, 1, .8], [4, 4, 2.5]), bar(5, [0, 5, .8], [1.5, 4, .65], [3, 2, .8], [4.5, 7, .65], [6, 4, 1.3]),
    bar(0, [0, 2, 1.1], [2, 0, 2.4]),
  ],
  development: [
    bar(2, [0, 2, .8], [1.5, 4, .7], [3, 5, .8], [4.5, 7, .7], [6, 9, 1.1]),
    bar(4, [0, 8, 1.1], [2, 7, .8], [4, 5, 2.6]), bar(5, [0, 7, .8], [1.5, 5, .65], [3, 4, .8], [4.5, 2, .65], [6, 1, 1.25]),
    bar(0, [0, 4, 1.3], [2, 2, .8], [4, 0, 2.5]),
  ],
  interlude: [bar(5, [1, 5, 1.6], [4, 2, 1.6]), bar(0, [1, 1, 1.3], [4, 0, 2]), bar(0)],
};

export const MOTIFS: Record<ArchStyleId, Motif> = {
  generic: aegis, west_europe: aegis, east_asia: xuanyao, steppe_nomad: steppe, desert_oasis: crescent,
  nordic_viking: frostwolf, byzantine_med: aurelian, meso_sun: solaris, ironforge_guild: ironforge,
};

const civilizations = new Map<string, Motif>([
  ['aegis_kingdom', aegis], ['ironforge_guild', ironforge], ['xuanyao_dynasty', xuanyao],
  ['steppe_khanate', steppe], ['crescent_sultanate', crescent], ['frostwolf_jarldom', frostwolf],
  ['aurelian_empire', aurelian], ['solaris_dominion', solaris],
  ['crescent_league', crescent], ['frostwolf_clans', frostwolf], ['solaris_empire', solaris],
]);

export function resolveMotif(civId: string | undefined, archStyle: ArchStyleId): Motif {
  return (civId && civilizations.get(civId)) || MOTIFS[archStyle];
}

// Always spell scale degrees on seven letters, including for pentatonic accompaniments.
const pentatonicDegrees = [0, 1, 2, 2, 3, 4, 4];
export function pitch(motif: Motif, degree: number): number {
  const octave = Math.floor(degree / 7);
  const letter = degree - octave * 7;
  const index = motif.steps.length === 5 ? pentatonicDegrees[letter]! : letter;
  return motif.root + octave * 12 + motif.steps[index]!;
}

export function scoreBar(barIndex: number, motif = MOTIFS.west_europe) {
  const { theme, development, interlude } = motif;
  const length = theme.length + development.length + interlude.length;
  const index = barIndex % length;
  const phrase = index < theme.length ? theme : index < theme.length + development.length ? development : interlude;
  const measure = phrase === theme ? index : phrase === development ? index - theme.length : index - theme.length - development.length;
  return { ...phrase[measure]!, measure, interlude: phrase === interlude, development: phrase === development,
    cycle: Math.floor(barIndex / length) };
}
