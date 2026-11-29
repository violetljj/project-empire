import * as THREE from 'three';

/** Four atlas stamps and a soft working yard. Zero selects the ordinary soil apron. */
export type TownYardStyle = 0 | 1 | 2 | 3 | 4 | 5;

export function townYardStyle(defId: string): TownYardStyle {
  switch (defId) {
    case 'town_center': return 1;
    case 'market': case 'caravanserai_palace': case 'neutral_market': case 'trade_waystation': return 2;
    case 'barracks': case 'mead_hall': return 3;
    case 'castle': return 4;
    case 'house': case 'mill': case 'lumber_camp': return 5;
    default: return 0;
  }
}

const tile = 128, size = tile * 2;
/** Two periodic scales of soil grain, baked once for the whole town. */
export function createSoilGrain(): THREE.DataTexture {
  const side = 128, pixels = new Uint8Array(side * side * 2);
  for (const [channel, period] of [16, 64].entries()) {
    const hash = (x: number, y: number) => {
      const v = Math.imul((x % period) + 137 * (y % period) + 17, 0x45d9f3b);
      return (Math.imul(v ^ (v >>> 16), 0x45d9f3b) >>> 24);
    };
    for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) {
      const u = (x + .5) * period / side, v = (y + .5) * period / side;
      const a = Math.floor(u), b = Math.floor(v);
      const fx = THREE.MathUtils.smoothstep(u-a,0,1), fy = THREE.MathUtils.smoothstep(v-b,0,1);
      const upper = THREE.MathUtils.lerp(hash(a,b),hash(a+1,b),fx);
      const lower = THREE.MathUtils.lerp(hash(a,b+1),hash(a+1,b+1),fx);
      pixels[2*(y*side+x)+channel] = Math.round(THREE.MathUtils.lerp(upper,lower,fy));
    }
  }
  const tex = new THREE.DataTexture(pixels, side, side, THREE.RGFormat);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = tex.needsUpdate = true;
  return tex;
}
// Linear filter multipliers. The terrain underneath supplies the grain, light and shadows.
type Pigment = readonly [number, number, number];
const earth: Pigment = [1.63, 1.05, .74], wet: Pigment = [.90, .77, .62];
const grit: Pigment = [1.55, 1.23, .98], moss: Pigment = [.86, .92, .65];
const flags: readonly Pigment[] = [[1.44, 1.19, .94], [1.23, 1.10, .90], [1.50, 1.31, 1.09]];

