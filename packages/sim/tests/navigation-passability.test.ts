import { PassabilityDomain, type MapDocument } from '@empire/contracts';
import { describe, expect, it } from 'vitest';
import { NavGrid } from '../src/nav/nav-grid.js';

const { LAND, SHALLOW, WATER, AIR } = PassabilityDomain;

function grid() {
  const map: MapDocument = {
    formatVersion: 1, id: 'passability', name: 'Passability', templateId: 'test', seed: 3,
    width: 3, height: 3, elevation: Array(9).fill(1), playerStarts: [], placements: [], triggers: [],
    terrain: ['grass', 'grass', 'grass', 'grass', 'shallow_water', 'grass', 'grass', 'grass', 'deep_water'],
  };
  return new NavGrid(map);
}

describe('local navigation passability', () => {
  it('updates every neighbouring quad when the last overlapping obstacle is removed', () => {
    const nav = grid();
    const allGround = LAND | SHALLOW | WATER;
    const anchors = [[0, 0], [1, 0], [0, 1], [1, 1]] as const;
    const aroundCenter = (mask: number) => anchors.map(([x, y]) => nav.blockedQuad(x, y, x + 1, y + 1, mask));
    expect(aroundCenter(LAND | WATER)).toEqual([0x8000, 0x0800, 0x0080, 0x0008]);
    expect(aroundCenter(allGround)).toEqual([0, 0, 0, 0]);
    nav.stampObstacle(1, 1, 1, 1, 1);
    nav.stampObstacle(1, 1, 1, 1, 1);
    nav.stampObstacle(1, 1, 1, 1, -1);
    expect(aroundCenter(allGround)).toEqual([0x8000, 0x0800, 0x0080, 0x0008]);
    nav.stampObstacle(1, 1, 1, 1, -1);
    expect(aroundCenter(allGround)).toEqual([0, 0, 0, 0]);
    expect(aroundCenter(LAND | WATER)).toEqual([0x8000, 0x0800, 0x0080, 0x0008]);
  });

  it('consults current gate owners and per-query exclusions on a diagonal crossing', () => {
    const nav = grid(), excluded = new Set<number>();
    const a = { x: 500, y: 1500 }, b = { x: 1500, y: 500 };
    const canCross = (team: number, mask = LAND | SHALLOW) =>
      nav.canTravel(a, b, mask, team, excluded);
    nav.stampObstacle(1, 1, 1, 1, 1, 1);
    expect(canCross(1)).toBe(true);
    expect(canCross(2)).toBe(false);
    expect(canCross(1, LAND)).toBe(false);
    nav.stampObstacle(1, 1, 1, 1, 1, 2);
    expect(canCross(1)).toBe(false);
    expect(canCross(2)).toBe(false);
    nav.stampObstacle(1, 1, 1, 1, -1, 2);
    nav.stampObstacle(1, 1, 1, 1, 1);
    expect(canCross(1)).toBe(false);
    nav.stampObstacle(1, 1, 1, 1, -1);
    expect(canCross(1)).toBe(true);
    excluded.add(nav.index(1, 1));
    expect(canCross(1)).toBe(false);
    expect(canCross(2, AIR)).toBe(true);
    excluded.clear();
    expect(canCross(1)).toBe(true);
    expect(nav.blockedQuad(-1, -1, 0, 0, AIR)).toBe(0x0888);
  });
});
