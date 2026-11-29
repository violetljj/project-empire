import * as THREE from 'three';

// Reuse the terrain's own diagonals. A tangent quad would slice through the next face at a crest.
const PROJECT_TO_TERRAIN = `
  uniform highp sampler2D groundHeights;
  uniform float lift;
  varying vec2 vMark;
  void main() {
    vec3 centre = modelMatrix[3].xyz;
    ivec2 size = textureSize(groundHeights, 0);
    ivec2 cell = clamp(ivec2(floor(centre.xz) + position.xz), ivec2(0), size - 1);
    float groundY = texelFetch(groundHeights, cell, 0).r;
    // Place each vertex above the terrain itself, independently of the parent mark's lift.
    vec3 world = vec3(float(cell.x), groundY + lift, float(cell.y));
    vec3 right = modelMatrix[0].xyz;
    vec3 forward = modelMatrix[2].xyz;
    vec3 delta = world - centre;
    vMark = vec2(dot(delta, right) / dot(right, right), dot(delta, forward) / dot(forward, forward));
    gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
  }`;

export class SelectionRings {
  private readonly patches = new Map<number, THREE.BufferGeometry>();
  private readonly inks = new Map<string, THREE.ShaderMaterial>();
  readonly heights: THREE.DataTexture;
  private readonly contact: THREE.ShaderMaterial;

  constructor(terrain: THREE.Mesh, width: number, height: number) {
    const vertices = terrain.geometry.getAttribute('position');
    const field = new Float32Array(vertices.count);
    for (let i = 0; i < field.length; i++) field[i] = vertices.getY(i);
    this.heights = new THREE.DataTexture(field, width + 1, height + 1, THREE.RedFormat, THREE.FloatType);
    this.heights.needsUpdate = true;
    this.contact = new THREE.ShaderMaterial({
      uniforms: { groundHeights: { value: this.heights }, lift: { value: 0.025 } },
      transparent: true, depthWrite: false, toneMapped: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
      vertexShader: PROJECT_TO_TERRAIN,
      fragmentShader: `varying vec2 vMark; void main() {
        float r2 = dot(vMark, vMark);
        float core = 1.0 - smoothstep(0.02, 0.44, r2);
        float halo = 1.0 - smoothstep(0.08, 1.0, r2);
        float alpha = core * 0.28 + halo * halo * 0.14;
        if (alpha < 0.01) discard;
        gl_FragColor = vec4(0.022, 0.024, 0.028, alpha);
        #include <colorspace_fragment>
      }`,
    });
  }

  terrainPatch(radius: number): THREE.BufferGeometry {
    const span = Math.ceil(radius) + 1;
    let geo = this.patches.get(span);
    if (geo) return geo;
    const coords: number[] = [], indices: number[] = [];
    const stride = span * 2 + 1;
    for (let z = -span; z <= span; z++) {
      for (let x = -span; x <= span; x++) {
        const i = coords.length / 3;
        coords.push(x, 0, z);
        if (x < span && z < span) indices.push(i, i + stride, i + 1, i + 1, i + stride, i + stride + 1);
      }
    }
    geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(coords, 3));
    geo.setIndex(indices);
    this.patches.set(span, geo);
    return geo;
  }

  createContactShadow(radius: number): THREE.Mesh {
    const shadow = new THREE.Mesh(this.terrainPatch(radius), this.contact);
    shadow.renderOrder = 2;
    shadow.scale.set(radius * 0.96, 1, radius * 0.82);
    return shadow;
  }

  private ringInk(color: THREE.Color, hover: boolean, elevated: boolean): THREE.ShaderMaterial {
    const key = color.getHexString() + (hover ? 'h' : 's') + (elevated ? 'w' : '');
    let material = this.inks.get(key);
    if (!material) {
      material = new THREE.ShaderMaterial({
        uniforms: { ink: { value: color }, hover: { value: hover ? 1 : 0 },
          groundHeights: { value: this.heights }, lift: { value: hover ? 0.055 : 0.050 } },
        transparent: true,
        depthWrite: false,
        toneMapped: false,
        polygonOffset: true,
        polygonOffsetFactor: -4, polygonOffsetUnits: -4,
        vertexShader: elevated ? `uniform float lift; varying vec2 vMark;
          void main() {
            vMark = position.xz;
            vec4 p = modelMatrix * vec4(position, 1.0);
            p.y += lift;
            gl_Position = projectionMatrix * viewMatrix * p;
          }` : PROJECT_TO_TERRAIN,
        fragmentShader: `uniform vec3 ink; uniform float hover; varying vec2 vMark;
          void main() {
            float r = length(vMark);
            float aa = max(fwidth(r), 0.004);
            float stroke = 1.0 - smoothstep(aa * 0.16, aa * 1.05, abs(r - 0.88));
            float inner = 1.0 - smoothstep(0.0, aa * 0.88, abs(r - 0.795));
            float brass = (1.0 - smoothstep(aa * 0.15, aa * 0.9, min(abs(vMark.x), abs(vMark.y))))
              * (1.0 - smoothstep(0.020, 0.037 + aa, abs(r - 0.895)));
            float aura = 1.0 - smoothstep(0.02, 0.105, abs(r - 0.87));
            float opacity = max(stroke * mix(.80, .72, hover), max(.84 * brass, inner * mix(.36, .16, hover)));
            opacity = max(opacity, aura * .075);
            if (opacity < 0.015) discard;
            gl_FragColor = vec4(mix(ink, vec3(.76, .61, .38), brass * .67), opacity);
            #include <colorspace_fragment>
          }`,
      });
      this.inks.set(key, material);
    }
    return material;
  }

  setElevated(ring: THREE.Mesh, elevated: boolean): void {
    const { ink, hover } = (ring.material as THREE.ShaderMaterial).uniforms;
    ring.material = this.ringInk(ink!.value, hover!.value === 1, elevated);
  }

  create(radius: number, color: THREE.Color, hover: boolean, waterborne = false): THREE.Mesh {
    const ring = new THREE.Mesh(this.terrainPatch(radius * 1.15), this.ringInk(color, hover, waterborne));
    ring.scale.setScalar(radius * (hover ? 1.07 : 1.15));
    ring.renderOrder = 4;
    ring.visible = false;
    return ring;
  }

  dispose(): void {
    this.patches.forEach((g) => g.dispose());
    this.heights.dispose();
    this.contact.dispose();
    this.inks.forEach((m) => m.dispose());
  }
}
