import * as THREE from 'three';
import { FogState, type MapBridge, type MapDocument } from '@empire/contracts';
import { FOG_GLSL, type TerrainRig } from './terrain-builder.js';

const MAX_APPROACH_PARTS = 2048, MAX_WAKES = 512;
const UPSTREAM_PIGMENT = new THREE.Color('#d6e8df');
const stoneBents = [-2.755/6, -1/6, 1/6, 2.755/6];
const oakBents = [-.825/1.98, -.275/1.98, .275/1.98, .825/1.98];
const fallbackBents = [-.47, .47];

export interface BridgePier { x: number; z: number; width: number }
export interface BridgeFootprint {
  style: MapBridge['style']; acrossX: boolean; cross: number; width: number; first: number; last: number;
}

/** Stations and face offsets follow the sculpted oak pile pairs and the masonry cutwaters. */
export function collectBridgePiers(piers: BridgePier[], footprint: BridgeFootprint, center: number,
  from: number, to: number, bayLength: number, fallback: boolean): void {
  const { style, width, acrossX, cross } = footprint;
  const oak = style === 'wood';
  for (const station of fallback ? fallbackBents : oak ? oakBents : stoneBents) {
    const along = center + station * bayLength;
    if (along < from || along >= to) continue;
    const face = fallback ? .56/1.04 : oak ? .5 : (Math.abs(station) < .4 ? 1.12 : .95)/1.475;
    for (const side of [-1, 1]) {
      const across = cross + side * width * face;
      piers.push({ x: acrossX ? along : across, z: acrossX ? across : along,
        width: Math.min(.62, Math.max(.23, width * (oak || fallback ? .21 : .34))) });
    }
  }
}

const wetAt = (map: MapDocument, x: number, z: number): boolean => {
  if (x < 0 || z < 0 || x >= map.width || z >= map.height) return false;
  const t = map.terrain[Math.floor(z) * map.width + Math.floor(x)];
  return t === 'deep_water' || t === 'shallow_water';
};

// One chipped piece of dress stone, reused for slate, hand-hewn sleepers and embedded gravel.
function chippedBlock(): THREE.BufferGeometry {
  const xz = [[-.49,-.34],[-.38,-.49],[.36,-.5],[.49,-.39],[.50,.33],[.36,.48],[-.38,.50],[-.5,.37]];
  const vertices: number[] = [], uvs: number[] = [];
  const vertex = (i: number, level: number) => {
    const [x,z] = xz[i]!;
    const inset = level === 2 ? .91 : 1;
    vertices.push(x!*inset, [-.65,.25,.5][level]!, z!*inset); uvs.push(x!+.5,z!+.5);
  };
  for (let i = 0; i < xz.length; i++) {
    const next = (i + 1) % xz.length;
    for (let j = 0; j < 2; j++) {
      vertex(i,j); vertex(i,j+1); vertex(next,j+1);
      vertex(i,j); vertex(next,j+1); vertex(next,j);
    }
    if (i > 0 && i < xz.length-1) { vertex(0,2); vertex(next,2); vertex(i,2); }
  }
  // Soil uses the same draw, but follows the terrain's two triangles per tile.
  // Non-overlapping faces let its alpha taper into the grass without a stamp grid.
  const blockVertices = vertices.length / 3;
  for (const [x,z] of [[0,0],[0,1],[1,0],[1,0],[0,1],[1,1]] as const) {
    vertices.push(x-.5,0,z-.5);
    uvs.push(x,z);
  }
  const face = new Float32Array(vertices.length / 3);
  face.fill(1,blockVertices);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('aSoilFace', new THREE.BufferAttribute(face,1));
  geo.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.computeVertexNormals();
  return geo;
}

interface Part { pose: THREE.Matrix4; tint: THREE.Color; surface: number; tile: number; approach: number[]; heights?: number[] }
interface DetailBatch { mesh: THREE.InstancedMesh; tiles: Uint32Array; count: [number, number, number]; liveOnly: boolean }

