import { describe, expect, it } from 'vitest';
import { FogState } from '@empire/contracts';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import type { IsometricCameraRig } from '../src/render/camera-rig.js';
import {
  BattleReadability, readFrameDiagnostics, recordPresentedFrame, recordSnapshotDuration, resetFrameDiagnostics,
} from '../src/render/perf-governor.js';

describe('M21 foreground frame diagnostics', () => {
  it('includes unclipped hitches in the slowest one percent and ages them out of the window', () => {
    resetFrameDiagnostics();
    for (let i = 0; i < 198; i++) recordPresentedFrame(10, 1, 2);
    recordPresentedFrame(60, 1, 2);
    recordPresentedFrame(340, 214, 91_000);
    recordSnapshotDuration(4.2);
    expect(readFrameDiagnostics()).toEqual({
      fps: 200_000 / 2380, lowFps: 5, spikeMs: 340, drawCalls: 214, triangles: 91_000, snapshotMs: 4.2,
    });
    for (let i = 0; i < 256; i++) recordPresentedFrame(10, 10, 20);
    expect(readFrameDiagnostics()).toMatchObject({ fps: 100, lowFps: 100, spikeMs: 10 });
    resetFrameDiagnostics();
    expect(readFrameDiagnostics()).toMatchObject({ fps: 0, lowFps: 0, snapshotMs: 0 });
  });

  it('prioritizes damaged units in overlapping smart bars and preserves selected and hovered units', () => {
    const readability = new BattleReadability();
    const actors = [25, 5, 8, 9].map((hp, id) => ({
      entity: { id, kind: 'unit', hp, maxHp: 50 }, root: { visible: true, position: {} }, fog: { state: FogState.VISIBLE },
    }) as unknown as EntityVisualNode);
    const rect = { left: 0, top: 0, width: 1280 } as DOMRect;
    const camera = { projectWorldToScreen: () => ({ x: 160, y: 220 }) } as IsometricCameraRig;
    readability.begin(100);
    const ids = new Set([2]);
    expect([...readability.overlays(actors, ids, 3, 'smart', camera, rect)].map(n => n.entity.id)).toEqual([2, 3, 1]);
    expect(readability.overlays(actors, ids, 3, 'always', camera, rect)).toBe(actors);
    expect(Array.from({ length: 8 }, () => readability.emit()).filter(Boolean)).toHaveLength(6);
    readability.begin(20);
    expect(readability.overlays(actors, ids, 3, 'smart', camera, rect)).toBe(actors);
  });
});
