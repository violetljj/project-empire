import * as THREE from 'three';
import type { AgeId, ArchStyleId, MapDocument, PlayerHudState, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelMesh, isModelSkin } from '../assets/model-nodes.js';
import { BuildBlueprint } from './build-blueprint.js';
import { fieldTemplate } from './building-lifecycle-fx.js';
import { dockDeckLevel, fitBuildingFootprint } from './building-footprint.js';
import { createEvolutionModel } from './evolution-model.js';
import { EconomyPlanningOverlay, type EconomyPlacement } from './living-economy-visuals.js';
import type { TerrainRig } from './terrain-builder.js';

type WallCell = { tileX: number; tileY: number; valid: boolean };
const noWallCells: readonly WallCell[] = [];
interface Template { geometry: THREE.BufferGeometry; modelId: string | null; deckY?: number }
interface WallPair { depth: THREE.InstancedMesh; surface: THREE.InstancedMesh }

const vertex = /* glsl */ `
  attribute float relief;
  uniform float valid;
  varying float vValid, vRelief;
  varying vec3 vNormal, vWorld, vView;
  void main() {
    vec4 p = vec4(position, 1.); vec3 n = normal;
    vValid = valid; vRelief = relief;
    #ifdef USE_INSTANCING
      p = instanceMatrix * p;
      mat3 basis = mat3(instanceMatrix);
      n = basis * (n / vec3(dot(basis[0],basis[0]), dot(basis[1],basis[1]), dot(basis[2],basis[2])));
      #ifdef USE_INSTANCING_COLOR
        vValid = instanceColor.r;
      #endif
    #endif
    vec4 view = modelViewMatrix * p;
    vNormal = normalMatrix * n;
    vView = -view.xyz;
    vWorld = (modelMatrix * p).xyz;
    gl_Position = projectionMatrix * view;
  }`;
const fragment = /* glsl */ `
  uniform float time;
  varying float vValid, vRelief;
  varying vec3 vNormal, vWorld, vView;
  void main() {
    vec3 n = normalize(vNormal);
    float facing = abs(dot(n, isOrthographic ? vec3(0.,0.,1.) : normalize(vView)));
    float rim = pow(1.-facing, 2.6);
    float lit = .51 + .49*max(0.,dot(n, normalize(vec3(-.43,.77,.47))));
    float breath = .5 + .5*sin(time*2.1);
    vec3 ink = mix(vec3(.91,.105,.055),vec3(.083,.60,.413),vValid);
    vec3 edge = mix(vec3(1.40,.24,.09),vec3(1.14,.91,.43),vValid);
    vec3 rgb = ink*(.52 + .85*lit)*(.52 + .58*abs(vRelief));
    float opacity = .54 + .06*breath + .16*rim;
    if (vRelief < 0.) {
      // Mortar courses follow the fixed stone ledge, even on a cut slope.
      float course = vWorld.y*5.5;
      float joint = (vWorld.x+vWorld.z)*2.4 + .5*mod(floor(course),2.);
      vec2 f = abs(fract(vec2(course,joint))-.5);
      float mortar = smoothstep(.39,.49,max(f.x,f.y));
      rgb = mix(ink*.36,edge*.64,mortar);
      opacity = .37 + .21*mortar;
    }
    gl_FragColor = vec4(mix(rgb,edge,rim*(.65+.15*breath)),opacity);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`;

const up = new THREE.Vector3(0,1,0);
function decorateBox(box: THREE.BoxGeometry, value: number): THREE.BoxGeometry {
  box.setAttribute('relief', new THREE.BufferAttribute(new Float32Array(box.getAttribute('position').count).fill(value), 1));
  return box;
}

