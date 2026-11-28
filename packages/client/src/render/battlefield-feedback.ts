import * as THREE from 'three';
import { FogState, MILLI_TILE, TEAM_COLORS, type EntityId, type EntityRenderState,
  type MapDocument, type RenderSnapshot, type ResourceType } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { GunpowderSound } from '../audio/sound-engine.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { CombatJuice } from './combat-juice.js';
import type { EntityVisualNode } from './entity-visual-node.js';
import { addMinimapFlare } from './minimap.js';
import type { BattleReadability } from './perf-governor.js';
import type { SnapshotVisualIndex } from './snapshot-visual-index.js';
import type { TerrainRig } from './terrain-builder.js';
import type { TurretVisuals } from './turret-visuals.js';
import type { VfxSystem } from './vfx-system.js';

export interface BattlefieldFeedbackHooks {
  onDepositFeedback?: (resource: ResourceType, amount: number) => void;
  onWorkTickFeedback?: (kind: 'wood' | 'mine' | 'food' | 'build') => void;
  onCombatHitFeedback?: (kind: 'sword' | 'arrow' | 'siege') => void;
  onGunpowder?: (kind: GunpowderSound) => void;
}

/** Read the live playback state at emission time: projectiles may land between Worker snapshots. */
export function gateBattlefieldAudio(hooks: Required<BattlefieldFeedbackHooks>, audible: () => boolean): Required<BattlefieldFeedbackHooks> {
  return {
    onDepositFeedback(resource, amount) { if (audible()) hooks.onDepositFeedback(resource, amount); },
    onWorkTickFeedback(kind) { if (audible()) hooks.onWorkTickFeedback(kind); },
    onCombatHitFeedback(kind) { if (audible()) hooks.onCombatHitFeedback(kind); },
    onGunpowder(kind) { if (audible()) hooks.onGunpowder(kind); },
  };
}

interface FeedbackContext {
  map: MapDocument;
  registry: ContentRegistry;
  nodes: ReadonlyMap<EntityId, EntityVisualNode>;
  index: SnapshotVisualIndex;
  terrain: TerrainRig;
  camera: THREE.Camera;
  vfx: VfxSystem;
  turrets: TurretVisuals;
  combatJuice: CombatJuice;
  readability: BattleReadability;
  hooks: BattlefieldFeedbackHooks;
}

const RESOURCE_LABEL_META: Record<ResourceType, { zh: string; color: string }> = {
  food: { zh: '食物', color: '#e2b87a' }, wood: { zh: '木材', color: '#d99b66' },
  gold: { zh: '黄金', color: '#fde047' }, stone: { zh: '石材', color: '#e2e8f0' },
};

export class BattlefieldFeedback {
  private readonly soundPoint = new THREE.Vector3();
  private readonly groundNormal = new THREE.Vector3();
  private readonly flareColor = new THREE.Color();

  constructor(private readonly field: FeedbackContext) {}

  events(snapshot: ClientBattleSnapshot, fresh: boolean): void {
    for (const event of snapshot.events) {
      if (fresh && event.type === 'entity_died' && snapshot.detonatedIds?.has(event.entityId)) {
        this.selfDestructBlast(event);
      }
      if (event.type === 'map_flare') {
        const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
        const color = TEAM_COLORS[this.field.index.players.get(event.playerId)?.colorIndex ?? 0] ?? '#e4c281';
        const y = this.field.terrain.getWaterHeightAtWorld(x, z);
        this.field.vfx.spawnMapFlare(x, y, z, this.flareColor.set(color).getHex());
        addMinimapFlare(this.field.map, x, z, color);
      } else if (event.type === 'tribute_sent' && (event.fromPlayerId === snapshot.viewerPlayerId || event.toPlayerId === snapshot.viewerPlayerId)) {
        const center = snapshot.entities.find(e => e.ownerId === snapshot.viewerPlayerId && e.defId === 'town_center');
        const node = center && this.field.nodes.get(center.id);
        if (node?.fog.state === FogState.VISIBLE) this.field.vfx.spawnTradeCoins(node.targetPos.x, node.targetPos.y + node.modelHeight * 0.7, node.targetPos.z);
      }
    }
  }

