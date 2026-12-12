import { SeededRng } from '../../../../packages/math/src/rng.js';

const minGap = 7, maxGap = 13, offset = 3;
const offsets = 2 * offset + 1;
export const duelLayouts = (maxGap - minGap + 1) * offsets * 2;

// An adjacent pair uses the same seed and formation, once in each seat. The
// first seed is the CLI seed so a reported example can be rerun as two games.
export function planFixture(baseSeed: number, index: number) {
  const seed = (baseSeed + Math.floor(index / 2)) >>> 0;
  const rng = new SeededRng(seed);
  return { seed, aWest: index % 2 === 0, gapTiles: rng.nextInt(minGap, maxGap), yOffset: rng.nextInt(-offset, offset) };
}

// With just one fighter per side, placement has no shuffling or stagger.
// Initiative still matters: simultaneous melee blows resolve west first.
export function duelLayout({ gapTiles, yOffset, aWest }: ReturnType<typeof planFixture>): number {
  return ((gapTiles - minGap) * offsets + yOffset + offset) * 2 + Number(aWest);
}
