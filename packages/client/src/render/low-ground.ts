import * as THREE from 'three';
import { biomePigment, groundBlend } from './terrain-pigments.js';

// Grass/meadow, roads, exposed stone, sand and snow still use their authored paint.
// A warped projection per active paint replaces layered rotations, displaced seams
// and derivative-based relief that the low-resolution target cannot resolve well.
const paintedGround = /* glsl */ `
  vec2 uv = p * .32 + (vFieldAir.xy - .5) * .39;
  vec2 gx = dFdx(uv), gy = dFdy(uv);
  vec2 path = mat2(.82,.57,-.57,.82) * p * .265 + 2.3;
  vec2 px = dFdx(path), py = dFdy(path);
  vec3 pigment = vec3(0.);
  #ifdef EMPIRE_CLIFF
    cliff = smoothstep(.017,.18,dot(vGrade,vGrade)) * (1.-.75*soils.y) * (1.-vCover.w);
    soils = mix(soils,vec4(0.,0.,1.,0.),cliff);
  #endif
  #ifdef EMPIRE_TURF
    if (soils.x > 0.) {
      float flowers = smoothstep(.035,.85,vCover.y);
      if (flowers < 1.) pigment += soils.x*(1.-flowers)*textureGrad(uGrass,uv,gx,gy).rgb*vec3(.96,.95,.89);
      if (flowers > 0.) pigment += soils.x*flowers*textureGrad(uMeadow,uv,gx,gy).rgb*vec3(.96,.95,.89);
    }
  #endif
  #ifdef EMPIRE_EARTH
    if (soils.y > 0.) pigment += soils.y*textureGrad(uEarth,path,px,py).rgb;
  #endif
  #if defined(EMPIRE_STONE) || defined(EMPIRE_CLIFF)
    if (soils.z > 0.) pigment += soils.z*textureGrad(uStone,.82*uv,.82*gx,.82*gy).rgb;
  #endif
  #ifdef EMPIRE_SAND
    // Submerged beds keep only their tone; the ripple marks would print through the river.
    float bedBlur = .8 + 10.*smoothstep(.15,.85,vCover.w);
    if (soils.w > 0.) pigment += soils.w*textureGrad(uSand,.8*path,bedBlur*px,bedBlur*py).rgb;
  #endif
  #ifdef EMPIRE_SNOW
    if (snowCover > 0.) pigment = mix(pigment,textureGrad(uSnow,.91*uv,.91*gx,.91*gy).rgb,snowCover);
  #endif
  diffuseColor.rgb = mix(vColor.rgb,pigment,.62+.24*cliff);
`;

export function configureLowGround(shader: THREE.WebGLProgramParametersWithUniforms,
  textures: Readonly<Record<string, THREE.Texture | undefined>>, textured: boolean): void {
  for (const [name, value] of Object.entries(textures)) shader.uniforms[name] = { value };
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', `#include <common>
      varying vec4 vSplat, vCover; varying vec3 vLandform, vBiome, vFieldAir; varying vec2 vGrade;
      uniform sampler2D uGrass, uMeadow, uEarth, uStone, uSand, uSnow;`)
    .replace('#include <color_fragment>', groundBlend + (textured ? paintedGround : '#include <color_fragment>\n') +
      biomePigment + 'diffuseColor.rgb *= mix(vec3(1.),vec3(.69,.76,.74),smoothstep(.018,.64,vCover.w));')
    .replace('#include <lights_fragment_maps>', THREE.ShaderChunk.lights_fragment_maps
      // At roughness .97, reflected sky is almost as broad as diffuse irradiance.
      // Reuse the same prefiltered sky sample; retain the normal, dynamic lights and BRDF.
      .replace('getIBLRadiance( geometryViewDir, geometryNormal, material.roughness )', 'iblIrradiance * RECIPROCAL_PI'))
    .replace('#include <opaque_fragment>', `
      float sight = fullyVisible ? 1. : smoothstep(.12,.88,fogCell.b);
      float cloud = smoothstep(.30,.80,vFieldAir.z) * sight;
      outgoingLight += reflectedLight.directDiffuse * (vec3(.72,.79,.91)-1.) * cloud;
      outgoingLight += reflectedLight.indirectDiffuse *
        ((1.-.38*vLandform.x)*mix(vec3(1.),vec3(.97,1.035,1.16),cloud)-1.);
      #include <opaque_fragment>`);
}
