import type { RmsBoard } from './board.js';

// Cardinal connectivity matches a disc moving between adjacent tile centres.
// Four-connected checks cannot certify a route through a diagonal corner.
export function adjacent(i: number, width: number, count: number, visit: (n: number) => void): void {
  const x = i % width;
  if (x > 0) visit(i - 1);
  if (x + 1 < width) visit(i + 1);
  if (i >= width) visit(i - width);
  if (i + width < count) visit(i + width);
}

export function walkable(board: RmsBoard, i: number): boolean {
  return !board.blocked[i] && (board.map.terrain[i] !== 'deep_water' || board.bridgeDeck[i] === 1);
}

export function reachable(board: RmsBoard, start: number): Uint8Array {
  const { width, elevation } = board.map;
  const count = board.blocked.length;
  const seen = new Uint8Array(count);
  if (!walkable(board, start)) return seen;
  const queue = new Int32Array(count);
  let tail = 1;
  queue[0] = start;
  seen[start] = 1;
  let level: number;
  const visit = (n: number) => {
    if (seen[n] || !walkable(board, n) || Math.abs(elevation[n]! - level) > 1) return;
    seen[n] = 1;
    queue[tail++] = n;
  };
  for (let head = 0; head < tail; head++) {
    const i = queue[head]!;
    level = elevation[i]!;
    adjacent(i, width, count, visit);
  }
  return seen;
}