  muzzleFlashes(snapshot: ClientBattleSnapshot, naval: { recoil?(root: THREE.Group, intensity: number): void }): void {
    if (!snapshot.muzzleFlashes) return;
    for (const flash of snapshot.muzzleFlashes) {
      const x = flash.x / MILLI_TILE, z = flash.y / MILLI_TILE;
      const source = this.field.nodes.get(flash.sourceId);
      const ship = flash.kind === 'ship', height = source?.modelHeight ?? 1;
      const surface = ship ? this.field.terrain.getWaterHeightAtWorld(x, z) : this.field.terrain.getHeightAtWorld(x, z);
      const y = surface + height * (ship ? .28 : flash.kind === 'cannon' ? .52 : .67);
      if (flash.kind === 'matchlock') {
        this.field.vfx.spawnMatchlock(x, y, z, flash.yaw);
        this.gunpowderSound('matchlock', x, y, z);
      } else {
        this.field.vfx.spawnCannonVolley(x, y, z, flash.yaw, flash.rounds, source?.cullRadius ?? .8,
          ship ? source?.currentYaw : undefined, source?.model);
      }
      if (ship && source) naval.recoil?.(source.root, Math.min(1.4, .7 + flash.rounds * .2));
      if (source?.inView) source.motion.strike();
    }
  }

  entityDelta(node: EntityVisualNode, e: EntityRenderState, wx: number, wy: number, wz: number,
    wasVisible: boolean, visible: boolean, viewerPlayerId: number): void {
    const previous = node.entity;
    const amount = previous.carryAmount ?? 0;
    if (visible && e.ownerId === viewerPlayerId && previous.action === 'returning' && amount > 0 && !e.carryAmount && previous.carryType) {
      const meta = RESOURCE_LABEL_META[previous.carryType];
      this.field.vfx.spawnFloatingLabel(wx, wy + 1.1, wz, `+${amount} ${meta.zh}`, meta.color, 'deposit');
      this.field.hooks.onDepositFeedback?.(previous.carryType, amount);
    }
    if (wasVisible && visible && (e.kind !== 'resource' || node.motion.isAnimal && !e.resourceFelled) && e.hp < previous.hp && e.hp > 0) {
      if (node.surface.hit(e.kind)) {
        const impact = THREE.MathUtils.clamp(.45 + 2 * (previous.hp - e.hp) / e.maxHp, .45, 1.15);
        if (e.kind === 'building') node.building?.flinch(impact);
        else node.motion.flinch(impact);
      }
      const radius = Math.max(0.85, (e.footprintTilesX ?? 1) / 2, (e.footprintTilesY ?? 1) / 2);
      if (!this.field.index.hasImpact(wx, wz, radius) && this.field.readability.emit()) {
        this.field.vfx.spawnCombatHit(wx, wy + Math.min(0.65, node.modelHeight / 2), wz, 'sword');
        this.field.hooks.onCombatHitFeedback?.('sword');
      }
    }
    if (e.action === 'trading' && visible) {
      if (this.field.index.tradeStop(node, e, this.field.registry)) this.field.vfx.spawnTradeCoins(wx, wy + .35, wz);
    } else if (previous.action === 'trading' && e.action !== 'trading') {
      node.tradeHome = undefined;
      node.tradeOnReturn = false;
    }
  }

