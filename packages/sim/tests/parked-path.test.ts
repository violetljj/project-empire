import { expect, it } from 'vitest';
import { PassabilityDomain } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import { NavGrid } from '../src/nav/nav-grid.js';
import type { OrcaAgent } from '../src/nav/orca.js';
import { aroundParked } from '../src/nav/parked-path.js';
import { ParkedWorkspace } from '../src/nav/parked-workspace.js';

it('keeps node zero and the farthest rank addressable for single-column and off-grid targets', () => {
  const workspace = new ParkedWorkspace();
  for (const [width, height, targetX, targetY] of [
    [1, 1, 0, 0], [1, 5, -2, -2], [5, 1, 6, 2], [3, 4, 4, 5], [3, 4, -2, 5],
  ] as const) {
    const { heads } = workspace.begin(width * height, width, height, targetX, targetY);
    workspace.push(0, 0);
    expect(heads[0]).toBe(1);
    expect(workspace.nodes[heads[0]!]).toBe(0);
    for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
      const id = y * width + x, rank = Math.abs(x - targetX) + Math.abs(y - targetY);
      workspace.push(id, rank);
      expect(heads[rank]).toBeGreaterThan(0);
      expect(workspace.nodes[heads[rank]!]).toBe(id);
    }
  }
});

it('uses the fine lattice in a narrow opening and clears its search state when the blocker moves', () => {
  const nav = new NavGrid({
    formatVersion: 1, id: 'alley', name: 'Alley', templateId: 'flat', seed: 1,
    width: 32, height: 32, elevation: Array(1024).fill(1), terrain: Array(1024).fill('grass'),
    playerStarts: [], placements: [], triggers: [],
  });
  nav.stampObstacle(0, 0, 32, 15, 1);
  nav.stampObstacle(0, 16, 32, 16, 1);
  const start: OrcaAgent = { id: 1, x: 5500, y: 15440, radius: 250, moving: true, layer: 1, vx: 0, vy: 0, speed: 120 };
  const blocker = { ...start, id: 2, x: 12500, y: 15345, radius: 90, moving: false };
  const goal = { x: 18500, y: 15440 };
  const profile = { mask: PassabilityDomain.LAND, radius: start.radius, team: 0 };
  const agents = new Map([[start.id, start], [blocker.id, blocker]]);
  const spatial = new SpatialHashGrid();
  const route = (y: number) => {
    blocker.y = y;
    spatial.insertOrUpdate(blocker.id, blocker.x, y);
    return aroundParked(nav, start, goal, profile, spatial, agents);
  };
  // The 160-milli lattice misses this opening. The 40-milli lattice fits at y=15720.
  const detour = [{ x: 12620, y: 15720 }, goal];
  expect(route(15345)).toEqual(detour);
  expect(route(15389)).toEqual([]);
  expect(route(15345)).toEqual(detour);
});
