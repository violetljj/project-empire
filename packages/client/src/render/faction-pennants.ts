import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import { FogState, TEAM_COLORS, type EntityDef, type EntityRenderState } from '@empire/contracts';
import type { FogSubject } from './scenery-fog.js';

interface PennantNode {
  root: THREE.Group;
  model: THREE.Group;
  entity: EntityRenderState;
  modelHeight: number;
  inView: boolean;
  factionColorIndex: number | undefined;
  fog: Pick<FogSubject, 'state'>;
}

interface Standard {
  node: PennantNode;
  ownership: 'ownerId' | 'sacredOwnerId' | 'waystationOwnerId';
  anchor?: THREE.Vector3;
  scale: number;
  colorIndex?: number;
  working?: boolean;
  lastPose: THREE.Matrix4;
}

const dyes = TEAM_COLORS.map(hex => new THREE.Color(hex));
const pennantTags = new Set([
  'town_center', 'castle', 'wonder', 'unique_building', 'landmark',
  'tower', 'outpost', 'sacred_site', 'trade_waystation',
]);
const roofSamples = [[.11, .06], [-.19, -.13], [.26, .24], [-.27, .25], [0, 0]] as const;

/** One continuous piece of cloth with a forked fly, a turned wood staff and a brass spearhead. */
function pennantGeometry(): THREE.BufferGeometry {
  const positions: number[] = [], colors: number[] = [], uv: number[] = [], cloth: number[] = [], indices: number[] = [];
  const white = new THREE.Color(0xffffff), wood = new THREE.Color(0x966940), brass = new THREE.Color(0xd4a45c);
  function vertex(x: number, y: number, z: number, paint: THREE.Color, u: number, v: number, fabric: number) {
    positions.push(x,y,z); colors.push(paint.r,paint.g,paint.b); uv.push(u,v); cloth.push(fabric);
  }
  const columns = 12, rows = 4;
  for (let j = 0; j <= rows; j++) {
    const v = j / rows, reach = 1.04 - .28 * (1 - Math.abs(2*v - 1));
    for (let i = 0; i <= columns; i++) {
      const u = i / columns;
      vertex(.022 + u*reach, .39 + .44*v - .055*u, 0, white, u, v, 1);
      const a = j * (columns + 1) + i;
      if (i < columns && j < rows) indices.push(a,a+1,a+columns+1, a+1,a+columns+2,a+columns+1);
    }
  }
  const profile = [
    [-.16,.024,wood], [.79,.017,wood], [.80,.032,brass], [.835,.032,brass],
    [.85,.018,wood], [.885,.016,brass], [.92,.037,brass], [1.005,.002,brass],
  ] as const;
  const start = cloth.length, sides = 8;
  for (let band = 0; band < profile.length; band++) {
    const [y, radius, paint] = profile[band]!;
    for (let i = 0; i < sides; i++) {
      const angle = i * 2 * Math.PI / sides;
      vertex(radius*Math.cos(angle),y,radius*Math.sin(angle),paint,0,0,0);
      const a = start + band*sides + i, b = start + band*sides + (i+1)%sides;
      if (band+1 < profile.length) indices.push(a,a+sides,b, b,a+sides,b+sides);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
  geometry.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));
  geometry.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
  geometry.setAttribute('fabric',new THREE.Float32BufferAttribute(cloth,1));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

function clothMaterial(time: { value: number }): THREE.MeshStandardMaterial {
  const material = new THREE.MeshStandardMaterial({
    vertexColors: true, side: THREE.DoubleSide, roughness: .87, envMapIntensity: .38,
  });
  material.name = 'Woven field colours';
  material.onBeforeCompile = shader => {
    shader.uniforms.uWindTime = time;
    shader.vertexShader = `uniform float uWindTime; attribute float fabric; varying vec3 vPennant;
      ` + shader.vertexShader
      .replace('#include <color_vertex>', THREE.ShaderChunk.color_vertex.replace(
        'vColor.xyz *= instanceColor.xyz;', 'vColor.xyz *= mix(vec3(1.0), instanceColor.xyz, fabric);'))
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
        vPennant = vec3(uv, fabric);
        float x = max(0.0, position.x - .022);
        // An active workshop flies a wider standard; its existing instance
        // axes also distinguish the stronger wind without another GPU stream.
        float working = step(length(instanceMatrix[1].xyz)*1.08, length(instanceMatrix[0].xyz));
        float phase = dot(instanceMatrix[3].xz, vec2(.21,.17)) - uWindTime * (2.65 + .8*working);
        float wave = 6.5*x + phase + position.y*.8;
        float ripple = 10.0*x + phase*1.6 - position.y;
        float gust = 1.0 + .36*working;
        float billow = gust*(.10*sin(wave) + .027*sin(ripple));
        if (fabric > .5) {
          objectNormal = normalize(vec3(-(billow + gust*x*(.65*cos(wave) + .27*cos(ripple))),
            -gust*x*(.08*cos(wave)-.027*cos(ripple)), 1.0));
        }`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        transformed.z += fabric*x*billow;
        transformed.y += fabric*x*x*(.014*cos(wave) - .023);`);
    shader.fragmentShader = 'varying vec3 vPennant;\n' + shader.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
        if (vPennant.z > .5) {
          vec2 st = vPennant.xy;
          float hem = min(st.y, 1.0 - st.y);
          float piping = 1.0 - smoothstep(.022, .035 + fwidth(hem), hem);
          float binding = 1.0 - smoothstep(.026, .04 + fwidth(st.x), st.x);
          float lozenge = abs(st.x - .20)*1.6 + abs(st.y - .50)*.55;
          float device = 1.0 - smoothstep(.068, .081 + fwidth(lozenge), lozenge);
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.81,.61,.28), max(max(piping,binding),device)*.86);
        }`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += diffuseColor.rgb * (.17 * vPennant.z);`);
  };
  return material;
}