  readonly projectileImpact = (x: number, z: number, kind: 'arrow' | 'siege' | 'cannonball' | 'fire_stream'): void => {
    this.field.index.impacts.push(x, z);
    const tile = this.field.map.terrain[Math.floor(z) * this.field.map.width + Math.floor(x)];
    const y = this.field.terrain.getWaterHeightAtWorld(x, z);
    if ((kind === 'fire_stream' || kind === 'cannonball') && (tile === 'deep_water' || tile === 'shallow_water')) {
      this.field.vfx.naval.impact(x, y, z, kind);
      if (kind === 'cannonball') this.field.vfx.spawnSmokePuff(x, y + .22, z, 'powder');
      this.gunpowderSound(kind === 'fire_stream' ? 'greek_fire' : 'water_hit', x, y, z);
      return;
    }
    if (kind === 'fire_stream') {
      this.field.turrets.impact(x, y, z);
      this.field.vfx.naval.landFire(x, y, z);
      this.gunpowderSound('greek_fire', x, y, z);
      return;
    }
    if (kind === 'cannonball' || kind === 'siege') this.field.combatJuice.impact(x, z, kind);
    const normal = kind === 'cannonball' ? this.field.terrain.getNormalAtWorld(x, z, this.groundNormal) : undefined;
    this.field.vfx.spawnCombatHit(x, y + .21, z, kind, normal);
    this.field.hooks.onCombatHitFeedback?.(kind === 'cannonball' ? 'siege' : kind);
  };

  private gunpowderSound(kind: GunpowderSound, x: number, y: number, z: number): void {
    const point = this.soundPoint.set(x, y, z).project(this.field.camera);
    if (Math.abs(point.x) <= 1 && Math.abs(point.y) <= 1 && Math.abs(point.z) <= 1) this.field.hooks.onGunpowder?.(kind);
  }

  private selfDestructBlast(event: Extract<RenderSnapshot['events'][number], { type: 'entity_died' }>): void {
    const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE, y = this.field.terrain.getWaterHeightAtWorld(x, z);
    if (event.defId === 'demolition_raft') {
      this.field.vfx.naval.raftBlast(x, y, z);
      this.gunpowderSound('raft_blast', x, y, z);
      return;
    }
    this.field.vfx.spawnPetardBlast(x, y, z, this.field.terrain.getNormalAtWorld(x, z, this.groundNormal));
    this.gunpowderSound('petard', x, y, z);
  }

  footstep(node: EntityVisualNode, iceCover: number): void {
    const x = node.root.position.x - Math.sin(node.currentYaw) * 0.14;
    const z = node.root.position.z - Math.cos(node.currentYaw) * 0.14;
    const tile = Math.floor(z) * this.field.map.width + Math.floor(x);
    const shallow = this.field.map.terrain[tile] === 'shallow_water' || !!node.onIce;
    const water = shallow && iceCover < .6;
    const ground = shallow ? this.field.terrain.getWaterHeightAtWorld(x, z) : this.field.terrain.getHeightAtWorld(x, z);
    const heavy = node.entity.chargeReady || (node.entity.garrisonCount ?? 0) > 0;
    this.field.vfx.spawnFootstep(x, ground, z, water, node.currentYaw, heavy);
  }

  work(node: EntityVisualNode, dt: number, viewerPlayerId: number): void {
    const { action, interactTargetId, carryType, ownerId } = node.entity;
    if (action !== 'building' && action !== 'repairing' && action !== 'gathering') return;
    node.workFxTimer -= dt;
    if (node.workFxTimer > 0) return;
    node.workFxTimer = 0.82;
    const target = interactTargetId !== undefined ? this.field.nodes.get(interactTargetId) : undefined;
    const resource = (target && this.field.registry.entities.get(target.entity.defId)?.resourceNode?.resourceType) ?? carryType;
    if (action === 'gathering' && !resource && !target?.resource) return;
    node.motion.strike();
    const { x, y, z } = node.root.position;
    const reachX = Math.sin(node.currentYaw) * 0.42, reachZ = Math.cos(node.currentYaw) * 0.42;
    const kind = action === 'building' ? 'build' : action === 'repairing' ? 'repair'
      : resource === 'wood' || resource === 'food' ? resource : 'mine';
    if (action === 'gathering' && target?.resource && target.fog.state === FogState.VISIBLE) {
      target.resource.hit(node.root.position);
    } else if (this.field.readability.emit()) {
      this.field.vfx.spawnWorkBurst(x + reachX, y + 0.35, z + reachZ, kind);
    }
    if (ownerId === viewerPlayerId) this.field.hooks.onWorkTickFeedback?.(kind === 'repair' ? 'build' : kind);
  }
}
