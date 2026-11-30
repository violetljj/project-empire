import * as THREE from 'three';
import type { MapTemplateDef } from '@empire/contracts';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';
import { waterPigments } from './cultural-palette.js';

/** Keep the unseasoned water program byte-for-byte on its original rendering path. */
export function setRiverFreeze(material: THREE.ShaderMaterial, factor: number, iceTiles: THREE.DataTexture | null = null): void {
  const frozen = factor > 0;
  if (frozen !== ('EMPIRE_ICE' in material.defines)) {
    if (frozen) material.defines.EMPIRE_ICE = 1;
    else delete material.defines.EMPIRE_ICE;
    material.needsUpdate = true;
  }
  material.uniforms.uFreezeFactor!.value = factor;
  material.uniforms.uIceTiles!.value = iceTiles;
}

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
  const pigments = waterPigments(biome);
  // Tint the submerged gravel toward jade, then lose its red component in the channel.
  const bedTint = new THREE.Color(.80, 1.08, 1.02), channelTint = new THREE.Color(.74, 1.06, 1.20);
  pigments.forEach((ink, index) => {
    ink.multiply(index < 2 ? bedTint : channelTint);
    // River water is a dark, slightly silty green-teal, never a pale poster cyan.
    const grey = .2126 * ink.r + .7152 * ink.g + .0722 * ink.b;
    ink.lerp(new THREE.Color(grey, grey, grey), .22).multiplyScalar(index < 2 ? .82 : .78);
  });
  const material = new THREE.ShaderMaterial({
    name: 'River water',
    defines,
    uniforms: {
      ...fogUniforms,
      uWaterPigment: { value: pigments },
      uTime: { value: 0 },
      uCoarseWater: { value: false },
      uFreezeFactor: { value: 0 },
      uIceTiles: { value: null },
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
      attribute float aBridgeShade;
      varying float vBridgeShade;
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
        vBridgeShade = aBridgeShade;
        vWater = aWater;
        vReflection = uReflectionProjection * world;
        vHalfSun = normalize(uSun + vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]));
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: /* glsl */ `
      ${fogGLSL}
      uniform float uTime, uReflectionStrength;
      uniform vec3 uWaterPigment[4];
      uniform sampler2D uBankReflection;
      uniform sampler2D uSkyReflection;
      uniform bool fullyVisible, uCoarseWater;
      varying float vBridgeShade;
      varying vec3 vHalfSun;
      #include <cube_uv_reflection_fragment>
      varying vec4 vReflection;
      varying vec3 vWater;
      varying vec2 vFlow;

      #ifdef EMPIRE_ICE
        uniform float uFreezeFactor;
        uniform sampler2D uIceTiles;
        vec3 icePigment(vec2 p, float bank, float slope, float pixel) {
          // Blunt polygons read as sheets of ice, with a thin white lip along
          // each fracture. Warp them so the cracks do not repeat like tiles.
          vec2 pattern = p * .64 + .29 * vec2(fieldNoise(p * .9), fieldNoise(p * 1.02 + 9.));
          vec2 cell = floor(pattern), xy = fract(pattern);
          float close = 20., far = 20., pigment = 0.;
          for (int z = -1; z <= 1; z++) {
            for (int x = -1; x <= 1; x++) {
              vec2 offset = vec2(float(x), float(z)), id = cell + offset;
              float seed = fieldHash(id);
              vec2 sampleAt = offset + .16 + .68 * vec2(seed, fieldHash(id + 7.19)) - xy;
              float dist = dot(sampleAt, sampleAt);
              if (dist < close) { far = close; close = dist; pigment = seed; }
              else far = min(far, dist);
            }
          }
          float seam = far - close;
          float frost = fieldNoise(p * 2.1 + 17.);
          float fissure = 1. - smoothstep(.005, .022 + .42 * pixel, seam);
          float cloudy = smoothstep(.23, .77, .78 * frost + .32 * bank);
          vec3 clearIce = mix(vec3(.19,.39,.47), vec3(.31,.54,.62), pigment);
          vec3 colour = mix(clearIce, vec3(.68,.81,.86), cloudy);
          colour += vec3(.32,.45,.52) * (fissure * .46 + slope * .35);
          return colour;
        }
      #endif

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
      void finishRiver(vec3 colour, float alpha, vec4 tile, vec4 vision) {
        gl_FragColor = vec4(colour, vision.x * alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        if (tile.r < .99) gl_FragColor.rgb = fieldFog(gl_FragColor.rgb,vision,1.);
      }
      vec3 reflectedBank(vec3 water, vec2 slope, float sightFade, float grazing, float deep) {
        if (sightFade > .01 && uReflectionStrength > .001) {
          vec2 uv = vReflection.xy / vReflection.w * .5 + .5;
          vec2 right = vec2(viewMatrix[0][0], viewMatrix[2][0]);
          vec2 up = vec2(viewMatrix[0][1], viewMatrix[2][1]);
          uv += vec2(dot(right,slope), -dot(up,slope)) * (.012 + .018*grazing);
          if (all(greaterThan(uv,vec2(0.))) && all(lessThan(uv,vec2(1.)))) {
            vec4 bank = texture2D(uBankReflection, uv);
            // Bilinear sampling at the margin mixes with transparent black.
            vec3 bankLight = bank.rgb / max(bank.a,.001);
            vec3 reflected = .26*water + .34*bankLight;
            water = mix(water, reflected, bank.a * uReflectionStrength * sightFade * (.38 + .31*grazing + .14*deep));
          }
        }
        return water;
      }

      // Keep the bank contour, moving warm glints and fog transition with one
      // noise field. No wave-packet loops, sky atlas lookup or Voronoi ice.
      void coarseRiver(vec2 p, vec4 tile, vec4 vision) {
        vec2 flow = normalize(vFlow + vec2(.0001,.0002));
        vec2 across = vec2(-flow.y,flow.x);
        float grain = fieldNoise(p*.28);
        // Anchor the phases in world space. Projecting absolute positions onto
        // a turning current stretches a small ripple into a stripe across the river.
        float crossWave = cos(dot(p,vec2(-2.3,3.1)) + 9.*grain - uTime*.47);
        float wave = sin(dot(p,vec2(5.7,4.2)) + 13.*grain + 1.7*crossWave - uTime*1.12);
        float d = max(0.,vWater.x), column = max(0.,vWater.z);
        float channel = smoothstep(.16,2.7,d);
        float deep = smoothstep(.04,.96,.71*vWater.y+.29*channel);
        vec3 bed = mix(uWaterPigment[0],uWaterPigment[1],grain);
        vec3 water = mix(bed,mix(uWaterPigment[2],uWaterPigment[3],grain),
                         smoothstep(.06,1.2,.42*channel+.75*deep+.14*column));
        vec2 slope = .030*wave*flow+.015*crossWave*across + .05*vec2(grain-.5, fieldNoise(p*.28+9.)-.5);
        float sky = clamp(1.-viewMatrix[1][2]+slope.y,.0,.8);
        water = mix(water, vec3(.40,.50,.60), sky*(.08+.22*deep)*vision.y);
        water = reflectedBank(water,slope,vision.y,sky,deep);
        // Long current-aligned slicks give the cheap path the same sense of flow.
        vec2 along = vec2(dot(p,flow), dot(p,across));
        float slickBand = fieldNoise(vec2(along.x*.28 - uTime*.22, along.y*1.9))*.65
                        + fieldNoise(vec2(along.x*.75 - uTime*.35, along.y*4.3) + 7.)*.35;
        water *= .92 + .14*slickBand;
        water = mix(water, vec3(.46,.52,.56), .10*smoothstep(.55,.85,slickBand)*channel*vision.y);
        float ridge = wave+.23*crossWave-.35;
        float aa = .12+.55*fwidth(ridge);
        float crest = (1.-smoothstep(.016,aa,abs(ridge)))*(.12/aa);
        float sun = max(0.,dot(normalize(vec3(4.*slope.x,1.,4.*slope.y)),vHalfSun));
        // Sparse drifting sparkles; a glint on every crest of one global sine prints parallel lines.
        float sparkle = smoothstep(.90,.985,fieldNoise((p - flow*uTime*.55)*8.5));
        float glint = sparkle*smoothstep(.48,.77,grain)*pow(sun,10.)*vision.y*.45;
        water += vec3(.010,.016,.019)*crest*(.45+.55*grain)*vision.y + vec3(1.45,1.24,.87)*glint;
        float rim = d+.045*wave+.21*(grain-.5)-.17;
        float foam = (1.-smoothstep(.012,.083+fwidth(rim),abs(rim)))*smoothstep(.42,.77,grain+.17*crossWave);
        water = mix(water,vec3(.66,.71,.66),.36*foam);
        water *= 1. - .48*vBridgeShade;
        float edge = smoothstep(.012,.25+.34*grain,d)*smoothstep(.015,.19,column);
        float alpha = edge*min(.98,.50+.36*channel+.20*deep+.30*foam+.25*glint);
        #ifdef EMPIRE_ICE
          float mask = uFreezeFactor*smoothstep(.36,.86,texture2D(uIceTiles,p*uTileSize).r);
          if (mask > .001) {
            vec2 fissure = abs(fract(vec2(dot(p,vec2(.61,.29)),dot(p,vec2(-.21,.84)))+.26*grain)-.5);
            float seam = min(fissure.x,fissure.y);
            float line = 1.-smoothstep(.003,.012+fwidth(seam),seam);
            vec3 ice = mix(vec3(.24,.45,.53),vec3(.68,.81,.86), smoothstep(.22,.83,grain+.20*(1.-channel)));
            water = mix(water,ice+.17*line,mask);
            alpha = mix(alpha,(.86+.10*(1.-channel))*smoothstep(.003,.052,column),mask);
          }
        #endif
        finishRiver(water,alpha,tile,vision);
      }
      void main() {
        vec2 p = vGround;
        vec4 tile = fullyVisible ? vec4(1.) : texture2D(uFogTex, (floor(p)+.5)*uTileSize);
        if (tile.g < .5) discard;
        vec4 vision = fieldVisibility(p,tile.r);
        if (vision.x < .001) discard;
        if (uCoarseWater) { coarseRiver(p, tile, vision); return; }
        vec2 flow = normalize(vFlow + vec2(.0001, .0002));
        vec2 across = vec2(-flow.y, flow.x);
        // Smoothly fade river specular, sky & bank reflections across the fog rim instead of tile-grid stairs.
        float sightFade = vision.y;
        float t = uTime;
        float sand = fieldNoise(p * 1.65 + 13.);
        float breadth = fieldNoise(p * .21);
        float d = max(0., vWater.x);
        float waterColumn = max(0., vWater.z);
        float edge = smoothstep(.012, .23 + .29*breadth + .07*sand, d);
        float channel = smoothstep(.18, 2.8, d);
        float deep = smoothstep(.02, .98, .71 * vWater.y + .29 * channel);
        float depth = smoothstep(.015,.19,waterColumn);
        float pixel = max(length(dFdx(p)), length(dFdy(p)));
        vec3 eye = vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]);
        #ifdef EMPIRE_ICE
          // Freeze traversable shallows and narrow river crossings. Filter the
          // boundary into the navigable channel instead of exposing tile edges.
          float iceMask = uFreezeFactor * smoothstep(.36, .86, texture2D(uIceTiles, p * uTileSize).r);
          float iceBank = 1. - smoothstep(.08, .63, d);
          float iceAlpha = (.86 + .10*iceBank) * smoothstep(.003,.052,waterColumn);
          vec3 ice = iceMask > .001 ? icePigment(p, iceBank, 1. - max(0., eye.y), pixel) : vec3(0.);
          if (iceMask > .995) {
            finishRiver(ice, iceAlpha, tile, vision);
            return;
          }
        #endif
        // One current-aligned packet field. A broad, fixed bend breaks the
        // secondary ripples into eddies without a second four-packet evaluation.
        vec2 slow = waveField(p, flow, t * 1.25, 2.9, 9.6);
        float crossPhase = dot(p,vec2(-5.1,6.8)) + 13.*breadth + 2.4*slow.x - t*.87;
        vec2 crossWave = vec2(sin(crossPhase), cos(crossPhase));
        #ifdef EMPIRE_ICE
          slow *= 1. - iceMask;
          crossWave *= 1. - iceMask;
        #endif
        float detail = 1. - smoothstep(.029, .11, pixel);
        // Mostly irregular, current-advected chop: a strong single-wavelength normal mirrors the
        // sky as evenly spaced bright lines, which reads as a printed pattern rather than water.
        vec2 drifted = p - flow * t * .55;
        vec2 chop = vec2(fieldNoise(drifted * 2.2) - fieldNoise(drifted * 2.2 + vec2(.37, 0.)),
                         fieldNoise(drifted * 2.2 + 5.3) - fieldNoise(drifted * 2.2 + vec2(5.3, 5.67)));
        vec2 swell = vec2(fieldNoise(drifted * .55 + 11.) - .5, fieldNoise(drifted * .55 + 23.) - .5);
        vec2 slope = flow * slow.y * .030 + across * crossWave.y * (.012*detail) + chop * (.20*detail) + swell * .05;
        vec3 normal = normalize(vec3(slope.x, 1., slope.y));
        float grazing = 1. - clamp(dot(eye, normal), 0., 1.);
        float fresnel = .025 + .88*pow(grazing, 5.);
        float slick = fieldNoise(p * .73 - flow * t * .072);
        // Pixel averaging widens a distant crest and reduces its intensity by
        // the same ratio, so a narrow glint cannot blink on and off while panning.
        float ridge = slow.x + .23 * crossWave.y - .34;
        float width = .13 + .48 * fwidth(ridge);
        float stroke = (1. - smoothstep(.02, width, abs(ridge))) * (.13 / width);
        float gust = smoothstep(.55,.85,slick);
        float crest = stroke * gust * smoothstep(.25,.72,sand + .15*crossWave.x);
        // A single small face of the capillary wave can catch the low sun while
        // the mean water normal still carries an undisturbed reflection of the sky.
        vec2 facetSlope = slope + .39 * slow.y * flow + .23 * crossWave.y * across;
        vec3 facetNormal = normalize(vec3(facetSlope.x, 1., facetSlope.y));
        float sunFacet = pow(max(dot(facetNormal, vHalfSun), 0.), 12.);
        // Sparse sun sparkles drifting with the current, not a lit line along every crest.
        float sparkle = smoothstep(.88, .985, fieldNoise(drifted * 8.5 + slow * .4));
        float glint = sightFade * sunFacet * sparkle * gust * detail * .55;

        // The pale bed shows through the thin green margin. Broken caustic
        // threads are strongest over the ford and die away in the blue trough.
        vec2 bed = p + .034 * (slow.x * flow + crossWave.y * across);
        float gravel = mix(breadth, sand, .58);
        float weave = slow.x + .73*crossWave.x;
        // Caustic threads break into short, drifting fragments; a continuous isoline reads as a contour map.
        float causticBreak = smoothstep(.70,.90,fieldNoise(bed*1.9 + flow*t*.18) * .7 + sand*.3);
        float caustic = (1.-smoothstep(.025,.12+fwidth(weave),abs(weave))) * causticBreak * detail
                      * (1.-smoothstep(.10,.70,channel+deep));
        vec3 shallows = mix(uWaterPigment[0], uWaterPigment[1], gravel);
        vec3 deepLight = mix(uWaterPigment[2], uWaterPigment[3], breadth);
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
        shallows += vec3(.030,.033,.019) * caustic;
        // The bed loses red first as the sightline travels through more water.
        float path = (.42*channel + 1.15*deep + .55*waterColumn + .12) / max(.38, eye.y);
        vec3 transmission = exp(-path * vec3(2.70,1.65,1.20));
        vec3 water = mix(deepLight, shallows, transmission);
        water += vec3(.002,.006,.008) * slow.x;
        // Current slicks: long, slowly advected bands of smoother water that mirror more sky.
        vec2 along = vec2(dot(p, flow), dot(p, across));
        float slickBand = fieldNoise(vec2(along.x*.28 - t*.22, along.y*1.9))*.65
                        + fieldNoise(vec2(along.x*.75 - t*.35, along.y*4.3) + 7.)*.35;
        float calm = smoothstep(.45,.80,slickBand) * channel;
        water *= .94 + .10*slickBand;

        if (sightFade > .01) {
          vec3 skyRay = reflect(-eye, normal);
          #ifdef ENVMAP_TYPE_CUBE_UV
            vec3 sky = textureCubeUV(uSkyReflection, skyRay, .25 + .17*(1.-detail)).rgb;
          #else
            vec3 sky = mix(vec3(.96,.83,.64), vec3(.17,.42,.85), smoothstep(.02,.90,skyRay.y));
          #endif
          // Natural water mirrors a softened, slightly grey sky; calm slicks mirror more of it.
          sky = mix(vec3(dot(sky, vec3(.2126,.7152,.0722))), sky, .62) * .86;
          float skyWeight = (fresnel * (.40 + .45*channel) + .05*channel + .04*deep + .10*calm*fresnel*4.) * sightFade;
          water = mix(water, sky, min(skyWeight, .62));
        }

        water = reflectedBank(water, slope, sightFade, grazing, deep);

        // Only small facets catch the sun; broad patches still reflect the cool sky.
        water += sightFade * vec3(.016,.024,.026)*crest*(1.-calm) + vec3(1.65,1.34,.89)*glint;
        // On a cut bank the submerged bed can meet the water inside the tile.
        // Follow that contour and break the swash into short uneven strokes.
        float shore = min(d, waterColumn * pixel / max(.001, fwidth(vWater.z)));
        float rim = shore + .045*slow.x + .20*(breadth-.5) + .08*(gravel-.5);
        float aa = max(.009, pixel * .72);
        float foam = (1.-smoothstep(.012,.087+aa,abs(rim-.17))) * smoothstep(.40,.76,sand+.17*crossWave.x);
        foam *= smoothstep(.012,.065,waterColumn) * (.47+.53*detail);
        water *= 1. - .18*(1.-smoothstep(.0,.45,d))*(1.-foam);
        water = mix(water, vec3(.66,.71,.66), foam * .42);
        water *= 1. - .48*vBridgeShade;
        float alpha = edge * depth * (.50 + .36*channel + .20*deep);
        alpha = clamp(alpha + edge*(.43*foam + .28*glint),0.,.98);
        #ifdef EMPIRE_ICE
          water = mix(water, ice, iceMask);
          alpha = mix(alpha, iceAlpha, iceMask);
        #endif
        finishRiver(water, alpha, tile, vision);
      }`,
  });
  // A river without a crossing uses the same program with a constant vertex input.
  Object.assign(material.defaultAttributeValues, { aBridgeShade: [0] });
  return material;
}
