import { bridgeTileBounds, FogState, MILLI_TILE, SIM_TPS, type EntityRenderState, type MapDocument, type PlayerHudState, type RenderSnapshot,
  type TurretUpgradeId, type VictoryCountdown } from '@empire/contracts';
import { Vector3, type Camera } from 'three';
import { BASE_CONTENT_PACK } from '@empire/data';
import type { BeastVoice } from './foley-synth.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { SoundEngine } from './sound-engine.js';

type AudioPoint = { x: number; y: number; z?: number };
type SpatialCue = { pan: number; gain: number; onScreen: boolean };
type RelicEntity = EntityRenderState & { carryingRelicId?: number; relicCount?: number };
const projection = new Vector3();

/** Snapshot coordinates are millitiles: x/y span the ground, z is elevation. */
export function spatialOf(camera: Camera, point: AudioPoint, out: SpatialCue = { pan: 0, gain: 1, onScreen: true }): SpatialCue | null {
  const p = projection.set(point.x / MILLI_TILE, (point.z ?? 0) / MILLI_TILE, point.y / MILLI_TILE).project(camera);
  const edge = Math.max(Math.abs(p.x), Math.abs(p.y));
  if (edge > 1.35 || Math.abs(p.z) > 1) return null;
  // The RTS rig zooms by changing the frustum height. Its projection also includes camera.zoom.
  const close = Math.min(1, Math.max(0, (camera.projectionMatrix.elements[5] * .5 - 1 / 66) / (1 / 9 - 1 / 66)));
  out.pan = Math.max(-.85, Math.min(.85, p.x * .85));
  out.onScreen = edge <= 1;
  out.gain = out.onScreen ? .35 + (.43 + .22 * close) * (1 - edge * edge) : .35 - .17 * (edge - 1) / .35;
  return out;
}

function visible(snapshot: RenderSnapshot, point: { x: number; y: number }): boolean {
  const x = Math.floor(point.x / MILLI_TILE), y = Math.floor(point.y / MILLI_TILE);
  return x >= 0 && x < snapshot.mapWidth && y >= 0 && y < snapshot.mapHeight &&
    snapshot.fogGrid[y * snapshot.mapWidth + x] === FogState.VISIBLE;
}

function countdownTension(countdown: VictoryCountdown | undefined, viewer?: PlayerHudState): number {
  if (!countdown || countdown.remainingTicks === 0) return 0;
  const seconds = countdown.remainingTicks / SIM_TPS;
  if (seconds <= 60) return .42 + .58 * (1 - seconds / 60);
  if (!viewer) return 0;
  const stance = viewer.diplomacy?.[countdown.ownerPlayerId] ?? (viewer.team === countdown.ownerTeam ? 'ally' : 'enemy');
  if (seconds <= 90 && countdown.ownerPlayerId !== viewer.playerId && stance === 'enemy') {
    return .16 + .26 * (90 - seconds) / 30;
  }
  return 0;
}

const turretVoice: Record<TurretUpgradeId, number> = { boiling_oil: 1, springald: 2, cannon: 4 };
const definitions = new Map(BASE_CONTENT_PACK.entities.map(def => [def.id, def]));
const beastVoices = new Map<string, BeastVoice>();
for (const def of definitions.values()) {
  if (!def.tags.includes('wildlife')) continue;
  const voice = (['wolf', 'bear', 'lion', 'boar'] as const).find(tag => def.tags.includes(tag));
  if (voice) beastVoices.set(def.id, voice);
}
const releaseBits = { arrow: 1, bolt: 2, spear: 4 };
const waterside = new Set([...definitions.values()].filter(d => d.tags.some(t => t === 'ship' || t === 'fish' || t === 'dock')).map(d => d.id));
const habitats = new Map([...definitions.values()].map(d => [d.id, {
  town: d.tags.includes('market') || d.tags.includes('town_center') ? 1.7 :
    d.tags.includes('farm') ? 0 : d.tags.includes('economic') || d.tags.includes('tech') ? 1 : 0,
  nature: d.tags.includes('tree') ? 1 : d.tags.includes('farm') ? 1.4 : 0,
  siege: d.tags.includes('siege'),
}]));

