import { FogState, MILLI_TILE, SIM_TPS, type EntityRenderState, type PlayerHudState, type ProjectileRenderState,
  type RenderSnapshot, type VictoryCountdown } from '@empire/contracts';
import { Vector3, type Camera } from 'three';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import type { SoundEngine } from './sound-engine.js';

function visible(snapshot: RenderSnapshot, point: { x: number; y: number }): boolean {
  const tile = Math.floor(point.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(point.x / MILLI_TILE);
  return snapshot.fogGrid[tile] === FogState.VISIBLE;
}

function countdownTension(countdown: VictoryCountdown | undefined, viewer: PlayerHudState): number {
  if (!countdown || countdown.remainingTicks === 0) return 0;
  const seconds = countdown.remainingTicks / SIM_TPS;
  if (seconds <= 60) return .42 + .58 * (1 - seconds / 60);
  const stance = viewer.diplomacy?.[countdown.ownerPlayerId] ?? (viewer.team === countdown.ownerTeam ? 'ally' : 'enemy');
  if (seconds <= 90 && countdown.ownerPlayerId !== viewer.playerId && stance === 'enemy') {
    return .16 + .26 * (90 - seconds) / 30;
  }
  return 0;
}

/** Turn authoritative changes into one audible cue per kind, even at accelerated playback. */
export class SnapshotAudio {
  private readonly priorEntities = new Map<number, EntityRenderState>();
  private readonly remainingShots = new Map<number, ProjectileRenderState>();
  private readonly projection = new Vector3();
  private readonly bursts: { time: number; weight: number }[] = [];
  private intensity = 0;
  private lastBlast = -Infinity;

  constructor(private readonly sound: SoundEngine) {}

  resetCombat(): void {
    this.bursts.length = 0;
    this.priorEntities.clear();
    this.remainingShots.clear();
    this.lastBlast = -Infinity;
    if (this.intensity) this.sound.setCombatIntensity(0);
    this.intensity = 0;
    this.sound.setCountdownTension(0);
  }

  combatHit(kind: 'sword' | 'arrow' | 'siege'): void {
    // An onscreen cannon impact already supplied a spatialized low-frequency tail.
    if (kind !== 'siege' || performance.now() - this.lastBlast > 160) this.sound.playCombatHit(kind);
  }

  update(snapshot: ClientBattleSnapshot, previous: ClientBattleSnapshot | null, camera?: Camera, playing = true): void {
    const { viewerPlayerId } = snapshot;
    const player = snapshot.players.find(p => p.playerId === viewerPlayerId);
    const continuous = previous && previous.viewerPlayerId === viewerPlayerId && snapshot.tick >= previous.tick;
    const prior = continuous ? previous.players.find(p => p.playerId === viewerPlayerId) : undefined;
    if (!prior || !player) this.resetCombat();
    if (!player) return;
    if (!prior || player.civId !== prior.civId || player.archStyle !== prior.archStyle || player.age !== prior.age) {
      this.sound.setMusicalContext(player.archStyle, player.age, player.civId);
    }
    const countdown = playing && snapshot.victoryCountdown && !snapshot.events.some(e => e.type === 'game_over')
      ? snapshot.victoryCountdown : undefined;
    this.sound.setCountdownTension(countdownTension(countdown, player));
    if (!previous || !prior || snapshot.tick <= previous.tick) return;
    if (player.economicPolicyId && player.economicPolicyId !== prior.economicPolicyId) this.sound.playPolicySwitch();
    if (player.doctrineId && player.doctrineId !== prior.doctrineId) this.sound.playDoctrineAdopt();
    if (player.researchedTechIds.length > prior.researchedTechIds.length) this.sound.playTechComplete();

    this.priorEntities.clear();
    for (const entity of previous.entities) this.priorEntities.set(entity.id, entity);
    let promotion = 0, weight = 0, captured = false;
    for (const entity of snapshot.entities) {
      const old = this.priorEntities.get(entity.id);
      if (!old) continue;
      if (entity.ownerId === viewerPlayerId && old.ownerId === viewerPlayerId &&
          (entity.veteranRank ?? 0) > (old.veteranRank ?? 0)) {
        promotion = Math.max(promotion, entity.veteranRank!);
      }
      // A remembered station can reappear without having changed hands.
      if (entity.waystationOwnerId === viewerPlayerId && old.waystationOwnerId !== viewerPlayerId &&
          old.waystationCaptureProgress !== undefined && visible(snapshot, entity) && visible(previous, old)) captured = true;
      if (playing && entity.hp < old.hp && visible(snapshot, entity) && visible(previous, old)) weight++;
    }
    if (captured) this.sound.playWaystationCapture();
    if (promotion) this.sound.playVeteranPromote(promotion);
    if (!playing) return;

    this.remainingShots.clear();
    for (const shot of previous.projectiles) this.remainingShots.set(shot.id, shot);
    let gain = 0, pan = 0;
    const hearCannon = (point: { x: number; y: number }, height: number, volume = 1) => {
      if (!camera || !visible(snapshot, point)) return;
      const p = this.projection.set(point.x / MILLI_TILE, height / MILLI_TILE, point.y / MILLI_TILE).project(camera);
      if (Math.abs(p.x) > 1 || Math.abs(p.y) > 1 || Math.abs(p.z) > 1) return;
      const level = volume * (1 - .28 * (p.x * p.x + p.y * p.y));
      if (level > gain) { pan = .8 * p.x; gain = level; }
    };
    // The worker retains the discharge even if every round lands between two snapshots.
    for (const volley of snapshot.muzzleFlashes ?? []) {
      if (volley.kind !== 'matchlock') hearCannon(volley, volley.z);
    }
    for (const shot of snapshot.projectiles) {
      if (this.remainingShots.delete(shot.id) || !visible(snapshot, shot)) continue;
      weight++;
      if (!snapshot.muzzleFlashes && shot.kind === 'cannonball' && !snapshot.matchlockProjectileIds?.has(shot.id)) hearCannon(shot, shot.z);
    }
    // Resolved impacts already play terrain-appropriate foley. A lost track alone is silent.
    if (!snapshot.artilleryImpacts) for (const shot of this.remainingShots.values()) {
      if (shot.kind === 'cannonball' && !previous.matchlockProjectileIds?.has(shot.id) && visible(previous, shot)) hearCannon(shot, shot.z);
    }
    const now = performance.now();
    if (!gain && now - this.lastBlast >= 320 && snapshot.artilleryImpacts) {
      for (const hit of snapshot.artilleryImpacts) {
        if (hit.kind === 'cannonball') hearCannon(hit, hit.z, .55);
      }
    }
    if (gain) {
      this.sound.playCannonBlast(pan, gain);
      this.lastBlast = now;
    }
    for (const event of snapshot.events) if (event.type === 'entity_died' && visible(snapshot, event)) weight += 2;
    if (weight) this.bursts.push({ time: now, weight });
    while (this.bursts.length && this.bursts[0]!.time <= now - 5000) this.bursts.shift();
    const attacks = this.bursts.reduce((sum, burst) => sum + burst.weight, 0);
    const level = attacks ? Math.min(1, .16 + (attacks - 1) * .055) : 0;
    if (this.intensity !== level) this.sound.setCombatIntensity(level);
    this.intensity = level;
  }
}
