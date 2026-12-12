import { SeededRng } from '../../../../packages/math/src/rng.js';
import type { planFixture } from './fixture.js';

interface Tile { x: number; y: number }

function flank(count: number, frontX: number, centerY: number, direction: number, rng: SeededRng): Tile[] {
  const width = Math.min(count, rng.nextInt(5, 8));
  const slots: Tile[] = [];
  const lanes: number[] = [];
  for (let start = 0; start < count; start += width) {
    const rank = Math.floor(start / width);
    for (let i = 0; i < width; i++) lanes[i] = i;
    // Partial ranks sample distinct lanes. Shuffling also varies the unit-ID order used for ties.
    for (let i = lanes.length - 1; i > 0; i--) {
      const other = rng.nextInt(0, i);
      [lanes[i], lanes[other]] = [lanes[other]!, lanes[i]!];
    }
    for (let index = 0; index < width && start + index < count; index++) {
      const lane = lanes[index]!;
      const stagger = index === 0 ? 0 : rng.nextInt(0, 1);
      slots.push({ x: frontX + direction * (rank * 2 + stagger), y: centerY + 2 * lane - width + 1 });
    }
  }
  return slots;
}

/** Formation and unit order follow A/B across legs; seat reversal reflects the whole board. */
export function formation(fixture: ReturnType<typeof planFixture>, aCount: number, bCount: number) {
  const rng = new SeededRng(fixture.seed);
  const front = Math.floor((31 - fixture.gapTiles) / 2);
  const a = flank(aCount, front, 15, -1, rng.fork(0));
  const b = flank(bCount, front + fixture.gapTiles, 15 + fixture.yOffset, 1, rng.fork(1));
  if (!fixture.aWest) for (const side of [a, b]) for (const tile of side) tile.x = 31 - tile.x;
  return { a, b };
}