function viewerOf(snapshot: RenderSnapshot): PlayerHudState | undefined {
  for (const player of snapshot.players) if (player.playerId === snapshot.viewerPlayerId) return player;
}

function visibleTurret(snapshot: RenderSnapshot, entityId: number): boolean {
  // An explored building can remain in the snapshot after it leaves sight.
  for (const entity of snapshot.entities) if (entity.id === entityId) return visible(snapshot, entity);
  return false;
}

/** Turn authoritative changes into one audible cue per kind, even at accelerated playback. */
export class SnapshotAudio {
  private readonly entitySlots: number[] = [];
  private readonly bridgeDecks = new Map<number, boolean>();
  private lastBridgeStep = -Infinity;
  private readonly spatial = { pan: 0, gain: 1, onScreen: true };
  private readonly mix = { water: 0, town: 0, fire: 0, battle: 0 };
  private map?: MapDocument;
  private nextRegionTime = -Infinity;
  private readonly focus = new Vector3();
  private readonly sight = new Vector3();
  private readonly region = { water: 0, town: 0, fire: 0, nature: 0, battle: 0 };
  private readonly audibleBuildings = new Map<number, { town: number; weight: number; burning: boolean }>();
  private readonly displaced = new Set<number>();
  private readonly burstTimes: number[] = [];
  private readonly burstWeights: number[] = [];
  private burstCount = 0;
  private intensity = 0;
  private lastBlast = -Infinity;
  private blastGain = 0;
  private blastPan = 0;
  private lastTick = -1;
  private lastEventTick = -1;
  private lastBattleEventTick = -1;
  private lastNarratorEventTick = -1;
  private lastTickSoundTime = -Infinity;

  constructor(private readonly sound: SoundEngine) {}

  setMap(map: MapDocument): void {
    this.clearRegion();
    this.map = map;
    this.bridgeDecks.clear();
    for (const bridge of map.bridges ?? []) {
      const { minX, minY, maxX, maxY } = bridgeTileBounds(bridge);
      for (let y = minY; y <= maxY; y++) for (let x = minX; x <= maxX; x++) {
        this.bridgeDecks.set(y * map.width + x, bridge.style === 'stone');
      }
    }
  }

  resetCombat(): void {
    this.burstCount = 0;
    this.lastBlast = -Infinity;
    this.lastBridgeStep = -Infinity;
    this.lastTick = this.lastEventTick = this.lastBattleEventTick = this.lastNarratorEventTick = -1;
    this.lastTickSoundTime = -Infinity;
    if (this.intensity) this.sound.setCombatIntensity(0);
    this.intensity = 0;
    this.clearRegion();
    this.sound.setCountdownTension(0);
    this.sound.setSeasonAmbience();
  }

  combatHit(kind: 'sword' | 'arrow' | 'siege'): void {
    // An onscreen cannon impact already supplied a spatialized low-frequency tail.
    if (kind !== 'siege' || performance.now() - this.lastBlast > 160) this.sound.playCombatHit(kind);
  }

  /** Consume retained reports on fast-forward/seek without altering the paused soundscape. */
  observeMuted(tick: number): void {
    this.lastTick = this.lastEventTick = this.lastBattleEventTick = this.lastNarratorEventTick = tick;
    this.clearRegion();
  }

