import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';

type SectionInks = Record<'rock' | 'dirt' | 'deep_water', THREE.Color>;
export function sectionUniforms(ink?: SectionInks) {
  const beds = ink ? [ink.rock.clone().multiplyScalar(.36), ink.rock.clone().multiplyScalar(.76),
    ink.dirt.clone().multiplyScalar(.43), ink.dirt.clone().multiplyScalar(.83), ink.deep_water]
    : [new THREE.Color(.087,.10,.108), new THREE.Color(.181,.153,.116),
      new THREE.Color(.116,.065,.040), new THREE.Color(.232,.143,.084), new THREE.Color(.087,.214,.195)];
  return { uStrata: { value: beds } };
}

/** A single watertight strip down to a bevel. The upper rim shares the exact terrain vertices. */
export function buildMapSection(map: MapDocument, groundAt: (x: number, z: number) => number,
  waterAt: (x: number, z: number) => number, groundColors: Float32Array): THREE.BufferGeometry {
  const { width, height } = map;
  const positions: number[] = [], colors: number[] = [], soilDepth: number[] = [], indices: number[] = [];
  function column(x: number, z: number, wet: boolean) {
    const ground = groundAt(x, z);
    const top = wet ? Math.max(ground, waterAt(x, z)) : ground;
    const pigment = (z * (width + 1) + x) * 3;
    for (const y of [top, -1.37, -1.58]) {
      const inset = y === -1.58 ? .12 : 0;
      positions.push(x + (x === 0 ? inset : x === width ? -inset : 0), y,
        z + (z === 0 ? inset : z === height ? -inset : 0));
      colors.push(groundColors[pigment]!, groundColors[pigment + 1]!, groundColors[pigment + 2]!);
      soilDepth.push(ground - y);
    }
  }
  function edge(ax: number, az: number, bx: number, bz: number, tile: number) {
    const first = soilDepth.length;
    const wet = map.terrain[tile] === 'deep_water' || map.terrain[tile] === 'shallow_water';
    column(ax, az, wet);
    column(bx, bz, wet);
    for (let i = first; i < first + 2; i++) indices.push(i, i + 3, i + 1, i + 1, i + 3, i + 4);
  }
  for (let x = 0; x < width; x++) {
    edge(x, 0, x + 1, 0, x);
    edge(x + 1, height, x, height, (height - 1) * width + x);
  }
  for (let z = 0; z < height; z++) {
    edge(width, z, width, z + 1, z * width + width - 1);
    edge(0, z + 1, 0, z, z * width);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  geometry.setAttribute('aSoilDepth', new THREE.Float32BufferAttribute(soilDepth, 1));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

// The organic horizons follow the land surface. Mineral beds and intersecting joints
// are drawn in world elevation, so a hill exposes more rock, not a stretched texture.
export const sectionPigment = /* glsl */ `
  float s = vGround.x + vGround.y;
  float y = vSection.x, below = vSection.y;
  vec2 cut = vec2(s, y);
  float drift = fieldNoise(vec2(s*.31, 3.8));
  float fold = fieldNoise(cut*vec2(.52,.48) + vec2(5.1,2.3));
  float fleck = fieldNoise(cut*vec2(3.7,4.9));
  float skin = below-.11-(fleck-.5)*.13;
  float bedrock = smoothstep(.50,.87,below+(drift-.5)*.66+(fleck-.5)*.19);

  // Sediment lenses swell and pinch out along the cut rather than circling the board.
  float bed = y*(1.18+.20*drift)+s*.07+1.62*(fold-.5)+1.07*drift+.11*fleck;
  float band = fract(bed)-.5;
  float lens = fieldNoise(vec2(s*.62 + .27*floor(bed), floor(bed)*2.1+13.2));
  float width = .05+.27*lens;
  float lamina = (1.-smoothstep(.018,width,abs(band))) * smoothstep(.21,.71,lens);
  float mineral = fieldNoise(cut*vec2(1.41,2.13)+vec2(2.8,4.7)*fold);
  vec3 shale = mix(uStrata[0], uStrata[1], .69*mineral+.31*drift);
  shale += vec3(.041,.034,.022)*lamina + (fleck-.5)*vec3(.030,.027,.021);

  // Short, differently inclined joint segments; the tapered ends die inside each patch.
  vec2 panel = cut*vec2(.72,1.23);
  float faultSeed = fieldHash(floor(panel)+9.6);
  vec2 jointUV = fract(panel)-.5-(fract(faultSeed*vec2(12.31,27.79))-.5)*.15;
  float split = jointUV.x + jointUV.y*(1.47*faultSeed-.68) + .065*(fleck-.5);
  float span = .15+.19*faultSeed;
  float ends = (1.-smoothstep(span*.46,span,abs(jointUV.y)))*smoothstep(.34,.73,faultSeed);
  float aa = .55*max(fwidth(panel.x),fwidth(panel.y));
  float joint = (1.-smoothstep(.004,.015+aa,abs(split)))*ends;
  float lip = (1.-smoothstep(.004,.021+aa,abs(split-.019)))*ends;
  shale = shale*(1.-.21*joint) + vec3(.019,.019,.016)*lip;

  vec2 lattice = cut*vec2(5.2,7.4);
  float seed = fieldHash(floor(lattice));
  vec2 chip = fract(lattice) - (.25 + .50*fract(seed*vec2(9.27,27.61)));
  float radius = length(chip*vec2(.85,1.32));
  float grainSize = .077+.095*fract(seed*17.9);
  float grit = (1.-smoothstep(grainSize*.50,grainSize+fwidth(radius),radius)) * smoothstep(.38,.76,seed);
  vec3 earth = mix(uStrata[2], uStrata[3], .35*fold+.65*fleck);
  earth = mix(earth, mix(vec3(.13,.093,.066),vec3(.25,.194,.129),seed), .67*grit);
  vec3 cap = vColor.rgb * (.85+.23*fleck);
  diffuseColor.rgb = mix(mix(cap, earth, smoothstep(-.047,.043,skin)), shale, bedrock);
  diffuseColor.rgb = mix(diffuseColor.rgb, uStrata[4], smoothstep(.005,.13,-below));
  float cutRelief = mix(.005*grit-.006*smoothstep(-.047,.043,skin),
    .009*lamina + .007*mineral - .005*joint, bedrock);
`;

export const sectionNormal = /* glsl */ `
  vec3 du = dFdx(-vViewPosition), dv = dFdy(-vViewPosition);
  vec3 sAxis = cross(dv, normal), tAxis = cross(normal, du);
  float area = dot(du,sAxis);
  vec3 grad = dFdx(cutRelief)*sAxis + dFdy(cutRelief)*tAxis;
  normal = normalize(abs(area)*normal - sign(area)*grad);
`;
