import { expect, it } from 'vitest';
import { createTerrainFog } from '../src/render/terrain-fog.js';

it('preserves the exact Euclidean feather across block boundaries and at map edges', () => {
  const width = 35, height = 19;
  const fog = createTerrainFog(width, height);
  const grid = new Uint8Array(width * height + 1).subarray(1).fill(2);
  const unknown = [[7, 8], [34, 0], [0, 18]] as const;
  for (const [x, z] of unknown) grid[z * width + x] = 0;
  expect(fog.updateFog(grid)).toBe(true);

  const expected = new Uint8Array(width * height * 4);
  for (let z = 0; z < height; z++) {
    for (let x = 0; x < width; x++) {
      const distance = Math.min(5, ...unknown.map(([u, v]) => Math.hypot(x - u, z - v)));
      if (distance === 0) continue;
      const live = unknown.every(([u, v]) => Math.abs(x - u) > 3 || Math.abs(z - v) > 3);
      expected.set([distance === 5 && live ? 255 : 192, 255, 255, Math.round(distance / 5 * 255)],
        (z * width + x) * 4);
    }
  }
  expect(fog.fogTexture.image.data).toEqual(expected);
  const version = fog.fogTexture.version;
  expect(fog.updateFog(grid.slice())).toBe(false);
  fog.stepFog(0.05);
  expect(fog.fogTexture.version).toBe(version);
});

it('reverses a live transition without resetting distance or leaking visibility from a distant block', () => {
  const width = 33, height = 17;
  const fog = createTerrainFog(width, height);
  const grid = new Uint8Array(width * height).fill(2);
  const pixel = (x: number, z: number) => {
    const start = (z * width + x) * 4;
    const rgba = fog.fogTexture.image.data as Uint8Array;
    return Array.from(rgba.subarray(start, start + 4));
  };
  expect(fog.updateFog(grid)).toBe(true);
  expect(fog.fullyVisible.value).toBe(true);

  grid[8 * width + 8] = 1;
  grid[16 * width + 32] = 0;
  fog.updateFog(grid);
  fog.stepFog(0.05);
  expect(fog.fullyVisible.value).toBe(false);
  expect(pixel(8, 8)).toEqual([128, 255, 191, 255]);
  expect(pixel(32, 16)).toEqual([0, 0, 191, 191]);
  expect(pixel(31, 16)).toEqual([192, 255, 255, 191]);

  grid[8 * width + 8] = 2;
  fog.updateFog(grid);
  fog.stepFog(0.025);
  expect(pixel(8, 8)).toEqual([192, 255, 223, 255]);
  fog.stepFog(0.025);
  expect(pixel(8, 8)).toEqual([255, 255, 255, 255]);
  expect(pixel(32, 16)).toEqual([0, 0, 127, 127]);

  grid[16 * width + 32] = 2;
  fog.updateFog(grid);
  expect(fog.fullyVisible.value).toBe(true);
  expect(pixel(32, 16)).toEqual([255, 255, 255, 255]);
});