/** Bake the authored bind-pose transforms/paint once. The two passes use precisely the same triangles. */
function templateFromGLB(model: THREE.Group, field: boolean): THREE.BufferGeometry {
  const positions: number[] = [], normals: number[] = [], tones: number[] = [], indices: number[] = [];
  const p = new THREE.Vector3(), n = new THREE.Vector3(), nm = new THREE.Matrix3();
  model.updateMatrixWorld(true);
  model.traverseVisible(part => {
    if (!isModelMesh(part)) return;
    const shape = field ? fieldTemplate(part.geometry) : part.geometry;
    const xyz = shape.getAttribute('position'), norm = shape.getAttribute('normal'), pigment = shape.getAttribute('color');
    const mat = Array.isArray(part.material) ? part.material[0] : part.material;
    const shade = (mat as THREE.MeshStandardMaterial | undefined)?.color;
    const base = positions.length / 3;
    nm.getNormalMatrix(part.matrixWorld);
    for (let i = 0; i < xyz.count; i++) {
      p.fromBufferAttribute(xyz,i).applyMatrix4(part.matrixWorld);
      if (norm) n.fromBufferAttribute(norm,i).applyNormalMatrix(nm); else n.copy(up);
      positions.push(p.x,p.y,p.z); normals.push(n.x,n.y,n.z);
      const luma = .21*(pigment?.getX(i) ?? 1)*(shade?.r ?? 1) + .72*(pigment?.getY(i) ?? 1)*(shade?.g ?? 1)
        + .07*(pigment?.getZ(i) ?? 1)*(shade?.b ?? 1);
      tones.push(.22+.78*Math.sqrt(Math.max(0,luma)));
    }
    const index = shape.index, count = index?.count ?? xyz.count;
    const flip = part.matrixWorld.determinant() < 0;
    for (let i = 0; i < count; i += 3) {
      const a = base + (index?.getX(i) ?? i), b = base + (index?.getX(i+1) ?? i+1), c = base + (index?.getX(i+2) ?? i+2);
      indices.push(a,flip ? c : b,flip ? b : c);
    }
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setIndex(indices);
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions,3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals,3));
  geometry.setAttribute('relief', new THREE.Float32BufferAttribute(tones,1));
  geometry.computeBoundingSphere();
  return geometry;
}

export class BuildingGhost {
  readonly group = new THREE.Group();
  readonly planning: EconomyPlanningOverlay;
  private readonly blueprint: BuildBlueprint;
  private readonly single = new THREE.Group();
  private readonly pose = new THREE.Group();
  private readonly architecture = new THREE.Group();
  private readonly walls = new THREE.Group();
  private readonly footShape = decorateBox(new THREE.BoxGeometry(), -1);
  private readonly templates = new Map<string, Template>();
  private readonly uniforms = { time: { value: 0 }, valid: { value: 1 } };
  private readonly depthInk = new THREE.ShaderMaterial({
    name: 'Hologram depth', uniforms: this.uniforms, vertexShader: vertex, fragmentShader: 'void main(){gl_FragColor=vec4(0.);}',
    transparent: true, side: THREE.DoubleSide, forceSinglePass: true, colorWrite: false, depthWrite: true, blending: THREE.NoBlending,
  });
  private readonly glass = new THREE.ShaderMaterial({
    name: 'Hologram jade / vermilion', uniforms: this.uniforms, vertexShader: vertex, fragmentShader: fragment,
    transparent: true, side: THREE.DoubleSide, forceSinglePass: true, depthWrite: false, depthFunc: THREE.EqualDepth,
  });
  private readonly wire = this.glass.clone();
  private readonly depth = new THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>(this.footShape, this.depthInk);
  private readonly surface = new THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>(this.footShape, this.glass);
  private readonly footing = new THREE.Group();
  private wallBody?: WallPair;
  private wallBase?: WallPair;
  private readonly transform = new THREE.Object3D();
  private readonly flag = new THREE.Color();
  private fittedField?: { source: THREE.BufferGeometry; geometry: THREE.BufferGeometry; x: number; z: number };
  private player?: PlayerHudState;
  private singleId: string | null = null;
  private tx = 0; private tz = 0; private width = 1; private depthTiles = 1;
  private externalBlock = false;
  private wallId: string | null = null;
  private cells: readonly WallCell[] = [];

  constructor(private readonly terrain: TerrainRig, map: MapDocument, private readonly assets: AssetManager,
    private readonly registry: ContentRegistry) {
    this.blueprint = new BuildBlueprint(map,terrain,registry);
    this.planning = new EconomyPlanningOverlay(map, registry);
    this.group.name = 'Construction previews';
    this.wire.name = 'Hologram wire fallback';
    this.wire.uniforms = this.uniforms;
    this.wire.wireframe = true;
    this.wire.depthFunc = THREE.LessEqualDepth;
    this.depth.name = 'Hologram depth'; this.surface.name = 'Hologram surface';
    this.depth.renderOrder = 16; this.surface.renderOrder = 17;
    this.architecture.add(this.depth, this.surface);
    const stoneDepth = new THREE.Mesh(this.footShape,this.depthInk), stone = new THREE.Mesh(this.footShape,this.glass);
    stoneDepth.renderOrder = 16; stone.renderOrder = 17;
    this.footing.name = 'Hologram footing';
    this.footing.add(stoneDepth,stone);
    this.pose.add(this.architecture,this.footing);
    this.single.add(this.blueprint.lines,this.pose);
    this.group.add(this.single,this.walls);
    this.single.visible = this.walls.visible = this.group.visible = false;
  }

  syncSnapshot(snapshot: RenderSnapshot): void {
    this.planning.sync(snapshot);
    this.player = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
    this.blueprint.snapshot(snapshot);
    if (this.single.visible) this.redrawSingle();
    if (this.walls.visible) this.redrawWalls();
  }

