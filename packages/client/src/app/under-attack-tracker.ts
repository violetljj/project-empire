import { MILLI_TILE, type RenderSnapshot } from '@empire/contracts';
import { game, sound } from './game-state.js';

const lifetimeMs = 12_000;
interface Front { x: number; z: number; updated: number }

/** Nearby victims share one front. Retain distant fronts for successive Tab presses. */
export class UnderAttackTracker {
  private readonly fronts: Front[] = [];
  private readonly button = document.createElement('button');
  private readonly seenAtTick = new Set<number>();
  private lastEventTick = -1;
  private lastSound = -Infinity;
  private lastJump = -Infinity;
  private previous?: Front;
  private expiry?: number;

  get active(): boolean { return !this.button.hidden; }

  constructor() {
    const button = this.button;
    button.type = 'button';
    button.id = 'btn-under-attack';
    button.innerHTML = '⚔ 遇袭 <kbd>Tab</kbd>';
    button.title = '定位最近遇袭点，连续点击或按 Tab 轮切战线';
    button.hidden = true;
    button.addEventListener('click', () => this.jump());
    document.querySelector('.field-controls')!.append(button);
  }

  receive(snapshot: RenderSnapshot): void {
    const now = performance.now();
    let changed = false;
    for (const event of snapshot.events) {
      if (event.type !== 'under_attack' || event.playerId !== snapshot.viewerPlayerId || event.tick < this.lastEventTick) continue;
      if (event.tick !== this.lastEventTick) {
        this.seenAtTick.clear();
        this.lastEventTick = event.tick;
      }
      if (this.seenAtTick.has(event.entityId)) continue;
      this.seenAtTick.add(event.entityId);
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      this.prune(now);
      const index = this.fronts.findIndex(f => Math.hypot(f.x - x, f.z - z) <= 4);
      const front = index >= 0 ? this.fronts.splice(index, 1)[0]! : { x, z, updated: now };
      front.x = x; front.z = z; front.updated = now;
      this.fronts.unshift(front);
      game.minimap?.addAttack(x, z);
      changed = true;
    }
    if (!changed) return;
    if (now - this.lastSound >= 4500) {
      sound.playTownBell();
      this.lastSound = now;
    }
    this.button.hidden = false;
    window.clearTimeout(this.expiry);
    this.expiry = window.setTimeout(() => { this.button.hidden = true; this.fronts.length = 0; }, lifetimeMs);
  }

  private prune(now: number): void {
    while (this.fronts.length && now - this.fronts[this.fronts.length - 1]!.updated >= lifetimeMs) this.fronts.pop();
  }

  jump(): boolean {
    const now = performance.now();
    this.prune(now);
    if (!game.world || !this.fronts.length) return false;
    const index = this.previous && now - this.lastJump < 2000 ? this.fronts.indexOf(this.previous) : -1;
    const front = this.fronts[(index + 1) % this.fronts.length]!;
    game.world.cameraRig.focusOnTile(front.x, front.z);
    this.previous = front;
    this.lastJump = now;
    return true;
  }

  reset(): void {
    window.clearTimeout(this.expiry);
    this.fronts.length = 0;
    this.seenAtTick.clear();
    this.lastEventTick = -1;
    this.previous = undefined;
    this.lastJump = this.lastSound = -Infinity;
    this.button.hidden = true;
  }
}
