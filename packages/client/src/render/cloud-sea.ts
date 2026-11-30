import * as THREE from 'three';
import { CLOUD_SEA_GLSL, NOISE_GLSL } from './fog-shader.js';
import { fogPaletteUniforms } from './scene-palette.js';

/** Tiles of cloud sea beyond each board edge; the orthographic frustum never reaches its rim. */
const SEA_REACH = 220;
/** Beyond this distance outside the board the feathered mist is always fully opaque. */
const SOLID_FROM = 1.25;
/** How far the feathered mist creeps over the board's outer tiles. */
const FEATHER_IN = 2.4;
/** The feather band reaches this far outside the board, overlapping the solid ring so no seam can open. */
const FEATHER_OUT = 6;

/** A flat rectangular ring in XZ between two concentric half-extents. */
function rectRing(cx: number, cz: number, inX: number, inZ: number, outX: number, outZ: number): THREE.BufferGeometry {
  const xs = [cx - outX, cx - inX, cx + inX, cx + outX], zs = [cz - outZ, cz - inZ, cz + inZ, cz + outZ];
  const positions: number[] = [], indices: number[] = [];
  for (const z of zs) for (const x of xs) positions.push(x, 0, z);
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) {
    if (r === 1 && c === 1) continue; // The hole over the board.
    const a = r * 4 + c, b = a + 1, d = a + 4, e = d + 1;
    indices.push(a, d, b, b, d, e);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
}

function seaMaterial(width: number, height: number, feathered: boolean): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    name: feathered ? 'Cloud sea feather' : 'Cloud sea',
    transparent: feathered,
    depthWrite: !feathered,
    defines: feathered ? { FEATHERED: 1 } : {},
    uniforms: {
      uFogInkA: fogPaletteUniforms.uFogInkA,
      uFogInkB: fogPaletteUniforms.uFogInkB,
      uFogTime: fogPaletteUniforms.uFogTime,
      uBoard: { value: new THREE.Vector4(width / 2, height / 2, width / 2, height / 2) },
    },
    vertexShader: /* glsl */ `
      varying vec2 vGround;
      void main() {
        vec4 world = modelMatrix * vec4(position, 1.);
        vGround = world.xz;
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uFogInkA, uFogInkB;
      uniform float uFogTime;
      uniform vec4 uBoard;
      varying vec2 vGround;
      ${NOISE_GLSL}
      ${CLOUD_SEA_GLSL}
      void main() {
        // Signed distance to the board rectangle, positive outside.
        vec2 q = abs(vGround - uBoard.xy) - uBoard.zw;
        float d = length(max(q, 0.)) + min(max(q.x, q.y), 0.);
        float cover = 1.;
        #ifdef FEATHERED
          float tatter = .65 * fieldNoise(vGround * .42 + uFogTime * vec2(.045, .027))
                       + .35 * fieldNoise(vGround * 1.15 - uFogTime * vec2(.02, .05)) - .5;
          // Tattered wisps over the board's outer tiles; the tatter fades out at the border itself
          // so the mist is always opaque outside the board and no seam shows against the backdrop.
          cover = smoothstep(-${FEATHER_IN.toFixed(2)}, 0., d + 1.9 * tatter * (1. - smoothstep(-1.2, 0., d)));
          if (cover < .004) discard;
        #endif
        vec3 ink = cloudSeaInk(vGround);
        // Recede toward the horizon so the board stays the focal plane.
        ink *= mix(1., .66, smoothstep(10., 80., d));
        #ifndef TONE_MAPPING
          ink *= .17 + .37 * ink;
        #endif
        gl_FragColor = vec4(ink, cover);
      }`,
  });
}

/**
 * A drifting dawn cloud sea that swallows the board's cut edge. It shares the unexplored
 * shroud's ink, so unknown land, the map border and the world beyond read as one mist.
 * The far sea is opaque and writes depth, so it hides the cut regardless of draw order;
 * a narrow transparent band feathers it over the outer tiles of the board.
 * Presentation only: never pickable, never casts or receives shadows.
 */
export function createCloudSea(width: number, height: number, rimHeight: number): THREE.Group {
  const cx = width / 2, cz = height / 2;
  const solid = new THREE.Mesh(rectRing(cx, cz, cx + SOLID_FROM, cz + SOLID_FROM,
    cx + SEA_REACH, cz + SEA_REACH), seaMaterial(width, height, false));
  const feather = new THREE.Mesh(rectRing(cx, cz, Math.max(0, cx - FEATHER_IN), Math.max(0, cz - FEATHER_IN),
    cx + FEATHER_OUT, cz + FEATHER_OUT), seaMaterial(width, height, true));
  solid.name = 'Cloud sea';
  feather.name = 'Cloud sea feather';
  feather.renderOrder = 3;
  const sea = new THREE.Group();
  sea.name = 'Cloud sea';
  for (const mesh of [solid, feather]) {
    mesh.castShadow = mesh.receiveShadow = false;
    mesh.frustumCulled = false;
    mesh.raycast = () => {};
    sea.add(mesh);
  }
  sea.position.y = rimHeight;
  sea.updateMatrixWorld(true);
  return sea;
}

export function disposeCloudSea(sea: THREE.Group): void {
  for (const child of sea.children) {
    if (!(child instanceof THREE.Mesh)) continue;
    child.geometry.dispose();
    (child.material as THREE.Material).dispose();
  }
}
