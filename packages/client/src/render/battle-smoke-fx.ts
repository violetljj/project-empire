import * as THREE from 'three';
import type { GamePreferences } from '../app/game-preferences.js';

type ProjectileInk = THREE.MeshStandardMaterial | THREE.MeshBasicMaterial;
export const trailStrength: Record<GamePreferences['graphicsQuality'], number> =
  { low: .35, medium: .64, high: .88, ultra: 1 };

/** ProjectileVisuals sends the shared dart materials through this hook once. The arrow
 * encodes its translucent tail in vertex alpha; the bolt already has a separate tail
 * material. Gild just those surfaces in their existing draws, after the vision hook. */
export function gildProjectileTrail(material: ProjectileInk, strength: { value: number }): void {
  if (!material.transparent) return;
  const arrow = material instanceof THREE.MeshStandardMaterial;
  if (arrow && !material.vertexColors) return;
  const applyVision = material.onBeforeCompile;
  material.customProgramCacheKey = () => arrow ? 'field-gilt-arrow' : 'field-gilt-bolt';
  material.onBeforeCompile = (shader, renderer) => {
    applyVision.call(material, shader, renderer);
    shader.uniforms.trailStrength = strength;
    // The wide end coincides with the shaft; stretch only vertices aft of that point.
    const shoulder = arrow ? '.255' : '.40', originalLength = arrow ? '.29' : '.60';
    shader.vertexShader = 'uniform float trailStrength; varying float giltHeat;\n' +
      shader.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
        float tail = clamp((-position.y - ${shoulder}) / ${originalLength}, 0., 1.);
        giltHeat = -1.;
        if (${arrow ? 'color.a < .99' : 'true'}) {
          giltHeat = 1. - tail;
          transformed.y -= tail * trailStrength * ${arrow ? '.47' : '.54'};
          transformed.xz *= 1. + trailStrength * ${arrow ? '1.5' : '.22'};
        }`);
    shader.fragmentShader = 'uniform float trailStrength; varying float giltHeat;\n' +
      shader.fragmentShader.replace('#include <opaque_fragment>', `
        if (giltHeat >= 0.) {
          outgoingLight = mix(vec3(1.08,.36,.055), vec3(1.58,1.13,.48), giltHeat);
          diffuseColor.a = (.04 + .94 * giltHeat) * (.64 + .36 * trailStrength);
        }
        #include <opaque_fragment>`);
  };
}

/** One continuous, scalloped cloud with darker undersides. All puffs sharing it still
 * sort independently; the billows add shape and depth without child meshes. */
export function powderCloud(): THREE.BufferGeometry {
  const shape = new THREE.IcosahedronGeometry(1, 1);
  const p = shape.getAttribute('position');
  const colors = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const lobe = .15 + .031 * Math.cos(x * 5 + y * 3) * Math.cos(z * 5 - y * 2);
    p.setXYZ(i, x * lobe + .019 * y, y * lobe, z * lobe);
    const light = .72 + .23 * y - .07 * x;
    colors[i * 3] = light;
    colors[i * 3 + 1] = light * .97;
    colors[i * 3 + 2] = light * .94;
  }
  shape.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return shape;
}

/** A short white-hot throat blooms into a ragged amber jet. All rings share one mesh. */
export function muzzleFlame(): THREE.BufferGeometry {
  const rings = [[0, .032, 0xfff6c0], [.066, .078, 0xffd66f], [.16, .043, 0xffa13b],
    [.27, .028, 0xff7928], [.365, .003, 0xe9551b]] as const;
  const p: number[] = [], c: number[] = [], indices: number[] = [];
  const pigment = new THREE.Color();
  const sides = 8;
  for (let ring = 0; ring < rings.length; ring++) {
    const [y, radius, color] = rings[ring]!;
    pigment.setHex(color);
    for (let side = 0; side < sides; side++) {
      const angle = side / sides * Math.PI * 2;
      const scallop = side % 2 ? .72 : 1;
      p.push(Math.cos(angle) * radius * scallop, y * (side % 2 ? .92 : 1), Math.sin(angle) * radius * scallop);
      c.push(pigment.r, pigment.g, pigment.b);
      if (ring === 0) continue;
      const a = (ring - 1) * sides + side, b = (ring - 1) * sides + (side + 1) % sides;
      indices.push(a, a + sides, b, b, a + sides, b + sides);
    }
  }
  const shape = new THREE.BufferGeometry();
  shape.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  shape.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  shape.setIndex(indices);
  return shape;
}
