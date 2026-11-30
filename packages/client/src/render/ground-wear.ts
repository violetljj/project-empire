import * as THREE from 'three';

/** The merged apron carries the stamp and its quarter turn in one float (turn * 8 + stamp). */
export type TownYardStyle = number;

function yardStamp(defId: string): number {
  switch (defId) {
    case 'town_center': return 1;
    case 'market': case 'caravanserai_palace': case 'neutral_market': case 'trade_waystation': return 2;
    case 'barracks': case 'mead_hall': return 3;
    case 'castle': return 4;
    case 'house': case 'mill': case 'lumber_camp': case 'blacksmith': return 5;
    case 'stone_wall': case 'palisade_wall': return 6;
    default: return 0;
  }
}

export function townYardStyle(defId: string, facingMilliDeg = 0): TownYardStyle {
  const stamp = yardStamp(defId);
  return stamp === 0 || stamp === 6 ? stamp
    : stamp + 8 * THREE.MathUtils.euclideanModulo(Math.round(facingMilliDeg / 90_000), 4);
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
    // Small patches of loam and washed-out gravel break the line of the wall.
    // Only the local +Z face carries the open approach, wheel ruts or parade lane.
    for (let i = 0; i < 8; i++) {
      const s = (random() - .5) * 73, lean = (random() - .5) * .55;
      stamp(s, 1 + random() * 3, 5 + random() * 7, 4 + random() * 5, lean, wet, .28);
      stamp(s + 2, 3 + random() * 6, 4 + random() * 6, 3 + random() * 4, lean, grit, .20);
    }
    if (side === 0 && style === 1) {
      // A village threshold branches into footpaths of individually set, uneven stepping stones.
      for (const bend of [-.64, .64]) {
        stamp(gate + bend * 8, 7, 5.5, 18, -bend * .65, earth, .7);
        for (let i = 0; i < 5; i++) {
          const t = 1 + 4.3 * i, s = gate + bend * t + (random() - .5) * 3;
          const lean = (random() - .5) * .72, w = 2.6 + random() * 1.6;
          stamp(s, t + .65, w + .2, 2.6, lean, wet, .62, true);
          stamp(s, t, w, 2.55, lean, flags[i % flags.length]!, .86, true);
        }
      }
    } else if (side === 0 && style === 4) {
      // Bonded rows of large sandstone setts fan out from the fortified gate.
      stamp(gate, 5, 28, 19, .10, earth, .72);
      for (let row = 0; row < 5; row++) {
        const chord = 22 - row * 1.85, drift = Math.sin(row * .72);
        for (let s = -chord; s <= chord; s += 7) {
          if (random() < .12) continue;
          const x = gate + s + drift + (row % 2) * 2.5, y = 1 + row * 3.65 + random() * 1.1;
          const w = 3.7 + random(), h = 1.85 + .65 * random();
          const lean = (random() - .5) * .45;
          stamp(x, y + .7, w + .4, h, lean, wet, .63, true);
          stamp(x, y, w, h, lean, flags[Math.floor(random() * flags.length)]!, .87, true);
        }
      }
    } else if (side === 0 && style === 2) {
      // A curving cart lane crosses the front of the stalls, with a darker furrow under each wheel.
      const span = 45;
      stamp(gate, 4, span, 23, .13, earth, .84);
      // The unloading space reaches the cart lane; its far side breaks into two uneven treads.
      stamp(gate + span*.24, 12, span*.41, 14, -.34, earth, .65);
      for (let s = -span; s < span; s += 2.6) {
        const phase = s * .048 + side;
        const t = 9 + Math.sin(phase) * 3.5 + .0032 * (s + 10) * (s + 10);
        const fade = Math.min(1, (span - Math.abs(s)) * .12);
        stamp(s, t, 4.8, 6.7, .16 * Math.cos(phase), earth, .43 * fade);
        for (const offset of [-3.6, 3.6]) {
          const tWheel = t + offset + .38 * random();
          stamp(s, tWheel + 1, 3.0, 1.7, .16 * Math.cos(phase), grit, .47 * fade);
          stamp(s, tWheel, 3.2, 1.05, .16 * Math.cos(phase), wet, (.53 + .27 * random()) * fade);
        }
      }
    } else if (side === 0) {
      // Compacted assembly lanes with two alternating tracks of heel marks.
      for (let lane = 0; lane < 3; lane++) {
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
  vec4 townWear(vec2 mark, vec2 halfFoot, float packedStyle) {
    float turn = floor(packedStyle / 8.);
    float style = packedStyle - 8.*turn;
    if (mod(turn, 2.) > .5) {
      mark = vec2(-mark.y,mark.x);
      halfFoot = halfFoot.yx;
    }
    if (turn > 1.5) mark = -mark;
    vec2 dist = abs(mark);
    if (style > 4.5) {
      vec2 q = dist - halfFoot + .12;
      float edge = length(max(q,0.)) + min(max(q.x,q.y),0.) - .12;
      float toe = 1.-smoothstep(-.07,.27,edge);
      if (style > 5.5) {
        // A narrow damp seam. Long runs of wall retain the surrounding turf.
        float pockets = .5+.5*sin(mark.x*6.3+mark.y*4.1);
        float bank = 1.-smoothstep(-.05,.34,edge+.052*(pockets-.5));
        return vec4(vec3(.32,.33,.26),1.)*((.18+.12*pockets)*bank);
      }
      // A worn doorstep fans out and bends slightly into the street on local +Z.
      float approach = mark.y-halfFoot.y;
      float breadth = mix(.32,.66,smoothstep(-.12,1.1,approach));
      float fan = (1.-smoothstep(.12,breadth,abs(mark.x - .16*approach)))
        * smoothstep(-.49,-.14,approach) * (1.-smoothstep(.68,1.32,approach));
      float wear = .25*toe + .78*fan*(1.-.25*toe);
      vec3 dirt = mix(vec3(.91,.83,.67),vec3(1.54,1.12,.85),fan);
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