  update(snapshot: ClientBattleSnapshot, previous: ClientBattleSnapshot | null, camera?: Camera, playing = true, narrate = true): void {
    const { viewerPlayerId } = snapshot;
    const player = viewerOf(snapshot);
    const continuous = previous && previous.viewerPlayerId === viewerPlayerId && snapshot.tick >= previous.tick;
    if (!continuous) this.resetCombat();
    this.sound.setSeasonAmbience(snapshot.season, snapshot.waterFrozen);
    const prior = continuous ? viewerOf(previous) : undefined;
    if (player && (!prior || player.civId !== prior.civId || player.archStyle !== prior.archStyle || player.age !== prior.age)) {
      this.sound.setMusicalContext(player.archStyle, player.age, player.civId);
    }
    let countdown = playing ? snapshot.victoryCountdown : undefined;
    if (countdown) for (const event of snapshot.events) if (event.type === 'game_over') { countdown = undefined; break; }
    this.sound.setCountdownTension(countdownTension(countdown, player));
    const fresh = continuous && snapshot.tick > previous.tick && snapshot.tick !== this.lastTick;
    this.lastTick = snapshot.tick;
    this.narration(snapshot, previous, player, prior, !!fresh, playing && narrate);
    if (playing && fresh && player && prior) {
      if (player.economicPolicyId && player.economicPolicyId !== prior.economicPolicyId) this.sound.playPolicySwitch();
      if (player.doctrineId && player.doctrineId !== prior.doctrineId) this.sound.playDoctrineAdopt();
      if (player.researchedTechIds.length > prior.researchedTechIds.length) this.sound.playTechComplete();
    }

    const now = performance.now();
    if (!playing) this.clearRegion();
    const sample = playing && now >= this.nextRegionTime ? camera : undefined;
    let regionChanged = !!sample;
    if (sample) {
      this.nextRegionTime = now + 500;
      this.sampleGround(snapshot, sample);
    } else if (snapshot.waterFrozen && this.region.water > 0) {
      this.region.water = 0;
      regionChanged = true;
    }
    if (fresh) {
      if (playing) this.treatyAndTurrets(snapshot, previous, now);
      for (let i = 0; i < previous.entities.length; i++) {
        const old = previous.entities[i]!;
        this.entitySlots[old.id] = i;
        if (!sample && old.kind === 'building' && snapshot.entities[i]?.id !== old.id && this.audibleBuildings.has(old.id))
          this.displaced.add(old.id);
      }
    }
    let promotion = 0, weight = 0, captured = false, ambush = false, ambushPan = 0, ambushGain = 0;
    let chime = false;
    let chantGain = 0, chantPan = 0;
    const hearBridge = this.bridgeDecks.size > 0 && now - this.lastBridgeStep >= 270;
    let stepStone = false, stepGain = 0, stepPan = 0;
    for (const entity of snapshot.entities) {
      if (!sample && !fresh) break;
      const seen = visible(snapshot, entity);
      const building = entity.kind === 'building', wet = waterside.has(entity.defId);
      if (sample && seen && entity.hp > 0) this.sampleEntity(entity, sample, wet && !snapshot.waterFrozen);
      if (building && this.displaced.size) this.displaced.delete(entity.id);
      if (camera && playing && fresh && seen && entity.convertingTargetId !== undefined) {
        const cue = spatialOf(camera, entity, this.spatial);
        if (cue && cue.gain > chantGain) {
          chantGain = cue.gain; chantPan = cue.pan;
        }
      }
      if (!fresh) continue;
      const slot = this.entitySlots[entity.id];
      const old = slot === undefined ? undefined : previous.entities[slot];
      if (playing && (entity.wildlifeEnraged || entity.action === 'attacking')) {
        const voice = beastVoices.get(entity.defId);
        const priorState = old?.id === entity.id ? old : undefined;
        if (voice && seen &&
            ((entity.wildlifeEnraged && !priorState?.wildlifeEnraged) ||
             (entity.action === 'attacking' && priorState?.action !== 'attacking'))) {
          this.sound.playBeastSnarl(voice);
        }
      }
      if (old?.id !== entity.id) continue;
      if (playing && seen && visible(previous, old)) {
        if (camera && building && (!!old.gateLocked !== !!entity.gateLocked || !!old.gateOpen !== !!entity.gateOpen)) {
          const cue = spatialOf(camera, entity, this.spatial);
          if (cue && !!old.gateLocked !== !!entity.gateLocked) this.sound.playGateLock(!!entity.gateLocked, cue.pan, cue.gain);
          if (cue && !!old.gateOpen !== !!entity.gateOpen) this.sound.playGateToggle(!!entity.gateOpen, cue.pan, cue.gain);
        }
        if (camera && hearBridge && entity.kind === 'unit' && !wet && (entity.x !== old.x || entity.y !== old.y)) {
          const stone = this.bridgeDecks.get(Math.floor(entity.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(entity.x / MILLI_TILE));
          const cue = stone !== undefined && spatialOf(camera, entity, this.spatial);
          if (cue && cue.onScreen && cue.gain > stepGain) { stepStone = stone; stepGain = cue.gain; stepPan = cue.pan; }
        }
        if (camera && entity.resourceFelled && !old.resourceFelled && definitions.get(entity.defId)?.tags.includes('tree')) {
          const cue = spatialOf(camera, entity, this.spatial);
          if (cue) this.sound.playTreeFall(cue.pan, cue.gain);
        }
        if (viewerPlayerId >= 0 && entity.ownerId === viewerPlayerId && old.ownerId === viewerPlayerId) {
          if (entity.mountedOnWallId !== old.mountedOnWallId) this.sound.playWallMount(entity.mountedOnWallId !== undefined);
          if (!chime) chime = this.relicTransfer(entity, old, previous, snapshot);
        }
      }
      if (player && entity.ownerId === viewerPlayerId && old.ownerId === viewerPlayerId &&
          (entity.veteranRank ?? 0) > (old.veteranRank ?? 0)) {
        promotion = Math.max(promotion, entity.veteranRank!);
      }
      // A remembered station can reappear without having changed hands.
      if (player && entity.waystationOwnerId === viewerPlayerId && old.waystationOwnerId !== viewerPlayerId &&
          old.waystationCaptureProgress !== undefined && seen && visible(previous, old)) captured = true;
      const hurt = entity.hp < old.hp;
      if (!sample && building && (hurt || entity.hp > old.hp)) {
        const source = this.audibleBuildings.get(entity.id);
        const burning = seen && entity.hp > 0 && entity.hp < entity.maxHp * .5;
        if (source && burning !== source.burning) {
          this.region.fire += burning ? source.weight : -source.weight;
          source.burning = burning;
          regionChanged = true;
        }
      }
      const revealed = entity.kind === 'unit' && old.stealthed === true && entity.stealthed !== true &&
        (hurt || entity.action === 'attacking');
      if (playing && (hurt || revealed) && seen && visible(previous, old)) {
        if (hurt && entity.ownerId >= 0 && (entity.kind === 'unit' || entity.kind === 'building')) {
          const local = camera && spatialOf(camera, entity, this.spatial);
          const relevant = !camera || (viewerPlayerId >= 0 && entity.ownerId === viewerPlayerId) || local;
          if (relevant) weight++;
          if (local?.onScreen && this.region.battle < .16 * local.gain) {
            this.region.battle = .16 * local.gain;
            regionChanged = true;
          }
        }
        if (revealed) {
          if (!camera) ambush = true;
          else {
            const cue = spatialOf(camera, entity, this.spatial);
            if (cue && cue.gain > ambushGain) { ambush = true; ambushPan = cue.pan; ambushGain = cue.gain; }
          }
        }
      }
    }
    // Snapshot slot compaction can move a building. Only the IDs still missing actually fell silent.
    for (const id of this.displaced) {
      const source = this.audibleBuildings.get(id)!;
      this.region.town -= source.town;
      if (source.burning) this.region.fire -= source.weight;
      this.audibleBuildings.delete(id);
      regionChanged = true;
    }
    this.displaced.clear();
    if (regionChanged && camera && playing) this.publishRegion();
    if (playing && captured) this.sound.playWaystationCapture();
    if (playing && promotion) this.sound.playVeteranPromote(promotion);
    if (stepGain) {
      this.sound.playBridgeStep(stepStone, stepPan, stepGain);
      this.lastBridgeStep = now;
    }
    if (!fresh || !playing) {
      // Initial, paused and replay-seek snapshots establish a baseline for retained events.
      for (const event of snapshot.events) {
        if (event.type === 'entity_died' || event.type === 'tactical_callout') {
          this.lastBattleEventTick = Math.max(this.lastBattleEventTick, event.tick);
        }
      }
      return;
    }
    if (chime) this.sound.playRelicChime();
    if (chantGain) this.sound.playMonkChant(chantPan, chantGain);

    this.blastGain = 0;
    // The worker retains the discharge even if every round lands between two snapshots.
    if (snapshot.muzzleFlashes) for (const volley of snapshot.muzzleFlashes) {
      if (volley.kind !== 'matchlock') this.hearCannon(snapshot, camera, volley);
    }
    // Projectile IDs increase with each launch and survivors retain launch order.
    // Merge both ordered rosters once without rebuilding a map each snapshot.
    let priorShot = 0, releases = 0;
    for (const shot of snapshot.projectiles) {
      while (priorShot < previous.projectiles.length && previous.projectiles[priorShot]!.id < shot.id) {
        this.lostShot(snapshot, previous, camera, priorShot++);
      }
      if (previous.projectiles[priorShot]?.id === shot.id) { priorShot++; continue; }
      if (!visible(snapshot, shot)) continue;
      if (!camera || spatialOf(camera, shot, this.spatial) !== null) weight += .5;
      if ((shot.kind === 'arrow' || shot.kind === 'bolt' || shot.kind === 'spear') &&
          !(releases & releaseBits[shot.kind]) && !snapshot.matchlockProjectileIds?.has(shot.id)) {
        this.sound.playProjectileRelease(shot.kind);
        releases |= releaseBits[shot.kind];
      }
      if (!snapshot.muzzleFlashes && shot.kind === 'cannonball' && !snapshot.matchlockProjectileIds?.has(shot.id)) this.hearCannon(snapshot, camera, shot);
    }
    while (priorShot < previous.projectiles.length) this.lostShot(snapshot, previous, camera, priorShot++);
    if (!this.blastGain && now - this.lastBlast >= 320 && snapshot.artilleryImpacts) {
      for (const hit of snapshot.artilleryImpacts) {
        if (hit.kind === 'cannonball') this.hearCannon(snapshot, camera, hit, .55);
      }
    }
    if (this.blastGain) {
      this.sound.playCannonBlast(this.blastPan, this.blastGain);
      this.lastBlast = now;
    }
    let fall: boolean | undefined, fallGain = 0, fallPan = 0;
    let latest = this.lastBattleEventTick;
    for (const event of snapshot.events) {
      if (event.type !== 'entity_died' && event.type !== 'tactical_callout') continue;
      if (event.tick < previous.tick || event.tick <= this.lastBattleEventTick) continue;
      latest = Math.max(latest, event.tick);
      if (!visible(snapshot, event)) continue;
      if (event.type === 'tactical_callout') {
        const cue = camera && spatialOf(camera, event, this.spatial);
        if (cue) this.sound.playTacticalCallout(
          event.kind === 'counter' ? 'stakes' : event.kind === 'shield_cover' ? 'brace' : event.kind,
          cue.pan, cue.gain,
        );
        if (camera && event.kind === 'ambush') ambush = false;
        continue;
      }
      const slot = this.entitySlots[event.entityId];
      const candidate = slot === undefined ? undefined : previous.entities[slot];
      const unit = candidate?.id === event.entityId ? candidate : undefined;
      const def = definitions.get(event.defId);
      const cue = camera && spatialOf(camera, event, this.spatial);
      if ((unit?.ownerId ?? event.ownerId) >= 0 && ((unit?.kind ?? def?.kind) === 'unit' || (unit?.kind ?? def?.kind) === 'building')) {
        if (!camera || cue || (viewerPlayerId >= 0 && (unit?.ownerId ?? event.ownerId) === viewerPlayerId)) weight += 2;
      }
      if (camera && !cue) continue;
      if (unit?.kind === 'building' && cue) {
        if ((unit.constructionProgress ?? 1) < 1) this.sound.playConstructionCancel(cue.pan, cue.gain);
        else this.sound.playBuildingCollapse(cue.pan, cue.gain);
      }
      if ((unit?.kind ?? def?.kind) !== 'unit') continue;
      // When several units fall together, keep the heaviest audible impact.
      const heavy = Boolean((unit?.maxHp ?? def?.health?.maxHp ?? 0) >= 100 ||
        def?.tags.includes('cavalry') || def?.tags.includes('siege'));
      if (fall === undefined || heavy && !fall || heavy === fall && cue && cue.gain > fallGain) {
        fall = heavy; fallPan = cue?.pan ?? 0; fallGain = cue?.gain ?? 1;
      }
    }
    this.lastBattleEventTick = latest;
    if (ambush) {
      if (camera) this.sound.playTacticalCallout('ambush', ambushPan, ambushGain);
      else this.sound.playAmbushStrike();
    }
    if (fall !== undefined) {
      if (camera) this.sound.playUnitFall(fall, fallPan, fallGain);
      else this.sound.playUnitFall(fall);
    }
    if (weight) {
      this.burstTimes[this.burstCount] = now;
      this.burstWeights[this.burstCount++] = weight;
    }
    let first = 0, attacks = 0;
    while (first < this.burstCount && this.burstTimes[first]! <= now - 5000) first++;
    if (first) {
      this.burstTimes.copyWithin(0, first, this.burstCount);
      this.burstWeights.copyWithin(0, first, this.burstCount);
      this.burstCount -= first;
    }
    for (let i = 0; i < this.burstCount; i++) attacks += this.burstWeights[i]!;
    const level = attacks > 0 ? Math.min(1, attacks / 32) : 0;
    if (this.intensity !== level) this.sound.setCombatIntensity(level);
    this.intensity = level;
  }

  private narration(snapshot: RenderSnapshot, previous: RenderSnapshot | null, player: PlayerHudState | undefined,
    prior: PlayerHudState | undefined, fresh: boolean, enabled: boolean): void {
    let age = fresh && prior && player && prior.age !== player.age ? player.age : undefined;
    let attack = false, breach = false, ended = false;
    let latest = this.lastNarratorEventTick;
    for (const event of snapshot.events) {
      if (event.type === 'game_over') { ended = true; continue; }
      if (event.tick <= this.lastNarratorEventTick || (previous && event.tick < previous.tick)) continue;
      if (event.type === 'age_advanced' && event.playerId === snapshot.viewerPlayerId) age = event.newAge;
      else if (event.type === 'under_attack' && event.playerId === snapshot.viewerPlayerId) attack = true;
      else if (event.type === 'tactical_callout' && event.kind === 'wall_breach' && visible(snapshot, event)) breach = true;
      else if (event.type === 'entity_died' && definitions.get(event.defId)?.tags.includes('wall') &&
          event.ownerId === snapshot.viewerPlayerId) breach = true;
      else continue;
      latest = Math.max(latest, event.tick);
    }
    // Consume events during seeks and fast-forward too, so retained reports don't sound on resume.
    this.lastNarratorEventTick = latest;
    if (!enabled || ended || (!player && !(snapshot.viewerPlayerId < 0 && snapshot.players.length))) return;
    if (!previous) this.sound.playNarrator('narrator_match_start');
    else if (fresh) {
      if (age && age !== 'dark') this.sound.playNarrator(`narrator_age_${age}`);
      else if (breach) this.sound.playNarrator('narrator_wall_breach');
      else if (attack) this.sound.playNarrator('narrator_under_attack');
    }
  }

  private clearRegion(): void {
    if (this.nextRegionTime === -Infinity) return;
    this.nextRegionTime = -Infinity;
    this.audibleBuildings.clear();
    this.region.water = this.region.town = this.region.fire = this.region.nature = this.region.battle = 0;
    this.publishRegion();
  }

  private sampleGround(snapshot: RenderSnapshot, camera: Camera): void {
    const r = this.region;
    r.water = r.town = r.fire = r.nature = r.battle = 0;
    this.audibleBuildings.clear();
    // Unproject the centre of the RTS lens onto the ground, including tilt and rotation.
    camera.getWorldDirection(this.sight);
    this.focus.set(0, 0, 0).unproject(camera);
    if (Math.abs(this.sight.y) < .001) return;
    this.focus.addScaledVector(this.sight, -this.focus.y / this.sight.y);
    if (!this.map) return;
    const cx = Math.floor(this.focus.x), cy = Math.floor(this.focus.z);
    if (cx >= 0 && cx < this.map.width && cy >= 0 && cy < this.map.height) {
      const elevation = this.map.elevation[cy * this.map.width + cx] ?? 0;
      this.focus.addScaledVector(this.sight, elevation * .75 / this.sight.y);
    }
    // Fixed 5 × 5 footprint. A strategic zoom must not make a distant river sound close.
    const radius = Math.min(12, .85 / camera.projectionMatrix.elements[5]!);
    let total = 0, water = 0, meadow = 0;
    for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) {
      const w = 1 / (1 + .25 * (i * i + j * j));
      total += w;
      const x = Math.floor(this.focus.x + i * radius / 2), y = Math.floor(this.focus.z + j * radius / 2);
      if (x < 0 || y < 0 || x >= snapshot.mapWidth || y >= snapshot.mapHeight) continue;
      const tile = y * snapshot.mapWidth + x;
      if (snapshot.fogGrid[tile] !== FogState.VISIBLE) continue;
      projection.set(x + .5, (this.map.elevation[tile] ?? 0) * .75, y + .5).project(camera);
      if (Math.max(Math.abs(projection.x), Math.abs(projection.y), Math.abs(projection.z)) > 1) continue;
      const ground = this.map.terrain[tile];
      if (!snapshot.waterFrozen && (ground === 'shallow_water' || ground === 'deep_water')) water += w;
      if (ground === 'meadow' || ground === 'grass') meadow += w;
    }
    r.water = 3 * water / total;
    r.nature = (.3 * meadow + .65 * water) / total;
  }

