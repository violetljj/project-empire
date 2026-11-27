import { FogState, MILLI_TILE, SIM_TPS, type PlayerHudState, type RenderSnapshot,
  type TurretUpgradeId, type VictoryCountdown } from '@empire/contracts';
import { Vector3, type Camera } from 'three';
import { BASE_CONTENT_PACK } from '@empire/data';
import type { BeastVoice } from './foley-synth.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { SoundEngine } from './sound-engine.js';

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
  private readonly projection = new Vector3();
  private readonly burstTimes: number[] = [];
  private readonly burstWeights: number[] = [];
  private burstCount = 0;
  private intensity = 0;
  private lastBlast = -Infinity;
  private blastGain = 0;
  private blastPan = 0;
  private lastTick = -1;
  private lastEventTick = -1;
  private lastFallTick = -1;
  private lastTickSoundTime = -Infinity;

  constructor(private readonly sound: SoundEngine) {}

  resetCombat(): void {
    this.burstCount = 0;
    this.lastBlast = -Infinity;
    this.lastTick = this.lastEventTick = this.lastFallTick = -1;
    this.lastTickSoundTime = -Infinity;
    if (this.intensity) this.sound.setCombatIntensity(0);
    this.intensity = 0;
    this.sound.setCountdownTension(0);
    this.sound.setSeasonAmbience();
  }

  combatHit(kind: 'sword' | 'arrow' | 'siege'): void {
    // An onscreen cannon impact already supplied a spatialized low-frequency tail.
    if (kind !== 'siege' || performance.now() - this.lastBlast > 160) this.sound.playCombatHit(kind);
  }

  update(snapshot: ClientBattleSnapshot, previous: ClientBattleSnapshot | null, camera?: Camera, playing = true): void {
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
    if (snapshot.tick === this.lastTick) return;
    this.lastTick = snapshot.tick;
    if (!continuous || snapshot.tick <= previous.tick) return;
    if (player && prior) {
      if (player.economicPolicyId && player.economicPolicyId !== prior.economicPolicyId) this.sound.playPolicySwitch();
      if (player.doctrineId && player.doctrineId !== prior.doctrineId) this.sound.playDoctrineAdopt();
      if (player.researchedTechIds.length > prior.researchedTechIds.length) this.sound.playTechComplete();
    }

    const now = performance.now();
    if (playing) this.treatyAndTurrets(snapshot, previous, now);
    for (let i = 0; i < previous.entities.length; i++) this.entitySlots[previous.entities[i]!.id] = i;
    let promotion = 0, weight = 0, captured = false, ambush = false;
    for (const entity of snapshot.entities) {
      const slot = this.entitySlots[entity.id];
      const old = slot === undefined ? undefined : previous.entities[slot];
      if (playing && (entity.wildlifeEnraged || entity.action === 'attacking')) {
        const voice = beastVoices.get(entity.defId);
        const priorState = old?.id === entity.id ? old : undefined;
        if (voice && visible(snapshot, entity) &&
            ((entity.wildlifeEnraged && !priorState?.wildlifeEnraged) ||
             (entity.action === 'attacking' && priorState?.action !== 'attacking'))) {
          this.sound.playBeastSnarl(voice);
        }
      }
      if (old?.id !== entity.id) continue;
      if (player && entity.ownerId === viewerPlayerId && old.ownerId === viewerPlayerId &&
          (entity.veteranRank ?? 0) > (old.veteranRank ?? 0)) {
        promotion = Math.max(promotion, entity.veteranRank!);
      }
      // A remembered station can reappear without having changed hands.
      if (player && entity.waystationOwnerId === viewerPlayerId && old.waystationOwnerId !== viewerPlayerId &&
          old.waystationCaptureProgress !== undefined && visible(snapshot, entity) && visible(previous, old)) captured = true;
      const hurt = entity.hp < old.hp;
      const revealed = entity.kind === 'unit' && old.stealthed === true && entity.stealthed !== true &&
        (hurt || entity.action === 'attacking');
      if (playing && (hurt || revealed) && visible(snapshot, entity) && visible(previous, old)) {
        if (hurt) weight++;
        if (revealed) ambush = true;
      }
    }
    if (captured) this.sound.playWaystationCapture();
    if (promotion) this.sound.playVeteranPromote(promotion);
    if (!playing) return;
    if (ambush) this.sound.playAmbushStrike();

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
      weight++;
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
    let fall: boolean | undefined;
    let latestFallTick = this.lastFallTick;
    for (const event of snapshot.events) {
      if (event.type !== 'entity_died' || !visible(snapshot, event)) continue;
      weight += 2;
      if (event.tick < previous.tick || event.tick <= this.lastFallTick) continue;
      const slot = this.entitySlots[event.entityId];
      const candidate = slot === undefined ? undefined : previous.entities[slot];
      const unit = candidate?.id === event.entityId ? candidate : undefined;
      const def = definitions.get(event.defId);
      if ((unit?.kind ?? def?.kind) !== 'unit') continue;
      // When several units fall together, keep the heaviest audible impact.
      fall = Boolean(fall || (unit?.maxHp ?? def?.health?.maxHp ?? 0) >= 100 ||
        def?.tags.includes('cavalry') || def?.tags.includes('siege'));
      latestFallTick = Math.max(latestFallTick, event.tick);
    }
    this.lastFallTick = latestFallTick;
    if (fall !== undefined) this.sound.playUnitFall(fall);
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
    const level = attacks ? Math.min(1, .16 + (attacks - 1) * .055) : 0;
    if (this.intensity !== level) this.sound.setCombatIntensity(level);
    this.intensity = level;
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
    const p = this.projection.set(point.x / MILLI_TILE, point.z / MILLI_TILE, point.y / MILLI_TILE).project(camera);
    if (Math.abs(p.x) > 1 || Math.abs(p.y) > 1 || Math.abs(p.z) > 1) return;
    const level = volume * (1 - .28 * (p.x * p.x + p.y * p.y));
    if (level > this.blastGain) { this.blastPan = .8 * p.x; this.blastGain = level; }
  }
}
