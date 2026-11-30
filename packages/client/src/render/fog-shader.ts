/**
 * Shared procedural noise and clean, matte, true-Euclidean-feathered Fog of War GLSL.
 * Unknown tiles render strictly as a calm atmospheric shroud with zero terrain leakage,
 * 2-ring Gaussian-smoothed Euclidean distance contours (zero tile staircases or kinks),
 * and smoothly feathered dusk explored memory.
 */
export const NOISE_GLSL = /* glsl */ `
  float fieldHash(vec2 p) {
    vec3 q = fract(p.xyx * vec3(.1031, .11369, .13787));
    q += dot(q, q.yzx + 19.19);
    return fract((q.x + q.y) * q.z);
  }
  float fieldNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * f * (f * (f * 6. - 15.) + 10.);
    return mix(mix(fieldHash(i), fieldHash(i + vec2(1., 0.)), f.x),
               mix(fieldHash(i + vec2(0., 1.)), fieldHash(i + 1.), f.x), f.y);
  }`;

/**
 * Display-space "sea of clouds" shared by the unexplored shroud and the off-map cloud sea,
 * so unknown land and the world beyond the board read as one continuous dawn mist.
 * Billows are a domain-warped fBM height field lit from the battle sun's ground direction.
 * Requires NOISE_GLSL, uFogInkA/B (valley / cloud body) and uFogTime.
 */
export const CLOUD_SEA_GLSL = /* glsl */ `
  float seaFbm(vec2 p, int octaves) {
    float sum = 0., amp = .5, norm = 0.;
    for (int i = 0; i < 4; i++) {
      if (i >= octaves) break;
      sum += amp * fieldNoise(p);
      norm += amp;
      p = mat2(.80, .60, -.60, .80) * p * 2.07 + 17.3;
      amp *= .5;
    }
    return sum / norm;
  }
  // Battle sun ground heading (BATTLE_SUN_OFFSET.xz, normalised).
  const vec2 SEA_SUN = vec2(-.842, .540);
  // Ink-wash dawn mist: broad, soft banks with little swirl, pale crests left almost
  // unpainted (liu bai), cool washes pooling between them and a faint paper tooth.
  vec3 cloudSeaInk(vec2 p) {
    vec2 drift = uFogTime * vec2(.040, .022);
    vec2 q = (p + drift) * .072;
    vec2 warp = vec2(seaFbm(q * .45 + 3.1, 2), seaFbm(q * .45 + 8.7, 2)) - .5;
    vec2 b = q + .55 * warp;
    float bank = seaFbm(b, 4);
    // Toward the sun the height drops on the sun-facing flank of each bank.
    float lee = seaFbm(b + SEA_SUN * .11, 3);
    float lit = clamp((bank - lee) * 5.5, -1., 1.);
    float body = smoothstep(.26, .80, bank);
    vec3 ink = mix(uFogInkA, uFogInkB, body);
    ink += vec3(.120, .080, .045) * max(lit, 0.) * body;
    ink *= 1. - .10 * max(-lit, 0.);
    // Paper tooth and dry-brush streaks along the drift keep the wash from reading as CG fog.
    float tooth = fieldNoise(p * 7.3) - .5;
    float streak = fieldNoise(vec2(dot(p, vec2(.94, .34)) * .9, dot(p, vec2(-.34, .94)) * 5.5)) - .5;
    ink *= 1. + .045 * tooth + .05 * streak * body;
    // Settle the mist into the HUD's warm charcoal: a mid-grey shroud reads as a dirty film between
    // the dark interface shades and the lit board, so deepen it and pull it toward umber. Valleys
    // sink further than crests so the banks keep their relief instead of going flat.
    ink *= mix(vec3(.47, .44, .40), vec3(.74, .69, .61), body);
    return ink;
  }`;

