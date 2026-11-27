import { expect, it } from 'vitest';
import type { Vec2i } from '@empire/contracts';
import { OrcaSolver } from '../src/nav/orca.js';

type Plane = { nx: number; ny: number; offset: number };

function enumerate(goal: Vec2i, speed: number, planes: readonly Plane[], slack: number) {
  let best: Vec2i | undefined, bestSq = Infinity, bestDx = Infinity;
  // Exhaust the speed disc independently of column bounds or half-plane clipping.
  for (let x = -speed; x <= speed; x++) {
    for (let y = -speed; y <= speed; y++) {
      if (x * x + y * y > speed * speed || planes.some(p => x * p.nx + y * p.ny < p.offset - slack)) continue;
      const dx = Math.abs(x - goal.x);
      const sq = dx * dx + (y - goal.y) ** 2;
      if (sq < bestSq || (sq === bestSq && dx < bestDx)) {
        best = { x, y }; bestSq = sq; bestDx = dx;
      }
    }
  }
  return best;
}

it('finds the same integer ORCA velocity and feasibility as exhaustive search across block boundaries', () => {
  const solver = new OrcaSolver(), speed = 70;
  const cases = [
    [{ nx: 1, ny: 1, offset: 65 }], // (32,33) and (33,32) are tied from the origin.
    [{ nx: -3, ny: 5, offset: 179 }, { nx: 7, ny: -1, offset: 110 }],
    [{ nx: 2, ny: 0, offset: 94 }, { nx: -2, ny: 0, offset: 94 }],
    [{ nx: -7, ny: -11, offset: 890 }, { nx: -4, ny: 7, offset: -150 }],
  ];
  for (const goal of [{ x: 0, y: 0 }, { x: 70, y: 0 }, { x: -35, y: -28 }]) {
    for (const planes of cases) {
      for (const slack of [0, 31, 94]) {
        const exact = enumerate(goal, speed, planes, slack);
        expect(solver['closestVelocity'](goal, speed, undefined, planes, slack)).toEqual(exact);
        expect(Boolean(solver['closestVelocity'](goal, speed, undefined, planes, slack, true))).toBe(Boolean(exact));
      }
    }
  }
});
