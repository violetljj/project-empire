import * as THREE from 'three';
import type { MapTemplateDef } from '@empire/contracts';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';

/**
 * Three layers of the river read independently at RTS zoom: mineral colour
 * through the ford, moving sky on the channel, and short strokes against the bank.
 * Geometry owns the shoreline. Pigment and glints are indexed in world metres.
 */
export function createRiverMaterial(
  fogUniforms: Record<string, THREE.IUniform>, fogGLSL: string, environment?: THREE.Texture | null,
  biome?: MapTemplateDef['biome'],
): THREE.ShaderMaterial {
  const sky = environment?.mapping === THREE.CubeUVReflectionMapping ? environment : null;
  const atlas = sky?.image as { width: number; height: number } | undefined;
  const defines: Record<string, number | string> = atlas ? {
    ENVMAP_TYPE_CUBE_UV: 1, CUBEUV_TEXEL_WIDTH: 1 / atlas.width, CUBEUV_TEXEL_HEIGHT: 1 / atlas.height,
    CUBEUV_MAX_MIP: (Math.log2(atlas.height) - 2).toFixed(1),
  } : {};
  if (biome === 'archipelago') defines.ISLAND_SEA = 1;
  if (biome === 'mineral_crater') defines.CRATER_POOL = 1;
  return new THREE.ShaderMaterial({
    name: 'River water',
    defines,
    uniforms: {
      ...fogUniforms,
      uTime: { value: 0 },
      uBankReflection: { value: null },
      uReflectionProjection: { value: new THREE.Matrix4() },
      uReflectionStrength: { value: 0 },
      uSkyReflection: { value: sky },
      uSun: { value: BATTLE_SUN_OFFSET.clone().normalize() },
    },
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      attribute vec3 aWater;
      attribute vec2 aFlow;
      uniform mat4 uReflectionProjection;
      uniform vec3 uSun;
      varying vec3 vHalfSun;
      varying vec4 vReflection;
      varying vec3 vWater;
      varying vec2 vFlow;
      varying vec2 vGround;
      void main() {
        vec4 world = modelMatrix * vec4(position, 1.);
        vGround = world.xz;
        vFlow = aFlow;
        vWater = aWater;
        vReflection = uReflectionProjection * world;
        vHalfSun = normalize(uSun + vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]));
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: /* glsl */ `
      ${fogGLSL}
      uniform float uTime, uReflectionStrength;
      uniform sampler2D uBankReflection;
      uniform sampler2D uSkyReflection;
      uniform bool fullyVisible;
      varying vec3 vHalfSun;
      #include <cube_uv_reflection_fragment>
      varying vec4 vReflection;
      varying vec3 vWater;
      varying vec2 vFlow;

      // Blend four locally oriented wave packets. Using distance from each
      // packet's centre keeps the wavelength stable as a winding channel turns.
      vec2 waveField(vec2 p, vec2 flow, float time, float scale, float frequency) {
        vec2 at = p / scale, cell = floor(at), f = fract(at);
        vec2 ease = f * f * (3. - 2. * f);
        vec2 waves = vec2(0.);
        for (int j = 0; j < 2; ++j) {
          for (int i = 0; i < 2; ++i) {
            vec2 id = vec2(float(i), float(j));
            vec2 d = (f - id) * scale;
            float seed = fieldHash(cell + id);
            vec2 dir = normalize(flow + (seed - .5) * .72 * vec2(-flow.y, flow.x));
            float phase = dot(d, dir) * frequency * (.73 + .55*seed) + seed * 31. - time * (1. + seed * .26);
            phase += .7 * sin(dot(d, vec2(-dir.y, dir.x)) * 1.8 + seed * 12.);
            vec2 weight = mix(1. - ease, ease, id);
            waves += vec2(sin(phase), cos(phase)) * weight.x * weight.y;
          }
        }
        return waves;
      }
      void main() {
        vec2 p = vGround;
        vec4 tile = fullyVisible ? vec4(1.) : texture2D(uFogTex, (floor(p)+.5)*uTileSize);
        if (tile.g < .5) discard;
        vec4 vision = fieldVisibility(p,tile.r);
        if (vision.x < .001) discard;
        vec2 flow = normalize(vFlow + vec2(.0001, .0002));
        vec2 across = vec2(-flow.y, flow.x);
        bool inSight = tile.b > .99;
        float t = inSight ? uTime : 0.;
        float sand = fieldNoise(p * 1.65 + 13.);
        float breadth = fieldNoise(p * .42);
        float d = max(0., vWater.x);
        float waterColumn = max(0., vWater.z);
        float edge = smoothstep(.014, .34, d + (sand-.5)*.09);
        float channel = smoothstep(.18, 2.8, d);
        float deep = smoothstep(.02, .98, .71 * vWater.y + .29 * channel);
        float depth = smoothstep(.015,.19,waterColumn);
        vec2 slow = waveField(p, flow, t * 1.42, 2.35, 14.2);
        vec2 crossWave = waveField(p + 8.7, normalize(.49 * flow + .87 * across), t * 1.06, 1.45, 19.5);
        float pixel = max(length(dFdx(p)), length(dFdy(p)));
        float detail = 1. - smoothstep(.045, .13, pixel);
        vec2 slope = flow * slow.y * .105 + across * crossWave.y * (.058*detail);
        vec3 normal = normalize(vec3(slope.x, 1., slope.y));
        vec3 eye = vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]);
        float grazing = 1. - clamp(dot(eye, normal), 0., 1.);
        float fresnel = .025 + .88*pow(grazing, 5.);
        float slick = fieldNoise(p * .73 - flow * t * .072);
        // Pixel averaging widens a distant crest and reduces its intensity by
        // the same ratio, so a narrow glint cannot blink on and off while panning.
        float ridge = slow.x + .23 * crossWave.y - .34;
        float width = .13 + .48 * fwidth(ridge);
        float stroke = (1. - smoothstep(.02, width, abs(ridge))) * (.13 / width);
        float gust = smoothstep(.39,.74,slick);
        float brush = fieldNoise(p*2.7 + vec2(.3,-.4)*crossWave.x - flow*t*.12);
        float crest = stroke * gust * smoothstep(.24,.67,brush);
        // A single small face of the capillary wave can catch the low sun while
        // the mean water normal still carries an undisturbed reflection of the sky.
        vec2 facetSlope = slope + .39 * slow.y * flow + .35 * crossWave.y * across;
        vec3 facetNormal = normalize(vec3(facetSlope.x, 1., facetSlope.y));
        float sunFacet = pow(max(dot(facetNormal, vHalfSun), 0.), 12.);
        float glint = inSight ? sunFacet * crest * detail : 0.;

        // The pale bed shows through the thin green margin. Broken caustic
        // threads are strongest over the ford and die away in the blue trough.
        vec2 bed = p + .034 * (slow.x * flow + crossWave.y * across);
        float gravel = fieldNoise(bed * 6.1) * .56 + fieldNoise(bed * 2.1) * .44;
        float c1 = sin(bed.x*8.9 + bed.y*4. + 2.1 * sin(bed.y*3.8-t*.46) + t*.41);
        float c2 = cos(bed.y*9.8 - bed.x*3.2 + 1.8 * sin(bed.x*4.4+t*.31) - t*.48);
        float weave = c1+c2*.84;
        float caustic = (1.-smoothstep(.025,.12+fwidth(weave),abs(weave))) * (.35+.65*sand) * detail;
        #ifdef ISLAND_SEA
          vec3 shallows = mix(vec3(.12,.41,.38), vec3(.54,.67,.48), gravel);
          vec3 deepLight = mix(vec3(.012,.086,.205), vec3(.026,.174,.252), breadth);
        #elif defined(CRATER_POOL)
          vec3 shallows = mix(vec3(.11,.13,.095), vec3(.37,.29,.18), gravel);
          vec3 deepLight = mix(vec3(.043,.077,.083), vec3(.073,.123,.119), breadth);
        #else
          vec3 shallows = mix(vec3(.107,.223,.153), vec3(.35,.407,.241), gravel);
          vec3 deepLight = mix(vec3(.017,.115,.140), vec3(.029,.173,.176), breadth);
        #endif
        // A few rounded stones beneath the surface anchor the refraction. Their
        // muted upper facets remain readable between caustics at close zoom.
        vec2 gravelGrid = bed * 3.7;
        vec2 pebbleId = floor(gravelGrid);
        float seed = fieldHash(pebbleId);
        vec2 centre = vec2(.28 + .44*seed, .28 + .44*fieldHash(pebbleId+5.4));
        vec2 facet = fract(gravelGrid) - centre;
        facet.x += .32 * facet.y;
        float pebble = length(facet * vec2(1.,1.42));
        float radius = .09 + .19*seed;
        float footprint = max(.012, pixel * 3.7);
        float cobble = (1.-smoothstep(radius-footprint,radius+footprint,pebble)) * smoothstep(.41,.68,sand);
        float crown = smoothstep(-.10,.13,facet.y-facet.x) * (1.-.42*smoothstep(0.,radius,pebble));
        vec3 mineral = mix(vec3(.068,.099,.087), vec3(.55,.50,.37), crown);
        shallows = mix(shallows, mineral, cobble * detail);
        shallows += vec3(.115,.123,.067) * caustic;
        // The bed loses red first as the sightline travels through more water.
        float path = (.22*channel + .92*deep + .28*waterColumn) / max(.38, eye.y);
        vec3 transmission = exp(-path * vec3(2.55,1.50,.91));
        vec3 water = mix(deepLight, shallows, transmission);
        water += vec3(.002,.006,.008) * slow.x;

        if (inSight) {
          vec3 skyRay = reflect(-eye, normal);
          #ifdef ENVMAP_TYPE_CUBE_UV
            vec3 sky = textureCubeUV(uSkyReflection, skyRay, .25 + .17*(1.-detail)).rgb;
          #else
            vec3 sky = mix(vec3(.96,.83,.64), vec3(.17,.42,.85), smoothstep(.02,.90,skyRay.y));
          #endif
          float skyWeight = fresnel * (.48 + .52*channel) + .07*channel + .055*deep;
          water = mix(water, sky, skyWeight);
        }

        if (inSight && uReflectionStrength > .001) {
          vec2 uv = vReflection.xy / vReflection.w * .5 + .5;
          vec2 right = vec2(viewMatrix[0][0], viewMatrix[2][0]);
          vec2 up = vec2(viewMatrix[0][1], viewMatrix[2][1]);
          uv += vec2(dot(right,slope), -dot(up,slope)) * (.012 + .018*grazing);
          if (all(greaterThan(uv,vec2(0.))) && all(lessThan(uv,vec2(1.)))) {
            vec4 bank = texture2D(uBankReflection, uv);
            // Bilinear sampling at the margin mixes with transparent black.
            vec3 bankLight = bank.rgb / max(bank.a,.001);
            vec3 reflected = .26*water + .34*bankLight;
            water = mix(water, reflected, bank.a * uReflectionStrength * (.38 + .31*grazing + .14*deep));
          }
        }

        // Only small facets catch the sun; broad patches still reflect the cool sky.
        water += vec3(.046,.074,.070)*crest + vec3(1.95,1.35,.63)*glint;
        // On a cut bank the submerged bed can meet the water inside the tile.
        // Follow that contour and break the swash into short uneven strokes.
        float shore = min(d, waterColumn * pixel / max(.001, fwidth(vWater.z)));
        float rim = shore + .035 * slow.x + .076 * (gravel-.5);
        float aa = max(.009, pixel * .72);
        float foam = (1.-smoothstep(.012,.039+aa,abs(rim-.15))) * smoothstep(.36,.67,sand+.13*crossWave.x);
        foam += .36 * (1.-smoothstep(.008,.029+aa,abs(rim-.29))) * smoothstep(.53,.78,brush);
        foam *= smoothstep(.012,.065,waterColumn) * (.47+.53*detail);
        water = mix(water, vec3(.72,.79,.70), min(.85, foam * .81));
        float alpha = edge * depth * (.26 + .42*channel + .30*deep);
        gl_FragColor = vec4(water, vision.x * clamp(alpha + edge*(.43*foam + .28*glint),0.,.98));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        if (tile.r < .99) gl_FragColor.rgb = fieldFog(gl_FragColor.rgb,vision,1.);
      }`,
  });
}