  private sampleEntity(entity: EntityRenderState, camera: Camera, wet: boolean): void {
    const habitat = habitats.get(entity.defId);
    const building = entity.kind === 'building';
    const fighting = entity.action === 'attacking';
    if (!building && !wet && !habitat?.nature && !habitat?.siege && !fighting) return;
    const dx = entity.x / MILLI_TILE - this.focus.x, dz = entity.y / MILLI_TILE - this.focus.z;
    const d2 = dx * dx + dz * dz;
    if (d2 > 20 * 20 || !spatialOf(camera, entity, this.spatial)?.onScreen) return;
    const weight = this.spatial.gain / (1 + d2 / 100);
    const r = this.region;
    if (wet) r.water += weight;
    const complete = (entity.constructionProgress ?? 1) >= 1;
    if (complete && !entity.resourceFelled) r.nature += (habitat?.nature ?? 0) * weight / 4;
    if (building) {
      const town = complete ? (habitat?.town ?? 0) * weight : 0;
      const burning = entity.hp < entity.maxHp * .5;
      r.town += town;
      if (burning) r.fire += weight;
      this.audibleBuildings.set(entity.id, { weight, town, burning });
    }
    if (fighting) r.battle += weight * (habitat?.siege ? .38 : .17);
    else if (habitat?.siege && entity.action !== 'idle') r.battle += weight * .045;
  }

