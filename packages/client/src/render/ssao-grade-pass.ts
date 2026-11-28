import * as THREE from 'three';
import { FullScreenQuad, Pass } from 'three/addons/postprocessing/Pass.js';

const vertexShader = /* glsl */ `
  varying vec2 vUv;
  void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }
`;

// An orthographic projection maps screen xy and hardware depth affinely into view space.
const surface = /* glsl */ `
  varying vec2 vUv;
  uniform sampler2D sceneDepth, vision;
  uniform bool fullyVisible;
  uniform sampler2D beauty;
  uniform mat4 invProjection, viewToWorld;
  const vec3 lumaWeight = vec3(.2126, .7152, .0722);
  vec3 viewPosition(vec2 uv, float depth) {
    vec3 axes = vec3(invProjection[0][0], invProjection[1][1], invProjection[2][2]);
    return invProjection[3].xyz + axes * (vec3(uv, depth) * 2. - 1.);
  }
  float sightFactor(vec3 p) {
    vec2 size = vec2(textureSize(vision, 0));
    vec2 uv = (viewToWorld * vec4(p, 1.)).xz / size;
    if (any(lessThan(uv, vec2(0.))) || any(greaterThanEqual(uv, vec2(1.)))) return 0.;
    if (fullyVisible) return 1.;
    vec4 edge = texture2D(vision, uv);
    return smoothstep(.14, .88, edge.b) * smoothstep(.16, .58, edge.a);
  }
`;

// Discontinuity-aware normal reconstruction avoids dark silhouette halos around units/trees/roofs.
const contactShader = /* glsl */ `${surface}
  vec3 sampleView(ivec2 tap, vec2 size, out float d) {
    tap = clamp(tap, ivec2(0), ivec2(size) - 1);
    d = texelFetch(sceneDepth, tap, 0).r;
    return viewPosition((vec2(tap) + .5) / size, d);
  }
  void main() {
    vec2 size = vec2(textureSize(sceneDepth, 0));
    ivec2 center = ivec2(vUv * size);
    float depth = texelFetch(sceneDepth, center, 0).r;
    vec3 p = viewPosition((vec2(center) + .5) / size, depth);
    if (depth >= .9999) { gl_FragColor = vec4(0., p.z, 0., 0.); return; }
    float vis = sightFactor(p);
    if (vis < .05) { gl_FragColor = vec4(0., p.z, 0., 0.); return; }

    float dL, dR, dD, dU;
    vec3 pL = sampleView(center + ivec2(-1, 0), size, dL);
    vec3 pR = sampleView(center + ivec2( 1, 0), size, dR);
    vec3 pD = sampleView(center + ivec2( 0,-1), size, dD);
    vec3 pU = sampleView(center + ivec2( 0, 1), size, dU);
    vec3 dx = abs(pR.z - p.z) < abs(p.z - pL.z) ? (pR - p) : (p - pL);
    vec3 dy = abs(pU.z - p.z) < abs(p.z - pD.z) ? (pU - p) : (p - pD);
    vec3 n = normalize(cross(dx, dy));

    // Six spokes, 60 degrees apart. The four pixel phases interleave at 15 degrees and stay fixed at rest.
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    const vec2 phase[4] = vec2[4](vec2(1.,0.), vec2(-.258819,.965926), vec2(-.866025,-.5), vec2(.707107,-.707107));
    vec2 dir = phase[(pixel.x & 1) + 2 * (pixel.y & 1)];
    const mat2 nextSpoke = mat2(.5, .8660254, -.8660254, .5);
    const float reach[6] = float[6](.18, .915, .474, .327, .768, .621);
    const float radius = .58;
    vec2 uvRadius = .5 * radius / vec2(invProjection[0][0], invProjection[1][1]);
    float contact = 0.;
    float logLight = log2(.04 + dot(texelFetch(beauty, center, 0).rgb, lumaWeight));
    float sampleWeight = 1.;
    for (int i = 0; i < 6; i++) {
      vec2 uv = vUv + dir * uvRadius * reach[i];
      dir = nextSpoke * dir;
      if (any(lessThanEqual(uv, vec2(0.))) || any(greaterThanEqual(uv, vec2(1.)))) continue;
      ivec2 tap = ivec2(uv * size);
      float otherDepth = texelFetch(sceneDepth, tap, 0).r;
      if (otherDepth >= .9999) continue;
      vec3 q = viewPosition((vec2(tap) + .5) / size, otherDepth), ray = q - p;
      float distance2 = dot(ray, ray);
      if (distance2 > radius * radius || distance2 < .0004) continue;
      float planeOffset = dot(n, ray);
      float horizon = planeOffset * inversesqrt(distance2);
      // Four taps on the receiver's plane supply a local exposure reference at half resolution.
      // Reject foreground silhouettes so a bright roof never outlines the figure in front of it.
      if (i != 2 && i != 5) {
        float weight = 1. - smoothstep(.045, .16, abs(planeOffset));
        logLight += weight * log2(.04 + dot(texelFetch(beauty, tap, 0).rgb, lumaWeight));
        sampleWeight += weight;
      }
      if (horizon > .14) {
        // Reject steep foreground silhouette occluders far in front of the receiver.
        float rangeFade = 1. - smoothstep(.22, radius, length(ray));
        contact += (horizon - .14) * rangeFade;
      }
    }
    gl_FragColor = vec4(min(1., contact * (.37 * 8. / 6.)) * vis, p.z, logLight / sampleWeight, 1.);
  }
`;

