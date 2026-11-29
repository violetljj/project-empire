import * as THREE from 'three';
import { FOG_GLSL, type TerrainRig } from './terrain-builder.js';
import { fogPaletteUniforms } from './scene-palette.js';
import { turfPaintGLSL } from './terrain-pigments.js';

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
      ${turfPaintGLSL}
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
        // aTint stores the terrain's interpolated slope warmth as a red/green pigment shift.
        float warmth = smoothstep(.55,.83, aTint.r / max(.001,aTint.g));
        vec3 leaf = turfPaint(aTint.rgb, warmth, woodland);
        // At overview scale each tip covers a fraction of a pixel. Fold its contrast back
        // into the clump while retaining the full silhouette and wind motion.
        float closeView = smoothstep(.05,.15,projectionMatrix[1][1]);
        vec3 tipTone = mix(vec3(1.02,1.04,1.),vec3(1.12,1.08,.97),warmth);
        vec3 pigment = leaf * mix(vec3(.95,.98,.94),tipTone,aTip*(.31+.69*closeView))
                       * (1.+aBladeVar*(.11+.51*closeView));
        vec3 seedHead = mix(vec3(.31,.30,.21),vec3(.36,.30,.15),warmth);
        pigment = mix(pigment,seedHead,aBloom*aTint.a*(.12+.38*closeView));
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