  placementPreview(pendingId: string | null): EconomyPlacement | undefined {
    if (!pendingId || pendingId !== this.singleId || !this.single.visible || !this.uniforms.valid.value) return;
    return { defId: pendingId, tileX: this.tx, tileY: this.tz, tilesX: this.width, tilesY: this.depthTiles };
  }

  wallPreview(pendingId: string | null): readonly WallCell[] {
    return pendingId && pendingId === this.wallId && this.walls.visible ? this.cells : noWallCells;
  }

  gateYaw(x: number, z: number, width: number, depth: number, owner = this.player?.playerId ?? 0): number {
    return this.blueprint.gateYaw(x, z, width, depth, owner);
  }

  private template(defId: string | null, width: number, depth: number, coastal = false): Template {
    const archStyle: ArchStyleId = this.player?.archStyle ?? 'west_europe', age: AgeId = this.player?.age ?? 'dark';
    const key = [defId, archStyle, age, width, depth].join('/');
    const prior = this.templates.get(key);
    if (prior) return prior;
    let mesh: Template;
    if (defId && (coastal || this.assets.hasModel(defId))) {
      const { group } = createEvolutionModel(this.assets,{
        id: 0, defId, kind: 'building', ownerId: this.player?.playerId ?? 0, age, archStyle, x:0, y:0, z:0,
        facingMilliDeg:0, hp:1, maxHp:1, action:'idle', footprintTilesX:width, footprintTilesY:depth,
      },this.player?.colorIndex ?? 0);
      mesh = { geometry: templateFromGLB(group, defId === 'farm'), modelId: group.userData.evolutionModelId ?? 'timber-dock',
        deckY: coastal ? dockDeckLevel(group) : undefined };
      group.traverse(part => { if (isModelSkin(part)) part.skeleton.dispose(); });
      this.assets.releaseFallbackGeometry(group);
    } else {
      const h = Math.max(.68, Math.min(width, depth)*.65);
      mesh = { geometry: decorateBox(new THREE.BoxGeometry(width*.87,h,depth*.87).translate(0,h/2,0),1), modelId:null };
    }
    this.templates.set(key,mesh);
    return mesh;
  }

  update(x: number, z: number, width: number, depth: number, visible: boolean, valid = true, defId: string | null = null): void {
    this.single.visible = visible;
    this.group.visible = visible || this.walls.visible;
    if (!visible) return;
    this.tx = x; this.tz = z; this.width = width; this.depthTiles = depth; this.singleId = defId;
    this.externalBlock = false;
    const clear = this.redrawSingle();
    // Command-only restrictions (e.g. range or a drag budget) remain distinct from cell collisions.
    this.externalBlock = !valid && clear;
    if (this.externalBlock) this.uniforms.valid.value = 0;
  }

  private redrawSingle(): boolean {
    const { tx, tz, width, depthTiles, singleId } = this;
    const rule = singleId ? this.registry.entities.get(singleId)?.footprint.placementRule : undefined;
    const visual = this.template(singleId,width,depthTiles,rule === 'coastal');
    this.surface.userData.modelId = visual.modelId;
    this.depth.visible = !!visual.modelId;
    this.surface.material = visual.modelId ? this.glass : this.wire;
    const clear = this.blueprint.draw(tx,tz,width,depthTiles,rule,singleId ?? undefined,this.player?.playerId);
    this.uniforms.valid.value = Number(clear && !this.externalBlock);
    this.pose.position.set(tx + width/2,0,tz + depthTiles/2);
    const height = fitBuildingFootprint(this.pose,width,depthTiles,singleId === 'farm',this.terrain,visual.deckY);
    this.surface.geometry = this.depth.geometry = singleId === 'farm' && visual.modelId
      ? this.fitFarm(visual.geometry) : visual.geometry;
    this.architecture.rotation.y = (singleId?.endsWith('_gate') || singleId?.endsWith('_wall')) ? this.gateYaw(tx,tz,width,depthTiles) : 0;
    this.footing.visible = height > 0;
    if (height) {
      this.footing.scale.set(width + .065,height,depthTiles + .065);
      this.footing.position.y = -height/2 - .01;
    }
    return clear;
  }

