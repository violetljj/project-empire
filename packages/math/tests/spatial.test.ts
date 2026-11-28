import { describe, expect, it } from 'vitest';
import { SpatialHashGrid } from '../src/spatial.js';

describe('spatial neighborhood queries', () => {
  it('returns independent sorted results on both sides of a cell boundary', () => {
    const grid = new SpatialHashGrid(100);
    for (let id = 40; id >= 0; id--) {
      grid.insertOrUpdate(id, id % 2 === 0 ? 3199 : 3200, 300);
    }
    const all = Array.from({ length: 41 }, (_, id) => id);
    const first = grid.queryRadius(3200, 300, 1);
    expect(first).toEqual(all);
    first.reverse();
    grid.insertOrUpdate(35, 3201, 301);
    expect(grid.queryRadius(3200, 300, 1)).toEqual(all);
    grid.clear();
    expect(grid.queryRadius(3200, 300, 1)).toEqual([]);
    expect(first).toEqual(all.reverse());
  });

  it('overwrites the supplied buffer across dense, single-cell, and empty neighborhoods', () => {
    const grid = new SpatialHashGrid(100);
    const out = [999];
    const ids = Array.from({ length: 80 }, (_, i) => i * 65_537);
    for (let i = ids.length - 1; i >= 0; i--) grid.insertOrUpdate(ids[i]!, (i % 13 - 4) * 100, 50);
    expect(grid.queryRadiusInto(200, 50, 650, out)).toBe(out);
    expect(out).toEqual(ids);
    const owned = grid.queryRadius(200, 50, 650);
    grid.remove(ids[0]!);
    grid.insertOrUpdate(ids[2]!, -400, 50);
    expect(grid.queryRadiusInto(-400, 50, 0, out)).toEqual(
      ids.filter((_, i) => i === 2 || i > 0 && i % 13 === 0),
    );
    expect(grid.queryRadiusInto(5000, 50, 0, out)).toHaveLength(0);
    expect(owned).toEqual(ids);
  });

  it('keeps repeated formation queries isolated from caller edits, moves, removals and rebuilds', () => {
    const grid = new SpatialHashGrid(100);
    const all = Array.from({ length: 48 }, (_, i) => i + 1);
    for (const id of all) grid.insertOrUpdate(id, id % 2 === 0 ? 250 : 350, 250);
    const out: number[] = [];
    const checkRange = (expected: number[]) => {
      for (let i = 0; i < 8; i++) {
        expect(grid.queryRadiusInto(300, 250, 1, out)).toEqual(expected);
        out.reverse();
      }
    };
    checkRange(all);
    grid.insertOrUpdate(48, -10, 250);
    checkRange(all.slice(0, -1));
    grid.remove(7);
    checkRange(all.filter(id => id !== 48 && id !== 7));
    grid.clear();
    checkRange([]);
  });

  it('keeps updates and removals consistent across negative, local and far cells', () => {
    const grid = new SpatialHashGrid(100);
    for (const id of [0, 4095, 4096, 1_000_000]) {
      grid.insertOrUpdate(id, -1, -1);
      grid.insertOrUpdate(id, 0, 0);
      expect(grid.queryRadius(-1, -1, 0)).toEqual([]);
      expect(grid.queryRadius(0, 0, 0)).toEqual([id]);
      grid.insertOrUpdate(id, 6_553_600, 0);
      expect(grid.queryRadius(0, 0, 0)).toEqual([id]);
      grid.insertOrUpdate(id, 55_555, 1);
      expect(grid.queryRadius(0, 0, 0)).toEqual([]);
      expect(grid.queryRadius(55_500, 1, 0)).toEqual([id]);
      grid.remove(id);
      grid.remove(id);
      expect(grid.queryRadius(55_555, 1, 0)).toEqual([]);
    }
  });

  it('matches a direct scan across repeated rebuilds, moves and removals', () => {
    const size = 20;
    const grid = new SpatialHashGrid(size);
    const positions = new Map<number, [number, number]>();
    const ids = [1, 8, 9, 51, 999, 4097, 4400, 83017];
    for (let step = 0; step < 120; step++) {
      const id = ids[step % ids.length]!;
      const x = (step * 73 % 900) - 100;
      const y = (step * 31 % 900) - 100;
      if (step % 29 === 0) {
        grid.clear();
        positions.clear();
      } else if (step % 7 === 0) {
        grid.remove(id);
        positions.delete(id);
      } else {
        grid.insertOrUpdate(id, x, y);
        positions.set(id, [Math.floor(x / size), Math.floor(y / size)]);
      }
      const radius = step % 6 * size;
      const expected = [...positions].filter(([, [cx, cy]]) =>
        cx >= Math.floor((x - radius) / size) && cx <= Math.floor((x + radius) / size) &&
        cy >= Math.floor((y - radius) / size) && cy <= Math.floor((y + radius) / size)
      ).map(([entity]) => entity).sort((a, b) => a - b);
      expect(grid.queryRadius(x, y, radius)).toEqual(expected);
    }
  });
});
