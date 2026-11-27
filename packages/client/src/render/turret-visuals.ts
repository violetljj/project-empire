import * as THREE from 'three';
import { FogState, type EntityRenderState, type RenderSnapshot, type TurretUpgradeId } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelMesh } from '../assets/model-nodes.js';
import type { FogSubject, SceneryFog } from './scenery-fog.js';
import type { VfxSystem } from './vfx-system.js';

interface TurretHost {
  root: THREE.Group;
  model: THREE.Group;
  modelHeight: number;
  factionColorIndex: number | undefined;
  fog: FogSubject;
}

interface Deck {
  x: number;
  y: number;
  z: number;
  scale: number;
  supports: number[];
}

interface Attachment {
  host: TurretHost;
  id: TurretUpgradeId;
  preview: boolean;
  fog: FogSubject;
  model: THREE.Group;
  fullHeight: number;
  progress: number;
  halfWidth: number;
  halfDepth: number;
}

const samples = [[0, 0], [0, -.23], [0, .23], [-.25, -.23], [.25, -.23],
  [-.25, .23], [.25, .23], [-.29, 0], [.29, 0]] as const;
const feet = [[-.31, -.31], [.31, -.31], [-.31, .31], [.31, .31]] as const;
const down = new THREE.Vector3(0, -1, 0);

/** Late-bound roof fittings follow the observed host without mutating its shared PBR slots. */
export class TurretVisuals {
  private readonly attachments = new Map<THREE.Group, Attachment>();
  private readonly oil = new Set<Attachment>();
  private readonly decks = new Map<string, Deck>();
  private readonly bounds = new THREE.Box3();
  private readonly ray = new THREE.Raycaster();
  private readonly hits: THREE.Intersection[] = [];
  private readonly origin = new THREE.Vector3();
  private readonly supportHeights = new Float64Array(feet.length);
  private readonly ghost = new THREE.MeshStandardMaterial({
    color: 0x76d4e9, emissive: 0x26a6b7, emissiveIntensity: .55, transparent: true,
    opacity: .48, roughness: .75, depthWrite: false, side: THREE.DoubleSide,
  });
  private readonly limestone = new THREE.MeshStandardMaterial({ color: 0x958779, roughness: .87, flatShading: true });
  private readonly plate = new THREE.CylinderGeometry(.465, .49, .055, 8);
  private readonly brace = new THREE.BoxGeometry(.075, 1, .075);

  constructor(
    private readonly assets: AssetManager,
    private readonly sceneryFog: SceneryFog,
    private readonly effects: Pick<VfxSystem, 'spawnBurst' | 'spawnGoldDust' | 'naval'>,
  ) {}

  sync(host: TurretHost, entity: EntityRenderState, snapshot: RenderSnapshot, fresh: boolean): boolean {
    if (entity.kind !== 'building') return false;
    const id = entity.turretUpgrade ?? entity.pendingTurretUpgrade;
    let attachment = this.attachments.get(host.root);
    if (!id) {
      if (!attachment) return false;
      this.release(host);
      return true;
    }
    const preview = entity.turretUpgrade === undefined;
    const visible = host.fog.state === FogState.VISIBLE;
    let dirty = false;
    if (attachment?.id !== id || attachment.preview !== preview) {
      const completed = !preview && visible && fresh && (
        (attachment?.preview && attachment.id === id) || snapshot.events.some(event =>
          event.type === 'turret_upgraded' && event.entityId === entity.id && event.turretId === id)
      );
      if (attachment) this.release(host);
      attachment = this.attach(host, entity, id, preview);
      if (!attachment) return false;
      if (completed) {
        const p = this.worldPosition(attachment);
        this.effects.spawnGoldDust(p.x, p.y + .23, p.z, 12);
        this.effects.spawnBurst(p.x, p.y + .05, p.z, 0xf6e05e, 8, 1.45, .65);
      }
      dirty = true;
    }
    const { fog } = attachment;
    fog.tileIndex = host.fog.tileIndex;
    const wasVisible = fog.root.visible;
    this.sceneryFog.update(fog, snapshot.fogGrid);
    if (preview) {
      fog.root.visible = visible;
      const progress = entity.turretUpgradeProgress ?? 0;
      if (progress !== attachment.progress) {
        attachment.progress = progress;
        attachment.model.scale.y = attachment.fullHeight * (.28 + .72 * progress);
        dirty = true;
      }
    }
    return dirty || wasVisible !== fog.root.visible;
  }

  /** Existing fire-stream impact callbacks carry positions but no source IDs. */
  impact(x: number, y: number, z: number): void {
    let nearest: Attachment | undefined;
    let distance = 3.75 ** 2;
    for (const attachment of this.oil) {
      if (attachment.fog.state !== FogState.VISIBLE) continue;
      const p = attachment.host.root.position;
      const dx = Math.max(0, Math.abs(p.x - x) - attachment.halfWidth);
      const dz = Math.max(0, Math.abs(p.z - z) - attachment.halfDepth);
      const square = dx * dx + dz * dz;
      if (square >= distance) continue;
      nearest = attachment;
      distance = square;
    }
    if (!nearest) return;
    this.effects.spawnBurst(x, y + .11, z, 0xd96a24, 12, 2.1, .69);
    this.effects.naval.embers(x, y + .21, z);
    const roof = this.worldPosition(nearest);
    this.effects.naval.embers(roof.x, roof.y + .34, roof.z);
  }