/** Find a real solid surface once. Courtyard-centred buildings often have no roof at their origin. */
function roofAnchor(node: PennantNode): THREE.Vector3 {
  const { model, root, modelHeight, entity } = node;
  model.updateWorldMatrix(true,true);
  const w = entity.footprintTilesX ?? 1, d = entity.footprintTilesY ?? 1;
  const base = root.getWorldPosition(new THREE.Vector3()), anchor = base.clone();
  let highest = -Infinity;
  if (Math.max(w,d) < 5) {
    const pick = new THREE.Raycaster(), hits: THREE.Intersection[] = [];
    pick.ray.direction.set(0,-1,0);
    for (const [u,v] of roofSamples) {
      // Sample the authored footprint, including the quarter turns used by house variants.
      pick.ray.origin.set(u*w, 0, v*d).applyMatrix4(model.matrixWorld);
      pick.ray.origin.y = base.y + modelHeight + 3;
      hits.length = 0;
      model.traverseVisible(part => { if (solidSurface(part)) part.raycast(pick,hits); });
      for (const hit of hits) {
        if (hit.point.y > highest) { highest = hit.point.y; anchor.copy(hit.point); }
      }
      if (highest >= base.y + modelHeight*.76) return model.worldToLocal(anchor);
    }
  }
  // Open arenas and stone circles can have bare ground at every sample. Find a
  // solid roof or capstone around the perimeter, as for off-centre fortress towers.
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  model.traverseVisible(part => {
    if (!solidSurface(part)) return;
    const geometry = part.geometry, position = geometry.getAttribute('position'), index = geometry.index;
    const count = index?.count ?? position.count;
    for (let i = 0; i < count; i += 3) {
      a.fromBufferAttribute(position,index?.getX(i) ?? i).applyMatrix4(part.matrixWorld);
      b.fromBufferAttribute(position,index?.getX(i+1) ?? i+1).applyMatrix4(part.matrixWorld);
      c.fromBufferAttribute(position,index?.getX(i+2) ?? i+2).applyMatrix4(part.matrixWorld);
      const y = (a.y + b.y + c.y) / 3;
      if (y <= highest || (b.z-a.z)*(c.x-a.x) - (b.x-a.x)*(c.z-a.z) < .012) continue;
      highest = y;
      anchor.copy(a).add(b).add(c).multiplyScalar(1/3);
    }
  });
  if (highest === -Infinity) anchor.y += modelHeight;
  return model.worldToLocal(anchor);
}

function solidSurface(part: THREE.Object3D): part is THREE.Mesh {
  return isModelMesh(part) && !('isInstancedMesh' in part) && !/pennant|banner|flag/i.test(part.name);
}

