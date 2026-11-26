import * as THREE from 'three';

/**
 * Three layers of the river read independently at RTS zoom: mineral colour
 * through the ford, moving sky on the channel, and short strokes against the bank.
 * Geometry owns the shoreline. Pigment and glints are indexed in world metres.
 */
export function createRiverMaterial(fogUniforms: Record<string, THREE.IUniform>, fogGLSL: string): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    name: 'River water',
    uniforms: {
      ...fogUniforms,
      uTime: { value: 0 },
      uBankReflection: { value: null },
      uReflectionProjection: { value: new THREE.Matrix4() },
      uReflectionStrength: { value: 0 },
    },
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      attribute vec3 aWater;
      attribute vec2 aFlow;
      uniform mat4 uReflectionProjection;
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
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: /* glsl */ `
      ${fogGLSL}
      uniform float uTime, uReflectionStrength;
      uniform sampler2D uBankReflection;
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
        vec4 vision = fieldVisibility(p);
        if (vision.x < .001) discard;
        vec2 flow = normalize(vFlow + vec2(.0001, .0002));
        vec2 across = vec2(-flow.y, flow.x);
        bool inSight = texture2D(uFogTex, (floor(p)+.5)*uTileSize).b > .99;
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
        vec2 current = .74 * slow + .26 * crossWave;
        float slick = fieldNoise(p * .73 - flow * t * .072);
        // Most of the surface is quiet. Only the up-sun edge of an occasional
        // wavelet carries a broken hairline, narrower than a painted roof tile.
        float ridge = slow.x + .23 * crossWave.y - .34;
        float aa = max(fwidth(ridge), .03);
        float stroke = 1. - smoothstep(.015, .066 + .62*aa, abs(ridge));
        float gust = smoothstep(.48,.77,slick) * smoothstep(.15,.78,slow.y);
        float brush = fieldNoise(p*2.7 + vec2(.3,-.4)*crossWave.x - flow*t*.12);
        float crest = stroke * gust * mix(.16, 1., smoothstep(.31,.67,brush));
        float silver = crest * smoothstep(.49,.82,crossWave.y) * smoothstep(.56,.77,slick);

        // The pale bed shows through the thin green margin. Broken caustic
        // threads are strongest over the ford and die away in the blue trough.
        vec2 bed = p + .034 * (slow.x * flow + crossWave.y * across);
        float gravel = fieldNoise(bed * 6.1) * .56 + fieldNoise(bed * 2.1) * .44;
        float c1 = sin(bed.x*8.9 + bed.y*4. + 2.1 * sin(bed.y*3.8-t*.46) + t*.41);
        float c2 = cos(bed.y*9.8 - bed.x*3.2 + 1.8 * sin(bed.x*4.4+t*.31) - t*.48);
        float caustic = (1. - smoothstep(.02,.20,abs(c1+c2*.84))) * (.35 + .65*sand);
        vec3 shallows = mix(vec3(.13,.227,.161), vec3(.29,.405,.277), gravel);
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
        float cobble = (1.-smoothstep(radius*.73,radius,pebble)) * smoothstep(.54,.72,sand);
        vec3 mineral = mix(vec3(.084,.118,.095), vec3(.40,.38,.267), smoothstep(-.10,.13,facet.y-facet.x));
        shallows = mix(shallows, mineral, cobble * .77);
        shallows += vec3(.045,.057,.032) * caustic;
        vec3 reach = mix(vec3(.043,.164,.151), vec3(.070,.215,.186), breadth);
        vec3 trough = mix(vec3(.018,.082,.096), vec3(.037,.133,.143), breadth);
        vec3 water = mix(shallows, reach, smoothstep(.1,1.5,d) * .78);
        water = mix(water, trough, deep * .92);
        float sky = fieldNoise(p*.39 - flow*t*.04);
        water += vec3(.009,.017,.018) * (sky-.5);
        water += vec3(.003,.005,.006) * (slow.x + .36*crossWave.y);

        if (inSight && uReflectionStrength > .001) {
          vec2 uv = vReflection.xy / vReflection.w * .5 + .5;
          uv += vec2(current.x * .0023, current.y * .0043);
          if (all(greaterThan(uv,vec2(0.))) && all(lessThan(uv,vec2(1.)))) {
            float silhouette = texture2D(uBankReflection,uv).a;
            water = mix(water, water * vec3(.36,.46,.47), silhouette * uReflectionStrength * .76);
          }
        }

        // Only small facets catch the sun; broad patches still reflect the cool sky.
        water += vec3(.084,.106,.098) * crest + vec3(.11,.105,.073) * silver;
        float grit = fieldNoise(p*5.9);
        float shoreBand = d + .028*sin(t*1.45 + p.x*2.4 + p.y*1.7) - .043*(grit-.5);
        float lace = (1.-smoothstep(.018,.082,abs(shoreBand - .165))) * smoothstep(.52,.78,sand);
        water = mix(water, vec3(.49,.52,.355), lace * .47);
        float alpha = edge * depth * mix(.42, .945, .72*deep + .28*channel);
        gl_FragColor = vec4(water, vision.x * clamp(alpha + .2*lace + .15*silver*edge,0.,.97));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        gl_FragColor.rgb = fieldFog(gl_FragColor.rgb,p);
      }`,
  });
}