const gradeShader = /* glsl */ `${surface}
  uniform sampler2D contactDepth, halo;
  uniform bool hasHalo;
  uniform vec3 focus;
  uniform float aoStrength;
  vec2 contactAt(float z, float centerLight) {
    ivec2 size = textureSize(contactDepth, 0);
    vec2 coord = vUv * vec2(size) - .5;
    ivec2 cell = ivec2(floor(coord));
    vec2 f = clamp(fract(coord), 0., 1.);
    vec2 total = vec2(0.);
    float weights = 0.;
    for (int y = 0; y < 2; y++) {
      for (int x = 0; x < 2; x++) {
        ivec2 tap = clamp(cell + ivec2(x, y), ivec2(0), size - 1);
        vec4 field = texelFetch(contactDepth, tap, 0);
        vec2 tent = mix(1. - f, f, vec2(float(x), float(y)));
        float weight = tent.x * tent.y * field.w * (1. - smoothstep(.035, .18, abs(field.y - z)));
        total += field.xz * weight;
        weights += weight;
      }
    }
    return weights > .001 ? total / weights : vec2(0., centerLight);
  }
  vec4 gradeScene() {
    vec4 base = texture2D(beauty, vUv);
    float depth = texture2D(sceneDepth, vUv).r;
    if (depth >= .9999) return base;
    vec3 p = viewPosition(vUv, depth);
    float vis = sightFactor(p);
    if (vis < .005) return base;

    float luma = max(0., dot(base.rgb, lumaWeight));
    float tone = luma / (.52 + luma);
    vec3 lit = base.rgb;
    if (aoStrength > .01) {
      float logLight = log2(.04 + luma);
      vec2 field = contactAt(p.z, logLight);
      float clarity = clamp(logLight - field.y, -.55, .55);
      lit *= exp2(.15 * aoStrength * clarity) * (1. - .44 * aoStrength * field.x);
    }

    // Only muted midtones pick up gentle vibrance. Unify shadow/highlight warmth across terrain & assets.
    float peak = max(lit.r, max(lit.g, lit.b));
    float chroma = (peak - min(lit.r, min(lit.g, lit.b))) / max(.02, peak);
    float mids = smoothstep(.08, .38, tone) * (1. - smoothstep(.72, .96, tone));
    vec3 graded = mix(vec3(dot(lit, lumaWeight)), lit, 1. + .08 * mids * (1. - chroma));
    graded *= mix(vec3(.90, .955, 1.075), vec3(1.035, 1.01, .97), smoothstep(.10, .62, tone));
    // Shape light in linear space before the single ACES highlight shoulder.
    graded *= .97 + .32 * smoothstep(.12, .60, tone) - .24 * smoothstep(.68, .98, tone);

    // Orthographic view rays are parallel. Measure tiles beyond the current focus plane, not screen height.
    float focusDepth = dot(viewToWorld[3].xyz - focus, viewToWorld[2].xyz);
    float haze = .075 * smoothstep(1., 24., -p.z - focusDepth);
    vec3 scatter = mix(vec3(.22,.42,.68), vec3(1.06,.95,.76), smoothstep(.26,.80,tone));
    graded = mix(graded, scatter * (.25 + .72*luma), haze);
    if (hasHalo) graded += texture2D(halo, vUv).rgb;
    vec2 edge = vUv * 2. - 1.;
    graded *= 1. - .032 * smoothstep(.34, 1.74, dot(edge, edge));
    vec3 finalRgb = mix(base.rgb, max(graded, vec3(0.)), vis);
    return vec4(finalRgb, base.a);
  }
  void main() {
    gl_FragColor = gradeScene();
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

/** Uses the resolved opaque depth in the beauty buffer. Neither screen pass draws scene geometry. */
export class SsaoGradePass extends Pass {
  private readonly ao = new THREE.WebGLRenderTarget(1, 1, {
    type: THREE.HalfFloatType, depthBuffer: false,
    minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
  });
  private readonly depth = { value: null as THREE.DepthTexture | null };
  private readonly beauty = { value: null as THREE.Texture | null };
  private readonly contact: THREE.ShaderMaterial;
  private readonly grade: THREE.ShaderMaterial;
  private readonly quad: FullScreenQuad;
  private aoEnabled = true;

  constructor(camera: THREE.Camera, focus: THREE.Vector3, vision: THREE.DataTexture, halo: THREE.IUniform<THREE.Texture | null>,
    fullyVisible: THREE.IUniform<boolean>) {
    super();
    const surfaceUniforms = { sceneDepth: this.depth, beauty: this.beauty, vision: { value: vision }, fullyVisible,
      invProjection: { value: camera.projectionMatrixInverse }, viewToWorld: { value: camera.matrixWorld } };
    const screen = { vertexShader, depthTest: false, depthWrite: false, toneMapped: false };
    this.contact = new THREE.ShaderMaterial({ ...screen, name: 'Contact AO', uniforms: surfaceUniforms, fragmentShader: contactShader });
    this.grade = new THREE.ShaderMaterial({ ...screen, toneMapped: true, name: 'Battlefield grade', fragmentShader: gradeShader,
      uniforms: { ...surfaceUniforms, focus: { value: focus }, contactDepth: { value: this.ao.texture },
        halo, hasHalo: { value: false }, aoStrength: { value: 1 } } });
    this.quad = new FullScreenQuad(this.contact);
  }

  setAoEnabled(enabled: boolean): void {
    if (this.aoEnabled && !enabled) this.ao.dispose();
    this.aoEnabled = enabled;
    this.grade.uniforms.contactDepth!.value = enabled ? this.ao.texture : null;
    this.grade.uniforms.aoStrength!.value = enabled ? 1 : 0;
  }

  override setSize(width: number, height: number): void {
    this.ao.setSize(Math.max(1, Math.ceil(width * .5)), Math.max(1, Math.ceil(height * .5)));
  }

  override render(renderer: THREE.WebGLRenderer, write: THREE.WebGLRenderTarget, read: THREE.WebGLRenderTarget): void {
    this.depth.value = read.depthTexture;
    this.beauty.value = read.texture;
    this.grade.uniforms.hasHalo!.value = this.grade.uniforms.halo!.value !== null;
    // Both opaque fullscreen triangles overwrite their whole destination, including sky pixels.
    const autoClear = renderer.autoClear;
    renderer.autoClear = false;
    if (this.aoEnabled) {
      this.quad.material = this.contact;
      renderer.setRenderTarget(this.ao);
      this.quad.render(renderer);
    }
    this.quad.material = this.grade;
    // Finish on the display so grading never needs a second full-resolution HDR resolve.
    renderer.setRenderTarget(this.renderToScreen ? null : write);
    this.quad.render(renderer);
    renderer.autoClear = autoClear;
  }

  override dispose(): void {
    this.ao.dispose();
    this.quad.dispose();
    this.contact.dispose();
    this.grade.dispose();
  }
}
