import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { AGE_ORDER, FogState, type EntityDef, type EntityRenderState, type PlayerHudState, type TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';
import type { SceneryFog, FogSubject } from './scenery-fog.js';
import type { PostFx } from './post-fx.js';
import type { VfxSystem } from './vfx-system.js';

type Family = 'building' | 'tower' | 'soldier' | 'siege';
type Socket = 'body' | 'roof' | 'head' | 'back' | 'left' | 'right' | 'hand';
type Ink = 'stone' | 'marble' | 'bronze' | 'steel' | 'gold' | 'iron' | 'lamp' | 'team';
type Shape = 'box' | 'orb' | 'spire' | 'shaft' | 'banner' | 'pennant' | 'cape' | 'eagle';
interface Batch { socket: Socket; ink: Ink; geometry: THREE.BufferGeometry }
interface Anchor { parent: THREE.Object3D; matrix: THREE.Matrix4 }
type Stamp = (shape: Shape, ink: Ink, x: number, y: number, z: number, w: number, h: number, d: number,
  socket?: Socket, tilt?: number) => void;

function outlined(points: number[][]): THREE.BufferGeometry {
  const path = new THREE.Shape(points.map(([x, y]) => new THREE.Vector2(x!, y!)));
  return new THREE.ExtrudeGeometry(path, { depth: 1, bevelEnabled: false }).translate(0, 0, -.5);
}

function building(put: Stamp, tier: number): void {
  // Subtle fitted corner quoins on Feudal/Castle/Imperial buildings without oversized outer walls.
  for (const x of [-.38, .38]) for (const z of [-.38, .38]) {
    put('box', 'stone', x,.065,z, .075,.13,.075);
    if (tier >= 2) {
      put('box', 'marble', x,.145,z, .085,.028,.085);
    }
  }
  // Tasteful hanging team-color banners tucked neatly along the front facade.
  for (const x of tier === 1 ? [0] : [-.30,.30]) {
    const y = tier === 1 ? .48 : .64;
    const width = tier === 3 ? .145 : .115, height = tier === 3 ? .28 : .21;
    put('shaft','bronze', x,y*.5,.415, .013,y,.013);
    put('orb','gold', x,y+.016,.415, .026,.034,.026);
    put('box','bronze', x,y-.025,.426, width*1.12,.015,.020);
    if (tier === 3) put('banner','gold', x,y-.028,.424, width*1.08,height*1.06,.012);
    put('banner','team', x,y-.028,.432, width,height,.011);
  }
  if (tier === 1) {
    put('shaft','bronze', 0,.028,0, .055,.085,.055,'roof');
    put('spire','bronze', 0,.085,0, .048,.105,.048,'roof');
  } else {
    // Compact warm bronze sconces tucked close to the front wall (no floating poles).
    for (const x of tier === 3 ? [-.20,.20] : [0]) {
      put('box','iron', x,.32,.415, .020,.020,.045);
      put('shaft','lamp', x,.285,.432, .034,.052,.034);
      put('spire','iron', x,.325,.432, .046,.035,.046);
    }
  }
  if (tier >= 2) {
    // Regal bronze / gilded roof spire finial on the highest ridge.
    put('spire','bronze', 0,.038,0, .095,.085,.095,'roof');
    put('shaft','gold', 0,.095,0, .018,.105,.018,'roof');
    put('orb','gold', 0,.145,0, .052,.058,.052,'roof');
    if (tier === 3) put('spire','gold', 0,.200,0, .034,.082,.034,'roof');
  }
}

function tower(put: Stamp, tier: number): void {
  // Narrow 1x1 towers only receive a crisp roof spire + tight hanging front banner (zero floating poles).
  const width = tier === 3 ? .34 : .26, height = tier === 3 ? .26 : .20;
  if (tier === 3) put('banner','gold', 0,.54,.43, width*1.12,height*1.08,.025);
  put('banner','team', 0,.54,.445, width,height,.022);
  put('shaft', tier === 3 ? 'gold' : 'bronze', 0,.055,0, .06,.11,.06,'roof');
  put('orb','gold', 0,.115,0, .12,.11,.12,'roof');
  if (tier >= 2) put('spire', tier === 3 ? 'gold' : 'bronze', 0,.19,0, .09,.14,.09,'roof');
}

function equipment(put: Stamp, tier: number): void {
  for (const socket of ['left','right'] as const) {
    const w = tier === 3 ? .65 : .53, tilt = socket === 'left' ? -.22 : .22;
    put('orb', tier === 3 ? 'gold' : 'steel', 0,0,0, w,.31,.53,socket,tilt);
    if (tier >= 2) put('orb', tier === 3 ? 'steel' : 'gold', 0,.052,0, w*.93,.29,.47,socket,tilt);
  }
  put('orb','steel', 0,0,0, .24,.19,.59,'head');
  if (tier >= 2) {
    put('orb','gold', 0,.065,0, .18,.14,.22,'head');
    put('orb','team', 0,.23,-.07, .15,.40,.35,'head',-.12);
    const width = tier === 3 ? 1.44 : 1.05, height = tier === 3 ? 1.30 : .79;
    if (tier === 3) put('cape','gold', 0,0,-.024, width*1.07,height*1.07,.049,'back');
    put('cape','team', 0,0,0, width,height,.047,'back');
  }
  if (tier === 3) {
    put('shaft','gold', 0,-.048,0, .55,.10,.55,'head');
    for (const x of [-.19,0,.19]) put('spire','gold', x,.046,.166, .12,.19,.12,'head');
    // A polished shield boss travels with the shield arm, including during an attack.
    put('orb','steel', .08,0,0, .21,.58,.53,'hand');
    put('orb','gold', .17,0,0, .19,.44,.40,'hand');
  }
}

function siege(put: Stamp, tier: number): void {
  for (const x of [-.39,.39]) for (const z of [-.34,.34]) {
    put('box','bronze', x,.36,z, .13,.16,.115);
    put('orb','steel', x,.36,z, .146,.07,.08);
  }
  if (tier < 2) return;
  put('shaft','bronze', -.32,.62,-.24, .034,.75,.024);
  put('orb','gold', -.32,1,-.24, .067,.07,.05);
  if (tier === 2) put('pennant','team', -.32,.95,-.24, .44,.23,.017);
  else {
    put('box','gold', -.32,.96,-.24, .45,.023,.025);
    put('banner','gold', -.32,.95,-.24, .39,.45,.028);
    put('banner','team', -.32,.95,-.22, .35,.411,.024);
    put('eagle','gold', -.32,.76,-.195, .26,.18,.021);
  }
}

function weight(tech: TechDef, def: EntityDef): number {
  if (tech.displayNameOverrides && Object.hasOwn(tech.displayNameOverrides, def.id)) return 2;
  return Number(tech.modifiers.some(({ target, stat }) =>
    (stat.startsWith('combat.') || stat.startsWith('health.armorByClass.') || stat === 'health.maxHp') &&
    Boolean(target.tags?.length || target.defIds?.length) &&
    (!target.defIds?.length || target.defIds.includes(def.id)) &&
    (!target.tags?.length || target.tags.every(tag => def.tags.includes(tag))) &&
    !target.notTags?.some(tag => def.tags.includes(tag))));
}

/** Batched geometry is shared across both armies, including teams with different banner colours. */
export class EvolutionVisuals {
  readonly gilding = new THREE.ShaderMaterial({
    uniforms: { edge: { value: .025 }, strength: { value: 1 } },
    vertexShader: 'uniform float edge; void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position+normal*edge,1.);}',
    fragmentShader: 'uniform float strength; void main(){gl_FragColor=vec4(1.,.68,.16,strength);}',
    side: THREE.BackSide, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
  private readonly inks = {
    stone: new THREE.MeshStandardMaterial({color:0xaaa18c,roughness:.9}), marble: new THREE.MeshStandardMaterial({color:0xe1d5b6,roughness:.53}),
    bronze: new THREE.MeshStandardMaterial({color:0xbd8755,metalness:.63,roughness:.39}), steel: new THREE.MeshStandardMaterial({color:0xd2dce0,metalness:.77,roughness:.26}),
    gold: new THREE.MeshStandardMaterial({color:0xf1bd58,metalness:.74,roughness:.26}), iron: new THREE.MeshStandardMaterial({color:0x504a42,metalness:.56,roughness:.50}),
    lamp: new THREE.MeshStandardMaterial({color:0xffd68b,emissive:0xffab42,emissiveIntensity:1.15,roughness:.43}),
  };
  private readonly forms: Record<Shape, THREE.BufferGeometry> = {
    box: new THREE.BoxGeometry(), orb: new THREE.SphereGeometry(.5,10,6), shaft: new THREE.CylinderGeometry(.5,.5,1,8),
    spire: new THREE.ConeGeometry(.5,1,8), pennant: outlined([[0,0],[1,-.28],[0,-1]]),
    banner: outlined([[-.5,0],[.5,0],[.47,-1],[0,-.72],[-.47,-1]]),
    cape: outlined([[-.31,0],[.31,0],[.5,-.84],[.24,-1],[0,-.92],[-.31,-.99],[-.5,-.82]]),
    eagle: outlined([[-.5,.48],[-.23,.26],[-.09,.22],[-.02,.39],[.13,.37],[.21,.23],[.09,.24],[.12,.12],[.5,.48],[.40,.05],[.22,-.13],[.06,-.16],[.14,-.43],[0,-.32],[-.14,-.43],[-.06,-.15],[-.29,-.10],[-.43,.09]]),
  };
  private readonly kits = new Map<string, Batch[]>();
  private readonly players = new Map<number, { ids: string; techs: TechDef[]; tiers: Map<string,number> }>();

  constructor(private readonly registry: ContentRegistry, private readonly assets: AssetManager,
    readonly fog: SceneryFog, readonly post: PostFx, readonly vfx: VfxSystem) {}

  research(players: PlayerHudState[]): void {
    for (const player of players) {
      const ids = player.researchedTechIds.join('|');
      if (ids === this.players.get(player.playerId)?.ids) continue;
      const techs = player.researchedTechIds.flatMap(id => this.registry.techs.get(id) ?? []);
      this.players.set(player.playerId, { ids, techs, tiers: new Map() });
    }
  }

  tier(entity: EntityRenderState, def: EntityDef): number {
    if (entity.kind === 'building') return AGE_ORDER.indexOf(entity.age);
    const owner = this.players.get(entity.ownerId);
    if (!owner) return 0;
    const cached = owner.tiers.get(def.id);
    if (cached !== undefined) return cached;
    const score = owner.techs.reduce((total, tech) => total + weight(tech, def), 0);
    const tier = Math.min(score, 3);
    owner.tiers.set(def.id, tier);
    return tier;
  }

  attach(entity: EntityRenderState, model: THREE.Group, bounds: THREE.Box3, colorIndex: number, fog: FogSubject): EvolutionRig | undefined {
    const def = this.registry.entities.get(entity.defId);
    if (!def || entity.ownerId < 0 || bounds.isEmpty()) return;
    let family: Family;
    if (entity.kind === 'building' && entity.age !== 'dark' && !def.tags.some(t => ['farm','wall','gate','outpost','wonder'].includes(t))) {
      family = def.tags.includes('tower') || (def.footprint.tilesX ?? 2) <= 1 ? 'tower' : 'building';
    } else if (entity.kind === 'unit' && def.tags.includes('military')) family = def.tags.includes('siege') ? 'siege' : 'soldier';
    else return;
    return new EvolutionRig(this, family, entity, def, model, bounds, this.assets.getTeamMaterial(colorIndex), fog);
  }

  fit(family: Family, tier: number, team: THREE.Material, anchors: Map<Socket,Anchor>): THREE.Group[] {
    const key = family+tier;
    let batches = this.kits.get(key);
    if (!batches) {
      const parts = new Map<Socket, Map<Ink, THREE.BufferGeometry[]>>();
      const stamp: Stamp = (shape,ink,x,y,z,w,h,d,socket='body',tilt=0) => {
        const source = this.forms[shape];
        const copy = source.index ? source.toNonIndexed() : source.clone();
        // A cape falls behind the back rather than intersecting the legs.
        if (shape === 'cape') {
          const pos = copy.getAttribute('position');
          for (let i=0; i<pos.count; i++) pos.setZ(i, pos.getZ(i) + pos.getY(i)*.26*h/d + Math.cos(pos.getX(i)*14)*.22);
          copy.computeVertexNormals();
        }
        copy.scale(w,h,d).rotateZ(tilt).translate(x,y,z);
        let byInk = parts.get(socket);
        if (!byInk) parts.set(socket, byInk = new Map());
        const pieces = byInk.get(ink);
        if (pieces) pieces.push(copy); else byInk.set(ink,[copy]);
      };
      ({ building, tower, soldier:equipment, siege })[family](stamp,tier);
      batches = [];
      for (const [socket, mats] of parts) for (const [ink, pieces] of mats) {
        const geometry = mergeGeometries(pieces)!;
        batches.push({socket, ink, geometry});
        for (const piece of pieces) piece.dispose();
      }
      this.kits.set(key,batches);
    }
    const nodes = new Map<Socket,THREE.Group>();
    for (const {socket, ink, geometry} of batches) {
      let group = nodes.get(socket);
      if (!group) {
        group = new THREE.Group();
        group.name = 'Evolution_'+socket;
        const anchor = anchors.get(socket)!;
        anchor.matrix.decompose(group.position, group.quaternion, group.scale);
        anchor.parent.add(group);
        nodes.set(socket,group);
      }
      const mesh = new THREE.Mesh(geometry, ink === 'team' ? team : this.inks[ink]);
      mesh.castShadow = mesh.receiveShadow = true;
      group.add(mesh);
    }
    return [...nodes.values()];
  }

  dispose(): void {
    for (const kit of this.kits.values()) for (const {geometry} of kit) geometry.dispose();
    for (const shape of Object.values(this.forms)) shape.dispose();
    for (const mat of Object.values(this.inks)) mat.dispose();
    this.gilding.dispose();
    this.kits.clear();
    this.players.clear();
  }
}

function sockets(model: THREE.Group, bounds: THREE.Box3, family: Family, mounted: boolean): Map<Socket, Anchor> {
  // Bounds were measured with the authored asset scale but before the terrain/world transform.
  const box = bounds.clone(); box.min.divide(model.scale); box.max.divide(model.scale);
  const size = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
  const anchors = new Map<Socket,Anchor>();
  const base = new THREE.Matrix4();
  model.updateWorldMatrix(true,true);
  base.copy(model.matrixWorld).invert();
  const at = (x:number,y:number,z:number) => new THREE.Vector3(mid.x+x*size.x,box.min.y+y*size.y,mid.z+z*size.z);
  const anchor = (slot:Socket, parent:THREE.Object3D, position:THREE.Vector3, scale:THREE.Vector3) => {
    const matrix = parent.matrixWorld.clone().invert().multiply(model.matrixWorld)
      .multiply(new THREE.Matrix4().makeTranslation(position.x, position.y, position.z)).scale(scale);
    anchors.set(slot,{parent,matrix});
  };
  anchor('body', model, at(0,0,0), size);
  if (family === 'building' || family === 'tower') {
    // Towers and weather vanes can stand a whole storey above the central ridge.
    // Sample the roof itself; for a courtyard, seat the finial on its nearest pavilion.
    const ray = new THREE.Raycaster();
    ray.ray.direction.set(0,-1,0).transformDirection(model.matrixWorld);
    let roof: THREE.Vector3 | undefined;
    for (const [x,z] of [[0,0],[-.19,0],[.19,0],[0,-.19],[0,.19]] as const) {
      ray.ray.origin.copy(at(x,1.15,z)).applyMatrix4(model.matrixWorld);
      const hit = ray.intersectObject(model,true)[0]?.point.applyMatrix4(base);
      if (hit && (!roof || hit.y > roof.y)) roof = hit;
      if (roof && roof.y > box.min.y + size.y*.44) break;
    }
    anchor('roof',model,roof ?? at(0,1,0),size);
  }
  if (family !== 'soldier') return anchors;
  const joint = (name:string) => model.getObjectByName(name) ?? model.getObjectByName(name.replace('.', ''));
  const left = joint('Arm.L'), right = joint('Arm.R'), head = joint('Head'), chest = joint('Chest'), hand = joint('Fore.L');
  const origin = (bone:THREE.Object3D) => new THREE.Vector3().setFromMatrixPosition(bone.matrixWorld).applyMatrix4(base);
  const span = left && right ? origin(left).distanceTo(origin(right)) : Math.min(size.x*.84, size.y*(mounted ? .27 : .38));
  const scale = new THREE.Vector3(span,span,span);
  const headPos = at(0,.95,0);
  if (head) {
    const crown = new THREE.Box3();
    head.traverse(obj => {
      if (!(obj instanceof THREE.Mesh)) return;
      if (!obj.geometry.boundingBox) obj.geometry.computeBoundingBox();
      crown.union(obj.geometry.boundingBox!.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(base,obj.matrixWorld)));
    });
    if (!crown.isEmpty()) { crown.getCenter(headPos); headPos.y=crown.max.y-.035*span; }
  }
  const shoulder = (bone:THREE.Object3D|undefined, side:number) => bone ? origin(bone) : at(side*.34, mounted ? .78 : .68,0);
  const l = shoulder(left,1), r = shoulder(right,-1);
  anchor('left',left??model,l,scale); anchor('right',right??model,r,scale);
  anchor('head',head??model,headPos,scale);
  const collar = l.clone().lerp(r,.5); collar.z-=span*.32; collar.y+=span*.06;
  anchor('back',chest??model,collar,scale);
  const grip = hand ? origin(hand) : l.clone().addScaledVector(new THREE.Vector3(0,-1,.3),span*.49);
  anchor('hand',hand??model,grip,scale);
  return anchors;
}

export class EvolutionRig {
  private readonly anchors: Map<Socket,Anchor>;
  private groups: THREE.Group[] = [];
  private tracked: FogSubject['parts'] = [];
  private hulls: THREE.Mesh[] = [];
  private tier = 0;
  private pulse = 0;
  private time = 0;
  private cloak?: THREE.Group;
  private seen = false;
  private completed: boolean;

  constructor(private readonly kit: EvolutionVisuals, private readonly family: Family,
    private readonly entity: EntityRenderState, private readonly def: EntityDef, private readonly model: THREE.Group,
    bounds: THREE.Box3, private readonly team: THREE.Material, private readonly fog: FogSubject) {
    this.anchors = sockets(model,bounds,family,def.tags.some(t=> t==='cavalry' || t==='camel'));
    this.completed = (entity.constructionProgress ?? 1) >= 1;
    if (this.completed) this.change(kit.tier(entity,def));
    this.time = entity.id*2.39996;
  }

  private change(tier:number): void {
    if (tier === this.tier) return;
    this.clearGear();
    this.tier = tier;
    if (!tier) return;
    this.groups = this.kit.fit(this.family,tier,this.team,this.anchors);
    for (const group of this.groups) {
      const parts = this.kit.fog.track(group,-1).parts;
      group.visible = true; // Parent model controls fog visibility.
      for (const p of parts) if (this.fog.state === FogState.EXPLORED) p.mesh.material = p.remembered;
      this.tracked.push(...parts);
      this.fog.parts.push(...parts);
      if (this.family === 'building' || this.family === 'tower') this.kit.post.tagModel(group,this.entity,this.fog);
      if (group.name === 'Evolution_back') this.cloak=group;
    }
  }

  sync(e: EntityRenderState, visible: boolean, local: boolean): void {
    const previous = this.tier;
    if (visible) {
      this.completed = (e.constructionProgress ?? 1) >= 1;
      this.change(this.completed ? this.kit.tier(e,this.def) : 0);
      if (local && this.seen && this.family !== 'building' && this.tier > previous) this.promote();
    } else if (this.pulse) this.stopPulse();
    this.seen = visible;
  }

  promote(): void {
    if (!this.completed || !this.tier) return;
    const p = this.model.getWorldPosition(new THREE.Vector3());
    const building = this.family === 'building' || this.family === 'tower';
    this.kit.vfx.spawnBurst(p.x,p.y + (building ? .34 : .48),p.z,building ? 0xf6e05e : 0xf2c573,building ? 13 : 5,building ? 1.35 : .66,building ? .95 : .42);
    if (!building) return;
    this.stopPulse();
    this.pulse = .72;
    this.model.traverse(obj => {
      if (!(obj instanceof THREE.Mesh) || obj.parent?.name.startsWith('Evolution_')) return;
      const shell = new THREE.Mesh(obj.geometry,this.kit.gilding);
      shell.userData.source = obj;
      shell.onBeforeRender = () => {
        this.kit.gilding.uniforms.strength!.value = Math.sin(Math.PI*this.pulse/.72)*.85;
        this.kit.gilding.uniformsNeedUpdate = true;
      };
      this.hulls.push(shell);
    });
    for (const shell of this.hulls) (shell.userData.source as THREE.Mesh).add(shell);
  }

  frame(dt:number, visible:boolean): void {
    if (this.cloak && visible) {
      this.time += dt;
      for (const mesh of this.cloak.children) mesh.rotation.x = .055*Math.sin(this.time*3);
    }
    if (this.pulse && (this.pulse = Math.max(0,this.pulse-dt)) === 0) this.stopPulse();
  }

  private stopPulse(): void { this.pulse=0; for (const hull of this.hulls) hull.removeFromParent(); this.hulls.length=0; }
  private clearGear(): void {
    if (this.tracked.length) {
      const old = new Set(this.tracked);
      this.fog.parts = this.fog.parts.filter(part=>!old.has(part));
      this.tracked.length=0;
    }
    for (const group of this.groups) {
      group.visible = false;
      group.removeFromParent();
    }
    this.groups.length=0;
    this.cloak=undefined;
  }
  dispose(): void { this.stopPulse(); this.clearGear(); }
}