  private publishRegion(): void {
    const r = this.region;
    this.mix.water = Math.min(1, r.water / 3);
    this.mix.town = Math.max(0, Math.min(1, r.town / 5));
    this.mix.fire = Math.max(0, Math.min(1, r.fire / 3));
    this.mix.battle = Math.min(1, r.battle);
    this.sound.setSceneAmbience(this.mix, Math.min(1, r.nature));
  }

  private relicTransfer(entity: RelicEntity, old: RelicEntity, previous: RenderSnapshot, snapshot: RenderSnapshot): boolean {
    if (entity.carryingRelicId !== undefined && old.carryingRelicId === undefined ||
        (entity.relicCount ?? 0) > (old.relicCount ?? 0)) return true;
    if (entity.action === old.action ||
        !definitions.get(entity.defId)?.tags.includes('monk')) return false;
    // Current workers publish interaction targets but omit relic inventory. Only use
    // observed handoffs: a monk can also stop, lose its route, or change orders.
    // At high playback speeds gathering may fit entirely between two snapshots.
    if (entity.action === 'returning' && old.interactTargetId === undefined && entity.interactTargetId !== undefined) {
      for (const ground of previous.entities) {
        if (definitions.get(ground.defId)?.tags.includes('relic') && this.relicLeftGround(ground, entity, previous, snapshot)) return true;
      }
    }
    const id = old.interactTargetId;
    if (id === undefined) return false;
    const slot = this.entitySlots[id];
    const target = slot === undefined ? undefined : previous.entities[slot];
    if (target?.id !== id || !visible(previous, target) || !visible(snapshot, target)) return false;
    const tags = definitions.get(target.defId)?.tags;
    if (old.action === 'gathering' && tags?.includes('relic') && (entity.action === 'returning' || entity.action === 'idle'))
      return this.relicLeftGround(target, entity, previous, snapshot);
    if (old.action === 'returning' && entity.action === 'idle' && target.ownerId === entity.ownerId && tags?.includes('religious')) {
      const reach = Math.max(target.footprintTilesX ?? 1, target.footprintTilesY ?? 1) * MILLI_TILE / 2 + 1250;
      if (Math.hypot(target.x - entity.x, target.y - entity.y) <= reach) {
        for (const current of snapshot.entities) if (current.id === id && current.hp > 0 && current.ownerId === entity.ownerId) return true;
      }
    }
    return false;
  }

