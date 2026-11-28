import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import type { MapDocument, TerrainType } from '@empire/contracts';
import { buildTerrainRig } from '../src/render/terrain-builder.js';
import { groundPropPose } from '../src/render/scenery-grounding.js';
import { createMeadowGrass } from '../src/render/meadow-grass.js';

function makeMap(width: number, height: number, fillElevation: (x: number, z: number) => number,
  fillTerrain: (x: number, z: number) => TerrainType = () => 'grass'): MapDocument {
  const terrain: TerrainType[] = [];
  const elevation: number[] = [];
  for (let z = 0; z < height; z++) {
    for (let x = 0; x < width; x++) {
      terrain.push(fillTerrain(x, z));
      elevation.push(fillElevation(x, z));
    }
  }
  return {
    id: 'test-map',
    name: 'Test Map',
    templateId: 'alpine_fjord',
    seed: 12345,
    width,
    height,
    terrain,
    elevation,
    playerStarts: [{ playerIndex: 0, tileX: 2, tileY: 2 }],
    placements: [],
  };
}

describe('scenery grounding and meadow grass', () => {
  it('rejects props on sheer cliff walls and seats gentle-slope rocks without floating corners', () => {
    // Left half elevation 3, sudden 2-step sheer cliff at x=10, gentle 1-step terrace at x=18.
    const map = makeMap(
      28,
      20,
      (x) => (x < 10 ? 3 : x < 18 ? 1 : 0),
      (x) => (x < 10 ? 'rock' : 'grass'),
    );
    const terrain = buildTerrainRig(map, undefined, null, 1, 'nordic_fjord');
    const rockSize = new THREE.Vector3(1.45, 1.05, 1.10);

    // Sheer 2-step cliff drop at x=10 must be rejected outright.
    const sheerPose = groundPropPose(map, terrain, rockSize, 10.0, 10.5, 0, 0.8, {
      sink: 0.14,
      embed: 0.08,
      minNormalY: 0.84,
      maxRelief: 0.44,
      maxSinkFraction: 0.42,
      conformSlope: 0.68,
    });
    expect(sheerPose).toBeNull();

    // Gentle plateau/foot near the terrace must seat every base perimeter corner at or below terrain.
    const gentlePose = groundPropPose(map, terrain, rockSize, 14.5, 10.5, 0.7, 0.8, {
      sink: 0.10,
      embed: 0.08,
      minNormalY: 0.84,
      maxRelief: 0.44,
      maxSinkFraction: 0.42,
      conformSlope: 0.68,
    });
    expect(gentlePose).not.toBeNull();

    const pos = new THREE.Vector3();
    const quat = new THREE.Quaternion();
    const scale = new THREE.Vector3();
    gentlePose!.decompose(pos, quat, scale);
    const rx = rockSize.x * scale.x * 0.42;
    const rz = rockSize.z * scale.z * 0.42;
    for (const [ox, oz] of [[1, 0], [-1, 0], [0, 1], [0, -1], [0.72, 0.72], [-0.72, -0.72]] as const) {
      const corner = new THREE.Vector3(ox * rx, 0, oz * rz).applyQuaternion(quat).add(pos);
      const groundY = terrain.getHeightAtWorld(corner.x, corner.z);
      expect(corner.y).toBeLessThanOrEqual(groundY - 0.075);
    }

    terrain.dispose();
  });

  it('builds upward-normal curved meadow grass restricted to clean dry turf', () => {
    const map = makeMap(
      24,
      24,
      (x) => (x < 6 ? 2 : 1),
      (x, z) => (x < 6 ? 'rock' : z < 6 ? 'dirt' : 'grass'),
    );
    const terrain = buildTerrainRig(map, undefined, null, 1, 'european_valley');
    const grass = createMeadowGrass(map, terrain, { value: 0 });

    expect(grass.count).toBeGreaterThan(0);
    expect(grass.material.transparent).toBe(true);
    expect(grass.material.depthWrite).toBe(false);
    expect(grass.receiveShadow).toBe(true);

    // Every blade vertex normal should point predominantly upward to match ground shading in shadows.
    const normalAttr = grass.geometry.getAttribute('normal');
    for (let i = 0; i < normalAttr.count; i++) {
      expect(normalAttr.getY(i)).toBeGreaterThan(0.92);
    }

    // No tuft should spawn on rock (x < 6) or dirt (z < 6) regions.
    const m = grass.instanceMatrix.array;
    for (let i = 0; i < grass.count; i++) {
      const wx = m[16 * i + 12]!;
      const wz = m[16 * i + 14]!;
      const tile = Math.floor(wz) * map.width + Math.floor(wx);
      expect(map.terrain[tile]).toBe('grass');
    }

    grass.geometry.dispose();
    grass.material.dispose();
    grass.dispose();
    terrain.dispose();
  });
});
