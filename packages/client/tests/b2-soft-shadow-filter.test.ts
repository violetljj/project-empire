import * as THREE from 'three';
import { afterAll, beforeAll, expect, it } from 'vitest';
import { installSoftShadowFilter } from '../src/render/soft-shadows.js';

const original = THREE.ShaderChunk.shadowmap_pars_fragment;
const start = '#elif defined( SHADOWMAP_TYPE_PCF_SOFT )';
const end = '#elif defined( SHADOWMAP_TYPE_VSM )';
const fourTap = 'if (shadowRadius < 0.0) {';
const singleTap = 'shadow = texture2DCompare(shadowMap, shadowCoord.xy, shadowCoord.z);';
let production: string;

beforeAll(() => {
  installSoftShadowFilter();
  production = THREE.ShaderChunk.shadowmap_pars_fragment;
});
afterAll(() => { THREE.ShaderChunk.shadowmap_pars_fragment = original; });

function pcfSoft(chunk: string): string {
  return chunk.slice(chunk.indexOf(start), chunk.indexOf(end));
}

// The RTX capture used the production shader with this transient splice.
// Zero is the default material uniform. Only vegetation receives 1 or 2.
function ablationChunk(chunk: string): string {
  return 'uniform float b2ReceiverFilter;\n' + chunk.replace(fourTap,
    `if (shadowRadius < -15.0 || b2ReceiverFilter > 1.5) { ${singleTap}
      } else if (shadowRadius < 0.0 || b2ReceiverFilter > 0.5) {`);
}

it('preserves the other Three shadow modes and installs the existing Vogel and bilinear paths once', () => {
  installSoftShadowFilter();
  expect(THREE.ShaderChunk.shadowmap_pars_fragment).toBe(production);
  expect(production.slice(0, production.indexOf(start))).toBe(original.slice(0, original.indexOf(start)));
  expect(production.slice(production.indexOf(end))).toBe(original.slice(original.indexOf(end)));
  const [bilinear, vogel] = pcfSoft(production).split('} else {', 2);
  expect(bilinear).toContain(fourTap);
  expect(bilinear!.match(/texture2DCompare\(/g)).toHaveLength(4);
  expect(vogel!.split('if ( sSum')[0]!.match(/texture2DCompare\(/g)).toHaveLength(5);
  const disk = pcfSoft(production).match(/const vec3 disk\[16\] = vec3\[16\]\(([^;]+)\);/)?.[1];
  const weights = Array.from(disk!.matchAll(/vec3\([^,]+, [^,]+, ([\d.]+)\)/g), tap => Number(tap[1]));
  expect(weights).toHaveLength(16);
  expect(weights.reduce((sum, weight) => sum + weight, 0)).toBeCloseTo(1, 7);
});

it('adds one comparison for the experimental mode and leaves the two shipped kernels intact', () => {
  const experiment = ablationChunk(production);
  const soft = pcfSoft(experiment);
  const overrides = soft.slice(soft.indexOf('if (shadowRadius < -15.0'), soft.indexOf('float ign'));
  expect(overrides).toContain('shadowRadius < -15.0 || b2ReceiverFilter > 1.5');
  expect(overrides).toContain('shadowRadius < 0.0 || b2ReceiverFilter > 0.5');
  expect(overrides.match(/texture2DCompare\(/g)).toHaveLength(5); // One nearest and four bilinear comparisons.
  expect(soft.slice(soft.indexOf('float ign'))).toBe(pcfSoft(production).slice(pcfSoft(production).indexOf('float ign')));
  expect(THREE.ShaderChunk.shadowmap_pars_fragment).toBe(production);
});