  private fitFarm(source: THREE.BufferGeometry): THREE.BufferGeometry {
    let field = this.fittedField;
    if (!field || field.source !== source) {
      field?.geometry.dispose();
      field = this.fittedField = { source, geometry: source.clone(), x: NaN, z: NaN };
    }
    const { position, quaternion } = this.pose;
    if (field.x === position.x && field.z === position.z) return field.geometry;
    field.x = position.x; field.z = position.z;
    const base = source.getAttribute('position'), dest = field.geometry.getAttribute('position');
    const ground = new THREE.Vector3(), localUp = up.clone().applyQuaternion(quaternion.clone().invert());
    for (let i = 0; i < base.count; i++) {
      const x = base.getX(i), y = base.getY(i), z = base.getZ(i);
      ground.set(x,0,z).applyQuaternion(quaternion).add(position);
      const lift = this.terrain.getHeightAtWorld(ground.x, ground.z) + .03 - ground.y;
      dest.setXYZ(i,x + localUp.x*lift,y + localUp.y*lift,z + localUp.z*lift);
    }
    dest.needsUpdate = true;
    field.geometry.computeVertexNormals();
    field.geometry.computeBoundingSphere();
    return field.geometry;
  }

  updateWalls(cells: readonly WallCell[], defId: string | null = null): void {
    this.cells = cells; this.wallId = defId;
    this.walls.visible = !!cells.length;
    this.group.visible = this.single.visible || this.walls.visible;
    if (cells.length) this.redrawWalls();
  }

  private wallPair(old: WallPair | undefined, visual: Template, name: string): WallPair {
    const capacity = THREE.MathUtils.ceilPowerOfTwo(this.cells.length);
    let pair = old;
    if (!pair || pair.surface.instanceMatrix.count < capacity) {
      if (pair) this.releasePair(pair);
      const depth = new THREE.InstancedMesh(visual.geometry,this.depthInk,capacity);
      const surface = new THREE.InstancedMesh(visual.geometry,this.glass,capacity);
      pair = { depth,surface };
      for (const mesh of [depth,surface]) {
        mesh.frustumCulled = false;
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        this.walls.add(mesh);
      }
      depth.name = name + ' depth'; depth.renderOrder = 16;
      surface.name = name + ' surface'; surface.renderOrder = 17;
    }
    pair.depth.geometry = pair.surface.geometry = visual.geometry;
    pair.depth.visible = visual.modelId !== null;
    pair.surface.material = visual.modelId ? this.glass : this.wire;
    return pair;
  }

  private redrawWalls(): void {
    const visual = this.template(this.wallId,1,1);
    const body = this.wallBody = this.wallPair(this.wallBody,visual,'Wall hologram');
    const foot = this.wallBase = this.wallPair(this.wallBase,{geometry:this.footShape,modelId:'plinth'},'Wall footing');
    let bases = 0;
    for (let i = 0; i < this.cells.length; i++) {
      const { tileX:x, tileY:z, valid } = this.cells[i]!;
      const pose = this.transform;
      pose.position.set(x+.5,0,z+.5); pose.scale.setScalar(1);
      const height = fitBuildingFootprint(pose,1,1,false,this.terrain);
      const next = this.cells[i+1] ?? this.cells[i-1];
      if (next && Math.abs(next.tileY-z) > Math.abs(next.tileX-x)) pose.rotation.y = Math.PI/2;
      pose.updateMatrix();
      body.depth.setMatrixAt(i,pose.matrix); body.surface.setMatrixAt(i,pose.matrix);
      this.flag.setRGB(Number(valid && !this.blueprint.blocked(x,z,this.wallId ?? undefined,this.player?.playerId)),0,0);
      body.surface.setColorAt(i,this.flag);
      if (!height) continue;
      pose.position.y -= height/2+.01; pose.scale.set(1.065,height,1.065); pose.updateMatrix();
      foot.depth.setMatrixAt(bases,pose.matrix); foot.surface.setMatrixAt(bases,pose.matrix);
      foot.surface.setColorAt(bases++,this.flag);
    }
    for (const pair of [body,foot]) {
      pair.depth.count = pair.surface.count = pair === body ? this.cells.length : bases;
      pair.depth.instanceMatrix.needsUpdate = pair.surface.instanceMatrix.needsUpdate = true;
      if (pair.surface.instanceColor) pair.surface.instanceColor.needsUpdate = true;
    }
  }

  frame(seconds: number): void { this.uniforms.time.value = seconds; }

  private releasePair(pair: WallPair): void {
    for (const mesh of [pair.depth,pair.surface]) { mesh.removeFromParent(); mesh.dispose(); }
  }

  dispose(): void {
    this.group.removeFromParent();
    if (this.wallBody) this.releasePair(this.wallBody);
    if (this.wallBase) this.releasePair(this.wallBase);
    for (const {geometry} of this.templates.values()) geometry.dispose();
    this.templates.clear();
    this.fittedField?.geometry.dispose();
    this.footShape.dispose(); this.blueprint.dispose();
    this.depthInk.dispose(); this.glass.dispose(); this.wire.dispose();
  }
}
