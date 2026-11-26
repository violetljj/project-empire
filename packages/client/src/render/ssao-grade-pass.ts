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
  uniform mat4 invProjection, viewToWorld;
  vec3 viewPosition(vec2 uv, float depth) {
    return (invProjection * vec4(uv * 2. - 1., depth * 2. - 1., 1.)).xyz;
  }
  float sightFactor(vec3 p) {
    vec2 size = vec2(textureSize(vision, 0));
    vec2 uv = (viewToWorld * vec4(p, 1.)).xz / size;
    if (any(lessThan(uv, vec2(0.))) || any(greaterThan(uv, vec2(1.)))) return 0.;
    return smoothstep(.18, .92, texture2D(vision, uv).b);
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
    float vis = sightFactor(p);
    if (depth >= .9999 || vis < .05) { gl_FragColor = vec4(0., p.z, 0., 1.); return; }

    float dL, dR, dD, dU;
    vec3 pL = sampleView(center + ivec2(-1, 0), size, dL);
    vec3 pR = sampleView(center + ivec2( 1, 0), size, dR);
    vec3 pD = sampleView(center + ivec2( 0,-1), size, dD);
    vec3 pU = sampleView(center + ivec2( 0, 1), size, dU);
    vec3 dx = abs(pR.z - p.z) < abs(p.z - pL.z) ? (pR - p) : (p - pL);
    vec3 dy = abs(pU.z - p.z) < abs(p.z - pD.z) ? (pU - p) : (p - pD);
    vec3 n = normalize(cross(dx, dy));

    // Rotate the spiral within each 2x2 quad. No temporal random seed to sparkle at rest.
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    float angle = .52 * float((pixel.x & 1) + 2 * (pixel.y & 1));
    vec2 dir = vec2(cos(angle), sin(angle));
    const mat2 spiral = mat2(-.737369, .675490, -.675490, -.737369);
    const float radius = .58;
    vec2 uvRadius = .5 * radius / vec2(invProjection[0][0], invProjection[1][1]);
    float contact = 0.;
    for (int i = 0; i < 8; i++) {
      vec2 uv = vUv + dir * uvRadius * (.18 + .105 * float(i));
      dir = spiral * dir;
      if (any(lessThanEqual(uv, vec2(0.))) || any(greaterThanEqual(uv, vec2(1.)))) continue;
      ivec2 tap = ivec2(uv * size);
      float otherDepth = texelFetch(sceneDepth, tap, 0).r;
      if (otherDepth >= .9999) continue;
      vec3 q = viewPosition((vec2(tap) + .5) / size, otherDepth), ray = q - p;
      float distance2 = dot(ray, ray);
      if (distance2 > radius * radius || distance2 < .0004) continue;
      float horizon = dot(n, ray) * inversesqrt(distance2);
      if (horizon > .14) {
        // Reject steep foreground silhouette occluders far in front of the receiver.
        float rangeFade = 1. - smoothstep(.22, radius, length(ray));
        contact += (horizon - .14) * rangeFade;
      }
    }
    gl_FragColor = vec4(min(1., contact * .34) * vis, p.z, 0., 1.);
  }