function bankMaterial(terrain: TerrainRig, texture?: THREE.Texture, earth?: THREE.Texture): THREE.MeshStandardMaterial {
  const mat = new THREE.MeshStandardMaterial({ name: 'Bank stone, sleeper and gravel', map: texture ?? null,
    roughness: .96, transparent: true, depthWrite: true });
  mat.customProgramCacheKey = () => earth ? 'bridge-bank-earth' : 'bridge-bank';
  mat.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, terrain.waterMesh.material.uniforms);
    if (earth) shader.uniforms.uApproachEarth = { value:earth };
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>
      attribute float aSurface, aSoilFace; attribute vec4 aApproach, aHeights;
      varying float vSurface; varying vec2 vGround, vLocal, vPath;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        if ((aSurface < .5) != (aSoilFace > .5)) transformed = vec3(0.);
        else if (aSoilFace > .5)
          transformed.y = mix(mix(aHeights.x,aHeights.y,uv.x),mix(aHeights.z,aHeights.w,uv.x),uv.y);
        vSurface = aSurface; vLocal = position.xz;
        vGround = (instanceMatrix * vec4(position,1.)).xz;
        vec2 delta = vGround-aApproach.xy;
        vec2 road = abs(aApproach.z)<1.5 ? delta.xy : delta.yx;
        vPath = vec2(road.x*sign(aApproach.z),road.y*aApproach.w);`);
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
      ${FOG_GLSL}
      varying float vSurface; varying vec2 vLocal,vPath; uniform bool fullyVisible;
      ${earth ? 'uniform sampler2D uApproachEarth;' : ''}`)
      .replace('#include <map_fragment>', `
        vec4 tile = fullyVisible ? vec4(1.) : texture2D(uFogTex, (floor(vGround)+.5)*uTileSize);
        if (tile.g < .5) discard;
        vec4 vision = fieldVisibility(vGround,tile.r);
        if (vision.x < .035) discard;
        float grit = fieldNoise(vGround*18.);
        if (vSurface < .5) {
          // Let the actual turf or sand show between two wheel-worn tracks and through the verge.
          float variation = fieldNoise(vGround * 2.);
          float track = abs(vPath.y + .11*sin(vPath.x*1.8 + variation*2.));
          float edge = 1.-smoothstep(.65,1.04,track + (variation-.5)*.22);
          float end = (1.-smoothstep(.25,1.6,vPath.x + (variation-.5)*.40))*smoothstep(-.28,-.02,vPath.x);
          float rut = 1.-smoothstep(.08,.30,abs(track-.39));
          diffuseColor.a *= edge * end * (.46 + .23*rut) * (.82 + .18*grit);
          if (diffuseColor.a < .025) discard;
          diffuseColor.rgb *= (.91+.12*grit);
          ${earth ? 'diffuseColor.rgb *= .79 + .38*texture2D(uApproachEarth,vGround*.55).rgb;' : ''}
        } else if (vSurface > 1.5) {
          float grain = fieldNoise(vec2(vLocal.x*3.5,vLocal.y*42.) + .35*grit);
          diffuseColor.rgb *= .75+.49*grain;
        } else {
          #ifdef USE_MAP
            float mineral = dot(texture2D(map,vGround*1.3).rgb,vec3(.3,.57,.13));
            diffuseColor.rgb *= .79 + .50*mineral;
          #endif
          diffuseColor.rgb *= .92+.18*grit;
        }`)
      .replace('#include <fog_fragment>', `#include <fog_fragment>
        if (tile.r < .99) gl_FragColor.rgb = fieldFog(gl_FragColor.rgb,vision,1.);`);
  };
  return mat;
}