export const FOG_GLSL = /* glsl */ `
  uniform sampler2D uFogTex;
  uniform vec2 uTileSize;
  uniform vec3 uFogInkA, uFogInkB, uFogDuskA, uFogDuskB;
  uniform float uFogTime;
  varying vec2 vGround;
  ${NOISE_GLSL}
  float fieldCloud(vec2 p) {
    // Calm, low-contrast atmospheric mist grain (matte, never oily or swirly).
    vec2 drift = vec2(uFogTime * .032, uFogTime * .018);
    return .65 * fieldNoise(p * .14 + drift) + .35 * fieldNoise(p * .34 - drift * 1.3 + 3.7);
  }
  ${CLOUD_SEA_GLSL}
  vec3 fieldInk(vec2 p, float cloud) {
    vec3 ink = cloudSeaInk(p);
    #ifndef TONE_MAPPING
      ink *= .17 + .37 * ink;
    #endif
    return ink;
  }
  vec4 fieldVisibility(vec2 p, float safeInterior) {
    if (safeInterior > .99) return vec4(1., 1., 0., 1.);
    vec2 uv = p * uTileSize;
    float cloud = fieldCloud(p);

    // 13-tap 2-ring Gaussian kernel blurs both live vision (B) and exact Euclidean distance (A)
    // completely free of square tile steps, bilinear cell kinks, or diagonal staircasing.
    vec2 d1 = uTileSize * .85;
    vec2 d1d = d1 * .7071;
    vec2 d2 = uTileSize * 1.65;
    vec2 ba = texture2D(uFogTex, uv).ba * .24
      + .095 * (texture2D(uFogTex, uv + vec2(d1.x, 0.)).ba + texture2D(uFogTex, uv - vec2(d1.x, 0.)).ba
              + texture2D(uFogTex, uv + vec2(0., d1.y)).ba + texture2D(uFogTex, uv - vec2(0., d1.y)).ba)
      + .060 * (texture2D(uFogTex, uv + vec2(d1d.x, d1d.y)).ba + texture2D(uFogTex, uv + vec2(-d1d.x, d1d.y)).ba
              + texture2D(uFogTex, uv + vec2(d1d.x, -d1d.y)).ba + texture2D(uFogTex, uv + vec2(-d1d.x, -d1d.y)).ba)
      + .035 * (texture2D(uFogTex, uv + vec2(d2.x, 0.)).ba + texture2D(uFogTex, uv - vec2(d2.x, 0.)).ba
              + texture2D(uFogTex, uv + vec2(0., d2.y)).ba + texture2D(uFogTex, uv - vec2(0., d2.y)).ba);

    // Even in a worst-case 1-tile unknown pocket, 2-ring Gaussian distTiles stays < 1.00,
    // so starting the feather at 1.05 guarantees zero terrain leak with pure C2 smoothness.
    float distTiles = ba.y * 5.0;
    float known = smoothstep(1.05, 3.05 + (cloud - .5) * .42, distTiles);
    // Double-smooth S-curve gives silky live-vision to dusk memory transition.
    float lit = smoothstep(.10, .90, ba.x);
    return vec4(known, lit, cloud, 1.);
  }
  vec4 fieldVisibility(vec2 p) {
    return fieldVisibility(p, texture2D(uFogTex, (floor(p) + .5) * uTileSize).r);
  }
  vec3 fieldFog(vec3 pigment, vec4 f, float litCap) {
    float luma = clamp(dot(pigment, vec3(.299, .587, .114)), 0., 1.);
    #ifndef TONE_MAPPING
      luma = sqrt(luma);
    #endif
    vec3 dusk = mix(uFogDuskA, uFogDuskB, luma);
    #ifndef TONE_MAPPING
      dusk *= .17 + .37 * dusk;
    #endif
    vec3 desaturated = mix(vec3(dot(pigment, vec3(.299, .587, .114))), pigment, .44);
    // Remembered ground keeps its own structure, dimmed and cooled like moonlight; only a little
    // dusk is mixed in, so it never lifts toward the flat grey wash that made the board look muddy.
    vec3 memory = mix(clamp(desaturated, 0., 1.) * vec3(.50, .54, .60), dusk, .16);
    vec3 seen = mix(memory, pigment, min(f.y, litCap));
    return mix(fieldInk(vGround, f.z), seen, f.x);
  }
  vec3 fieldFog(vec3 pigment, vec2 p, float litCap) { return fieldFog(pigment, fieldVisibility(p), litCap); }
  vec3 fieldFog(vec3 pigment, vec2 p) { return fieldFog(pigment, p, 1.); }`;
