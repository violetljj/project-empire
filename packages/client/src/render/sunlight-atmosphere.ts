import * as THREE from 'three';
import { FogState, type EntityId, type MapDocument } from '@empire/contracts';
import type { BuildingBase } from './building-lifecycle-fx.js';

// Read the actual tile before feathering inwards. Interpolation must not reveal its neighbour.
export const visibleGroundGLSL = /* glsl */ `
  uniform sampler2D uFog;
  uniform vec2 uInvSize;
  float sight(vec2 p) {
    if (any(lessThan(p, vec2(0.))) || any(greaterThanEqual(p * uInvSize, vec2(1.)))) return 0.;
    vec4 cell = texture2D(uFog, (floor(p) + .5) * uInvSize);
    vec4 edge = texture2D(uFog, p * uInvSize);
    return cell.b * smoothstep(.32, .93, edge.b) * smoothstep(.30, .74, edge.a);
  }`;

interface Clearing { x: number; z: number; radius: number }
const motesPerClearing = 4;
const ambientEnabled = new WeakMap<THREE.Scene, boolean>();
export function setAmbientParticles(scene: THREE.Scene, enabled: boolean): void { ambientEnabled.set(scene, enabled); }
export function hasAmbientParticles(scene: THREE.Scene): boolean { return ambientEnabled.get(scene) ?? true; }

/** One point batch for clearings and courtyards. A patch stays fixed in the world as the camera pans. */
export class SunlightMotes extends THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial> {
  private readonly groves: Clearing[] = [];
  private readonly yards = new Map<EntityId, Clearing>();
  private dirty = true;
  private lastRevision = -1;
  private readonly width: number;

  constructor(map: MapDocument, uniforms: Record<string, THREE.IUniform>) {
    super(new THREE.BufferGeometry(), new THREE.ShaderMaterial({
      name: 'Sunlit motes', transparent: true, depthWrite: false,
      uniforms,
      vertexShader: `uniform sampler2D uFog;
        uniform vec2 uInvSize;
        uniform float uTime;
        uniform vec3 uFocus;
        uniform sampler2D uLand;
        varying float vLight;
        float groundY(vec2 p) { return texture2D(uLand, (floor(p)+.5)*uInvSize).r*6.; }
        void main() {
          vec2 anchor = position.xz;
          vec2 windowDist = abs(anchor - uFocus.xz);
          float zone = 1.-smoothstep(24.,36.,max(windowDist.x, windowDist.y));
          if (zone <= 0.) { gl_Position = vec4(2.,2.,2.,1.); return; }
          float lane = float(gl_VertexID % ${motesPerClearing});
          float phase = dot(anchor,vec2(.431,.783)) + lane*2.39996;
          float depth = fract(phase*.75488);
          float orbit = phase + uTime*(.065+.034*depth);
          float radius = position.y*(.48+.66*fract(phase*1.317));
          vec2 wind = vec2(.44,.19)*sin(uTime*.31 + phase*.17);
          vec2 p = anchor + radius*vec2(cos(orbit), sin(orbit)*.84) + wind;
          float h = .48 + 1.45*depth + .17*sin(phase + uTime*.32);
          vec4 worldPosition = vec4(p.x, groundY(p)+h, p.y, 1.);
          // Also mask the ground behind the speck. A raised point can project over unrevealed tiles.
          vec2 retreat = vec2(viewMatrix[0].z, viewMatrix[2].z) / max(.32, viewMatrix[1].z);
          vec2 behind = p - retreat*h;
          behind = p - retreat*max(0.,worldPosition.y-groundY(behind));
          ivec2 cell = ivec2(floor(behind));
          float visible = 0.;
          if (all(greaterThanEqual(cell,ivec2(0))) && all(lessThan(cell,textureSize(uFog,0))))
            visible = texelFetch(uFog,cell,0).b;
          float shaft = smoothstep(-.80,.65,sin(dot(p,vec2(.90,-.53)) + .23*uTime + .9*cos(anchor.x*.37)));
          vLight = zone*visible*(.15+.25*shaft)*(.65+.35*depth);
          gl_Position = projectionMatrix*viewMatrix*worldPosition;
          gl_PointSize = clamp((.017+.016*depth)*projectionMatrix[1][1]*500., 1.35, 3.4);
        }`,
      fragmentShader: `
        varying float vLight;
        void main() {
          float disc = 1.-smoothstep(.04,.50,length(gl_PointCoord-.5));
          float alpha = disc*vLight;
          if (alpha < .014) discard;
          gl_FragColor = vec4(mix(vec3(.82,.56,.22),vec3(1.28,.98,.54),disc),alpha);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }));
    this.name = 'Sunlit motes';
    this.width = map.width;
    this.frustumCulled = false;
    const occupied = new Set<number>();
    for (const { defId, tileX, tileY } of map.placements) {
      if (!defId.endsWith('_tree')) continue;
      const cell = Math.floor(tileX / 5) + Math.ceil(map.width / 5) * Math.floor(tileY / 5);
      if (occupied.has(cell)) continue;
      occupied.add(cell);
      this.groves.push({ x: tileX + .5, z: tileY + .5, radius: 2.65 });
    }
  }

  addYard(id: EntityId, { x, z, halfX, halfZ }: BuildingBase): void {
    this.yards.set(id, { x, z, radius: Math.max(halfX, halfZ) + 1.1 });
    this.dirty = true;
  }

  removeYard(id: EntityId): void {
    if (this.yards.delete(id)) this.dirty = true;
  }

  update(fog: Uint8Array | null, revision: number): void {
    if (!this.dirty && this.lastRevision === revision) {
      this.visible = this.geometry.drawRange.count > 0;
      return;
    }
    this.dirty = false;
    this.lastRevision = revision;
    const count = (this.groves.length + this.yards.size) * motesPerClearing;
    this.visible = count > 0;
    if (!count) { this.geometry.setDrawRange(0, 0); return; }
    let points = this.geometry.getAttribute('position') as THREE.BufferAttribute | undefined;
    if (!points || points.count < count) {
      this.geometry.dispose();
      this.geometry = new THREE.BufferGeometry();
      points = new THREE.Float32BufferAttribute(new Float32Array(3*Math.max(count, (points?.count ?? 32)*2)), 3);
      this.geometry.setAttribute('position', points.setUsage(THREE.DynamicDrawUsage));
    }
    let index = 0;
    let changed = false;
    const write = (patch: Clearing) => {
      if (fog && fog[Math.floor(patch.z)*this.width+Math.floor(patch.x)] !== FogState.VISIBLE) return;
      if (points.getX(index) !== patch.x || points.getY(index) !== Math.fround(patch.radius) || points.getZ(index) !== patch.z) {
        for (let i = index; i < index+motesPerClearing; i++) points.setXYZ(i, patch.x, patch.radius, patch.z);
        points.addUpdateRange(index*3, motesPerClearing*3);
        changed = true;
      }
      index += motesPerClearing;
    };
    this.groves.forEach(write);
    this.yards.forEach(write);
    if (changed) points.needsUpdate = true;
    this.geometry.setDrawRange(0, index);
    this.visible = index > 0;
  }
}