function bankApproaches(map: MapDocument, terrain: TerrainRig, footprints: BridgeFootprint[],
  texture?: THREE.Texture, earth?: THREE.Texture): DetailBatch | undefined {
  const steps: Part[] = [], gravel: Part[] = [];
  let seed = map.seed | 0;
  const random = () => ((seed = Math.imul(seed,1664525) + 1013904223 | 0) >>> 0) / 4294967296;
  const normal = new THREE.Vector3();
  for (const { first, last, cross, width, acrossX, style } of footprints) {
    const wood = style === 'wood', eastern = style === 'east_asia';
    for (const side of [-1,1]) {
      const edge = side < 0 ? first : last;
      const approach = [acrossX ? edge : cross, acrossX ? cross : edge, side*(acrossX ? 1 : 2), 2/width];
      const outer = edge + side*1.85, inner = edge - side*.30;
      for (let along = Math.floor(Math.min(inner,outer)); along < Math.ceil(Math.max(inner,outer)); along++) {
        for (let t = Math.floor(cross-width*.62); t < Math.ceil(cross+width*.62); t++) {
          const x = acrossX ? along : t, z = acrossX ? t : along;
          if (x < 0 || z < 0 || x >= map.width || z >= map.height || wetAt(map,x,z) || steps.length >= MAX_APPROACH_PARTS) continue;
          const tile = z*map.width+x, land = map.terrain[tile];
          const tint = new THREE.Color(land === 'sand' ? 0xac9b7f : land === 'snow' ? 0x989d95 : 0x827b60);
          const ground = terrain.getHeightAtWorld, y = ground(x+.5,z+.5);
          const heights = [ground(x,z),ground(x+1,z),ground(x,z+1),ground(x+1,z+1)].map(h => h-y+.010);
          steps.push({ pose:new THREE.Matrix4().makeTranslation(x+.5,y,z+.5), surface:0, tint, approach, heights, tile });
        }
      }
      const lay = (parts: Part[], d: number, across: number, w: number, h: number, l: number,
        angle: number, surface: number, hex: number, lift: number) => {
        if (parts.length >= MAX_APPROACH_PARTS) return;
        const along = edge + side*d;
        const x = acrossX ? along : cross+across, z = acrossX ? cross+across : along;
        if (x < 0 || z < 0 || x >= map.width || z >= map.height || wetAt(map,x,z)) return;
        // Transform the plan footprint onto the local bank tangent; keep the riser vertical.
        terrain.getNormalAtWorld(x,z,normal);
        const a = angle + (acrossX ? Math.PI/2 : 0), c = Math.cos(a), s = Math.sin(a);
        const dx = -normal.x/Math.max(.12,normal.y), dz = -normal.z/Math.max(.12,normal.y);
        const pose = new THREE.Matrix4().set(c*w,0,-s*l,x, (c*dx+s*dz)*w,h,(-s*dx+c*dz)*l,
          terrain.getHeightAtWorld(x,z)+lift, s*w,0,c*l,z, 0,0,0,1);
        parts.push({ pose, surface, approach, tint: new THREE.Color(hex).multiplyScalar(.95+.10*random()),
          tile: Math.floor(x)+map.width*Math.floor(z) });
      };
      const shoulder = (random() - .5) * .24;
      for (let row = wood ? 0 : -2; row < (wood ? 2 : 3); row++) {
        // A sill under the last planks, then timber and individual stones settling into the bank.
        const slabs = wood ? Math.max(1,Math.ceil(width/1.8)) : Math.min(9,Math.max(2,Math.ceil(width/.57)));
        for (let j = 0; j < slabs; j++) {
          const stagger = wood || !j ? 0 : (Math.abs(row)%2-.5)*.39;
          const next = wood || j+1===slabs ? 0 : (Math.abs(row)%2-.5)*.39;
          const left = (j+stagger)/slabs, right = (j+1+next)/slabs;
          const crossAt = .5*(left+right)-.5, outer = Math.max(0,row);
          if (!wood && row === 2 && (Math.abs(crossAt) > .30 || random() < .30)) continue;
          const roadAt = .07 + row*.27 + (wood ? .025 : .045)*random() + outer*shoulder*crossAt;
          const length = width*(right-left)*(wood ? (row ? .63 : .96) : .96 - outer*.055);
          const step = wood ? (row ? .15 : .20) : .25 - outer*.020 + .035*random();
          const shade = wood ? (row ? 0x695744 : 0x78644e) : eastern ? 0x797d79 : 0x8a806d;
          lay(steps,roadAt,(crossAt+(wood && row ? shoulder : 0))*width,length,.066-outer*.01,step,
            (random()-.5)*(.035+outer*.065),wood ? 2 : 1,shade,.011-outer*(wood ? .029 : .009));
        }
      }
      for (const flank of [-1,1]) {
        const drift = .15 + random()*.76, verge = (.44+random()*.12)*width*flank;
        const pieces = 3 + Math.floor(random()*Math.min(8,2+width*1.7));
        for (let j=0; j<pieces; j++) {
          const d = drift+(random()-.5)*.62, crossAt = verge+(random()-.5)*.32;
          const size = .039 + .09*random();
          lay(gravel,d,crossAt,size,.031+size*.13,size*(.56+.34*random()),random()*Math.PI,1,
            eastern ? 0x797f77 : 0x867e6d,-.002);
        }
      }
    }
  }
  if (!steps.length && !gravel.length) return;
  const stones = gravel.slice(0,MAX_APPROACH_PARTS-steps.length);
  const parts = steps.concat(stones.filter((_,i)=>!(i%2)), stones.filter((_,i)=>i%2));
  const geo = chippedBlock();
  geo.setAttribute('aSurface',new THREE.InstancedBufferAttribute(Float32Array.from(parts,p=>p.surface),1));
  geo.setAttribute('aApproach',new THREE.InstancedBufferAttribute(Float32Array.from(parts.flatMap(p=>p.approach)),4));
  geo.setAttribute('aHeights',new THREE.InstancedBufferAttribute(Float32Array.from(parts.flatMap(p=>p.heights ?? [0,0,0,0])),4));
  const mesh = new THREE.InstancedMesh(geo,bankMaterial(terrain,texture,earth),parts.length);
  mesh.name = 'Bridge bank approaches';
  parts.forEach((p,i) => { mesh.setMatrixAt(i,p.pose); mesh.setColorAt(i,p.tint); });
  mesh.receiveShadow = true;
  return { mesh, tiles: Uint32Array.from(parts,p=>p.tile), liveOnly:false,
    count: [steps.length, Math.ceil((parts.length+steps.length)/2), parts.length] };
}

