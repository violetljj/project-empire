import * as THREE from 'three';
import { FOG_GLSL, type TerrainRig } from './terrain-builder.js';
import { fogPaletteUniforms } from './scene-palette.js';
import { turfPigments } from './terrain-pigments.js';

/** Matte leaves need the seasonal sky and sun colors, but no BRDF, IBL or shadow-map taps. */
export function meadowMaterial(terrain: TerrainRig, time: THREE.IUniform<number>, width: number, height: number) {
  return new THREE.ShaderMaterial({
    name: 'Meadow blades',
    lights: true,
    side: THREE.DoubleSide,
    forceSinglePass: true,
    transparent: true,
    depthWrite: false,
    uniforms: {
      ...THREE.UniformsUtils.clone(THREE.UniformsLib.lights),
      ...fogPaletteUniforms,
      uTime: time, uFogTex: { value: terrain.fogTexture },
      uTileSize: { value: new THREE.Vector2(1 / width, 1 / height) }, fullyVisible: terrain.fullyVisible,
    },
    vertexShader: /* glsl */ `
      attribute float aTip, aBladeVar, aBloom, bladeHeight, woodland;
      attribute vec4 aTint;
      uniform float uTime;
      #if NUM_DIR_LIGHTS > 0
      struct DirectionalLight { vec3 direction; vec3 color; };
      uniform DirectionalLight directionalLights[NUM_DIR_LIGHTS];
      #endif
      #if NUM_HEMI_LIGHTS > 0
      struct HemisphereLight { vec3 direction; vec3 skyColor; vec3 groundColor; };
      uniform HemisphereLight hemisphereLights[NUM_HEMI_LIGHTS];
      #endif
      varying vec2 vGround;
      varying vec4 vLeaf;
      void main() {
        vec2 root = instanceMatrix[3].xz;
        float gust = sin(dot(root,vec2(.58,.34)) - uTime*1.18)
                   + .38*sin(dot(root,vec2(-.36,1.48)) - uTime*1.84);
        vec3 p = position;
        p.y *= bladeHeight * (1. - .24*woodland);
        vec4 world = instanceMatrix * vec4(p,1.);
        world.xz += aTip*aTip * (vec2(.056,.026)*gust*bladeHeight + vec2(.062,.025)*(1.-bladeHeight));
        vGround = world.xz;
        gl_Position = projectionMatrix * modelViewMatrix * world;

        vec3 n = normalize(normalMatrix * mat3(instanceMatrix) * normal);
        vec3 light = vec3(.18);
        #if NUM_DIR_LIGHTS > 0
        for (int i=0; i<NUM_DIR_LIGHTS; i++)
          light += .3183 * directionalLights[i].color * max(0., dot(n,directionalLights[i].direction));
        #endif
        #if NUM_HEMI_LIGHTS > 0
        for (int i=0; i<NUM_HEMI_LIGHTS; i++)
          light += .3183 * mix(hemisphereLights[i].groundColor,hemisphereLights[i].skyColor,
            .5 + .5*dot(n,hemisphereLights[i].direction));
        #endif
        // Instance tint already carries the local biome and baked slope warmth.
        float dry = smoothstep(.48,.90,aTint.r/max(.001,aTint.g)-.12*woodland);
        vec3 ink = mix(vec3(${turfPigments.moss.join(',')}),vec3(${turfPigments.straw.join(',')}),dry);
        vec3 leaf = mix(aTint.rgb,ink*(.40+3.65*dot(aTint.rgb,vec3(.2126,.7152,.0722))),.65);
        vec3 rootTone = leaf * mix(vec3(.94,.96,.93),vec3(.83,.89,.85),woodland*.65);
        vec3 tipTone = leaf*mix(vec3(1.06,1.11,1.04),vec3(1.18,1.14,1.01),dry);
        vec3 pigment = mix(rootTone,tipTone,aTip) * (1.+aBladeVar);
        pigment = mix(pigment,mix(vec3(.39,.36,.25),vec3(.41,.32,.14),dry),aBloom*aTint.a*.64);
        pigment += leaf*vec3(.12,.11,.07)*aTip*(.75+.16*gust)*(1.-.5*woodland);
        float alpha = smoothstep(0.,.25,aTip)*(1.-.16*aTip)*smoothstep(.05,.34,bladeHeight);
        vLeaf = vec4(pigment*light,.94*alpha);
      }`,
    fragmentShader: /* glsl */ `
      ${FOG_GLSL}
      uniform bool fullyVisible;
      varying vec4 vLeaf;
      void main() {
        if (vLeaf.a < .015) discard;
        vec4 cell = vec4(1.);
        if (!fullyVisible) {
          cell = texelFetch(uFogTex,ivec2(floor(vGround)),0);
          if (cell.g < .2) discard;
        }
        gl_FragColor = vLeaf;
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        if (cell.r < .99) {
          vec2 edge = texture2D(uFogTex,vGround*uTileSize).ba;
          float known = smoothstep(1.05,3.05,edge.y*5.);
          float lit = smoothstep(.1,.9,edge.x);
          gl_FragColor.rgb = fieldFog(gl_FragColor.rgb,vec4(known,lit,.5,1.),cell.b);
          gl_FragColor.a *= known*mix(.45,1.,cell.b);
        }
      }`,
  });
}
