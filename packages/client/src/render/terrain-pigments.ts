// Ground colour and relief inputs for the terrain PBR material.
// Bake the fBM once into the normalized vertex colour field. Rotated octaves
// break up long uninterrupted plains without adding fragment texture fetches.
export const turfPigments = {
  moss: [.063, .121, .057],
  straw: [.235, .213, .071],
} as const;

// The turf and its standing blades use the same linear pigments and exposure curve.
export const turfPaintGLSL = /* glsl */ `
  vec3 turfPaint(vec3 base, float warmth, float shelter) {
    // Compressed range: broad warm/cool swaths stay legible without reading as felt patches.
    float sun = mix(.20, .80, smoothstep(.12, .86, warmth - .22*shelter));
    vec3 soil = mix(vec3(${turfPigments.moss.join(',')}), vec3(${turfPigments.straw.join(',')}), sun);
    float value = dot(base, vec3(.2126,.7152,.0722));
    vec3 paint = mix(base, soil*(.50 + 3.15*value), .74);
    return paint * mix(.85, 1.15, sun) * mix(vec3(1.), vec3(.80,.86,.75), shelter);
  }`;

function lattice(x: number, z: number): number {
  let h = Math.imul(x, 0x1b873593) ^ Math.imul(z, 0x5bd1e995);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  return ((h ^ (h >>> 13)) >>> 0) / 0xffffffff;
}

function noise(x: number, z: number): number {
  const ix = Math.floor(x), iz = Math.floor(z);
  let u = x - ix, v = z - iz;
  u *= u * (3 - 2*u);
  v *= v * (3 - 2*v);
  const a = lattice(ix, iz), c = lattice(ix, iz + 1);
  const near = a + u*(lattice(ix+1, iz)-a);
  const far = c + u*(lattice(ix+1, iz+1)-c);
  return near + v*(far-near);
}

export function plainWarmth(x: number, z: number): number {
  const bend = noise(x*.048-z*.018+2.13, z*.048+x*.018+6.4) - .5;
  // The two oblique hill fields have lattice spacings of 26 and 21 tiles.
  return .72*noise(x*.035+z*.016+3.7 + .62*bend, z*.035-x*.016+7.2)
    + .28*noise(x*.042-z*.022+11.4, z*.042+x*.022-2.7 - .49*bend);
}

// World-space swaths about seven tiles across, crossed by shorter broken seams.
// Bake at terrain vertices; the same interpolated pair serves all camera scales.
export function bakeFieldPatches(width: number, height: number): Uint8Array {
  const field = new Uint8Array((width + 1) * (height + 1) * 2);
  for (let z = 0; z <= height; z++) for (let x = 0; x <= width; x++) {
    const bend = 3.6 * (noise(.082*x + 2, .082*z + 5) - .5);
    const swath = noise(.13*x + .054*z + 1.7, .13*z - .054*x + .16*bend);
    const seam = noise(.20*x - .15*z + .23*bend, .20*z + .15*x + .37*swath);
    const i = 2 * (z * (width + 1) + x);
    field[i] = Math.round(255 * swath);
    field[i+1] = Math.round(255 * seam);
  }
  return field;
}

export const groundBlend = /* glsl */ `
    vec2 p = vGround;
    float broad = vFieldAir.x;
    float chips = mix(fieldNoise(p * 3.2), .5, smoothstep(.12,.33,length(fwidth(p))));
    vec4 soils = vSplat;
    // Displace only the soil/turf interface. Pure road, snow and shoreline retain their weights.
    float shoulderWear = 4.*soils.x*soils.y*(1.-vCover.x);
    // Meandering soil tongues follow the field, while smaller clods nick their rims.
    float verge = .64*(vFieldAir.y-.5) + .36*(broad-.5);
    float erosion = clamp(shoulderWear*(1.36*verge+.27*(chips-.5)), -soils.y, soils.x);
    soils.xy += vec2(-erosion,erosion);
    float roadLip = smoothstep(0.,.82,4. * soils.y * (1.-soils.y));
    float snowCover = vCover.x;
    float bedding = 0.;
    float cliff = 0.;
  `;
