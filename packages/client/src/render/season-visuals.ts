import * as THREE from 'three';
import { bridgeTileBounds, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { BATTLE_SKY_COLOR, BATTLE_SUN_COLOR, type BattleLighting } from './battle-lighting.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { setRiverFreeze } from './river-water.js';
import type { TerrainRig } from './terrain-builder.js';

type Season = NonNullable<RenderSnapshot['season']>;
type SeasonState = Pick<RenderSnapshot, 'season' | 'seasonProgress' | 'waterFrozen'>;

const daylight = (sun: number, sky: number) => ({ sun: new THREE.Color(sun), sky: new THREE.Color(sky) });
const summer = daylight(BATTLE_SUN_COLOR, BATTLE_SKY_COLOR);
const climate = {
  spring: { ...daylight(0xe9efd8, 0x9bc7d2), next: 'summer', weather: new THREE.Vector3(.82, 0, 0) },
  summer: { ...summer, next: 'autumn', weather: new THREE.Vector3() },
  autumn: { ...daylight(0xffd39f, 0xadacdd), next: 'winter', weather: new THREE.Vector3(0, .88, 0) },
  winter: { ...daylight(0xd9edff, 0xa6cafa), next: 'spring', weather: new THREE.Vector3(0, 0, .97) },
} satisfies Record<Season, ReturnType<typeof daylight> & { next: Season; weather: THREE.Vector3 }>;

const weatherVertex = /* glsl */ `
  uniform vec3 uFocus, uWeight;
  uniform vec2 uSpan, uMapSize;
  uniform sampler2D uFog;
  uniform float uTime, uPixelRatio;
  attribute float aKind;
  varying vec4 vWeather;
  void main() {
    bool rain = aKind < .5;
    bool leaf = aKind > .5 && aKind < 1.5;
    float weight = rain ? uWeight.x : leaf ? uWeight.y : uWeight.z;
    vWeather = vec4(aKind, 0., position.y, 0.);
    if (weight < .001) {
      gl_Position = vec4(2., 2., 2., 1.);
      gl_PointSize = 1.;
      return;
    }
    float fall = rain ? 1.06 : leaf ? .15 : .22;
    float wind = rain ? .115 : leaf ? .048 : .025;
    float life = fract(position.y + uTime * fall * (.8 + .35 * position.x));
    float spin = position.z * 23. + uTime * (1.55 + position.y);
    vec2 cell = vec2(fract(position.x - uTime * wind), position.z) * 2. - 1.;
    vec2 viewRight = vec2(viewMatrix[0][0], viewMatrix[2][0]);
    vec2 viewUp = normalize(vec2(viewMatrix[0][1], viewMatrix[2][1]));
    vec2 ground = uFocus.xz + viewRight * (cell.x * uSpan.x + (rain ? 0. : .8 * sin(spin)))
                          + viewUp * (cell.y * uSpan.y + (rain ? 0. : .65 * cos(spin * .73)));
    vec2 uv = ground / uMapSize;
    float known = 0.;
    if (all(greaterThanEqual(uv, vec2(0.))) && all(lessThan(uv, vec2(1.)))) known = texture2D(uFog, uv).g;
    float fade = smoothstep(.0, .09, life) * (1. - smoothstep(.81, 1., life));
    float y = uFocus.y + (1. - life) * (rain ? 9. : 7.) + .15;
    gl_Position = projectionMatrix * viewMatrix * vec4(ground.x, y, ground.y, 1.);
    float scale = clamp(19. / uSpan.x, .57, 1.22);
    float size = rain ? 15. : leaf ? 10. : 5.;
    gl_PointSize = size * scale * (.66 + .55 * position.z) * uPixelRatio;
    vWeather = vec4(aKind, weight * fade * known, position.y, spin);
  }`;

const weatherFragment = /* glsl */ `
  varying vec4 vWeather;
  void main() {
    vec2 p = (gl_PointCoord - .5) * 2.;
    float opacity;
    vec3 colour;
    if (vWeather.x < .5) {
      vec2 line = vec2(p.x + .42 * p.y, p.y);
      opacity = (1. - smoothstep(.04, .17, abs(line.x))) * (1. - smoothstep(.49, .97, abs(line.y))) * .4;
      colour = vec3(.63, .80, .85);
    } else if (vWeather.x < 1.5) {
      float turn = vWeather.w;
      vec2 q = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * p;
      float width = (.42 + .39 * abs(sin(turn * 1.72))) * (1. - abs(q.y) * .82);
      opacity = (1. - smoothstep(.91, 1., length(vec2(q.x / max(.08, width), q.y)))) * .8;
      colour = mix(vec3(.56, .085, .022), vec3(.93, .57, .095), vWeather.z);
      colour += vec3(.14, .11, .034) * (1. - smoothstep(.015, .15, abs(q.x)));
    } else {
      opacity = (1. - smoothstep(.14, .95, length(p))) * .78;
      colour = vec3(.83, .93, 1.);
    }
    float alpha = opacity * vWeather.y;
    if (alpha < .01) discard;
    gl_FragColor = vec4(colour, alpha);
    #include <colorspace_fragment>
  }`;

function weatherPoints(fog: THREE.DataTexture): THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial> {
  const counts = [152, 88, 160] as const;
  const count = counts[0] + counts[1] + counts[2];
  const positions = new Float32Array(count * 3), kinds = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    kinds[i] = i < counts[0] ? 0 : i < counts[0] + counts[1] ? 1 : 2;
    // Deterministic, unrelated phase, crosswind and along-view sequences.
    positions[i * 3] = (Math.imul(i + 1, 0x9e3779b9) >>> 0) / 0x100000000;
    positions[i * 3 + 1] = (Math.imul(i + 1, 0xbb67ae85) >>> 0) / 0x100000000;
    positions[i * 3 + 2] = (Math.imul(i + 1, 0xc2b2ae35) >>> 0) / 0x100000000;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('aKind', new THREE.BufferAttribute(kinds, 1));
  const material = new THREE.ShaderMaterial({
    name: 'Season weather', transparent: true, depthWrite: false, toneMapped: false,
    uniforms: {
      uFocus: { value: new THREE.Vector3() }, uWeight: { value: new THREE.Vector3() },
      uSpan: { value: new THREE.Vector2() }, uTime: { value: 0 }, uPixelRatio: { value: Math.min(devicePixelRatio || 1, 1.5) },
      uFog: { value: fog }, uMapSize: { value: new THREE.Vector2(fog.image.width, fog.image.height) },
    },
    vertexShader: weatherVertex, fragmentShader: weatherFragment,
  });
  const points = new THREE.Points(geo, material);
  points.name = 'Season rain, leaves and snow';
  points.frustumCulled = false; // Vertex positions are relative to the current camera.
  points.renderOrder = 12;
  return points;
}

/** Match winter passability: all shallows and deep runs of up to three tiles
 * enclosed between banks. The map is immutable, so build the texture once. */
function winterIceTexture({ terrain, width, height, bridges }: MapDocument): THREE.DataTexture {
  const mask = new Uint8Array(width * height);
  const isWater = (i: number) => terrain[i] === 'shallow_water' || terrain[i] === 'deep_water';
  for (let i = 0; i < mask.length; i++) if (terrain[i] === 'shallow_water') mask[i] = 255;
  const scan = (origin: number, span: number, stride: number): void => {
    for (let offset = 0; offset < span;) {
      if (!isWater(origin + offset * stride)) { offset++; continue; }
      const start = offset++;
      while (offset < span && isWater(origin + offset * stride)) offset++;
      if (!start || offset === span || offset - start > 3) continue;
      for (let j = start; j < offset; j++) mask[origin + j * stride] = 255;
    }
  };
  for (let row = 0; row < height; row++) scan(row * width, width, 1);
  for (let column = 0; column < width; column++) scan(column, height, width);
  for (const bridge of bridges ?? []) {
    const { minX, maxX, minY, maxY } = bridgeTileBounds(bridge);
    for (let y = minY; y <= maxY; y++) mask.fill(0, y * width + minX, y * width + maxX + 1);
  }
  const texture = new THREE.DataTexture(mask, width, height, THREE.RedFormat);
  texture.name = 'Winter crossings';
  texture.magFilter = texture.minFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

/** The field creates this only for snapshots with a season. One GPU batch
 * supplies all precipitation, with positions, fall speeds and gusts in GLSL. */
export class SeasonVisuals {
  private readonly sun = summer.sun.clone();
  private readonly sky = summer.sky.clone();
  private readonly targetSun = summer.sun.clone();
  private readonly targetSky = summer.sky.clone();
  private readonly targetWeather = new THREE.Vector3();
  private readonly weather = new THREE.Vector3();
  private points?: ReturnType<typeof weatherPoints>;
  private iceTiles?: THREE.DataTexture;
  private freeze = 0;
  private targetFreeze = 0;
  private clock = 0;

  constructor(
    private readonly scene: THREE.Scene,
    private readonly light: BattleLighting,
    private readonly terrain: TerrainRig,
    private readonly map: MapDocument,
  ) {}

  get iceCover(): number { return this.freeze; }

  isIceTile(index: number): boolean {
    const mask = this.iceTiles?.image.data as Uint8Array | undefined;
    return mask?.[index] === 255;
  }

  sync(snapshot: SeasonState): void {
    if (snapshot.season === undefined) return;
    const now = climate[snapshot.season], next = climate[now.next];
    const transition = THREE.MathUtils.smoothstep(snapshot.seasonProgress ?? 0, .8, 1);
    this.targetSun.copy(now.sun).lerp(next.sun, transition);
    this.targetSky.copy(now.sky).lerp(next.sky, transition);
    this.targetWeather.copy(now.weather).lerp(next.weather, transition);
    this.targetFreeze = snapshot.waterFrozen === true ? 1 : 0;
  }

  frame(dt: number, rig: IsometricCameraRig): void {
    const blend = 1 - Math.exp(-5 * dt);
    this.light.tintDaylight(this.sun.lerp(this.targetSun, blend), this.sky.lerp(this.targetSky, blend));
    const next = THREE.MathUtils.lerp(this.freeze, this.targetFreeze, blend);
    const freeze = Math.abs(next - this.targetFreeze) < .001 ? this.targetFreeze : next;
    if (freeze !== this.freeze && this.terrain.waterMesh.visible) {
      this.iceTiles ??= winterIceTexture(this.map);
      setRiverFreeze(this.terrain.waterMesh.material, freeze, this.iceTiles);
    }
    this.freeze = freeze;

    this.weather.lerp(this.targetWeather, blend);
    if (this.weather.lengthSq() < .000025) {
      if (this.points) this.points.visible = false;
      return;
    }
    if (!this.points) {
      this.points = weatherPoints(this.terrain.fogTexture);
      this.scene.add(this.points);
    }
    this.points.visible = true;
    const u = this.points.material.uniforms;
    const camera = rig.camera;
    this.clock += dt;
    (u.uFocus!.value as THREE.Vector3).copy(rig.target);
    (u.uWeight!.value as THREE.Vector3).copy(this.weather);
    (u.uSpan!.value as THREE.Vector2).set(camera.right + 1.4, camera.top / Math.max(.42, camera.matrixWorld.elements[9]!) + 3);
    u.uTime!.value = this.clock;
    u.uPixelRatio!.value = Math.min(devicePixelRatio || 1, 1.5);
  }

  dispose(): void {
    this.light.tintDaylight(summer.sun, summer.sky);
    if (this.iceTiles) setRiverFreeze(this.terrain.waterMesh.material, 0);
    this.iceTiles?.dispose();
    this.points?.removeFromParent();
    this.points?.geometry.dispose();
    this.points?.material.dispose();
  }
}
