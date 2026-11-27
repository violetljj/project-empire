import { describe, expect, it } from 'vitest';
import { PassabilityDomain, type Vec2i } from '@empire/contracts';
import { tileToMilliCenter } from '@empire/math';
import { NavGrid } from '../src/nav/nav-grid.js';

const { LAND, AIR } = PassabilityDomain;
const center = (x: number, y: number): Vec2i => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });
const from = center(3, 8);
const to = center(30, 8);

function makeGrid(): NavGrid {
  const width = 40, height = 32;
  const nav = new NavGrid({
    formatVersion: 1, id: 'route', name: 'Route', templateId: 'flat',
    seed: 1, width, height, terrain: Array(width * height).fill('grass'),
    elevation: Array(width * height).fill(0), playerStarts: [], placements: [], triggers: [],
  });
  nav.stampObstacle(16, 0, 1, 20, 1);
  nav.stampObstacle(16, 21, 1, 11, 1);
  return nav;
}

describe('repeated HPA routes', () => {
  it('reconsiders successful and failed routes when the only crossing changes ownership', () => {
    const nav = makeGrid();
    nav.stampObstacle(16, 20, 1, 1, 1, 1);
    const route = (team?: number) => nav.findPath(from, to, LAND, undefined, team);
    expect(route(1).length).toBeGreaterThan(1);
    expect(route(2)).toEqual([]);
    expect(route()).toEqual([]);
    expect(nav.findPath(from, to, AIR, undefined, 2)).toEqual([to]);
    nav.stampObstacle(16, 20, 1, 1, -1, 1);
    nav.stampObstacle(16, 20, 1, 1, 1, 2);
    expect(route(1)).toEqual([]);
    expect(route(2).length).toBeGreaterThan(1);
    nav.stampObstacle(16, 20, 1, 1, -1, 2);
    expect(route()).toEqual(route(1));
    expect(route().length).toBeGreaterThan(1);
  });

  it('retains the expansion budget, waypoint mode and exact coordinates, with independent results', () => {
    const nav = makeGrid();
    expect(nav.findPath(from, to, LAND, 0)).toEqual([]);
    const raw = () => nav.findPath(from, to, LAND, undefined, undefined, false);
    const first = raw();
    const expected = first.map(p => ({ ...p }));
    expect(nav.findPath(from, to, LAND).length).toBeLessThan(expected.length);
    expect(nav.findPath(from, to, LAND, 0)).toEqual([]);
    first[0]!.x = -555;
    first.length = 0;
    const second = raw();
    expect(second).toEqual(expected);
    second[1]!.y = -333;
    expect(raw()).toEqual(expected);
    const offset = { x: from.x + 1, y: from.y };
    expect(nav.findPath(offset, to, LAND, undefined, undefined, false)[0]).toEqual(from);
    expect(expected[0]).not.toEqual(from);
    const target = { x: to.x, y: to.y + 11 };
    expect(nav.findPath(from, target, LAND, undefined, undefined, false).at(-1)).toEqual(target);
  });
});