export class FactionPennants {
  private readonly roofs = new Map<string, THREE.Vector3>();
  private readonly entries = new Map<THREE.Group, Standard>();
  private readonly order: Standard[] = [];
  private readonly time = { value: 0 };
  private readonly geometry = pennantGeometry();
  private readonly material = clothMaterial(this.time);
  private readonly point = new THREE.Vector3();
  private readonly pose = new THREE.Matrix4();
  private readonly wind = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0), .66);
  private readonly size = new THREE.Vector3();
  private mesh: THREE.InstancedMesh;

  constructor(private readonly scene: THREE.Scene) {
    this.mesh = this.batch(16);
  }

  private batch(capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(this.geometry,this.material,capacity);
    mesh.name = 'Faction pennants';
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.setColorAt(0,dyes[0]!);
    mesh.instanceColor!.setUsage(THREE.DynamicDrawUsage);
    mesh.count = 0;
    mesh.visible = mesh.frustumCulled = false;
    mesh.receiveShadow = true;
    this.scene.add(mesh);
    return mesh;
  }

  track(node: PennantNode, def?: EntityDef): void {
    if (!def || node.entity.kind === 'unit') return;
    const trainsMilitary = def.tags.includes('military') && !!def.production?.trainableIds.length;
    if (!trainsMilitary && !def.tags.some(tag => pennantTags.has(tag))) return;
    const span = Math.max(node.entity.footprintTilesX ?? 1,node.entity.footprintTilesY ?? 1);
    const ownership = def.tags.includes('sacred_site') ? 'sacredOwnerId'
      : def.tags.includes('trade_waystation') ? 'waystationOwnerId' : 'ownerId';
    this.entries.set(node.root, { node, ownership, scale: Math.min(1.22, 0.62 + 0.08 * span), lastPose: new THREE.Matrix4() });
    if (this.entries.size > this.mesh.instanceMatrix.count) {
      const old = this.mesh;
      this.mesh = this.batch(old.instanceMatrix.count * 2);
      old.removeFromParent(); old.dispose();
      this.order.length = 0;
    }
  }

  remove(root: THREE.Group): void { this.entries.delete(root); }

  frame(elapsed: number): void {
    this.time.value = elapsed;
    let count = 0, changed = false;
    for (const entry of this.entries.values()) {
      const { node } = entry, { entity, model } = node;
      if (!node.inView || node.fog.state !== FogState.VISIBLE || entity.hp <= 0 ||
          (entity.constructionProgress ?? 1) < 1) continue;
      const owner = entity[entry.ownership];
      if (owner === undefined || owner < 0) continue;
      const colorIndex = node.factionColorIndex;
      if (colorIndex === undefined) continue;
      const working = entity.kind === 'building' && !!entity.productionQueue?.length;
      if (this.order[count] !== entry || colorIndex !== entry.colorIndex || working !== entry.working ||
          !entry.lastPose.equals(model.matrixWorld)) {
        if (!entry.anchor) {
          const id: string | undefined = model.userData.assetModelId;
          entry.anchor = id ? this.roofs.get(id) : undefined;
          if (!entry.anchor) {
            entry.anchor = roofAnchor(node);
            if (id) this.roofs.set(id, entry.anchor);
          } else model.updateWorldMatrix(true, false);
        }
        this.point.copy(entry.anchor).applyMatrix4(model.matrixWorld);
        this.size.setScalar(entry.scale);
        if (working) this.size.x *= 1.16;
        this.pose.compose(this.point,this.wind,this.size);
        this.mesh.setMatrixAt(count,this.pose);
        this.mesh.setColorAt(count,dyes[colorIndex]!);
        this.order[count] = entry;
        entry.colorIndex = colorIndex;
        entry.working = working;
        entry.lastPose.copy(model.matrixWorld);
        changed = true;
      }
      count++;
    }
    this.order.length = this.mesh.count = count;
    this.mesh.visible = count > 0;
    if (changed) this.mesh.instanceMatrix.needsUpdate = this.mesh.instanceColor!.needsUpdate = true;
  }

  dispose(): void {
    this.mesh.removeFromParent(); this.mesh.dispose();
    this.geometry.dispose(); this.material.dispose();
    this.entries.clear(); this.roofs.clear(); this.order.length = 0;
  }
}