export const groundTexture = /* glsl */ `
    // The slow domain warp keeps the road grain continuous across its shoulders.
    vec2 warp = vFieldAir.xy - .5;
    vec2 uv = p * .32 + warp*.39;
    vec2 crossed = mat2(.82,.57,-.57,.82) * p * .185 + 2.3 - warp*.18;
    // Open water has a pure sand bed. Sample only contributing paints, keeping
    // explicit gradients and a quad-wide margin for relief at material boundaries.
    vec4 contributing = abs(vSplat) + fwidth(vSplat);
    vec2 ux = dFdx(uv), uy = dFdy(uv), cx = dFdx(crossed), cy = dFdy(crossed);
    vec3 turf = vec3(0.), earth = vec3(0.), stone = vec3(0.), sand = vec3(0.);
    #ifdef EMPIRE_TURF
      if (contributing.x > 0.) {
        // Adjacent noise bands share one exact projection. Crossfading their
        // rotations breaks the repeated herringbone strokes without UV seams.
        float phase = 5.*broad + 2.2*vBiome.x;
        float i = floor(phase), angle = i*2.399963;
        vec2 dir = vec2(cos(angle),sin(angle));
        mat2 a = mat2(dir,vec2(-dir.y,dir.x));
        mat2 b = a*mat2(-.737369,.675490,-.675490,-.737369);
        vec2 stepUV = vec2(.38197,.61803);
        vec2 u0 = a*uv + i*stepUV, u1 = b*uv + (i+1.)*stepUV;
        float blend = smoothstep(.18,.82,fract(phase));
        float flowers = smoothstep(.035,.85,vCover.y*(1.+.24*(chips-.5)));
        if (flowers < 1.) {
          turf = mix(textureGrad(uGrass,u0,a*ux,a*uy).rgb,textureGrad(uGrass,u1,b*ux,b*uy).rgb,blend);
        }
        if (flowers > 0.) {
          vec3 bloom = mix(textureGrad(uMeadow,u0,a*ux,a*uy).rgb,textureGrad(uMeadow,u1,b*ux,b*uy).rgb,blend);
          turf = mix(turf,bloom,flowers);
        }
        turf *= vec3(.96,.95,.89);
      }
    #endif
    #ifdef EMPIRE_EARTH
      if (contributing.y > 0.) earth = textureGrad(uEarth, crossed*1.43, cx*1.43, cy*1.43).rgb;
    #endif
    #ifdef EMPIRE_STONE
      if (contributing.z > 0.) stone = textureGrad(uStone, uv*.82, ux*.82, uy*.82).rgb;
    #endif
    #ifdef EMPIRE_SAND
      // Seen through a river, the authored ripple marks print as regular white lines;
      // a much coarser mip keeps only the bed's tone under water.
      float bedBlur = 1. + 13.*smoothstep(.15,.85,vCover.w);
      if (contributing.w > 0.) sand = textureGrad(uSand, crossed*1.14, cx*1.14*bedBlur, cy*1.14*bedBlur).rgb;
    #endif
    const vec3 lightness = vec3(.2126,.7152,.0722);
    #ifdef EMPIRE_CLIFF
      // Interpolate the gradient across terrace shoulders: facet normals would
      // stamp individual ground triangles into the vegetation/bedrock boundary.
      vec3 world = vec3(p.x,vLandform.z,p.y);
      vec3 sx = dFdx(world), sy = dFdy(world);
      float grade = dot(vGrade,vGrade);
      cliff = smoothstep(.017,.18,grade + (.046*(broad-.5)+.031*(chips-.5))*smoothstep(.002,.04,grade)) * (1.-.75*vSplat.y) * (1.-vCover.w);
      if (cliff > .001) {
        vec2 axisWeight = vGrade*vGrade;
        float side = axisWeight.x / max(.0001,axisWeight.x+axisWeight.y);
        vec2 scale = vec2(.28,.44);
        vec3 zy = vec3(0.), xy = vec3(0.);
        if (side > 0.) zy = textureGrad(uStone,world.zy*scale+vec2(.37,.18),sx.zy*scale,sy.zy*scale).rgb;
        if (side < 1.) xy = textureGrad(uStone,world.xy*scale+vec2(.13,.41),sx.xy*scale,sy.xy*scale).rgb;
        float bed = world.y*4.6 + dot(p,vec2(.19,-.11)) + 3.1*broad;
        float ledge = .5+.5*cos(bed);
        bedding = smoothstep(.62,.97,1.-ledge);
        vec3 face = mix(xy,zy,side) * mix(vec3(.91,.90,.88), vec3(1.04,1.02,.98), ledge);
        float exposed = cliff + soils.z*(1.-cliff);
        stone = mix(stone,face,cliff/exposed);
        soils = mix(soils,vec4(0.,0.,1.,0.),cliff);
      }
    #endif
    // Treat the source colours as painted height cues. A particle at the
    // interface wins locally; absent materials have exactly zero influence.
    vec4 paint = vec4(dot(turf,lightness),dot(earth,lightness),dot(stone,lightness),dot(sand,lightness));
    vec4 height = clamp(paint*vec4(2.8,1.9,2.0,1.35),0.,1.);
    vec4 score = soils*(.82+.48*height + (chips-.5)*vec4(.44,-.36,.40,-.20));
    float summit = max(max(score.x,score.y),max(score.z,score.w));
    // Let soil show through turf before it dominates the shoulder. Keep rock faces crisp.
    float shoulder = min(1.,4.*soils.x*soils.y);
    vec4 mass = soils * max(vec4(0.), score - summit + mix(.38,1.10,shoulder));
    soils = mass / max(.00001,dot(mass,vec4(1.)));
    roadLip = smoothstep(0.,.82,4.*soils.y*(1.-soils.y));
    vec3 pigment = turf*soils.x + earth*soils.y + stone*soils.z + sand*soils.w;
    #ifdef EMPIRE_CLIFF
      // Wisps of moss and dry turf cling over upper cliff rims where grass meets bedrock.
      float rimMoss = smoothstep(.05, .52, cliff) * (1. - smoothstep(.42, .88, cliff))
                    * smoothstep(.08, .55, vSplat.x) * (1. - snowCover) * smoothstep(.36, .78, chips * .6 + broad * .4);
      pigment = mix(pigment, turf * vec3(.84, .92, .78), rimMoss * .58);
    #endif
    #ifdef EMPIRE_SNOW
      vec3 snow = textureGrad(uSnow,uv*.91,ux*.91,uy*.91).rgb;
      float drift = (broad-.5)*.29 + (chips-.5)*.24 + (dot(snow,lightness)-.65)*.30;
      snowCover = smoothstep(.19,.79,vCover.x + drift*(4.*vCover.x*(1.-vCover.x))) * (1.-cliff);
      pigment = mix(pigment,snow,snowCover);
    #endif
    vec4 depthBySoil = (1.-snowCover)*soils*vec4(.021,.059+.032*roadLip,.066,.041);
    vec2 paintStep = vec2(dot(depthBySoil,dFdx(paint)), dot(depthBySoil,dFdy(paint)));
    #ifdef EMPIRE_SNOW
      float icePaint = dot(snow,lightness);
      paintStep += .068*snowCover*vec2(dFdx(icePaint),dFdy(icePaint));
    #endif
    vec3 cliffBase = mix(vColor.rgb, vec3(dot(vColor.rgb, lightness)) * vec3(1.03, 1.00, .94), cliff * .72);
    diffuseColor.rgb = mix(cliffBase, pigment, .62+.24*cliff);
    float cover = soils.x * (1.-snowCover);
    // Broken paired brush marks in the turf. Their direction follows the swath
    // while the seed, spacing and hue vary locally, including at low zoom.
    vec2 g = mat2(.93,.37,-.37,.93)*p*3.2 + broad*.92;
    float seed = fieldHash(floor(g));
    vec2 blade = fract(g)-.5 - (vec2(seed,fieldHash(floor(g)+3.7))-.5)*.43;
    blade.x = mix(blade.x,-blade.x,step(.5,seed));
    blade.x += blade.y*(1.6*seed-.78);
    float stem = abs(blade.x - clamp(blade.y,.0,.22)*.60);
    float pair = abs(blade.x + clamp(blade.y,.0,.16)*.48);
    float grain = (1.-smoothstep(.018,.042+fwidth(blade.x)*.44,min(stem,pair)))
                * smoothstep(-.035,.012,blade.y) * (1.-smoothstep(.12,.24,blade.y));
    float fineVisible = 1. - smoothstep(.085, .27, max(fwidth(g.x), fwidth(g.y)));
    diffuseColor.rgb += vec3(.026,.025,.015) * grain * cover * smoothstep(.49,.84,seed) * fineVisible;
    // Small stones occupy a fraction of a grass tuft, rather than tinting
    // whole noise cells pale. Filter them away when the head is sub-pixel.
    float pebble = 1.-smoothstep(.026,.090,length(blade*vec2(.82,1.18)));
    diffuseColor.rgb += vec3(.047,.040,.028)*pebble*cover*fineVisible
                      * smoothstep(.64,.82,.61*vFieldAir.y+.39*broad)*smoothstep(.48,.81,seed);
    // Small pale heads in sheltered meadow pockets. Fade to the authored paint at distance.
    float bloomPocket = (.22+.78*vCover.y) * (1.-smoothstep(.27,.56,vFieldAir.y));
    float petal = 1.-smoothstep(.035,.085+fwidth(g.x)*.3,length(blade-vec2(.06,.15)));
    diffuseColor.rgb += mix(vec3(.37,.28,.10),vec3(.44,.41,.31),chips) * petal
                       * bloomPocket*cover*smoothstep(.78,.92,seed)*fineVisible;
    #ifdef EMPIRE_SAKURA
      // A few pale petal flecks settle in the sheltered turf under the canopy.
      diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.78,.51,.54),
        grain*cover*vBiome.y*smoothstep(.83,.96,seed)*.7*fineVisible);
    #endif
  `;

