import { expect, it } from 'vitest';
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
