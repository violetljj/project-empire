import { expect, it, vi } from 'vitest';
import { IsometricCameraRig } from '../src/render/camera-rig.js';

it.each([64, 128, 224])('limits the wheel to a 24-tile frustum on a %i-tile map', size => {
  const rig = new IsometricCameraRig(size, size, 1280, 800);
  expect(rig.frustumHeight).toBe(16.5);

  rig.zoomBy(-1);
  expect(rig.frustumHeight).toBeCloseTo(14.7);
  rig.zoomBy(-100);
  expect(rig.frustumHeight).toBe(9);

  for (let step = 0; step < 32; step++) rig.zoomBy(1);
  expect(rig.frustumHeight).toBe(24);
  expect(rig.camera.top - rig.camera.bottom).toBe(24);
});

it('clamps a saved view from the old zoom range when its projection is restored', () => {
  const rig = new IsometricCameraRig(224, 224, 1280, 800);
  rig.frustumHeight = 66;
  rig.zoomBy(0);
  expect(rig.frustumHeight).toBe(24);
  expect(rig.camera.top - rig.camera.bottom).toBe(24);
});

it('reserves the next frames for continuous camera input and releases the budget when it stops', () => {
  const rig = new IsometricCameraRig(64, 64, 1280, 800);
  const clock = vi.spyOn(performance, 'now').mockReturnValue(1000);
  try {
    expect(rig.hasRecentManualMotion(1000)).toBe(false);
    rig.panByScreenDelta(8, 0, 800);
    expect(rig.hasRecentManualMotion(1099)).toBe(true);
    rig.panByScreenDelta(0, 0, 800);
    expect(rig.hasRecentManualMotion(1100)).toBe(false);
    clock.mockReturnValue(1200);
    rig.orbitByScreenDelta(5, 0);
    expect(rig.hasRecentManualMotion(1299)).toBe(true);
    expect(rig.hasRecentManualMotion(1300)).toBe(false);
  } finally { clock.mockRestore(); }
});