  release(host: TurretHost): void {
    const attachment = this.attachments.get(host.root);
    if (!attachment) return;
    attachment.fog.root.removeFromParent();
    this.assets.releaseFallbackGeometry(attachment.model);
    this.attachments.delete(host.root);
    this.oil.delete(attachment);
  }

  dispose(): void {
    for (const { host } of this.attachments.values()) this.release(host);
    this.ghost.dispose();
    this.limestone.dispose();
    this.plate.dispose();
    this.brace.dispose();
  }

  private attach(host: TurretHost, entity: EntityRenderState, id: TurretUpgradeId, preview: boolean): Attachment | undefined {
    const model = this.assets.createPropVisual('turret_' + id, host.factionColorIndex ?? 0);
    if (!model) return;
    const deck = this.deck(host, entity);
    const root = new THREE.Group();
    root.name = 'Turret_' + id;
    root.position.set(deck.x, deck.y, deck.z);
    root.scale.setScalar(deck.scale);
    root.add(model);
    if (deck.supports.some(height => height > .055)) {
      // A small saddle with individual feet meets the slope and leaves the roof silhouette legible.
      const plate = new THREE.Mesh(this.plate, this.limestone);
      plate.position.y = -.0275;
      plate.castShadow = plate.receiveShadow = true;
      root.add(plate);
      for (let i = 0; i < feet.length; i++) {
        const height = deck.supports[i]! / deck.scale;
        if (height <= .055) continue;
        const [x, z] = feet[i]!;
        const foot = new THREE.Mesh(this.brace, this.limestone);
        foot.position.set(x, -height * .5, z);
        foot.scale.y = height;
        foot.castShadow = foot.receiveShadow = true;
        root.add(foot);
      }
    }
    if (preview) root.traverse(part => {
      if (!isModelMesh(part)) return;
      part.material = this.ghost;
      part.castShadow = false;
    });
    const fog = this.sceneryFog.track(root, host.fog.tileIndex);
    host.root.add(root);
    const attachment = {
      host, id, preview, fog, model, fullHeight: model.scale.y, progress: -1,
      halfWidth: (entity.footprintTilesX ?? 1) * .5, halfDepth: (entity.footprintTilesY ?? 1) * .5,
    };
    this.attachments.set(host.root, attachment);
    if (id === 'boiling_oil' && !preview) this.oil.add(attachment);
    return attachment;
  }

  private worldPosition(attachment: Attachment): THREE.Vector3 {
    return this.origin.addVectors(attachment.host.root.position, attachment.fog.root.position);
  }

  private deck(host: TurretHost, entity: EntityRenderState): Deck {
    const modelId = host.model.userData.evolutionModelId;
    const footprint = entity.footprintTilesX ?? 1;
    const key = typeof modelId === 'string' ? modelId + '/' + footprint : undefined;
    const cached = key ? this.decks.get(key) : undefined;
    if (cached) return cached;
    host.model.updateWorldMatrix(true, true);
    const bounds = this.bounds.setFromObject(host.model), base = host.root.position;
    const scale = THREE.MathUtils.clamp(.62 + .13 * footprint, .75, 1.25);
    const spanX = bounds.max.x - bounds.min.x, spanZ = bounds.max.z - bounds.min.z;
    const top = bounds.max.y + .12;
    const deck: Deck = { x: 0, y: host.modelHeight, z: 0, scale, supports: [] };
    let best = -Infinity;
    for (const [u, v] of samples) {
      const x = base.x + u * spanX, z = base.z + v * spanZ;
      let high = this.roofHeight(host.model, x, top, z), low = high;
      if (high < base.y + .42 * host.modelHeight) continue;
      for (let i = 0; i < feet.length; i++) {
        const [dx, dz] = feet[i]!;
        const y = this.roofHeight(host.model, x + dx * scale, top, z + dz * scale);
        this.supportHeights[i] = y;
        high = Math.max(high, y);
        low = Math.min(low, y);
      }
      if (low < base.y + .36 * host.modelHeight) continue;
      // Prefer a deck with four supported corners over a narrow spire or pennant.
      const score = low - .32 * (high - low) - .09 * host.modelHeight * (Math.abs(u) + Math.abs(v));
      if (score <= best) continue;
      best = score;
      deck.x = x - base.x; deck.y = high - base.y + .006; deck.z = z - base.z;
      for (let i = 0; i < feet.length; i++) deck.supports[i] = high - this.supportHeights[i]! + .018;
    }
    if (key) this.decks.set(key, deck);
    return deck;
  }

  private roofHeight(model: THREE.Group, x: number, top: number, z: number): number {
    this.ray.set(this.origin.set(x, top, z), down);
    this.hits.length = 0;
    this.ray.intersectObject(model, true, this.hits);
    for (const hit of this.hits) {
      // Thin flags, banner pennants and poles are not a foundation for these fittings.
      if (isModelMesh(hit.object) && /flag|pennon|banner|socket/i.test(hit.object.name)) continue;
      return hit.point.y;
    }
    return -Infinity;
  }
}
