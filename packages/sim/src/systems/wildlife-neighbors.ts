import { MILLI_TILE, type Vec2i } from '@empire/contracts';

// Animals move much less than half a tile on most ticks. Keep a conservative
// contact list until a body leaves its reference box, instead of retesting
// every pair of animals every tick.
const DRIFT = MILLI_TILE / 2;

interface Body {
  animal: Vec2i;
  radius: number;
}

interface Reference {
  x: number;
  y: number;
  radius: number;
  candidates: number[];
}

export class WildlifeNeighbors {
  private readonly references: Reference[] = [];

  constructor(private readonly maxGap: number) {}

  candidates(index: number): readonly number[] {
    return this.references[index]!.candidates;
  }

  moved(index: number, animal: Vec2i): boolean {
    const ref = this.references[index]!;
    return Math.abs(animal.x - ref.x) > DRIFT || Math.abs(animal.y - ref.y) > DRIFT;
  }

  prepare(live: readonly Body[]): void {
    if (live.length !== this.references.length) return this.rebuild(live);
    for (let i = 0; i < live.length; i++) {
      const body = live[i]!;
      if (body.radius !== this.references[i]!.radius || this.moved(i, body.animal)) return this.rebuild(live);
    }
  }

  rebuild(live: readonly Body[]): void {
    const refs = this.references;
    for (let i = 0; i < live.length; i++) {
      const { animal, radius } = live[i]!;
      const ref = refs[i] ??= { radius, x: 0, y: 0, candidates: [] };
      ref.x = animal.x;
      ref.y = animal.y;
      ref.radius = radius;
      ref.candidates.length = 0;
    }
    refs.length = live.length;
    for (let i = 0; i < refs.length; i++) {
      const a = refs[i]!;
      for (let j = i + 1; j < refs.length; j++) {
        const b = refs[j]!;
        // Each end can move DRIFT per axis. A pair outside the expanded
        // square cannot overlap before one of those boxes is invalidated.
        const bound = a.radius + b.radius + this.maxGap + 2 * DRIFT;
        if (Math.abs(a.x - b.x) >= bound || Math.abs(a.y - b.y) >= bound) continue;
        a.candidates.push(j);
        b.candidates.push(i);
      }
    }
  }
}