function pierWakes(map: MapDocument, terrain: TerrainRig, piers: BridgePier[]): DetailBatch | undefined {
  const contacts = piers.filter(p => wetAt(map,p.x,p.z)).slice(0,MAX_WAKES);
  const wet = contacts.filter((_,i)=>!(i%2)).concat(contacts.filter((_,i)=>i%2));
  if (!wet.length) return;
  const waterGeo = terrain.waterMesh.geometry;
  const positions = waterGeo.getAttribute('position'), flows = waterGeo.getAttribute('aFlow');
  const tiles = Uint32Array.from(wet,p=>Math.floor(p.x)+map.width*Math.floor(p.z));
  const wetCells = new Set(tiles), directions = new Map<number,number>();
  // The terrain emits one shared-current sample at the centre of each water fan.
  for (let i = 0; i < positions.count; i++) {
    const x = positions.getX(i), z = positions.getZ(i);
    if (x%1 !== .5 || z%1 !== .5) continue;
    const tile = Math.floor(x)+map.width*Math.floor(z);
    if (wetCells.has(tile)) directions.set(tile,i);
  }
  const geo = new THREE.PlaneGeometry(1,1).rotateX(-Math.PI/2);
  const masks = new Float32Array(wet.length);
  geo.setAttribute('aWetMask',new THREE.InstancedBufferAttribute(masks,1));
  const material = new THREE.ShaderMaterial({ name:'Current at bridge piers', transparent:true, depthWrite:false,
    uniforms: { ...terrain.waterMesh.material.uniforms, uTint:{ value:UPSTREAM_PIGMENT } },
    vertexShader: `attribute float aWetMask;
      varying vec2 vLocal,vGround,vSource; varying float vMask;
      void main() {
        vec4 world = modelMatrix * instanceMatrix * vec4(position,1.);
        vLocal = position.xz*2.; vGround = world.xz; vSource = instanceMatrix[3].xz; vMask = aWetMask;
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: `uniform sampler2D uFogTex,uIceTiles; uniform vec2 uTileSize; uniform bool fullyVisible;
      uniform float uTime, uFreezeFactor; uniform vec3 uTint;
      varying vec2 vLocal,vGround,vSource; varying float vMask;
      void main() {
        vec2 cell = floor(vGround)-floor(vSource)+1.;
        if (min(cell.x,cell.y)<0. || max(cell.x,cell.y)>2. ||
          mod(floor(vMask / exp2(cell.y*3.+cell.x)),2.)<.5) discard;
        vec4 tile = fullyVisible ? vec4(1.) : texture2D(uFogTex,(floor(vGround)+.5)*uTileSize);
        if (tile.r < .70 || tile.b < .98 || tile.g < .5) discard;
        float ice = uFreezeFactor>0. ? uFreezeFactor*texture2D(uIceTiles,vGround*uTileSize).r : 0.;
        float phase = dot(vSource,vec2(1.73,2.51));
        vec2 p = vLocal; p.y += .023*sin(13.*p.x+phase+.9*uTime);
        float radius = length(vec2(p.x+.12,p.y*1.15));
        float band = fract(radius*2.8-uTime*.42+phase);
        float rings = smoothstep(.08,.28,band)*(1.-smoothstep(.28,.51,band));
        float bow = (1.-smoothstep(-.06,.46,p.x))*(1.-smoothstep(.48,.89,radius));
        float wake = (1.-smoothstep(.06,.17,abs(abs(p.y)-(.14+.38*p.x))))*
          smoothstep(.03,.45,p.x)*(1.-smoothstep(.51,.96,p.x));
        float flecks = .75+.25*sin(18.*p.y+4.*p.x+phase-uTime);
        float alpha = (rings*bow*.38+wake*flecks*.29)*smoothstep(.10,.24,radius)*(1.-ice);
        if (alpha<.009) discard;
        gl_FragColor = vec4(uTint,alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` });
  const mesh = new THREE.InstancedMesh(geo,material,wet.length);
  mesh.name = 'Bridge pier wakes'; mesh.renderOrder = terrain.waterMesh.renderOrder+1;
  const matrix = new THREE.Matrix4();
  wet.forEach(({x,z,width}, i) => {
    const a = directions.get(tiles[i]!)!;
    const c = flows.getX(a), s = flows.getY(a);
    const h = (wx: number,wz: number) => terrain.getWaterHeightAtWorld(wx,wz);
    const dx = (h(x+.035,z)-h(x-.035,z))/.07, dz = (h(x,z+.035)-h(x,z-.035))/.07;
    const l = width*1.95, w = width*1.4;
    matrix.set(c*l,0,-s*w,x, (c*dx+s*dz)*l,1,(-s*dx+c*dz)*w,h(x,z)+.012, s*l,0,c*w,z, 0,0,0,1);
    mesh.setMatrixAt(i,matrix);
    for (let j=-1; j<=1; j++) for (let k=-1; k<=1; k++) {
      if (wetAt(map,Math.floor(x)+k,Math.floor(z)+j)) masks[i]! += 1 << ((j+1)*3+k+1);
    }
  });
  return { mesh, tiles, liveOnly:true, count:[0,Math.ceil(wet.length/2),wet.length] };
}

// Bake soft deck occlusion into the water fan once. Row bins limit tests to nearby spans.
function shadeBelowBridges(geometry: THREE.BufferGeometry, footprints: BridgeFootprint[]): void {
  const rows = new Map<number, BridgeFootprint[]>();
  for (const span of footprints) {
    const near = span.acrossX ? span.cross - span.width / 2 : span.first;
    const far = span.acrossX ? span.cross + span.width / 2 : span.last;
    for (let z = Math.floor(near - 1); z <= Math.ceil(far + 1); z++) {
      const row = rows.get(z);
      if (row) row.push(span);
      else rows.set(z, [span]);
    }
  }
  const position = geometry.getAttribute('position');
  const shade = new Uint8Array(position.count);
  for (let i = 0; i < position.count; i++) {
    const x = position.getX(i), z = position.getZ(i);
    const spans = rows.get(Math.floor(z));
    if (!spans) continue;
    for (const span of spans) {
      const along = span.acrossX ? x : z, across = span.acrossX ? z : x;
      const edge = Math.max(span.first - along, along - span.last, Math.abs(across - span.cross) - span.width / 2);
      const coverage = 1 - THREE.MathUtils.smoothstep(edge, -.3, .85);
      shade[i] = Math.max(shade[i]!, Math.round(255 * coverage));
    }
  }
  geometry.setAttribute('aBridgeShade', new THREE.BufferAttribute(shade, 1, true));
}

/** Two scene-wide immutable instance buffers. Fog and quality switches only change draw ranges. */
export class BridgeAtmosphere {
  private readonly batches: DetailBatch[] = [];
  private revision = -1;
  private detail = -1;

  constructor(group: THREE.Group, map: MapDocument, terrain: TerrainRig, footprints: BridgeFootprint[],
    piers: BridgePier[], texture?: THREE.Texture, earth?: THREE.Texture) {
    shadeBelowBridges(terrain.waterMesh.geometry, footprints);
    for (const batch of [bankApproaches(map,terrain,footprints,texture,earth),pierWakes(map,terrain,piers)]) {
      if (!batch) continue;
      batch.mesh.computeBoundingSphere();
      batch.mesh.visible = false;
      group.add(batch.mesh); this.batches.push(batch);
    }
  }

  update(grid: Uint8Array, revision: number, detail: 0|1|2): void {
    if (detail === this.detail && revision === this.revision) return;
    this.detail = detail; this.revision = revision;
    for (const { mesh, tiles, count, liveOnly } of this.batches) {
      mesh.count = count[detail];
      mesh.visible = false;
      const threshold = liveOnly ? FogState.VISIBLE : FogState.EXPLORED;
      for (let i=0; i<mesh.count; i++) {
        if (grid[tiles[i]!]! >= threshold) { mesh.visible = true; break; }
      }
    }
  }

  dispose(): void {
    for (const { mesh } of this.batches) {
      mesh.removeFromParent(); mesh.geometry.dispose();
      (mesh.material as THREE.Material).dispose(); mesh.dispose();
    }
  }
}