export const biomePigment = /* glsl */ `
    float turfCover = soils.x*(1.-snowCover);
    // Use the baked field warmth and shelter on high and low detail alike. The
    // authored pigment contributes its local colour and its original painted relief.
    float turfValue = dot(diffuseColor.rgb,vec3(.2126,.7152,.0722));
    vec3 fieldInk = turfPaint(diffuseColor.rgb, vBiome.x, vBiome.y);
    // Dry grass thins into irregular soil and gravel pockets. They reuse the
    // existing 3–8 tile field and its filtered grit, even on an all-grass map.
    float stubble = smoothstep(.42,.76,broad) * (.48+.52*vBiome.x);
    float soilPocket = .76*vFieldAir.y + .24*broad + .028*(chips-.5);
    float earthBreak = smoothstep(.51,.77,soilPocket);
    fieldInk = mix(fieldInk, vec3(.258,.219,.111)*(.60+2.65*turfValue), .67*stubble);
    fieldInk = mix(fieldInk, vec3(.227,.172,.115)*(.54+3.1*turfValue), .80*earthBreak);
    // Tussocks and trampled, sun-bleached patches 0.5-2 tiles across survive at strategic
    // zoom where blade-scale strokes filter away, so open plains never read as a flat felt.
    vec2 tq = mat2(.86,-.51,.51,.86)*p;
    float swath = fieldNoise(tq*.58 + 9.1);
    float clump = .62*fieldNoise(tq*1.35 + broad*1.7) + .38*swath;
    float tuft = fieldNoise(tq*3.3 - 4.3);
    float lush = smoothstep(.52,.84,.74*clump + .26*tuft);
    float worn = smoothstep(.60,.86,.55*(1.-clump) + .45*(1.-swath));
    fieldInk *= (1. - .24*lush) * (.92 + .16*tuft);
    // Trampled patches go dun and earthy, not just brighter green.
    fieldInk = mix(fieldInk, mix(fieldInk*vec3(1.16,1.06,.80), vec3(.245,.205,.130)*(.55+2.6*turfValue), .35), .70*worn);
    // Landscape-scale drift (20-60 tiles): golden dry heath and deeper, cooler hollows between
    // ordinary meadow, so a wide plain stops reading as one olive-and-tan felt from the strategic camera.
    float region = .65*fieldNoise(p*.022 + 31.7) + .35*fieldNoise(p*.051 - 12.3);
    fieldInk = mix(fieldInk, fieldInk*vec3(1.12,1.04,.80), .55*smoothstep(.56,.78,region));
    fieldInk = mix(fieldInk, fieldInk*vec3(.82,.93,.86), .50*(1. - smoothstep(.22,.44,region)));
    diffuseColor.rgb = mix(diffuseColor.rgb,fieldInk,turfCover);
    float tread = smoothstep(.36,.85,soils.y)*(1.-snowCover);
    diffuseColor.rgb *= mix(vec3(1.), vec3(.77,.76,.73), tread*(.74+.26*broad));
    // Sand fines and pale grit gather in breaks along grassy verges; leave the road grain legible.
    float fines = roadLip*turfCover*smoothstep(.28,.73,.6*vFieldAir.y+.4*chips);
    diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.32,.245,.15)*(.54+2.4*turfValue),.42*fines);
    diffuseColor.rgb += vec3(.066,.058,.046)*fines*smoothstep(.72,.88,chips);
    float weather = vBiome.x*.78 + broad*.22;
    diffuseColor.rgb *= mix(vec3(1.),mix(vec3(.78,.86,1.07),vec3(1.13,1.075,.94),weather),snowCover);
    #ifdef EMPIRE_DUNES
      float sandWind = sin(dot(p,vec2(.57,-.245)) + broad*4.4)*.5+.5;
      diffuseColor.rgb *= mix(vec3(1.),mix(vec3(.87,.83,.77),vec3(1.13,1.075,.94),sandWind*.58+.42*weather),vCover.z);
    #endif
    diffuseColor.rgb *= 1.-.18*cliff*bedding*(.55+.45*vLandform.x);
    float patina = vBiome.z * (.24+.46*soils.z) * (1.-snowCover) * (1.-soils.w);
    vec3 warmGrey = dot(diffuseColor.rgb, vec3(.2126,.7152,.0722)) * vec3(1.13,1.02,.88);
    diffuseColor.rgb = mix(diffuseColor.rgb, warmGrey, patina);
    #ifdef EMPIRE_JIANGNAN
      // Celadon river mist pools on sheltered low slopes, leaving ridges legible.
      float mist = (1.-vBiome.z)*(.10+.26*vLandform.x)*(.45+.55*broad);
      diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.24,.37,.32),mist);
    #endif
    #ifdef EMPIRE_BASALT
      // Cut faces expose dark basalt; weathered soil collects ochre on the terraces.
      diffuseColor.rgb *= mix(vec3(1.), vec3(.65,.55,.52), soils.z);
      diffuseColor.rgb *= mix(vec3(1.), vec3(1.12,.94,.74), soils.y);
    #endif
  `;