function paintYard(pixels: Uint8Array, style: number): void {
  const x0 = ((style - 1) % 2) * tile, y0 = Math.floor((style - 1) / 2) * tile;
  let seed = style * 331, side = 0;
  function random(): number {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }

  // s runs along a facade, t projects out over the verge. Each facade has its own pattern.
  function stamp(s: number, t: number, rx: number, ry: number, tilt: number, ink: Pigment,
    strength: number, stone = false): void {
    const radial = 38 + t;
    const cx = 64 + [s, -radial, -s, radial][side]!;
    const cy = 64 + [radial, s, -radial, -s][side]!;
    const angle = tilt + side * Math.PI / 2, cos = Math.cos(angle), sin = Math.sin(angle);
    const ex = Math.abs(rx * cos) + Math.abs(ry * sin), ey = Math.abs(rx * sin) + Math.abs(ry * cos);
    const minX = Math.max(2, Math.floor(cx - ex)), maxX = Math.min(tile - 3, Math.ceil(cx + ex));
    const minY = Math.max(2, Math.floor(cy - ey)), maxY = Math.min(tile - 3, Math.ceil(cy + ey));
    for (let y = minY; y <= maxY; y++) {
      for (let x = minX; x <= maxX; x++) {
        const dx = x + .5 - cx, dy = y + .5 - cy;
        const u = Math.abs((dx * cos + dy * sin) / rx), v = Math.abs((dy * cos - dx * sin) / ry);
        const d = stone ? Math.max(u, v, .68 * u + .72 * v) : u * u + v * v;
        const cover = Math.min(1, Math.max(0, (1 - d) * (stone ? 3.8 : 1.55)));
        if (!cover) continue;
        const a = cover * strength, i = 4 * ((y + y0) * size + x + x0);
        for (let k = 0; k < 3; k++)
          pixels[i + k] = Math.round(pixels[i + k]! * (1 - a) + 127.5 * a * ink[k]!);
        pixels[i + 3] = Math.round(pixels[i + 3]! * (1 - a) + 255 * a);
      }
    }
  }

  for (side = 0; side < 4; side++) {
    const gate = (random() - .5) * 24;
    if (style === 1) {
      // A village threshold branches into footpaths of individually set, uneven stepping stones.
      const branches = side === 0 ? 2 : 1, length = side % 2 ? 3 : 5;
      for (let branch = 0; branch < branches; branch++) {
        const bend = (branch % 2 ? -1 : 1) * (side % 2 ? .19 : .64);
        stamp(gate + bend * 8, 7, 5.5, 18, -bend * .65, earth, .7);
        for (let i = 0; i < length; i++) {
          const t = 1 + 4.3 * i, s = gate + bend * t + (random() - .5) * 3;
          const lean = (random() - .5) * .72, w = 2.6 + random() * 1.6;
          stamp(s, t + .65, w + .2, 2.6, lean, wet, .62, true);
          stamp(s, t, w, 2.55, lean, flags[i % flags.length]!, .86, true);
        }
      }
    } else if (style === 4) {
      // Bonded rows of large sandstone setts fan out from the fortified gate.
      const wide = side % 2 === 0, breadth = wide ? 22 : 11;
      stamp(gate, 5, breadth + 6, wide ? 19 : 11, .10, earth, .72);
      for (let row = 0; row < (wide ? 5 : 3); row++) {
        const chord = breadth - row * 1.85, drift = Math.sin(row * .72 + side);
        for (let s = -chord; s <= chord; s += 7) {
          if (random() < .12) continue;
          const x = gate + s + drift + (row % 2) * 2.5, y = 1 + row * 3.65 + random() * 1.1;
          const w = 3.7 + random(), h = 1.85 + .65 * random();
          const lean = (random() - .5) * .45;
          stamp(x, y + .7, w + .4, h, lean, wet, .63, true);
          stamp(x, y, w, h, lean, flags[Math.floor(random() * flags.length)]!, .87, true);
        }
      }
    } else if (style === 2) {
      // A curving cart lane crosses the front of the stalls, with a darker furrow under each wheel.
      const span = side % 2 === 0 ? 45 : 27;
      stamp(gate, 4, span, 23, .13, earth, .84);
      // The unloading space reaches the cart lane; its far side breaks into two uneven treads.
      stamp(gate + span*.24, 12, span*.41, 14, -.34, earth, .65);
      for (let s = -span; s < span; s += 2.6) {
        const phase = s * .048 + side;
        const t = 9 + Math.sin(phase) * 3.5 + (side === 0 ? .0032 * (s + 10) * (s + 10) : 0);
        const fade = Math.min(1, (span - Math.abs(s)) * .12);
        stamp(s, t, 4.8, 6.7, .16 * Math.cos(phase), earth, .43 * fade);
        for (const offset of [-3.6, 3.6]) {
          const tWheel = t + offset + .38 * random();
          stamp(s, tWheel + 1, 3.0, 1.7, .16 * Math.cos(phase), grit, .47 * fade);
          stamp(s, tWheel, 3.2, 1.05, .16 * Math.cos(phase), wet, (.53 + .27 * random()) * fade);
        }
      }
    } else {
      // Compacted assembly lanes with two alternating tracks of heel marks.
      for (let lane = 0; lane < (side % 2 === 0 ? 3 : 1); lane++) {
        const start = gate - 12 + lane * 12, lean = (random() - .5) * .35;
        stamp(start, 6, 5.6, 17, -lean, earth, .68);
        for (let step = 0; step < 5; step++) {
          const t = 1 + step * 3.9, s = start + t * lean + (step % 2 ? -1.5 : 1.5);
          stamp(s, t, 1.3, 2.2, -lean, wet, .51 + .26 * random());
        }
      }
    }
    // Gravel and lichen break the verge into grass. Keep plenty of untouched ground between stones.
    for (let i = 0; i < 23; i++) {
      const s = (random() - .5) * 78, t = random() * 15;
      stamp(s, t, 1 + random() * 1.4, .8 + random(), random(), i % 3 ? grit : moss, .48);
    }
  }
}

/** Premultiplied RGBA avoids dark halos in the mip chain, including at low zoom. */
export function createTownWearAtlas(): THREE.DataTexture {
  const pixels = new Uint8Array(size * size * 4);
  for (let style = 1; style <= 4; style++) paintYard(pixels, style);
  const atlas = new THREE.DataTexture(pixels, size, size, THREE.RGBAFormat);
  atlas.name = 'Town threshold wear';
  atlas.generateMipmaps = true;
  atlas.minFilter = THREE.LinearMipmapLinearFilter;
  atlas.magFilter = THREE.LinearFilter;
  atlas.needsUpdate = true;
  return atlas;
}

export const groundWearGLSL = /* glsl */ `
  uniform sampler2D uTownAtlas;
  uniform float uTownDetail;
  vec4 townWear(vec2 mark, vec2 halfFoot, float style) {
    vec2 dist = abs(mark);
    if (style > 4.5) {
      // Broad threshold fans taper sideways into grass. The street batch carries
      // the front doorstep onward to the actual cart road, using the building yaw.
      vec2 outside = dist-halfFoot;
      float along = outside.x > outside.y ? mark.y/halfFoot.y : mark.x/halfFoot.x;
      float fan = 1.-smoothstep(.10,1.04,abs(along+.16*sin(4.1*along+outside.y)));
      float reach = mix(.12,1.32,fan);
      float edge = length(max(outside,0.)) + min(max(outside.x,outside.y),0.);
      float wear = (.40+.46*fan)*(1.-smoothstep(-.18,reach,edge));
      vec3 dirt = mix(vec3(1.20,.83,.67),vec3(1.65,1.10,.78),smoothstep(-.10,1.07,edge));
      return vec4(.5*dirt*wear,wear);
    }
    vec2 extent = min(dist / max(halfFoot, vec2(.03)), 1.) * .594
      + clamp((dist - halfFoot) / 1.35, 0., 1.) * .406;
    vec2 uv = .5 + .5 * sign(mark) * extent;
    float slot = floor(style + .5) - 1.;
    vec2 cell = vec2(mod(slot, 2.), floor(slot / 2.));
    return texture2D(uTownAtlas, (cell + (uv * 127. + .5) / 128.) * .5);
  }
`;