`;

const gradeShader = /* glsl */ `${surface}
  uniform sampler2D beauty, contactDepth, halo;
  float contactAt(float z) {
    ivec2 size = textureSize(contactDepth, 0);
    vec2 coord = vUv * vec2(size) - .5;
    ivec2 cell = ivec2(floor(coord));
    vec2 f = clamp(fract(coord), 0., 1.);
    float total = 0., weights = 0.;
    for (int y = 0; y < 2; y++) {
      for (int x = 0; x < 2; x++) {
        ivec2 tap = clamp(cell + ivec2(x, y), ivec2(0), size - 1);
        vec2 sampleAO = texelFetch(contactDepth, tap, 0).rg;
        vec2 tent = mix(1. - f, f, vec2(float(x), float(y)));
        float weight = tent.x * tent.y * (1. - smoothstep(.03, .18, abs(sampleAO.y - z)));
        total += sampleAO.x * weight;
        weights += weight;
      }
    }
    return total / max(weights, .0001);
  }
  void main() {
    vec4 base = texture2D(beauty, vUv);
    float depth = texture2D(sceneDepth, vUv).r;
    if (depth >= .9999) { gl_FragColor = base; return; }
    vec3 p = viewPosition(vUv, depth);
    float vis = sightFactor(p);
    if (vis < .005) { gl_FragColor = base; return; }

    float ao = contactAt(p.z);
    vec3 lit = base.rgb * (1. - .27 * ao * vis) + texture2D(halo, vUv).rgb * vis;
    float luma = dot(lit, vec3(.2126, .7152, .0722));
    float tone = luma / (.50 + luma);
    vec3 shadowTint = vec3(.978, .988, 1.045);
    vec3 sunTint = vec3(1.062, 1.028, .978);
    vec3 graded = mix(vec3(luma), lit, 1.07) * mix(shadowTint, sunTint, smoothstep(.14, .74, tone));
    graded *= .985 + .115 * smoothstep(.16, .76, tone);
    vec2 edge = vUv * 2. - 1.;
    graded *= 1. - .07 * smoothstep(.28, 1.68, dot(edge, edge));
    vec3 finalRgb = mix(base.rgb, max(graded, vec3(0.)), vis);
    gl_FragColor = vec4(finalRgb, base.a);
  }
`;

/** Uses the resolved opaque depth in the beauty buffer. Neither screen pass draws scene geometry. */
export class SsaoGradePass extends Pass {
  private readonly ao = new THREE.WebGLRenderTarget(1, 1, {
    type: THREE.HalfFloatType, format: THREE.RGFormat, depthBuffer: false,
    minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
  });
  private readonly depth = { value: null as THREE.DepthTexture | null };
  private readonly beauty = { value: null as THREE.Texture | null };
  private readonly contact: THREE.ShaderMaterial;
  private readonly grade: THREE.ShaderMaterial;
  private readonly quad: FullScreenQuad;

  constructor(camera: THREE.Camera, vision: THREE.DataTexture, halo: THREE.IUniform<THREE.Texture | null>) {
    super();
    const surfaceUniforms = { sceneDepth: this.depth, vision: { value: vision },
      invProjection: { value: camera.projectionMatrixInverse }, viewToWorld: { value: camera.matrixWorld } };
    const screen = { vertexShader, depthTest: false, depthWrite: false, toneMapped: false };
    this.contact = new THREE.ShaderMaterial({ ...screen, name: 'Contact AO', uniforms: surfaceUniforms, fragmentShader: contactShader });
    this.grade = new THREE.ShaderMaterial({ ...screen, name: 'Battlefield grade', fragmentShader: gradeShader,
      uniforms: { ...surfaceUniforms, beauty: this.beauty, contactDepth: { value: this.ao.texture }, halo } });
    this.quad = new FullScreenQuad(this.contact);
  }

  override setSize(width: number, height: number): void {
    this.ao.setSize(Math.max(1, Math.ceil(width * .5)), Math.max(1, Math.ceil(height * .5)));
  }

  override render(renderer: THREE.WebGLRenderer, write: THREE.WebGLRenderTarget, read: THREE.WebGLRenderTarget): void {
    this.depth.value = read.depthTexture;
    this.beauty.value = read.texture;
    this.quad.material = this.contact;
    renderer.setRenderTarget(this.ao);
    this.quad.render(renderer);
    this.quad.material = this.grade;
    renderer.setRenderTarget(write);
    this.quad.render(renderer);
  }

  override dispose(): void {
    this.ao.dispose();
    this.quad.dispose();
    this.contact.dispose();
    this.grade.dispose();
  }
}