  private relicLeftGround(relic: EntityRenderState, monk: EntityRenderState, previous: RenderSnapshot, snapshot: RenderSnapshot): boolean {
    if (!visible(previous, relic) || !visible(snapshot, relic) ||
        Math.hypot(relic.x - monk.x, relic.y - monk.y) > (relic.radiusMilli ?? 300) + 520) return false;
    for (const current of snapshot.entities) if (current.id === relic.id) return false;
    return true;
  }

  private treatyAndTurrets(snapshot: RenderSnapshot, previous: RenderSnapshot, now: number): void {
    const second = Math.ceil((snapshot.treatyRemainingTicks ?? 0) / SIM_TPS);
    const priorSecond = Math.ceil((previous.treatyRemainingTicks ?? 0) / SIM_TPS);
    // At 8x/16x coalesce skipped seconds and keep the audible clock at human speed.
    if (second > 0 && second <= 10 && second < priorSecond &&
        (snapshot.tick - previous.tick === 1 || now - this.lastTickSoundTime >= 1000)) {
      this.sound.playTreatyTick();
      this.lastTickSoundTime = now;
    }
    let horn = false, voices = 0, latest = this.lastEventTick;
    for (const event of snapshot.events) {
      if (event.tick < previous.tick || event.tick <= this.lastEventTick) continue;
      if (event.type === 'treaty_ended') horn = true;
      else if (event.type === 'turret_upgraded') {
        const bit = turretVoice[event.turretId];
        if (!(voices & bit) && (event.ownerId === snapshot.viewerPlayerId || visibleTurret(snapshot, event.entityId))) {
          this.sound.playTurretComplete(event.turretId);
          voices |= bit;
        }
      } else continue;
      latest = Math.max(latest, event.tick);
    }
    this.lastEventTick = latest;
    if (horn) this.sound.playTreatyHorn();
  }

  private lostShot(snapshot: ClientBattleSnapshot, previous: ClientBattleSnapshot, camera: Camera | undefined, index: number): void {
    const shot = previous.projectiles[index]!;
    if (!snapshot.artilleryImpacts && shot.kind === 'cannonball' && !previous.matchlockProjectileIds?.has(shot.id) && visible(previous, shot)) {
      this.hearCannon(snapshot, camera, shot);
    }
  }

  private hearCannon(snapshot: RenderSnapshot, camera: Camera | undefined, point: { x: number; y: number; z: number }, volume = 1): void {
    if (!camera || !visible(snapshot, point)) return;
    const p = projection.set(point.x / MILLI_TILE, point.z / MILLI_TILE, point.y / MILLI_TILE).project(camera);
    if (Math.abs(p.x) > 1 || Math.abs(p.y) > 1 || Math.abs(p.z) > 1) return;
    const level = volume * (1 - .28 * (p.x * p.x + p.y * p.y));
    if (level > this.blastGain) { this.blastPan = .8 * p.x; this.blastGain = level; }
  }
}
