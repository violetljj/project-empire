import { SeededRng } from '../../../../packages/math/src/rng.js';

// An adjacent pair uses the same seed and formation, once in each seat. The
// first seed is the CLI seed so a reported example can be rerun as two games.
export function planFixture(baseSeed: number, index: number) {
  const seed = (baseSeed + Math.floor(index / 2)) >>> 0;
  const rng = new SeededRng(seed);
  return { seed, aWest: index % 2 === 0, gapTiles: rng.nextInt(7, 13), yOffset: rng.nextInt(-3, 3) };
}
